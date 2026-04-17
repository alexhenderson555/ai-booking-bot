"""Unit tests for slot / schedule parsing (no DB, no Telegram)."""

from __future__ import annotations

from datetime import date, time

import pytest

from bot.services.schedule_service import (
    SLOT_STEP_MIN,
    _parse_peak_hours,
    _parse_range,
    get_master_hours,
)
from bot.utils.booking_notes import parse_requested_units
from bot.utils.config_loader import MasterConfig


def test_parse_range_open_day():
    start, end = _parse_range("09:00-18:00")
    assert start == time(9, 0)
    assert end == time(18, 0)


def test_parse_range_midnight_cross():
    start, end = _parse_range("22:00-23:30")
    assert start == time(22, 0)
    assert end == time(23, 30)


def test_parse_range_none_for_empty():
    assert _parse_range(None) is None
    assert _parse_range("") is None


def test_parse_peak_hours():
    p = _parse_peak_hours("18:00-21:00")
    assert p is not None
    assert p == (18 * 60, 21 * 60)


def test_parse_peak_hours_invalid():
    assert _parse_peak_hours("") is None
    assert _parse_peak_hours("bad") is None


def test_parse_requested_units_from_notes_json():
    assert parse_requested_units('{"ticket_qty": 3}') == 3
    assert parse_requested_units('{"party_size": "2"}') == 2
    assert parse_requested_units(None) == 1


def test_get_master_hours_respects_weekday():
    m = MasterConfig(
        id="m1",
        name="Test",
        specializations=["x"],
        schedule={
            "mon": "10:00-14:00",
            "tue": None,
        },
    )
    # 2026-04-06 is Monday
    mon = date(2026, 4, 6)
    assert get_master_hours(m, mon) == (time(10, 0), time(14, 0))
    tue = date(2026, 4, 7)
    assert get_master_hours(m, tue) is None


def test_slot_step_constant():
    assert SLOT_STEP_MIN == 30
