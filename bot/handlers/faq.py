"""Fallback message handler — routes free-text messages through AI.

This handler catches any text message that wasn't matched by button handlers or
booking FSM, classifies intent, and either redirects to the appropriate flow or
generates an AI response.
"""

from __future__ import annotations

import logging

from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext

from bot.services.ai_service import chat

logger = logging.getLogger(__name__)
router = Router()


async def safe_reply(message: types.Message, text: str) -> None:
    """Send a reply, falling back to plain text if Markdown parsing fails."""
    try:
        await message.answer(text, parse_mode="Markdown")
    except Exception:
        logger.warning("Markdown parse failed, sending as plain text")
        await message.answer(text)


@router.message(F.text)
async def handle_free_text(message: types.Message, state: FSMContext) -> None:
    """Catch-all handler for free-text messages not matched by other handlers."""
    text = message.text or ""
    user_id = message.from_user.id  # type: ignore[union-attr]

    current_state = await state.get_state()
    if current_state is not None:
        await message.answer(
            "Вы сейчас в процессе записи. Завершите её или нажмите ❌ Отмена.\n\n"
            "Если меню пропало, отправьте /start чтобы начать сначала."
        )
        return

    logger.info("User %s message: %s", user_id, text[:80])
    reply = await chat(user_id, text)
    await safe_reply(message, reply)
