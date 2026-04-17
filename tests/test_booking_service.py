"""Tests for booking_service (mocked DB / calendar)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from bot.models.database import BookingConflictError
from bot.services.booking_service import SlotUnavailableError, book_appointment


@pytest.fixture
def mock_cfg():
    svc = MagicMock()
    svc.duration_min = 60
    svc.price = 2000
    svc.id = "haircut"
    svc.name = "Cut"
    svc.category = "Hair"
    m = MagicMock()
    m.name = "Anna"
    cfg = MagicMock()
    cfg.get_service_by_id = lambda sid: svc if sid == "haircut" else None
    cfg.get_master_by_id = lambda mid: m if mid == "anna" else None
    cfg.business.staff_label = "master"
    cfg.business.address = "Addr"
    return cfg


@pytest.mark.asyncio
async def test_book_appointment_success(mock_cfg):
    with (
        patch("bot.services.booking_service.get_config", return_value=mock_cfg),
        patch(
            "bot.services.booking_service.get_available_slots",
            new_callable=AsyncMock,
            return_value=["10:00", "11:00"],
        ),
        patch("bot.services.booking_service.upsert_client", new_callable=AsyncMock),
        patch(
            "bot.services.booking_service.create_booking",
            new_callable=AsyncMock,
            return_value=42,
        ),
        patch("bot.services.booking_service.gcal_enabled", return_value=False),
    ):
        bid = await book_appointment(
            123,
            "haircut",
            "anna",
            "2026-04-10",
            "10:00",
            phone="+1",
            first_name="Bob",
        )
        assert bid == 42


@pytest.mark.asyncio
async def test_book_appointment_rejects_unavailable_slot(mock_cfg):
    with (
        patch("bot.services.booking_service.get_config", return_value=mock_cfg),
        patch(
            "bot.services.booking_service.get_available_slots",
            new_callable=AsyncMock,
            return_value=["11:00"],
        ),
    ):
        with pytest.raises(SlotUnavailableError):
            await book_appointment(
                123,
                "haircut",
                "anna",
                "2026-04-10",
                "10:00",
            )


@pytest.mark.asyncio
async def test_book_appointment_maps_db_conflict(mock_cfg):
    with (
        patch("bot.services.booking_service.get_config", return_value=mock_cfg),
        patch(
            "bot.services.booking_service.get_available_slots",
            new_callable=AsyncMock,
            return_value=["10:00"],
        ),
        patch("bot.services.booking_service.upsert_client", new_callable=AsyncMock),
        patch(
            "bot.services.booking_service.create_booking",
            new_callable=AsyncMock,
            side_effect=BookingConflictError(),
        ),
        patch("bot.services.booking_service.gcal_enabled", return_value=False),
    ):
        with pytest.raises(SlotUnavailableError):
            await book_appointment(
                123,
                "haircut",
                "anna",
                "2026-04-10",
                "10:00",
            )
