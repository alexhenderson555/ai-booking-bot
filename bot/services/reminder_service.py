"""Напоминания за ~1 час до визита (Telegram — с кнопками; VK/MAX — текст)."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from aiogram import Bot
from bot.keyboards.booking import build_booking_reminder_actions_keyboard
from bot.models.database import get_unreminded_bookings, mark_reminder_sent
from bot.services import channel_delivery
from bot.utils.config_loader import get_config
from bot.utils.timezone import now_tz

logger = logging.getLogger(__name__)


async def check_and_send_reminders(bot: Bot) -> None:
    """Check for bookings happening in ~1 hour and send reminders.

    This function is meant to be called every 5-10 minutes by a scheduler.
    """
    now = now_tz().replace(tzinfo=None)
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

        loc_addr = cfg.resolve_location_address((b.get("location_id") or "") or None)

        # Кастомный текст напоминания из конфига (если задан)
        custom_reminder = cfg.business.reminder_text.strip()
        custom_block_md = f"\n\n💡 _{custom_reminder}_" if custom_reminder else ""
        custom_block_plain = f"\n\n{custom_reminder}" if custom_reminder else ""

        text_md = (
            f"⏰ *Напоминание!*\n\n"
            f"Через ~1 час у вас запись:\n"
            f"💇 {s_name}\n"
            f"👩‍🎨 {staff_label}: {m_name}\n"
            f"🕐 Время: {b['booking_time']}\n"
            f"📍 {loc_addr}"
            f"{custom_block_md}\n\n"
            f"Подтвердите визит или отмените запись:"
        )
        text_plain = (
            f"Напоминание: через ~1 час запись.\n"
            f"{s_name}\n"
            f"{staff_label}: {m_name}\n"
            f"Время: {b['booking_time']}\n"
            f"Адрес: {loc_addr}"
            f"{custom_block_plain}\n\n"
            f"Чтобы подтвердить или отменить — напишите об этом в ответ боту."
        )
        actions = build_booking_reminder_actions_keyboard(b["id"])

        internal_id = b["client_telegram_id"]
        # Channel info is already joined into the row by get_unreminded_bookings,
        # so we avoid an extra DB round-trip per booking.
        channel = (b.get("client_channel") or "telegram")

        try:
            if channel == "telegram":
                await bot.send_message(
                    chat_id=internal_id,
                    text=text_md,
                    parse_mode="Markdown",
                    reply_markup=actions,
                )
            else:
                ok = await channel_delivery.send_client_plain_text(internal_id, text_plain)
                if not ok:
                    raise RuntimeError("channel delivery failed")
            await mark_reminder_sent(b["id"])
            logger.info("Sent reminder for booking #%d to user %s (%s)", b["id"], internal_id, channel)
        except Exception:
            logger.exception("Failed to send reminder for booking #%d", b["id"])
