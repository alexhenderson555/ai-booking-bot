from __future__ import annotations

import json
import logging
import re
from enum import Enum

from bot.services.ai_prompts import _INTENT_PROMPT
from bot.settings import settings

logger = logging.getLogger(__name__)


class Intent(str, Enum):
    BOOKING = "booking"
    PRICES = "prices"
    FAQ = "faq"
    MY_BOOKINGS = "my_bookings"
    CANCEL = "cancel"
    GENERAL = "general"


def ai_enabled() -> bool:
    return bool(settings.openai_api_key)


_KEYWORD_MAP: list[tuple[Intent, list[str]]] = [
    (Intent.BOOKING, [
        "записа", "запиши", "забронир", "бронь", "хочу на",
        "свободн", "запись", "slot", "book", "appointment",
    ]),
    (Intent.PRICES, [
        "цен", "прайс", "стоим", "сколько стоит", "прейскурант",
        "price", "cost", "тариф",
        "какие услуги", "список услуг", "перечень услуг", "ваши услуги",
        "покажи услуги", "покажите услуги", "все услуги", "есть услуги",
    ]),
    (Intent.MY_BOOKINGS, [
        "мои записи", "мои брони", "мои бронирован", "my booking",
        "когда я записан",
    ]),
    (Intent.CANCEL, [
        "отмен", "cancel", "перенес", "не приду", "не смогу",
    ]),
    (Intent.FAQ, [
        "адрес", "где вы", "время работы", "работаете", "график",
        "парков", "скидк", "wifi", "wi-fi", "материал",
        "часы работы", "как доехать", "добраться",
    ]),
]


def _detect_intent_keywords(message: str) -> Intent:
    text = message.lower().strip()
    if _is_services_list_question(text):
        return Intent.PRICES
    for intent, keywords in _KEYWORD_MAP:
        for kw in keywords:
            if kw in text:
                return intent
    return Intent.GENERAL


def _is_services_list_question(message: str) -> bool:
    """Фразы вроде «Какие услуги есть» — без вызова LLM, сразу прайс/каталог из YAML."""
    t = message.lower().strip()
    phrases = (
        "какие услуги",
        "список услуг",
        "перечень услуг",
        "что за услуги",
        "ваши услуги",
        "услуги есть",
        "покажи услуги",
        "покажите услуги",
        "все услуги",
        "ассортимент услуг",
        "что можно сделать",
        "какие у вас услуги",
        "какие у вас есть",
    )
    if any(p in t for p in phrases):
        return True
    if re.fullmatch(r"услуги[\s?!.…]*", t):
        return True
    return False


async def detect_intent(message: str) -> Intent:
    if not ai_enabled():
        return _detect_intent_keywords(message)

    # Lazy import to avoid circular dependency with ai_chat
    from bot.services.ai_chat import _get_anthropic_client, _get_client, effective_openai_model
    from bot.utils.anthropic_compat import openai_messages_to_anthropic

    oai_msgs = [
        {"role": "system", "content": "Ты классификатор намерений. Отвечай только JSON."},
        {"role": "user", "content": _INTENT_PROMPT.format(message=message)},
    ]
    try:
        if (settings.ai_api_style or "").lower() == "anthropic":
            client = _get_anthropic_client()
            sys_txt, anth_msgs = openai_messages_to_anthropic(oai_msgs)
            resp = await client.messages.create(
                model=await effective_openai_model(),
                max_tokens=50,
                system=sys_txt,
                messages=anth_msgs,
                temperature=0,
            )
            raw = ""
            for block in resp.content:
                if getattr(block, "type", None) == "text":
                    raw += getattr(block, "text", "") or ""
        else:
            client = _get_client()
            resp = await client.chat.completions.create(
                model=await effective_openai_model(),
                messages=oai_msgs,
                temperature=0,
                max_tokens=50,
            )
            raw = resp.choices[0].message.content or ""
        data = json.loads(raw)
        return Intent(data["intent"])
    except Exception:
        logger.warning("Intent detection failed, falling back to keywords")
        return _detect_intent_keywords(message)
