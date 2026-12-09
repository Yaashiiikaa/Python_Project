"""Unit and live-integration tests for POV (Place of Views)."""

from __future__ import annotations

import pytest

from db.mysql_client import (
    AuthValidationError,
    _hash_password,
    _verify_password,
    authenticate_customer,
    register_customer,
    save_booking,
)
from scraper.bms_client import (
    BookMyShowScraperError,
    fetch_movies_for_city,
    fetch_regions,
    fetch_seat_layout,
    fetch_showtimes,
    parse_bms_seat_string,
)
from scraper.bms_events import (
    _parse_stand_seat_rows,
    fetch_event_venue_layout,
    fetch_events_for_city,
)
from utils.pov_math import recommend_best_seats


def test_parse_bms_seat_string_alignment_and_pov():
    sample = (
        "ELITE:A:0000000001:2:N:0|ECONOMY:B:0000000002:1:N:0||"
        "1:A:A000:A101+1:A102+2:A0+0:A403+3:A204+4|"
        "0::A000:A0+0|"
        "2:B:B000:B101+1:B102+2:B0+0:B103+3:B104+4"
    )
    cats = [
        {"areaCatCode": "0000000001", "curPrice": 200.0, "priceDesc": "ELITE"},
        {"areaCatCode": "0000000002", "curPrice": 60.0, "priceDesc": "ECONOMY"},
    ]
    layout = parse_bms_seat_string(sample, categories=cats, format_label="2D")

    assert layout["stats"]["totalSeats"] == 8
    assert layout["stats"]["availableSeats"] == 7  # 1 sold (A204+4)
    assert layout["stats"]["soldSeats"] == 1

    rows = layout["rows"]
    assert len(rows) == 3
    assert rows[1]["isSpacer"] is True
    # Row A (top of BMS chart) must be farther from screen (larger z) & higher than Row B
    assert rows[0]["z"] > rows[2]["z"]
    assert rows[0]["floorY"] > rows[2]["floorY"]

    # Check exact left-to-right column alignment across rows of different lengths
    sample_uneven = (
        "KING:A:0000000001:1:N:0||"
        "1:A:A000:A0+0:A101+1:A102+2:A103+3:A104+4|"
        "2:B:A000:A0+0:A0+0:A101+1"
    )
    uneven = parse_bms_seat_string(sample_uneven)
    assert uneven["rows"][0]["cells"][2]["x"] == uneven["rows"][1]["cells"][2]["x"]

    # Check aisle preserved at index 2 of row A
    assert rows[0]["cells"][2]["kind"] == "aisle"
    # Check bestseller status on A403+3
    assert rows[0]["cells"][3]["status"] == "bestseller"
    assert rows[0]["cells"][4]["status"] == "sold"

    # Best 2 seats should skip sold seat and pick contiguous available seats
    best = recommend_best_seats(layout, count=2)
    assert len(best) == 2
    assert all(rows[0]["cells"][4]["seatKey"] != k for k in best)


def test_live_bms_end_to_end():
    regions = fetch_regions()
    assert any(r["code"] == "COIM" for r in regions)

    movies = fetch_movies_for_city("coimbatore", max_movies=8)
    assert len(movies) > 0

    # Verify at least one open showtime yields a valid decrypted seat layout
    found_layout = False
    for mv in movies:
        st_data = fetch_showtimes(mv["eventCode"], "COIM", "20261209")
        for v in st_data.get("venues", []):
            for sh in v.get("showtimes", []):
                if sh["availStatus"] in ("2", "3", "4"):
                    try:
                        layout = fetch_seat_layout(
                            v["venueCode"],
                            sh["sessionId"],
                            sh["categories"],
                            sh.get("coupleSeats", "N"),
                        )
                        assert layout["stats"]["totalSeats"] > 0
                        assert len(layout["rows"]) > 0
                        found_layout = True
                        break
                    except BookMyShowScraperError:
                        continue
            if found_layout:
                break
        if found_layout:
            break

    assert found_layout, "Expected at least one live open BookMyShow showtime layout"


def test_password_hashing_and_validation():
    pw_hash = _hash_password("secret123")
    assert pw_hash != "secret123"
    assert _verify_password("secret123", pw_hash) is True
    assert _verify_password("wrong", pw_hash) is False

    with pytest.raises(AuthValidationError):
        register_customer(
            full_name="A",
            email="bad-email",
            phone="123",
            password="123",
        )


def test_mysql_auth_and_booking_queries_mocked(monkeypatch):
    """Verify SQL flow for register, login, and save_booking without external creds."""
    executed = []
    fake_customer_row = {
        "id": 7,
        "full_name": "Arun Kumar",
        "email": "arun@example.com",
        "phone": "9876543210",
        "preferred_city": "Coimbatore",
        "password_hash": _hash_password("cinema99"),
        "created_at": "2026-12-09 07:00:00",
        "last_login_at": "2026-12-09 07:00:00",
    }

    class FakeCursor:
        lastrowid = 7

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, sql, params=None):
            executed.append((sql.strip(), params))
            self._last_sql = sql

        def fetchone(self):
            if "SELECT id FROM customers" in self._last_sql:
                return None
            return fake_customer_row

    class FakeConn:
        def cursor(self):
            return FakeCursor()

        def commit(self):
            pass

        def rollback(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr("db.mysql_client.init_db", lambda config=None: None)
    monkeypatch.setattr("db.mysql_client._connect", lambda use_database=True, config=None: FakeConn())

    reg = register_customer(
        full_name="Arun Kumar",
        email="Arun@Example.com",
        phone="9876543210",
        password="cinema99",
        preferred_city="Coimbatore",
    )
    assert reg["id"] == 7
    assert reg["email"] == "arun@example.com"

    logged = authenticate_customer(identifier="arun@example.com", password="cinema99")
    assert logged["full_name"] == "Arun Kumar"

    save_booking(
        customer_id=7,
        city_name="Coimbatore",
        booking={
            "bookingId": "POV-TEST1234",
            "movie": {"title": "Train", "eventCode": "ET00522201"},
            "venue": {"venueName": "Broadway Cinemas", "venueCode": "BWCB"},
            "showtime": {"sessionId": "101", "showTime": "07:00 PM"},
            "dateCode": "20261209",
            "formatLabel": "2D",
            "language": "Tamil",
            "seats": [{"label": "C14", "pov": {"score": 96}}],
            "baseTotal": 183.80,
            "convFee": 21.69,
            "gst": 3.90,
            "grandTotal": 209.39,
        },
    )
    assert any("INSERT INTO bookings" in sql for sql, _ in executed)


def test_live_bms_stadium_and_events():
    parsed_rows = _parse_stand_seat_rows("AC00000238|BBB(146-158),AAA(125-133)")
    assert len(parsed_rows) == 2
    assert parsed_rows[0]["row"] == "BBB"
    assert len(parsed_rows[0]["seats"]) == 13
    assert parsed_rows[0]["seats"][0] == "146"
    assert parsed_rows[1]["row"] == "AAA"
    assert len(parsed_rows[1]["seats"]) == 9

    events = fetch_events_for_city("mumbai", category="sports", max_items=4)
    assert len(events) > 0

    # Verify live stadium aerial layout (Narendra Modi Stadium / any sports event with aerial layout)
    lay = fetch_event_venue_layout(
        event_code="et8930qup6",
        venue_code="SPSM",
        session_id="10156",
        category="sports",
        event_title="INDIA vs SRI LANKA - 3rd ODI",
    )
    assert lay["arena"]["mode"] == "stadium"
    assert lay["arena"]["sportType"] == "cricket"
    assert lay["arena"]["hasAerialMap"] is True
    assert lay["stats"]["totalZones"] > 20
    avail_zones = [z for z in lay["zones"] if z["isAvailable"]]
    assert len(avail_zones) > 0
    assert any(z.get("seatRows") for z in avail_zones)

    football_lay = fetch_event_venue_layout(
        event_code="et8930qup6",
        venue_code="SPSM",
        session_id="10156",
        category="sports",
        event_title="Indian Super League Football Match",
    )
    assert football_lay["arena"]["sportType"] == "football"


