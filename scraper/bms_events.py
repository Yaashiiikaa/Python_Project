"""Live BookMyShow scraper for Sports/Stadiums, Concerts/Events, and Plays.

Fetches real-time data from BookMyShow's live-events pages and APIs:
- Category listings: in.bookmyshow.com/explore/{events|sports|plays}-{city_slug}
- Event & venue metadata: in.bookmyshow.com/api/le/events/info/{event_code}
- Pricing tiers & stands: in.bookmyshow.com/api/le/seatLayout/showinfo
- Aerial stadium / venue geometry: in.bookmyshow.com/api/le/layoutDrawing
- Live seat availability per zone: in.bookmyshow.com/api/le/v1/seatLayout
"""

from __future__ import annotations

import concurrent.futures
import html as html_lib
import json
import math
import re
import uuid
from typing import Any

import requests
from bs4 import BeautifulSoup

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)


class EventScraperError(RuntimeError):
    """Raised when a BookMyShow live-event or stadium API call fails."""


def _le_headers() -> dict[str, str]:
    return {
        "User-Agent": UA,
        "Accept": "application/json, text/plain, */*",
        "x-app-code": "WEB",
        "x-platform-code": "WEB",
        "x-bms-id": str(uuid.uuid4()),
        "Origin": "https://in.bookmyshow.com",
        "Referer": "https://in.bookmyshow.com/",
    }


def _strip_html(raw: str) -> str:
    if not raw:
        return ""
    txt = BeautifulSoup(raw, "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", txt).strip()


def _extract_yt_id(url: str) -> str:
    if not url:
        return ""
    m = re.search(r"(?:v=|youtu\.be/|embed/)([A-Za-z0-9_-]{6,})", url)
    return m.group(1) if m else ""


def fetch_event_details(event_code: str) -> dict[str, Any]:
    """Fetch detailed live event, venues, dates, and sessions via api/le/events/info."""
    url = f"https://in.bookmyshow.com/api/le/events/info/{event_code}"
    resp = requests.get(url, headers=_le_headers(), timeout=12)
    resp.raise_for_status()
    data = resp.json().get("data", {})
    ei = data.get("eventInfo", {})

    # Banner & trailer
    banners = ei.get("banner", {}).get("desktop", []) or []
    banner_url = ""
    trailer_id = ""
    for b in banners:
        if b.get("type") == "image" and b.get("src") and not banner_url:
            banner_url = b["src"]
        if b.get("videoUrl") and not trailer_id:
            trailer_id = _extract_yt_id(b["videoUrl"])

    if not banner_url:
        weblist = ei.get("banner", {}).get("webListing", []) or []
        if weblist:
            banner_url = weblist[0].get("src", "")

    # Description from ABOUT_THE_EVENT widget
    desc = ""
    about_cards = ei.get("widgets", {}).get("ABOUT_THE_EVENT", {}).get("cards", [])
    for c in about_cards:
        for t in c.get("text", []) if isinstance(c, dict) else []:
            txt = _strip_html(t.get("text", ""))
            if txt:
                desc = txt
                break
        if desc:
            break

    # Venues flattened across cities
    venues_map: dict[str, dict[str, Any]] = {}
    for city_name, city_venues in (data.get("venueInfo") or {}).items():
        if not isinstance(city_venues, dict):
            continue
        for v_code, v_obj in city_venues.items():
            venues_map[v_code] = {
                "venueCode": v_obj.get("VenueCode", v_code),
                "venueName": v_obj.get("VenueName", ""),
                "venueAddress": v_obj.get("VenueAddress", ""),
                "city": v_obj.get("location", city_name),
                "venueType": v_obj.get("VenueType", ""),
            }

    # Sessions
    sessions: list[dict[str, Any]] = []
    for s in data.get("sessionsInfo") or []:
        vc = s.get("venueCode", "")
        v_meta = venues_map.get(vc, {})
        raw_date = str(s.get("date", ""))
        raw_time = str(s.get("time", ""))
        disp_date = raw_date
        if len(raw_date) == 8:
            disp_date = f"{raw_date[6:8]}/{raw_date[4:6]}/{raw_date[0:4]}"
        disp_time = raw_time
        if len(raw_time) == 4 and raw_time.isdigit():
            hh, mm = int(raw_time[:2]), int(raw_time[2:])
            ampm = "AM" if hh < 12 else "PM"
            h12 = hh % 12 or 12
            disp_time = f"{h12:02d}:{mm:02d} {ampm}"

        sessions.append(
            {
                "sessionId": str(s.get("sessionID", "")),
                "venueCode": vc,
                "venueName": v_meta.get("venueName", vc),
                "venueAddress": v_meta.get("venueAddress", ""),
                "city": v_meta.get("city", ""),
                "dateCode": raw_date,
                "dispDate": disp_date,
                "timeCode": raw_time,
                "dispTime": disp_time,
            }
        )

    seating = data.get("seating", {}) or {}
    slug = ei.get("slug", "")
    go_live = " ".join(ei.get("goLiveDate", []) or [])
    price_info = ei.get("price", {}) or {}
    min_price = price_info.get("minPrice") or price_info.get("amount") or ""

    return {
        "eventCode": ei.get("eventCode", event_code),
        "title": html_lib.unescape(ei.get("title", event_code)),
        "slug": slug,
        "bannerUrl": banner_url,
        "trailerId": trailer_id,
        "genres": ei.get("genreForAnalytics", []) or [],
        "description": desc,
        "goLiveDate": go_live,
        "minPrice": min_price,
        "layoutFlow": seating.get("layoutFlow", ""),
        "availableFlows": ei.get("availableFlows", []) or [],
        "venues": list(venues_map.values()),
        "sessions": sessions,
        "bmsUrl": f"https://in.bookmyshow.com/events/{slug}/{event_code}" if slug else f"https://in.bookmyshow.com/events/{event_code}",
    }


def fetch_events_for_city(
    city_slug: str,
    category: str = "events",
    max_items: int = 16,
) -> list[dict[str, Any]]:
    """Scrape live Events, Sports/Stadiums, or Plays for a city from BookMyShow."""
    cat = category if category in ("events", "sports", "plays") else "events"
    url = f"https://in.bookmyshow.com/explore/{cat}-{city_slug}"
    resp = requests.get(url, headers={"User-Agent": UA}, timeout=15)
    resp.raise_for_status()

    items_by_code: dict[str, dict[str, Any]] = {}

    # 1. JSON-LD ItemList
    for raw_ld in re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', resp.text, re.S
    ):
        try:
            obj = json.loads(raw_ld)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and obj.get("@type") == "ItemList":
            for el in obj.get("itemListElement", []):
                item_obj = el.get("item", {}) if isinstance(el.get("item"), dict) else {}
                item_url = el.get("url") or item_obj.get("url") or ""
                m = re.search(r"/(events|sports|plays)/([^/]+)/([A-Za-z0-9]+)$", item_url.split("?")[0])
                if not m:
                    continue
                ev_type, slug, code = m.group(1), m.group(2), m.group(3)
                loc = item_obj.get("location", {}) if isinstance(item_obj.get("location"), dict) else {}
                items_by_code[code] = {
                    "eventCode": code,
                    "category": ev_type,
                    "slug": slug,
                    "title": html_lib.unescape(el.get("name") or item_obj.get("name") or slug),
                    "url": item_url,
                    "image": item_obj.get("image", ""),
                    "venueName": loc.get("name", ""),
                    "startDate": item_obj.get("startDate", ""),
                }

    # 2. HTML <a> cards fallback
    soup = BeautifulSoup(resp.text, "html.parser")
    for a in soup.find_all("a", href=re.compile(r"/(events|sports|plays)/[^/]+/[A-Za-z0-9]+")):
        href = (a.get("href") or "").split("?")[0]
        m = re.search(r"/(events|sports|plays)/([^/]+)/([A-Za-z0-9]+)$", href)
        if not m:
            continue
        ev_type, slug, code = m.group(1), m.group(2), m.group(3)
        if code in items_by_code:
            continue
        title = a.get_text(" ", strip=True) or slug.replace("-", " ").title()
        full_url = href if href.startswith("http") else f"https://in.bookmyshow.com{href}"
        items_by_code[code] = {
            "eventCode": code,
            "category": ev_type,
            "slug": slug,
            "title": html_lib.unescape(title),
            "url": full_url,
            "image": "",
            "venueName": "",
            "startDate": "",
        }

    raw_list = list(items_by_code.values())[:max_items]
    if not raw_list:
        return []

    def _enrich(entry: dict[str, Any]) -> dict[str, Any]:
        try:
            det = fetch_event_details(entry["eventCode"])
            det["category"] = entry["category"]
            det["bmsUrl"] = entry["url"]
            if not det.get("bannerUrl") and entry.get("image"):
                det["bannerUrl"] = entry["image"]
            if not det.get("venues") and entry.get("venueName"):
                det["venues"] = [{"venueCode": "", "venueName": entry["venueName"], "venueAddress": "", "city": ""}]
            return det
        except Exception:
            return {
                "eventCode": entry["eventCode"],
                "category": entry["category"],
                "title": entry["title"],
                "slug": entry["slug"],
                "bannerUrl": entry.get("image", ""),
                "trailerId": "",
                "genres": [],
                "description": "",
                "goLiveDate": entry.get("startDate", ""),
                "minPrice": "",
                "layoutFlow": "",
                "availableFlows": [],
                "venues": [{"venueCode": "", "venueName": entry.get("venueName", ""), "venueAddress": "", "city": ""}]
                if entry.get("venueName")
                else [],
                "sessions": [],
                "bmsUrl": entry["url"],
            }

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        enriched = list(pool.map(_enrich, raw_list))
    return enriched


def _infer_tier_level(name: str, radial_norm: float, is_stadium: bool) -> tuple[int, float]:
    """Infer stadium/balcony deck level and elevation in meters from stand name & position."""
    upper_nm = (name or "").upper()
    if any(k in upper_nm for k in ("L3", "LEVEL 3", "LEVEL-3", "UPPER", "BALCONY", "ROOF", "GALLERY", "TOP")):
        return 3, 16.5 if is_stadium else 9.0
    if any(k in upper_nm for k in ("L2", "LEVEL 2", "LEVEL-2", "MID", "GRAND", "DRESS CIRCLE", "CLUB", "TERRACE")):
        return 2, 10.5 if is_stadium else 5.2
    if any(k in upper_nm for k in ("BOX", "LOUNGE", "HOSPITALITY", "SUITE", "PAVILION", "VIP", "PRESIDENT")):
        return 2, 11.5 if is_stadium else 5.8
    if any(k in upper_nm for k in ("FANPIT", "FLOOR", "STANDING", "FRONT", "PIT")):
        return 1, 0.4
    # Default lower bowl scaled gently by distance from center
    base_y = 3.2 + radial_norm * (4.5 if is_stadium else 2.2)
    return 1, round(base_y, 2)


def _compute_arena_pov_score(
    *,
    is_stadium: bool,
    x: float,
    y: float,
    z: float,
    target_x: float,
    target_y: float,
    target_z: float,
    tier_level: int,
    max_dist: float,
) -> dict[str, Any]:
    """Compute optical POV score (0-100) for a stadium stand or event zone."""
    dx = x - target_x
    dy = y - target_y
    dz = z - target_z
    dist = math.sqrt(dx * dx + dy * dy + dz * dz)
    horiz_dist = max(1.0, math.sqrt(dx * dx + dz * dz))
    elev_angle = math.degrees(math.atan2(y - target_y, horiz_dist))

    if is_stadium:
        # Cricket/Sports stadium: straight-behind-bowler / pavilion views (small |dx|) score highest,
        # mid-tier height (12-26 deg downward angle) gives the clearest tactical field view!
        norm_dist = dist / max(max_dist, 20.0)
        dist_score = 42.0 * math.exp(-(((norm_dist - 0.56) / 0.38) ** 2))
        # Straight-on pitch sightline (z axis) vs square-of-wicket
        az = abs(math.degrees(math.atan2(abs(dx), max(abs(dz), 1.0))))
        # Behind bowler (0-25 deg) or square covers (65-90 deg) are both iconic, slight bonus for straight pitch view
        angle_score = 32.0 - 12.0 * math.sin(math.radians(az)) ** 2
        # Elevation comfort: 10 to 24 deg downward gaze is prime
        elev_err = abs(elev_angle - 16.0) / 14.0
        elev_score = 26.0 * math.exp(-(elev_err ** 2))
        total = int(round(max(38, min(98, dist_score + angle_score + elev_score))))
        if total >= 88:
            lbl = "Prime Pitch View"
        elif total >= 76:
            lbl = "Great Stand View"
        elif total >= 64:
            lbl = "Good Bowl View"
        else:
            lbl = "Upper / Corner View"
    else:
        # Concert / Stage / Theatre: distance & off-axis angle relative to stage focal point
        front_dz = max(3.0, abs(z - target_z))
        az = abs(math.degrees(math.atan2(abs(dx), front_dz)))
        norm_dist = dist / max(max_dist, 15.0)
        center_score = 40.0 * math.exp(-((az / 32.0) ** 2))
        dist_score = 36.0 * math.exp(-(((norm_dist - 0.42) / 0.40) ** 2))
        elev_score = 24.0 * math.exp(-(((elev_angle - 9.0) / 15.0) ** 2))
        total = int(round(max(40, min(98, center_score + dist_score + elev_score))))
        if total >= 88:
            lbl = "Front Center Stage"
        elif total >= 76:
            lbl = "Great Stage View"
        elif total >= 64:
            lbl = "Good Arena View"
        else:
            lbl = "Side / Balcony View"

    return {
        "score": total,
        "label": lbl,
        "distanceM": round(dist, 1),
        "elevAngleDeg": round(elev_angle, 1),
        "tierLevel": tier_level,
    }


def _parse_stand_seat_rows(seats_desc: str) -> list[dict[str, Any]]:
    """Parse BMS v1/seatLayout stand row string like 'BBB(146-158),XX(124-125,128)'."""
    if not seats_desc:
        return []
    rows: list[dict[str, Any]] = []
    for match in re.finditer(r"([A-Za-z0-9]+)\(([^)]+)\)", seats_desc):
        row_lbl = match.group(1)
        tokens = match.group(2).split(",")
        seat_nums: list[str] = []
        for tok in tokens:
            tok = tok.strip()
            if "-" in tok:
                parts = tok.split("-", 1)
                try:
                    s_a, s_b = int(parts[0]), int(parts[1])
                    step = 1 if s_b >= s_a else -1
                    for n in range(s_a, s_b + step, step):
                        seat_nums.append(str(n))
                        if len(seat_nums) >= 18:
                            break
                except ValueError:
                    seat_nums.append(tok)
            elif tok:
                seat_nums.append(tok)
            if len(seat_nums) >= 18:
                break
        if seat_nums:
            rows.append({"row": row_lbl, "seats": seat_nums})
        if len(rows) >= 12:
            break
    return rows


def fetch_event_venue_layout(
    *,
    event_code: str,
    venue_code: str,
    session_id: str,
    category: str = "events",
    event_title: str = "",
) -> dict[str, Any]:
    """Fetch live BookMyShow stands/zones, aerial polygons, and availability for a stadium or event."""
    headers = _le_headers()

    # 1. Showinfo: price categories, stand/zone names, sold-out flags
    r_info = requests.get(
        f"https://in.bookmyshow.com/api/le/seatLayout/showinfo"
        f"?venueCode={venue_code}&sessionID={session_id}&eventCode={event_code}",
        headers=headers,
        timeout=12,
    )
    if r_info.status_code != 200:
        raise EventScraperError(f"Could not load venue pricing/zones (HTTP {r_info.status_code}).")
    info_data = r_info.json().get("data", {})
    detail = info_data.get("detail", {})

    cat_meta: dict[str, dict[str, Any]] = {}
    for price_str, cats in detail.items():
        if not isinstance(cats, dict):
            continue
        for cat_id, obj in cats.items():
            raw_desc = (obj.get("PriceDescription") or cat_id).strip()
            # Clean trailing "(₹1000.00)" from description
            clean_name = re.sub(r"\s*\([^)]*₹[^)]*\)\s*$", "", raw_desc).strip() or raw_desc
            price_val = float(obj.get("price") or price_str or 0)
            cat_meta[cat_id] = {
                "catId": cat_id,
                "name": clean_name,
                "price": price_val,
                "priceCode": obj.get("PriceCode", ""),
                "isSoldOut": bool(obj.get("isSoldOut", False)) or obj.get("SeatsAvail", "Y") == "N",
                "hasSeatLayout": obj.get("SeatLayout", "N") == "Y",
            }

    if not cat_meta:
        raise EventScraperError("No live ticket zones or stands returned by BookMyShow for this session.")

    # 2. Live per-stand seat summary (for stadiums / aerial venues)
    stand_seats_summary: dict[str, str] = {}
    try:
        r_sl = requests.get(
            f"https://in.bookmyshow.com/api/le/v1/seatLayout"
            f"?eventCode={event_code}&venueCode={venue_code}&sessionID={session_id}"
            f"&category=&appCode=WEB&appVersion=0&isVistaEvent=false",
            headers=headers,
            timeout=10,
        )
        if r_sl.status_code == 200:
            for row_str in r_sl.json().get("data", {}).get("data", []) or []:
                if isinstance(row_str, str) and "|" in row_str:
                    cid, seats_desc = row_str.split("|", 1)
                    if seats_desc.strip():
                        stand_seats_summary[cid.strip()] = seats_desc.strip()
    except Exception:
        pass

    # 3. Aerial polygon drawing (stands/sections)
    base_drawing = None
    try:
        r_draw = requests.get(
            f"https://in.bookmyshow.com/api/le/layoutDrawing"
            f"?venueID={venue_code.lower()}&eventID={event_code.lower()}"
            f"&sessionID={session_id.lower()}&filters=seatLayout.data.base",
            headers=headers,
            timeout=12,
        )
        if r_draw.status_code == 200:
            base_drawing = r_draw.json().get("data", {}).get("seatLayout", {}).get("data", {}).get("base")
    except Exception:
        base_drawing = None

    is_stadium = category == "sports"
    zones: list[dict[str, Any]] = []

    if base_drawing and (base_drawing.get("action", {}).get("path", {}).get("items")):
        size = base_drawing.get("size", {})
        bw = float(size.get("width") or 800.0)
        bh = float(size.get("height") or 600.0)
        items = base_drawing["action"]["path"]["items"]
        texts = base_drawing.get("others", {}).get("text", {}).get("items", []) or []

        # Detect whether there is a STAGE label (theatre/concert) vs 360-degree stadium bowl
        stage_pos = None
        for t in texts:
            if "STAGE" in str(t.get("txt", "")).upper():
                stage_pos = (float(t.get("x", bw / 2)), float(t.get("y", bh * 0.15)))
                break
        if stage_pos and category != "sports":
            is_stadium = False

        # Group polygon items by category ID (some categories have 1+ bays/shapes)
        scale_w = 136.0 if is_stadium else 48.0
        scale_h = scale_w * (bh / max(bw, 1.0))

        # Target focal point in 3D meters: pitch center (0, 0, 0) for stadium, or stage center for theatre
        if is_stadium:
            target_x, target_y, target_z = 0.0, 0.5, 0.0
            origin_2d_x, origin_2d_y = bw / 2.0, bh / 2.0
        else:
            sx2d, sy2d = stage_pos if stage_pos else (bw / 2.0, bh * 0.16)
            origin_2d_x, origin_2d_y = bw / 2.0, bh / 2.0
            target_x = ((sx2d - origin_2d_x) / bw) * scale_w
            target_y = 2.0
            target_z = ((sy2d - origin_2d_y) / bh) * scale_h

        by_cat: dict[str, list[dict[str, Any]]] = {}
        for it in items:
            cid = str(it.get("cat") or it.get("id") or "")
            if cid:
                by_cat.setdefault(cid, []).append(it)

        max_r = max(scale_w, scale_h) * 0.52

        for cid, meta in cat_meta.items():
            poly_list = by_cat.get(cid, [])
            if not poly_list:
                continue
            # Compute combined centroid & simplified 2D polygon rings
            xs, ys = [], []
            polygons_2d = []
            for p_item in poly_list:
                ctr = p_item.get("center", {})
                if ctr:
                    xs.append(float(ctr.get("x", bw / 2)))
                    ys.append(float(ctr.get("y", bh / 2)))
                raw_pts = p_item.get("pts", []) or []
                ring = []
                for pt in raw_pts:
                    if isinstance(pt, (list, tuple)) and len(pt) >= 2:
                        ring.append([round(float(pt[0]), 2), round(float(pt[1]), 2)])
                if ring:
                    polygons_2d.append(ring)

            cx_2d = sum(xs) / len(xs) if xs else bw / 2.0
            cy_2d = sum(ys) / len(ys) if ys else bh / 2.0

            x3d = round(((cx_2d - origin_2d_x) / bw) * scale_w, 2)
            z3d = round(((cy_2d - origin_2d_y) / bh) * scale_h, 2)
            radial = math.sqrt((x3d - target_x) ** 2 + (z3d - target_z) ** 2)
            radial_norm = min(1.0, radial / max(max_r, 1.0))

            tier_lvl, y3d = _infer_tier_level(meta["name"], radial_norm, is_stadium)
            # Eye height inside stand
            eye_y = round(y3d + 1.35, 2)

            # Live availability check: if v1/seatLayout returned explicit rows for this stand, mark available
            live_rows = stand_seats_summary.get(cid, "")
            is_avail = (not meta["isSoldOut"]) or bool(live_rows)

            pov = _compute_arena_pov_score(
                is_stadium=is_stadium,
                x=x3d,
                y=eye_y,
                z=z3d,
                target_x=target_x,
                target_y=target_y,
                target_z=target_z,
                tier_level=tier_lvl,
                max_dist=max_r * 1.1,
            )

            zones.append(
                {
                    "zoneId": cid,
                    "name": meta["name"],
                    "price": meta["price"],
                    "priceCode": meta["priceCode"],
                    "isAvailable": is_avail,
                    "liveSeatsPreview": live_rows[:120],
                    "seatRows": _parse_stand_seat_rows(live_rows),
                    "center2d": {"x": round(cx_2d, 2), "y": round(cy_2d, 2)},
                    "polygons2d": polygons_2d,
                    "x": x3d,
                    "y": y3d,
                    "eyeY": eye_y,
                    "z": z3d,
                    "tierLevel": tier_lvl,
                    "pov": pov,
                }
            )

        # Include any non-polygon categories from showinfo too
        placed_ids = {z["zoneId"] for z in zones}
        extra_cats = [m for cid, m in cat_meta.items() if cid not in placed_ids]
        for idx, meta in enumerate(extra_cats):
            ang = (idx / max(len(extra_cats), 1)) * math.pi * 2
            r_dist = max_r * 0.72
            x3d = round(math.cos(ang) * r_dist, 2)
            z3d = round(math.sin(ang) * r_dist, 2)
            tier_lvl, y3d = _infer_tier_level(meta["name"], 0.7, is_stadium)
            eye_y = round(y3d + 1.35, 2)
            zones.append(
                {
                    "zoneId": meta["catId"],
                    "name": meta["name"],
                    "price": meta["price"],
                    "priceCode": meta["priceCode"],
                    "isAvailable": not meta["isSoldOut"],
                    "liveSeatsPreview": stand_seats_summary.get(meta["catId"], "")[:120],
                    "seatRows": _parse_stand_seat_rows(stand_seats_summary.get(meta["catId"], "")),
                    "center2d": {"x": bw / 2.0, "y": bh / 2.0},
                    "polygons2d": [],
                    "x": x3d,
                    "y": y3d,
                    "eyeY": eye_y,
                    "z": z3d,
                    "tierLevel": tier_lvl,
                    "pov": _compute_arena_pov_score(
                        is_stadium=is_stadium,
                        x=x3d,
                        y=eye_y,
                        z=z3d,
                        target_x=target_x,
                        target_y=target_y,
                        target_z=target_z,
                        tier_level=tier_lvl,
                        max_dist=max_r * 1.1,
                    ),
                }
            )

        title_u = (event_title or "").upper()
        sport_type = "football" if any(k in title_u for k in ("FC", "FOOTBALL", "SOCCER", "ISL", "FIFA")) else "cricket"
        arena_meta = {
            "mode": "stadium" if is_stadium else "concert_theatre",
            "sportType": sport_type,
            "hasAerialMap": True,
            "canvasWidth": bw,
            "canvasHeight": bh,
            "scaleW": scale_w,
            "scaleH": scale_h,
            "target": {"x": target_x, "y": target_y, "z": target_z},
            "fieldRadius": 36.0 if is_stadium else 12.0,
        }
    else:
        # Procedural 3D Concert / Event Arena Layout from BookMyShow showinfo zones (sorted highest price -> closest to stage)
        sorted_cats = sorted(cat_meta.values(), key=lambda c: (-c["price"], c["name"]))
        n = len(sorted_cats)
        target_x, target_y, target_z = 0.0, 4.2, -18.0
        for idx, meta in enumerate(sorted_cats):
            row_band = idx // 3
            col_slot = (idx % 3) - 1  # -1, 0, +1
            z3d = round(-4.0 + row_band * 7.2, 2)
            x3d = round(col_slot * (11.5 + row_band * 1.5), 2)
            tier_lvl, _ = _infer_tier_level(meta["name"], min(1.0, row_band / max(1, n // 3)), False)
            y3d = round(0.4 + row_band * 1.9, 2)
            eye_y = round(y3d + 1.85, 2)

            zones.append(
                {
                    "zoneId": meta["catId"],
                    "name": meta["name"],
                    "price": meta["price"],
                    "priceCode": meta["priceCode"],
                    "isAvailable": not meta["isSoldOut"],
                    "liveSeatsPreview": "",
                    "seatRows": [],
                    "center2d": None,
                    "polygons2d": [],
                    "x": x3d,
                    "y": y3d,
                    "eyeY": eye_y,
                    "z": z3d,
                    "tierLevel": tier_lvl,
                    "pov": _compute_arena_pov_score(
                        is_stadium=False,
                        x=x3d,
                        y=eye_y,
                        z=z3d,
                        target_x=target_x,
                        target_y=target_y,
                        target_z=target_z,
                        tier_level=tier_lvl,
                        max_dist=36.0,
                    ),
                }
            )

        arena_meta = {
            "mode": "concert_theatre",
            "sportType": "concert",
            "hasAerialMap": False,
            "canvasWidth": 800.0,
            "canvasHeight": 500.0,
            "scaleW": 56.0,
            "scaleH": 44.0,
            "target": {"x": target_x, "y": target_y, "z": target_z},
            "fieldRadius": 14.0,
        }

    # Sort zones cleanly by price descending then name
    zones.sort(key=lambda z: (-z["price"], z["name"]))
    avail_count = sum(1 for z in zones if z["isAvailable"])

    return {
        "arena": arena_meta,
        "zones": zones,
        "stats": {
            "totalZones": len(zones),
            "availableZones": avail_count,
            "soldOutZones": len(zones) - avail_count,
        },
    }
