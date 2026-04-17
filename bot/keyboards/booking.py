from __future__ import annotations

from collections.abc import Sequence
from datetime import date

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.utils.date_format import format_date as _format_date
from bot.utils.telegram_format import escape_markdown_v1 as md


class LocationCB(CallbackData, prefix="loc"):
    location_id: str


class CategoryCB(CallbackData, prefix="cat"):
    category: str


class ServiceCB(CallbackData, prefix="svc"):
    service_id: str


class MasterCB(CallbackData, prefix="mst"):
    master_id: str


class DateCB(CallbackData, prefix="date"):
    date_str: str


class TimeCB(CallbackData, prefix="time"):
    time_str: str


class BookingActionCB(CallbackData, prefix="bk_act"):
    action: str
    booking_id: int


class RescheduleDateCB(CallbackData, prefix="resch_date"):
    date_str: str


class RescheduleTimeCB(CallbackData, prefix="resch_time"):
    time_str: str


def build_location_keyboard(locations: Sequence[object]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            *[
                [
                    InlineKeyboardButton(
                        text=loc.name,
                        callback_data=LocationCB(location_id=loc.id).pack(),
                    )
                ]
                for loc in locations
            ],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking")],
        ]
    )


def build_category_keyboard(categories: Sequence[str]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            *[
                [
                    InlineKeyboardButton(
                        text=category,
                        callback_data=CategoryCB(category=category).pack(),
                    )
                ]
                for category in categories
            ],
            [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking")],
        ]
    )


def build_service_keyboard(services: Sequence[object]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            *[
                [
                    InlineKeyboardButton(
                        text=f"{service.name} — {service.price}₽ ({service.duration_min} мин)",
                        callback_data=ServiceCB(service_id=service.id).pack(),
                    )
                ]
                for service in services
            ],
            [InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_categories")],
        ]
    )


_ANY_MASTER_ID = "_any"


def build_master_keyboard(
    masters: Sequence[object],
    *,
    back_category: str,
) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    if len(masters) > 1:
        buttons.append([
            InlineKeyboardButton(
                text="🎲 Любой свободный",
                callback_data=MasterCB(master_id=_ANY_MASTER_ID).pack(),
            )
        ])
    for master in masters:
        buttons.append([
            InlineKeyboardButton(
                text=f"👩‍🎨 {master.name}",
                callback_data=MasterCB(master_id=master.id).pack(),
            )
        ])
    buttons.append([
        InlineKeyboardButton(
            text="⬅️ Назад",
            callback_data=CategoryCB(category=back_category).pack(),
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_date_keyboard(dates: Sequence[date]) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for current_date in dates:
        row.append(
            InlineKeyboardButton(
                text=_format_date(current_date),
                callback_data=DateCB(date_str=current_date.isoformat()).pack(),
            )
        )
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_masters")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_time_keyboard(slots: Sequence[str]) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for slot in slots:
        row.append(
            InlineKeyboardButton(
                text=slot,
                callback_data=TimeCB(time_str=slot).pack(),
            )
        )
        if len(row) == 4:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="back_to_dates")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_booking_confirmation_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_booking"),
                InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_booking"),
            ]
        ]
    )


def build_booking_actions_keyboard(booking_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="🗓 Перенести",
                    callback_data=BookingActionCB(action="resch", booking_id=booking_id).pack(),
                ),
                InlineKeyboardButton(
                    text="❌ Отменить",
                    callback_data=BookingActionCB(action="cancel", booking_id=booking_id).pack(),
                ),
            ]
        ]
    )


def build_booking_reminder_actions_keyboard(booking_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Я приду",
                    callback_data=BookingActionCB(action="confirm", booking_id=booking_id).pack(),
                ),
                InlineKeyboardButton(
                    text="❌ Отменить",
                    callback_data=BookingActionCB(action="cancel", booking_id=booking_id).pack(),
                ),
            ]
        ]
    )


def build_reschedule_date_keyboard(dates: Sequence[date]) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for current_date in dates:
        row.append(
            InlineKeyboardButton(
                text=_format_date(current_date),
                callback_data=RescheduleDateCB(date_str=current_date.isoformat()).pack(),
            )
        )
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="resch_cancel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_reschedule_time_keyboard(slots: Sequence[str]) -> InlineKeyboardMarkup:
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for slot in slots:
        row.append(
            InlineKeyboardButton(
                text=slot,
                callback_data=RescheduleTimeCB(time_str=slot).pack(),
            )
        )
        if len(row) == 4:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="⬅️ Назад", callback_data="resch_back_dates")])
    buttons.append([InlineKeyboardButton(text="❌ Отмена", callback_data="resch_cancel")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_service_prompt_text(category: str) -> str:
    return f"📌 *{md(category)}*\n\nВыберите услугу:"


def build_master_prompt_text(service_name: str, price: int, staff_label_single: str) -> str:
    return f"Услуга: *{md(service_name)}* ({price}₽)\n\nВыберите {staff_label_single}:"


def build_date_prompt_text(master_name: str, staff_label_single: str) -> str:
    return f"{staff_label_single}: *{md(master_name)}*\n\nВыберите дату:"


def build_time_prompt_text(master_name: str, target_date: date, staff_label_single: str) -> str:
    return (
        f"{staff_label_single}: *{md(master_name)}*\n"
        f"Дата: *{md(_format_date(target_date))}*\n\n"
        f"Выберите время:"
    )
