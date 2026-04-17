"""Handler for inline button callbacks from AI chat responses.

When AI shows inline buttons (services, times, etc.), users can tap them
instead of typing. This handler processes those selections.
"""

from __future__ import annotations

import logging

from aiogram import Router, types, F
from aiogram.fsm.context import FSMContext

from bot.keyboards.ai_inline import (
    AiServiceCB,
    AiMasterCB,
    AiDateCB,
    AiTimeCB,
    AiConfirmCB,
    build_ai_masters_keyboard,
    build_ai_dates_keyboard,
    build_ai_times_keyboard,
    build_ai_confirm_keyboard,
)
from bot.services.ai_chat import chat, _get_history
from bot.services.booking_service import book_appointment
from bot.services.schedule_service import get_available_dates, get_available_slots
from bot.utils.config_loader import get_config
from bot.utils.date_format import format_date as fmt_date

logger = logging.getLogger(__name__)
router = Router()


@router.callback_query(AiServiceCB.filter())
async def handle_ai_service_selection(
    callback: types.CallbackQuery,
    callback_data: AiServiceCB,
    state: FSMContext,
) -> None:
    """User selected a service from AI keyboard."""
    await callback.answer()
    if callback.from_user is None or callback.message is None:
        return

    user_id = callback.from_user.id
    service_id = callback_data.service_id
    cfg = get_config()
    service = cfg.get_service_by_id(service_id)

    if not service:
        await callback.message.answer("Услуга не найдена.")
        return

    # Store selection in FSM for the AI to pick up
    await state.update_data(ai_selected_service=service_id)

    # Get masters for this service
    masters = cfg.get_masters_for_service(service_id)
    if not masters:
        await callback.message.answer(f"К сожалению, нет специалистов для услуги «{service.name}».")
        return

    master_data = [{"id": m.id, "name": m.name} for m in masters]

    if len(masters) == 1:
        # Single master — auto-select and show dates
        master = masters[0]
        await state.update_data(ai_selected_master=master.id)
        dates = get_available_dates(master.id, days_ahead=14)
        if not dates:
            await callback.message.answer(f"Нет доступных дат у {master.name} в ближайшие 2 недели.")
            return

        keyboard = build_ai_dates_keyboard(
            [d.isoformat() for d in dates],
            master.id,
            service_id,
        )
        await callback.message.answer(
            f"Услуга: *{service.name}* ({service.price}₽)\n"
            f"Специалист: *{master.name}*\n\n"
            f"Выберите дату:",
            reply_markup=keyboard,
            parse_mode="Markdown",
        )
    else:
        # Multiple masters — let user choose
        keyboard = build_ai_masters_keyboard(master_data, service_id)
        await callback.message.answer(
            f"Услуга: *{service.name}* ({service.price}₽)\n\n"
            f"Выберите специалиста:",
            reply_markup=keyboard,
            parse_mode="Markdown",
        )


@router.callback_query(AiMasterCB.filter())
async def handle_ai_master_selection(
    callback: types.CallbackQuery,
    callback_data: AiMasterCB,
    state: FSMContext,
) -> None:
    """User selected a master from AI keyboard."""
    await callback.answer()
    if callback.from_user is None or callback.message is None:
        return

    master_id = callback_data.master_id
    service_id = callback_data.service_id

    cfg = get_config()
    master = cfg.get_master_by_id(master_id)
    service = cfg.get_service_by_id(service_id)

    if not master or not service:
        await callback.message.answer("Ошибка: специалист или услуга не найдены.")
        return

    await state.update_data(ai_selected_master=master_id, ai_selected_service=service_id)

    dates = get_available_dates(master_id, days_ahead=14)
    if not dates:
        await callback.message.answer(f"Нет доступных дат у {master.name} в ближайшие 2 недели.")
        return

    keyboard = build_ai_dates_keyboard(
        [d.isoformat() for d in dates],
        master_id,
        service_id,
    )
    await callback.message.answer(
        f"Услуга: *{service.name}* ({service.price}₽)\n"
        f"Специалист: *{master.name}*\n\n"
        f"Выберите дату:",
        reply_markup=keyboard,
        parse_mode="Markdown",
    )


@router.callback_query(AiDateCB.filter())
async def handle_ai_date_selection(
    callback: types.CallbackQuery,
    callback_data: AiDateCB,
    state: FSMContext,
) -> None:
    """User selected a date from AI keyboard."""
    await callback.answer()
    if callback.from_user is None or callback.message is None:
        return

    from datetime import date as dt_date

    date_str = callback_data.date_str
    master_id = callback_data.master_id
    service_id = callback_data.service_id

    cfg = get_config()
    master = cfg.get_master_by_id(master_id)
    service = cfg.get_service_by_id(service_id)

    if not master or not service:
        await callback.message.answer("Ошибка: данные не найдены.")
        return

    await state.update_data(
        ai_selected_date=date_str,
        ai_selected_master=master_id,
        ai_selected_service=service_id,
    )

    target_date = dt_date.fromisoformat(date_str)
    slots = await get_available_slots(master_id, target_date, service.duration_min)

    if not slots:
        await callback.message.answer(
            f"К сожалению, на {fmt_date(target_date)} нет свободного времени. "
            "Выберите другую дату."
        )
        return

    keyboard = build_ai_times_keyboard(slots, date_str, master_id, service_id)
    await callback.message.answer(
        f"Услуга: *{service.name}*\n"
        f"Специалист: *{master.name}*\n"
        f"Дата: *{fmt_date(target_date)}*\n\n"
        f"Выберите время:",
        reply_markup=keyboard,
        parse_mode="Markdown",
    )


@router.callback_query(AiTimeCB.filter())
async def handle_ai_time_selection(
    callback: types.CallbackQuery,
    callback_data: AiTimeCB,
    state: FSMContext,
) -> None:
    """User selected a time slot — show confirmation."""
    await callback.answer()
    if callback.from_user is None or callback.message is None:
        return

    from datetime import date as dt_date

    time_str = callback_data.time_str
    date_str = callback_data.date_str
    master_id = callback_data.master_id
    service_id = callback_data.service_id

    cfg = get_config()
    master = cfg.get_master_by_id(master_id)
    service = cfg.get_service_by_id(service_id)

    if not master or not service:
        await callback.message.answer("Ошибка: данные не найдены.")
        return

    # Store all selections for confirmation
    await state.update_data(
        ai_pending_booking={
            "service_id": service_id,
            "master_id": master_id,
            "date": date_str,
            "time": time_str,
        }
    )

    target_date = dt_date.fromisoformat(date_str)
    keyboard = build_ai_confirm_keyboard()

    await callback.message.answer(
        f"📋 *Подтвердите запись:*\n\n"
        f"Услуга: *{service.name}* ({service.price}₽)\n"
        f"Специалист: *{master.name}*\n"
        f"Дата: *{fmt_date(target_date)}*\n"
        f"Время: *{time_str}*\n"
        f"Длительность: {service.duration_min} мин\n\n"
        f"Всё верно?",
        reply_markup=keyboard,
        parse_mode="Markdown",
    )


@router.callback_query(AiConfirmCB.filter())
async def handle_ai_confirm(
    callback: types.CallbackQuery,
    callback_data: AiConfirmCB,
    state: FSMContext,
) -> None:
    """User confirmed or cancelled the booking from AI flow."""
    await callback.answer()
    if callback.from_user is None or callback.message is None:
        return

    user_id = callback.from_user.id
    action = callback_data.action
    data = await state.get_data()
    pending = data.get("ai_pending_booking")

    if action == "no" or not pending:
        await state.update_data(ai_pending_booking=None)
        await callback.message.answer(
            "Запись отменена. Напишите, если хотите записаться на другое время."
        )
        return

    # Create booking
    try:
        booking_id = await book_appointment(
            telegram_id=user_id,
            service_id=pending["service_id"],
            master_id=pending["master_id"],
            booking_date=pending["date"],
            booking_time=pending["time"],
            phone=None,  # Will be fetched from DB or asked later
            first_name=callback.from_user.first_name,
        )
    except Exception as e:
        logger.exception("Failed to create booking from AI flow")
        await callback.message.answer(
            "Не удалось создать запись. Попробуйте ещё раз или используйте кнопку «Записаться» в меню."
        )
        return

    await state.update_data(ai_pending_booking=None)

    cfg = get_config()
    service = cfg.get_service_by_id(pending["service_id"])
    master = cfg.get_master_by_id(pending["master_id"])

    from datetime import date as dt_date
    target_date = dt_date.fromisoformat(pending["date"])

    await callback.message.answer(
        f"✅ *Запись подтверждена!*\n\n"
        f"Услуга: *{service.name if service else pending['service_id']}*\n"
        f"Специалист: *{master.name if master else pending['master_id']}*\n"
        f"Дата: *{fmt_date(target_date)}*\n"
        f"Время: *{pending['time']}*\n\n"
        f"Номер записи: #{booking_id}\n\n"
        f"📍 Ждём вас по адресу: {cfg.business.address}\n"
        f"📞 Телефон: {cfg.business.phone}",
        parse_mode="Markdown",
    )
