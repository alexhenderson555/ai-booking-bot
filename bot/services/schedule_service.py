"""Available time-slot calculation.

Given a master's schedule and existing bookings, compute free slots for a
specific date.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
import json
from typing import Optional

from bot.models.database import get_bookings_for_date
from bot.utils.config_loader import get_config, MasterConfig

# Day-of-week name mapping (Python weekday index -> yaml key)
_DOW = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]

SLOT_STEP_MIN = 30  # granularity of bookable slots


def _parse_range(raw: str | None) -> tuple[time, time] | None:
    """Parse '09:00-18:00' into (time(9,0), time(18,0)). Returns None if closed."""
    if not raw:
        return None
    start_s, end_s = raw.split("-")
    sh, sm = map(int, start_s.split(":"))
    eh, em = map(int, end_s.split(":"))
    return time(sh, sm), time(eh, em)


def _parse_units(notes: str | None) -> int:
    """Extract slot units from notes payload for capacity mode."""
    if not notes:
        return 1
    try:
        payload = json.loads(notes)
        for key in ("ticket_qty", "party_size", "participants"):
            value = payload.get(key)
            if value is not None and str(value).strip().isdigit():
                return max(1, int(str(value).strip()))
    except Exception:
        return 1
    return 1


def _parse_peak_hours(raw: str) -> tuple[int, int] | None:
    if not raw:
        return None
    try:
        start_s, end_s = raw.split("-")
        sh, sm = map(int, start_s.split(":"))
        eh, em = map(int, end_s.split(":"))
        return sh * 60 + sm, eh * 60 + em
    except Exception:
        return None


def get_master_hours(master: MasterConfig, target_date: date) -> tuple[time, time] | None:
    """Return working hours for a master on a specific date. None = day off."""
    dow = _DOW[target_date.weekday()]
    raw = master.schedule.get(dow)
    return _parse_range(raw)


async def get_available_slots(
    master_id: str,
    target_date: date,
    duration_min: int,
    service_id: str | None = None,
    requested_units: int = 1,
) -> list[str]:
    """Return a list of available start-times (HH:MM) for the given master,
    date, and service duration.

    Algorithm:
        1. Get master's working range for that day.
        2. Fetch all confirmed bookings.
        3. Generate all possible start times at SLOT_STEP_MIN intervals.
        4. For each candidate, check it doesn't overlap any existing booking.
        5. Also skip slots that are in the past (if target_date is today).
    """
    cfg = get_config()
    master = cfg.get_master_by_id(master_id)
    if not master:
        return []

    hours = get_master_hours(master, target_date)
    if not hours:
        return []  # day off

    start_h, end_h = hours
    bookings = await get_bookings_for_date(target_date.isoformat(), master_id)

    # Build busy intervals as (start_minutes, end_minutes) from midnight
    busy: list[tuple[int, int, dict]] = []
    buffer_min = max(0, cfg.business.slot_buffer_min)
    for b in bookings:
        bh, bm = map(int, b["booking_time"].split(":"))
        b_start = bh * 60 + bm
        b_end = b_start + b["duration_min"] + buffer_min
        busy.append((b_start, b_end, b))

    work_start = start_h.hour * 60 + start_h.minute
    work_end = end_h.hour * 60 + end_h.minute

    now = datetime.now()
    is_today = target_date == now.date()
    now_minutes = now.hour * 60 + now.minute if is_today else 0

    slots: list[str] = []
    t = work_start
    while t + duration_min <= work_end:
        if is_today and t <= now_minutes:
            t += SLOT_STEP_MIN
            continue

        peak = _parse_peak_hours(cfg.business.peak_hours)
        if peak and cfg.business.min_duration_peak_min > 0:
            peak_start, peak_end = peak
            if peak_start <= t < peak_end and duration_min < cfg.business.min_duration_peak_min:
                t += SLOT_STEP_MIN
                continue

        # Check overlap with any busy interval
        candidate_end = t + duration_min
        conflict = False
        if cfg.business.booking_mode == "capacity" and service_id:
            service = cfg.get_service_by_id(service_id)
            slot_capacity = max(1, service.slot_capacity if service else 1)

            slot_units = 0
            for bs, be, booking in busy:
                overlap = not (candidate_end <= bs or t >= be)
                if not overlap:
                    continue

                if bs == t and booking.get("service_id") == service_id:
                    slot_units += _parse_units(booking.get("notes"))
                else:
                    conflict = True
                    break
            if not conflict and slot_units + max(1, requested_units) > slot_capacity:
                conflict = True
        else:
            conflict = any(not (candidate_end <= bs or t >= be) for bs, be, _ in busy)

        if not conflict:
            hh = t // 60
            mm = t % 60
            slots.append(f"{hh:02d}:{mm:02d}")

        t += SLOT_STEP_MIN

    return slots


def get_available_dates(master_id: str, days_ahead: int = 14) -> list[date]:
    """Return upcoming dates when the master is working (no DB check, just schedule)."""
    cfg = get_config()
    master = cfg.get_master_by_id(master_id)
    if not master:
        return []

    today = date.today()
    result: list[date] = []
    for i in range(days_ahead):
        d = today + timedelta(days=i)
        if get_master_hours(master, d) is not None:
            result.append(d)
    return result
