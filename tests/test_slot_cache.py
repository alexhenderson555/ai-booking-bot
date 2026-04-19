"""Tests for the slot TTL cache and its invalidation hooks in booking_service."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from bot.services import slot_cache


@pytest.mark.asyncio
class TestGetOrCompute:
    async def test_first_call_computes(self) -> None:
        compute = AsyncMock(return_value=["10:00", "11:00"])
        out = await slot_cache.get_or_compute("m1", "2026-04-20", 60, "s1", 1, compute)
        assert out == ["10:00", "11:00"]
        compute.assert_awaited_once()

    async def test_second_call_hits_cache(self) -> None:
        compute = AsyncMock(return_value=["10:00"])
        await slot_cache.get_or_compute("m1", "2026-04-20", 60, "s1", 1, compute)
        await slot_cache.get_or_compute("m1", "2026-04-20", 60, "s1", 1, compute)
        assert compute.await_count == 1

    async def test_different_keys_do_not_share(self) -> None:
        a = AsyncMock(return_value=["10:00"])
        b = AsyncMock(return_value=["11:00"])
        await slot_cache.get_or_compute("m1", "2026-04-20", 60, "s1", 1, a)
        await slot_cache.get_or_compute("m1", "2026-04-21", 60, "s1", 1, b)
        a.assert_awaited_once()
        b.assert_awaited_once()

    async def test_invalidate_forces_recompute(self) -> None:
        compute = AsyncMock(side_effect=[["10:00"], ["11:00"]])
        await slot_cache.get_or_compute("m1", "2026-04-20", 60, "s1", 1, compute)
        slot_cache.invalidate("m1", "2026-04-20")
        out = await slot_cache.get_or_compute("m1", "2026-04-20", 60, "s1", 1, compute)
        assert out == ["11:00"]
        assert compute.await_count == 2

    async def test_invalidate_only_targets_master_date(self) -> None:
        """Invalidating one master/date must NOT evict unrelated entries."""
        compute_a = AsyncMock(return_value=["09:00"])
        compute_b = AsyncMock(return_value=["10:00"])
        await slot_cache.get_or_compute("m1", "2026-04-20", 60, "s1", 1, compute_a)
        await slot_cache.get_or_compute("m2", "2026-04-20", 60, "s1", 1, compute_b)
        slot_cache.invalidate("m1", "2026-04-20")
        # m2 entry should still be hot
        out = await slot_cache.get_or_compute("m2", "2026-04-20", 60, "s1", 1, compute_b)
        assert out == ["10:00"]
        assert compute_b.await_count == 1  # served from cache

    async def test_ttl_expiry(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """After TTL elapses, compute is called again."""
        t = [1000.0]
        monkeypatch.setattr(slot_cache, "_now", lambda: t[0])
        compute = AsyncMock(side_effect=[["10:00"], ["11:00"]])
        await slot_cache.get_or_compute("m1", "2026-04-20", 60, "s1", 1, compute)
        t[0] += slot_cache._TTL_SEC + 1
        out = await slot_cache.get_or_compute("m1", "2026-04-20", 60, "s1", 1, compute)
        assert out == ["11:00"]
        assert compute.await_count == 2


@pytest.mark.asyncio
class TestScheduleServiceUsesCache:
    """The cache must wrap the real get_available_slots in schedule_service."""

    async def test_repeated_slot_lookup_hits_db_once(self, init_minimal_config) -> None:
        from datetime import date as _date

        from bot.services.schedule_service import get_available_slots

        fake_bookings: list[dict] = []
        with patch(
            "bot.services.schedule_service.get_bookings_for_date",
            new_callable=AsyncMock,
            return_value=fake_bookings,
        ) as db_mock:
            # Two identical calls back-to-back — second should be served from cache.
            await get_available_slots("m1", _date(2026, 4, 20), 60, service_id="s1")
            await get_available_slots("m1", _date(2026, 4, 20), 60, service_id="s1")
        assert db_mock.await_count == 1


@pytest.mark.asyncio
class TestBookingInvalidatesCache:
    """Successful writes must drop stale slot cache entries."""

    async def test_book_appointment_invalidates(self) -> None:
        """After book_appointment succeeds, the next slot lookup must recompute."""
        from bot.services import booking_service

        svc = MagicMock()
        svc.id = "s1"
        svc.name = "Service"
        svc.duration_min = 60
        svc.price = 1500
        svc.slot_capacity = 1
        svc.price_modifiers = {}

        cfg = MagicMock()
        cfg.get_service_by_id = lambda sid: svc if sid == "s1" else None
        cfg.get_master_by_id = MagicMock(return_value=MagicMock(name="M"))

        compute = AsyncMock(return_value=["10:00", "11:00"])
        await slot_cache.get_or_compute("m1", "2026-04-20", 60, "s1", 1, compute)
        assert slot_cache.size() == 1

        with (
            patch("bot.services.booking_service.get_config", return_value=cfg),
            patch(
                "bot.services.booking_service.get_available_slots",
                new_callable=AsyncMock,
                return_value=["10:00", "11:00"],
            ),
            patch(
                "bot.services.booking_service.upsert_client",
                new_callable=AsyncMock,
            ),
            patch(
                "bot.services.booking_service.create_booking",
                new_callable=AsyncMock,
                return_value=42,
            ),
            patch("bot.services.booking_service.gcal_enabled", return_value=False),
        ):
            await booking_service.book_appointment(
                telegram_id=123,
                service_id="s1",
                master_id="m1",
                booking_date="2026-04-20",
                booking_time="10:00",
            )

        assert slot_cache.size() == 0, "Cache must be invalidated after booking"
