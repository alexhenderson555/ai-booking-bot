"""Tests for Telegram Markdown escaping."""

from __future__ import annotations

from bot.utils.telegram_format import escape_markdown_v1


def test_escape_markdown_v1_empty() -> None:
    assert escape_markdown_v1("") == ""


def test_escape_markdown_v1_special_chars() -> None:
    assert escape_markdown_v1("a_b") == r"a\_b"
    assert escape_markdown_v1("x*y") == r"x\*y"
    assert escape_markdown_v1(r"a\b") == r"a\\b"
