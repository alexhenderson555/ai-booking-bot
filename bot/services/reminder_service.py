"""Appointment reminder service.

Periodically checks for upcoming appointments and sends Telegram reminders
to clients 1 hour before their booking.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from aiogram import Bot
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.models.database import get_unreminded_bookings, mark_reminder_sent
from bot.utils.config_loader import get_config

logger = logging.getLogger(__name__)


async def check_and_send_reminders(bot: Bot) -> None:
    """Check for bookings happening in ~1 hour and send reminders.

    This function is meant to be called every 5-10 minutes by a scheduler.
    """
    now = datetime.now()
    target_time = now + timedelta(hours=1)
    target_date = target_time.date().isoformat()
    target_time_str = target_time.strftime("%H:%M")

    bookings = await get_unreminded_bookings(target_date, target_time_str)

    if not bookings:
        return

    cfg = get_config()

    for b in bookings:
        # Only remind if the booking is actually within the next ~70 minutes
        booking_dt = datetime.strptime(
            f"{b['booking_date']} {b['booking_time']}", "%Y-%m-%d %H:%M"
        )
        diff = (booking_dt - now).total_seconds() / 60

        if diff < 0 or diff > 70:
            continue

        service = cfg.get_service_by_id(b["service_id"])
        master = cfg.get_master_by_id(b["master_id"])
        s_name = service.name if service else b["service_id"]
        m_name = master.name if master else b["master_id"]
        staff_label = cfg.business.staff_label.capitalize()

        text = (
            f"⏰ *Напоминание!*\n\n"
            f"Через ~1 час у вас запись:\n"
            f"💇 {s_name}\n"
            f"👩‍🎨 {staff_label}: {m_name}\n"
            f"🕐 Время: {b['booking_time']}\n"
            f"📍 {cfg.business.address}\n\n"
            f"Подтвердите визит или отмените запись:"
        )
        actions = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="✅ Я приду", callback_data=f"confirm_bk:{b['id']}"),
                    InlineKeyboardButton(text="❌ Отменить", callback_data=f"cancel_bk:{b['id']}"),
                ]
            ]
        )

        try:
            await bot.send_message(
                chat_id=b["client_telegram_id"],
                text=text,
                parse_mode="Markdown",
                reply_markup=actions,
            )
            await mark_reminder_sent(b["id"])
            logger.info("Sent reminder for booking #%d to user %d",
                        b["id"], b["client_telegram_id"])
        except Exception:
            logger.exception("Failed to send reminder for booking #%d", b["id"])
