"""AI integration — system prompt, intent detection, conversation with tool use.

Supports any OpenAI-compatible API: Groq, Google Gemini, OpenAI, Ollama, etc.
If OPENAI_API_KEY is empty, falls back to keyword-based intent detection and
a simple template-based response (no external API calls).

The AI can create real bookings via function calling (tool use): it calls
check_available_slots, create_booking, etc. and the results are saved to the DB.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re
from collections import OrderedDict
from datetime import date, timedelta
from enum import Enum
from pathlib import Path
from typing import Any

from openai import AsyncOpenAI

from bot.settings import settings
from bot.utils.config_loader import get_config
from bot.utils.timezone import today_tz

logger = logging.getLogger(__name__)

# ── Intent enum ────────────────────────────────────────────────────────────────


class Intent(str, Enum):
    BOOKING = "booking"
    PRICES = "prices"
    FAQ = "faq"
    MY_BOOKINGS = "my_bookings"
    CANCEL = "cancel"
    GENERAL = "general"


# ── AI availability check ─────────────────────────────────────────────────────


def ai_enabled() -> bool:
    return bool(settings.openai_api_key)


# ── OpenAI-compatible client ──────────────────────────────────────────────────

_client: AsyncOpenAI | None = None


def _openrouter_header_value_safe(value: str, name: str) -> str | None:
    """Значения заголовков для OpenRouter должны быть ASCII — иначе httpx падает с 'ascii' codec…"""
    v = (value or "").strip()
    if not v:
        return None
    try:
        v.encode("ascii")
    except UnicodeEncodeError:
        logger.warning(
            "OpenRouter: пропускаю %s (только ASCII в HTTP-заголовках); задайте латиницу в .env",
            name,
        )
        return None
    return v


def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        kwargs: dict = {
            "api_key": settings.openai_api_key or "no-key",
            "base_url": settings.openai_base_url,
            "timeout": settings.openai_http_timeout,
        }
        base = (settings.openai_base_url or "").lower()
        if "openrouter.ai" in base:
            headers: dict[str, str] = {}
            ref = _openrouter_header_value_safe(settings.openrouter_http_referer, "OPENROUTER_HTTP_REFERER")
            title = _openrouter_header_value_safe(settings.openrouter_app_title, "OPENROUTER_APP_TITLE")
            if ref:
                headers["HTTP-Referer"] = ref
            if title:
                headers["X-OpenRouter-Title"] = title
            if headers:
                kwargs["default_headers"] = headers
        # Многие сторонние OpenAI-compatible шлюзы за Cloudflare режут типичный UA SDK «OpenAI/Python…» (403 blocked).
        _ua_ok_hosts = (
            "api.openai.com",
            "openrouter.ai",
            "api.groq.com",
            "generativelanguage.googleapis.com",
            "localhost",
            "127.0.0.1",
        )
        if not any(h in base for h in _ua_ok_hosts):
            ua = {"User-Agent": "httpx/0.27 (ai-booking-bot; OpenAI-compatible)"}
            existing = kwargs.get("default_headers")
            if isinstance(existing, dict):
                kwargs["default_headers"] = {**ua, **existing}
            else:
                kwargs["default_headers"] = ua
        # Groq: при 429 SDK по умолчанию долго ретраит — пользователь ждёт десятки секунд без пользы.
        if "api.groq.com" in base:
            kwargs["max_retries"] = 0
        _client = AsyncOpenAI(**kwargs)
    return _client


# Groq: OPENAI_MODEL=auto — один раз запрашиваем /v1/models и берём подходящий id (без жёстко зашитого имени).
_groq_auto_lock = asyncio.Lock()
_groq_auto_model: str | None = None
_GROQ_AUTO_ALIASES = frozenset({"auto", "groq", "groq/auto", "any", ""})
_GROQ_AUTO_SKIP_SUBSTR = ("whisper", "embed")
# Демо-лендинг шлёт длинный system + KB — нужны модели с большим контекстом (не «первое по алфавиту»).
_GROQ_AUTO_PREFERRED: tuple[str, ...] = (
    "llama-3.1-8b-instant",
    "llama-3.3-70b-versatile",
    "llama-3.1-70b-versatile",
    "llama-3.2-3b-instruct",
    "mixtral-8x7b-32768",
)
_GROQ_AUTO_DEPRIORITIZE_SUBSTR = ("allam-2-7b",)


def _pick_groq_model_id(ids: list[str]) -> str:
    """Выбор id для Groq auto: сначала известные крупноконтекстные, иначе без короткоконтекстных, иначе любая."""
    id_set = set(ids)
    for pref in _GROQ_AUTO_PREFERRED:
        if pref in id_set:
            return pref
    chat = [i for i in ids if not any(s in i.lower() for s in _GROQ_AUTO_SKIP_SUBSTR)]
    pool = chat if chat else ids
    for dep in _GROQ_AUTO_DEPRIORITIZE_SUBSTR:
        bad = [i for i in pool if dep in i]
        good = [i for i in pool if dep not in i]
        if bad and good:
            pool = good
            break
    return sorted(pool)[0]


async def effective_openai_model() -> str:
    """Реальный id модели для chat.completions. Для Groq при OPENAI_MODEL=auto — из списка моделей API."""
    global _groq_auto_model
    base = (settings.openai_base_url or "").lower()
    raw = (settings.openai_model or "").strip()
    if "api.groq.com" not in base:
        return raw or "gpt-4o-mini"
    if raw.lower() not in _GROQ_AUTO_ALIASES:
        return raw
    async with _groq_auto_lock:
        if _groq_auto_model is not None:
            return _groq_auto_model
        client = _get_client()
        lst = await client.models.list()
        ids = [m.id for m in lst.data if getattr(m, "id", None)]
        if not ids:
            raise RuntimeError("Groq /v1/models вернул пустой список — задайте OPENAI_MODEL вручную")
        _groq_auto_model = _pick_groq_model_id(ids)
        logger.info(
            "Groq: OPENAI_MODEL=auto → используется %s (всего моделей в ответе: %d)",
            _groq_auto_model,
            len(ids),
        )
        return _groq_auto_model


# ── System prompt ──────────────────────────────────────────────────────────────


def build_system_prompt() -> str:
    cfg = get_config()
    template_path = Path("config/prompts/system_prompt.txt")
    template = template_path.read_text(encoding="utf-8")

    day_names = {
        "mon": "Пн", "tue": "Вт", "wed": "Ср",
        "thu": "Чт", "fri": "Пт", "sat": "Сб", "sun": "Вс",
    }
    wh_lines = [f"  {label}: {cfg.business.working_hours.get(key) or 'выходной'}"
                for key, label in day_names.items()]

    staff_lines = [f"  - {m.name} (id={m.id}) — {', '.join(m.specializations)}" for m in cfg.get_staff()]

    return template.format(
        business_name=cfg.business.name,
        business_description=cfg.business.description,
        business_address=cfg.business.address,
        business_phone=cfg.business.phone,
        business_instagram=cfg.business.instagram,
        working_hours="\n".join(wh_lines),
        price_list=cfg.format_price_list(),
        masters_info="\n".join(staff_lines),
        faq=cfg.format_faq(),
        today=today_tz().isoformat(),
    )


# ── Tool definitions (function calling) ───────────────────────────────────────

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "get_services",
            "description": "Get the full list of salon services with IDs, names, prices, durations, and categories.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_masters_for_service",
            "description": "Get available specialists who can perform a given service.",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_id": {"type": "string", "description": "Service ID, e.g. 'lash_extension', 'women_haircut'"},
                },
                "required": ["service_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_available_slots",
            "description": "Check available time slots for a specific master on a specific date. Returns list of free start times.",
            "parameters": {
                "type": "object",
                "properties": {
                    "master_id": {"type": "string", "description": "Master ID, e.g. 'anna', 'elena'"},
                    "date": {"type": "string", "description": "Date in YYYY-MM-DD format"},
                    "service_id": {"type": "string", "description": "Service ID to check duration for"},
                },
                "required": ["master_id", "date", "service_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_booking",
            "description": "Create a confirmed booking for the user. Only call after confirming service, master, date, and time with the user.",
            "parameters": {
                "type": "object",
                "properties": {
                    "service_id": {"type": "string", "description": "Service ID"},
                    "master_id": {"type": "string", "description": "Master ID"},
                    "date": {"type": "string", "description": "Booking date YYYY-MM-DD"},
                    "time": {"type": "string", "description": "Booking start time HH:MM"},
                },
                "required": ["service_id", "master_id", "date", "time"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_my_bookings",
            "description": "Get the user's upcoming confirmed bookings.",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_booking",
            "description": "Cancel a user's booking by booking ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "booking_id": {"type": "integer", "description": "The booking ID number to cancel"},
                },
                "required": ["booking_id"],
            },
        },
    },
]


# ── Tool executor ─────────────────────────────────────────────────────────────


async def _execute_tool_call(name: str, args: dict[str, Any], telegram_id: int) -> str:
    """Execute a tool call and return the result as a JSON string."""
    cfg = get_config()

    try:
        if name == "get_services":
            services = [
                {"id": s.id, "name": s.name, "price": s.price,
                 "duration_min": s.duration_min, "category": s.category}
                for s in cfg.services
            ]
            return json.dumps(services, ensure_ascii=False)

        elif name == "get_masters_for_service":
            service_id = args["service_id"]
            masters = cfg.get_masters_for_service(service_id)
            if not masters:
                return json.dumps({"error": f"No specialists found for service '{service_id}'. Check service_id."}, ensure_ascii=False)
            result = [{"id": m.id, "name": m.name, "specializations": m.specializations} for m in masters]
            return json.dumps(result, ensure_ascii=False)

        elif name == "check_available_slots":
            from bot.services.schedule_service import get_available_slots
            master_id = args["master_id"]
            date_str = args["date"]
            service_id = args["service_id"]
            service = cfg.get_service_by_id(service_id)
            if not service:
                return json.dumps({"error": f"Unknown service_id '{service_id}'"}, ensure_ascii=False)
            target_date = date.fromisoformat(date_str)
            slots = await get_available_slots(master_id, target_date, service.duration_min)
            if not slots:
                return json.dumps({"available_slots": [], "message": "No free slots on this date."}, ensure_ascii=False)
            return json.dumps({"available_slots": slots}, ensure_ascii=False)

        elif name == "create_booking":
            from bot.services.booking_service import book_appointment
            booking_id = await book_appointment(
                telegram_id=telegram_id,
                service_id=args["service_id"],
                master_id=args["master_id"],
                booking_date=args["date"],
                booking_time=args["time"],
            )
            service = cfg.get_service_by_id(args["service_id"])
            master = cfg.get_master_by_id(args["master_id"])
            return json.dumps({
                "success": True,
                "booking_id": booking_id,
                "service": service.name if service else args["service_id"],
                "master": master.name if master else args["master_id"],
                "date": args["date"],
                "time": args["time"],
                "duration_min": service.duration_min if service else 0,
                "price": service.price if service else 0,
            }, ensure_ascii=False)

        elif name == "get_my_bookings":
            from bot.services.booking_service import get_upcoming_bookings
            bookings = await get_upcoming_bookings(telegram_id)
            if not bookings:
                return json.dumps({"bookings": [], "message": "No upcoming bookings."}, ensure_ascii=False)
            result = []
            for b in bookings:
                service = cfg.get_service_by_id(b["service_id"])
                master = cfg.get_master_by_id(b["master_id"])
                result.append({
                    "id": b["id"],
                    "service": service.name if service else b["service_id"],
                    "master": master.name if master else b["master_id"],
                    "date": b["booking_date"],
                    "time": b["booking_time"],
                    "price": b["price"],
                })
            return json.dumps({"bookings": result}, ensure_ascii=False)

        elif name == "cancel_booking":
            from bot.models.database import get_booking
            from bot.services.booking_service import cancel_client_booking
            booking = await get_booking(args["booking_id"])
            if not booking:
                return json.dumps({"error": "Booking not found"}, ensure_ascii=False)
            if booking["client_telegram_id"] != telegram_id:
                return json.dumps({"error": "This booking does not belong to you"}, ensure_ascii=False)
            success = await cancel_client_booking(args["booking_id"])
            return json.dumps({"success": success, "booking_id": args["booking_id"]}, ensure_ascii=False)

        else:
            return json.dumps({"error": f"Unknown tool: {name}"})

    except Exception as e:
        logger.exception("Tool call %s failed", name)
        return json.dumps({"error": str(e)}, ensure_ascii=False)


# ── Keyword-based fallback intent detection (no AI required) ──────────────────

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


def _services_list_reply() -> str:
    cfg = get_config()
    book_btn = cfg.branding.btn_book
    return (
        f"📋 *Наши услуги — {cfg.business.name}*\n"
        f"{cfg.format_price_list()}\n\n"
        f"Чтобы записаться, нажмите «{book_btn}» или напишите, на что хотите записаться."
    )


# ── Intent detection ───────────────────────────────────────────────────────────

_INTENT_PROMPT = """Определи намерение пользователя. Ответь ТОЛЬКО JSON:
{{"intent": "<one of: booking, prices, faq, my_bookings, cancel, general>"}}

Правила:
- "booking" — хочет записаться, узнать свободное время, забронировать
- "prices" — спрашивает цены, стоимость, прайс, список услуг, «какие услуги»
- "faq" — вопросы про адрес, время работы, материалы, скидки, парковку и т.д.
- "my_bookings" — хочет посмотреть свои записи
- "cancel" — хочет отменить или перенести запись
- "general" — всё остальное (приветствие, благодарность, нерелевантное)

Сообщение пользователя: {message}"""


async def detect_intent(message: str) -> Intent:
    if not ai_enabled():
        return _detect_intent_keywords(message)

    client = _get_client()
    try:
        resp = await client.chat.completions.create(
            model=await effective_openai_model(),
            messages=[
                {"role": "system", "content": "Ты классификатор намерений. Отвечай только JSON."},
                {"role": "user", "content": _INTENT_PROMPT.format(message=message)},
            ],
            temperature=0,
            max_tokens=50,
        )
        raw = resp.choices[0].message.content or ""
        data = json.loads(raw)
        return Intent(data["intent"])
    except Exception:
        logger.warning("Intent detection failed, falling back to keywords")
        return _detect_intent_keywords(message)


# ── Conversational response with tool use ─────────────────────────────────────

_histories: OrderedDict[int, list[dict]] = OrderedDict()
MAX_HISTORY = 20
MAX_TOOL_ROUNDS = 5
MAX_USERS = 1000


def _evict_oldest() -> None:
    while len(_histories) > MAX_USERS:
        _histories.popitem(last=False)


def _get_history(user_id: int) -> list[dict]:
    if user_id in _histories:
        _histories.move_to_end(user_id)
        return _histories[user_id]
    _histories[user_id] = []
    _evict_oldest()
    return _histories[user_id]


def _trim_history(user_id: int) -> None:
    h = _histories.get(user_id)
    if h and len(h) > MAX_HISTORY * 2:
        _histories[user_id] = h[-MAX_HISTORY * 2:]


# Короткие приветствия / «спасибо» без запроса — ответ без round-trip к LLM (меньше задержка).
_SMALLTALK_GREETING = re.compile(
    r"^(привет|здравствуй(те)?|добрый\s+(день|вечер|утро)|дд|хай|hi|hello|hey|ку)\b[!\s?.…]*$",
    re.IGNORECASE,
)
_SMALLTALK_THANKS = re.compile(
    r"^(спасибо|благодарю|мерси|ок[\s!?.…]*|окей|понял(а)?|понятно|ага|угу|ладно|хорошо|thanks|thx)\s*!?$",
    re.IGNORECASE,
)


def _fast_path_smalltalk_reply(message: str) -> str | None:
    t = message.strip()
    if not t or len(t) > 120:
        return None
    if _detect_intent_keywords(t) != Intent.GENERAL:
        return None
    if not (_SMALLTALK_GREETING.match(t) or _SMALLTALK_THANKS.match(t)):
        return None
    return _fallback_reply(message)


def _fallback_reply(message: str) -> str:
    cfg = get_config()
    text = message.lower().strip()

    if _is_services_list_question(text):
        return _services_list_reply()

    if any(kw in text for kw in ("цен", "прайс", "стоим", "сколько")):
        book_btn = cfg.branding.btn_book
        return (
            f"📋 Наш прайс-лист:\n\n{cfg.format_price_list()}\n\n"
            f"Чтобы записаться, нажмите «{book_btn}»."
        )

    if any(kw in text for kw in ("адрес", "где вы", "как доехать", "добраться")):
        return f"📍 Мы находимся по адресу: {cfg.business.address}\n📞 Телефон: {cfg.business.phone}"

    if any(kw in text for kw in ("время работы", "график", "работаете", "часы")):
        day_names = {"mon": "Пн", "tue": "Вт", "wed": "Ср", "thu": "Чт", "fri": "Пт", "sat": "Сб", "sun": "Вс"}
        wh_lines = [f"  {label}: {cfg.business.working_hours.get(key) or 'выходной'}"
                    for key, label in day_names.items()]
        return f"🕐 Наш график работы:\n" + "\n".join(wh_lines)

    for item in cfg.faq:
        if any(word in text for word in item.q.lower().split() if len(word) > 3):
            return f"❓ {item.q}\n\n{item.a}"

    return (
        f"Здравствуйте! Я бот {cfg.business.name}. "
        "Я могу помочь вам записаться на услугу, показать цены или ответить на вопросы.\n\n"
        "Используйте кнопки меню для навигации, или просто напишите, что вас интересует!"
    )


async def chat(user_id: int, message: str) -> str:
    """Send a message and return AI reply. The AI can call tools to create real bookings."""
    if not ai_enabled():
        return _fallback_reply(message)

    instant = _fast_path_smalltalk_reply(message)
    if instant is not None:
        return instant

    if _is_services_list_question(message):
        reply = _services_list_reply()
        history = _get_history(user_id)
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": reply})
        _trim_history(user_id)
        return reply

    client = _get_client()
    history = _get_history(user_id)
    history.append({"role": "user", "content": message})

    system_prompt = build_system_prompt()
    messages = [{"role": "system", "content": system_prompt}] + history[-MAX_HISTORY * 2:]

    try:
        model = await effective_openai_model()
        for _ in range(MAX_TOOL_ROUNDS):
            resp = await client.chat.completions.create(
                model=model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                temperature=0.35,
                max_tokens=768,
            )
            choice = resp.choices[0]

            if choice.finish_reason == "tool_calls" or (choice.message.tool_calls and len(choice.message.tool_calls) > 0):
                assistant_msg = {
                    "role": "assistant",
                    "content": choice.message.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                        }
                        for tc in choice.message.tool_calls
                    ],
                }
                messages.append(assistant_msg)
                history.append(assistant_msg)

                for tc in choice.message.tool_calls:
                    fn_name = tc.function.name
                    fn_args = json.loads(tc.function.arguments)
                    logger.info("Tool call: %s(%s) for user %d", fn_name, fn_args, user_id)

                    result = await _execute_tool_call(fn_name, fn_args, user_id)
                    logger.info("Tool result: %s -> %s", fn_name, result[:200])

                    tool_msg = {"role": "tool", "tool_call_id": tc.id, "content": result}
                    messages.append(tool_msg)
                    history.append(tool_msg)

                continue

            reply = choice.message.content or "Готово!"
            history.append({"role": "assistant", "content": reply})
            _trim_history(user_id)
            return reply

        return "Извините, что-то пошло не так. Попробуйте ещё раз или используйте кнопки меню."

    except Exception:
        logger.warning("Chat completion failed, using fallback reply")
        return _fallback_reply(message)


def clear_history(user_id: int) -> None:
    _histories.pop(user_id, None)
