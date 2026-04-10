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

from bot.models.database import (
    get_booking,
    get_booking_stats,
    get_bookings_for_date,
    get_bookings_for_export,
    mark_booking_payment_succeeded,
)
from bot.services import channel_delivery
from bot.services.booking_service import mark_booking_completed, mark_booking_no_show
from bot.settings import settings
from bot.utils.config_loader import get_config
from bot.utils.timezone import now_tz, today_tz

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
    """Уведомление о новой записи (основной админ + extra_telegram_chat_ids из YAML)."""
    if not _bot_instance:
        logger.warning("Bot instance not set — cannot send admin notification")
        return

    cfg = get_config()
    if not cfg.notifications.events.new_booking:
        return

    user_link = f"@{user.username}" if user.username else f"[{user.first_name}](tg://user?id={user.id})"
    staff_label = cfg.business.staff_label.capitalize()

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
    lid = (data.get("location_id") or "").strip()
    if lid:
        loc = cfg.get_location_by_id(lid)
        if loc:
            text += f"\n🏬 Точка: {loc.name}"

    for chat_id in cfg.notification_recipient_chat_ids():
        try:
            await _bot_instance.send_message(
                chat_id=chat_id,
                text=text,
                parse_mode="Markdown",
            )
        except Exception:
            logger.exception("Failed to send admin notification to %s", chat_id)


async def notify_booking_cancelled(booking_id: int) -> None:
    if not _bot_instance:
        return
    cfg = get_config()
    if not cfg.notifications.events.cancellation:
        return
    booking = await get_booking(booking_id)
    if not booking:
        return
    service = cfg.get_service_by_id(booking["service_id"])
    master = cfg.get_master_by_id(booking["master_id"])
    staff_label = cfg.business.staff_label.capitalize()
    text = (
        f"❌ *Отмена записи #{booking_id}*\n\n"
        f"💇 {service.name if service else booking['service_id']}\n"
        f"👩‍🎨 {staff_label}: {master.name if master else booking['master_id']}\n"
        f"📅 {booking['booking_date']} {booking['booking_time']}"
    )
    for chat_id in cfg.notification_recipient_chat_ids():
        try:
            await _bot_instance.send_message(chat_id, text, parse_mode="Markdown")
        except Exception:
            logger.exception("notify_booking_cancelled chat %s", chat_id)


async def notify_booking_rescheduled(
    booking_id: int,
    old_date: str,
    old_time: str,
    new_date: str,
    new_time: str,
) -> None:
    if not _bot_instance:
        return
    cfg = get_config()
    if not cfg.notifications.events.reschedule:
        return
    booking = await get_booking(booking_id)
    if not booking:
        return
    service = cfg.get_service_by_id(booking["service_id"])
    text = (
        f"🗓 *Перенос #{booking_id}*\n\n"
        f"💇 {service.name if service else booking['service_id']}\n"
        f"Было: {old_date} {old_time}\n"
        f"Стало: *{new_date} {new_time}*"
    )
    for chat_id in cfg.notification_recipient_chat_ids():
        try:
            await _bot_instance.send_message(chat_id, text, parse_mode="Markdown")
        except Exception:
            logger.exception("notify_booking_rescheduled chat %s", chat_id)


async def notify_deposit_paid(booking_id: int, amount_rub: int) -> None:
    if not _bot_instance:
        return
    cfg = get_config()
    text = f"💳 *Оплата депозита* по записи #{booking_id}\nСумма: {amount_rub}₽"
    for chat_id in cfg.notification_recipient_chat_ids():
        try:
            await _bot_instance.send_message(chat_id, text, parse_mode="Markdown")
        except Exception:
            logger.exception("notify_deposit_paid chat %s", chat_id)


async def apply_yookassa_webhook_payload(payload: dict) -> bool:
    """Разбор уведомления YooKassa; при успехе помечает оплату и уведомляет админов."""
    event = (payload.get("event") or "").strip()
    obj = payload.get("object")
    if not isinstance(obj, dict):
        return False
    if event != "payment.succeeded":
        return False

    from bot.services.payment_service import fetch_yookassa_payment, yookassa_configured

    if not yookassa_configured():
        return False

    payment_id = str(obj.get("id") or "")
    metadata = obj.get("metadata") or {}
    bid_raw = metadata.get("booking_id")
    if not bid_raw or not payment_id:
        return False
    try:
        booking_id = int(bid_raw)
    except (TypeError, ValueError):
        return False

    remote = await fetch_yookassa_payment(payment_id)
    if remote is None:
        return False
    status = getattr(remote, "status", None)
    if status != "succeeded":
        return False

    ok = await mark_booking_payment_succeeded(booking_id)
    if ok:
        booking = await get_booking(booking_id)
        amt = int((booking or {}).get("payment_amount_kopeks") or 0)
        rub = max(1, amt // 100) if amt else get_config().business.deposit_amount
        await notify_deposit_paid(booking_id, rub)
    return ok


# ── Admin commands ─────────────────────────────────────────────────────────────


@router.message(Command("bookings"))
async def cmd_bookings(message: types.Message) -> None:
    """Show today's bookings (admin only)."""
    if not _is_admin_message(message):
        await message.answer("⛔ Эта команда доступна только администратору.")
        return

    today = today_tz().isoformat()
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
    tomorrow = (today_tz() + timedelta(days=1)).isoformat()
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
    ts = now_tz().strftime("%Y%m%d-%H%M%S")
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
    if booking:
        try:
            await channel_delivery.send_client_plain_text(
                booking["client_telegram_id"],
                "Спасибо за визит! 💚\n"
                "Если захотите, можно записаться снова в этом чате.",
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
    if booking:
        try:
            await channel_delivery.send_client_plain_text(
                booking["client_telegram_id"],
                "Похоже, сегодня вы не смогли прийти.\n"
                "Если хотите, давайте подберём новое удобное время 🙌",
            )
        except Exception:
            logger.exception("Failed to send no-show message for booking #%d", booking_id)
