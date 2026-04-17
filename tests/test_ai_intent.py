"""Intent keyword detection (no external AI calls)."""

from __future__ import annotations

from unittest.mock import patch

import pytest

from bot.services.ai_chat import _fast_path_smalltalk_reply
from bot.services.ai_intent import (
    Intent,
    _detect_intent_keywords,
    _is_services_list_question,
    detect_intent,
)


def test_detect_intent_keywords_booking():
    assert _detect_intent_keywords("Запиши меня на стрижку") == Intent.BOOKING


def test_detect_intent_keywords_prices():
    assert _detect_intent_keywords("Сколько стоит окрашивание?") == Intent.PRICES


def test_detect_intent_keywords_faq():
    assert _detect_intent_keywords("Какой у вас адрес?") == Intent.FAQ


def test_detect_intent_keywords_cancel():
    # «запись» совпадает с интентом booking раньше — без этого слова
    assert _detect_intent_keywords("Нужно отменить визит") == Intent.CANCEL


def test_detect_intent_keywords_general():
    assert _detect_intent_keywords("Привет") == Intent.GENERAL


def test_fast_path_smalltalk_greeting_instant(init_minimal_config):
    assert _fast_path_smalltalk_reply("Привет!") is not None
    assert _fast_path_smalltalk_reply("спасибо") is not None


def test_fast_path_skips_when_booking_intent():
    assert _fast_path_smalltalk_reply("Запиши на завтра") is None


@pytest.mark.asyncio
async def test_detect_intent_uses_keywords_when_ai_off():
    with patch("bot.services.ai_intent.ai_enabled", return_value=False):
        intent = await detect_intent("хочу записаться на завтра")
        assert intent == Intent.BOOKING


# ── Extended parametric coverage ─────────────────────────────────────────────

@pytest.mark.parametrize(
    "text",
    [
        "хочу записаться",
        "забронировать время",
        "есть свободные слоты?",
        "запись на маникюр",
        "хочу на стрижку",
        "book appointment",
    ],
)
def test_booking_intent_parametric(text: str) -> None:
    assert _detect_intent_keywords(text) == Intent.BOOKING


@pytest.mark.parametrize(
    "text",
    [
        "покажи прайс",
        "какие услуги",
        "список услуг",
        "перечень услуг",
        "тариф на стрижку",
    ],
)
def test_prices_intent_parametric(text: str) -> None:
    assert _detect_intent_keywords(text) == Intent.PRICES


@pytest.mark.parametrize(
    "text",
    ["мои записи", "мои брони"],
)
def test_my_bookings_intent_parametric(text: str) -> None:
    assert _detect_intent_keywords(text) == Intent.MY_BOOKINGS


@pytest.mark.parametrize(
    "text",
    ["хочу отменить", "не приду", "не смогу прийти"],
)
def test_cancel_intent_parametric(text: str) -> None:
    assert _detect_intent_keywords(text) == Intent.CANCEL


@pytest.mark.parametrize(
    "text",
    ["где вы находитесь", "время работы", "как добраться", "есть парковка?", "скидки есть?"],
)
def test_faq_intent_parametric(text: str) -> None:
    assert _detect_intent_keywords(text) == Intent.FAQ


# ── _is_services_list_question ───────────────────────────────────────────────

@pytest.mark.parametrize(
    "text",
    [
        "какие услуги",
        "какие у вас услуги",
        "список услуг",
        "покажи услуги",
        "покажите услуги",
        "все услуги",
        "услуги",
        "услуги?",
        "что можно сделать",
    ],
)
def test_services_list_positive(text: str) -> None:
    assert _is_services_list_question(text) is True


@pytest.mark.parametrize(
    "text",
    ["привет", "хочу записаться", "где вы находитесь"],
)
def test_services_list_negative(text: str) -> None:
    assert _is_services_list_question(text) is False
