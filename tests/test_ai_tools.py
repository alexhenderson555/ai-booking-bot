"""Tests for AI tool definitions and execution."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch
from datetime import date

import pytest

from bot.services.ai_tools import TOOL_DEFINITIONS, _execute_tool_call


@pytest.fixture
def mock_cfg():
    svc = MagicMock()
    svc.id = "haircut_std"
    svc.name = "Стрижка женская"
    svc.duration_min = 60
    svc.price = 2500
    svc.category = "Стрижка"
    svc.slot_capacity = 1
    svc.price_modifiers = {}

    master = MagicMock()
    master.id = "master_anna"
    master.name = "Анна"
    master.specializations = ["Стрижка"]

    cfg = MagicMock()
    cfg.services = [svc]
    cfg.get_service_by_id = lambda sid: svc if sid == "haircut_std" else None
    cfg.get_master_by_id = lambda mid: master if mid == "master_anna" else None
    cfg.get_masters_for_service = lambda sid: [master] if sid == "haircut_std" else []
    cfg.get_staff = lambda: [master]
    return cfg


class TestToolDefinitions:
    """Ensure all expected tools are present."""

    def test_all_tools_present(self) -> None:
        names = {t["function"]["name"] for t in TOOL_DEFINITIONS}
        expected = {
            "get_services",
            "get_masters_for_service",
            "check_available_slots",
            "create_booking",
            "get_my_bookings",
            "cancel_booking",
            "get_available_dates",
            "reschedule_booking",
            "get_last_booking",
            "add_to_waitlist",
            "get_my_waitlist",
        }
        assert expected == names

    def test_create_booking_has_phone_param(self) -> None:
        for t in TOOL_DEFINITIONS:
            if t["function"]["name"] == "create_booking":
                props = t["function"]["parameters"]["properties"]
                assert "client_phone" in props
                assert "client_name" in props
                break
        else:
            pytest.fail("create_booking not found in TOOL_DEFINITIONS")


@pytest.mark.asyncio
class TestExecuteToolCall:
    """Test tool execution with mocked config."""

    async def test_get_services(self, mock_cfg: MagicMock) -> None:
        with patch("bot.services.ai_tools.get_config", return_value=mock_cfg):
            result = await _execute_tool_call("get_services", {}, 123)
        data = json.loads(result)
        assert isinstance(data, list)
        assert data[0]["id"] == "haircut_std"

    async def test_get_masters_for_service(self, mock_cfg: MagicMock) -> None:
        with patch("bot.services.ai_tools.get_config", return_value=mock_cfg):
            result = await _execute_tool_call(
                "get_masters_for_service", {"service_id": "haircut_std"}, 123
            )
        data = json.loads(result)
        assert isinstance(data, list)
        assert data[0]["id"] == "master_anna"

    async def test_get_masters_for_unknown_service(self, mock_cfg: MagicMock) -> None:
        with patch("bot.services.ai_tools.get_config", return_value=mock_cfg):
            result = await _execute_tool_call(
                "get_masters_for_service", {"service_id": "unknown"}, 123
            )
        data = json.loads(result)
        assert "error" in data

    async def test_get_available_dates(self, mock_cfg: MagicMock) -> None:
        fake_dates = [date(2026, 4, 12), date(2026, 4, 13)]
        with (
            patch("bot.services.ai_tools.get_config", return_value=mock_cfg),
            patch(
                "bot.services.schedule_service.get_available_dates",
                return_value=fake_dates,
            ),
        ):
            result = await _execute_tool_call(
                "get_available_dates", {"master_id": "master_anna"}, 123
            )
        data = json.loads(result)
        assert data["dates"] == ["2026-04-12", "2026-04-13"]

    async def test_get_available_dates_empty(self, mock_cfg: MagicMock) -> None:
        with (
            patch("bot.services.ai_tools.get_config", return_value=mock_cfg),
            patch(
                "bot.services.schedule_service.get_available_dates",
                return_value=[],
            ),
        ):
            result = await _execute_tool_call(
                "get_available_dates", {"master_id": "master_anna"}, 123
            )
        data = json.loads(result)
        assert data["dates"] == []
        assert "message" in data

    async def test_check_available_slots(self, mock_cfg: MagicMock) -> None:
        with (
            patch("bot.services.ai_tools.get_config", return_value=mock_cfg),
            patch(
                "bot.services.schedule_service.get_available_slots",
                new_callable=AsyncMock,
                return_value=["10:00", "11:00"],
            ),
        ):
            result = await _execute_tool_call(
                "check_available_slots",
                {"master_id": "master_anna", "date": "2026-04-12", "service_id": "haircut_std"},
                123,
            )
        data = json.loads(result)
        assert data["available_slots"] == ["10:00", "11:00"]

    async def test_unknown_tool(self, mock_cfg: MagicMock) -> None:
        with patch("bot.services.ai_tools.get_config", return_value=mock_cfg):
            result = await _execute_tool_call("nonexistent_tool", {}, 123)
        data = json.loads(result)
        assert "error" in data

    async def test_reschedule_booking_success(self, mock_cfg: MagicMock) -> None:
        booking = {"client_telegram_id": 123, "status": "confirmed"}
        with (
            patch("bot.services.ai_tools.get_config", return_value=mock_cfg),
            patch("bot.models.database.get_booking", new_callable=AsyncMock, return_value=booking),
            patch(
                "bot.services.booking_service.reschedule_client_booking",
                new_callable=AsyncMock,
                return_value=True,
            ),
        ):
            result = await _execute_tool_call(
                "reschedule_booking",
                {"booking_id": 1, "new_date": "2026-04-15", "new_time": "14:00"},
                123,
            )
        data = json.loads(result)
        assert data["success"] is True

    async def test_reschedule_booking_wrong_user(self, mock_cfg: MagicMock) -> None:
        booking = {"client_telegram_id": 999, "status": "confirmed"}
        with (
            patch("bot.services.ai_tools.get_config", return_value=mock_cfg),
            patch("bot.models.database.get_booking", new_callable=AsyncMock, return_value=booking),
        ):
            result = await _execute_tool_call(
                "reschedule_booking",
                {"booking_id": 1, "new_date": "2026-04-15", "new_time": "14:00"},
                123,
            )
        data = json.loads(result)
        assert "error" in data


@pytest.mark.asyncio
class TestCreateBookingTwoPhase:
    """Two-phase booking: preview without side effects, then actual book on confirmed=true."""

    async def test_preview_does_not_book(self, mock_cfg: MagicMock) -> None:
        """Calling create_booking with confirmed=false returns a summary and does NOT book."""
        book_mock = AsyncMock(return_value=999)
        with (
            patch("bot.services.ai_tools.get_config", return_value=mock_cfg),
            patch(
                "bot.services.schedule_service.get_available_slots",
                new_callable=AsyncMock,
                return_value=["10:00", "14:00", "15:00"],
            ),
            patch("bot.services.booking_service.book_appointment", book_mock),
        ):
            result = await _execute_tool_call(
                "create_booking",
                {
                    "service_id": "haircut_std",
                    "master_id": "master_anna",
                    "date": "2026-04-20",
                    "time": "14:00",
                },
                123,
            )
        data = json.loads(result)
        assert data["status"] == "confirmation_required"
        assert data["summary"]["service"] == "Стрижка женская"
        assert data["summary"]["master"] == "Анна"
        assert data["summary"]["price"] == 2500
        assert data["summary"]["time"] == "14:00"
        book_mock.assert_not_called()

    async def test_confirm_true_actually_books(self, mock_cfg: MagicMock) -> None:
        book_mock = AsyncMock(return_value=42)
        with (
            patch("bot.services.ai_tools.get_config", return_value=mock_cfg),
            patch("bot.services.booking_service.book_appointment", book_mock),
        ):
            result = await _execute_tool_call(
                "create_booking",
                {
                    "service_id": "haircut_std",
                    "master_id": "master_anna",
                    "date": "2026-04-20",
                    "time": "14:00",
                    "confirmed": True,
                },
                123,
            )
        data = json.loads(result)
        assert data["success"] is True
        assert data["booking_id"] == 42
        book_mock.assert_awaited_once()

    async def test_preview_rejects_unavailable_slot(self, mock_cfg: MagicMock) -> None:
        """If the slot is already gone, preview returns slot_unavailable — LLM should re-propose."""
        book_mock = AsyncMock()
        with (
            patch("bot.services.ai_tools.get_config", return_value=mock_cfg),
            patch(
                "bot.services.schedule_service.get_available_slots",
                new_callable=AsyncMock,
                return_value=["10:00", "11:00"],  # 14:00 not in list
            ),
            patch("bot.services.booking_service.book_appointment", book_mock),
        ):
            result = await _execute_tool_call(
                "create_booking",
                {
                    "service_id": "haircut_std",
                    "master_id": "master_anna",
                    "date": "2026-04-20",
                    "time": "14:00",
                },
                123,
            )
        data = json.loads(result)
        assert data["status"] == "slot_unavailable"
        assert data["available_slots"] == ["10:00", "11:00"]
        book_mock.assert_not_called()

    async def test_preview_rejects_unknown_service(self, mock_cfg: MagicMock) -> None:
        with patch("bot.services.ai_tools.get_config", return_value=mock_cfg):
            result = await _execute_tool_call(
                "create_booking",
                {
                    "service_id": "bogus",
                    "master_id": "master_anna",
                    "date": "2026-04-20",
                    "time": "14:00",
                },
                123,
            )
        data = json.loads(result)
        assert "error" in data

    async def test_preview_rejects_bad_date_format(self, mock_cfg: MagicMock) -> None:
        book_mock = AsyncMock()
        with (
            patch("bot.services.ai_tools.get_config", return_value=mock_cfg),
            patch("bot.services.booking_service.book_appointment", book_mock),
        ):
            result = await _execute_tool_call(
                "create_booking",
                {
                    "service_id": "haircut_std",
                    "master_id": "master_anna",
                    "date": "20.04.2026",  # wrong format
                    "time": "14:00",
                },
                123,
            )
        data = json.loads(result)
        assert "error" in data
        book_mock.assert_not_called()

    async def test_create_booking_has_confirmed_param(self) -> None:
        """Tool definition must expose the 'confirmed' parameter to the LLM."""
        for t in TOOL_DEFINITIONS:
            if t["function"]["name"] == "create_booking":
                props = t["function"]["parameters"]["properties"]
                assert "confirmed" in props
                assert props["confirmed"]["type"] == "boolean"
                break
        else:
            pytest.fail("create_booking not found")
