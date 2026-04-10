"""Timezone-aware helpers for the business timezone."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from bot.settings import settings


def _tz() -> ZoneInfo:
    return ZoneInfo(settings.timezone)


def now_tz() -> datetime:
    """Return the current datetime in the business timezone."""
    return datetime.now(tz=_tz())


def today_tz() -> date:
    """Return today's date in the business timezone."""
    return now_tz().date()
