"""Live BookMyShow scraper for movies, showtimes, venues, and decrypted seat layouts.

Fetches real-time data directly from BookMyShow's public web pages and endpoints:
- Cities/Regions: in.bmscdn.com/discovery-catalog/response-cache/regions.json
- Movies listing & details: in.bookmyshow.com/explore/movies-{city_slug} + movie pages
- Live showtimes & formats: in.bookmyshow.com/api/movies-data/showtimes-by-event
- Live seat alignment & status: services-in.bookmyshow.com/doTrans.aspx (GETSEATLAYOUT)
"""

from __future__ import annotations

import base64
import concurrent.futures
import datetime as dt
import html as html_lib
import json
import re
import uuid
from typing import Any

import requests
from bs4 import BeautifulSoup
from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from utils.pov_math import enrich_layout_with_pov

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

# Public AES-256-CBC key embedded in BookMyShow's web bundle for GETSEATLAYOUT strData
_BMS_SEAT_KEY = b"kYp3s6v9y$B&E)H+MbQeThWmZq4t7w!z"

_SEAT_STATUS_MAP = {
    0: "aisle",
    1: "available",
    2: "sold",
    3: "other_category",
    4: "bestseller",
    7: "accessible",
    8: "companion",
    9: "blocked",
}

_AVAIL_STATUS_MAP = {
    "1": ("Sold Out", "#ef4444"),
    "2": ("Fast Filling", "#f59e0b"),
    "3": ("Available", "#22c55e"),
    "4": ("Almost Full", "#f97316"),
    "5": ("Housefull", "#ef4444"),
}


class BookMyShowScraperError(RuntimeError):
    """Raised when a BookMyShow live fetch fails or returns an error."""


def fetch_image_as_data_uri(url: str) -> str:
    """Fetch a remote poster/banner image and convert to a base64 data URI for WebGL."""
    if not url:
        return ""
    try:
        resp = requests.get(url, headers={"User-Agent": UA}, timeout=8)
        if resp.status_code == 200 and resp.content:
            ctype = resp.headers.get("Content-Type", "image/jpeg").split(";")[0].strip()
            b64 = base64.b64encode(resp.content).decode("ascii")
            return f"data:{ctype};base64,{b64}"
    except Exception:
        pass
    return ""


def _bms_api_headers(region_code: str = "COIM") -> dict[str, str]:
    return {
        "User-Agent": UA,
        "Accept": "application/json, text/plain, */*",
        "x-app-code": "WEB",
        "x-platform-code": "WEB",
        "x-bms-le": "1",
        "x-bms-id": str(uuid.uuid4()),
        "x-region-code": region_code,
        "Origin": "https://in.bookmyshow.com",
        "Referer": "https://in.bookmyshow.com/",
    }


def fetch_regions() -> list[dict[str, str]]:
    """Fetch all BookMyShow Indian cities/regions (TopCities first, then OtherCities)."""
    url = "https://in.bmscdn.com/discovery-catalog/response-cache/regions.json"
    resp = requests.get(url, headers={"User-Agent": UA}, timeout=12)
    resp.raise_for_status()
    data = resp.json().get("BookMyShow", {})

    cities: list[dict[str, str]] = []
    seen_codes: set[str] = set()
    for bucket, is_top in (("TopCities", True), ("OtherCities", False)):
        for item in data.get(bucket, []):
            code = item.get("RegionCode", "").strip()
            name = item.get("RegionName", "").strip()
            slug = (item.get("RegionSlug") or name.lower().replace(" ", "-")).strip()
            if not code or not name or code in seen_codes:
                continue
            seen_codes.add(code)
            cities.append(
                {
                    "code": code,
                    "name": name,
                    "slug": slug,
                    "state": item.get("StateName", ""),
                    "isTop": is_top,
                }
            )
    return cities


def _parse_iso_duration(iso_dur: str) -> str:
    if not iso_dur:
        return ""
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?", iso_dur)
    if not m:
        return iso_dur
    h, mins = m.group(1), m.group(2)
    parts = []
    if h:
        parts.append(f"{h}h")
    if mins:
        parts.append(f"{mins}m")
    return " ".join(parts) if parts else iso_dur


def _extract_youtube_id(url: str) -> str:
    if not url:
        return ""
    m = re.search(r"(?:v=|youtu\.be/|embed/)([A-Za-z0-9_-]{6,})", url)
    return m.group(1) if m else ""


def fetch_movie_details(
    city_slug: str,
    movie_slug: str,
    event_code: str,
) -> dict[str, Any]:
    """Fetch rich movie metadata (poster, landscape banner, trailer ID, genres, synopsis)."""
    url = f"https://in.bookmyshow.com/{city_slug}/movies/{movie_slug}/{event_code}"
    resp = requests.get(url, headers={"User-Agent": UA}, timeout=12)
    if resp.status_code != 200:
        url = f"https://in.bookmyshow.com/movies/{movie_slug}/{event_code}"
        resp = requests.get(url, headers={"User-Agent": UA}, timeout=12)
    resp.raise_for_status()
    text = resp.text

    details: dict[str, Any] = {
        "eventCode": event_code,
        "slug": movie_slug,
        "bmsUrl": url,
        "title": movie_slug.replace("-", " ").title(),
        "posterUrl": "",
        "bannerUrl": "",
        "trailerId": "",
        "genres": [],
        "languages": [],
        "duration": "",
        "description": "",
        "censor": "",
        "releaseDate": "",
    }

    # 1. JSON-LD @type: Movie
    for raw_ld in re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', text, re.S
    ):
        try:
            obj = json.loads(raw_ld)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("@type") == "Movie":
            details["title"] = html_lib.unescape(obj.get("name", details["title"]))
            details["bannerUrl"] = obj.get("image", "")
            details["genres"] = obj.get("genre", []) or []
            langs = obj.get("inLanguage", [])
            details["languages"] = langs if isinstance(langs, list) else [langs]
            details["duration"] = _parse_iso_duration(obj.get("duration", ""))
            details["description"] = html_lib.unescape(obj.get("description", ""))
            details["releaseDate"] = obj.get("datePublished", "")
            trailer = obj.get("trailer", {})
            if isinstance(trailer, dict):
                details["trailerId"] = _extract_youtube_id(
                    trailer.get("embedUrl", "")
                )
            break

    # 2. Fallback meta tags & videoId / portrait poster in HTML
    if not details["bannerUrl"]:
        og = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', text)
        if og:
            details["bannerUrl"] = og.group(1)

    if not details["trailerId"]:
        vid = re.search(r'"videoId"\s*:\s*"([A-Za-z0-9_-]{6,})"', text)
        if vid:
            details["trailerId"] = vid.group(1)

    # Find portrait poster image if available on BMS CDN
    portrait = re.search(
        rf"https://assets-in\.bmscdn\.com/iedb/movies/images/mobile/thumbnail/xlarge/[^\"'\s>]+",
        text,
    )
    if portrait:
        details["posterUrl"] = portrait.group(0)
    else:
        details["posterUrl"] = details["bannerUrl"]

    censor = re.search(r'"censorRating"\s*:\s*"([^"]+)"', text)
    if not censor:
        censor = re.search(r"\b(UA\d*\+?|U|A|S)\b(?=\s*[•|,])", text)
    if censor:
        details["censor"] = censor.group(1)

    return details


def fetch_movies_for_city(city_slug: str, max_movies: int = 18) -> list[dict[str, Any]]:
    """Scrape Now Showing movies for a city from BookMyShow and enrich metadata."""
    url = f"https://in.bookmyshow.com/explore/movies-{city_slug}"
    resp = requests.get(url, headers={"User-Agent": UA}, timeout=15)
    resp.raise_for_status()

    movies_by_code: dict[str, dict[str, str]] = {}

    # 1. Extract from JSON-LD ItemList
    for raw_ld in re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', resp.text, re.S
    ):
        try:
            obj = json.loads(raw_ld)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("@type") == "ItemList":
            for el in obj.get("itemListElement", []):
                item_url = el.get("url", "")
                m = re.search(r"/movies/([^/]+)/(ET\d+)", item_url)
                if m:
                    slug, code = m.group(1), m.group(2)
                    movies_by_code[code] = {
                        "eventCode": code,
                        "slug": slug,
                        "title": html_lib.unescape(el.get("name", slug)),
                        "url": item_url,
                    }

    # 2. Extract from SSR <a> movie cards (captures movies beyond top 10 in ItemList)
    soup = BeautifulSoup(resp.text, "html.parser")
    for a in soup.find_all("a", href=re.compile(r"/movies/[^/]+/ET\d+")):
        href = a.get("href", "")
        m = re.search(r"/movies/([^/]+)/(ET\d+)", href)
        if not m:
            continue
        slug, code = m.group(1), m.group(2)
        if code in movies_by_code:
            continue
        label = a.get_text(" ", strip=True) or slug.replace("-", " ").title()
        movies_by_code[code] = {
            "eventCode": code,
            "slug": slug,
            "title": html_lib.unescape(label),
            "url": f"https://in.bookmyshow.com/{city_slug}/movies/{slug}/{code}",
        }

    raw_list = list(movies_by_code.values())[:max_movies]
    if not raw_list:
        return []

    # 3. Enrich movie cards in parallel for posters, banners, trailers, genres
    enriched: list[dict[str, Any]] = []

    def _enrich(item: dict[str, str]) -> dict[str, Any]:
        try:
            det = fetch_movie_details(city_slug, item["slug"], item["eventCode"])
            if not det.get("title"):
                det["title"] = item["title"]
            return det
        except Exception:
            return {
                "eventCode": item["eventCode"],
                "slug": item["slug"],
                "bmsUrl": item["url"],
                "title": item["title"],
                "posterUrl": "",
                "bannerUrl": "",
                "trailerId": "",
                "genres": [],
                "languages": [],
                "duration": "",
                "description": "",
                "censor": "",
                "releaseDate": "",
            }

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        enriched = list(pool.map(_enrich, raw_list))

    # Deduplicate format variants that share identical movie title if desired?
    # Keep distinct event codes but merge format tags onto primary or keep unique titles cleanly:
    deduped: list[dict[str, Any]] = []
    seen_titles: set[str] = set()
    for mv in enriched:
        key = mv["title"].strip().lower()
        if key not in seen_titles:
            seen_titles.add(key)
            deduped.append(mv)
    return deduped


def fetch_showtimes(
    event_code: str,
    region_code: str,
    date_code: str | None = None,
) -> dict[str, Any]:
    """Fetch real-time theaters, formats/languages, dates, and showtimes from BookMyShow."""
    if not date_code:
        date_code = dt.datetime.now().strftime("%Y%m%d")

    url = (
        "https://in.bookmyshow.com/api/movies-data/showtimes-by-event"
        f"?appCode=WEB&venueCode=&eventCode={event_code}"
        f"&regionCode={region_code}&dateCode={date_code}&isDesktop=true"
    )
    resp = requests.get(url, headers=_bms_api_headers(region_code), timeout=15)
    resp.raise_for_status()
    payload = resp.json()

    show_details = payload.get("ShowDetails") or []
    active_detail = show_details[0] if show_details else {}
    event_meta = active_detail.get("Event", {})
    raw_venues = active_detail.get("Venues", [])

    # Parse available format/language variants (ChildEvents)
    child_events = []
    for ce in event_meta.get("ChildEvents", []):
        child_events.append(
            {
                "eventCode": ce.get("EventCode", ""),
                "language": ce.get("EventLang", ""),
                "dimension": ce.get("EventDimension", "2D"),
                "name": ce.get("EventName", ""),
                "censor": ce.get("EventCensor", ""),
            }
        )

    # Parse dates strip
    dates = []
    for d in payload.get("ShowDatesArray", []):
        dates.append(
            {
                "dateCode": d.get("DateCode", ""),
                "dispDate": d.get("DispDate", ""),
                "day": d.get("Day", ""),
                "date": d.get("Date", ""),
                "month": d.get("Month", ""),
                "isDisabled": bool(d.get("isDisabled", False)),
            }
        )

    # Parse venues & showtimes
    venues = []
    for v in raw_venues:
        showtimes = []
        for st in v.get("ShowTimes", []):
            avail_code = str(st.get("AvailStatus", "3"))
            avail_label, avail_color = _AVAIL_STATUS_MAP.get(
                avail_code, ("Available", "#22c55e")
            )
            cats = []
            for cat in st.get("Categories", []):
                cats.append(
                    {
                        "priceCode": cat.get("PriceCode", ""),
                        "areaCatCode": cat.get("AreaCatCode", ""),
                        "priceDesc": (cat.get("PriceDesc") or "").strip(),
                        "curPrice": float(cat.get("CurPrice") or 0),
                        "seatsAvail": int(cat.get("SeatsAvail") or 0),
                        "maxSeats": int(cat.get("MaxSeats") or 0),
                        "percentAvail": int(cat.get("PercentAvail") or 0),
                        "maxTickets": int(cat.get("intCategoryMaxTickets") or 10),
                    }
                )
            showtimes.append(
                {
                    "sessionId": str(st.get("SessionId", "")),
                    "eventCode": st.get("EventCode", event_code),
                    "showTime": st.get("ShowTime", ""),
                    "showTimeCode": st.get("ShowTimeCode", ""),
                    "showDateCode": st.get("ShowDateCode", active_detail.get("Date", date_code)),
                    "showDateTime": st.get("ShowDateTime", ""),
                    "cutOffDateTime": st.get("CutOffDateTime", ""),
                    "availStatus": avail_code,
                    "availLabel": avail_label,
                    "availColor": avail_color,
                    "minPrice": float(st.get("MinPrice") or 0),
                    "maxPrice": float(st.get("MaxPrice") or 0),
                    "isAtmos": st.get("IsAtmosEnabled", "N") == "Y",
                    "subtitle": st.get("SessionSubTitleAcronym", ""),
                    "subtitleFull": st.get("SessionSubTitle", ""),
                    "coupleSeats": st.get("CoupleSeats", "N"),
                    "attributes": st.get("Attributes", ""),
                    "timeFilters": st.get("ApplicableTimeFilters", []),
                    "categories": cats,
                }
            )

        venues.append(
            {
                "venueCode": v.get("VenueCode", ""),
                "venueName": v.get("VenueName", ""),
                "venueAddress": v.get("VenueAddress", ""),
                "subRegion": v.get("SubRegionName", ""),
                "lat": v.get("VenueLatitude", ""),
                "lon": v.get("VenueLongitude", ""),
                "mTicket": v.get("VenueMTicket", "N") == "Y",
                "fnb": v.get("VenueFnb", "N") == "Y",
                "cancellation": v.get("IsCancellationAllowed", "N") == "Y",
                "showtimes": showtimes,
            }
        )

    return {
        "activeDateCode": active_detail.get("Date", date_code),
        "eventTitle": event_meta.get("EventTitle", ""),
        "childEvents": child_events,
        "dates": dates,
        "venues": venues,
    }


def _decrypt_bms_seat_data(encrypted_b64: str) -> str:
    """Decrypt BookMyShow GETSEATLAYOUT AES-256-CBC payload."""
    ct = base64.b64decode(encrypted_b64)
    cipher = Cipher(algorithms.AES(_BMS_SEAT_KEY), modes.CBC(b"\x00" * 16))
    decryptor = cipher.decryptor()
    padded = decryptor.update(ct) + decryptor.finalize()
    unpadder = padding.PKCS7(128).unpadder()
    pt = unpadder.update(padded) + unpadder.finalize()
    return pt.decode("utf-8", errors="replace")


def parse_bms_seat_string(
    raw_str: str,
    categories: list[dict[str, Any]] | None = None,
    format_label: str = "2D",
) -> dict[str, Any]:
    """Parse decrypted BookMyShow `areaInfo||rowInfo` string into structured 2D+3D layout."""
    if "||" not in raw_str:
        raise BookMyShowScraperError("Unexpected BookMyShow seat layout format.")

    area_part, row_part = raw_str.split("||", 1)

    cat_by_code = {
        str(c.get("areaCatCode", "")).strip(): c for c in (categories or [])
    }

    areas: list[dict[str, Any]] = []
    area_by_id: dict[str, dict[str, Any]] = {}
    for seg in area_part.split("|"):
        if not seg.strip():
            continue
        parts = seg.split(":")
        desc = parts[0].strip() if len(parts) > 0 else "Standard"
        area_id = parts[1].strip() if len(parts) > 1 else "A"
        area_code = parts[2].strip() if len(parts) > 2 else ""
        area_num = parts[3].strip() if len(parts) > 3 else ""

        cat_info = cat_by_code.get(area_code, {})
        price = float(cat_info.get("curPrice") or 0)
        price_desc = cat_info.get("priceDesc") or desc
        area_obj = {
            "areaId": area_id,
            "areaCode": area_code,
            "areaNumber": area_num,
            "areaDescription": price_desc,
            "price": price,
            "priceCode": cat_info.get("priceCode", ""),
        }
        areas.append(area_obj)
        area_by_id[area_id] = area_obj

    rows: list[dict[str, Any]] = []
    total_seats = 0
    available_seats = 0
    sold_seats = 0

    for row_idx, seg in enumerate(x for x in row_part.split("|") if x.strip()):
        tokens = seg.split(":")
        row_id = tokens[0].strip() if len(tokens) > 0 else "0"
        row_label = tokens[1].strip() if len(tokens) > 1 else ""
        seat_tokens = tokens[2:]

        # First token is often area+000 metadata (e.g. A000) when row has seats
        if seat_tokens and re.match(r"^[A-Za-z]000$", seat_tokens[0]):
            seat_tokens = seat_tokens[1:]

        cells: list[dict[str, Any]] = []
        row_area_id = ""
        row_has_seat = False

        for col_idx, tok in enumerate(seat_tokens):
            if not tok or len(tok) < 2:
                cells.append({"kind": "aisle", "colIdx": col_idx})
                continue

            main_part, *rest = tok.split("+")
            area_id = main_part[0]
            try:
                status_code = int(main_part[1])
            except ValueError:
                status_code = 0

            seat_num = main_part[2:]
            cinema_seat_num = rest[0] if rest and rest[0] not in ("0", "00", "") else ""
            display_num = cinema_seat_num or seat_num.lstrip("0") or seat_num

            if not row_area_id:
                row_area_id = area_id

            if status_code == 0 or not row_label:
                cells.append({"kind": "aisle", "colIdx": col_idx, "areaId": area_id})
                continue

            row_has_seat = True
            status_str = _SEAT_STATUS_MAP.get(status_code, "available")
            area_meta = area_by_id.get(area_id, {})
            seat_label = f"{row_label}{display_num}"
            # Unique key handles theaters that reuse row labels across tiers
            seat_key = f"{area_id}:{row_idx}:{col_idx}:{seat_label}"

            total_seats += 1
            if status_str in ("available", "bestseller", "accessible", "companion"):
                available_seats += 1
            elif status_str == "sold":
                sold_seats += 1

            cells.append(
                {
                    "kind": "seat",
                    "seatKey": seat_key,
                    "label": seat_label,
                    "rowLabel": row_label,
                    "seatNumber": display_num,
                    "rawSeatNumber": seat_num,
                    "colIdx": col_idx,
                    "rowIdx": row_idx,
                    "areaId": area_id,
                    "areaName": area_meta.get("areaDescription", "Standard"),
                    "price": area_meta.get("price", 0.0),
                    "statusCode": status_code,
                    "status": status_str,
                }
            )

        is_spacer = (not row_label) or (not row_has_seat)
        area_meta = area_by_id.get(row_area_id, {})
        rows.append(
            {
                "rowIdx": row_idx,
                "rowId": row_id,
                "rowLabel": row_label,
                "areaId": row_area_id,
                "areaName": area_meta.get("areaDescription", ""),
                "price": area_meta.get("price", 0.0),
                "isSpacer": is_spacer,
                "cells": cells,
            }
        )

    parsed = {
        "areas": areas,
        "rows": rows,
        "stats": {
            "totalSeats": total_seats,
            "availableSeats": available_seats,
            "soldSeats": sold_seats,
        },
    }
    return enrich_layout_with_pov(parsed, format_label=format_label)


def fetch_seat_layout(
    venue_code: str,
    session_id: str,
    categories: list[dict[str, Any]] | None = None,
    couple_seats: str = "N",
    format_label: str = "2D",
) -> dict[str, Any]:
    """Fetch and decrypt real-time BookMyShow seat layout & availability."""
    payload = {
        "strAppCode": "WEB",
        "lngTransactionIdentifier": "0",
        "strCommand": "GETSEATLAYOUT",
        "strVenueCode": venue_code,
        "strParam1": str(session_id),
        "strParam2": "WEB",
        "strParam3": "",
        "strParam4": "",
        "strParam5": "Y",
        "strParam6": "",
        "strParam7": couple_seats or "N",
        "strParam8": "",
        "strParam9": "",
        "strParam10": "",
        "strFormat": "json",
    }
    headers = {
        "User-Agent": UA,
        "Origin": "https://in.bookmyshow.com",
        "Referer": "https://in.bookmyshow.com/",
    }
    resp = requests.post(
        "https://services-in.bookmyshow.com/doTrans.aspx",
        data=payload,
        headers=headers,
        timeout=15,
    )
    resp.raise_for_status()
    bms = resp.json().get("BookMyShow", {})
    if str(bms.get("blnSuccess", "false")).lower() != "true":
        msg = bms.get("strException") or "BookMyShow did not return a seat layout for this showtime."
        raise BookMyShowScraperError(msg)

    sdata = bms.get("strData", "")
    if not sdata or not isinstance(sdata, str):
        raise BookMyShowScraperError("Empty encrypted seat layout returned by BookMyShow.")

    decrypted = _decrypt_bms_seat_data(sdata)
    return parse_bms_seat_string(
        decrypted, categories=categories, format_label=format_label
    )
