"""Unit-тесты логики VK-обработчика (без long poll)."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytest.importorskip("vkbottle")

from bot.channels import vk_runner as vk_mod
from bot.identity import stable_internal_id


def _vk_message_mock(
    text: str,
    *,
    uid: int = 100,
    peer: int = 200,
    user_row: tuple[str | None, str | None] = ("Имя", "Фамилия"),
):
    msg = MagicMock()
    msg.text = text
    msg.from_id = uid
    msg.peer_id = peer
    row = MagicMock()
    row.first_name = user_row[0]
    row.last_name = user_row[1]
    msg.ctx_api = MagicMock()
    msg.ctx_api.users.get = AsyncMock(return_value=[row])
    msg.answer = AsyncMock()
    return msg


@pytest.mark.asyncio
async def test_handle_vk_empty_text_noop():
    msg = _vk_message_mock("")
    msg.text = ""
    cfg = MagicMock()
    with patch.object(vk_mod, "upsert_client", new_callable=AsyncMock) as up:
        await vk_mod.handle_vk_message(msg, cfg)
    up.assert_not_called()
    msg.answer.assert_not_called()


@pytest.mark.asyncio
async def test_handle_vk_start_sends_welcome():
    msg = _vk_message_mock("/start")
    cfg = MagicMock()
    cfg.business.name = "S"
    with (
        patch.object(vk_mod, "upsert_client", new_callable=AsyncMock),
        patch.object(vk_mod, "messenger_welcome_plain", return_value="WELCOME") as mw,
    ):
        await vk_mod.handle_vk_message(msg, cfg)
    mw.assert_called_once_with(cfg)
    msg.answer.assert_awaited_once()
    assert msg.answer.call_args[1]["keyboard"] == vk_mod._VK_KB


@pytest.mark.asyncio
async def test_handle_vk_russian_start_alias():
    msg = _vk_message_mock("НАЧАТЬ")
    cfg = MagicMock()
    with (
        patch.object(vk_mod, "upsert_client", new_callable=AsyncMock),
        patch.object(vk_mod, "messenger_welcome_plain", return_value="W"),
    ):
        await vk_mod.handle_vk_message(msg, cfg)
    msg.answer.assert_awaited_once()


@pytest.mark.asyncio
async def test_handle_vk_chat_reply_truncated():
    msg = _vk_message_mock("привет")
    cfg = MagicMock()
    internal = stable_internal_id("vk", "100")
    long_reply = "x" * 5000
    with (
        patch.object(vk_mod, "upsert_client", new_callable=AsyncMock),
        patch.object(vk_mod, "chat", new_callable=AsyncMock, return_value=long_reply) as ch,
    ):
        await vk_mod.handle_vk_message(msg, cfg)
    ch.assert_awaited_once_with(internal, "привет")
    msg.answer.assert_awaited_once()
    sent = msg.answer.call_args[0][0]
    assert len(sent) == 3900


@pytest.mark.asyncio
async def test_handle_vk_chat_failure_fallback():
    msg = _vk_message_mock("текст")
    cfg = MagicMock()
    with (
        patch.object(vk_mod, "upsert_client", new_callable=AsyncMock),
        patch.object(vk_mod, "chat", new_callable=AsyncMock, side_effect=RuntimeError("api")),
    ):
        await vk_mod.handle_vk_message(msg, cfg)
    msg.answer.assert_awaited_once()
    assert "не получилось" in msg.answer.call_args[0][0]
