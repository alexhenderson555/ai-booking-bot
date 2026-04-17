"""Проверка маршрутизации aiogram через Dispatcher.feed_update (без реального Telegram API)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import Message as TgMessage
from aiogram.types import Update

from bot.handlers.start import router as start_router


@pytest.mark.asyncio
async def test_feed_update_start_triggers_cmd_start():
    bot = Bot(token="1234567890:ABCDEF")
    update = Update.model_validate(
        {
            "update_id": 1,
            "message": {
                "message_id": 1,
                "date": 1700000000,
                "chat": {"id": 1, "type": "private"},
                "from": {"id": 42, "is_bot": False, "first_name": "T"},
                "text": "/start",
            },
        },
        context={"bot": bot},
    )
    dp = Dispatcher(storage=MemoryStorage())
    dp.include_router(start_router)

    cfg = MagicMock()
    cfg.business.name = "Salon"
    cfg.business.description = "Desc"

    from bot.handlers import start as start_mod

    api_msg = TgMessage.model_validate(
        {
            "message_id": 99,
            "date": 1700000000,
            "chat": {"id": 1, "type": "private"},
            "from": {"id": 1, "is_bot": True, "first_name": "B"},
            "text": "sent",
        }
    )

    with (
        patch.object(start_mod, "get_config", return_value=cfg),
        patch.object(start_mod, "upsert_client", new_callable=AsyncMock),
        patch.object(start_mod, "telegram_welcome_markdown", return_value="WELCOME_BODY"),
        patch.object(Bot, "__call__", new_callable=AsyncMock, return_value=api_msg) as bot_call,
    ):
        await dp.feed_update(bot, update)

    bot_call.assert_awaited()
    sent_method = bot_call.await_args.args[0]
    assert getattr(sent_method, "text", None) == "WELCOME_BODY"
    assert getattr(sent_method, "parse_mode", None) == "Markdown"
