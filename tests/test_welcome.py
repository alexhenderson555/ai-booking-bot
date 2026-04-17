"""Unified welcome copy for Telegram vs VK/MAX."""

from __future__ import annotations

from unittest.mock import MagicMock

from bot.utils.welcome import messenger_welcome_plain, telegram_welcome_markdown


def _mock_cfg(name: str = "Test", desc: str = "Описание") -> MagicMock:
    cfg = MagicMock()
    cfg.business.name = name
    cfg.business.description = desc
    cfg.branding.welcome_tagline = "Я — ваш виртуальный администратор. Могу:"
    return cfg


def test_telegram_welcome_has_markdown_name():
    text = telegram_welcome_markdown(_mock_cfg())
    assert "*Test*" in text
    assert "виртуальный администратор" in text


def test_messenger_welcome_plain_no_asterisks():
    text = messenger_welcome_plain(_mock_cfg())
    assert "Test" in text
    assert "*" not in text
    assert "Описание" in text


def test_messenger_and_telegram_share_description():
    cfg = _mock_cfg("X", "Same desc")
    assert "Same desc" in telegram_welcome_markdown(cfg)
    assert "Same desc" in messenger_welcome_plain(cfg)
