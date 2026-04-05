"""Database backup helpers."""

from __future__ import annotations

import logging
import shutil
from datetime import datetime
from pathlib import Path

from bot.settings import settings

logger = logging.getLogger(__name__)


def _resolve_db_path() -> Path:
    """Resolve SQLite file path from database_url."""
    url = settings.database_url
    if url.startswith("sqlite"):
        return Path(url.split("///", 1)[-1])
    return Path("data/bookings.db")


async def create_db_backup() -> Path | None:
    """Create a timestamped backup copy of SQLite DB."""
    db_path = _resolve_db_path()
    if not db_path.exists():
        logger.warning("Backup skipped: DB file does not exist: %s", db_path)
        return None

    backup_dir = Path("data/backups")
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = backup_dir / f"bookings-{timestamp}.db"

    shutil.copy2(db_path, backup_path)
    logger.info("Database backup created: %s", backup_path)
    return backup_path
