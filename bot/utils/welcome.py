"""Единые тексты приветствия для Telegram (Markdown) и VK/MAX (plain)."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bot.utils.config_loader import SalonConfig


def telegram_welcome_markdown(cfg: "SalonConfig") -> str:
    """Приветствие для Telegram: *жирный* через Markdown."""
    b = cfg.business
    br = cfg.branding
    return (
        f"👋 Добро пожаловать в *{b.name}*!\n\n"
        f"{b.description}\n\n"
        f"{br.welcome_tagline}\n"
        f"• записать вас на удобное время\n"
        f"• показать цены на услуги\n"
        f"• показать ваши записи\n"
        f"• ответить на частые вопросы\n\n"
        f"Просто напишите, что вас интересует, или выберите действие ниже 👇"
    )


def messenger_welcome_plain(cfg: "SalonConfig") -> str:
    """Приветствие для VK и MAX (без разметки)."""
    b = cfg.business
    return (
        f"👋 Добро пожаловать в {b.name}!\n\n"
        f"{b.description}\n\n"
        "Напишите, что нужно (запись, цены, вопрос), или выберите действие ниже 👇"
    )
