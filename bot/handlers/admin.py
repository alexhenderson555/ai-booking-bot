"""Admin notifications and commands.

Sends booking alerts to the admin Telegram chat and provides /bookings command.
"""

from __future__ import annotations

import csv
import logging
from datetime import datetime
from datetime import date
from pathlib import Path

from aiogram import Bot, F, Router, types
from aiogram.filters import Command
from aiogram.types import FSInputFile

from bot.models.database import get_booking, get_booking_stats, get_bookings_for_date, get_bookings_for_export
from bot.services.booking_service import mark_booking_completed, mark_booking_no_show
from bot.settings import settings
from bot.utils.config_loader import get_config

logger = logging.getLogger(__name__)
router = Router()

_bot_instance: Bot | None = None


def set_bot(bot: Bot) -> None:
    """Store bot reference for sending admin notifications."""
    global _bot_instance
    _bot_instance = bot


def _is_admin_message(message: types.Message) -> bool:
    return bool(message.from_user and message.from_user.id == settings.admin_chat_id)


def _is_admin_callback(callback: types.CallbackQuery) -> bool:
    return bool(callback.from_user and callback.from_user.id == settings.admin_chat_id)


async def notify_new_booking(booking_id: int, data: dict, user: types.User) -> None:
    """Send a notification to the admin about a new booking."""
    if not _bot_instance:
        logger.warning("Bot instance not set — cannot send admin notification")
        return

    user_link = f"@{user.username}" if user.username else f"[{user.first_name}](tg://user?id={user.id})"
    staff_label = get_config().business.staff_label.capitalize()

    text = (
        f"🆕 *Новая запись #{booking_id}*\n\n"
        f"👤 Клиент: {user_link}\n"
        f"📱 Телефон: {data.get('phone', 'не указан')}\n"
        f"💇 Услуга: {data['service_name']}\n"
        f"👩‍🎨 {staff_label}: {data['master_name']}\n"
        f"📅 Дата: {data['booking_date']}\n"
        f"🕐 Время: {data['booking_time']}\n"
        f"💰 Стоимость: {data['price']}₽"
    )
    try:
        await _bot_instance.send_message(
            chat_id=settings.admin_chat_id,
            text=text,
            parse_mode="Markdown",
        )
    except Exception:
        logger.exception("Failed to send admin notification")


# ── Admin commands ─────────────────────────────────────────────────────────────


@router.message(Command("bookings"))
async def cmd_bookings(message: types.Message) -> None:
    """Show today's bookings (admin only)."""
    if not _is_admin_message(message):
        await message.answer("⛔ Эта команда доступна только администратору.")
        return

    today = date.today().isoformat()
    bookings = await get_bookings_for_date(today)
    cfg = get_config()
    staff_label = cfg.business.staff_label.capitalize()

    if not bookings:
        await message.answer("📅 На сегодня записей нет.")
        return

    lines = [f"📅 *Записи на {today}:*\n"]
    for b in bookings:
        service = cfg.get_service_by_id(b["service_id"])
        master = cfg.get_master_by_id(b["master_id"])
        s_name = service.name if service else b["service_id"]
        m_name = master.name if master else b["master_id"]
        lines.append(
            f"• {b['booking_time']} — {s_name} ({staff_label}: {m_name}) "
            f"[#{b['id']}]"
        )

    await message.answer("\n".join(lines), parse_mode="Markdown")

    for b in bookings:
        service = cfg.get_service_by_id(b["service_id"])
        master = cfg.get_master_by_id(b["master_id"])
        s_name = service.name if service else b["service_id"]
        m_name = master.name if master else b["master_id"]
        text = (
            f"#{b['id']} • {b['booking_time']}\n"
            f"💇 {s_name}\n"
            f"👩‍🎨 {staff_label}: {m_name}\n"
            f"👤 Client ID: {b['client_telegram_id']}"
        )
        controls = types.InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    types.InlineKeyboardButton(text="✅ Завершено", callback_data=f"admin_complete:{b['id']}"),
                    types.InlineKeyboardButton(text="🚫 No-show", callback_data=f"admin_noshow:{b['id']}"),
                ]
            ]
        )
        await message.answer(text, reply_markup=controls)


@router.message(Command("tomorrow"))
async def cmd_tomorrow(message: types.Message) -> None:
    """Show tomorrow's bookings (admin only)."""
    if not _is_admin_message(message):
        await message.answer("⛔ Эта команда доступна только администратору.")
        return

    from datetime import timedelta
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    bookings = await get_bookings_for_date(tomorrow)
    cfg = get_config()
    staff_label = cfg.business.staff_label.capitalize()

    if not bookings:
        await message.answer("📅 На завтра записей нет.")
        return

    lines = [f"📅 *Записи на {tomorrow}:*\n"]
    for b in bookings:
        service = cfg.get_service_by_id(b["service_id"])
        master = cfg.get_master_by_id(b["master_id"])
        s_name = service.name if service else b["service_id"]
        m_name = master.name if master else b["master_id"]
        lines.append(
            f"• {b['booking_time']} — {s_name} ({staff_label}: {m_name}) "
            f"[#{b['id']}]"
        )

    await message.answer("\n".join(lines), parse_mode="Markdown")


@router.message(Command("stats"))
async def cmd_stats(message: types.Message) -> None:
    """Show operational stats (admin only)."""
    if not _is_admin_message(message):
        await message.answer("⛔ Эта команда доступна только администратору.")
        return

    stats = await get_booking_stats(days=30)
    total = stats["total"]
    cancellation_rate = (stats["cancelled"] / total * 100) if total else 0.0

    text = (
        f"📊 *Статистика за {stats['window_days']} дней*\n\n"
        f"Всего создано: {stats['total']}\n"
        f"✅ Подтверждено: {stats['confirmed']}\n"
        f"❌ Отменено: {stats['cancelled']}\n"
        f"🏁 Завершено: {stats['completed']}\n"
        f"🚫 No-show: {stats['no_show']}\n"
        f"📉 Доля отмен: {cancellation_rate:.1f}%\n\n"
        f"Сегодня (подтверждено): {stats['today_confirmed']}\n"
        f"Завтра (подтверждено): {stats['tomorrow_confirmed']}\n"
        f"Ближайшие 7 дней (подтверждено): {stats['next_7_days_confirmed']}"
    )
    await message.answer(text, parse_mode="Markdown")


@router.message(Command("export_csv"))
async def cmd_export_csv(message: types.Message) -> None:
    """Export bookings to CSV for the last N days (admin only)."""
    if not _is_admin_message(message):
        await message.answer("⛔ Эта команда доступна только администратору.")
        return

    days = 30
    parts = (message.text or "").split()
    if len(parts) > 1:
        try:
            days = int(parts[1])
        except ValueError:
            await message.answer("Использование: /export_csv [days], например /export_csv 30")
            return

    if days < 1 or days > 365:
        await message.answer("Период должен быть в диапазоне от 1 до 365 дней.")
        return

    rows = await get_bookings_for_export(days=days)

    export_dir = Path("data/exports")
    export_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    file_path = export_dir / f"bookings-export-{days}d-{ts}.csv"

    with file_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "id",
                "created_at",
                "booking_date",
                "booking_time",
                "status",
                "service_id",
                "master_id",
                "duration_min",
                "price",
                "notes",
                "client_telegram_id",
                "client_first_name",
                "client_last_name",
                "client_username",
                "client_phone",
            ]
        )
        for r in rows:
            writer.writerow(
                [
                    r.get("id", ""),
                    r.get("created_at", ""),
                    r.get("booking_date", ""),
                    r.get("booking_time", ""),
                    r.get("status", ""),
                    r.get("service_id", ""),
                    r.get("master_id", ""),
                    r.get("duration_min", ""),
                    r.get("price", ""),
                    r.get("notes", ""),
                    r.get("client_telegram_id", ""),
                    r.get("client_first_name", ""),
                    r.get("client_last_name", ""),
                    r.get("client_username", ""),
                    r.get("client_phone", ""),
                ]
            )

    await message.answer_document(
        document=FSInputFile(path=str(file_path), filename=file_path.name),
        caption=f"📄 Экспорт записей за {days} дней. Строк: {len(rows)}",
    )


@router.callback_query(F.data.startswith("admin_complete:"))
async def mark_complete(callback: types.CallbackQuery) -> None:
    if not _is_admin_callback(callback):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    booking_id = int(callback.data.split(":", 1)[1])  # type: ignore[union-attr]
    success = await mark_booking_completed(booking_id)
    if not success:
        await callback.answer("Не удалось отметить запись (возможно, уже закрыта).", show_alert=True)
        return

    await callback.answer("Отмечено как завершено ✅")
    await callback.message.edit_reply_markup(reply_markup=None)  # type: ignore[union-attr]

    booking = await get_booking(booking_id)
    if booking and _bot_instance:
        try:
            await _bot_instance.send_message(
                chat_id=booking["client_telegram_id"],
                text=(
                    "Спасибо за визит! 💚\n"
                    "Если захотите, можно записаться снова в этом чате."
                ),
            )
        except Exception:
            logger.exception("Failed to send completion message for booking #%d", booking_id)


@router.callback_query(F.data.startswith("admin_noshow:"))
async def mark_no_show(callback: types.CallbackQuery) -> None:
    if not _is_admin_callback(callback):
        await callback.answer("Недостаточно прав", show_alert=True)
        return

    booking_id = int(callback.data.split(":", 1)[1])  # type: ignore[union-attr]
    success = await mark_booking_no_show(booking_id)
    if not success:
        await callback.answer("Не удалось отметить no-show (возможно, уже закрыта).", show_alert=True)
        return

    await callback.answer("Отмечено как no-show 🚫")
    await callback.message.edit_reply_markup(reply_markup=None)  # type: ignore[union-attr]

    booking = await get_booking(booking_id)
    if booking and _bot_instance:
        try:
            await _bot_instance.send_message(
                chat_id=booking["client_telegram_id"],
                text=(
                    "Похоже, сегодня вы не смогли прийти.\n"
                    "Если хотите, давайте подберём новое удобное время 🙌"
                ),
            )
        except Exception:
            logger.exception("Failed to send no-show message for booking #%d", booking_id)
