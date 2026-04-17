"""Booking flow — multi-step conversation using FSM (Finite State Machine).

Flow: Choose category → service → specialist → date → time → phone → confirm.
"""

from __future__ import annotations

import json
import logging
from datetime import date

from aiogram import F, Router, types
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)

from bot.filters.menu_text import MenuTextEquals
from bot.keyboards.booking import (
    CategoryCB,
    DateCB,
    LocationCB,
    MasterCB,
    ServiceCB,
    TimeCB,
    _ANY_MASTER_ID,
    build_booking_confirmation_keyboard,
    build_category_keyboard,
    build_date_keyboard,
    build_date_prompt_text,
    build_location_keyboard,
    build_master_keyboard,
    build_master_prompt_text,
    build_service_keyboard,
    build_service_prompt_text,
    build_time_keyboard,
    build_time_prompt_text,
)
from bot.models.database import upsert_client, get_client_phone
from bot.utils.date_format import format_date as _format_date
from bot.services.booking_service import (
    SlotUnavailableError,
    book_appointment,
    format_booking_summary,
)
from bot.services.schedule_service import get_available_dates, get_available_slots
from bot.utils.config_loader import get_config
from bot.utils.telegram_format import escape_markdown_v1 as md

logger = logging.getLogger(__name__)
router = Router()

# ── FSM States ─────────────────────────────────────────────────────────────────


class BookingStates(StatesGroup):
    choosing_location = State()
    choosing_category = State()
    choosing_service = State()
    choosing_master = State()
    choosing_date = State()
    choosing_time = State()
    entering_phone = State()
    entering_display_name = State()
    filling_extra = State()
    confirming = State()


# ── Helpers ────────────────────────────────────────────────────────────────────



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


_DISPLAY_NAME_FIELD_IDS = frozenset({"client_name", "display_name"})


def _booking_form_has_display_name_field(cfg) -> bool:
    return any((f.id or "").strip() in _DISPLAY_NAME_FIELD_IDS for f in cfg.booking_form)


async def _after_phone_step(message: types.Message, state: FSMContext) -> None:
    """После телефона: при необходимости спросить имя, затем доп. поля или подтверждение."""
    cfg = get_config()
    if _booking_form_has_display_name_field(cfg):
        await _continue_after_phone(message, state)
        return
    if not cfg.business.booking_ask_display_name:
        await _continue_after_phone(message, state)
        return
    user = message.from_user
    fn = (user.first_name or "").strip() if user else ""
    if cfg.business.booking_use_messenger_profile_name and fn:
        await state.update_data(display_name=fn)
        if user:
            await upsert_client(user.id, first_name=fn)
        await _continue_after_phone(message, state)
        return
    await message.answer("Как к вам обращаться? Укажите имя.")
    await state.set_state(BookingStates.entering_display_name)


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


# ── Step 1: Start booking → (optional) location → category ─────────────────


async def _prompt_choose_category(message: types.Message, state: FSMContext) -> None:
    cfg = get_config()
    await message.answer(
        "Выберите категорию услуг:",
        reply_markup=build_category_keyboard(cfg.get_categories()),
    )
    await state.set_state(BookingStates.choosing_category)


@router.message(MenuTextEquals("btn_book"))
async def start_booking(message: types.Message, state: FSMContext) -> None:
    """Entry point for booking flow."""
    cfg = get_config()
    if cfg.has_multiple_locations():
        await message.answer(
            "📍 Выберите точку:",
            reply_markup=build_location_keyboard(cfg.locations),
        )
        await state.set_state(BookingStates.choosing_location)
        return

    lid = cfg.locations[0].id if len(cfg.locations) == 1 else ""
    await state.update_data(location_id=lid)
    await _prompt_choose_category(message, state)


@router.callback_query(BookingStates.choosing_location, LocationCB.filter())
async def choose_booking_location(callback: CallbackQuery, callback_data: LocationCB, state: FSMContext) -> None:
    loc_id = callback_data.location_id
    cfg = get_config()
    if not cfg.get_location_by_id(loc_id):
        await callback.answer("Точка не найдена", show_alert=True)
        return
    await state.update_data(location_id=loc_id)
    await callback.answer()
    await _prompt_choose_category(callback.message, state)  # type: ignore[arg-type]


# ── Step 2: Choose service within category ─────────────────────────────────────


@router.callback_query(BookingStates.choosing_category, CategoryCB.filter())
async def choose_category(callback: CallbackQuery, callback_data: CategoryCB, state: FSMContext) -> None:
    category = callback_data.category
    cfg = get_config()
    services = cfg.get_services_by_category(category)

    await state.update_data(category=category)

    await callback.message.edit_text(  # type: ignore[union-attr]
        build_service_prompt_text(category),
        reply_markup=build_service_keyboard(services),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_service)


@router.callback_query(BookingStates.choosing_service, F.data == "back_to_categories")
async def back_to_categories(callback: CallbackQuery, state: FSMContext) -> None:
    """Go back to category selection."""
    cfg = get_config()
    await callback.message.edit_text(  # type: ignore[union-attr]
        "Выберите категорию услуг:",
        reply_markup=build_category_keyboard(cfg.get_categories()),
    )
    await state.set_state(BookingStates.choosing_category)


# ── Step 3: Choose master ──────────────────────────────────────────────────────


@router.callback_query(BookingStates.choosing_service, ServiceCB.filter())
async def choose_service(callback: CallbackQuery, callback_data: ServiceCB, state: FSMContext) -> None:
    service_id = callback_data.service_id
    cfg = get_config()
    service = cfg.get_service_by_id(service_id)
    if not service:
        await callback.answer("Услуга не найдена", show_alert=True)
        return

    await state.update_data(service_id=service_id, service_name=service.name,
                            duration_min=service.duration_min, price=service.price)

    data = await state.get_data()
    staff = cfg.get_masters_for_service_at_location(service_id, data.get("location_id"))
    staff_label_single = cfg.business.staff_label.lower()
    if not staff:
        await callback.message.edit_text(  # type: ignore[union-attr]
            "К сожалению, для этой услуги нет доступных специалистов.",
        )
        await state.clear()
        return

    category = data["category"]
    await callback.message.edit_text(  # type: ignore[union-attr]
        build_master_prompt_text(service.name, service.price, staff_label_single),
        reply_markup=build_master_keyboard(staff, back_category=category),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_master)


# ── Step 4: Choose date ───────────────────────────────────────────────────────


@router.callback_query(BookingStates.choosing_master, MasterCB.filter())
async def choose_master(callback: CallbackQuery, callback_data: MasterCB, state: FSMContext) -> None:
    master_id = callback_data.master_id
    cfg = get_config()
    staff_label_single = cfg.business.staff_label.capitalize()

    # "Any available master" — aggregate dates from all eligible masters
    if master_id == _ANY_MASTER_ID:
        data = await state.get_data()
        masters = cfg.get_masters_for_service_at_location(
            data["service_id"], data.get("location_id"),
        )
        if not masters:
            await callback.answer("Нет доступных специалистов", show_alert=True)
            return

        all_dates: set[date] = set()
        for m in masters:
            all_dates.update(
                get_available_dates(m.id, days_ahead=cfg.business.booking_days_ahead),
            )
        sorted_dates = sorted(all_dates)
        if not sorted_dates:
            await callback.message.edit_text(  # type: ignore[union-attr]
                f"Нет свободных дней в ближайшие {cfg.business.booking_days_ahead} дней 😔",
            )
            await state.clear()
            return

        await state.update_data(
            master_id=_ANY_MASTER_ID,
            master_name="Любой свободный",
            any_master_ids=[m.id for m in masters],
        )
        await callback.message.edit_text(  # type: ignore[union-attr]
            build_date_prompt_text("Любой свободный", staff_label_single),
            reply_markup=build_date_keyboard(sorted_dates),
            parse_mode="Markdown",
        )
        await state.set_state(BookingStates.choosing_date)
        return

    master = cfg.get_master_by_id(master_id)
    if not master:
        await callback.answer(f"{staff_label_single} не найден", show_alert=True)
        return

    await state.update_data(master_id=master_id, master_name=master.name, any_master_ids=[])

    dates = get_available_dates(master_id, days_ahead=cfg.business.booking_days_ahead)
    if not dates:
        await callback.message.edit_text(  # type: ignore[union-attr]
            f"У специалиста {master.name} нет свободных дней в ближайшие {cfg.business.booking_days_ahead} дней 😔",
        )
        await state.clear()
        return

    await callback.message.edit_text(  # type: ignore[union-attr]
        build_date_prompt_text(master.name, staff_label_single),
        reply_markup=build_date_keyboard(dates),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_date)


@router.callback_query(BookingStates.choosing_date, F.data == "back_to_masters")
async def back_to_masters(callback: CallbackQuery, state: FSMContext) -> None:
    """Go back to master selection."""
    data = await state.get_data()
    cfg = get_config()
    masters = cfg.get_masters_for_service_at_location(data["service_id"], data.get("location_id"))
    staff_label_single = cfg.business.staff_label.lower()

    await callback.message.edit_text(  # type: ignore[union-attr]
        build_master_prompt_text(data["service_name"], data["price"], staff_label_single),
        reply_markup=build_master_keyboard(masters, back_category=data["category"]),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_master)


# ── Step 5: Choose time ───────────────────────────────────────────────────────


@router.callback_query(BookingStates.choosing_date, DateCB.filter())
async def choose_date(callback: CallbackQuery, callback_data: DateCB, state: FSMContext) -> None:
    date_str = callback_data.date_str
    data = await state.get_data()
    target_date = date.fromisoformat(date_str)

    await state.update_data(booking_date=date_str)

    any_master_ids = data.get("any_master_ids") or []

    if any_master_ids:
        # Aggregate slots across all eligible masters
        slot_to_masters: dict[str, list[str]] = {}
        for mid in any_master_ids:
            master_slots = await get_available_slots(
                mid, target_date, data["duration_min"], service_id=data["service_id"],
            )
            for s in master_slots:
                slot_to_masters.setdefault(s, []).append(mid)
        slots = sorted(slot_to_masters.keys())
        if not slots:
            await callback.answer("Нет свободного времени на эту дату 😔", show_alert=True)
            return
        # Store the mapping so we can resolve at time-pick
        await state.update_data(slot_to_masters=slot_to_masters)
    else:
        slots = await get_available_slots(
            data["master_id"],
            target_date,
            data["duration_min"],
            service_id=data["service_id"],
        )
        if not slots:
            await callback.answer("Нет свободного времени на эту дату 😔", show_alert=True)
            return

    await callback.message.edit_text(  # type: ignore[union-attr]
        build_time_prompt_text(
            data["master_name"],
            target_date,
            get_config().business.staff_label.capitalize(),
        ),
        reply_markup=build_time_keyboard(slots),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_time)


@router.callback_query(BookingStates.choosing_time, F.data == "back_to_dates")
async def back_to_dates(callback: CallbackQuery, state: FSMContext) -> None:
    """Go back to date selection."""
    data = await state.get_data()
    any_master_ids = data.get("any_master_ids") or []
    cfg = get_config()

    if any_master_ids:
        all_dates: set[date] = set()
        for mid in any_master_ids:
            all_dates.update(get_available_dates(mid, days_ahead=cfg.business.booking_days_ahead))
        dates = sorted(all_dates)
    else:
        dates = get_available_dates(data["master_id"], days_ahead=cfg.business.booking_days_ahead)

    await callback.message.edit_text(  # type: ignore[union-attr]
        build_date_prompt_text(data["master_name"], cfg.business.staff_label.capitalize()),
        reply_markup=build_date_keyboard(dates),
        parse_mode="Markdown",
    )
    await state.set_state(BookingStates.choosing_date)


# ── Step 6: Phone number ──────────────────────────────────────────────────────


@router.callback_query(BookingStates.choosing_time, TimeCB.filter())
async def choose_time(callback: CallbackQuery, callback_data: TimeCB, state: FSMContext) -> None:
    time_str = callback_data.time_str
    data = await state.get_data()
    target_date = date.fromisoformat(data["booking_date"])
    any_master_ids = data.get("any_master_ids") or []

    if any_master_ids:
        # Resolve "any master" to a specific master who has this slot free
        slot_to_masters: dict[str, list[str]] = data.get("slot_to_masters") or {}
        candidates = slot_to_masters.get(time_str, [])
        if not candidates:
            await callback.answer("Это время уже занято, выберите другой слот.", show_alert=True)
            return
        # Re-verify at least one candidate still has the slot
        resolved_master_id: str | None = None
        cfg = get_config()
        for mid in candidates:
            live_slots = await get_available_slots(
                mid, target_date, data["duration_min"], service_id=data["service_id"],
            )
            if time_str in live_slots:
                resolved_master_id = mid
                break
        if not resolved_master_id:
            await callback.answer("Это время уже занято, выберите другой слот.", show_alert=True)
            return
        master = cfg.get_master_by_id(resolved_master_id)
        await state.update_data(
            master_id=resolved_master_id,
            master_name=master.name if master else resolved_master_id,
        )
    else:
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
        await _after_phone_step(callback.message, state)  # type: ignore[arg-type]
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
    await _after_phone_step(message, state)


@router.message(BookingStates.entering_phone, F.text)
async def receive_phone_text(message: types.Message, state: FSMContext) -> None:
    """Handle manually typed phone number."""
    text = message.text or ""
    if text.strip() == "❌ Отмена":
        await state.clear()
        from bot.handlers.start import main_keyboard

        await message.answer("❌ Запись отменена.", reply_markup=main_keyboard())
        return
    # Basic validation: allow digits, +, spaces, dashes, parens
    clean = text.replace(" ", "").replace("-", "").replace("(", "").replace(")", "")
    if not clean.lstrip("+").isdigit() or len(clean) < 7:
        await message.answer("❌ Пожалуйста, введите корректный номер телефона.")
        return

    await state.update_data(phone=text)
    await upsert_client(message.from_user.id, phone=text)  # type: ignore[union-attr]
    await _after_phone_step(message, state)


@router.message(BookingStates.entering_display_name, F.text)
async def receive_display_name(message: types.Message, state: FSMContext) -> None:
    text = (message.text or "").strip()
    if text == "❌ Отмена":
        await state.clear()
        from bot.handlers.start import main_keyboard

        await message.answer("❌ Запись отменена.", reply_markup=main_keyboard())
        return
    if len(text) < 2:
        await message.answer("Введите имя (хотя бы 2 символа).")
        return
    await state.update_data(display_name=text)
    if message.from_user:
        await upsert_client(message.from_user.id, first_name=text)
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
    dn = (data.get("display_name") or "").strip()
    if dn:
        summary += f"\n👤 Имя: {md(dn)}"
    summary += f"\n📱 Телефон: {md(str(data['phone']))}"
    extra_answers = data.get("extra_answers_pretty", data.get("extra_answers", {}))
    if extra_answers:
        summary += "\n\n🧾 Дополнительно:"
        for key, value in extra_answers.items():
            summary += f"\n• {md(str(key))}: {md(str(value))}"
    cfg = get_config()
    lid = (data.get("location_id") or "").strip()
    if lid:
        loc = cfg.get_location_by_id(lid)
        if loc:
            summary += f"\n📍 Точка: {md(loc.name)}"
    if cfg.business.deposit_required and cfg.business.deposit_amount > 0:
        summary += (
            f"\n\n💳 Депозит: {cfg.business.deposit_amount}₽"
            "\n(вносится для подтверждения брони)"
        )

    # Remove contact keyboard
    from bot.handlers.start import main_keyboard
    await message.answer(summary, parse_mode="Markdown", reply_markup=main_keyboard())
    await message.answer("Подтверждаете запись?", reply_markup=build_booking_confirmation_keyboard())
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
            first_name=(data.get("display_name") or user.first_name or None),
            notes=notes,
            custom_price=data.get("final_price"),
            location_id=str(data.get("location_id") or ""),
        )

        await callback.message.edit_text(  # type: ignore[union-attr]
            f"✅ *Запись подтверждена!*\n\n"
            f"Номер записи: #{booking_id}\n"
            f"Мы напомним вам за час до визита.\n\n"
            f"Для отмены или изменения записи напишите нам.",
            parse_mode="Markdown",
        )
        cfg = get_config()
        from bot.services.payment_service import create_yookassa_payment_url, yookassa_configured

        if (
            cfg.business.deposit_required
            and cfg.business.deposit_amount > 0
            and yookassa_configured()
        ):
            desc = f"Депозит по записи #{booking_id} — {cfg.business.name}"
            pay = await create_yookassa_payment_url(
                booking_id, cfg.business.deposit_amount, desc
            )
            if pay:
                _, pay_url = pay
                await callback.message.answer(  # type: ignore[union-attr]
                    "💳 *Депозит:* оплатите по кнопке ниже — статус подтвердится автоматически.",
                    parse_mode="Markdown",
                    reply_markup=InlineKeyboardMarkup(
                        inline_keyboard=[
                            [InlineKeyboardButton(text="💳 Перейти к оплате", url=pay_url)]
                        ]
                    ),
                )
            else:
                await callback.message.answer(  # type: ignore[union-attr]
                    f"💳 Депозит *{cfg.business.deposit_amount}₽* — ссылка на оплату временно недоступна, "
                    f"администратор свяжется с вами.",
                    parse_mode="Markdown",
                )
        elif cfg.business.deposit_required and cfg.business.deposit_amount > 0:
            await callback.message.answer(  # type: ignore[union-attr]
                f"💳 Для финального подтверждения нужен депозит: *{cfg.business.deposit_amount}₽* "
                f"(реквизиты у администратора).",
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
