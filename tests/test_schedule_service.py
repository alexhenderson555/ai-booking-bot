"""Tests for schedule_service slot calculation."""

from __future__ import annotations

from datetime import date, time
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from bot.services.schedule_service import (
    get_available_dates,
    get_available_slots,
    get_master_hours,
    _parse_range,
)


class TestParseRange:
    def test_normal_range(self) -> None:
        result = _parse_range("09:00-18:00")
        assert result == (time(9, 0), time(18, 0))

    def test_none(self) -> None:
        assert _parse_range(None) is None

    def test_empty(self) -> None:
        assert _parse_range("") is None


class TestGetMasterHours:
    def test_working_day(self) -> None:
        master = MagicMock()
        master.schedule = {"mon": "09:00-18:00", "tue": None}
        # Monday
        result = get_master_hours(master, date(2026, 4, 13))
        assert result == (time(9, 0), time(18, 0))

    def test_day_off(self) -> None:
        master = MagicMock()
        master.schedule = {"mon": "09:00-18:00", "tue": None}
        # Tuesday
        result = get_master_hours(master, date(2026, 4, 14))
        assert result is None


@pytest.fixture
def mock_cfg():
    master = MagicMock()
    master.id = "anna"
    master.name = "Anna"
    master.schedule = {
        "mon": "09:00-18:00",
        "tue": "09:00-18:00",
        "wed": "09:00-18:00",
        "thu": "09:00-18:00",
        "fri": "09:00-18:00",
        "sat": "10:00-17:00",
        "sun": None,
    }

    cfg = MagicMock()
    cfg.get_master_by_id = lambda mid: master if mid == "anna" else None
    cfg.business.slot_buffer_min = 0
    cfg.business.peak_hours = ""
    cfg.business.min_duration_peak_min = 0
    cfg.business.booking_mode = "exclusive"
    cfg.get_service_by_id = lambda sid: None
    return cfg


class TestGetAvailableDates:
    def test_returns_working_days(self, mock_cfg: MagicMock) -> None:
        with patch("bot.services.schedule_service.get_config", return_value=mock_cfg):
            with patch("bot.services.schedule_service.today_tz", return_value=date(2026, 4, 13)):  # Monday
                dates = get_available_dates("anna", days_ahead=7)
        # Mon-Fri + Sat = 6 working days in 7 days (Sunday off)
        assert len(dates) == 6
        assert date(2026, 4, 19) not in dates  # Sunday

    def test_unknown_master(self, mock_cfg: MagicMock) -> None:
        with patch("bot.services.schedule_service.get_config", return_value=mock_cfg):
            with patch("bot.services.schedule_service.today_tz", return_value=date(2026, 4, 13)):
                dates = get_available_dates("unknown", days_ahead=7)
        assert dates == []


@pytest.mark.asyncio
class TestGetAvailableSlots:
    async def test_no_bookings_returns_full_range(self, mock_cfg: MagicMock) -> None:
        with (
            patch("bot.services.schedule_service.get_config", return_value=mock_cfg),
            patch(
                "bot.services.schedule_service.get_bookings_for_date",
                new_callable=AsyncMock,
                return_value=[],
            ),
            patch("bot.services.schedule_service.now_tz") as mock_now,
        ):
            mock_now.return_value = MagicMock(
                date=lambda: date(2026, 4, 12),  # Saturday: different date
                hour=0,
                minute=0,
            )
            # Monday, 60-min service, 09:00-18:00 → slots every 30 min
            slots = await get_available_slots("anna", date(2026, 4, 13), 60)
        # 09:00 to 17:00 (last slot that fits 60 min before 18:00)
        assert "09:00" in slots
        assert "17:00" in slots
        assert "17:30" not in slots  # would end at 18:30, past closing

    async def test_busy_slot_excluded(self, mock_cfg: MagicMock) -> None:
        bookings = [
            {"booking_time": "10:00", "duration_min": 60, "service_id": "x", "notes": None},
        ]
        with (
            patch("bot.services.schedule_service.get_config", return_value=mock_cfg),
            patch(
                "bot.services.schedule_service.get_bookings_for_date",
                new_callable=AsyncMock,
                return_value=bookings,
            ),
            patch("bot.services.schedule_service.now_tz") as mock_now,
        ):
            mock_now.return_value = MagicMock(
                date=lambda: date(2026, 4, 12),
                hour=0,
                minute=0,
            )
            slots = await get_available_slots("anna", date(2026, 4, 13), 60)
        assert "10:00" not in slots
        assert "10:30" not in slots  # overlaps with 10:00-11:00 booking
        assert "09:00" in slots
        assert "11:00" in slots

    async def test_unknown_master_empty(self, mock_cfg: MagicMock) -> None:
        with patch("bot.services.schedule_service.get_config", return_value=mock_cfg):
            slots = await get_available_slots("unknown", date(2026, 4, 13), 60)
        assert slots == []

    async def test_day_off_empty(self, mock_cfg: MagicMock) -> None:
        with (
            patch("bot.services.schedule_service.get_config", return_value=mock_cfg),
        ):
            # Sunday is day off
            slots = await get_available_slots("anna", date(2026, 4, 19), 60)
        assert slots == []
