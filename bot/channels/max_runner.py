"""Мессенджер MAX: Bot API (maxapi), тот же ИИ и запись через tools."""

from __future__ import annotations

import logging

from maxapi import Bot, Dispatcher

from bot.identity import stable_internal_id
from bot.keyboards.menu import main_menu_labels, max_main_keyboard_markup
from bot.models.database import upsert_client
from bot.services.ai_service import chat
from bot.services import channel_delivery
from bot.settings import settings
from bot.utils.config_loader import SalonConfig, get_config
from bot.utils.human_contact import format_human_contact_message
from bot.utils.welcome import messenger_welcome_plain

logger = logging.getLogger(__name__)

_MAX_KB = max_main_keyboard_markup()


async def ensure_max_user(event, msg) -> int | None:
    """Регистрация клиента MAX по событию; возвращает user_id или None."""
    uid = msg.sender.user_id if msg.sender and msg.sender.user_id is not None else event.user_id
    if uid is None:
        return None
    first = None
    if msg.sender:
        first = msg.sender.first_name or msg.sender.name
    await upsert_client(
        stable_internal_id("max", str(uid)),
        first_name=first,
        last_name=msg.sender.last_name if msg.sender else None,
        username=msg.sender.username if msg.sender else None,
        channel="max",
        channel_peer_id=str(uid),
    )
    return uid


async def handle_max_text_message(
    msg,
    cfg: SalonConfig,
    internal: int,
    raw: str,
) -> None:
    """Текстовое сообщение после ensure_max_user (unit-тестируется с моками)."""
    low = raw.lower()
    if low in ("/start", "start"):
        await msg.reply(messenger_welcome_plain(cfg), keyboard=_MAX_KB)
        return
    if raw.startswith("/"):
        return

    if raw == cfg.branding.btn_human:
        await msg.reply(
            format_human_contact_message(cfg, "max", markdown=False)[:3900],
            keyboard=_MAX_KB,
        )
        return

    try:
        reply = await chat(internal, raw)
        await msg.reply(reply[:3900], keyboard=_MAX_KB)
    except Exception:
        logger.exception("MAX chat failed")
        await msg.reply("Сейчас не получилось ответить. Попробуйте позже.", keyboard=_MAX_KB)


async def run_max_bot() -> None:
    if not settings.max_bot_token.strip():
        logger.warning("MAX: MAX_BOT_TOKEN пуст — пропуск")
        return

    bot = Bot(token=settings.max_bot_token)
    channel_delivery.configure(max_bot=bot)
    dp = Dispatcher()
    cfg = get_config()

    @dp.message_callback()
    async def on_menu_callback(event) -> None:
        raw = (event.payload_text or "").strip()
        if not raw or raw not in main_menu_labels():
            return
        uid = event.user_id
        if uid is None:
            return
        internal = stable_internal_id("max", str(uid))
        await upsert_client(
            internal,
            channel="max",
            channel_peer_id=str(uid),
        )
        try:
            await event.answer()
        except Exception:
            logger.debug("MAX answer_callback failed", exc_info=True)
        if raw == cfg.branding.btn_human:
            reply = format_human_contact_message(cfg, "max", markdown=False)
            try:
                await bot.send_message(
                    user_id=uid,
                    text=reply[:3900],
                    keyboard=_MAX_KB,
                )
            except Exception:
                logger.exception("MAX human contact failed")
            return
        try:
            reply = await chat(internal, raw)
            await bot.send_message(
                user_id=uid,
                text=reply[:3900],
                keyboard=_MAX_KB,
            )
        except Exception:
            logger.exception("MAX chat (callback) failed")
            await bot.send_message(
                user_id=uid,
                text="Сейчас не получилось ответить. Попробуйте позже.",
                keyboard=_MAX_KB,
            )

    @dp.message_created()
    async def on_message(event) -> None:
        msg = event.message
        if not msg or not msg.body:
            return
        raw = (msg.body.text or "").strip()
        if not raw:
            return

        uid = await ensure_max_user(event, msg)
        if uid is None:
            return

        internal = stable_internal_id("max", str(uid))
        await handle_max_text_message(msg, cfg, internal, raw)

    logger.info("MAX: polling started")
    await dp.start_polling(bot)
