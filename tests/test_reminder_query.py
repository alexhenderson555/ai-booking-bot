"""Tests for the reminder-scan query and its supporting partial index."""

from __future__ import annotations

from pathlib import Path

import aiosqlite
import pytest

from bot.models import database as db_mod


async def _fresh_db(tmp_path: Path) -> aiosqlite.Connection:
    return await db_mod.init_db(tmp_path / "reminder.db")


@pytest.mark.asyncio
async def test_reminder_partial_index_is_created(tmp_path: Path) -> None:
    """Migration step creates the partial index covering the hot reminder query."""
    try:
        conn = await _fresh_db(tmp_path)
        cur = await conn.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type='index' AND name='idx_bookings_reminder_pending'"
        )
        row = await cur.fetchone()
        assert row is not None, "Reminder partial index was not created by migrations"
    finally:
        await db_mod.close_db()


@pytest.mark.asyncio
async def test_reminder_query_uses_partial_index(tmp_path: Path) -> None:
    """EXPLAIN QUERY PLAN confirms SQLite uses our partial index, not a full scan."""
    try:
        conn = await _fresh_db(tmp_path)
        cur = await conn.execute(
            """
            EXPLAIN QUERY PLAN
            SELECT b.*, c.channel, c.channel_peer_id
            FROM bookings b LEFT JOIN clients c ON c.telegram_id = b.client_telegram_id
            WHERE b.booking_date = ? AND b.booking_time <= ?
              AND b.status = 'confirmed' AND b.reminder_sent = 0
            """,
            ("2026-01-01", "12:00"),
        )
        rows = await cur.fetchall()
        plan = " | ".join(str(r[3]) for r in rows)
        assert "idx_bookings_reminder_pending" in plan, (
            f"Expected partial index to be chosen, got plan: {plan}"
        )
    finally:
        await db_mod.close_db()


@pytest.mark.asyncio
async def test_get_unreminded_bookings_joins_client_channel(tmp_path: Path) -> None:
    """Result rows include client_channel/client_peer_id so the service avoids N+1 calls."""
    try:
        conn = await _fresh_db(tmp_path)
        # Seed a client (telegram channel) and a due confirmed booking.
        await conn.execute(
            """
            INSERT INTO clients (telegram_id, first_name, channel, channel_peer_id)
            VALUES (?, ?, ?, ?)
            """,
            (111, "Anna", "telegram", "111"),
        )
        await conn.execute(
            """
            INSERT INTO bookings (client_telegram_id, service_id, master_id,
                booking_date, booking_time, duration_min, price, status, reminder_sent)
            VALUES (?, 'svc', 'mst', '2026-01-01', '09:00', 60, 1000, 'confirmed', 0)
            """,
            (111,),
        )
        await conn.commit()

        rows = await db_mod.get_unreminded_bookings("2026-01-01", "10:00")
        assert len(rows) == 1
        r = rows[0]
        assert r["client_channel"] == "telegram"
        assert r["client_peer_id"] == "111"
        # Existing booking columns are still present.
        assert r["booking_time"] == "09:00"
        assert r["status"] == "confirmed"
    finally:
        await db_mod.close_db()


@pytest.mark.asyncio
async def test_get_unreminded_bookings_skips_already_reminded(tmp_path: Path) -> None:
    """reminder_sent=1 rows are excluded from the scan."""
    try:
        conn = await _fresh_db(tmp_path)
        await conn.execute(
            "INSERT INTO clients (telegram_id, channel, channel_peer_id) VALUES (?, ?, ?)",
            (222, "telegram", "222"),
        )
        await conn.execute(
            """
            INSERT INTO bookings (client_telegram_id, service_id, master_id,
                booking_date, booking_time, duration_min, price, status, reminder_sent)
            VALUES (?, 'svc', 'mst', '2026-01-01', '09:00', 60, 1000, 'confirmed', 1)
            """,
            (222,),
        )
        await conn.commit()

        rows = await db_mod.get_unreminded_bookings("2026-01-01", "10:00")
        assert rows == []
    finally:
        await db_mod.close_db()
