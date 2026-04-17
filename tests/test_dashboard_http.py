"""HTTP tests for dashboard app (aiohttp TestClient)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from aiohttp.test_utils import TestClient, TestServer

import bot.services.dashboard_service as dashboard_service
from bot.services.dashboard_service import create_dashboard_app
from bot.settings import settings as bot_settings


@pytest.mark.asyncio
async def test_health_returns_ok():
    app = create_dashboard_app(admin_enabled=False, self_booking_enabled=False, demo_chat_enabled=False)
    async with TestClient(TestServer(app)) as client:
        resp = await client.get("/health")
        assert resp.status == 200
        assert await resp.json() == {"ok": True}


@pytest.mark.asyncio
async def test_admin_routes_401_without_token(monkeypatch):
    monkeypatch.setattr(bot_settings, "admin_dashboard_token", "secret")
    app = create_dashboard_app(admin_enabled=True, self_booking_enabled=False, demo_chat_enabled=False)
    async with TestClient(TestServer(app)) as client:
        for path in ("/", "/analytics", "/config", "/api/v1/admin/config"):
            resp = await client.get(path)
            assert resp.status == 401, path


@pytest.mark.asyncio
async def test_admin_config_get_put(init_minimal_config, monkeypatch):
    monkeypatch.setattr(bot_settings, "admin_dashboard_token", "admintok")
    app = create_dashboard_app(admin_enabled=True, self_booking_enabled=False, demo_chat_enabled=False)
    async with TestClient(TestServer(app)) as client:
        r = await client.get("/api/v1/admin/config?token=admintok")
        assert r.status == 200
        data = await r.json()
        assert data["ok"] is True
        assert "Test Salon" in data["yaml"]
        assert "Renamed" not in data["yaml"]

        new_yaml = data["yaml"].replace("Test Salon", "API Salon")
        r2 = await client.put(
            "/api/v1/admin/config?token=admintok",
            json={"yaml": new_yaml},
        )
        assert r2.status == 200
        assert (await r2.json())["ok"] is True

        from bot.utils.config_loader import get_config

        assert get_config().business.name == "API Salon"


@pytest.mark.asyncio
async def test_admin_config_put_invalid_yaml(init_minimal_config, monkeypatch):
    monkeypatch.setattr(bot_settings, "admin_dashboard_token", "admintok")
    app = create_dashboard_app(admin_enabled=True, self_booking_enabled=False, demo_chat_enabled=False)
    async with TestClient(TestServer(app)) as client:
        r = await client.put(
            "/api/v1/admin/config?token=admintok",
            json={"yaml": "not: valid: ["},
        )
        assert r.status == 400


@pytest.mark.asyncio
async def test_dashboard_home_ok_with_mocks(init_minimal_config, monkeypatch):
    monkeypatch.setattr(bot_settings, "admin_dashboard_token", "admintok")
    stats = {
        "window_days": 30,
        "total": 1,
        "confirmed": 1,
        "cancelled": 0,
        "completed": 0,
        "no_show": 0,
        "today_confirmed": 0,
        "tomorrow_confirmed": 0,
        "next_7_days_confirmed": 1,
    }
    app = create_dashboard_app(admin_enabled=True, self_booking_enabled=False, demo_chat_enabled=False)
    with (
        patch(
            "bot.services.dashboard_service.get_booking_stats",
            new_callable=AsyncMock,
            return_value=stats,
        ),
        patch(
            "bot.services.dashboard_service.get_bookings_for_date",
            new_callable=AsyncMock,
            return_value=[],
        ),
        patch(
            "bot.services.dashboard_service.get_bookings_in_range",
            new_callable=AsyncMock,
            return_value=[],
        ),
    ):
        async with TestClient(TestServer(app)) as client:
            resp = await client.get("/?token=admintok")
            assert resp.status == 200
            text = await resp.text()
            assert "Salon Ops Dashboard" in text
            assert "Test Salon" not in text  # dashboard title is generic


@pytest.mark.asyncio
async def test_analytics_page_ok(init_minimal_config, monkeypatch):
    monkeypatch.setattr(bot_settings, "admin_dashboard_token", "admintok")
    stats = {
        "window_days": 30,
        "total": 2,
        "confirmed": 2,
        "cancelled": 0,
        "completed": 0,
        "no_show": 0,
        "today_confirmed": 0,
        "tomorrow_confirmed": 0,
        "next_7_days_confirmed": 0,
    }
    app = create_dashboard_app(admin_enabled=True, self_booking_enabled=False, demo_chat_enabled=False)
    with (
        patch(
            "bot.services.dashboard_service.get_booking_stats",
            new_callable=AsyncMock,
            return_value=stats,
        ),
        patch(
            "bot.services.dashboard_service.get_daily_booking_counts",
            new_callable=AsyncMock,
            return_value=[("2026-01-01", 1)],
        ),
        patch(
            "bot.services.dashboard_service.get_booking_counts_by_master",
            new_callable=AsyncMock,
            return_value=[("m1", 2)],
        ),
        patch(
            "bot.services.dashboard_service.get_status_counts_recent",
            new_callable=AsyncMock,
            return_value={"confirmed": 2},
        ),
        patch(
            "bot.services.dashboard_service.get_deposit_revenue_kopeks_last_days",
            new_callable=AsyncMock,
            return_value=0,
        ),
    ):
        async with TestClient(TestServer(app)) as client:
            resp = await client.get("/analytics?token=admintok")
            assert resp.status == 200
            body = await resp.text()
            assert "Аналитика" in body
            assert "Chart" in body or "chart" in body.lower()


@pytest.mark.asyncio
async def test_yookassa_webhook_503_when_not_configured(monkeypatch):
    monkeypatch.setattr(bot_settings, "yookassa_shop_id", "")
    monkeypatch.setattr(bot_settings, "yookassa_secret_key", "")
    app = create_dashboard_app(admin_enabled=False, self_booking_enabled=False, demo_chat_enabled=False)
    async with TestClient(TestServer(app)) as client:
        resp = await client.post("/api/v1/payments/yookassa", json={})
        assert resp.status == 503


@pytest.mark.asyncio
async def test_demo_chat_options_cors(monkeypatch):
    monkeypatch.setattr(bot_settings, "demo_chat_secret", "dsecret")
    monkeypatch.setattr(bot_settings, "demo_chat_cors_origin", "https://example.com")
    app = create_dashboard_app(admin_enabled=False, self_booking_enabled=False, demo_chat_enabled=True)
    async with TestClient(TestServer(app)) as client:
        resp = await client.options("/api/v1/demo-chat")
        assert resp.status == 204
        assert resp.headers.get("Access-Control-Allow-Origin") == "https://example.com"


@pytest.mark.asyncio
async def test_demo_chat_503_when_secret_empty(monkeypatch):
    monkeypatch.setattr(bot_settings, "demo_chat_secret", "")
    app = create_dashboard_app(admin_enabled=False, self_booking_enabled=False, demo_chat_enabled=True)
    async with TestClient(TestServer(app)) as client:
        resp = await client.post("/api/v1/demo-chat", json={"messages": []})
        assert resp.status == 503


@pytest.mark.asyncio
async def test_demo_chat_unicode_encode_error_returns_friendly_message(monkeypatch):
    """UnicodeEncodeError is a subclass of ValueError — must not leak str(e) to the browser."""

    monkeypatch.setattr(bot_settings, "demo_chat_secret", "dsecret")

    async def fake_run_demo_chat(_messages):
        raise UnicodeEncodeError("ascii", "заголовок", 0, 7, "ordinal not in range(128)")

    monkeypatch.setattr("bot.services.dashboard_service.run_demo_chat", fake_run_demo_chat)

    app = create_dashboard_app(admin_enabled=False, self_booking_enabled=False, demo_chat_enabled=True)
    async with TestClient(TestServer(app)) as client:
        resp = await client.post(
            "/api/v1/demo-chat",
            headers={"X-Demo-Chat-Token": "dsecret"},
            json={"messages": [{"role": "user", "content": "hi"}]},
        )
        assert resp.status == 502
        data = await resp.json()
        assert data.get("ok") is False
        assert "ascii" not in (data.get("error") or "")
        assert "OpenRouter" in (data.get("error") or "")


@pytest.mark.asyncio
async def test_demo_chat_no_ip_rate_limit_for_free_model(monkeypatch):
    dashboard_service._demo_chat_rate.clear()
    monkeypatch.setattr(bot_settings, "demo_chat_secret", "dsecret")
    monkeypatch.setattr(bot_settings, "openai_model", "google/gemma:free")

    async def fake_run(_messages):
        return "ok"

    monkeypatch.setattr("bot.services.dashboard_service.run_demo_chat", fake_run)

    app = create_dashboard_app(admin_enabled=False, self_booking_enabled=False, demo_chat_enabled=True)
    payload = {"messages": [{"role": "user", "content": "x"}]}
    async with TestClient(TestServer(app)) as client:
        for i in range(52):
            resp = await client.post(
                "/api/v1/demo-chat",
                headers={"X-Demo-Chat-Token": "dsecret"},
                json=payload,
            )
            assert resp.status == 200, f"iteration {i}"


@pytest.mark.asyncio
async def test_demo_chat_no_ip_rate_limit_for_openrouter_free_alias(monkeypatch):
    dashboard_service._demo_chat_rate.clear()
    monkeypatch.setattr(bot_settings, "demo_chat_secret", "dsecret")
    monkeypatch.setattr(bot_settings, "openai_model", "openrouter/free")

    async def fake_run(_messages):
        return "ok"

    monkeypatch.setattr("bot.services.dashboard_service.run_demo_chat", fake_run)

    app = create_dashboard_app(admin_enabled=False, self_booking_enabled=False, demo_chat_enabled=True)
    payload = {"messages": [{"role": "user", "content": "x"}]}
    async with TestClient(TestServer(app)) as client:
        for i in range(52):
            resp = await client.post(
                "/api/v1/demo-chat",
                headers={"X-Demo-Chat-Token": "dsecret"},
                json=payload,
            )
            assert resp.status == 200, f"iteration {i}"


@pytest.mark.asyncio
async def test_demo_chat_ip_rate_limit_still_applies_for_paid_model(monkeypatch):
    dashboard_service._demo_chat_rate.clear()
    monkeypatch.setattr(bot_settings, "demo_chat_secret", "dsecret")
    monkeypatch.setattr(bot_settings, "openai_model", "gpt-4o-mini")

    async def fake_run(_messages):
        return "ok"

    monkeypatch.setattr("bot.services.dashboard_service.run_demo_chat", fake_run)

    app = create_dashboard_app(admin_enabled=False, self_booking_enabled=False, demo_chat_enabled=True)
    payload = {"messages": [{"role": "user", "content": "x"}]}
    async with TestClient(TestServer(app)) as client:
        for i in range(48):
            resp = await client.post(
                "/api/v1/demo-chat",
                headers={"X-Demo-Chat-Token": "dsecret"},
                json=payload,
            )
            assert resp.status == 200, f"iteration {i}"
        resp = await client.post(
            "/api/v1/demo-chat",
            headers={"X-Demo-Chat-Token": "dsecret"},
            json=payload,
        )
        assert resp.status == 429
