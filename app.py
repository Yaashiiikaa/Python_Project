"""POV — Place of Views

Real-Time BookMyShow Ticket Booking & 3D Seat Perspective Web Application.
"""

from __future__ import annotations

import datetime as dt
import io
import uuid
from typing import Any

import qrcode
import streamlit as st

from components.arena_3d import render_pov_arena
from components.theater_3d import render_pov_theater
from db.mysql_client import (
    AuthValidationError,
    DatabaseError,
    authenticate_customer,
    get_customer_bookings,
    register_customer,
    save_booking,
    update_customer_profile,
)
from scraper.bms_client import (
    BookMyShowScraperError,
    fetch_image_as_data_uri,
    fetch_movies_for_city,
    fetch_regions,
    fetch_seat_layout,
    fetch_showtimes,
)
from scraper.bms_events import (
    EventScraperError,
    fetch_event_venue_layout,
    fetch_events_for_city,
)

st.set_page_config(
    page_title="POV · Place of Views — 3D Seat Perspective & Live Booking",
    page_icon="🎬",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ---------------------------------------------------------------------------
# Custom Dark Cinema Styling
# ---------------------------------------------------------------------------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [data-testid="stAppViewContainer"] {
    background-color: #07070c;
    background-image:
        radial-gradient(ellipse 80% 45% at 50% -10%, rgba(242, 76, 76, 0.14), transparent 70%),
        radial-gradient(ellipse 60% 35% at 85% 15%, rgba(56, 189, 248, 0.06), transparent 65%);
    color: #f3f4f8;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}
[data-testid="stHeader"] {
    background: transparent !important;
    height: 2.5rem !important;
}
.block-container {
    padding-top: 3.4rem !important;
    padding-bottom: 3rem !important;
    padding-left: 2rem !important;
    padding-right: 2rem !important;
    max-width: 1400px;
}
[data-testid="stHorizontalBlock"] {
    align-items: flex-start;
}
[data-testid="stVerticalBlockBorderWrapper"] {
    background: linear-gradient(135deg, rgba(19, 20, 30, 0.9), rgba(13, 14, 21, 0.95));
    border-color: rgba(255,255,255,0.08) !important;
    border-radius: 14px !important;
}
div[data-baseweb="select"] > div {
    min-height: 40px !important;
    border-radius: 10px !important;
    background-color: rgba(20, 21, 31, 0.88) !important;
    border-color: rgba(255,255,255,0.11) !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}
div[data-baseweb="select"] > div:hover {
    border-color: rgba(255,255,255,0.26) !important;
}
div[data-testid="stTextInput"] input {
    min-height: 40px !important;
    border-radius: 10px !important;
    background-color: rgba(20, 21, 31, 0.88) !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}
div[data-testid="stTextInput"] input:focus {
    border-color: rgba(242, 76, 76, 0.65) !important;
    box-shadow: 0 0 0 2px rgba(242, 76, 76, 0.18) !important;
}

/* Brand Banner */
.pov-brand-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 14px 20px;
    background: linear-gradient(135deg, rgba(24,25,36,0.86), rgba(13,14,21,0.92));
    backdrop-filter: blur(16px);
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 16px;
    box-shadow: 0 12px 36px rgba(0,0,0,0.35);
    margin-bottom: 16px;
}
.pov-logo {
    display: flex;
    align-items: center;
    gap: 11px;
}
.pov-logo-icon {
    width: 38px;
    height: 38px;
    border-radius: 10px;
    background: linear-gradient(135deg, #f24c4c, #ff7a59);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 19px;
    box-shadow: 0 6px 20px rgba(242, 76, 76, 0.35);
}
.pov-logo-text {
    display: flex;
    flex-direction: column;
}
.pov-logo-title {
    font-size: 18px;
    font-weight: 800;
    letter-spacing: -0.3px;
    color: #ffffff;
    line-height: 1.15;
}
.pov-logo-sub {
    font-size: 11.5px;
    color: #9398ad;
    font-weight: 500;
}
.live-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 5px 12px;
    border-radius: 999px;
    background: rgba(34, 197, 94, 0.12);
    border: 1px solid rgba(34, 197, 94, 0.35);
    color: #86efac;
    font-size: 11.5px;
    font-weight: 600;
}
.live-dot {
    width: 7px;
    height: 7px;
    border-radius: 50%;
    background: #22c55e;
    box-shadow: 0 0 8px #22c55e;
}

/* Movie Cards */
.movie-card {
    background: linear-gradient(180deg, #141520 0%, #0f1018 100%);
    border: 1px solid rgba(255,255,255,0.08);
    border-radius: 16px;
    overflow: hidden;
    transition: transform 0.26s cubic-bezier(0.22, 1, 0.36, 1), border-color 0.26s ease, box-shadow 0.26s ease;
    margin-bottom: 10px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.32);
}
.movie-card:hover {
    transform: translateY(-4px);
    border-color: rgba(242, 76, 76, 0.5);
    box-shadow: 0 16px 38px rgba(242, 76, 76, 0.14);
}
.movie-img-wrap {
    position: relative;
    overflow: hidden;
    aspect-ratio: 16 / 9;
    background: #181924;
}
.movie-img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    display: block;
    transition: transform 0.4s cubic-bezier(0.22, 1, 0.36, 1);
}
.movie-card:hover .movie-img {
    transform: scale(1.05);
}
.movie-scrim {
    position: absolute;
    inset: 0;
    background: linear-gradient(180deg, rgba(0,0,0,0) 45%, rgba(12,13,20,0.92) 100%);
    pointer-events: none;
}
.movie-censor-badge {
    position: absolute;
    top: 10px;
    right: 10px;
    padding: 3px 9px;
    border-radius: 999px;
    background: rgba(12, 13, 20, 0.78);
    backdrop-filter: blur(8px);
    border: 1px solid rgba(255,255,255,0.16);
    font-size: 10.5px;
    font-weight: 700;
    color: #f3f4f8;
}
.movie-body {
    padding: 12px 14px 14px;
}
.movie-title {
    font-size: 15px;
    font-weight: 700;
    color: #ffffff;
    margin-bottom: 4px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.movie-meta {
    font-size: 12px;
    color: #9aa0b8;
    height: 20px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}
.tag-row {
    display: flex;
    flex-wrap: nowrap;
    overflow: hidden;
    gap: 5px;
    margin-top: 8px;
    height: 24px;
    align-items: center;
}
.mini-tag {
    font-size: 10.5px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 999px;
    background: rgba(255,255,255,0.06);
    color: #d0d4e4;
}

/* Venue Card */
.venue-box {
    background: linear-gradient(135deg, rgba(20, 21, 31, 0.94), rgba(14, 15, 22, 0.96));
    border: 1px solid rgba(255,255,255,0.08);
    border-left: 3px solid #f24c4c;
    border-radius: 14px;
    padding: 14px 18px;
    margin-bottom: 10px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.25);
}
.venue-name {
    font-size: 15.5px;
    font-weight: 700;
    color: #ffffff;
}
.venue-addr {
    font-size: 12px;
    color: #8f95ab;
    margin-top: 2px;
}
.venue-badges {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 8px;
}
.v-badge {
    font-size: 11px;
    font-weight: 600;
    padding: 2px 9px;
    border-radius: 6px;
    background: rgba(56, 189, 248, 0.1);
    color: #7dd3fc;
    border: 1px solid rgba(56, 189, 248, 0.22);
}

/* Booking Summary Card */
.summary-card {
    background: #12131c;
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 14px;
    padding: 16px 18px;
}
.summary-row {
    display: flex;
    justify-content: space-between;
    font-size: 13px;
    color: #c7cbdb;
    padding: 5px 0;
}
.summary-total {
    display: flex;
    justify-content: space-between;
    font-size: 16px;
    font-weight: 800;
    color: #ffffff;
    border-top: 1px solid rgba(255,255,255,0.1);
    padding-top: 10px;
    margin-top: 8px;
}

/* Ticket Pass */
.ticket-pass {
    background: linear-gradient(145deg, #181927, #0e0f17);
    border: 1px solid rgba(242, 76, 76, 0.4);
    border-radius: 20px;
    padding: 26px;
    box-shadow: 0 24px 60px rgba(0,0,0,0.65);
}

/* Auth Welcome Banner */
.auth-hero {
    background: linear-gradient(135deg, rgba(242, 76, 76, 0.12), rgba(20, 21, 31, 0.85));
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 16px;
    padding: 18px 20px;
    margin-bottom: 14px;
}

/* Buttons override */
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #f24c4c, #d93636);
    border: none;
    color: #fff;
    font-weight: 700;
    border-radius: 10px;
    box-shadow: 0 6px 18px rgba(242, 76, 76, 0.28);
    transition: transform 0.18s cubic-bezier(0.22, 1, 0.36, 1), box-shadow 0.18s ease !important;
}
.stButton > button[kind="primary"]:hover {
    transform: translateY(-1px);
    box-shadow: 0 10px 24px rgba(242, 76, 76, 0.38);
}
.stButton > button {
    border-radius: 10px;
    font-weight: 600;
    transition: transform 0.16s ease, border-color 0.16s ease, background-color 0.16s ease !important;
}
</style>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------------
# Cached Live BookMyShow Fetchers
# ---------------------------------------------------------------------------
@st.cache_data(ttl=3600, show_spinner=False)
def cached_regions() -> list[dict[str, str]]:
    return fetch_regions()


@st.cache_data(ttl=300, show_spinner=False)
def cached_movies(city_slug: str) -> list[dict[str, Any]]:
    return fetch_movies_for_city(city_slug, max_movies=16)


@st.cache_data(ttl=120, show_spinner=False)
def cached_showtimes(event_code: str, region_code: str, date_code: str) -> dict[str, Any]:
    return fetch_showtimes(event_code, region_code, date_code)


@st.cache_data(ttl=45, show_spinner=False)
def cached_seat_layout(
    venue_code: str,
    session_id: str,
    categories_tuple: tuple[tuple[str, float, str], ...],
    couple_seats: str,
    format_label: str,
) -> dict[str, Any]:
    cats = [
        {"areaCatCode": a, "curPrice": p, "priceDesc": d}
        for a, p, d in categories_tuple
    ]
    return fetch_seat_layout(
        venue_code=venue_code,
        session_id=session_id,
        categories=cats,
        couple_seats=couple_seats,
        format_label=format_label,
    )


@st.cache_data(ttl=600, show_spinner=False)
def cached_banner_uri(url: str) -> str:
    return fetch_image_as_data_uri(url)


@st.cache_data(ttl=300, show_spinner=False)
def cached_events(city_slug: str, category: str) -> list[dict[str, Any]]:
    return fetch_events_for_city(city_slug, category=category, max_items=16)


@st.cache_data(ttl=60, show_spinner=False)
def cached_event_layout(
    event_code: str,
    venue_code: str,
    session_id: str,
    category: str,
    event_title: str = "",
) -> dict[str, Any]:
    return fetch_event_venue_layout(
        event_code=event_code,
        venue_code=venue_code,
        session_id=session_id,
        category=category,
        event_title=event_title,
    )


# ---------------------------------------------------------------------------
# Session State Defaults
# ---------------------------------------------------------------------------
def _init_state():
    defaults = {
        "page": "auth",  # auth | account | movies | showtimes | seat_pov | event_sessions | arena_pov | ticket
        "browse_category": "movies",  # movies | sports | events | plays
        "customer": None,
        "post_login_page": "movies",
        "auth_notice": None,
        "city_code": "COIM",
        "city_name": "Coimbatore",
        "city_slug": "coimbatore",
        "selected_movie": None,
        "active_event_code": None,
        "active_format_label": "2D",
        "active_language": "",
        "active_date_code": dt.datetime.now().strftime("%Y%m%d"),
        "selected_venue": None,
        "selected_showtime": None,
        "max_tickets": 2,
        "seat_qty_confirmed_sig": None,
        "selected_seats": [],
        "active_seat_key": None,
        "python_sync_version": 0,
        "selected_event": None,
        "selected_event_session": None,
        "selected_zone_id": None,
        "selected_arena_seats": [],
        "active_arena_seat": "",
        "arena_qty": 2,
        "arena_qty_confirmed_sig": None,
        "arena_sync_version": 0,
        "booking_confirmation": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_state()


def _go(page: str):
    st.session_state.page = page
    st.rerun()


def _find_seat_by_key(layout: dict[str, Any], key: str | None) -> dict[str, Any] | None:
    if not key:
        return None
    for r in layout.get("rows", []):
        for c in r.get("cells", []):
            if c.get("kind") == "seat" and c.get("seatKey") == key:
                return c
    return None


def _time_bucket(show_time_code: str) -> str:
    try:
        hhmm = int(show_time_code)
    except Exception:
        return "Evening"
    if hhmm < 1200:
        return "Morning"
    if hhmm < 1600:
        return "Afternoon"
    if hhmm < 1900:
        return "Evening"
    return "Night"


def _make_qr_png(text: str) -> bytes:
    img = qrcode.make(text)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Header & City Selector
# ---------------------------------------------------------------------------
try:
    regions = cached_regions()
except Exception as exc:
    regions = [
        {"code": "COIM", "name": "Coimbatore", "slug": "coimbatore", "state": "Tamil Nadu", "isTop": True},
        {"code": "CHEN", "name": "Chennai", "slug": "chennai", "state": "Tamil Nadu", "isTop": True},
        {"code": "BANG", "name": "Bengaluru", "slug": "bengaluru", "state": "Karnataka", "isTop": True},
        {"code": "MUMBAI", "name": "Mumbai", "slug": "mumbai", "state": "Maharashtra", "isTop": True},
        {"code": "HYD", "name": "Hyderabad", "slug": "hyderabad", "state": "Telangana", "isTop": True},
        {"code": "NCR", "name": "Delhi-NCR", "slug": "national-capital-region-ncr", "state": "Delhi", "isTop": True},
    ]
    st.warning(f"Using default city list (BookMyShow regions fetch issue: {exc})")

# Put Coimbatore & major TopCities first for snappy selection
priority_codes = ["COIM", "CHEN", "BANG", "MUMBAI", "HYD", "NCR", "KOCH", "PUNE", "KOLK"]
priority_map = {c: i for i, c in enumerate(priority_codes)}
sorted_regions = sorted(
    regions,
    key=lambda r: (
        0 if r["code"] in priority_map else (1 if r.get("isTop") else 2),
        priority_map.get(r["code"], 999),
        r["name"],
    ),
)

customer = st.session_state.customer
user_badge_html = (
    f'<span class="live-pill" style="background:rgba(56,189,248,0.12);border-color:rgba(56,189,248,0.35);color:#bae6fd;">👤 {customer["full_name"]}</span>'
    if customer
    else ""
)

st.markdown(
    f"""
<div class="pov-brand-bar">
<div class="pov-logo">
<div class="pov-logo-icon">🎭</div>
<div class="pov-logo-text">
<div class="pov-logo-title">POV · Place of Views</div>
<div class="pov-logo-sub">Live BookMyShow Scraping · Exact 3D Seat Perspective & Optical Scoring</div>
</div>
</div>
<div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
{user_badge_html}
<div class="live-pill"><span class="live-dot"></span>Live BookMyShow · {st.session_state.city_name}</div>
</div>
</div>
""",
    unsafe_allow_html=True,
)

def _switch_city(region: dict[str, str], next_page: str | None = "movies"):
    st.session_state.city_code = region["code"]
    st.session_state.city_name = region["name"]
    st.session_state.city_slug = region["slug"]
    st.session_state.selected_movie = None
    st.session_state.selected_venue = None
    st.session_state.selected_showtime = None
    st.session_state.selected_seats = []
    st.session_state.active_seat_key = None
    if next_page:
        st.session_state.page = next_page
        st.rerun()


nav_col1, nav_col2, nav_col4, nav_col5 = st.columns([2.5, 4.4, 1.15, 1.45], gap="small")

with nav_col1:
    with st.popover(f"📍 {st.session_state.city_name} · Change Location", width="stretch"):
        st.markdown("**Popular Cities**")
        popular_codes = [
            "COIM", "CHEN", "BANG", "MUMBAI", "HYD", "NCR",
            "KOCH", "PUNE", "KOLK", "MADU", "SALM", "TRIC",
        ]
        region_by_code = {r["code"]: r for r in sorted_regions}
        pop_list = [region_by_code[c] for c in popular_codes if c in region_by_code]
        pop_cols = st.columns(3)
        for p_idx, p_reg in enumerate(pop_list):
            with pop_cols[p_idx % 3]:
                if st.button(
                    p_reg["name"],
                    key=f"pop_city_{p_reg['code']}",
                    type="primary" if p_reg["code"] == st.session_state.city_code else "secondary",
                    width="stretch",
                ):
                    _switch_city(p_reg)

        st.divider()
        st.markdown("**Search All Cities (BookMyShow)**")
        city_options = [f"{r['name']} ({r['code']})" for r in sorted_regions]
        cur_label = f"{st.session_state.city_name} ({st.session_state.city_code})"
        cur_idx = city_options.index(cur_label) if cur_label in city_options else 0
        chosen_city = st.selectbox(
            "Select any city",
            options=city_options,
            index=cur_idx,
            key="city_selector",
        )
        chosen_region = sorted_regions[city_options.index(chosen_city)]
        if chosen_region["code"] != st.session_state.city_code:
            _switch_city(chosen_region)

with nav_col2:
    is_event_mode = st.session_state.browse_category != "movies" or st.session_state.page in ("event_sessions", "arena_pov")
    b1, b2, b3, b4 = st.columns(4)
    with b1:
        if st.button(
            "1. Explore",
            width="stretch",
            type="primary" if st.session_state.page == "movies" else "secondary",
        ):
            _go("movies")
    with b2:
        has_step2 = (st.session_state.selected_event is not None) if is_event_mode else (st.session_state.selected_movie is not None)
        if st.button(
            "2. Venues",
            width="stretch",
            disabled=not has_step2,
            type="primary" if st.session_state.page in ("showtimes", "event_sessions") else "secondary",
        ):
            _go("event_sessions" if is_event_mode else "showtimes")
    with b3:
        has_step3 = (st.session_state.selected_event_session is not None) if is_event_mode else (st.session_state.selected_showtime is not None)
        if st.button(
            "3. 3D POV",
            width="stretch",
            disabled=not has_step3,
            type="primary" if st.session_state.page in ("seat_pov", "arena_pov") else "secondary",
        ):
            _go("arena_pov" if is_event_mode else "seat_pov")
    with b4:
        if st.button(
            "4. E-Ticket",
            width="stretch",
            disabled=st.session_state.booking_confirmation is None,
            type="primary" if st.session_state.page == "ticket" else "secondary",
        ):
            _go("ticket")

with nav_col4:
    if st.button("↻ Sync", width="stretch", help="Re-scrape BookMyShow right now"):
        st.cache_data.clear()
        st.rerun()

with nav_col5:
    if customer:
        first_name = customer["full_name"].split()[0]
        if st.button(
            f"👤 {first_name}",
            width="stretch",
            type="primary" if st.session_state.page == "account" else "secondary",
            help="Profile & Saved Bookings",
        ):
            _go("account")
    else:
        if st.button(
            "👤 Sign In",
            width="stretch",
            type="primary" if st.session_state.page == "auth" else "secondary",
            help="Sign in or Create Account",
        ):
            st.session_state.post_login_page = "movies" if st.session_state.page == "auth" else st.session_state.page
            _go("auth")


# ===========================================================================
# PAGE 0: CUSTOMER LOGIN & REGISTRATION (MySQL)
# ===========================================================================
if st.session_state.page == "auth":
    left_sp, card_col, right_sp = st.columns([1.1, 2.2, 1.1])

    with card_col:
        st.markdown(
            """
<div class="auth-hero">
  <div style="font-size:11.5px;color:#ff8f8f;font-weight:700;letter-spacing:1.1px;text-transform:uppercase;">POV · Place of Views</div>
  <h2 style="margin:4px 0 6px;font-size:24px;font-weight:800;color:#fff;">Welcome to Your Cinema Seat Preview</h2>
  <div style="font-size:13px;color:#aeb4ca;">Sign in or create an account to save your booking passes and preferred city.</div>
</div>
""",
            unsafe_allow_html=True,
        )

        if st.session_state.auth_notice:
            st.info(st.session_state.auth_notice)

        tab_login, tab_signup = st.tabs(["Sign In", "Create Account (Sign Up)"])

        with tab_login:
            with st.form("login_form"):
                login_ident = st.text_input("Email or Mobile Number", placeholder="e.g. arun@example.com or 9876543210")
                login_pw = st.text_input("Password", type="password", placeholder="Enter your password")
                login_sub = st.form_submit_button("Sign In →", type="primary", width="stretch")

            if login_sub:
                try:
                    cust = authenticate_customer(identifier=login_ident, password=login_pw)
                    st.session_state.customer = cust
                    st.session_state.auth_notice = None
                    # Apply customer's preferred city if matching a BookMyShow region and no active showtime
                    if not st.session_state.selected_showtime:
                        pref = cust.get("preferred_city", "").lower()
                        match_reg = next((r for r in sorted_regions if r["name"].lower() == pref), None)
                        if match_reg and match_reg["code"] != st.session_state.city_code:
                            _switch_city(match_reg, next_page=None)
                    target = st.session_state.post_login_page or "movies"
                    if target == "auth":
                        target = "movies"
                    _go(target)
                except (AuthValidationError, DatabaseError) as exc:
                    st.error(str(exc))

        with tab_signup:
            with st.form("signup_form"):
                reg_name = st.text_input("Full Name", placeholder="e.g. Arun Kumar")
                reg_email = st.text_input("Email Address", placeholder="e.g. arun@example.com")
                reg_phone = st.text_input("Mobile Number", placeholder="e.g. 9876543210")
                city_names = [r["name"] for r in sorted_regions[:80]]
                def_idx = city_names.index(st.session_state.city_name) if st.session_state.city_name in city_names else 0
                reg_city = st.selectbox("Preferred City", options=city_names, index=def_idx)
                pw1, pw2 = st.columns(2)
                with pw1:
                    reg_pw = st.text_input("Password (min 6 chars)", type="password")
                with pw2:
                    reg_pw2 = st.text_input("Confirm Password", type="password")
                reg_sub = st.form_submit_button("Create Account →", type="primary", width="stretch")

            if reg_sub:
                if reg_pw != reg_pw2:
                    st.error("Passwords do not match.")
                else:
                    try:
                        cust = register_customer(
                            full_name=reg_name,
                            email=reg_email,
                            phone=reg_phone,
                            password=reg_pw,
                            preferred_city=reg_city,
                        )
                        st.session_state.customer = cust
                        st.session_state.auth_notice = None
                        match_reg = next((r for r in sorted_regions if r["name"].lower() == reg_city.lower()), None)
                        if match_reg and not st.session_state.selected_showtime:
                            _switch_city(match_reg, next_page=None)
                        target = st.session_state.post_login_page or "movies"
                        if target == "auth":
                            target = "movies"
                        _go(target)
                    except (AuthValidationError, DatabaseError) as exc:
                        st.error(str(exc))

        st.write("")
        if st.button("Continue as Guest to Browse Movies →", width="stretch"):
            st.session_state.auth_notice = None
            _go("movies")


# ===========================================================================
# PAGE 0B: CUSTOMER PROFILE & SAVED BOOKINGS (MySQL)
# ===========================================================================
elif st.session_state.page == "account":
    cust = st.session_state.customer
    if not cust:
        _go("auth")

    p_col1, p_col2 = st.columns([1.3, 2.2], gap="large")
    with p_col1:
        st.markdown("### 👤 Customer Profile")
        st.caption(f"Account ID: `#{cust['id']}` · Email: `{cust['email']}`")
        with st.form("profile_update_form"):
            upd_name = st.text_input("Full Name", value=cust["full_name"])
            upd_phone = st.text_input("Mobile Number", value=cust["phone"])
            city_names = [r["name"] for r in sorted_regions[:80]]
            pref_idx = city_names.index(cust["preferred_city"]) if cust.get("preferred_city") in city_names else 0
            upd_city = st.selectbox("Preferred City", options=city_names, index=pref_idx)
            save_prof = st.form_submit_button("Save Changes", type="primary", width="stretch")

        if save_prof:
            try:
                updated = update_customer_profile(
                    customer_id=cust["id"],
                    full_name=upd_name,
                    phone=upd_phone,
                    preferred_city=upd_city,
                )
                st.session_state.customer = updated
                st.success("Profile updated!")
                st.rerun()
            except (AuthValidationError, DatabaseError) as exc:
                st.error(str(exc))

        if st.button("Sign Out", width="stretch"):
            st.session_state.customer = None
            st.session_state.page = "auth"
            st.rerun()

    with p_col2:
        st.markdown("### 🎟 My Saved Booking Passes")
        try:
            history = get_customer_bookings(cust["id"])
        except DatabaseError as exc:
            st.error(f"Could not load bookings: {exc}")
            history = []

        if not history:
            st.info("No saved bookings yet. Pick a movie, choose your seat in 3D POV, and confirm a pass!")
            if st.button("Explore Movies →", type="primary"):
                _go("movies")
        else:
            for bk in history:
                st.markdown(
                    f"""
<div class="venue-box">
  <div style="display:flex;justify-content:space-between;align-items:center;">
    <div class="venue-name">{bk['movieTitle']} <span style="font-size:12px;color:#9aa0b8;">({bk['language']} · {bk['formatLabel']})</span></div>
    <span class="v-badge">{bk['bookingId']}</span>
  </div>
  <div class="venue-addr">{bk['venueName']} · {bk['cityName']}</div>
  <div style="margin-top:8px;font-size:13px;color:#d2d6e6;">
    <strong>Showtime:</strong> {bk['showTime']} ({bk['showDate']}) &nbsp;|&nbsp;
    <strong>Seats:</strong> <span style="color:#4ade80;font-weight:700;">{bk['seatsLabel']}</span> &nbsp;|&nbsp;
    <strong>Avg POV:</strong> {bk['avgPovScore']}/100 &nbsp;|&nbsp;
    <strong>Total:</strong> ₹{bk['grandTotal']:.2f}
  </div>
</div>
""",
                    unsafe_allow_html=True,
                )


# ===========================================================================
# PAGE 1: LIVE MOVIES, STADIUMS & EVENTS DISCOVERY
# ===========================================================================
elif st.session_state.page == "movies":
    cat_cols = st.columns(4, gap="small")
    cat_defs = [
        ("movies", "🎬 Movies"),
        ("sports", "🏟️ Sports & Stadiums"),
        ("events", "🎤 Concerts & Events"),
        ("plays", "🎭 Plays & Theatre"),
    ]
    for ci, (ckey, clbl) in enumerate(cat_defs):
        with cat_cols[ci]:
            if st.button(
                clbl,
                key=f"bcat_{ckey}",
                type="primary" if st.session_state.browse_category == ckey else "secondary",
                width="stretch",
            ):
                st.session_state.browse_category = ckey
                st.rerun()

    st.write("")
    cur_cat = st.session_state.browse_category

    if cur_cat != "movies":
        cat_title = dict(cat_defs).get(cur_cat, "Events")
        with st.spinner(f"Scraping live {cat_title} in {st.session_state.city_name} from BookMyShow..."):
            try:
                ev_list = cached_events(st.session_state.city_slug, cur_cat)
            except Exception as exc:
                st.error(f"Could not load BookMyShow {cat_title} for {st.session_state.city_name}: {exc}")
                ev_list = []

        if not ev_list:
            st.info(f"No live {cat_title} listed in {st.session_state.city_name} right now. Try switching city above (e.g. Mumbai or Bengaluru) or clicking Sync.")
            st.stop()

        ev_search = st.text_input("Search events or stadiums", placeholder=f"Search {cat_title}, stadium, venue...", label_visibility="collapsed")
        filtered_ev = [
            e for e in ev_list
            if not ev_search or ev_search.lower() in f"{e['title']} {' '.join(e.get('genres', []))} {' '.join(v.get('venueName','') for v in e.get('venues', []))}".lower()
        ]
        st.caption(f"Showing {len(filtered_ev)} live BookMyShow **{cat_title}** in **{st.session_state.city_name}**")

        for row_start in range(0, len(filtered_ev), 4):
            ecols = st.columns(4, gap="medium")
            for ci, ev in enumerate(filtered_ev[row_start : row_start + 4]):
                with ecols[ci]:
                    img_url = ev.get("bannerUrl") or ""
                    venue_txt = ev["venues"][0]["venueName"] if ev.get("venues") else "Multiple Venues"
                    genres = " · ".join((ev.get("genres") or [cur_cat.title()])[:2])
                    date_txt = ev.get("goLiveDate") or ""
                    price_txt = f"₹{ev['minPrice']}+" if ev.get("minPrice") else ""
                    tags_html = "".join(
                        f'<span class="mini-tag">{t}</span>'
                        for t in [genres, date_txt, price_txt]
                        if t
                    )
                    badge_pill = '<span class="movie-censor-badge">🏟️ ARENA</span>' if cur_cat == "sports" else '<span class="movie-censor-badge">🎤 LIVE</span>'
                    img_tag = (
                        f'<div class="movie-img-wrap"><img class="movie-img" src="{img_url}" alt="{ev["title"]}" /><div class="movie-scrim"></div>{badge_pill}</div>'
                        if img_url
                        else f'<div class="movie-img-wrap" style="display:flex;align-items:center;justify-content:center;color:#555;">🏟️{badge_pill}</div>'
                    )
                    st.markdown(
                        f"""
<div class="movie-card">
  {img_tag}
  <div class="movie-body">
    <div class="movie-title" title="{ev['title']}">{ev['title']}</div>
    <div class="movie-meta" title="{venue_txt}">{venue_txt}</div>
    <div class="tag-row">{tags_html}</div>
  </div>
</div>
""",
                        unsafe_allow_html=True,
                    )
                    if st.button("Venues & 3D POV →", key=f"ev_{ev['eventCode']}", type="primary", width="stretch"):
                        st.session_state.selected_event = ev
                        st.session_state.selected_event_session = None
                        st.session_state.selected_zone_id = None
                        st.session_state.arena_qty_confirmed_sig = None
                        _go("event_sessions")
        st.stop()

    with st.spinner(f"Scraping live movies in {st.session_state.city_name} from BookMyShow..."):
        try:
            movies = cached_movies(st.session_state.city_slug)
        except Exception as exc:
            st.error(f"Could not scrape BookMyShow movies for {st.session_state.city_name}: {exc}")
            movies = []

    if not movies:
        st.info("No active movies found for this city right now. Try selecting another city above or clicking Live Sync.")
        st.stop()

    f1, f2, f3 = st.columns([2.5, 1.5, 1.5])
    with f1:
        search_q = st.text_input("Search movies", placeholder="Search movie title, genre...", label_visibility="collapsed")
    all_langs = sorted({l for m in movies for l in (m.get("languages") or []) if l})
    all_genres = sorted({g for m in movies for g in (m.get("genres") or []) if g})
    with f2:
        sel_lang = st.selectbox("Language", ["All Languages"] + all_langs, label_visibility="collapsed")
    with f3:
        sel_genre = st.selectbox("Genre", ["All Genres"] + all_genres, label_visibility="collapsed")

    filtered_movies = []
    for m in movies:
        if search_q:
            hay = f"{m['title']} {' '.join(m.get('genres', []))} {' '.join(m.get('languages', []))}".lower()
            if search_q.lower() not in hay:
                continue
        if sel_lang != "All Languages" and sel_lang not in (m.get("languages") or []):
            continue
        if sel_genre != "All Genres" and sel_genre not in (m.get("genres") or []):
            continue
        filtered_movies.append(m)

    st.caption(f"Showing {len(filtered_movies)} live BookMyShow releases in **{st.session_state.city_name}**")

    for row_start in range(0, len(filtered_movies), 4):
        cols = st.columns(4, gap="medium")
        for col_idx, mv in enumerate(filtered_movies[row_start : row_start + 4]):
            with cols[col_idx]:
                img_url = mv.get("bannerUrl") or mv.get("posterUrl") or ""
                langs = ", ".join(mv.get("languages") or ["Regional"])
                genres = " · ".join((mv.get("genres") or [])[:3])
                dur = mv.get("duration") or ""
                censor = mv.get("censor") or ""
                tags_html = "".join(
                    f'<span class="mini-tag">{t}</span>'
                    for t in [censor, dur, langs]
                    if t
                )
                censor_pill = (
                    f'<span class="movie-censor-badge">{censor}</span>'
                    if censor
                    else ""
                )
                img_tag = (
                    f'<div class="movie-img-wrap"><img class="movie-img" src="{img_url}" alt="{mv["title"]}" /><div class="movie-scrim"></div>{censor_pill}</div>'
                    if img_url
                    else f'<div class="movie-img-wrap" style="display:flex;align-items:center;justify-content:center;color:#555;">🎬{censor_pill}</div>'
                )
                st.markdown(
                    f"""
<div class="movie-card">
  {img_tag}
  <div class="movie-body">
    <div class="movie-title" title="{mv['title']}">{mv['title']}</div>
    <div class="movie-meta">{genres or 'Now Showing on BookMyShow'}</div>
    <div class="tag-row">{tags_html}</div>
  </div>
</div>
""",
                    unsafe_allow_html=True,
                )
                if st.button("Book & 3D POV →", key=f"mv_{mv['eventCode']}", type="primary", width="stretch"):
                    st.session_state.selected_movie = mv
                    st.session_state.active_event_code = mv["eventCode"]
                    st.session_state.active_date_code = dt.datetime.now().strftime("%Y%m%d")
                    st.session_state.selected_venue = None
                    st.session_state.selected_showtime = None
                    st.session_state.selected_seats = []
                    st.session_state.active_seat_key = None
                    _go("showtimes")


# ===========================================================================
# PAGE 2: REAL-TIME SHOWTIMES & ALL BOOKMYSHOW OPTIONS
# ===========================================================================
elif st.session_state.page == "showtimes":
    mv = st.session_state.selected_movie
    if not mv:
        _go("movies")

    ev_code = st.session_state.active_event_code or mv["eventCode"]
    date_code = st.session_state.active_date_code

    with st.spinner(f"Fetching real-time showtimes for {mv['title']} in {st.session_state.city_name}..."):
        try:
            st_data = cached_showtimes(ev_code, st.session_state.city_code, date_code)
        except Exception as exc:
            st.error(f"Failed to fetch live BookMyShow showtimes: {exc}")
            st.stop()

    # Keep active date synced if BookMyShow jumped to first available release date (e.g. pre-bookings)
    actual_date = st_data.get("activeDateCode") or date_code
    st.session_state.active_date_code = actual_date

    # Movie Hero Header
    h1, h2 = st.columns([1.4, 3.6])
    with h1:
        hero_img = mv.get("bannerUrl") or mv.get("posterUrl")
        if hero_img:
            st.image(hero_img, width="stretch")
    with h2:
        st.subheader(mv["title"])
        meta_parts = [
            mv.get("censor"),
            mv.get("duration"),
            " · ".join(mv.get("genres") or []),
            ", ".join(mv.get("languages") or []),
        ]
        st.caption("  |  ".join(p for p in meta_parts if p))
        if mv.get("description"):
            st.write(mv["description"])
        tcol1, tcol2 = st.columns([1, 2])
        with tcol1:
            if mv.get("trailerId"):
                with st.popover("▶ Watch Official Trailer"):
                    st.video(f"https://www.youtube.com/watch?v={mv['trailerId']}")
        with tcol2:
            st.link_button("View on BookMyShow ↗", mv.get("bmsUrl", "https://in.bookmyshow.com"))

    st.divider()

    # Format & Language Selector (BookMyShow ChildEvents: 2D, 3D, IMAX 3D, Tamil, English, etc.)
    child_events = st_data.get("childEvents") or []
    if child_events:
        st.markdown("**Format & Language**")
        ce_cols = st.columns(5, gap="small")
        for i, ce in enumerate(child_events[:5]):
            lbl = f"{ce['language']} · {ce['dimension']}"
            is_cur = ce["eventCode"] == ev_code
            if is_cur:
                st.session_state.active_format_label = ce["dimension"]
                st.session_state.active_language = ce["language"]
            with ce_cols[i]:
                if st.button(
                    lbl,
                    key=f"ce_{ce['eventCode']}",
                    type="primary" if is_cur else "secondary",
                    width="stretch",
                ):
                    st.session_state.active_event_code = ce["eventCode"]
                    st.session_state.active_format_label = ce["dimension"]
                    st.session_state.active_language = ce["language"]
                    st.rerun()

    # Date Selector Strip
    dates = [d for d in (st_data.get("dates") or []) if not d.get("isDisabled")]
    if dates:
        st.markdown("**Select Show Date**")
        d_cols = st.columns(7, gap="small")
        for i, d in enumerate(dates[:7]):
            d_label = f"{d['day'][:3].upper()} {d['date']} {d['month'][:3]}"
            is_cur_d = d["dateCode"] == actual_date
            with d_cols[i]:
                if st.button(
                    d_label,
                    key=f"dt_{d['dateCode']}",
                    type="primary" if is_cur_d else "secondary",
                    width="stretch",
                ):
                    st.session_state.active_date_code = d["dateCode"]
                    st.rerun()

    # Showtime Filters
    fc1, fc2, fc3, fc4 = st.columns([2.2, 1.4, 1.4, 1.4])
    with fc1:
        venue_search = st.text_input("Filter theater", placeholder="Search cinema or mall name...", label_visibility="collapsed")
    with fc2:
        period_filter = st.selectbox(
            "Show Time",
            ["All Times", "Morning", "Afternoon", "Evening", "Night"],
            label_visibility="collapsed",
        )
    with fc3:
        price_filter = st.selectbox(
            "Price Range",
            ["All Prices", "Under ₹150", "₹150 – ₹250", "Above ₹250"],
            label_visibility="collapsed",
        )
    with fc4:
        only_atmos = st.checkbox("Dolby Atmos / M-Ticket", value=False)

    venues = st_data.get("venues") or []
    if not venues:
        st.warning("No live showtimes open on this date/format yet. Try another date or format above.")
        st.stop()

    shown_venues = 0
    for v in venues:
        if venue_search and venue_search.lower() not in f"{v['venueName']} {v['venueAddress']}".lower():
            continue
        if only_atmos and not (v["mTicket"] or any(s["isAtmos"] for s in v["showtimes"])):
            continue

        # Filter showtimes inside venue
        v_shows = []
        for sh in v["showtimes"]:
            if period_filter != "All Times" and _time_bucket(sh["showTimeCode"]) != period_filter:
                continue
            p_min, p_max = sh["minPrice"], sh["maxPrice"]
            if price_filter == "Under ₹150" and p_min > 150:
                continue
            if price_filter == "₹150 – ₹250" and (p_max < 150 or p_min > 250):
                continue
            if price_filter == "Above ₹250" and p_max <= 250:
                continue
            v_shows.append(sh)

        if not v_shows:
            continue

        shown_venues += 1
        badges = []
        if v["mTicket"]:
            badges.append("📱 M-Ticket")
        if v["fnb"]:
            badges.append("🍿 F&B")
        if v["cancellation"]:
            badges.append("↩ Cancellation")
        if any(s["isAtmos"] for s in v_shows):
            badges.append("🔊 Dolby Atmos")
        badges_html = "".join(f'<span class="v-badge">{b}</span>' for b in badges)

        with st.container(border=True):
            v_info_col, v_shows_col = st.columns([2.2, 3.8], gap="large")
            with v_info_col:
                st.markdown(
                    f"""
<div style="padding:2px 0;">
  <div class="venue-name">{v['venueName']}</div>
  <div class="venue-addr">{v.get('venueAddress', '')}</div>
  <div class="venue-badges">{badges_html}</div>
</div>
""",
                    unsafe_allow_html=True,
                )

            with v_shows_col:
                for row_start in range(0, len(v_shows), 4):
                    row_cols = st.columns(4, gap="small")
                    for col_i, sh in enumerate(v_shows[row_start : row_start + 4]):
                        tier_txt = " | ".join(
                            f"{c['priceDesc']} ₹{int(c['curPrice'])} ({c['seatsAvail']}/{c['maxSeats']})"
                            for c in sh["categories"]
                        )
                        sub_tag = f" · {sh['subtitle']}" if sh.get("subtitle") else ""
                        atmos_tag = " · ATMOS" if sh.get("isAtmos") else ""
                        sold_out = sh["availStatus"] in ("1", "5")
                        status_dot = (
                            "🔴" if sold_out
                            else ("🟡" if sh["availStatus"] == "2"
                                  else ("🟠" if sh["availStatus"] == "4" else "🟢"))
                        )
                        p_min, p_max = int(sh["minPrice"]), int(sh["maxPrice"])
                        price_txt = f"₹{p_min}" if p_min == p_max else f"₹{p_min}–₹{p_max}"
                        btn_label = f"{sh['showTime']}{sub_tag}\n{status_dot} {price_txt}"
                        with row_cols[col_i]:
                            if st.button(
                                btn_label,
                                key=f"sh_{v['venueCode']}_{sh['sessionId']}",
                                help=f"{sh['availLabel']} · {tier_txt}{atmos_tag}",
                                disabled=sold_out,
                                width="stretch",
                            ):
                                st.session_state.selected_venue = v
                                st.session_state.selected_showtime = sh
                                st.session_state.selected_seats = []
                                st.session_state.active_seat_key = None
                                st.session_state.seat_qty_confirmed_sig = None
                                st.session_state.python_sync_version += 1
                                _go("seat_pov")

    if shown_venues == 0:
        st.info("No showtimes match your current filters. Clear filters above to see all theaters.")


# ===========================================================================
# PAGE 3: 3D POV CINEMA + LIVE BOOKMYSHOW SEAT SELECTION
# ===========================================================================
elif st.session_state.page == "seat_pov":
    mv = st.session_state.selected_movie
    venue = st.session_state.selected_venue
    sh = st.session_state.selected_showtime
    if not (mv and venue and sh):
        _go("movies")

    cats_tuple = tuple(
        (c["areaCatCode"], float(c["curPrice"]), c["priceDesc"])
        for c in sh.get("categories", [])
    )

    try:
        with st.spinner("Decrypting live BookMyShow seat layout & building 3D auditorium..."):
            layout = cached_seat_layout(
                venue_code=venue["venueCode"],
                session_id=sh["sessionId"],
                categories_tuple=cats_tuple,
                couple_seats=sh.get("coupleSeats", "N"),
                format_label=st.session_state.active_format_label,
            )
    except BookMyShowScraperError as exc:
        st.error(f"BookMyShow Live Layout Notice: {exc}")
        if st.button("← Choose Another Showtime"):
            _go("showtimes")
        st.stop()
    except Exception as exc:
        st.error(f"Failed to fetch live seat layout: {exc}")
        if st.button("← Back to Showtimes"):
            _go("showtimes")
        st.stop()

    layout_sig = f"{venue['venueCode']}_{sh['sessionId']}"

    # BookMyShow-style "How Many Seats?" step before picking seats on the map
    if st.session_state.seat_qty_confirmed_sig != layout_sig:
        sp_l, qty_card, sp_r = st.columns([1.0, 2.4, 1.0])
        with qty_card:
            with st.container(border=True):
                st.markdown("### 🎟 How Many Seats?")
                st.caption(
                    f"**{mv['title']}** ({st.session_state.active_language} {st.session_state.active_format_label}) · "
                    f"{venue['venueName']} · **{sh['showTime']}**"
                )

                qty_icons = {
                    1: "🚲", 2: "🛵", 3: "🛺", 4: "🚗", 5: "🚙",
                    6: "🚕", 7: "🚐", 8: "🚌", 9: "🚌", 10: "🚎",
                }
                cur_q = int(st.session_state.max_tickets or 2)
                st.markdown(
                    f"<div style='text-align:center;font-size:44px;margin:8px 0 4px;'>{qty_icons.get(cur_q, '🎟')}</div>"
                    f"<div style='text-align:center;font-size:15px;font-weight:700;color:#fff;margin-bottom:14px;'>"
                    f"{cur_q} Seat{'s' if cur_q > 1 else ''} Selected</div>",
                    unsafe_allow_html=True,
                )

                q_cols_1 = st.columns(5, gap="small")
                for n in range(1, 6):
                    with q_cols_1[n - 1]:
                        if st.button(
                            f"{n}",
                            key=f"pick_qty_{n}",
                            type="primary" if cur_q == n else "secondary",
                            width="stretch",
                        ):
                            st.session_state.max_tickets = n
                            st.rerun()

                q_cols_2 = st.columns(5, gap="small")
                for n in range(6, 11):
                    with q_cols_2[n - 6]:
                        if st.button(
                            f"{n}",
                            key=f"pick_qty_{n}",
                            type="primary" if cur_q == n else "secondary",
                            width="stretch",
                        ):
                            st.session_state.max_tickets = n
                            st.rerun()

                st.divider()
                if sh.get("categories"):
                    cat_cols = st.columns(min(len(sh["categories"]), 4), gap="small")
                    for ci, cat in enumerate(sh["categories"][:4]):
                        with cat_cols[ci]:
                            st.markdown(
                                f"<div style='text-align:center;padding:6px;background:rgba(255,255,255,0.04);border-radius:10px;'>"
                                f"<div style='font-size:11px;color:#9aa0b8;font-weight:700;'>{cat['priceDesc']}</div>"
                                f"<div style='font-size:14px;font-weight:800;color:#fff;'>₹{cat['curPrice']:.0f}</div>"
                                f"<div style='font-size:11px;color:#4ade80;'>{cat['seatsAvail']} left</div>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )
                    st.write("")

                act_l, act_r = st.columns([1.2, 2.2], gap="small")
                with act_l:
                    if st.button("← Showtimes", width="stretch"):
                        _go("showtimes")
                with act_r:
                    if st.button(
                        f"Select {cur_q} Seat{'s' if cur_q > 1 else ''} →",
                        type="primary",
                        width="stretch",
                    ):
                        st.session_state.seat_qty_confirmed_sig = layout_sig
                        st.session_state.selected_seats = []
                        st.session_state.active_seat_key = None
                        st.session_state.python_sync_version += 1
                        st.rerun()
        st.stop()

    # Top Studio Header Bar
    top1, top2, top3, top4 = st.columns([1.2, 4.0, 1.5, 1.3])
    with top1:
        if st.button("← Showtimes", width="stretch"):
            _go("showtimes")
    with top2:
        fmt = st.session_state.active_format_label
        lang = st.session_state.active_language
        st.markdown(
            f"**{mv['title']}** ({lang} {fmt}) · {venue['venueName']} · "
            f"**{sh['showTime']}** · `{layout['stats']['availableSeats']}/{layout['stats']['totalSeats']} seats open`"
        )
    with top3:
        if st.button(
            f"🎟 {st.session_state.max_tickets} Seat{'s' if st.session_state.max_tickets > 1 else ''} (Change)",
            width="stretch",
        ):
            st.session_state.seat_qty_confirmed_sig = None
            st.session_state.selected_seats = []
            st.session_state.active_seat_key = None
            st.session_state.python_sync_version += 1
            st.rerun()
    with top4:
        if st.button("Clear Seats", width="stretch"):
            st.session_state.selected_seats = []
            st.session_state.active_seat_key = None
            st.session_state.python_sync_version += 1
            st.rerun()

    # Prepare banner data URI so Three.js loads the real movie artwork with zero CORS issues
    banner_uri = cached_banner_uri(mv.get("bannerUrl") or mv.get("posterUrl") or "")
    comp_key = f"pov_theater_{layout_sig}"

    def _apply_js_selection(sel):
        if not isinstance(sel, dict):
            return
        if sel.get("syncVersion") != st.session_state.python_sync_version:
            return
        js_seats = sel.get("selectedSeats")
        js_active = sel.get("activeSeatKey")
        if isinstance(js_seats, list):
            st.session_state.selected_seats = js_seats
            st.session_state.active_seat_key = (
                js_active if js_active in js_seats else (js_seats[0] if js_seats else None)
            )

    def _on_js_selection_change():
        raw = st.session_state.get(comp_key)
        _apply_js_selection(raw.get("selection") if isinstance(raw, dict) else None)

    main_col, side_col = st.columns([3.3, 1.25], gap="medium")

    with main_col:
        comp_result = render_pov_theater(
            key=comp_key,
            layout=layout,
            movie={
                "title": mv["title"],
                "trailerId": mv.get("trailerId", ""),
                "formatLabel": st.session_state.active_format_label,
                "language": st.session_state.active_language,
            },
            showtime=sh,
            banner_data_uri=banner_uri,
            selected_seats=st.session_state.selected_seats,
            active_seat_key=st.session_state.active_seat_key,
            max_tickets=st.session_state.max_tickets,
            layout_signature=layout_sig,
            python_sync_version=st.session_state.python_sync_version,
            on_selection_change=_on_js_selection_change,
        )

    _apply_js_selection(comp_result.get("selection") if comp_result else None)

    with side_col:
        selected_objs = [
            s
            for s in (_find_seat_by_key(layout, k) for k in st.session_state.selected_seats)
            if s is not None
        ]
        target_q = int(st.session_state.max_tickets)
        st.markdown(f"### 🎬 POV & Booking ({len(selected_objs)}/{target_q})")

        if selected_objs:
            if st.session_state.active_seat_key not in st.session_state.selected_seats:
                st.session_state.active_seat_key = selected_objs[0]["seatKey"]

            if len(selected_objs) > 1:
                st.caption("Switch 3D POV among your selected seats:")
                for p_start in range(0, len(selected_objs), 3):
                    p_cols = st.columns(3, gap="small")
                    for p_i, s_obj in enumerate(selected_objs[p_start : p_start + 3]):
                        is_act = s_obj["seatKey"] == st.session_state.active_seat_key
                        with p_cols[p_i]:
                            if st.button(
                                f"👁 {s_obj['label']}" if is_act else s_obj["label"],
                                key=f"pov_sw_{s_obj['seatKey']}",
                                type="primary" if is_act else "secondary",
                                width="stretch",
                            ):
                                st.session_state.active_seat_key = s_obj["seatKey"]
                                st.session_state.python_sync_version += 1
                                st.rerun()

            active_seat = _find_seat_by_key(layout, st.session_state.active_seat_key)
            if active_seat:
                pov = active_seat.get("pov", {})
                st.info(
                    f"**Active POV: {active_seat['label']}** ({active_seat['areaName']})\n\n"
                    f"• **Optical Score:** {pov.get('score', 0)}/100 ({pov.get('label', '')})\n"
                    f"• **Screen Distance:** {pov.get('distanceM', 0)} m\n"
                    f"• **Horizontal Off-Axis:** {pov.get('horizAngleDeg', 0)}°\n"
                    f"• **Neck Tilt:** {pov.get('vertTiltDeg', 0):+.1f}°\n"
                    f"• **Screen Fill:** {pov.get('screenFillPct', 0)}%"
                )

        if not selected_objs:
            st.info(
                f"Click any available seat on the seat map (or in 3D) to select **{target_q} seat{'s' if target_q > 1 else ''}** at your chosen place."
            )
        else:
            if len(selected_objs) < target_q:
                rem = target_q - len(selected_objs)
                st.warning(f"Selected {len(selected_objs)} of {target_q} seats. Click another available seat for the remaining **{rem}**.")

            base_total = sum(float(s.get("price", 0)) for s in selected_objs)
            conv_fee = round(base_total * 0.118, 2)
            gst = round(conv_fee * 0.18, 2)
            grand_total = round(base_total + conv_fee + gst, 2)

            seat_lines = "".join(
                f'<div class="summary-row"><span><strong>{s["label"]}</strong> ({s["areaName"]}) · POV {s["pov"]["score"]}</span><span>₹{s["price"]:.2f}</span></div>'
                for s in selected_objs
            )
            st.markdown(
                f"""
<div class="summary-card">
  {seat_lines}
  <div class="summary-row" style="border-top:1px solid rgba(255,255,255,0.08);margin-top:6px;padding-top:8px;">
    <span>Ticket Subtotal ({len(selected_objs)})</span><span>₹{base_total:.2f}</span>
  </div>
  <div class="summary-row"><span>Convenience Fee</span><span>₹{conv_fee:.2f}</span></div>
  <div class="summary-row"><span>Integrated GST (18%)</span><span>₹{gst:.2f}</span></div>
  <div class="summary-total"><span>Total Payable</span><span>₹{grand_total:.2f}</span></div>
</div>
""",
                unsafe_allow_html=True,
            )

            st.write("")
            if st.button(
                "Confirm POV Booking Pass →",
                type="primary",
                disabled=len(selected_objs) < target_q,
                width="stretch",
            ):
                booking_id = f"POV-{uuid.uuid4().hex[:8].upper()}"
                conf_data = {
                    "bookingId": booking_id,
                    "movie": mv,
                    "venue": venue,
                    "showtime": sh,
                    "dateCode": st.session_state.active_date_code,
                    "formatLabel": st.session_state.active_format_label,
                    "language": st.session_state.active_language,
                    "seats": selected_objs,
                    "baseTotal": base_total,
                    "convFee": conv_fee,
                    "gst": gst,
                    "grandTotal": grand_total,
                    "bookedAt": dt.datetime.now().strftime("%d %b %Y, %I:%M %p"),
                    "savedToDb": False,
                }
                if not st.session_state.customer:
                    st.session_state.post_login_page = "seat_pov"
                    st.session_state.auth_notice = (
                        "Please sign in or create an account to confirm and save your booking pass."
                    )
                    _go("auth")
                else:
                    try:
                        save_booking(
                            customer_id=st.session_state.customer["id"],
                            booking=conf_data,
                            city_name=st.session_state.city_name,
                        )
                        conf_data["savedToDb"] = True
                        conf_data["customer"] = st.session_state.customer
                    except DatabaseError as exc:
                        st.error(f"Could not save booking: {exc}")
                        st.stop()
                    st.session_state.booking_confirmation = conf_data
                    _go("ticket")

            bms_seat_url = (
                f"https://in.bookmyshow.com/movies/{st.session_state.city_slug}"
                f"/seat-layout/{sh['eventCode']}/{venue['venueCode']}/{sh['sessionId']}/{sh['showDateCode']}"
            )
            st.link_button("Pay Official on BookMyShow ↗", bms_seat_url, width="stretch")
            st.caption(
                "Live seats & pricing are fetched directly from BookMyShow. "
                "Official payment checkout happens on BookMyShow."
            )


# ===========================================================================
# PAGE 2B: STADIUM, CONCERT & PLAY VENUE / SESSION PICKER
# ===========================================================================
elif st.session_state.page == "event_sessions":
    ev = st.session_state.selected_event
    if not ev:
        _go("movies")

    h1, h2 = st.columns([1.4, 3.6], gap="medium")
    with h1:
        if ev.get("bannerUrl"):
            st.image(ev["bannerUrl"], width="stretch")
    with h2:
        st.subheader(ev["title"])
        meta_txt = "  |  ".join(p for p in [", ".join(ev.get("genres") or []), ev.get("goLiveDate", "")] if p)
        if meta_txt:
            st.caption(meta_txt)
        if ev.get("description"):
            st.write(ev["description"][:420] + ("..." if len(ev["description"]) > 420 else ""))
        t1, t2 = st.columns([1, 2])
        with t1:
            if ev.get("trailerId"):
                with st.popover("▶ Watch Preview"):
                    st.video(f"https://www.youtube.com/watch?v={ev['trailerId']}")
        with t2:
            st.link_button("View on BookMyShow ↗", ev.get("bmsUrl", "https://in.bookmyshow.com"))

    st.divider()
    sessions = ev.get("sessions") or []
    if not sessions:
        st.warning("No live booking sessions published for this event yet on BookMyShow.")
        if st.button("← Back to Explore"):
            _go("movies")
        st.stop()

    st.markdown("### 🏟️ Select Venue & Date / Session")
    by_venue: dict[str, list[dict[str, Any]]] = {}
    for s in sessions:
        by_venue.setdefault(s["venueCode"] or s["venueName"], []).append(s)

    for vkey, v_sessions in by_venue.items():
        first_s = v_sessions[0]
        with st.container(border=True):
            v_l, v_r = st.columns([2.2, 3.8], gap="large")
            with v_l:
                st.markdown(
                    f"""
<div style="padding:2px 0;">
<div class="venue-name">{first_s['venueName']}</div>
<div class="venue-addr">{first_s.get('venueAddress') or first_s.get('city', '')}</div>
<div class="venue-badges"><span class="v-badge">🎟 {len(v_sessions)} Session{'s' if len(v_sessions)>1 else ''}</span></div>
</div>
""",
                    unsafe_allow_html=True,
                )
            with v_r:
                for rs in range(0, len(v_sessions), 4):
                    scols = st.columns(4, gap="small")
                    for ci, sess in enumerate(v_sessions[rs : rs + 4]):
                        lbl = f"{sess['dispDate']}\n{sess['dispTime']}"
                        with scols[ci]:
                            if st.button(
                                lbl,
                                key=f"ev_sess_{sess['venueCode']}_{sess['sessionId']}",
                                width="stretch",
                            ):
                                st.session_state.selected_event_session = sess
                                st.session_state.selected_zone_id = None
                                st.session_state.selected_arena_seats = []
                                st.session_state.active_arena_seat = ""
                                st.session_state.arena_qty_confirmed_sig = None
                                st.session_state.arena_sync_version += 1
                                _go("arena_pov")


# ===========================================================================
# PAGE 3B: 3D STADIUM / EVENT VENUE POV & ZONE SELECTION
# ===========================================================================
elif st.session_state.page == "arena_pov":
    ev = st.session_state.selected_event
    sess = st.session_state.selected_event_session
    if not (ev and sess):
        _go("movies")

    ev_cat = ev.get("category") or st.session_state.browse_category or "events"
    layout_sig = f"arena_{ev['eventCode']}_{sess['venueCode']}_{sess['sessionId']}"

    try:
        with st.spinner("Loading live BookMyShow stands, aerial map & 3D arena..."):
            arena_layout = cached_event_layout(
                event_code=ev["eventCode"],
                venue_code=sess["venueCode"],
                session_id=sess["sessionId"],
                category=ev_cat,
                event_title=ev["title"],
            )
    except EventScraperError as exc:
        st.error(f"BookMyShow Live Venue Notice: {exc}")
        if st.button("← Back to Venues"):
            _go("event_sessions")
        st.stop()
    except Exception as exc:
        st.error(f"Could not load venue layout: {exc}")
        if st.button("← Back to Venues"):
            _go("event_sessions")
        st.stop()

    # BookMyShow-style "How Many Passes / Seats?" step before picking stand/zone
    if st.session_state.arena_qty_confirmed_sig != layout_sig:
        sp_l, qty_card, sp_r = st.columns([1.0, 2.4, 1.0])
        with qty_card:
            with st.container(border=True):
                st.markdown("### 🎟 How Many Passes / Seats?")
                st.caption(
                    f"**{ev['title']}** · {sess['venueName']} · **{sess['dispDate']} {sess['dispTime']}**"
                )
                cur_q = int(st.session_state.arena_qty or 2)
                st.markdown(
                    f"<div style='text-align:center;font-size:42px;margin:8px 0 4px;'>🏟️</div>"
                    f"<div style='text-align:center;font-size:15px;font-weight:700;color:#fff;margin-bottom:14px;'>"
                    f"{cur_q} Ticket{'s' if cur_q > 1 else ''} Selected</div>",
                    unsafe_allow_html=True,
                )
                q1 = st.columns(5, gap="small")
                for n in range(1, 6):
                    with q1[n - 1]:
                        if st.button(f"{n}", key=f"aqty_{n}", type="primary" if cur_q == n else "secondary", width="stretch"):
                            st.session_state.arena_qty = n
                            st.rerun()
                q2 = st.columns(5, gap="small")
                for n in range(6, 11):
                    with q2[n - 6]:
                        if st.button(f"{n}", key=f"aqty_{n}", type="primary" if cur_q == n else "secondary", width="stretch"):
                            st.session_state.arena_qty = n
                            st.rerun()

                st.divider()
                st.caption(
                    f"Live status: **{arena_layout['stats']['availableZones']}** of "
                    f"**{arena_layout['stats']['totalZones']}** stands/zones currently open on BookMyShow."
                )
                al, ar = st.columns([1.2, 2.2], gap="small")
                with al:
                    if st.button("← Venues", width="stretch"):
                        _go("event_sessions")
                with ar:
                    if st.button(f"Choose Stand / Zone ({cur_q}) →", type="primary", width="stretch"):
                        st.session_state.arena_qty_confirmed_sig = layout_sig
                        st.session_state.selected_zone_id = None
                        st.session_state.selected_arena_seats = []
                        st.session_state.active_arena_seat = ""
                        st.session_state.arena_sync_version += 1
                        st.rerun()
        st.stop()

    # Top Studio Header
    t1, t2, t3, t4 = st.columns([1.2, 4.0, 1.5, 1.3])
    with t1:
        if st.button("← Venues", width="stretch"):
            _go("event_sessions")
    with t2:
        st.markdown(
            f"**{ev['title']}** · {sess['venueName']} · **{sess['dispDate']} {sess['dispTime']}** · "
            f"`{arena_layout['stats']['availableZones']}/{arena_layout['stats']['totalZones']} zones open`"
        )
    with t3:
        if st.button(f"🎟 {st.session_state.arena_qty} Ticket{'s' if st.session_state.arena_qty > 1 else ''} (Change)", width="stretch"):
            st.session_state.arena_qty_confirmed_sig = None
            st.session_state.selected_zone_id = None
            st.session_state.selected_arena_seats = []
            st.session_state.active_arena_seat = ""
            st.session_state.arena_sync_version += 1
            st.rerun()
    with t4:
        if st.button("Clear Stand", width="stretch"):
            st.session_state.selected_zone_id = None
            st.session_state.selected_arena_seats = []
            st.session_state.active_arena_seat = ""
            st.session_state.arena_sync_version += 1
            st.rerun()

    banner_uri = cached_banner_uri(ev.get("bannerUrl") or "")
    arena_comp_key = f"pov_arena_{layout_sig}"

    def _apply_arena_sel(sel):
        if not isinstance(sel, dict):
            return
        if sel.get("syncVersion") != st.session_state.arena_sync_version:
            return
        zid = sel.get("selectedZoneId")
        if zid:
            st.session_state.selected_zone_id = zid
            seats_list = sel.get("selectedSeats")
            if isinstance(seats_list, list):
                st.session_state.selected_arena_seats = [str(s) for s in seats_list]
            active_lbl = sel.get("activeSeatLabel")
            st.session_state.active_arena_seat = str(active_lbl) if active_lbl else ""

    def _on_arena_change():
        raw = st.session_state.get(arena_comp_key)
        _apply_arena_sel(raw.get("selection") if isinstance(raw, dict) else None)

    m_col, s_col = st.columns([3.3, 1.25], gap="medium")
    with m_col:
        arena_res = render_pov_arena(
            key=arena_comp_key,
            layout=arena_layout,
            event={
                "title": ev["title"],
                "trailerId": ev.get("trailerId", ""),
            },
            banner_data_uri=banner_uri,
            selected_zone_id=st.session_state.selected_zone_id,
            layout_signature=layout_sig,
            qty=int(st.session_state.arena_qty),
            python_sync_version=st.session_state.arena_sync_version,
            on_selection_change=_on_arena_change,
        )

    _apply_arena_sel(arena_res.get("selection") if arena_res else None)

    zones_by_id = {z["zoneId"]: z for z in arena_layout.get("zones", [])}
    sel_zone = zones_by_id.get(st.session_state.selected_zone_id)

    with s_col:
        qty = int(st.session_state.arena_qty)
        chosen_seats = list(st.session_state.selected_arena_seats or [])
        active_seat = st.session_state.active_arena_seat or (chosen_seats[0] if chosen_seats else "")
        has_seat_rows = bool(sel_zone and sel_zone.get("seatRows"))
        count_label = f"{len(chosen_seats)}/{qty}" if has_seat_rows else f"{qty}x"
        st.markdown(f"### 🏟️ Stand POV & Booking ({count_label})")
        if not sel_zone:
            st.info("Click any green stand/zone on the aerial map or list to inspect its 3D POV and pick individual seats.")
        else:
            pov = sel_zone.get("pov", {})
            active_line = f"• **Active POV Seat:** `{active_seat}`\n" if active_seat else ""
            seats_line = f"• **Selected Seats:** `{', '.join(chosen_seats)}`\n" if chosen_seats else ""
            st.info(
                f"**{sel_zone['name']}**\n\n"
                f"{active_line}"
                f"{seats_line}"
                f"• **POV Score:** {pov.get('score', 0)}/100 ({pov.get('label', '')})\n"
                f"• **Distance:** {pov.get('distanceM', 0)} m\n"
                f"• **Deck Tier:** Tier {pov.get('tierLevel', 1)}\n"
                f"• **Viewing Angle:** {pov.get('elevAngleDeg', 0)}°"
            )
            if has_seat_rows and not chosen_seats:
                st.caption("Tip: Click any green 3D chair or row pill inside the stand to switch exact seat POV.")
            elif sel_zone.get("liveSeatsPreview"):
                st.caption(f"Live open seats: `{sel_zone['liveSeatsPreview']}`")

            effective_qty = len(chosen_seats) if chosen_seats else qty
            base_total = round(float(sel_zone["price"]) * effective_qty, 2)
            conv_fee = round(base_total * 0.10, 2)
            gst = round(conv_fee * 0.18, 2)
            grand_total = round(base_total + conv_fee + gst, 2)

            summary_item_lbl = (
                f"{sel_zone['name']} ({', '.join(chosen_seats)})"
                if chosen_seats
                else f"{sel_zone['name']} × {effective_qty}"
            )
            st.markdown(
                f"""
<div class="summary-card">
<div class="summary-row"><span><strong>{summary_item_lbl}</strong></span><span>₹{base_total:.2f}</span></div>
<div class="summary-row"><span>Booking Fee</span><span>₹{conv_fee:.2f}</span></div>
<div class="summary-row"><span>GST (18%)</span><span>₹{gst:.2f}</span></div>
<div class="summary-total"><span>Total Payable</span><span>₹{grand_total:.2f}</span></div>
</div>
""",
                unsafe_allow_html=True,
            )
            st.write("")
            if st.button("Confirm POV Booking Pass →", type="primary", width="stretch", key="arena_confirm_btn"):
                booking_id = f"POV-{uuid.uuid4().hex[:8].upper()}"
                if chosen_seats:
                    seat_objs = [
                        {
                            "label": f"{sel_zone['name']} · {s_lbl}",
                            "pov": pov,
                            "price": sel_zone["price"],
                            "areaName": sel_zone["name"],
                        }
                        for s_lbl in chosen_seats
                    ]
                else:
                    seat_objs = [
                        {"label": f"{sel_zone['name']} #{i+1}", "pov": pov, "price": sel_zone["price"], "areaName": sel_zone["name"]}
                        for i in range(effective_qty)
                    ]
                conf_data = {
                    "bookingId": booking_id,
                    "returnPage": "arena_pov",
                    "movie": {"title": ev["title"], "eventCode": ev["eventCode"]},
                    "venue": {"venueName": sess["venueName"], "venueCode": sess["venueCode"]},
                    "showtime": {"sessionId": sess["sessionId"], "showTime": sess["dispTime"]},
                    "dateCode": sess["dispDate"],
                    "formatLabel": ev_cat.upper(),
                    "language": ", ".join(ev.get("genres") or ["LIVE"])[:30],
                    "seats": seat_objs,
                    "baseTotal": base_total,
                    "convFee": conv_fee,
                    "gst": gst,
                    "grandTotal": grand_total,
                    "bookedAt": dt.datetime.now().strftime("%d %b %Y, %I:%M %p"),
                    "savedToDb": False,
                }
                if not st.session_state.customer:
                    st.session_state.post_login_page = "arena_pov"
                    st.session_state.auth_notice = "Please sign in or create an account to confirm and save your booking pass."
                    _go("auth")
                else:
                    try:
                        save_booking(
                            customer_id=st.session_state.customer["id"],
                            booking=conf_data,
                            city_name=sess.get("city") or st.session_state.city_name,
                        )
                        conf_data["savedToDb"] = True
                        conf_data["customer"] = st.session_state.customer
                    except DatabaseError as exc:
                        st.error(f"Could not save booking: {exc}")
                        st.stop()
                    st.session_state.booking_confirmation = conf_data
                    _go("ticket")

            st.link_button("Pay Official on BookMyShow ↗", ev.get("bmsUrl", "https://in.bookmyshow.com"), width="stretch")


# ===========================================================================
# PAGE 4: POV E-TICKET PASS
# ===========================================================================
elif st.session_state.page == "ticket":
    conf = st.session_state.booking_confirmation
    if not conf:
        _go("movies")

    cust_info = conf.get("customer") or st.session_state.customer
    cust_line = (
        f" · Booked by {cust_info['full_name']} ({cust_info['email']})"
        if conf.get("savedToDb") and cust_info
        else ""
    )
    st.success(f"POV Reservation Pass Generated!{cust_line}")

    c1, c2 = st.columns([2.2, 1.2], gap="large")
    seat_labels = ", ".join(s["label"] for s in conf["seats"])
    avg_pov = round(sum(s["pov"]["score"] for s in conf["seats"]) / max(len(conf["seats"]), 1))

    cust_block = (
        f'<div><div style="font-size:11px;color:#7e849c;">CUSTOMER</div><div style="font-size:14px;font-weight:700;">{cust_info["full_name"]} · {cust_info["phone"]}</div></div>'
        if cust_info
        else ""
    )

    with c1:
        st.markdown(
            f"""
<div class="ticket-pass">
<div style="font-size:12px;color:#ff8080;font-weight:700;letter-spacing:1.2px;">POV · PLACE OF VIEWS · RESERVATION PASS</div>
<h2 style="margin:6px 0 4px;color:#fff;">{conf['movie']['title']}</h2>
<div style="color:#9ea4ba;font-size:13.5px;margin-bottom:16px;">{conf['language']} · {conf['formatLabel']} · {conf['venue']['venueName']}</div>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-bottom:16px;">
<div><div style="font-size:11px;color:#7e849c;">SHOWTIME</div><div style="font-size:15px;font-weight:700;">{conf['showtime']['showTime']} ({conf['dateCode']})</div></div>
<div><div style="font-size:11px;color:#7e849c;">BOOKING ID</div><div style="font-size:15px;font-weight:700;">{conf['bookingId']}</div></div>
<div><div style="font-size:11px;color:#7e849c;">SEATS</div><div style="font-size:16px;font-weight:800;color:#4ade80;">{seat_labels}</div></div>
<div><div style="font-size:11px;color:#7e849c;">AVG POV OPTICAL SCORE</div><div style="font-size:16px;font-weight:800;color:#38bdf8;">{avg_pov} / 100</div></div>
{cust_block}
</div>
<div style="border-top:1px dashed rgba(255,255,255,0.16);padding-top:12px;display:flex;justify-content:space-between;font-size:15px;font-weight:700;">
<span>Total Amount (incl. fees & GST)</span>
<span>₹{conf['grandTotal']:.2f}</span>
</div>
</div>
""",
            unsafe_allow_html=True,
        )

        st.write("")
        b1, b2 = st.columns(2)
        with b1:
            if st.button("← Adjust Seats in 3D POV", width="stretch"):
                _go(conf.get("returnPage", "seat_pov"))
        with b2:
            if st.button("Book Another", type="primary", width="stretch"):
                _go("movies")

    with c2:
        qr_payload = (
            f"POV|{conf['bookingId']}|{conf['movie']['title']}|"
            f"{conf['venue']['venueCode']}|{conf['showtime']['sessionId']}|{seat_labels}"
        )
        qr_png = _make_qr_png(qr_payload)
        st.image(qr_png, caption=f"Pass ID: {conf['bookingId']}", width=240)
        st.download_button(
            "Download QR Pass (PNG)",
            data=qr_png,
            file_name=f"{conf['bookingId']}.png",
            mime="image/png",
            width="stretch",
        )
