"""Inline keyboards for AI chat responses.

These keyboards are attached to AI responses when the model asks users
to choose services, times, dates, etc.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from typing import Any

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.utils.config_loader import get_config


class AiServiceCB(CallbackData, prefix="ai_svc"):
    """Service selection from AI response."""
    service_id: str


class AiMasterCB(CallbackData, prefix="ai_mst"):
    """Master selection from AI response."""
    master_id: str
    service_id: str


class AiDateCB(CallbackData, prefix="ai_date"):
    """Date selection from AI response."""
    date_str: str
    master_id: str
    service_id: str


class AiTimeCB(CallbackData, prefix="ai_time"):
    """Time slot selection from AI response."""
    time_str: str
    date_str: str
    master_id: str
    service_id: str


class AiConfirmCB(CallbackData, prefix="ai_confirm"):
    """Booking confirmation from AI response."""
    action: str  # "yes" or "no"


def build_ai_services_keyboard(
    services: Sequence[dict[str, Any]] | None = None,
    category_filter: str | None = None,
) -> InlineKeyboardMarkup:
    """Build inline keyboard for service selection in AI chat."""
    cfg = get_config()
    if services is None:
        services = [
            {"id": s.id, "name": s.name, "price": s.price}
            for s in cfg.services
        ]
    if category_filter:
        services = [s for s in services if s.get("category") == category_filter]

    buttons: list[list[InlineKeyboardButton]] = []
    for svc in services[:8]:  # Limit to 8 options
        text = f"{svc['name']} — {svc.get('price', '?')}₽"
        buttons.append([
            InlineKeyboardButton(
                text=text,
                callback_data=AiServiceCB(service_id=svc["id"]).pack(),
            )
        ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_ai_masters_keyboard(
    masters: Sequence[dict[str, Any]],
    service_id: str,
) -> InlineKeyboardMarkup:
    """Build inline keyboard for master selection in AI chat."""
    buttons: list[list[InlineKeyboardButton]] = []
    for m in masters[:6]:  # Limit to 6 masters
        buttons.append([
            InlineKeyboardButton(
                text=f"👩‍🎨 {m['name']}",
                callback_data=AiMasterCB(master_id=m["id"], service_id=service_id).pack(),
            )
        ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_ai_dates_keyboard(
    dates: Sequence[str],
    master_id: str,
    service_id: str,
) -> InlineKeyboardMarkup:
    """Build inline keyboard for date selection in AI chat."""
    from bot.utils.date_format import format_date as fmt

    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for d in dates[:9]:  # Max 9 dates (3x3)
        try:
            dt = date.fromisoformat(d)
            label = fmt(dt)
        except (ValueError, TypeError):
            label = d
        row.append(
            InlineKeyboardButton(
                text=label,
                callback_data=AiDateCB(
                    date_str=d, master_id=master_id, service_id=service_id
                ).pack(),
            )
        )
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_ai_times_keyboard(
    slots: Sequence[str],
    date_str: str,
    master_id: str,
    service_id: str,
) -> InlineKeyboardMarkup:
    """Build inline keyboard for time slot selection in AI chat."""
    buttons: list[list[InlineKeyboardButton]] = []
    row: list[InlineKeyboardButton] = []
    for slot in slots[:12]:  # Max 12 slots (3x4)
        row.append(
            InlineKeyboardButton(
                text=slot,
                callback_data=AiTimeCB(
                    time_str=slot,
                    date_str=date_str,
                    master_id=master_id,
                    service_id=service_id,
                ).pack(),
            )
        )
        if len(row) == 4:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def build_ai_confirm_keyboard() -> InlineKeyboardMarkup:
    """Build confirmation keyboard for AI booking."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Подтвердить",
                    callback_data=AiConfirmCB(action="yes").pack(),
                ),
                InlineKeyboardButton(
                    text="❌ Отмена",
                    callback_data=AiConfirmCB(action="no").pack(),
                ),
            ]
        ]
    )
