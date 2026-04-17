"""Общие подписи главного меню для Telegram, VK и MAX (тот же текст → та же логика в ИИ)."""

from __future__ import annotations

from typing import Any

# Дефолтные подписи (если не заданы в salon.yaml → branding).
_DEFAULT_ROWS: list[list[str]] = [
    ["📋 Записаться", "💰 Прайс-лист"],
    ["📅 Мои записи", "❓ FAQ"],
    [
        "📍 Адрес и контакты",
        "📞 Связаться с администратором",
    ],
]

# Обратная совместимость: константа как у дефолтного branding.
MAIN_MENU_ROWS: list[list[str]] = _DEFAULT_ROWS


def main_menu_rows() -> list[list[str]]:
    """Актуальные подписи кнопок (white-label из конфига)."""
    try:
        from bot.utils.config_loader import get_config

        b = get_config().branding
        return [
            [b.btn_book, b.btn_prices],
            [b.btn_my_bookings, b.btn_faq],
            [b.btn_contacts, b.btn_human],
        ]
    except RuntimeError:
        # До init_config (импорт vk/max runner) — дефолтные строки.
        return [row[:] for row in _DEFAULT_ROWS]


MAIN_MENU_LABELS: frozenset[str] = frozenset(label for row in _DEFAULT_ROWS for label in row)


def main_menu_labels() -> frozenset[str]:
    """Все подписи меню с учётом white-label (для MAX callback)."""
    return frozenset(label for row in main_menu_rows() for label in row)


def vk_main_keyboard_json() -> str:
    from vkbottle.tools import Keyboard, Text

    kb = Keyboard(one_time=False)
    for row_labels in main_menu_rows():
        kb.row()
        for label in row_labels:
            kb.add(Text(label))
    return kb.get_json()


def max_main_keyboard_markup() -> dict[str, Any]:
    from maxapi.builders import InlineKeyboardBuilder

    kb = InlineKeyboardBuilder()
    for row_labels in main_menu_rows():
        for label in row_labels:
            kb.callback(label, label)
        kb.row()
    return kb.as_markup()
