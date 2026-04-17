"""SQLite database layer using aiosqlite.

Tables:
    clients   — Telegram users who interacted with the bot.
    bookings  — Appointment records with status tracking.
"""

# Implements BookingDatabase protocol (see db_protocol.py)
from __future__ import annotations

import aiosqlite
import logging
from datetime import datetime, date, time
from enum import Enum
from pathlib import Path
from typing import Optional

from bot.settings import settings
from bot.utils.timezone import today_tz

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

CREATE TABLE IF NOT EXISTS waitlist (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    client_telegram_id    INTEGER NOT NULL REFERENCES clients(telegram_id),
    service_id            TEXT NOT NULL,
    master_id             TEXT NOT NULL,
    preferred_date        TEXT,           -- YYYY-MM-DD (optional, null = any date)
    created_at            TEXT NOT NULL DEFAULT (datetime('now')),
    notified_at           TEXT,           -- when we sent slot-available notification
    status                TEXT NOT NULL DEFAULT 'waiting'  -- waiting, notified, booked, cancelled
);

CREATE TABLE IF NOT EXISTS reviews (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id            INTEGER NOT NULL REFERENCES bookings(id),
    client_telegram_id    INTEGER NOT NULL REFERENCES clients(telegram_id),
    rating                INTEGER NOT NULL,  -- 1-5 stars
    comment               TEXT,
    created_at            TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_bookings_date_master
    ON bookings(booking_date, master_id);

CREATE INDEX IF NOT EXISTS idx_bookings_client
    ON bookings(client_telegram_id);

CREATE INDEX IF NOT EXISTS idx_waitlist_master_date
    ON waitlist(master_id, preferred_date);

CREATE INDEX IF NOT EXISTS idx_reviews_booking
    ON reviews(booking_id);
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

    conn = await aiosqlite.connect(str(path))
    conn.row_factory = aiosqlite.Row
    try:
        await conn.executescript(_SCHEMA)
        await _run_migrations(conn)
    except Exception:
        await conn.close()
        raise
    _db = conn
    return _db


async def _run_migrations(db: aiosqlite.Connection) -> None:
    """Run all incremental migrations atomically.

    A failure part-way through (e.g. disk full, corrupted row, schema mismatch)
    leaves the database exactly as it was before ``init_db`` was called,
    instead of in a half-migrated state that requires manual recovery.
    """
    await db.execute("BEGIN")
    try:
        await _migrate_client_channel_columns(db)
        await _migrate_bookings_extensions(db)
        await _configure_slot_index(db)
        await _create_reminder_index(db)
        await db.commit()
    except Exception:
        await db.rollback()
        logger.exception("Schema migration failed — database rolled back")
        raise


async def _create_reminder_index(db: aiosqlite.Connection) -> None:
    """Partial index that covers the hot reminder-scan query.

    Without it SQLite has to walk the full bookings table every 5 minutes
    looking for rows where status='confirmed' AND reminder_sent=0. The partial
    index contains only the tiny subset we actually care about, so lookups
    stay O(log n) regardless of total bookings.
    """
    await db.execute(
        """
        CREATE INDEX IF NOT EXISTS idx_bookings_reminder_pending
        ON bookings(booking_date, booking_time)
        WHERE status = 'confirmed' AND reminder_sent = 0
        """
    )


async def _migrate_bookings_extensions(db: aiosqlite.Connection) -> None:
    """Филиалы (location_id) и оплата (YooKassa и т.д.)."""
    cur = await db.execute("PRAGMA table_info(bookings)")
    cols = {row[1] for row in await cur.fetchall()}
    if "location_id" not in cols:
        await db.execute("ALTER TABLE bookings ADD COLUMN location_id TEXT DEFAULT ''")
    if "payment_status" not in cols:
        await db.execute("ALTER TABLE bookings ADD COLUMN payment_status TEXT DEFAULT ''")
    if "payment_provider" not in cols:
        await db.execute("ALTER TABLE bookings ADD COLUMN payment_provider TEXT DEFAULT ''")
    if "payment_external_id" not in cols:
        await db.execute("ALTER TABLE bookings ADD COLUMN payment_external_id TEXT")
    if "payment_amount_kopeks" not in cols:
        await db.execute("ALTER TABLE bookings ADD COLUMN payment_amount_kopeks INTEGER DEFAULT 0")


async def _migrate_client_channel_columns(db: aiosqlite.Connection) -> None:
    """Добавляет channel / channel_peer_id для VK и MAX (telegram_id = внутренний ключ)."""
    cur = await db.execute("PRAGMA table_info(clients)")
    cols = {row[1] for row in await cur.fetchall()}
    if "channel" not in cols:
        await db.execute("ALTER TABLE clients ADD COLUMN channel TEXT DEFAULT 'telegram'")
    if "channel_peer_id" not in cols:
        await db.execute("ALTER TABLE clients ADD COLUMN channel_peer_id TEXT")
    await db.execute(
        "UPDATE clients SET channel = COALESCE(channel, 'telegram') WHERE channel IS NULL"
    )
    await db.execute(
        """
        UPDATE clients SET channel_peer_id = CAST(telegram_id AS TEXT)
        WHERE channel_peer_id IS NULL AND channel = 'telegram'
        """
    )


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
    *,
    channel: str = "telegram",
    channel_peer_id: str | None = None,
) -> None:
    """Insert or update client info. telegram_id — внутренний ключ (и для TG, и для VK/MAX)."""
    db = await get_db()
    peer = channel_peer_id if channel_peer_id is not None else str(telegram_id)
    await db.execute(
        """
        INSERT INTO clients (telegram_id, first_name, last_name, username, phone, channel, channel_peer_id)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(telegram_id) DO UPDATE SET
            first_name = COALESCE(excluded.first_name, clients.first_name),
            last_name  = COALESCE(excluded.last_name,  clients.last_name),
            username   = COALESCE(excluded.username,    clients.username),
            phone      = COALESCE(excluded.phone,       clients.phone),
            channel    = COALESCE(excluded.channel,      clients.channel),
            channel_peer_id = COALESCE(excluded.channel_peer_id, clients.channel_peer_id)
        """,
        (telegram_id, first_name, last_name, username, phone, channel, peer),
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


async def get_client_meta(internal_id: int) -> dict | None:
    """Канал и peer для доставки напоминаний (telegram / vk / max)."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT telegram_id, channel, channel_peer_id, first_name
        FROM clients WHERE telegram_id = ?
        """,
        (internal_id,),
    )
    row = await cur.fetchone()
    return dict(row) if row else None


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
    location_id: str = "",
) -> int:
    """Create a new booking and return its id."""
    db = await get_db()
    loc = (location_id or "").strip()
    try:
        cur = await db.execute(
            """
            INSERT INTO bookings
                (client_telegram_id, service_id, master_id,
                 booking_date, booking_time, duration_min, price, notes, location_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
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
                loc,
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
        today = today_tz().isoformat()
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


async def get_last_completed_booking(telegram_id: int) -> dict | None:
    """Get the most recent completed booking for a client (for repeat booking)."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT * FROM bookings
        WHERE client_telegram_id = ? AND status IN (?, ?)
        ORDER BY booking_date DESC, booking_time DESC
        LIMIT 1
        """,
        (telegram_id, BookingStatus.CONFIRMED, BookingStatus.COMPLETED),
    )
    row = await cur.fetchone()
    return dict(row) if row else None


async def set_google_event_id(booking_id: int, event_id: str) -> None:
    """Store Google Calendar event ID for a booking."""
    db = await get_db()
    await db.execute(
        "UPDATE bookings SET google_calendar_event_id = ? WHERE id = ?",
        (event_id, booking_id),
    )
    await db.commit()


async def get_unreminded_bookings(target_date: str, target_time_before: str) -> list[dict]:
    """Return confirmed bookings due for a reminder, each row enriched with
    the client's channel and peer id so callers don't need an extra query per booking.

    LEFT JOIN — legacy rows without client channel fall back to 'telegram' downstream.
    """
    db = await get_db()
    cur = await db.execute(
        """
        SELECT b.*, c.channel AS client_channel, c.channel_peer_id AS client_peer_id
        FROM bookings b
        LEFT JOIN clients c ON c.telegram_id = b.client_telegram_id
        WHERE b.booking_date = ?
          AND b.booking_time <= ?
          AND b.status = ?
          AND b.reminder_sent = 0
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


async def set_booking_payment_pending(
    booking_id: int,
    *,
    provider: str,
    external_id: str,
    amount_kopeks: int,
) -> None:
    db = await get_db()
    await db.execute(
        """
        UPDATE bookings
        SET payment_provider = ?, payment_external_id = ?, payment_amount_kopeks = ?,
            payment_status = 'pending'
        WHERE id = ?
        """,
        (provider, external_id, amount_kopeks, booking_id),
    )
    await db.commit()


async def mark_booking_payment_succeeded(booking_id: int) -> bool:
    """Подтвердить оплату депозита (из webhook провайдера)."""
    db = await get_db()
    cur = await db.execute(
        """
        UPDATE bookings
        SET payment_status = 'succeeded'
        WHERE id = ? AND (payment_status = '' OR payment_status = 'pending')
        """,
        (booking_id,),
    )
    await db.commit()
    return cur.rowcount > 0  # type: ignore[return-value]


async def mark_booking_payment_refunded(booking_id: int) -> None:
    """Пометить депозит как возвращённый (после успешного refund в YooKassa)."""
    db = await get_db()
    await db.execute(
        "UPDATE bookings SET payment_status = 'refunded' WHERE id = ?",
        (booking_id,),
    )
    await db.commit()


async def get_deposit_revenue_kopeks_last_days(days: int = 30) -> int:
    """Сумма успешных депозитов за окно по created_at (копейки)."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT COALESCE(SUM(payment_amount_kopeks), 0) AS s
        FROM bookings
        WHERE payment_status = 'succeeded'
          AND created_at >= datetime('now', '-' || ? || ' days')
        """,
        (days,),
    )
    row = await cur.fetchone()
    return int(row["s"] or 0)  # type: ignore[index]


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


async def get_daily_booking_counts(days: int = 30) -> list[tuple[str, int]]:
    """Число созданных записей по дням (по created_at), за последние `days` дней."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT date(created_at, 'localtime') AS d, COUNT(*) AS c
        FROM bookings
        WHERE created_at >= datetime('now', '-' || ? || ' days')
        GROUP BY d
        ORDER BY d
        """,
        (days,),
    )
    rows = await cur.fetchall()
    return [(str(r["d"]), int(r["c"])) for r in rows]


async def get_booking_counts_by_master(
    days: int = 30,
    status: str | None = "confirmed",
) -> list[tuple[str, int]]:
    """Агрегат по master_id за окно (по дате визита booking_date)."""
    db = await get_db()
    if status:
        cur = await db.execute(
            """
            SELECT master_id, COUNT(*) AS c
            FROM bookings
            WHERE booking_date >= date('now', '-' || ? || ' days', 'localtime')
              AND status = ?
            GROUP BY master_id
            ORDER BY c DESC
            """,
            (days, status),
        )
    else:
        cur = await db.execute(
            """
            SELECT master_id, COUNT(*) AS c
            FROM bookings
            WHERE booking_date >= date('now', '-' || ? || ' days', 'localtime')
            GROUP BY master_id
            ORDER BY c DESC
            """,
            (days,),
        )
    rows = await cur.fetchall()
    return [(str(r["master_id"]), int(r["c"])) for r in rows]


async def get_status_counts_recent(days: int = 30) -> dict[str, int]:
    """Распределение статусов за последние `days` по created_at."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT status, COUNT(*) AS c
        FROM bookings
        WHERE created_at >= datetime('now', '-' || ? || ' days')
        GROUP BY status
        """,
        (days,),
    )
    rows = await cur.fetchall()
    return {str(r["status"]): int(r["c"]) for r in rows}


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


# ── Waitlist operations ────────────────────────────────────────────────────────


class WaitlistStatus(str, Enum):
    WAITING = "waiting"
    NOTIFIED = "notified"
    BOOKED = "booked"
    CANCELLED = "cancelled"


async def add_to_waitlist(
    telegram_id: int,
    service_id: str,
    master_id: str,
    preferred_date: str | None = None,
) -> int:
    """Add a client to the waitlist. Returns waitlist entry ID."""
    db = await get_db()
    cur = await db.execute(
        """
        INSERT INTO waitlist (client_telegram_id, service_id, master_id, preferred_date)
        VALUES (?, ?, ?, ?)
        """,
        (telegram_id, service_id, master_id, preferred_date),
    )
    await db.commit()
    return cur.lastrowid or 0


async def get_waitlist_entries(
    master_id: str,
    preferred_date: str | None = None,
    status: str = "waiting",
) -> list[dict]:
    """Get waitlist entries for a master, optionally filtered by date."""
    db = await get_db()
    if preferred_date:
        cur = await db.execute(
            """
            SELECT * FROM waitlist
            WHERE master_id = ? AND status = ?
              AND (preferred_date IS NULL OR preferred_date = ?)
            ORDER BY created_at
            """,
            (master_id, status, preferred_date),
        )
    else:
        cur = await db.execute(
            """
            SELECT * FROM waitlist
            WHERE master_id = ? AND status = ?
            ORDER BY created_at
            """,
            (master_id, status),
        )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def get_client_waitlist(telegram_id: int) -> list[dict]:
    """Get waitlist entries for a client."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT * FROM waitlist
        WHERE client_telegram_id = ? AND status = 'waiting'
        ORDER BY created_at
        """,
        (telegram_id,),
    )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def update_waitlist_status(waitlist_id: int, status: str) -> bool:
    """Update waitlist entry status."""
    db = await get_db()
    cur = await db.execute(
        "UPDATE waitlist SET status = ? WHERE id = ?",
        (status, waitlist_id),
    )
    await db.commit()
    return cur.rowcount > 0


async def mark_waitlist_notified(waitlist_id: int) -> bool:
    """Mark waitlist entry as notified with current timestamp."""
    db = await get_db()
    cur = await db.execute(
        """
        UPDATE waitlist
        SET status = 'notified', notified_at = datetime('now')
        WHERE id = ?
        """,
        (waitlist_id,),
    )
    await db.commit()
    return cur.rowcount > 0


async def cancel_waitlist_entry(waitlist_id: int, telegram_id: int) -> bool:
    """Cancel a waitlist entry (only for the owner)."""
    db = await get_db()
    cur = await db.execute(
        """
        UPDATE waitlist
        SET status = 'cancelled'
        WHERE id = ? AND client_telegram_id = ? AND status = 'waiting'
        """,
        (waitlist_id, telegram_id),
    )
    await db.commit()
    return cur.rowcount > 0


# ── Review operations ──────────────────────────────────────────────────────────


async def create_review(
    booking_id: int,
    telegram_id: int,
    rating: int,
    comment: str | None = None,
) -> int:
    """Create a review for a completed booking. Returns review ID."""
    db = await get_db()
    cur = await db.execute(
        """
        INSERT INTO reviews (booking_id, client_telegram_id, rating, comment)
        VALUES (?, ?, ?, ?)
        """,
        (booking_id, telegram_id, rating, comment),
    )
    await db.commit()
    return cur.lastrowid or 0


async def get_review_for_booking(booking_id: int) -> dict | None:
    """Get review for a specific booking (if exists)."""
    db = await get_db()
    cur = await db.execute(
        "SELECT * FROM reviews WHERE booking_id = ?",
        (booking_id,),
    )
    row = await cur.fetchone()
    return dict(row) if row else None


async def get_master_reviews(master_id: str, limit: int = 50) -> list[dict]:
    """Get recent reviews for a master."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT r.*, b.service_id, b.booking_date
        FROM reviews r
        JOIN bookings b ON b.id = r.booking_id
        WHERE b.master_id = ?
        ORDER BY r.created_at DESC
        LIMIT ?
        """,
        (master_id, limit),
    )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def get_master_rating_stats(master_id: str) -> dict:
    """Get rating statistics for a master."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT
            COUNT(*) AS total,
            AVG(r.rating) AS avg_rating,
            SUM(CASE WHEN r.rating = 5 THEN 1 ELSE 0 END) AS five_star,
            SUM(CASE WHEN r.rating = 4 THEN 1 ELSE 0 END) AS four_star,
            SUM(CASE WHEN r.rating = 3 THEN 1 ELSE 0 END) AS three_star,
            SUM(CASE WHEN r.rating = 2 THEN 1 ELSE 0 END) AS two_star,
            SUM(CASE WHEN r.rating = 1 THEN 1 ELSE 0 END) AS one_star
        FROM reviews r
        JOIN bookings b ON b.id = r.booking_id
        WHERE b.master_id = ?
        """,
        (master_id,),
    )
    row = await cur.fetchone()
    return {
        "total": int(row["total"] or 0),
        "avg_rating": round(float(row["avg_rating"] or 0), 2),
        "five_star": int(row["five_star"] or 0),
        "four_star": int(row["four_star"] or 0),
        "three_star": int(row["three_star"] or 0),
        "two_star": int(row["two_star"] or 0),
        "one_star": int(row["one_star"] or 0),
    }


async def get_bookings_awaiting_review(telegram_id: int) -> list[dict]:
    """Get completed bookings that don't have reviews yet."""
    db = await get_db()
    cur = await db.execute(
        """
        SELECT b.*
        FROM bookings b
        LEFT JOIN reviews r ON r.booking_id = b.id
        WHERE b.client_telegram_id = ?
          AND b.status = 'completed'
          AND r.id IS NULL
          AND b.booking_date >= date('now', '-7 days', 'localtime')
        ORDER BY b.booking_date DESC
        """,
        (telegram_id,),
    )
    rows = await cur.fetchall()
    return [dict(r) for r in rows]
