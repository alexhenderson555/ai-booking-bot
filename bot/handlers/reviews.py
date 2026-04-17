"""Handler for post-visit review collection.

Sends review requests to users after their appointment is marked completed,
and processes their ratings and feedback.
"""

from __future__ import annotations

import logging

from aiogram import Router, types, F
from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.models.database import (
    create_review,
    get_booking,
    get_review_for_booking,
)
from bot.utils.config_loader import get_config

logger = logging.getLogger(__name__)
router = Router()


class ReviewRatingCB(CallbackData, prefix="review_rate"):
    """Review rating callback."""
    booking_id: int
    rating: int


class ReviewSkipCB(CallbackData, prefix="review_skip"):
    """Skip review callback."""
    booking_id: int


def build_review_keyboard(booking_id: int) -> InlineKeyboardMarkup:
    """Build star rating keyboard."""
    stars = [
        InlineKeyboardButton(
            text="⭐" * i,
            callback_data=ReviewRatingCB(booking_id=booking_id, rating=i).pack(),
        )
        for i in range(1, 6)
    ]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            stars[:3],  # 1-3 stars
            stars[3:],  # 4-5 stars
            [
                InlineKeyboardButton(
                    text="Пропустить",
                    callback_data=ReviewSkipCB(booking_id=booking_id).pack(),
                )
            ],
        ]
    )


async def send_review_request(
    bot: types.Bot,
    telegram_id: int,
    booking_id: int,
    service_name: str,
    master_name: str,
) -> bool:
    """Send a review request message to the user.

    Returns True if message was sent successfully.
    """
    try:
        keyboard = build_review_keyboard(booking_id)
        await bot.send_message(
            telegram_id,
            f"✨ Спасибо за визит!\n\n"
            f"Как вам понравился сервис?\n"
            f"Услуга: *{service_name}*\n"
            f"Специалист: *{master_name}*\n\n"
            f"Оцените визит по шкале от 1 до 5 звёзд:",
            reply_markup=keyboard,
            parse_mode="Markdown",
        )
        return True
    except Exception:
        logger.warning("Failed to send review request to %s", telegram_id)
        return False


@router.callback_query(ReviewRatingCB.filter())
async def handle_review_rating(
    callback: types.CallbackQuery,
    callback_data: ReviewRatingCB,
) -> None:
    """Handle star rating selection."""
    await callback.answer()
    if callback.from_user is None or callback.message is None:
        return

    user_id = callback.from_user.id
    booking_id = callback_data.booking_id
    rating = callback_data.rating

    # Check booking belongs to user
    booking = await get_booking(booking_id)
    if not booking or booking["client_telegram_id"] != user_id:
        await callback.message.answer("Ошибка: запись не найдена.")
        return

    # Check not already reviewed
    existing = await get_review_for_booking(booking_id)
    if existing:
        await callback.message.answer("Вы уже оставили отзыв. Спасибо!")
        return

    # Create review
    await create_review(booking_id, user_id, rating)

    cfg = get_config()
    service = cfg.get_service_by_id(booking["service_id"])
    master = cfg.get_master_by_id(booking["master_id"])

    stars = "⭐" * rating
    await callback.message.edit_text(
        f"Спасибо за оценку! {stars}\n\n"
        f"Услуга: {service.name if service else booking['service_id']}\n"
        f"Специалист: {master.name if master else booking['master_id']}\n\n"
        f"Ждём вас снова! 🙌"
    )

    logger.info(
        "Review created: booking=%d, user=%d, rating=%d",
        booking_id, user_id, rating
    )


@router.callback_query(ReviewSkipCB.filter())
async def handle_review_skip(
    callback: types.CallbackQuery,
    callback_data: ReviewSkipCB,
) -> None:
    """Handle skip review button."""
    await callback.answer()
    if callback.message is None:
        return

    await callback.message.edit_text(
        "Хорошо, в другой раз! 🙂\n"
        "Спасибо за визит, ждём вас снова!"
    )
