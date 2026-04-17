"""Tests that the faq handler redirects booking intent to the FSM flow."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from bot.handlers.faq import handle_free_text


@pytest.fixture
def fake_message():
    msg = AsyncMock()
    msg.from_user = MagicMock()
    msg.from_user.id = 123
    msg.text = ""
    msg.bot = MagicMock()
    msg.chat = MagicMock()
    msg.chat.id = 123
    msg.message_thread_id = None
    return msg


@pytest.fixture
def fake_state():
    state = AsyncMock()
    state.get_state = AsyncMock(return_value=None)
    return state


@pytest.mark.asyncio
class TestFaqIntentRedirect:
    async def test_booking_intent_redirects(
        self, fake_message: AsyncMock, fake_state: AsyncMock
    ) -> None:
        fake_message.text = "хочу записаться на стрижку"

        with patch("bot.handlers.booking.start_booking", new_callable=AsyncMock) as mock_start:
            await handle_free_text(fake_message, fake_state)
            mock_start.assert_awaited_once_with(fake_message, fake_state)

    async def test_prices_intent_redirects(
        self, fake_message: AsyncMock, fake_state: AsyncMock
    ) -> None:
        fake_message.text = "покажи прайс-лист"

        with patch("bot.handlers.catalog.show_prices", new_callable=AsyncMock) as mock_prices:
            await handle_free_text(fake_message, fake_state)
            mock_prices.assert_awaited_once_with(fake_message)

    async def test_general_intent_goes_to_ai(
        self, fake_message: AsyncMock, fake_state: AsyncMock, init_minimal_config
    ) -> None:
        fake_message.text = "добрый день"

        with (
            patch("bot.services.ai_service.chat", new_callable=AsyncMock, return_value="Привет!"),
            patch("bot.handlers.faq.safe_reply", new_callable=AsyncMock),
        ):
            await handle_free_text(fake_message, fake_state)
