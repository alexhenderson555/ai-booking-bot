"""Расширенный /health/deep."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from aiohttp.test_utils import TestClient, TestServer

from bot.services.dashboard_service import create_dashboard_app
from bot.services.health_deep import build_deep_health_body
from bot.settings import settings as bot_settings


@pytest.mark.asyncio
async def test_health_deep_ok(monkeypatch):
    monkeypatch.setattr(bot_settings, "admin_dashboard_token", "")
    app = create_dashboard_app(admin_enabled=False, self_booking_enabled=False, demo_chat_enabled=False)
    body = {
        "ok": True,
        "telegram": {"ok": True},
        "ai": {"status": "skipped"},
    }
    with patch(
        "bot.services.dashboard_service.build_deep_health_body",
        new=AsyncMock(return_value=(True, body)),
    ):
        async with TestClient(TestServer(app)) as client:
            resp = await client.get("/health/deep")
            assert resp.status == 200
            assert await resp.json() == body


@pytest.mark.asyncio
async def test_health_deep_503_when_telegram_fails(monkeypatch):
    monkeypatch.setattr(bot_settings, "admin_dashboard_token", "")
    app = create_dashboard_app(admin_enabled=False, self_booking_enabled=False, demo_chat_enabled=False)
    body = {
        "ok": False,
        "telegram": {"ok": False, "error": "Unauthorized"},
        "ai": {"status": "skipped"},
    }
    with patch(
        "bot.services.dashboard_service.build_deep_health_body",
        new=AsyncMock(return_value=(False, body)),
    ):
        async with TestClient(TestServer(app)) as client:
            resp = await client.get("/health/deep")
            assert resp.status == 503
            assert await resp.json() == body


@pytest.mark.asyncio
async def test_health_deep_503_when_ai_errors(monkeypatch):
    monkeypatch.setattr(bot_settings, "admin_dashboard_token", "")
    app = create_dashboard_app(admin_enabled=False, self_booking_enabled=False, demo_chat_enabled=False)
    body = {
        "ok": False,
        "telegram": {"ok": True},
        "ai": {"status": "error", "error": "401"},
    }
    with patch(
        "bot.services.dashboard_service.build_deep_health_body",
        new=AsyncMock(return_value=(False, body)),
    ):
        async with TestClient(TestServer(app)) as client:
            resp = await client.get("/health/deep")
            assert resp.status == 503
            assert await resp.json() == body


@pytest.mark.asyncio
async def test_build_deep_health_body_merges_modules():
    with (
        patch(
            "bot.services.health_deep.check_telegram_getme",
            new_callable=AsyncMock,
            return_value=(True, None),
        ),
        patch(
            "bot.services.health_deep.check_ai_provider",
            new_callable=AsyncMock,
            return_value=("ok", None),
        ),
        patch(
            "bot.services.health_deep.check_database",
            new_callable=AsyncMock,
            return_value=(True, None),
        ),
    ):
        ok, body = await build_deep_health_body()
    assert ok is True
    assert body["telegram"]["ok"] is True
    assert body["ai"]["status"] == "ok"
    assert body["database"]["ok"] is True


@pytest.mark.asyncio
async def test_build_deep_health_body_db_failure():
    with (
        patch(
            "bot.services.health_deep.check_telegram_getme",
            new_callable=AsyncMock,
            return_value=(True, None),
        ),
        patch(
            "bot.services.health_deep.check_ai_provider",
            new_callable=AsyncMock,
            return_value=("ok", None),
        ),
        patch(
            "bot.services.health_deep.check_database",
            new_callable=AsyncMock,
            return_value=(False, "Database not initialised"),
        ),
    ):
        ok, body = await build_deep_health_body()
    assert ok is False
    assert body["database"]["ok"] is False
    assert "error" in body["database"]
