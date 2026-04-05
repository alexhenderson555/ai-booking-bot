"""Google Calendar integration — create, read, and delete events.

This module provides optional two-way sync between bookings and Google Calendar.
If credentials are not configured, all functions silently return without error
so the bot works fine without Calendar integration.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

_service = None  # Google Calendar API service object
_calendar_id: str = "primary"
_enabled: bool = False


async def init_gcal(credentials_file: str, calendar_id: str = "primary") -> bool:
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
    _calendar_id = calendar_id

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

    event_body = {
        "summary": summary,
        "description": description,
        "location": location,
        "start": {
            "dateTime": start_datetime.isoformat(),
            "timeZone": "Europe/Moscow",
        },
        "end": {
            "dateTime": end_datetime.isoformat(),
            "timeZone": "Europe/Moscow",
        },
        "reminders": {
            "useDefault": False,
            "overrides": [
                {"method": "popup", "minutes": 60},
            ],
        },
    }

    try:
        event = _service.events().insert(  # type: ignore[union-attr]
            calendarId=_calendar_id, body=event_body
        ).execute()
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
        _service.events().delete(  # type: ignore[union-attr]
            calendarId=_calendar_id, eventId=event_id
        ).execute()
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
        start = f"{date_str}T00:00:00+03:00"
        end = f"{date_str}T23:59:59+03:00"

        body = {
            "timeMin": start,
            "timeMax": end,
            "items": [{"id": _calendar_id}],
        }

        result = _service.freebusy().query(body=body).execute()  # type: ignore[union-attr]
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
