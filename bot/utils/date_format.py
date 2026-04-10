"""Shared date formatting helpers for Telegram messages."""

from __future__ import annotations

from datetime import date

DAY_NAMES = {
    0: "Пн", 1: "Вт", 2: "Ср", 3: "Чт", 4: "Пт", 5: "Сб", 6: "Вс",
}
MONTH_NAMES = {
    1: "янв", 2: "фев", 3: "мар", 4: "апр", 5: "мая", 6: "июн",
    7: "июл", 8: "авг", 9: "сен", 10: "окт", 11: "ноя", 12: "дек",
}


def format_date(d: date) -> str:
    """Format date as 'Пн, 21 мар'."""
    dow = DAY_NAMES[d.weekday()]
    month = MONTH_NAMES[d.month]
    return f"{dow}, {d.day} {month}"
