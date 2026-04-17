"""Доставка сообщений клиенту по каналу (Telegram / VK / MAX)."""

from __future__ import annotations

import logging
import random
from typing import TYPE_CHECKING, Any

from bot.models.database import get_client_meta

if TYPE_CHECKING:
    from aiogram import Bot as AiogramBot
    from maxapi import Bot as MaxBot

logger = logging.getLogger(__name__)

_tg: AiogramBot | None = None
_vk: Any | None = None
_max: MaxBot | None = None


def configure(
    *,
    telegram_bot: AiogramBot | None = None,
    vk_bot: Any | None = None,
    max_bot: MaxBot | None = None,
) -> None:
    global _tg, _vk, _max
    if telegram_bot is not None:
        _tg = telegram_bot
    if vk_bot is not None:
        _vk = vk_bot
    if max_bot is not None:
        _max = max_bot


async def send_client_plain_text(internal_id: int, text: str) -> bool:
    """Текст без разметки (напоминания, админ-уведомления). Возвращает True если отправлено."""
    meta = await get_client_meta(internal_id)
    if not meta:
        logger.warning("No client row for internal_id=%s", internal_id)
        return False
    channel = (meta.get("channel") or "telegram").lower()
    peer = meta.get("channel_peer_id")

    if channel == "telegram":
        if not _tg:
            return False
        try:
            await _tg.send_message(chat_id=internal_id, text=text)
            return True
        except Exception:
            logger.exception("Telegram send failed for %s", internal_id)
            return False

    if channel == "vk":
        if not _vk or not peer:
            return False
        try:
            await _vk.api.messages.send(
                peer_id=int(peer),
                message=text,
                random_id=random.randint(1, 2**31),
            )
            return True
        except Exception:
            logger.exception("VK send failed for %s", internal_id)
            return False

    if channel == "max":
        if not _max or not peer:
            return False
        try:
            await _max.send_message(user_id=int(peer), text=text)
            return True
        except Exception:
            logger.exception("MAX send failed for %s", internal_id)
            return False

    return False


async def send_telegram_markdown(chat_id: int, text: str, **kwargs: Any) -> None:
    """Только Telegram (Markdown)."""
    if not _tg:
        raise RuntimeError("Telegram bot not configured")
    await _tg.send_message(chat_id=chat_id, text=text, parse_mode="Markdown", **kwargs)
