"""Fallback message handler — routes free-text messages through AI.

This handler catches any text message that wasn't matched by button handlers or
booking FSM, classifies intent, and either redirects to the appropriate flow or
generates an AI response.
"""

from __future__ import annotations

import logging

from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext
from aiogram.utils.chat_action import ChatActionSender

from bot.services.ai_intent import Intent, _detect_intent_keywords
from bot.services.ai_service import chat
from bot.middlewares.rate_limit import get_rate_limiter

logger = logging.getLogger(__name__)
router = Router()


async def safe_reply(
    message: types.Message,
    text: str,
    reply_markup: types.InlineKeyboardMarkup | None = None,
) -> None:
    """Send a reply, falling back to plain text if Markdown parsing fails."""
    try:
        await message.answer(text, parse_mode="Markdown", reply_markup=reply_markup)
    except Exception:
        logger.warning("Markdown parse failed, sending as plain text")
        await message.answer(text, reply_markup=reply_markup)


@router.message(F.text)
async def handle_free_text(message: types.Message, state: FSMContext) -> None:
    """Catch-all handler for free-text messages not matched by other handlers."""
    text = message.text or ""
    from_user = message.from_user
    if from_user is None:
        await message.answer("Не удалось определить профиль. Отправьте /start ещё раз.")
        return
    user_id = from_user.id

    current_state = await state.get_state()
    if current_state is not None:
        await message.answer(
            "Вы сейчас в процессе записи. Завершите её или нажмите ❌ Отмена.\n\n"
            "Если меню пропало, отправьте /start чтобы начать сначала."
        )
        return

    # ── Pre-AI intent gate: redirect clear intents to deterministic handlers ──
    intent = _detect_intent_keywords(text)

    if intent == Intent.BOOKING:
        from bot.handlers.booking import start_booking
        await start_booking(message, state)
        return

    if intent == Intent.PRICES:
        from bot.handlers.catalog import show_prices
        await show_prices(message)
        return

    if intent == Intent.MY_BOOKINGS:
        from bot.handlers.catalog import show_my_bookings
        await show_my_bookings(message)
        return

    if intent == Intent.CANCEL:
        from bot.handlers.catalog import show_my_bookings
        await message.answer(
            "Для отмены или переноса записи откройте раздел «Мои записи» — "
            "там есть кнопки управления."
        )
        await show_my_bookings(message)
        return

    # ── Check AI rate limit before making LLM call ──
    rate_limiter = get_rate_limiter()
    if rate_limiter and rate_limiter.is_ai_rate_limited(user_id):
        await message.answer(
            "Слишком много запросов к AI. Подождите минуту или используйте кнопки меню."
        )
        return

    logger.info("User %s message (intent=%s): %s", user_id, intent.value, text[:80])

    # Record AI request for rate limiting
    if rate_limiter:
        rate_limiter.record_ai_request(user_id)

    # «Печатает…» каждые ~5 с, пока идёт LLM — иначе в РФ через прокси кажется, что бот завис.
    async with ChatActionSender(
        bot=message.bot,
        chat_id=message.chat.id,
        message_thread_id=message.message_thread_id,
        interval=4.5,
    ):
        response = await chat(user_id, text)
    await safe_reply(message, response.text, reply_markup=response.keyboard)
