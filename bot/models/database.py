"""SQLite database layer using aiosqlite.

Tables:
    clients   — Telegram users who interacted with the bot.
    bookings  — Appointment records with status tracking.
"""

from __future__ import annotations

import aiosqlite
import logging
from datetime import datetime, date, time
from enum import Enum
from pathlib import Path
from typing import Optional

from bot.settings import settings

_default_db_path = Path("data/bookings.db")
logger = logging.getLogger(__name__)

# ── Enums ──────────────────────────────────────────────────────────────────────


class BookingStatus(str, Enum):
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    NO_SHOW = "no_show"


class BookingConflictError(Exception):
    """Raised when trying to create a booking in an occupied time slot."""


# ── Schema ─────────────────────────────────────────────────────────────────────

_SCHEMA = """
CREATE TABLE IF NOT EXISTS clients (
    telegram_id   INTEGER PRIMARY KEY,
    first_name    TEXT,
    last_name     TEXT,
    username      TEXT,
    phone         TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS bookings (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    client_telegram_id    INTEGER NOT NULL REFERENCES clients(telegram_id),
    service_id            TEXT NOT NULL,
    master_id             TEXT NOT NULL,
    booking_date          TEXT NOT NULL,  -- YYYY-MM-DD
    booking_time          TEXT NOT NULL,  -- HH:MM
    duration_min          INTEGER NOT NULL,
    price                 INTEGER NOT NULL,
    status                TEXT NOT NULL DEFAULT 'confirmed',
    google_calendar_event_id TEXT,
    reminder_sent         INTEGER NOT NULL DEFAULT 0,
    notes                 TEXT,
    created_at            TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_bookings_date_master
    ON bookings(booking_date, master_id);

CREATE INDEX IF NOT EXISTS idx_bookings_client
    ON bookings(client_telegram_id);
"""


# ── Connection ─────────────────────────────────────────────────────────────────

_db: Optional[aiosqlite.Connection] = None


def _resolve_db_path() -> Path:
    """Extract file path from database_url setting or fall back to default."""
    url = settings.database_url
    if url.startswith("sqlite"):
        return Path(url.split("///", 1)[-1])
    return _default_db_path


async def init_db(db_path: str | Path | None = None) -> aiosqlite.Connection:
    """Open (or create) the database and ensure tables exist."""
    global _db
    path = Path(db_path) if db_path else _resolve_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    _db = await aiosqlite.connect(str(path))
    _db.row_factory = aiosqlite.Row
    await _db.executescript(_SCHEMA)
    await _configure_slot_index(_db)
    await _db.commit()
    return _db


async def _configure_slot_index(db: aiosqlite.Connection) -> None:
    """Enable/disable strict unique-slot index based on booking mode."""
    mode = "exclusive"
    try:
        from bot.utils.config_loader import get_config

        mode = get_config().business.booking_mode
    except Exception:
        mode = "exclusive"

    if mode == "capacity":
        await db.execute("DROP INDEX IF EXISTS idx_bookings_unique_confirmed_slot")
        return

    try:
        await db.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_bookings_unique_confirmed_slot
            ON bookings(master_id, booking_date, booking_time)
            WHERE status = 'confirmed'
            """
        )
    except aiosqlite.IntegrityError:
        # Keep bot running even if legacy data contains duplicates.
        # Runtime slot checks still protect new bookings.
        logger.warning(
            "Could not create unique confirmed-slot index due to legacy duplicates. "
            "Please clean duplicates to enable strict DB-level protection."
        )
        await db.execute(
            "DROP INDEX IF EXISTS idx_bookings_unique_confirmed_slot"
        )


async def get_db() -> aiosqlite.Connection:
    if _db is None:
        raise RuntimeError("Database not initialised. Call init_db() first.")
    return _db


async def close_db() -> None:
    global _db
    if _db:
        await _db.close()
        _db = None


# ── Client CRUD ────────────────────────────────────────────────────────────────


async def upsert_client(
    telegram_id: int,
    first_name: str | None = None,
    last_name: str | None = None,
    username: str | None = None,
    phone: str | None = None,
) -> None:
    """Insert or update client info."""
    db = await get_db()
    await db.execute(
        """
        INSERT INTO clients (telegram_id, first_name, last_name, username, phone)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(telegram_id) DO UPDATE SET
            first_name = COALESCE(excluded.first_name, clients.first_name),
            last_name  = COALESCE(excluded.last_name,  clients.last_name),
            username   = COALESCE(excluded.username,    clients.username),
            phone      = COALESCE(excluded.phone,       clients.phone)
        """,
        (telegram_id, first_name, last_name, username, phone),
    )
    await db.commit()


async def get_client_phone(telegram_id: int) -> str | None:
    """Return saved phone number, if any."""
    db = await get_db()
    cur = await db.execute(
        "SELECT phone FROM clients WHERE telegram_id = ?", (telegram_id,)
    )
    row = await cur.fetchone()
    return row["phone"] if row else None


# ── Booking CRUD ───────────────────────────────────────────────────────────────


async def create_booking(
    client_telegram_id: int,
    service_id: str,
    master_id: str,
    booking_date: str,
    booking_time: str,
    duration_min: int,
    price: int,
    notes: str | None = None,
) -> int:
    """Create a new booking and return its id."""
    db = await get_db()
    try:
        cur = await db.execute(
            """
            INSERT INTO bookings
                (client_telegram_id, service_id, master_id,
                 booking_date, booking_time, duration_min, price, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                client_telegram_id,
                service_id,
                master_id,
                booking_date,
                booking_time,
                duration_min,
                price,
                notes,
            ),
        )
        await db.commit()
        return cur.lastrowid  # type: ignore[return-value]
    except aiosqlite.IntegrityError as exc:
        raise BookingConflictError("Selected slot is already occupied") from exc


async def get_booking(booking_id: int) -> dict | None:
    """Fetch a single booking by id."""
    db = await get_db()
    cur = await db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,))
    row = await cur.fetchone()
    return dict(row) if row else None


async def cancel_booking(booking_id: int) -> bool:
    """Mark a booking as cancelled. Returns True if updated."""
    db = await get_db()
    cur = await db.execute(
        "UPDATE bookings SET status = ? WHERE id = ? AND status = ?",
        (BookingStatus.CANCELLED, booking_id, BookingStatus.CONFIRMED),
    )
    await db.commit()
    return cur.rowcount > 0  # type: ignore[return-value]


async def get_bookings_for_date(
    booking_date: str, master_id: str | None = None
) -> list[dict]:
    """Return all confirmed bookings for a given date, optionally filtered by master."""
    db = await get_db()
    if master_id:
        cur = await db.execute(
            """
            SELECT * FROM bookings
            WHERE booking_date = ? AND master_id = ? AND status = ?
            ORDER BY booking_time
            """,
            (booking_date, master_id, BookingStatus.CONFIRMED),
        )
    else:
        cur = await db.execute(
            """
            SELECT * FROM bookings
            WHERE booking_date = ? AND status = ?
            ORDER BY booking_time
            """,
            (booking_date, BookingStatus.CONFIRMED),
        )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def get_client_bookings(
    telegram_id: int, upcoming_only: bool = True
) -> list[dict]:
    """Return bookings for a client. If upcoming_only, filter future confirmed ones."""
    db = await get_db()
    if upcoming_only:
        today = date.today().isoformat()
        cur = await db.execute(
            """
            SELECT * FROM bookings
            WHERE client_telegram_id = ? AND status = ? AND booking_date >= ?
            ORDER BY booking_date, booking_time
            """,
            (telegram_id, BookingStatus.CONFIRMED, today),
        )
    else:
        cur = await db.execute(
            """
            SELECT * FROM bookings
            WHERE client_telegram_id = ?
            ORDER BY booking_date DESC, booking_time DESC
            """,
            (telegram_id,),
        )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def set_google_event_id(booking_id: int, event_id: str) -> None:
    """Store Google Calendar event ID for a booking."""
    db = await get_db()
    await db.execute(
        "UPDATE bookings SET google_calendar_event_id = ? WHERE id = ?",
        (event_id, booking_id),
    )
    await db.commit()


async def get_unreminded_bookings(target_date: str, target_time_before: str) -> list[dict]:
    """Return confirmed bookings that haven't had a reminder sent yet,
    for the given date with booking_time <= target_time_before."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT * FROM bookings
        WHERE booking_date = ? AND booking_time <= ? AND status = ? AND reminder_sent = 0
        """,
        (target_date, target_time_before, BookingStatus.CONFIRMED),
    )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def mark_reminder_sent(booking_id: int) -> None:
    """Flag a booking's reminder as sent."""
    db = await get_db()
    await db.execute(
        "UPDATE bookings SET reminder_sent = 1 WHERE id = ?", (booking_id,)
    )
    await db.commit()


async def get_booking_stats(days: int = 30) -> dict[str, int]:
    """Return aggregated booking stats for dashboard-like admin summaries."""
    db = await get_db()

    cur = await db.execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status = 'confirmed' THEN 1 ELSE 0 END) AS confirmed,
            SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled,
            SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed,
            SUM(CASE WHEN status = 'no_show' THEN 1 ELSE 0 END) AS no_show
        FROM bookings
        WHERE created_at >= datetime('now', '-' || ? || ' days')
        """,
        (days,),
    )
    row = await cur.fetchone()

    cur_today = await db.execute(
        """
        SELECT COUNT(*) AS value
        FROM bookings
        WHERE booking_date = date('now', 'localtime') AND status = ?
        """,
        (BookingStatus.CONFIRMED,),
    )
    today_row = await cur_today.fetchone()

    cur_tomorrow = await db.execute(
        """
        SELECT COUNT(*) AS value
        FROM bookings
        WHERE booking_date = date('now', '+1 day', 'localtime') AND status = ?
        """,
        (BookingStatus.CONFIRMED,),
    )
    tomorrow_row = await cur_tomorrow.fetchone()

    cur_week = await db.execute(
        """
        SELECT COUNT(*) AS value
        FROM bookings
        WHERE booking_date >= date('now', 'localtime')
          AND booking_date <= date('now', '+7 day', 'localtime')
          AND status = ?
        """,
        (BookingStatus.CONFIRMED,),
    )
    week_row = await cur_week.fetchone()

    return {
        "window_days": days,
        "total": int(row["total"] or 0),
        "confirmed": int(row["confirmed"] or 0),
        "cancelled": int(row["cancelled"] or 0),
        "completed": int(row["completed"] or 0),
        "no_show": int(row["no_show"] or 0),
        "today_confirmed": int(today_row["value"] or 0),
        "tomorrow_confirmed": int(tomorrow_row["value"] or 0),
        "next_7_days_confirmed": int(week_row["value"] or 0),
    }


async def get_bookings_for_export(days: int = 30) -> list[dict]:
    """Return booking rows (with client info) for CSV export."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT
            b.id,
            b.created_at,
            b.booking_date,
            b.booking_time,
            b.status,
            b.service_id,
            b.master_id,
            b.duration_min,
            b.price,
            b.notes,
            c.telegram_id AS client_telegram_id,
            c.first_name AS client_first_name,
            c.last_name AS client_last_name,
            c.username AS client_username,
            c.phone AS client_phone
        FROM bookings b
        LEFT JOIN clients c ON c.telegram_id = b.client_telegram_id
        WHERE b.created_at >= datetime('now', '-' || ? || ' days')
        ORDER BY b.booking_date DESC, b.booking_time DESC, b.id DESC
        """,
        (days,),
    )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def reschedule_booking(
    booking_id: int,
    booking_date: str,
    booking_time: str,
) -> bool:
    """Move a confirmed booking to a new date/time."""
    db = await get_db()
    try:
        cur = await db.execute(
            """
            UPDATE bookings
            SET booking_date = ?, booking_time = ?, reminder_sent = 0
            WHERE id = ? AND status = ?
            """,
            (booking_date, booking_time, booking_id, BookingStatus.CONFIRMED),
        )
        await db.commit()
        return cur.rowcount > 0  # type: ignore[return-value]
    except aiosqlite.IntegrityError as exc:
        raise BookingConflictError("Selected slot is already occupied") from exc


async def set_booking_status(booking_id: int, status: BookingStatus) -> bool:
    """Set booking status if booking is currently confirmed."""
    db = await get_db()
    cur = await db.execute(
        "UPDATE bookings SET status = ? WHERE id = ? AND status = ?",
        (status, booking_id, BookingStatus.CONFIRMED),
    )
    await db.commit()
    return cur.rowcount > 0  # type: ignore[return-value]


async def get_bookings_in_range(
    date_from: str,
    date_to: str,
) -> list[dict]:
    """Return all bookings in [date_from, date_to] ordered for calendar views."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT *
        FROM bookings
        WHERE booking_date >= ? AND booking_date <= ?
        ORDER BY booking_date, booking_time, id
        """,
        (date_from, date_to),
    )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def get_bookings_for_slot(
    booking_date: str,
    booking_time: str,
    master_id: str,
    service_id: str | None = None,
) -> list[dict]:
    """Return confirmed bookings for an exact slot."""
    db = await get_db()
    if service_id:
        cur = await db.execute(
            """
            SELECT *
            FROM bookings
            WHERE booking_date = ? AND booking_time = ? AND master_id = ? AND service_id = ? AND status = ?
            ORDER BY id
            """,
            (booking_date, booking_time, master_id, service_id, BookingStatus.CONFIRMED),
        )
    else:
        cur = await db.execute(
            """
            SELECT *
            FROM bookings
            WHERE booking_date = ? AND booking_time = ? AND master_id = ? AND status = ?
            ORDER BY id
            """,
            (booking_date, booking_time, master_id, BookingStatus.CONFIRMED),
        )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]
