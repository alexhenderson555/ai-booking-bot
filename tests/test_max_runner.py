"""Unit-тесты логики MAX-обработчика (без polling)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytest.importorskip("maxapi")

from bot.channels import max_runner as max_mod
from bot.identity import stable_internal_id


@pytest.mark.asyncio
async def test_handle_max_start_replies_welcome():
    msg = MagicMock()
    msg.reply = AsyncMock()
    cfg = MagicMock()
    internal = stable_internal_id("max", "1")
    with patch.object(max_mod, "messenger_welcome_plain", return_value="W") as mw:
        await max_mod.handle_max_text_message(msg, cfg, internal, "/start")
    mw.assert_called_once_with(cfg)
    msg.reply.assert_awaited_once()


@pytest.mark.asyncio
async def test_handle_max_slash_command_ignored():
    msg = MagicMock()
    msg.reply = AsyncMock()
    cfg = MagicMock()
    internal = stable_internal_id("max", "1")
    await max_mod.handle_max_text_message(msg, cfg, internal, "/help")
    msg.reply.assert_not_called()


@pytest.mark.asyncio
async def test_handle_max_chat_success():
    msg = MagicMock()
    msg.reply = AsyncMock()
    cfg = MagicMock()
    internal = stable_internal_id("max", "42")
    with patch.object(max_mod, "chat", new_callable=AsyncMock, return_value="OK") as ch:
        await max_mod.handle_max_text_message(msg, cfg, internal, "запись")
    ch.assert_awaited_once_with(internal, "запись")
    msg.reply.assert_awaited_once()
    assert msg.reply.call_args[0][0] == "OK"


@pytest.mark.asyncio
async def test_handle_max_chat_failure_fallback():
    msg = MagicMock()
    msg.reply = AsyncMock()
    cfg = MagicMock()
    internal = stable_internal_id("max", "42")
    with patch.object(max_mod, "chat", new_callable=AsyncMock, side_effect=OSError("net")):
        await max_mod.handle_max_text_message(msg, cfg, internal, "привет")
    msg.reply.assert_awaited_once()
    assert "не получилось" in msg.reply.call_args[0][0]


@pytest.mark.asyncio
async def test_ensure_max_user_none_when_no_uid():
    event = MagicMock()
    event.user_id = None
    msg = MagicMock()
    msg.sender = None
    with patch.object(max_mod, "upsert_client", new_callable=AsyncMock) as up:
        uid = await max_mod.ensure_max_user(event, msg)
    assert uid is None
    up.assert_not_called()


@pytest.mark.asyncio
async def test_ensure_max_user_upserts_from_event():
    event = MagicMock()
    event.user_id = 777
    msg = MagicMock()
    msg.sender = None
    with patch.object(max_mod, "upsert_client", new_callable=AsyncMock) as up:
        uid = await max_mod.ensure_max_user(event, msg)
    assert uid == 777
    up.assert_awaited_once()
    call_kw = up.call_args[1]
    assert call_kw.get("channel") == "max"
