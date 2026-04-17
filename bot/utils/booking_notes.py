"""Structured data stored in booking `notes` (JSON from extra form fields)."""

from __future__ import annotations

import json


def parse_requested_units(notes: str | None) -> int:
    """How many slot units this booking consumes (capacity / tickets / party size)."""
    if not notes or not notes.strip():
        return 1
    try:
        payload = json.loads(notes)
        if not isinstance(payload, dict):
            return 1
        for key in ("ticket_qty", "party_size", "participants"):
            value = payload.get(key)
            if value is not None and str(value).strip().isdigit():
                return max(1, int(str(value).strip()))
    except (json.JSONDecodeError, TypeError, ValueError):
        return 1
    return 1
