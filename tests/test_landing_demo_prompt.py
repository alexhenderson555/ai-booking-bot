"""Промпт демо-чата лендинга подключает markdown KB."""

from __future__ import annotations

from pathlib import Path

from bot.services import landing_demo_chat as ldc


def test_build_demo_system_prompt_loads_kb_file():
    kb = Path("docs/knowledge_bases/LANDING_B2B_DEMO.md")
    assert kb.is_file(), "KB file must exist for landing demo"
    text = ldc.build_demo_system_prompt()
    assert "База знаний" in text
    assert "B2B" in text or "покупател" in text
    assert "LANDING_B2B_DEMO" not in text  # заголовок файла не обязателен целиком
    assert "запИИсь" in text or "продукт" in text


def test_apply_landing_reply_postprocess_inserts_telegram_markdown():
    raw = "Также доступен контакт **Telegram** на странице для личных сообщений."
    out = ldc.apply_landing_reply_postprocess(raw, "https://t.me/alexhenderson")
    assert "[Telegram](https://t.me/alexhenderson)" in out
    assert "**Telegram**" not in out


def test_apply_landing_reply_postprocess_skips_when_already_linked():
    raw = "Напишите [Telegram](https://t.me/alexhenderson) или на почту."
    assert ldc.apply_landing_reply_postprocess(raw, "https://t.me/other") == raw


def test_apply_landing_reply_postprocess_skips_when_bare_tme():
    raw = "Ссылка https://t.me/alexhenderson в тексте."
    assert ldc.apply_landing_reply_postprocess(raw, "https://t.me/alexhenderson") == raw
