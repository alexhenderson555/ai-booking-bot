"""FAQ / free-text handler edge cases."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest

from bot.handlers import faq as faq_mod


@pytest.mark.asyncio
async def test_free_text_without_from_user():
    message = MagicMock()
    message.from_user = None
    message.text = "привет"
    message.answer = AsyncMock()
    state = AsyncMock()

    await faq_mod.handle_free_text(message, state)

    message.answer.assert_awaited_once()
    assert "start" in message.answer.call_args[0][0].lower()
