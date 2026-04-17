"""Tests for database initialization and incremental migrations."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import aiosqlite
import pytest

from bot.models import database as db_mod


async def _columns_of(conn: aiosqlite.Connection, table: str) -> set[str]:
    cur = await conn.execute(f"PRAGMA table_info({table})")
    return {row[1] for row in await cur.fetchall()}


@pytest.mark.asyncio
async def test_init_db_applies_all_migrations(tmp_path: Path) -> None:
    """Fresh DB gets both schema tables and incremental columns applied."""
    db_path = tmp_path / "fresh.db"
    try:
        conn = await db_mod.init_db(db_path)

        booking_cols = await _columns_of(conn, "bookings")
        assert {
            "location_id",
            "payment_status",
            "payment_provider",
            "payment_external_id",
            "payment_amount_kopeks",
        }.issubset(booking_cols)

        client_cols = await _columns_of(conn, "clients")
        assert {"channel", "channel_peer_id"}.issubset(client_cols)
    finally:
        await db_mod.close_db()


@pytest.mark.asyncio
async def test_migration_failure_rolls_back_and_unsets_global(tmp_path: Path) -> None:
    """If one migration raises, prior ALTERs in the same transaction are rolled back."""
    db_path = tmp_path / "half.db"

    async def _boom(db: aiosqlite.Connection) -> None:
        # Simulate a partial migration: add a column, then fail.
        await db.execute(
            "ALTER TABLE bookings ADD COLUMN payment_status TEXT DEFAULT ''"
        )
        raise RuntimeError("simulated migration failure")

    # Patch the second migration so the first one runs to completion, then this blows up.
    with patch.object(db_mod, "_migrate_bookings_extensions", _boom):
        with pytest.raises(RuntimeError, match="simulated"):
            await db_mod.init_db(db_path)

    # The global must NOT reference the failed connection.
    assert db_mod._db is None, "Global _db should be unset after init failure"

    # Re-open directly and verify nothing from the aborted migration survived.
    raw = await aiosqlite.connect(str(db_path))
    try:
        cols = await _columns_of(raw, "bookings")
        # payment_status was ALTER'd inside the rolled-back transaction — it must be gone.
        assert "payment_status" not in cols, (
            "Half-migrated column persisted: rollback is not working"
        )
        # ...and channel columns from the earlier migration must also be rolled back,
        # since they share the single transaction.
        client_cols = await _columns_of(raw, "clients")
        assert "channel" not in client_cols
    finally:
        await raw.close()


@pytest.mark.asyncio
async def test_init_db_is_idempotent(tmp_path: Path) -> None:
    """Calling init_db twice on the same path should succeed without side-effects."""
    db_path = tmp_path / "idempotent.db"
    try:
        await db_mod.init_db(db_path)
        await db_mod.close_db()
        # Second run on an already-migrated DB should be a no-op for migrations.
        conn = await db_mod.init_db(db_path)
        cols = await _columns_of(conn, "bookings")
        assert "location_id" in cols
    finally:
        await db_mod.close_db()
