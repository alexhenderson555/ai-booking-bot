"""Quick-action handlers: price list, FAQ, contacts, my bookings."""

from __future__ import annotations

from datetime import date, datetime

from aiogram import F, Router, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.models.database import get_booking
from bot.services.booking_service import (
    SlotUnavailableError,
    cancel_client_booking,
    format_booking_summary,
    get_upcoming_bookings,
    reschedule_client_booking,
)
from bot.services.schedule_service import get_available_dates, get_available_slots
from bot.settings import settings
from bot.utils.config_loader import get_config

router = Router()


class RescheduleStates(StatesGroup):
    choosing_date = State()
    choosing_time = State()


_DAY_NAMES = {0: "Пн", 1: "Вт", 2: "Ср", 3: "Чт", 4: "Пт", 5: "Сб", 6: "Вс"}
_MONTH_NAMES = {1: "янв", 2: "фев", 3: "мар", 4: "апр", 5: "мая", 6: "июн", 7: "июл", 8: "авг", 9: "сен", 10: "окт", 11: "ноя", 12: "дек"}


def _format_date(d: date) -> str:
    return f"{_DAY_NAMES[d.weekday()]}, {d.day} {_MONTH_NAMES[d.month]}"


def _hours_left(booking: dict) -> float:
    booking_dt = datetime.strptime(
        f"{booking['booking_date']} {booking['booking_time']}",
        "%Y-%m-%d %H:%M",
    )
    return (booking_dt - datetime.now()).total_seconds() / 3600


def _is_too_late_for_change(booking: dict) -> bool:
    cutoff_hours = max(0, settings.cancellation_cutoff_hours)
    return _hours_left(booking) < cutoff_hours


# ── Price list ─────────────────────────────────────────────────────────────────


@router.message(F.text == "💰 Прайс-лист")
async def show_prices(message: types.Message) -> None:
    cfg = get_config()
    text = f"💰 *Прайс-лист — {cfg.business.name}*\n{cfg.format_price_list()}"
    await message.answer(text, parse_mode="Markdown")


# ── FAQ ────────────────────────────────────────────────────────────────────────


@router.message(F.text == "❓ FAQ")
async def show_faq(message: types.Message) -> None:
    cfg = get_config()
    text = f"❓ *Частые вопросы*\n\n{cfg.format_faq()}"
    await message.answer(text, parse_mode="Markdown")


# ── Address & contacts ─────────────────────────────────────────────────────────


@router.message(F.text == "📍 Адрес и контакты")
async def show_contacts(message: types.Message) -> None:
    cfg = get_config()
    b = cfg.business

    day_names = {"mon": "Пн", "tue": "Вт", "wed": "Ср", "thu": "Чт", "fri": "Пт", "sat": "Сб", "sun": "Вс"}
    wh_lines = []
    for key, label in day_names.items():
        val = b.working_hours.get(key)
        wh_lines.append(f"  {label}: {val or 'выходной'}")

    text = (
        f"📍 *{b.name}*\n\n"
        f"🏠 Адрес: {b.address}\n"
        f"📞 Телефон: {b.phone}\n"
        f"📸 Instagram: {b.instagram}\n\n"
        f"🕐 *Режим работы:*\n" + "\n".join(wh_lines)
    )
    await message.answer(text, parse_mode="Markdown")


# ── My bookings ───────────────────────────────────────────────────────────────


@router.message(F.text == "📅 Мои записи")
async def show_my_bookings(message: types.Message) -> None:
    user_id = message.from_user.id  # type: ignore[union-attr]
    bookings = await get_upcoming_bookings(user_id)

    if not bookings:
        await message.answer("У вас нет предстоящих записей. Хотите записаться? 📋")
        return

    cfg = get_config()
    for b in bookings:
        service = cfg.get_service_by_id(b["service_id"])
        master = cfg.get_master_by_id(b["master_id"])

        text = format_booking_summary(
            service_name=service.name if service else b["service_id"],
            master_name=master.name if master else b["master_id"],
            booking_date=b["booking_date"],
            booking_time=b["booking_time"],
            duration_min=b["duration_min"],
            price=b["price"],
        )
        text += f"\n🔢 Номер записи: #{b['id']}"

        buttons = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="🗓 Перенести", callback_data=f"resch_bk:{b['id']}"),
                    InlineKeyboardButton(text="❌ Отменить", callback_data=f"cancel_bk:{b['id']}"),
                ]
            ]
        )
        await message.answer(text, parse_mode="Markdown", reply_markup=buttons)


@router.callback_query(F.data.startswith("cancel_bk:"))
async def cancel_existing_booking(callback: types.CallbackQuery) -> None:
    booking_id = int(callback.data.split(":", 1)[1])  # type: ignore[union-attr]
    booking = await get_booking(booking_id)

    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return
    if booking["client_telegram_id"] != callback.from_user.id:
        await callback.answer("Это не ваша запись", show_alert=True)
        return

    cutoff_hours = max(0, settings.cancellation_cutoff_hours)
    if _is_too_late_for_change(booking):
        await callback.answer(
            f"Отмена доступна не позднее, чем за {cutoff_hours} ч. До визита осталось меньше времени.",
            show_alert=True,
        )
        return

    success = await cancel_client_booking(booking_id)
    if success:
        await callback.message.edit_text(f"✅ Запись #{booking_id} отменена.")  # type: ignore[union-attr]
    else:
        await callback.answer("Не удалось отменить запись", show_alert=True)


@router.callback_query(F.data.startswith("confirm_bk:"))
async def confirm_existing_booking(callback: types.CallbackQuery) -> None:
    booking_id = int(callback.data.split(":", 1)[1])  # type: ignore[union-attr]
    booking = await get_booking(booking_id)

    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return
    if booking["client_telegram_id"] != callback.from_user.id:
        await callback.answer("Это не ваша запись", show_alert=True)
        return
    if booking["status"] != "confirmed":
        await callback.answer("Эта запись уже не активна.", show_alert=True)
        return

    await callback.answer("Отлично, ждём вас! ✅")
    await callback.message.edit_reply_markup(reply_markup=None)  # type: ignore[union-attr]


@router.callback_query(F.data.startswith("resch_bk:"))
async def start_reschedule_flow(callback: types.CallbackQuery, state: FSMContext) -> None:
    booking_id = int(callback.data.split(":", 1)[1])  # type: ignore[union-attr]
    booking = await get_booking(booking_id)

    if not booking:
        await callback.answer("Запись не найдена", show_alert=True)
        return
    if booking["client_telegram_id"] != callback.from_user.id:
        await callback.answer("Это не ваша запись", show_alert=True)
        return
    if booking["status"] != "confirmed":
        await callback.answer("Можно переносить только активную запись.", show_alert=True)
        return

    cutoff_hours = max(0, settings.cancellation_cutoff_hours)
    if _is_too_late_for_change(booking):
        await callback.answer(
            f"Перенос доступен не позднее, чем за {cutoff_hours} ч до визита.",
            show_alert=True,
        )
        return

    cfg = get_config()
    service = cfg.get_service_by_id(booking["service_id"])
    if not service:
        await callback.answer("Не удалось определить услугу для переноса.", show_alert=True)
        return

    dates = get_available_dates(booking["master_id"], days_ahead=14)
    if not dates:
        await callback.answer("Нет доступных дат для переноса.", show_alert=True)
        return

    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for d in dates:
        row.append(InlineKeyboardButton(text=_format_date(d), callback_data=f"resch_date:{d.isoformat()}"))
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="resch_cancel")])

    await state.set_state(RescheduleStates.choosing_date)
    await state.update_data(
        booking_id=booking_id,
        master_id=booking["master_id"],
        service_duration=service.duration_min,
        service_id=booking["service_id"],
    )
    await callback.message.edit_text(  # type: ignore[union-attr]
        "🗓 Выберите новую дату:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )


@router.callback_query(RescheduleStates.choosing_date, F.data.startswith("resch_date:"))
async def choose_reschedule_date(callback: types.CallbackQuery, state: FSMContext) -> None:
    date_str = callback.data.split(":", 1)[1]  # type: ignore[union-attr]
    data = await state.get_data()
    target_date = date.fromisoformat(date_str)
    slots = await get_available_slots(
        data["master_id"],
        target_date,
        data["service_duration"],
        service_id=data.get("service_id"),
    )
    if not slots:
        await callback.answer("На эту дату нет свободного времени.", show_alert=True)
        return

    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for slot in slots:
        row.append(InlineKeyboardButton(text=slot, callback_data=f"resch_time:{slot}"))
        if len(row) == 4:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="resch_back_dates")])
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="resch_cancel")])

    await state.update_data(new_booking_date=date_str)
    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Дата: *{_format_date(target_date)}*\n\nВыберите новое время:",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await state.set_state(RescheduleStates.choosing_time)


@router.callback_query(RescheduleStates.choosing_time, F.data == "resch_back_dates")
async def back_to_reschedule_dates(callback: types.CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    dates = get_available_dates(data["master_id"], days_ahead=14)

    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for d in dates:
        row.append(InlineKeyboardButton(text=_format_date(d), callback_data=f"resch_date:{d.isoformat()}"))
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="resch_cancel")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        "🗓 Выберите новую дату:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await state.set_state(RescheduleStates.choosing_date)


@router.callback_query(RescheduleStates.choosing_time, F.data.startswith("resch_time:"))
async def apply_reschedule(callback: types.CallbackQuery, state: FSMContext) -> None:
    new_time = callback.data.split(":", 1)[1]  # type: ignore[union-attr]
    data = await state.get_data()
    booking_id = data["booking_id"]
    new_date = data["new_booking_date"]

    try:
        updated = await reschedule_client_booking(booking_id, new_date, new_time)
    except SlotUnavailableError:
        await callback.answer("Этот слот уже заняли. Выберите другой.", show_alert=True)
        return

    if not updated:
        await callback.message.edit_text("❌ Не удалось перенести запись. Попробуйте ещё раз.")  # type: ignore[union-attr]
    else:
        await callback.message.edit_text(  # type: ignore[union-attr]
            f"✅ Запись #{booking_id} перенесена на {new_date} {new_time}.",
        )
    await state.clear()


@router.callback_query(F.data == "resch_cancel")
async def cancel_reschedule_flow(callback: types.CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.message.edit_text("Перенос отменён.")  # type: ignore[union-attr]
