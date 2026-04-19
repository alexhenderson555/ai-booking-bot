"""Pure text/heuristic predicates for the AI chat flow.

Extracted from ``ai_chat`` so the orchestration loop can stay focused on
the tool-calling protocol. These helpers have no I/O — just regex + string
matching — which makes them trivial to test in isolation.

Keep this module dependency-free (no openai / anthropic / DB imports).
"""

from __future__ import annotations

import re

SMALLTALK_GREETING = re.compile(
    r"^(привет|здравствуй(те)?|добрый\s+(день|вечер|утро)|дд|хай|hi|hello|hey|ку)\b[!\s?.…]*$",
    re.IGNORECASE,
)
SMALLTALK_THANKS = re.compile(
    r"^(спасибо|благодарю|мерси|ок[\s!?.…]*|окей|понял(а)?|понятно|ага|угу|ладно|хорошо|thanks|thx)\s*!?$",
    re.IGNORECASE,
)

_BOOKING_CONTEXT_TRIGGERS: tuple[str, ...] = (
    "дат",
    "запис",
    "врем",
    "слот",
    "мастер",
    "специалист",
    "стрижк",
    "окраш",
    "маникюр",
    "услуг",
    "руб",
    "минут",
    "выбер",
    "номер",
    "вариант",
)


def history_suggests_booking_context(history: list[dict]) -> bool:
    """True if the recent assistant turn(s) show the user is mid-booking.

    Used to suppress generic bot intros when the conversation already has
    context the model should be continuing from.
    """
    for msg in reversed(history[-12:]):
        if msg.get("role") == "assistant" and msg.get("tool_calls"):
            return True
        if msg.get("role") != "assistant":
            continue
        content = msg.get("content") or ""
        if isinstance(content, str) and any(t in content.lower() for t in _BOOKING_CONTEXT_TRIGGERS):
            return True
    return False


def message_looks_like_booking_short_reply(text: str) -> bool:
    """Short user reply expected during a booking flow: «завтра», «12.04», «пн»."""
    t = text.lower().strip().rstrip("!.?…")
    if t in (
        "завтра",
        "сегодня",
        "послезавтра",
        "вчера",
        "да",
        "нет",
    ):
        return True
    if re.fullmatch(r"\d{1,2}[./]\d{1,2}(\.\d{2,4})?", t):
        return True
    if re.fullmatch(
        r"(понедельник|вторник|сред[ау]|четверг|пятниц[ау]|суббот[ау]|воскресень[ея])\b\.?",
        t,
    ):
        return True
    return False


def message_looks_like_booking_followup(text: str) -> bool:
    """Any short user message that's clearly part of an ongoing booking flow."""
    if message_looks_like_booking_short_reply(text):
        return True
    t = text.lower().strip()
    if not t or len(t) > 120:
        return False
    if re.search(r"\d{1,2}[./]\d{1,2}", t):
        return True
    date_bits = ("завтра", "сегодня", "послезавтра", "после завтра")
    service_bits = (
        "мужск",
        "женск",
        "стрижк",
        "окраш",
        "маникюр",
        "классик",
    )
    if any(d in t for d in date_bits) and any(s in t for s in service_bits):
        return True
    if any(d in t for d in date_bits) and len(t) <= 40:
        return True
    if t in ("1", "2"):
        return True
    if any(t.startswith(p) for p in ("первый", "первая", "первую", "второй", "вторая", "вторую")):
        return True
    return False


def looks_like_generic_bot_intro(reply: str) -> bool:
    """Detect the boilerplate «Здравствуйте, я бот…» so we can suppress it mid-booking."""
    r = (reply or "").lower()
    if "здравствуйте" in r and "я бот" in r:
        return True
    if "добро пожаловать" in r and ("меню" in r or "кнопк" in r):
        return True
    if "я виртуальный администратор" in r:
        return True
    if "hello" in r and "i am" in r and "bot" in r:
        return True
    if len(r) < 250 and ("кнопки меню" in r or "что вас интересует" in r):
        return True
    return False
