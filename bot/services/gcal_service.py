"""Google Calendar integration — create, read, and delete events.

This module provides optional two-way sync between bookings and Google Calendar.
If credentials are not configured, all functions silently return without error
so the bot works fine without Calendar integration.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo

from bot.settings import settings

logger = logging.getLogger(__name__)

PROJ_ROOT = Path(__file__).resolve().parent.parent.parent
AUTO_CALENDAR_ID_FILE = PROJ_ROOT / "data" / "google_calendar_id.txt"

_service = None  # Google Calendar API service object
_calendar_id: str = "primary"
_enabled: bool = False


def _resolve_auto_calendar_id(service: object, auto_summary: str | None) -> str:
    """Use saved id or create a secondary calendar and persist its id."""
    AUTO_CALENDAR_ID_FILE.parent.mkdir(parents=True, exist_ok=True)
    if AUTO_CALENDAR_ID_FILE.is_file():
        saved = AUTO_CALENDAR_ID_FILE.read_text(encoding="utf-8").strip()
        if saved:
            logger.info("Google Calendar: using auto-saved calendar id from %s", AUTO_CALENDAR_ID_FILE)
            return saved

    base = (auto_summary or "").strip()
    summary = f"{base} — запИИсь" if base else "запИИсь"
    body = {"summary": summary, "timeZone": settings.timezone}
    cal = service.calendars().insert(body=body).execute()  # type: ignore[union-attr]
    new_id = cal.get("id")
    if not new_id:
        raise RuntimeError("Google Calendar API returned no calendar id")
    AUTO_CALENDAR_ID_FILE.write_text(new_id + "\n", encoding="utf-8")
    logger.info(
        "Google Calendar: created secondary calendar %r (%s) — id saved to %s",
        summary,
        new_id,
        AUTO_CALENDAR_ID_FILE,
    )
    return new_id


async def init_gcal(
    credentials_file: str,
    calendar_id: str = "primary",
    *,
    auto_calendar_summary: str | None = None,
) -> bool:
    """Initialize Google Calendar API client.

    Returns True if successfully connected, False if credentials are missing
    or invalid.
    """
    global _service, _calendar_id, _enabled

    cred_path = Path(credentials_file)
    if not cred_path.exists():
        logger.info("Google Calendar credentials not found at %s — integration disabled", cred_path)
        return False

    token_path = cred_path.parent / "token.json"
    raw_id = calendar_id.strip()
    if raw_id.lower() == "auto":
        _calendar_id = "primary"  # placeholder until resolved after build
    else:
        _calendar_id = raw_id or "primary"

    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build

        SCOPES = ["https://www.googleapis.com/auth/calendar"]

        creds: Optional[Credentials] = None

        if token_path.exists():
            creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(str(cred_path), SCOPES)
                creds = flow.run_local_server(port=0)

            # Save token for next run
            token_path.write_text(creds.to_json())

        _service = build("calendar", "v3", credentials=creds)

        if raw_id.lower() == "auto":
            _calendar_id = await asyncio.to_thread(
                _resolve_auto_calendar_id, _service, auto_calendar_summary
            )
        elif not raw_id:
            _calendar_id = "primary"

        _enabled = True
        logger.info("Google Calendar integration enabled (calendar: %s)", _calendar_id)
        return True

    except Exception:
        logger.exception("Failed to initialize Google Calendar")
        _enabled = False
        return False


def is_enabled() -> bool:
    """Check if Google Calendar integration is active."""
    return _enabled


async def create_event(
    summary: str,
    description: str,
    start_datetime: datetime,
    duration_min: int,
    location: str = "",
) -> str | None:
    """Create a calendar event and return its ID. Returns None if disabled."""
    if not _enabled or not _service:
        return None

    end_datetime = start_datetime + timedelta(minutes=duration_min)
    tz_name = settings.timezone

    event_body = {
        "summary": summary,
        "description": description,
        "location": location,
        "start": {
            "dateTime": start_datetime.isoformat(),
            "timeZone": tz_name,
        },
        "end": {
            "dateTime": end_datetime.isoformat(),
            "timeZone": tz_name,
        },
        "reminders": {
            "useDefault": False,
            "overrides": [
                {"method": "popup", "minutes": 60},
            ],
        },
    }

    try:
        request = _service.events().insert(  # type: ignore[union-attr]
            calendarId=_calendar_id, body=event_body
        )
        event = await asyncio.to_thread(request.execute)
        event_id = event.get("id")
        logger.info("Created Google Calendar event: %s", event_id)
        return event_id
    except Exception:
        logger.exception("Failed to create Google Calendar event")
        return None


async def delete_event(event_id: str) -> bool:
    """Delete a calendar event by ID. Returns True if successful."""
    if not _enabled or not _service:
        return False

    try:
        request = _service.events().delete(  # type: ignore[union-attr]
            calendarId=_calendar_id, eventId=event_id
        )
        await asyncio.to_thread(request.execute)
        logger.info("Deleted Google Calendar event: %s", event_id)
        return True
    except Exception:
        logger.exception("Failed to delete Google Calendar event %s", event_id)
        return False


async def get_busy_slots(date_str: str) -> list[tuple[str, str]]:
    """Return busy time ranges for a given date as list of (start_time, end_time).

    Useful for cross-referencing with the schedule to detect events added
    manually in Google Calendar (e.g., lunch breaks, personal events).
    """
    if not _enabled or not _service:
        return []

    try:
        tz = ZoneInfo(settings.timezone)
        d = date.fromisoformat(date_str)
        start = datetime.combine(d, time.min, tzinfo=tz).isoformat()
        end = datetime.combine(d, time(23, 59, 59), tzinfo=tz).isoformat()

        body = {
            "timeMin": start,
            "timeMax": end,
            "items": [{"id": _calendar_id}],
        }

        request = _service.freebusy().query(body=body)  # type: ignore[union-attr]
        result = await asyncio.to_thread(request.execute)
        busy = result["calendars"][_calendar_id]["busy"]

        slots = []
        for b in busy:
            s = datetime.fromisoformat(b["start"]).strftime("%H:%M")
            e = datetime.fromisoformat(b["end"]).strftime("%H:%M")
            slots.append((s, e))
        return slots

    except Exception:
        logger.exception("Failed to query Google Calendar freebusy")
        return []
