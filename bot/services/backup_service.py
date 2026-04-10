"""Database backup helpers."""

from __future__ import annotations

import logging
from pathlib import Path

import aiosqlite

from bot.models.database import _resolve_db_path, get_db
from bot.settings import settings
from bot.utils.timezone import now_tz

logger = logging.getLogger(__name__)


async def create_db_backup() -> Path | None:
    """Create a timestamped backup copy of SQLite DB using the online backup API."""
    db_path = _resolve_db_path()
    if not db_path.exists():
        logger.warning("Backup skipped: DB file does not exist: %s", db_path)
        return None

    backup_dir = Path("data/backups")
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = now_tz().strftime("%Y%m%d-%H%M%S")
    backup_path = backup_dir / f"bookings-{timestamp}.db"

    try:
        db = await get_db()
        async with aiosqlite.connect(str(backup_path)) as backup_db:
            await db.backup(backup_db)
    except Exception:
        logger.exception("SQLite backup failed")
        return None
    logger.info("Database backup created: %s", backup_path)
    _prune_old_backups(backup_dir)
    return backup_path


def _prune_old_backups(backup_dir: Path) -> None:
    """Удаляет старые `bookings-*.db`, оставляя последние ``backup_keep_count`` по дате изменения."""
    keep = settings.backup_keep_count
    if keep <= 0:
        return
    files = sorted(
        backup_dir.glob("bookings-*.db"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for old in files[keep:]:
        try:
            old.unlink()
            logger.info("Removed old backup: %s", old)
        except OSError as e:
            logger.warning("Could not remove old backup %s: %s", old, e)
