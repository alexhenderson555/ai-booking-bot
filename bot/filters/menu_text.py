"""Фильтры для кнопок главного меню (white-label: тексты из salon.yaml → branding)."""

from __future__ import annotations

from aiogram.filters import BaseFilter
from aiogram.types import Message

from bot.utils.config_loader import get_config


class MenuTextEquals(BaseFilter):
    """Сообщение равно полю branding: btn_book, btn_prices, btn_my_bookings, btn_faq, btn_contacts."""

    def __init__(self, branding_attr: str) -> None:
        self.branding_attr = branding_attr

    async def __call__(self, message: Message) -> bool:
        text = (message.text or "").strip()
        if not text:
            return False
        branding = get_config().branding
        expected = getattr(branding, self.branding_attr, None)
        if expected is None:
            return False
        return text == expected
