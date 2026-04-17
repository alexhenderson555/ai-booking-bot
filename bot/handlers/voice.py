"""Voice message handler — transcribes via Whisper and processes as text."""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from aiogram import Router, types, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.utils.chat_action import ChatActionSender
from openai import AsyncOpenAI

from bot.settings import settings
from bot.services.ai_service import chat
from bot.handlers.faq import safe_reply
from bot.middlewares.rate_limit import get_rate_limiter

logger = logging.getLogger(__name__)
router = Router()

# Whisper model to use for transcription
_WHISPER_MODEL = "whisper-1"


async def _transcribe_voice(bot: Bot, file_id: str) -> str | None:
    """Download voice message and transcribe using Whisper API.

    Returns transcribed text or None on failure.
    """
    if not settings.openai_api_key:
        logger.warning("Voice transcription requires OPENAI_API_KEY")
        return None

    try:
        # Download voice file from Telegram
        file = await bot.get_file(file_id)
        if not file.file_path:
            logger.warning("Voice file has no path")
            return None

        # Create temp file for audio
        with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp:
            tmp_path = Path(tmp.name)

        try:
            await bot.download_file(file.file_path, tmp_path)

            # Initialize OpenAI client
            client = AsyncOpenAI(
                api_key=settings.openai_api_key,
                base_url=settings.openai_base_url if "openai.com" in (settings.openai_base_url or "").lower() else "https://api.openai.com/v1",
            )

            # Transcribe with Whisper
            with open(tmp_path, "rb") as audio_file:
                transcript = await client.audio.transcriptions.create(
                    model=_WHISPER_MODEL,
                    file=audio_file,
                    language="ru",  # Optimize for Russian
                )

            return transcript.text.strip() if transcript.text else None

        finally:
            # Clean up temp file
            tmp_path.unlink(missing_ok=True)

    except Exception:
        logger.exception("Voice transcription failed")
        return None


@router.message(F.voice)
async def handle_voice_message(message: types.Message, state: FSMContext) -> None:
    """Handle voice messages by transcribing and processing as text."""
    from_user = message.from_user
    if from_user is None or not message.voice:
        return

    user_id = from_user.id

    # Check if user is in booking FSM — ask to complete or cancel
    current_state = await state.get_state()
    if current_state is not None:
        await message.answer(
            "Вы в процессе записи. Для голосовых сообщений завершите запись или нажмите ❌ Отмена."
        )
        return

    # Check rate limit for AI requests
    rate_limiter = get_rate_limiter()
    if rate_limiter and rate_limiter.is_ai_rate_limited(user_id):
        await message.answer(
            "Слишком много запросов. Подождите минуту или используйте кнопки меню."
        )
        return

    # Show "recording audio" while downloading and transcribing
    async with ChatActionSender(
        bot=message.bot,
        chat_id=message.chat.id,
        message_thread_id=message.message_thread_id,
        action="record_voice",
        interval=4.0,
    ):
        transcribed_text = await _transcribe_voice(message.bot, message.voice.file_id)

    if not transcribed_text:
        await message.answer(
            "Не удалось распознать голосовое сообщение. "
            "Попробуйте отправить текстом или используйте кнопки меню."
        )
        return

    # Log transcription
    logger.info("Voice from user %s: %s", user_id, transcribed_text[:100])

    # Reply with what we heard (for user confirmation)
    await message.answer(f"🎤 _\"{transcribed_text}\"_", parse_mode="Markdown")

    # Record AI request for rate limiting
    if rate_limiter:
        rate_limiter.record_ai_request(user_id)

    # Process transcribed text through AI chat
    async with ChatActionSender(
        bot=message.bot,
        chat_id=message.chat.id,
        message_thread_id=message.message_thread_id,
        interval=4.5,
    ):
        response = await chat(user_id, transcribed_text)

    await safe_reply(message, response.text, reply_markup=response.keyboard)
