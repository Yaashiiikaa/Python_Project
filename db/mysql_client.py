"""MySQL persistence & customer authentication layer for POV (Place of Views).

Manages:
- `customers` table: full_name, email, phone, preferred_city, password_hash (bcrypt), timestamps
- `bookings` table: ticket passes linked to `customers.id` with seats, theater, and POV score
"""

from __future__ import annotations

import json
import os
import re
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import bcrypt
import pymysql
from dotenv import load_dotenv
from pymysql.cursors import DictCursor

_BASE_DIR = Path(__file__).resolve().parent.parent
_ENV_PATH = _BASE_DIR / ".env"

load_dotenv(_ENV_PATH, override=False)


class DatabaseError(RuntimeError):
    """Raised on MySQL connectivity or query errors."""


class AuthValidationError(ValueError):
    """Raised when registration/login input fails validation or auth check."""


def get_db_config() -> dict[str, Any]:
    """Read current MySQL connection settings from environment / .env."""
    load_dotenv(_ENV_PATH, override=True)
    port_raw = os.getenv("MYSQL_PORT", "3306").strip() or "3306"
    try:
        port = int(port_raw)
    except ValueError:
        port = 3306
    return {
        "host": os.getenv("MYSQL_HOST", "localhost").strip() or "localhost",
        "port": port,
        "user": os.getenv("MYSQL_USER", "root").strip() or "root",
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "database": os.getenv("MYSQL_DATABASE", "pov_cinema").strip() or "pov_cinema",
    }


def save_env_config(
    host: str,
    port: int,
    user: str,
    password: str,
    database: str = "pov_cinema",
) -> None:
    """Persist MySQL settings to local .env file and update current process env."""
    lines = [
        f"MYSQL_HOST={host.strip()}",
        f"MYSQL_PORT={int(port)}",
        f"MYSQL_USER={user.strip()}",
        f"MYSQL_PASSWORD={password}",
        f"MYSQL_DATABASE={database.strip() or 'pov_cinema'}",
    ]
    _ENV_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.environ["MYSQL_HOST"] = host.strip()
    os.environ["MYSQL_PORT"] = str(int(port))
    os.environ["MYSQL_USER"] = user.strip()
    os.environ["MYSQL_PASSWORD"] = password
    os.environ["MYSQL_DATABASE"] = database.strip() or "pov_cinema"


def _connect(use_database: bool = True, config: dict[str, Any] | None = None):
    cfg = config or get_db_config()
    kwargs: dict[str, Any] = {
        "host": cfg["host"],
        "port": cfg["port"],
        "user": cfg["user"],
        "password": cfg["password"],
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "connect_timeout": 5,
        "autocommit": False,
    }
    if use_database:
        kwargs["database"] = cfg["database"]
    try:
        return pymysql.connect(**kwargs)
    except pymysql.MySQLError as exc:
        raise DatabaseError(f"MySQL connection failed: {exc}") from exc


@contextmanager
def _db_cursor(use_database: bool = True):
    conn = _connect(use_database=use_database)
    try:
        with conn.cursor() as cur:
            yield conn, cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(config: dict[str, Any] | None = None) -> None:
    """Create the MySQL database and required tables if they do not exist."""
    cfg = config or get_db_config()
    db_name = re.sub(r"[^A-Za-z0-9_]", "", cfg["database"]) or "pov_cinema"

    conn = _connect(use_database=False, config=cfg)
    try:
        with conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        conn.commit()
    finally:
        conn.close()

    with _db_cursor(use_database=True) as (_, cur):
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS customers (
                id INT AUTO_INCREMENT PRIMARY KEY,
                full_name VARCHAR(120) NOT NULL,
                email VARCHAR(190) NOT NULL UNIQUE,
                phone VARCHAR(20) NOT NULL,
                preferred_city VARCHAR(100) DEFAULT 'Coimbatore',
                password_hash VARCHAR(255) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_login_at TIMESTAMP NULL DEFAULT NULL,
                INDEX idx_customers_phone (phone)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS bookings (
                id INT AUTO_INCREMENT PRIMARY KEY,
                booking_id VARCHAR(32) NOT NULL UNIQUE,
                customer_id INT NOT NULL,
                movie_title VARCHAR(255) NOT NULL,
                event_code VARCHAR(32) DEFAULT '',
                city_name VARCHAR(100) NOT NULL,
                venue_name VARCHAR(255) NOT NULL,
                venue_code VARCHAR(32) DEFAULT '',
                session_id VARCHAR(32) DEFAULT '',
                show_date VARCHAR(20) NOT NULL,
                show_time VARCHAR(40) NOT NULL,
                format_label VARCHAR(60) DEFAULT '2D',
                language_name VARCHAR(60) DEFAULT '',
                seats_label VARCHAR(255) NOT NULL,
                seats_json JSON NOT NULL,
                avg_pov_score INT DEFAULT 0,
                base_total DECIMAL(10, 2) NOT NULL,
                conv_fee DECIMAL(10, 2) NOT NULL,
                gst DECIMAL(10, 2) NOT NULL,
                grand_total DECIMAL(10, 2) NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT fk_bookings_customer
                    FOREIGN KEY (customer_id) REFERENCES customers(id)
                    ON DELETE CASCADE,
                INDEX idx_bookings_customer (customer_id, created_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
            """
        )


def test_connection(config: dict[str, Any] | None = None) -> tuple[bool, str]:
    """Verify MySQL connectivity and initialize schema."""
    try:
        init_db(config=config)
        return True, "Connected to MySQL and schema is ready."
    except Exception as exc:
        return False, str(exc)


def _hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def _verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def _sanitize_customer(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "full_name": row["full_name"],
        "email": row["email"],
        "phone": row["phone"],
        "preferred_city": row.get("preferred_city") or "Coimbatore",
        "created_at": str(row.get("created_at") or ""),
        "last_login_at": str(row.get("last_login_at") or ""),
    }


def register_customer(
    *,
    full_name: str,
    email: str,
    phone: str,
    password: str,
    preferred_city: str = "Coimbatore",
) -> dict[str, Any]:
    """Validate and insert a new customer into MySQL."""
    clean_name = full_name.strip()
    clean_email = email.strip().lower()
    clean_phone = re.sub(r"[\s\-()+]", "", phone.strip())

    if len(clean_name) < 2:
        raise AuthValidationError("Please enter your full name (at least 2 characters).")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", clean_email):
        raise AuthValidationError("Please enter a valid email address.")
    if not re.match(r"^\d{10,15}$", clean_phone):
        raise AuthValidationError("Please enter a valid 10-digit mobile number.")
    if len(password) < 6:
        raise AuthValidationError("Password must be at least 6 characters long.")

    init_db()
    pw_hash = _hash_password(password)

    with _db_cursor(use_database=True) as (_, cur):
        cur.execute("SELECT id FROM customers WHERE email = %s", (clean_email,))
        if cur.fetchone():
            raise AuthValidationError("An account with this email already exists. Please sign in.")

        cur.execute(
            """
            INSERT INTO customers (full_name, email, phone, preferred_city, password_hash, last_login_at)
            VALUES (%s, %s, %s, %s, %s, CURRENT_TIMESTAMP)
            """,
            (clean_name, clean_email, clean_phone, preferred_city or "Coimbatore", pw_hash),
        )
        new_id = cur.lastrowid
        cur.execute("SELECT * FROM customers WHERE id = %s", (new_id,))
        row = cur.fetchone()
    return _sanitize_customer(row)


def authenticate_customer(*, identifier: str, password: str) -> dict[str, Any]:
    """Authenticate customer by email or phone number against MySQL."""
    ident = identifier.strip()
    if not ident or not password:
        raise AuthValidationError("Please enter both email/mobile and password.")

    init_db()
    clean_phone = re.sub(r"[\s\-()+]", "", ident)
    with _db_cursor(use_database=True) as (_, cur):
        cur.execute(
            """
            SELECT * FROM customers
            WHERE email = %s OR phone = %s
            LIMIT 1
            """,
            (ident.lower(), clean_phone),
        )
        row = cur.fetchone()
        if not row or not _verify_password(password, row["password_hash"]):
            raise AuthValidationError("Invalid email/mobile or password.")

        cur.execute(
            "UPDATE customers SET last_login_at = CURRENT_TIMESTAMP WHERE id = %s",
            (row["id"],),
        )
        cur.execute("SELECT * FROM customers WHERE id = %s", (row["id"],))
        updated = cur.fetchone()
    return _sanitize_customer(updated)


def update_customer_profile(
    *,
    customer_id: int,
    full_name: str,
    phone: str,
    preferred_city: str,
) -> dict[str, Any]:
    """Update logged-in customer profile details in MySQL."""
    clean_name = full_name.strip()
    clean_phone = re.sub(r"[\s\-()+]", "", phone.strip())
    if len(clean_name) < 2:
        raise AuthValidationError("Full name must be at least 2 characters.")
    if not re.match(r"^\d{10,15}$", clean_phone):
        raise AuthValidationError("Please enter a valid 10-digit mobile number.")

    init_db()
    with _db_cursor(use_database=True) as (_, cur):
        cur.execute(
            """
            UPDATE customers
            SET full_name = %s, phone = %s, preferred_city = %s
            WHERE id = %s
            """,
            (clean_name, clean_phone, preferred_city or "Coimbatore", int(customer_id)),
        )
        cur.execute("SELECT * FROM customers WHERE id = %s", (int(customer_id),))
        row = cur.fetchone()
        if not row:
            raise AuthValidationError("Customer record not found.")
    return _sanitize_customer(row)


def save_booking(
    *,
    customer_id: int,
    booking: dict[str, Any],
    city_name: str,
) -> None:
    """Persist a confirmed POV ticket booking linked to the customer in MySQL."""
    init_db()
    seats = booking.get("seats", [])
    seats_label = ", ".join(s.get("label", "") for s in seats)
    avg_pov = round(
        sum(int(s.get("pov", {}).get("score", 0)) for s in seats) / max(len(seats), 1)
    )
    mv = booking.get("movie", {})
    venue = booking.get("venue", {})
    sh = booking.get("showtime", {})

    with _db_cursor(use_database=True) as (_, cur):
        cur.execute(
            """
            INSERT INTO bookings (
                booking_id, customer_id, movie_title, event_code, city_name,
                venue_name, venue_code, session_id, show_date, show_time,
                format_label, language_name, seats_label, seats_json,
                avg_pov_score, base_total, conv_fee, gst, grand_total
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s,
                %s, %s, %s, %s, %s
            )
            """,
            (
                booking["bookingId"],
                int(customer_id),
                mv.get("title", ""),
                mv.get("eventCode", ""),
                city_name,
                venue.get("venueName", ""),
                venue.get("venueCode", ""),
                str(sh.get("sessionId", "")),
                str(booking.get("dateCode", "")),
                sh.get("showTime", ""),
                booking.get("formatLabel", "2D"),
                booking.get("language", ""),
                seats_label,
                json.dumps(seats),
                avg_pov,
                float(booking.get("baseTotal", 0)),
                float(booking.get("convFee", 0)),
                float(booking.get("gst", 0)),
                float(booking.get("grandTotal", 0)),
            ),
        )


def get_customer_bookings(customer_id: int) -> list[dict[str, Any]]:
    """Retrieve a customer's saved ticket passes from MySQL (newest first)."""
    init_db()
    with _db_cursor(use_database=True) as (_, cur):
        cur.execute(
            """
            SELECT * FROM bookings
            WHERE customer_id = %s
            ORDER BY created_at DESC
            LIMIT 50
            """,
            (int(customer_id),),
        )
        rows = cur.fetchall()

    result = []
    for r in rows:
        seats = r.get("seats_json")
        if isinstance(seats, str):
            try:
                seats = json.loads(seats)
            except Exception:
                seats = []
        result.append(
            {
                "bookingId": r["booking_id"],
                "movieTitle": r["movie_title"],
                "eventCode": r["event_code"],
                "cityName": r["city_name"],
                "venueName": r["venue_name"],
                "venueCode": r["venue_code"],
                "sessionId": r["session_id"],
                "showDate": r["show_date"],
                "showTime": r["show_time"],
                "formatLabel": r["format_label"],
                "language": r["language_name"],
                "seatsLabel": r["seats_label"],
                "seats": seats or [],
                "avgPovScore": int(r["avg_pov_score"] or 0),
                "baseTotal": float(r["base_total"]),
                "convFee": float(r["conv_fee"]),
                "gst": float(r["gst"]),
                "grandTotal": float(r["grand_total"]),
                "createdAt": str(r["created_at"]),
            }
        )
    return result
