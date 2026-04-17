"""Бот ВКонтакте: сообщество + long poll, тот же ИИ и запись через tools."""

from __future__ import annotations

import logging

from vkbottle.bot import Bot, Message

from bot.identity import stable_internal_id
from bot.keyboards.menu import vk_main_keyboard_json
from bot.models.database import upsert_client
from bot.services.ai_service import chat
from bot.services import channel_delivery
from bot.settings import settings
from bot.utils.config_loader import SalonConfig, get_config
from bot.utils.human_contact import format_human_contact_message
from bot.utils.welcome import messenger_welcome_plain

logger = logging.getLogger(__name__)

_VK_KB = vk_main_keyboard_json()


def build_vk_bot() -> Bot:
    return Bot(token=settings.vk_group_token)


async def handle_vk_message(message: Message, cfg: SalonConfig) -> None:
    """Обработка входящего сообщения VK (unit-тестируется с моками)."""
    text = (message.text or "").strip()
    if not text:
        return

    uid = message.from_id
    peer = message.peer_id
    internal = stable_internal_id("vk", str(uid))

    first_name = None
    last_name = None
    try:
        users = await message.ctx_api.users.get(user_ids=[uid])
        if users:
            first_name = users[0].first_name
            last_name = users[0].last_name
    except Exception:
        logger.debug("VK users.get failed for %s", uid)

    await upsert_client(
        internal,
        first_name=first_name,
        last_name=last_name,
        username=None,
        channel="vk",
        channel_peer_id=str(peer),
    )

    lower = text.lower()
    if lower in ("/start", "начать", "start", "старт"):
        await message.answer(messenger_welcome_plain(cfg), keyboard=_VK_KB)
        return

    if text == cfg.branding.btn_human:
        await message.answer(
            format_human_contact_message(cfg, "vk", markdown=False)[:3900],
            keyboard=_VK_KB,
        )
        return

    try:
        reply = await chat(internal, text)
        await message.answer(reply[:3900], keyboard=_VK_KB)
    except Exception:
        logger.exception("VK chat failed")
        await message.answer(
            "Сейчас не получилось ответить. Попробуйте ещё раз чуть позже.",
            keyboard=_VK_KB,
        )


async def run_vk_bot() -> None:
    if not settings.vk_group_token.strip():
        logger.warning("VK: VK_GROUP_TOKEN пуст — пропуск")
        return

    bot = build_vk_bot()
    channel_delivery.configure(vk_bot=bot)
    cfg = get_config()

    @bot.on.message()
    async def on_message(message: Message) -> None:
        await handle_vk_message(message, cfg)

    logger.info("VK: long poll started")
    await bot.run_polling()
