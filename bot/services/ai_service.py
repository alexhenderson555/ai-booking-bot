"""AI integration — system prompt, intent detection, conversation with tool use.

Supports any OpenAI-compatible API: OpenAI, Groq, Google Gemini, Ollama, etc.
If OPENAI_API_KEY is empty, falls back to keyword-based intent detection and
a simple template-based response (no external API calls).

The AI can create real bookings via function calling (tool use): it calls
check_available_slots, create_booking, etc. and the results are saved to the DB.
"""

from __future__ import annotations

import json
import logging
from datetime import date, timedelta
from enum import Enum
from pathlib import Path
from typing import Any

from openai import AsyncOpenAI

from bot.settings import settings
from bot.utils.config_loader import get_config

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


def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(
            api_key=settings.openai_api_key or "no-key",
            base_url=settings.openai_base_url,
        )
    return _client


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
        today=date.today().isoformat(),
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
            from bot.services.booking_service import cancel_client_booking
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
    for intent, keywords in _KEYWORD_MAP:
        for kw in keywords:
            if kw in text:
                return intent
    return Intent.GENERAL


# ── Intent detection ───────────────────────────────────────────────────────────

_INTENT_PROMPT = """Определи намерение пользователя. Ответь ТОЛЬКО JSON:
{{"intent": "<one of: booking, prices, faq, my_bookings, cancel, general>"}}

Правила:
- "booking" — хочет записаться, узнать свободное время, забронировать
- "prices" — спрашивает цены, стоимость, прайс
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
            model=settings.openai_model,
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

_histories: dict[int, list[dict]] = {}
MAX_HISTORY = 20
MAX_TOOL_ROUNDS = 5


def _get_history(user_id: int) -> list[dict]:
    return _histories.setdefault(user_id, [])


def _trim_history(user_id: int) -> None:
    h = _histories.get(user_id)
    if h and len(h) > MAX_HISTORY * 2:
        _histories[user_id] = h[-MAX_HISTORY * 2:]


def _fallback_reply(message: str) -> str:
    cfg = get_config()
    text = message.lower().strip()

    if any(kw in text for kw in ("цен", "прайс", "стоим", "сколько")):
        return f"📋 Наш прайс-лист:\n\n{cfg.format_price_list()}\n\nЧтобы записаться, нажмите «📅 Записаться»."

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

    client = _get_client()
    history = _get_history(user_id)
    history.append({"role": "user", "content": message})

    system_prompt = build_system_prompt()
    messages = [{"role": "system", "content": system_prompt}] + history[-MAX_HISTORY * 2:]

    try:
        for _ in range(MAX_TOOL_ROUNDS):
            resp = await client.chat.completions.create(
                model=settings.openai_model,
                messages=messages,
                tools=TOOL_DEFINITIONS,
                temperature=0.7,
                max_tokens=800,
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
