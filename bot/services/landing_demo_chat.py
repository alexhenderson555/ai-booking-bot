"""Демо-чат для лендинга: только ответы ИИ, без инструментов и без записи в БД."""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from bot.settings import settings

logger = logging.getLogger(__name__)

MAX_MESSAGE_CHARS = 2000
MAX_HISTORY_MESSAGES = 4  # короче история — меньше входных токенов
# Выход: длинные ответы (несколько блоков, таблицы) — запас по токенам.
DEMO_CHAT_MAX_TOKENS = 1536
# Защита от слишком длинного KB (меньше входных токенов = быстрее ответ)
_MAX_KB_CHARS = 12_000


def apply_landing_reply_postprocess(text: str, telegram_url: str | None = None) -> str:
    """Если модель вывела «**Telegram** на странице» без ссылки — подставляем `[Telegram](t.me/...)`.

    Не трогаем ответ, где уже есть `[Telegram](https://t.me/` или голый https://t.me/.
    """
    tu = (telegram_url or settings.landing_demo_telegram_url or "").strip()
    if not tu:
        return text
    if re.search(r"\[Telegram\]\(https?://t\.me/", text, re.I):
        return text
    if re.search(r"https?://t\.me/[a-zA-Z0-9_]+", text):
        return text

    t = text
    t = re.sub(
        r"(?is)доступен\s+контакт\s+\*\*Telegram\*\*(?:\s+на странице)?(?:\s+для личных сообщений)?",
        f"доступен контакт [Telegram]({tu})",
        t,
    )
    t = re.sub(
        r"(?is)(контакт\s+)\*\*Telegram\*\*(?:\s+на странице)?(?:\s+для личных сообщений)?",
        rf"\1[Telegram]({tu})",
        t,
    )
    # «**Telegram** на странице» без слова «контакт» перед ним
    t = re.sub(
        r"(?is)\*\*Telegram\*\*\s+на странице(?:\s+для личных сообщений)?",
        f"[Telegram]({tu})",
        t,
    )
    return t


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def _load_landing_knowledge_text() -> str | None:
    rel = (settings.landing_demo_knowledge_file or "").strip()
    if not rel:
        return None
    path = _project_root() / rel
    if not path.is_file():
        logger.warning("Landing demo KB not found: %s", path)
        return None
    raw = path.read_text(encoding="utf-8").strip()
    if len(raw) > _MAX_KB_CHARS:
        raw = raw[:_MAX_KB_CHARS] + "\n\n[…файл обрезан по лимиту размера…]"
    return raw


def build_demo_system_prompt() -> str:
    """Промпт для B2B-демо на сайте. База — markdown-файл; без привязки к имени демо-салона в Telegram."""
    kb = _load_landing_knowledge_text()

    rules = (
        "Ты отвечаешь потенциальному покупателю B2B продукта «запИИсь» (онлайн-запись через мессенджеры). "
        "Тон: по-русски, уверенно, без канцелярита и без лишних вводных («Конечно!»).\n"
        "**Скорость:** отвечай сразу по сути, без длинных вступлений; по умолчанию 2–4 коротких абзаца или маркированный список.\n\n"
        "Оформление ответа (интерфейс — узкое окно чата на сайте):\n"
        "- Сначала ответ на вопрос по делу; при необходимости список 1. 2. 3. или строки с «—». "
        "Не копируй из базы знаний GFM-таблицы `| колонка |` — пересказывай **списком** или короткими абзацами (таблицы в чате читаются хуже).\n"
        "- Символы ** в Markdown — только для выделения отдельных слов (названия каналов, продукта, Google Calendar, YAML). "
        "Не выделяй **целые предложения** и не ставь ** у каждого пункта списка — иначе текст трудно читать.\n"
        "- Объём: обычно до ~600 символов; развёрнуто — только если явно просят «всё» или «подробно». Всегда **заканчивай** мысль цельным предложением, не обрывай на полуслове.\n\n"
        "Строгие правила режима «только лендинг»:\n"
        "- Ты не создаёшь записи к мастеру и не видишь реальное расписление. Не выдумывай свободные слоты.\n"
        "- Не запрашивай телефон и персональные данные для записи — это не боевой сценарий сайта.\n"
        "- Если спрашивают «запишите меня» — в этом чате записей нет; у бизнеса после внедрения запись идёт в подключённых мессенджерах. Не направляй в демо-бот Telegram и не предлагай «пройти запись там».\n"
        "- **Запрещено:** звать в **демо-бота для записи** (как у салона), давать ссылки **на него**, «найдите в поиске», предлагать «пройти живую запись в TG» там. "
        "**Разрешено и нужно** для связи с **командой продукта:** markdown-ссылки `[Telegram](https://t.me/alexhenderson)` и `[e-mail](mailto:hello@zapiis.ru)` — на сайте они кликабельны. Не пиши «Telegram на странице» без такой ссылки.\n"
        "- Не обещай то, чего нет в базе знаний ниже; честно называй ограничения и что настраивается при внедрении.\n"
        "- Ты консультант по продукту, не администратор конкретного салона из демо-конфига.\n"
        "- **Порядок:** сначала полностью ответь на вопрос по сути. Если вопрос **прямо о продукте** (функции, внедрение, каналы, ограничения, ценообразование в общих чертах) — дай **один** законченный ответ **без** обязательного хвоста «напишите на почту / в Telegram»; не дублируй блок про связь в каждом таком сообщении.\n"
        "- Отдельный абзац про связь с людьми — **только когда уместно** (off-topic, явный запрос контакта и т.д.). "
        "Используй **`[Telegram](https://t.me/alexhenderson)`** и **`[e-mail](mailto:hello@zapiis.ru)`**; этот чат — только ИИ, живого ответа команды здесь нет.\n"
        "- Развлечение (анекдот, шутка): короткая подводка, новый абзац, **компактный** текст шутки (без длинных историй на экран целиком); затем при необходимости `---` и короткий абзац про продукт — **законченными** предложениями, без обрыва на полуслове.\n"
    )

    if kb:
        return f"{rules}\n# База знаний\n\n{kb}"

    # Fallback, если файл удалили: краткий минимум
    logger.warning("Using fallback landing demo prompt (KB file missing)")
    return (
        f"{rules}\n"
        "Кратко о продукте: запись в Telegram/VK/MAX, сценарий услуга → мастер → время → подтверждение, "
        "ИИ по FAQ из YAML, напоминания, защита от двойной записи, дашборд, деплой на своём сервере. "
        "Подробности — в репозитории docs/PRODUCT_MASTER_PLAYBOOK.md."
    )


async def run_demo_chat(messages: list[dict[str, Any]]) -> str:
    """Один раунд: история без system; последнее сообщение должно быть от user."""
    from bot.utils.anthropic_compat import anthropic_messages_base_url, openai_messages_to_anthropic

    if not settings.openai_api_key.strip():
        raise RuntimeError("OPENAI_API_KEY не задан")

    system = build_demo_system_prompt()
    api_messages: list[dict[str, str]] = [{"role": "system", "content": system}]

    trimmed = messages[-MAX_HISTORY_MESSAGES:]
    for m in trimmed:
        role = m.get("role")
        content = (m.get("content") or "").strip()
        if role not in ("user", "assistant") or not content:
            continue
        if len(content) > MAX_MESSAGE_CHARS:
            content = content[:MAX_MESSAGE_CHARS]
        api_messages.append({"role": role, "content": content})

    if len(api_messages) < 2:
        raise ValueError("Нет сообщения пользователя")

    if (settings.ai_api_style or "").lower() == "anthropic":
        from anthropic import AsyncAnthropic

        from bot.services.ai_service import effective_openai_model  # noqa: SLF001 — после ветки, без лишней нагрузки при openai

        client = AsyncAnthropic(
            api_key=settings.openai_api_key,
            base_url=anthropic_messages_base_url(settings.openai_base_url),
        )
        sys_txt, anth_msgs = openai_messages_to_anthropic(api_messages)
        resp = await client.messages.create(
            model=await effective_openai_model(),
            max_tokens=DEMO_CHAT_MAX_TOKENS,
            system=sys_txt,
            messages=anth_msgs,
            temperature=0.3,
        )
        text_parts: list[str] = []
        for block in resp.content:
            if getattr(block, "type", None) == "text":
                text_parts.append(getattr(block, "text", "") or "")
        text = "\n".join(text_parts).strip()
        if not text:
            raise RuntimeError("Пустой ответ модели")
        if getattr(resp, "stop_reason", None) == "max_tokens":
            logger.warning(
                "Demo chat reply truncated at max_tokens=%s; consider raising DEMO_CHAT_MAX_TOKENS",
                DEMO_CHAT_MAX_TOKENS,
            )
        return apply_landing_reply_postprocess(text)

    from bot.services.ai_service import _get_client, effective_openai_model  # noqa: SLF001

    client = _get_client()
    resp = await client.chat.completions.create(
        model=await effective_openai_model(),
        messages=api_messages,
        max_tokens=DEMO_CHAT_MAX_TOKENS,
        temperature=0.3,
    )
    choice = resp.choices[0]
    if getattr(choice, "finish_reason", None) == "length":
        logger.warning(
            "Demo chat reply truncated at max_tokens=%s; consider raising DEMO_CHAT_MAX_TOKENS",
            DEMO_CHAT_MAX_TOKENS,
        )
    text = (choice.message.content or "").strip()
    if not text:
        raise RuntimeError("Пустой ответ модели")
    return apply_landing_reply_postprocess(text)
