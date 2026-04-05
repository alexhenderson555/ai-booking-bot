"""Booking flow — multi-step conversation using FSM (Finite State Machine).

Flow: Choose category → service → specialist → date → time → phone → confirm.
"""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta

from aiogram import F, Router, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)

from bot.models.database import upsert_client, get_client_phone
from bot.services.booking_service import (
    SlotUnavailableError,
    book_appointment,
    format_booking_summary,
)
from bot.services.schedule_service import get_available_dates, get_available_slots
from bot.utils.config_loader import get_config

logger = logging.getLogger(__name__)
router = Router()

# ── FSM States ─────────────────────────────────────────────────────────────────


class BookingStates(StatesGroup):
    choosing_category = State()
    choosing_service = State()
    choosing_master = State()
    choosing_date = State()
    choosing_time = State()
    entering_phone = State()
    filling_extra = State()
    confirming = State()


# ── Helpers ────────────────────────────────────────────────────────────────────

_DAY_NAMES = {
    0: "Пн", 1: "Вт", 2: "Ср", 3: "Чт", 4: "Пт", 5: "Сб", 6: "Вс",
}
_MONTH_NAMES = {
    1: "янв", 2: "фев", 3: "мар", 4: "апр", 5: "мая", 6: "июн",
    7: "июл", 8: "авг", 9: "сен", 10: "окт", 11: "ноя", 12: "дек",
}


def _format_date(d: date) -> str:
    """Format date as 'Пн, 21 мар'."""
    dow = _DAY_NAMES[d.weekday()]
    month = _MONTH_NAMES[d.month]
    return f"{dow}, {d.day} {month}"


def _build_extra_notes(extra_answers: dict[str, str]) -> str:
    """Serialize extra booking form answers for storing in DB."""
    return json.dumps(extra_answers, ensure_ascii=False)


def _apply_price_modifiers(service_id: str, base_price: int, extra_answers: dict[str, str]) -> int:
    """Apply optional service-level price modifiers based on extra answers."""
    cfg = get_config()
    service = cfg.get_service_by_id(service_id)
    if not service:
        return base_price

    price = float(base_price)
    for field_id, value_map in service.price_modifiers.items():
        selected = extra_answers.get(field_id)
        if selected is None:
            continue
        if selected in value_map:
            price *= float(value_map[selected])
    return int(round(price))


async def _ask_current_extra_field(message: types.Message, state: FSMContext) -> None:
    """Prompt user for the current extra field from config."""
    data = await state.get_data()
    fields = data.get("extra_fields", [])
    index = data.get("extra_index", 0)
    if index >= len(fields):
        await _show_confirmation(message, state)
        return

    field = fields[index]
    label = field["label"]
    ftype = field.get("type", "text")
    required = field.get("required", True)

    if ftype == "choice":
        options = field.get("options", [])
        buttons = [[InlineKeyboardButton(text=opt, callback_data=f"extra_choice:{opt}")] for opt in options]
        if not required:
            buttons.append([InlineKeyboardButton(text="⏭ Пропустить", callback_data="extra_skip")])
        buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking")])
        await message.answer(
            f"📝 {label}:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        )
        await state.set_state(BookingStates.filling_extra)
        return

    hint = "Введите число." if ftype == "number" else "Введите текст."
    if not required:
        hint += " Можно пропустить: отправьте '-'"
    await message.answer(f"📝 {label}\n{hint}")
    await state.set_state(BookingStates.filling_extra)


async def _continue_after_phone(message: types.Message, state: FSMContext) -> None:
    """Continue flow after phone: ask extra fields or jump to confirmation."""
    cfg = get_config()
    fields = [f.model_dump() for f in cfg.booking_form]
    if not fields:
        await _show_confirmation(message, state)
        return

    await state.update_data(
        extra_fields=fields,
        extra_index=0,
        extra_answers={},
        extra_answers_pretty={},
    )
    await _ask_current_extra_field(message, state)


# ── Step 1: Start booking → choose category ───────────────────────────────────


@router.message(F.text == "📋 Записаться")
async def start_booking(message: types.Message, state: FSMContext) -> None:
    """Entry point for booking flow."""
    cfg = get_config()
    categories = cfg.get_categories()

    buttons = [
        [InlineKeyboardButton(text=cat, callback_data=f"cat:{cat}")]
        for cat in categories
    ]
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking")])

    await message.answer(
        "Выберите категорию услуг:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await state.set_state(BookingStates.choosing_category)


# ── Step 2: Choose service within category ─────────────────────────────────────


@router.callback_query(BookingStates.choosing_category, F.data.startswith("cat:"))
async def choose_category(callback: CallbackQuery, state: FSMContext) -> None:
    category = callback.data.split(":", 1)[1]  # type: ignore[union-attr]
    cfg = get_config()
    services = cfg.get_services_by_category(category)

    await state.update_data(category=category)

    buttons = [
        [InlineKeyboardButton(
            text=f"{s.name} — {s.price}₽ ({s.duration_min} мин)",
            callback_data=f"svc:{s.id}",
        )]
        for s in services
    ]
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_categories")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"📌 *{category}*\n\nВыберите услугу:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_service)


@router.callback_query(BookingStates.choosing_service, F.data == "back_to_categories")
async def back_to_categories(callback: CallbackQuery, state: FSMContext) -> None:
    """Go back to category selection."""
    cfg = get_config()
    categories = cfg.get_categories()
    buttons = [
        [InlineKeyboardButton(text=cat, callback_data=f"cat:{cat}")]
        for cat in categories
    ]
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        "Выберите категорию услуг:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
    )
    await state.set_state(BookingStates.choosing_category)


# ── Step 3: Choose master ──────────────────────────────────────────────────────


@router.callback_query(BookingStates.choosing_service, F.data.startswith("svc:"))
async def choose_service(callback: CallbackQuery, state: FSMContext) -> None:
    service_id = callback.data.split(":", 1)[1]  # type: ignore[union-attr]
    cfg = get_config()
    service = cfg.get_service_by_id(service_id)
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        return

    await state.update_data(service_id=service_id, service_name=service.name,
                            duration_min=service.duration_min, price=service.price)

    staff = cfg.get_masters_for_service(service_id)
    staff_label_single = cfg.business.staff_label.lower()
    if not staff:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "К сожалению, для этой услуги нет доступных специалистов.",
        )
        await state.clear()
        return

    buttons = [
        [InlineKeyboardButton(
            text=f"👩‍🎨 {m.name}",
            callback_data=f"mst:{m.id}",
        )]
        for m in staff
    ]
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data=f"cat:{(await state.get_data())['category']}")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Услуга: *{service.name}* ({service.price}₽)\n\nВыберите {staff_label_single}:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_master)


# ── Step 4: Choose date ───────────────────────────────────────────────────────


@router.callback_query(BookingStates.choosing_master, F.data.startswith("mst:"))
async def choose_master(callback: CallbackQuery, state: FSMContext) -> None:
    master_id = callback.data.split(":", 1)[1]  # type: ignore[union-attr]
    cfg = get_config()
    master = cfg.get_master_by_id(master_id)
    staff_label_single = cfg.business.staff_label.capitalize()
    if not master:
        await callback.answer(f"{staff_label_single} не найден", show_alert=True)
        return

    await state.update_data(master_id=master_id, master_name=master.name)

    dates = get_available_dates(master_id, days_ahead=14)
    if not dates:
        await callback.message.edit_text(  # type: ignore[union-attr]
            f"У специалиста {master.name} нет свободных дней в ближайшие 2 недели 😔",
        )
        await state.clear()
        return

    # Show dates in rows of 3
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for d in dates:
        row.append(InlineKeyboardButton(
            text=_format_date(d),
            callback_data=f"date:{d.isoformat()}",
        ))
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_masters")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"{staff_label_single}: *{master.name}*\n\nВыберите дату:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_date)


@router.callback_query(BookingStates.choosing_date, F.data == "back_to_masters")
async def back_to_masters(callback: CallbackQuery, state: FSMContext) -> None:
    """Go back to master selection."""
    data = await state.get_data()
    cfg = get_config()
    masters = cfg.get_masters_for_service(data["service_id"])
    staff_label_single = cfg.business.staff_label.lower()

    buttons = [
        [InlineKeyboardButton(text=f"👩‍🎨 {m.name}", callback_data=f"mst:{m.id}")]
        for m in masters
    ]
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data=f"cat:{data['category']}")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"Услуга: *{data['service_name']}* ({data['price']}₽)\n\nВыберите {staff_label_single}:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_master)


# ── Step 5: Choose time ───────────────────────────────────────────────────────


@router.callback_query(BookingStates.choosing_date, F.data.startswith("date:"))
async def choose_date(callback: CallbackQuery, state: FSMContext) -> None:
    date_str = callback.data.split(":", 1)[1]  # type: ignore[union-attr]
    data = await state.get_data()
    target_date = date.fromisoformat(date_str)

    await state.update_data(booking_date=date_str)

    slots = await get_available_slots(
        data["master_id"],
        target_date,
        data["duration_min"],
        service_id=data["service_id"],
    )
    if not slots:
        await callback.answer("Нет свободного времени на эту дату 😔", show_alert=True)
        return

    # Show time slots in rows of 4
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for slot in slots:
        row.append(InlineKeyboardButton(text=slot, callback_data=f"time:{slot}"))
        if len(row) == 4:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_dates")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"{get_config().business.staff_label.capitalize()}: *{data['master_name']}*\n"
        f"Дата: *{_format_date(target_date)}*\n\n"
        f"Выберите время:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_time)


@router.callback_query(BookingStates.choosing_time, F.data == "back_to_dates")
async def back_to_dates(callback: CallbackQuery, state: FSMContext) -> None:
    """Go back to date selection."""
    data = await state.get_data()
    dates = get_available_dates(data["master_id"], days_ahead=14)

    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for d in dates:
        row.append(InlineKeyboardButton(text=_format_date(d), callback_data=f"date:{d.isoformat()}"))
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_masters")])

    await callback.message.edit_text(  # type: ignore[union-attr]
        f"{get_config().business.staff_label.capitalize()}: *{data['master_name']}*\n\nВыберите дату:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=buttons),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_date)


# ── Step 6: Phone number ──────────────────────────────────────────────────────


@router.callback_query(BookingStates.choosing_time, F.data.startswith("time:"))
async def choose_time(callback: CallbackQuery, state: FSMContext) -> None:
    time_str = callback.data.split(":", 1)[1]  # type: ignore[union-attr]
    data = await state.get_data()
    target_date = date.fromisoformat(data["booking_date"])
    available_slots = await get_available_slots(
        data["master_id"],
        target_date,
        data["duration_min"],
        service_id=data["service_id"],
    )
    if time_str not in available_slots:
        await callback.answer("Это время уже занято, выберите другой слот.", show_alert=True)
        return

    await state.update_data(booking_time=time_str)

    user_id = callback.from_user.id
    phone = await get_client_phone(user_id)

    if phone:
        # Already have phone, skip to confirmation
        await state.update_data(phone=phone)
        await _continue_after_phone(callback.message, state)  # type: ignore[arg-type]
    else:
        # Ask for phone
        await callback.message.edit_text(  # type: ignore[union-attr]
            "📱 Пожалуйста, укажите ваш номер телефона для подтверждения записи.\n\n"
            "Вы можете отправить контакт кнопкой ниже или ввести номер вручную.",
        )
        # Also send a contact-request keyboard
        kb = types.ReplyKeyboardMarkup(
            keyboard=[
                [types.KeyboardButton(text="📱 Отправить контакт", request_contact=True)],
                [types.KeyboardButton(text="❌ Отмена")],
            ],
            resize_keyboard=True,
            one_time_keyboard=True,
        )
        await callback.message.answer("👇", reply_markup=kb)  # type: ignore[union-attr]
        await state.set_state(BookingStates.entering_phone)


@router.message(BookingStates.entering_phone, F.contact)
async def receive_contact(message: types.Message, state: FSMContext) -> None:
    """Handle shared contact."""
    phone = message.contact.phone_number  # type: ignore[union-attr]
    await state.update_data(phone=phone)
    await upsert_client(message.from_user.id, phone=phone)  # type: ignore[union-attr]
    await _continue_after_phone(message, state)


@router.message(BookingStates.entering_phone, F.text)
async def receive_phone_text(message: types.Message, state: FSMContext) -> None:
    """Handle manually typed phone number."""
    text = message.text or ""
    # Basic validation: allow digits, +, spaces, dashes, parens
    clean = text.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
    if not clean.lstrip("+").isdigit() or len(clean) < 7:
        await message.answer("❌ Пожалуйста, введите корректный номер телефона.")
        return

    await state.update_data(phone=text)
    await upsert_client(message.from_user.id, phone=text)  # type: ignore[union-attr]
    await _continue_after_phone(message, state)


# ── Extra booking fields (niche-specific) ─────────────────────────────────────


@router.callback_query(BookingStates.filling_extra, F.data.startswith("extra_choice:"))
async def receive_extra_choice(callback: CallbackQuery, state: FSMContext) -> None:
    value = callback.data.split(":", 1)[1]  # type: ignore[union-attr]
    data = await state.get_data()
    fields = data.get("extra_fields", [])
    index = data.get("extra_index", 0)
    if index >= len(fields):
        await _show_confirmation(callback.message, state)  # type: ignore[arg-type]
        return

    field = fields[index]
    answers = data.get("extra_answers", {})
    answers_pretty = data.get("extra_answers_pretty", {})
    answers[field["id"]] = value
    answers_pretty[field["label"]] = value
    await state.update_data(
        extra_answers=answers,
        extra_answers_pretty=answers_pretty,
        extra_index=index + 1,
    )
    await _ask_current_extra_field(callback.message, state)  # type: ignore[arg-type]


@router.callback_query(BookingStates.filling_extra, F.data == "extra_skip")
async def skip_extra_field(callback: CallbackQuery, state: FSMContext) -> None:
    data = await state.get_data()
    fields = data.get("extra_fields", [])
    index = data.get("extra_index", 0)
    if index >= len(fields):
        await _show_confirmation(callback.message, state)  # type: ignore[arg-type]
        return

    field = fields[index]
    if field.get("required", True):
        await callback.answer("Это поле обязательно.", show_alert=True)
        return

    answers = data.get("extra_answers", {})
    answers_pretty = data.get("extra_answers_pretty", {})
    answers[field["id"]] = ""
    answers_pretty[field["label"]] = "—"
    await state.update_data(
        extra_answers=answers,
        extra_answers_pretty=answers_pretty,
        extra_index=index + 1,
    )
    await _ask_current_extra_field(callback.message, state)  # type: ignore[arg-type]


@router.message(BookingStates.filling_extra, F.text)
async def receive_extra_text(message: types.Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if text == "❌ Отмена":
        await state.clear()
        await message.answer("❌ Запись отменена.")
        return

    data = await state.get_data()
    fields = data.get("extra_fields", [])
    index = data.get("extra_index", 0)
    if index >= len(fields):
        await _show_confirmation(message, state)
        return

    field = fields[index]
    ftype = field.get("type", "text")
    required = field.get("required", True)
    if text == "-" and not required:
        answers = data.get("extra_answers", {})
        answers_pretty = data.get("extra_answers_pretty", {})
        answers[field["id"]] = ""
        answers_pretty[field["label"]] = "—"
        await state.update_data(
            extra_answers=answers,
            extra_answers_pretty=answers_pretty,
            extra_index=index + 1,
        )
        await _ask_current_extra_field(message, state)
        return
    if ftype == "number":
        cleaned = text.replace(" ", "")
        if not cleaned.isdigit():
            await message.answer("❌ Пожалуйста, введите число.")
            return

    answers = data.get("extra_answers", {})
    answers_pretty = data.get("extra_answers_pretty", {})
    answers[field["id"]] = text
    answers_pretty[field["label"]] = text
    await state.update_data(
        extra_answers=answers,
        extra_answers_pretty=answers_pretty,
        extra_index=index + 1,
    )
    await _ask_current_extra_field(message, state)


# ── Step 7: Confirmation ──────────────────────────────────────────────────────


async def _show_confirmation(message: types.Message, state: FSMContext) -> None:
    """Display booking summary and ask for confirmation."""
    data = await state.get_data()

    extra_answers_raw = data.get("extra_answers", {})
    final_price = _apply_price_modifiers(data["service_id"], data["price"], extra_answers_raw)
    await state.update_data(final_price=final_price)

    summary = format_booking_summary(
        service_name=data["service_name"],
        master_name=data["master_name"],
        booking_date=data["booking_date"],
        booking_time=data["booking_time"],
        duration_min=data["duration_min"],
        price=final_price,
    )
    summary += f"\n📱 Телефон: {data['phone']}"
    extra_answers = data.get("extra_answers_pretty", data.get("extra_answers", {}))
    if extra_answers:
        summary += "\n\n🧾 Дополнительно:"
        for key, value in extra_answers.items():
            summary += f"\n• {key}: {value}"
    cfg = get_config()
    if cfg.business.deposit_required and cfg.business.deposit_amount > 0:
        summary += (
            f"\n\n💳 Депозит: {cfg.business.deposit_amount}₽"
            "\n(вносится для подтверждения брони)"
        )

    buttons = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_booking"),
            InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking"),
        ]
    ])

    # Remove contact keyboard
    from bot.handlers.start import main_keyboard
    await message.answer(summary, parse_mode="Markdown", reply_markup=main_keyboard())
    await message.answer("Подтверждаете запись?", reply_markup=buttons)
    await state.set_state(BookingStates.confirming)


@router.callback_query(BookingStates.confirming, F.data == "confirm_booking")
async def confirm_booking(callback: CallbackQuery, state: FSMContext) -> None:
    """Finalize the booking."""
    data = await state.get_data()
    user = callback.from_user

    try:
        notes = None
        if data.get("extra_answers"):
            notes = _build_extra_notes(data["extra_answers"])
        booking_id = await book_appointment(
            telegram_id=user.id,
            service_id=data["service_id"],
            master_id=data["master_id"],
            booking_date=data["booking_date"],
            booking_time=data["booking_time"],
            phone=data.get("phone"),
            first_name=user.first_name,
            notes=notes,
            custom_price=data.get("final_price"),
        )

        await callback.message.edit_text(  # type: ignore[union-attr]
            f"✅ *Запись подтверждена!*\n\n"
            f"Номер записи: #{booking_id}\n"
            f"Мы напомним вам за час до визита.\n\n"
            f"Для отмены или изменения записи напишите нам.",
            parse_mode="Markdown",
        )
        cfg = get_config()
        if cfg.business.deposit_required and cfg.business.deposit_amount > 0:
            await callback.message.answer(  # type: ignore[union-attr]
                f"💳 Для финального подтверждения нужен депозит: *{cfg.business.deposit_amount}₽*",
                parse_mode="Markdown",
            )

        # Notify admin
        from bot.handlers.admin import notify_new_booking
        data["price"] = data.get("final_price", data.get("price"))
        await notify_new_booking(booking_id, data, user)

    except SlotUnavailableError:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "⚠️ Это время уже заняли. Пожалуйста, выберите другой слот.",
        )
    except Exception:
        logger.exception("Failed to create booking")
        await callback.message.edit_text(  # type: ignore[union-attr]
            "❌ Произошла ошибка при создании записи. Пожалуйста, попробуйте ещё раз или позвоните нам.",
        )
    finally:
        await state.clear()


# ── Cancel at any step ─────────────────────────────────────────────────────────


@router.callback_query(F.data == "cancel_booking")
async def cancel_flow(callback: CallbackQuery, state: FSMContext) -> None:
    """Cancel the booking flow at any step."""
    await state.clear()
    await callback.message.edit_text("❌ Запись отменена.")  # type: ignore[union-attr]
    await callback.answer()
