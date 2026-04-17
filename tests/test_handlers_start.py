"""/start handler smoke tests (mocked Telegram API)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from bot.handlers.start import cmd_start, main_keyboard


def test_main_keyboard_three_rows():
    kb = main_keyboard()
    assert len(kb.keyboard) == 3
    assert all(len(row) <= 3 for row in kb.keyboard)


@pytest.mark.asyncio
async def test_cmd_start_clears_state_and_replies():
    from bot.handlers import start as start_mod

    cfg = MagicMock()
    cfg.business.name = "Salon"
    cfg.business.description = "Описание салона"

    state = AsyncMock()
    message = MagicMock()
    message.from_user = MagicMock(id=42, first_name="U", last_name=None, username="u")
    message.answer = AsyncMock()

    with (
        patch.object(start_mod, "get_config", return_value=cfg),
        patch.object(start_mod, "upsert_client", new_callable=AsyncMock),
        patch.object(start_mod, "telegram_welcome_markdown", return_value="WELCOME_TEXT") as tw,
    ):
        await start_mod.cmd_start(message, state)

    state.clear.assert_awaited_once()
    tw.assert_called_once_with(cfg)
    message.answer.assert_awaited_once()
    call_kw = message.answer.call_args[1]
    assert call_kw.get("parse_mode") == "Markdown"
    assert call_kw.get("reply_markup") is not None
