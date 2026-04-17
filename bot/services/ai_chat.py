from __future__ import annotations

import asyncio
import json
import logging
import re
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any

from aiogram.types import InlineKeyboardMarkup
from openai import AsyncOpenAI

from bot.services import ai_errors
from bot.services.chat_history import ChatHistoryStore
from bot.services.ai_intent import Intent, _detect_intent_keywords, _is_services_list_question, ai_enabled
from bot.services.ai_prompts import build_system_prompt
from bot.services.ai_tools import TOOL_DEFINITIONS, _execute_tool_call
from bot.settings import settings
from bot.utils.anthropic_compat import (
    anthropic_messages_base_url,
    openai_messages_to_anthropic,
    openai_tool_definitions_to_anthropic,
    with_cached_system,
    with_trailing_cache_control,
)
from bot.utils.config_loader import get_config

logger = logging.getLogger(__name__)

_client: AsyncOpenAI | None = None
_anthropic_client: Any = None  # lazy: anthropic.AsyncAnthropic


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
        if "api.groq.com" in base:
            kwargs["max_retries"] = 0
        _client = AsyncOpenAI(**kwargs)
    return _client


def _get_anthropic_client() -> Any:
    """Ленивый импорт: без пакета anthropic можно грузить модуль для режима OpenAI-only."""
    global _anthropic_client
    if _anthropic_client is None:
        from anthropic import AsyncAnthropic

        _anthropic_client = AsyncAnthropic(
            api_key=settings.openai_api_key or "no-key",
            base_url=anthropic_messages_base_url(settings.openai_base_url),
        )
    return _anthropic_client


def _log_anthropic_cache_usage(resp: Any) -> None:
    """Emit one DEBUG line per turn with cache write/hit tokens.

    Silent when the SDK/proxy doesn't populate cache fields (older SDKs, non-
    Anthropic proxies). We read via getattr to stay compatible with mock
    objects and proxy responses that omit usage details.
    """
    usage = getattr(resp, "usage", None)
    if usage is None:
        return
    created = getattr(usage, "cache_creation_input_tokens", 0) or 0
    read = getattr(usage, "cache_read_input_tokens", 0) or 0
    input_tokens = getattr(usage, "input_tokens", 0) or 0
    if not (created or read):
        return
    logger.debug(
        "Anthropic cache: input=%d write=%d read=%d (hit_ratio=%.2f)",
        input_tokens,
        created,
        read,
        (read / (read + created)) if (read + created) else 0.0,
    )


_groq_auto_lock = asyncio.Lock()
_groq_auto_model: str | None = None
_GROQ_AUTO_ALIASES = frozenset({"auto", "groq", "groq/auto", "any", ""})
_GROQ_AUTO_SKIP_SUBSTR = ("whisper", "embed")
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


@dataclass
class ChatResponse:
    """Response from AI chat, optionally with inline keyboard."""
    text: str
    keyboard: InlineKeyboardMarkup | None = None


_histories: OrderedDict[int, list[dict]] = OrderedDict()
MAX_HISTORY = 20
MAX_TOOL_ROUNDS = 5
MAX_USERS = 1000
_history_store: ChatHistoryStore | None = None


def set_history_store(store: ChatHistoryStore | None) -> None:
    global _history_store
    _history_store = store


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


def _parse_tool_arguments(raw: str | None) -> dict[str, Any] | None:
    """Разбор JSON аргументов tool call; при ошибке — None (чтобы не ронять весь chat)."""
    if raw is None or not str(raw).strip():
        return {}
    try:
        out = json.loads(raw)
    except json.JSONDecodeError:
        logger.warning("Invalid tool arguments JSON: %r", raw[:400])
        return None
    if not isinstance(out, dict):
        return None
    return out


def _history_suggests_booking_context(history: list[dict]) -> bool:
    """В истории уже шёл сценарий записи / выбора даты (чтобы не подставлять общее приветствие)."""
    triggers = (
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
    for msg in reversed(history[-12:]):
        if msg.get("role") == "assistant" and msg.get("tool_calls"):
            return True
        if msg.get("role") != "assistant":
            continue
        content = msg.get("content") or ""
        if isinstance(content, str) and any(t in content.lower() for t in triggers):
            return True
    return False


def _message_looks_like_booking_short_reply(text: str) -> bool:
    """Короткий ответ вроде «завтра» в ответ на вопрос про дату."""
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


def _message_looks_like_booking_followup(text: str) -> bool:
    """Ответ пользователя в ходе записи: «завтра», «мужская завтра», «1», дата и т.п."""
    if _message_looks_like_booking_short_reply(text):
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


def _booking_flow_error_reply(message: str, history: list[dict]) -> str | None:
    """Если сорвался LLM посреди записи — не показывать шаблон «Здравствуйте, я бот…»."""
    if not _history_suggests_booking_context(history):
        return None
    if not _message_looks_like_booking_followup(message):
        return None
    return (
        "Сейчас не получилось продолжить запись автоматически. "
        "Напишите одним сообщением, например: «мужская, завтра» или только дату «завтра», "
        "либо нажмите «Записаться» в меню."
    )


def _looks_like_generic_bot_intro(reply: str) -> bool:
    """Типичный fallback-приветствие — не показывать посреди сценария записи."""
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


_SMALLTALK_GREETING = re.compile(
    r"^(привет|здравствуй(те)?|добрый\s+(день|вечер|утро)|дд|хай|hi|hello|hey|ку)\b[!\s?.…]*$",
    re.IGNORECASE,
)
_SMALLTALK_THANKS = re.compile(
    r"^(спасибо|благодарю|мерси|ок[\s!?.…]*|окей|понял(а)?|понятно|ага|угу|ладно|хорошо|thanks|thx)\s*!?$",
    re.IGNORECASE,
)


def _services_list_reply() -> str:
    cfg = get_config()
    book_btn = cfg.branding.btn_book
    return (
        f"📋 *Наши услуги — {cfg.business.name}*\n"
        f"{cfg.format_price_list()}\n\n"
        f"Чтобы записаться, нажмите «{book_btn}» или напишите, на что хотите записаться."
    )


def _build_inline_keyboard_for_tool_result(
    tool_name: str,
    tool_result: dict[str, Any],
    context: dict[str, Any],
) -> InlineKeyboardMarkup | None:
    """Build inline keyboard based on tool call result.

    This provides tap-to-select buttons instead of requiring the user to type.
    """
    from bot.keyboards.ai_inline import (
        build_ai_services_keyboard,
        build_ai_masters_keyboard,
        build_ai_dates_keyboard,
        build_ai_times_keyboard,
    )

    if tool_name == "get_services":
        # Show services as buttons when AI fetches service list
        services = tool_result if isinstance(tool_result, list) else None
        if services:
            return build_ai_services_keyboard(services)

    elif tool_name == "get_masters_for_service":
        # Show masters as buttons
        masters = tool_result if isinstance(tool_result, list) else None
        service_id = context.get("service_id")
        if masters and service_id:
            return build_ai_masters_keyboard(masters, service_id)

    elif tool_name == "get_available_dates":
        # Show dates as buttons
        dates = tool_result.get("dates") if isinstance(tool_result, dict) else None
        master_id = context.get("master_id")
        service_id = context.get("service_id")
        if dates and master_id and service_id:
            return build_ai_dates_keyboard(dates, master_id, service_id)

    elif tool_name == "check_available_slots":
        # Show time slots as buttons
        slots = tool_result.get("available_slots") if isinstance(tool_result, dict) else None
        date_str = context.get("date")
        master_id = context.get("master_id")
        service_id = context.get("service_id")
        if slots and date_str and master_id and service_id:
            return build_ai_times_keyboard(slots, date_str, master_id, service_id)

    return None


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

    # Booking intent — redirect to the menu button instead of generic greeting
    if _detect_intent_keywords(text) == Intent.BOOKING:
        book_btn = cfg.branding.btn_book
        return (
            f"Чтобы записаться, нажмите «{book_btn}» в меню — "
            f"я проведу вас по шагам выбора услуги, специалиста и времени."
        )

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

    # FAQ matching: require at least 2 meaningful words (>3 chars) to match
    _STOP_WORDS = frozenset({"как", "что", "это", "где", "для", "или", "при", "над", "под", "вас", "ваш", "мне", "они"})
    for item in cfg.faq:
        q_words = [w for w in item.q.lower().split() if len(w) > 3 and w not in _STOP_WORDS]
        matched = sum(1 for w in q_words if w in text)
        if q_words and matched >= min(2, len(q_words)):
            return f"❓ {item.q}\n\n{item.a}"

    return (
        f"Здравствуйте! Я бот {cfg.business.name}. "
        "Я могу помочь вам записаться на услугу, показать цены или ответить на вопросы.\n\n"
        "Используйте кнопки меню для навигации, или просто напишите, что вас интересует!"
    )


async def _chat_with_anthropic(
    user_id: int,
    messages: list[dict[str, Any]],
    history: list[dict[str, Any]],
    message: str,
) -> ChatResponse:
    """Тот же сценарий с инструментами, но Anthropic Messages API (прокси без OpenAI chat.completions)."""
    last_keyboard: InlineKeyboardMarkup | None = None
    tool_context: dict[str, Any] = {}
    client = _get_anthropic_client()
    # Mark the tool list as cacheable once per conversation; the breakpoint
    # covers the (much larger) system prompt implicitly when both are stable.
    anthropic_tools = with_trailing_cache_control(
        openai_tool_definitions_to_anthropic(TOOL_DEFINITIONS)
    )

    try:
        model = await effective_openai_model()
        for _ in range(MAX_TOOL_ROUNDS):
            sys_txt, anth_msgs = openai_messages_to_anthropic(messages)
            system_blocks = with_cached_system(sys_txt)
            resp = await client.messages.create(
                model=model,
                max_tokens=768,
                system=system_blocks,
                messages=anth_msgs,
                tools=anthropic_tools,
                temperature=0.35,
            )
            _log_anthropic_cache_usage(resp)

            text_parts: list[str] = []
            tool_calls_oai: list[dict[str, Any]] = []
            for block in resp.content:
                btype = getattr(block, "type", None)
                if btype == "text":
                    text_parts.append(getattr(block, "text", "") or "")
                elif btype == "tool_use":
                    tid = getattr(block, "id", "") or ""
                    name = getattr(block, "name", "") or ""
                    inp = getattr(block, "input", None)
                    if not isinstance(inp, dict):
                        inp = {}
                    tool_calls_oai.append(
                        {
                            "id": tid,
                            "type": "function",
                            "function": {
                                "name": name,
                                "arguments": json.dumps(inp, ensure_ascii=False),
                            },
                        }
                    )

            if resp.stop_reason == "tool_use" and not tool_calls_oai:
                err = (
                    "Не получилось обработать ответ модели. "
                    "Повторите, пожалуйста, дату («завтра» или 12.04) или нажмите «Записаться» в меню."
                )
                history.append({"role": "assistant", "content": err})
                _trim_history(user_id)
                return ChatResponse(text=err)

            if tool_calls_oai:
                assistant_msg = {
                    "role": "assistant",
                    "content": "\n".join(text_parts).strip(),
                    "tool_calls": tool_calls_oai,
                }
                messages.append(assistant_msg)
                history.append(assistant_msg)

                for tc in tool_calls_oai:
                    fn_name = tc["function"]["name"]
                    fn_args = _parse_tool_arguments(tc["function"]["arguments"])
                    if fn_args is None:
                        err_body = json.dumps(
                            {
                                "error": "Некорректный JSON в arguments; повтори вызов с полным объектом параметров.",
                            },
                            ensure_ascii=False,
                        )
                        tool_msg = {"role": "tool", "tool_call_id": tc["id"], "content": err_body}
                        messages.append(tool_msg)
                        history.append(tool_msg)
                        continue

                    logger.info("Tool call: %s(%s) for user %d", fn_name, fn_args, user_id)
                    result = await _execute_tool_call(fn_name, fn_args, user_id)
                    logger.info("Tool result: %s -> %s", fn_name, result[:200])
                    tool_msg = {"role": "tool", "tool_call_id": tc["id"], "content": result}
                    messages.append(tool_msg)
                    history.append(tool_msg)

                    try:
                        result_data = json.loads(result)
                        tool_context.update(fn_args)
                        keyboard = _build_inline_keyboard_for_tool_result(
                            fn_name, result_data, tool_context
                        )
                        if keyboard:
                            last_keyboard = keyboard
                    except json.JSONDecodeError as e:
                        logger.debug("Tool %s returned non-JSON (%s); skipping keyboard", fn_name, e)
                    except Exception as e:  # keyboard building is best-effort; don't fail the reply
                        logger.debug("Keyboard build failed for %s: %s", fn_name, e, exc_info=True)

                continue

            reply = "\n".join(text_parts).strip() or "Готово!"
            any_tools_used = any(
                m.get("tool_calls") for m in messages if m.get("role") == "assistant"
            )
            user_intent = _detect_intent_keywords(message)
            booking_context = _history_suggests_booking_context(history)

            if not any_tools_used and user_intent == Intent.BOOKING:
                book_btn = get_config().branding.btn_book
                reply = (
                    f"Чтобы записаться, нажмите «{book_btn}» в меню — "
                    f"я проведу вас по шагам выбора услуги, специалиста и времени."
                )
            elif _looks_like_generic_bot_intro(reply) and booking_context:
                logger.warning("Suppressed generic bot intro mid-booking")
                reply = (
                    "Продолжаем запись 🙂 Уточни, пожалуйста: какой вариант стрижки и на какую дату "
                    "(например «мужская, завтра» или только «завтра»). Дальше предложу свободное время."
                )
            elif not any_tools_used and booking_context and _message_looks_like_booking_followup(message):
                logger.warning("Mid-booking followup but no tools called, nudging user")
                reply = (
                    "Уточни, пожалуйста, на какую дату записать (например «завтра» или «15 апреля»)? "
                    "Дальше предложу свободное время."
                )
            history.append({"role": "assistant", "content": reply})
            _trim_history(user_id)
            return ChatResponse(text=reply, keyboard=last_keyboard)

        return ChatResponse(
            text="Извините, что-то пошло не так. Попробуйте ещё раз или используйте кнопки меню."
        )

    except Exception as exc:
        category = ai_errors.classify(exc)
        ai_errors.log_exception(category, exc, "anthropic chat")
        soft = _booking_flow_error_reply(message, _get_history(user_id))
        if soft:
            history.append({"role": "assistant", "content": soft})
            _trim_history(user_id)
            return ChatResponse(text=soft)
        categorized = ai_errors.user_message_for(category)
        if categorized:
            history.append({"role": "assistant", "content": categorized})
            _trim_history(user_id)
            return ChatResponse(text=categorized)
        return ChatResponse(text=_fallback_reply(message))


async def chat(user_id: int, message: str) -> ChatResponse:
    """Send a message and return AI reply with optional inline keyboard.

    The AI can call tools to create real bookings. When tools return selectable
    options (services, times, etc.), an inline keyboard is included in the response.
    """
    if not ai_enabled():
        return ChatResponse(text=_fallback_reply(message))

    instant = _fast_path_smalltalk_reply(message)
    if instant is not None:
        return ChatResponse(text=instant)

    if _is_services_list_question(message):
        reply = _services_list_reply()
        history = _get_history(user_id)
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": reply})
        _trim_history(user_id)
        return ChatResponse(text=reply)

    client = _get_client()
    history = _get_history(user_id)
    history.append({"role": "user", "content": message})

    system_prompt = build_system_prompt()
    messages = [{"role": "system", "content": system_prompt}] + history[-MAX_HISTORY * 2:]

    if (settings.ai_api_style or "").lower() == "anthropic":
        return await _chat_with_anthropic(user_id, messages, history, message)

    # Track last tool result for inline keyboard generation
    last_keyboard: InlineKeyboardMarkup | None = None
    tool_context: dict[str, Any] = {}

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
            msg = choice.message
            tcs = list(msg.tool_calls or [])

            if choice.finish_reason == "tool_calls" or len(tcs) > 0:
                if not tcs:
                    logger.warning("finish_reason=%s but tool_calls empty", choice.finish_reason)
                    err = (
                        "Не получилось обработать ответ модели. "
                        "Повторите, пожалуйста, дату («завтра» или 12.04) или нажмите «Записаться» в меню."
                    )
                    history.append({"role": "assistant", "content": err})
                    _trim_history(user_id)
                    return ChatResponse(text=err)
                assistant_msg = {
                    "role": "assistant",
                    "content": msg.content or "",
                    "tool_calls": [
                        {
                            "id": tc.id,
                            "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                        }
                        for tc in tcs
                    ],
                }
                messages.append(assistant_msg)
                history.append(assistant_msg)

                for tc in tcs:
                    fn_name = tc.function.name
                    fn_args = _parse_tool_arguments(tc.function.arguments)
                    if fn_args is None:
                        err_body = json.dumps(
                            {
                                "error": "Некорректный JSON в arguments; повтори вызов с полным объектом параметров.",
                            },
                            ensure_ascii=False,
                        )
                        tool_msg = {"role": "tool", "tool_call_id": tc.id, "content": err_body}
                        messages.append(tool_msg)
                        history.append(tool_msg)
                        continue

                    logger.info("Tool call: %s(%s) for user %d", fn_name, fn_args, user_id)

                    result = await _execute_tool_call(fn_name, fn_args, user_id)
                    logger.info("Tool result: %s -> %s", fn_name, result[:200])

                    tool_msg = {"role": "tool", "tool_call_id": tc.id, "content": result}
                    messages.append(tool_msg)
                    history.append(tool_msg)

                    # Try to build inline keyboard from tool result (best-effort).
                    try:
                        result_data = json.loads(result)
                        tool_context.update(fn_args)
                        keyboard = _build_inline_keyboard_for_tool_result(
                            fn_name, result_data, tool_context
                        )
                        if keyboard:
                            last_keyboard = keyboard
                    except json.JSONDecodeError as e:
                        logger.debug("Tool %s returned non-JSON (%s); skipping keyboard", fn_name, e)
                    except Exception as e:
                        logger.debug("Keyboard build failed for %s: %s", fn_name, e, exc_info=True)

                continue

            reply = msg.content or "Готово!"
            # Safety net: if LLM returned a generic reply but intent was clearly booking,
            # and no tool calls were made in the entire conversation, redirect to menu.
            any_tools_used = any(
                m.get("tool_calls") for m in messages if m.get("role") == "assistant"
            )
            user_intent = _detect_intent_keywords(message)
            booking_context = _history_suggests_booking_context(history)

            if not any_tools_used and user_intent == Intent.BOOKING:
                book_btn = get_config().branding.btn_book
                reply = (
                    f"Чтобы записаться, нажмите «{book_btn}» в меню — "
                    f"я проведу вас по шагам выбора услуги, специалиста и времени."
                )
            elif _looks_like_generic_bot_intro(reply) and booking_context:
                logger.warning("Suppressed generic bot intro mid-booking")
                reply = (
                    "Продолжаем запись 🙂 Уточни, пожалуйста: какой вариант стрижки и на какую дату "
                    "(например «мужская, завтра» или только «завтра»). Дальше предложу свободное время."
                )
            elif not any_tools_used and booking_context and _message_looks_like_booking_followup(message):
                # User is mid-booking flow but LLM didn't call tools — nudge them
                logger.warning("Mid-booking followup but no tools called, nudging user")
                reply = (
                    "Уточни, пожалуйста, на какую дату записать (например «завтра» или «15 апреля»)? "
                    "Дальше предложу свободное время."
                )
            history.append({"role": "assistant", "content": reply})
            _trim_history(user_id)
            return ChatResponse(text=reply, keyboard=last_keyboard)

        return ChatResponse(
            text="Извините, что-то пошло не так. Попробуйте ещё раз или используйте кнопки меню."
        )

    except Exception as exc:
        category = ai_errors.classify(exc)
        ai_errors.log_exception(category, exc, "openai chat")
        hist = _get_history(user_id)
        soft = _booking_flow_error_reply(message, hist)
        if soft:
            history.append({"role": "assistant", "content": soft})
            _trim_history(user_id)
            return ChatResponse(text=soft)
        categorized = ai_errors.user_message_for(category)
        if categorized:
            history.append({"role": "assistant", "content": categorized})
            _trim_history(user_id)
            return ChatResponse(text=categorized)
        return ChatResponse(text=_fallback_reply(message))


def clear_history(user_id: int) -> None:
    _histories.pop(user_id, None)
