"""Расширенная проверка готовности: Telegram API, OpenAI-compatible API, БД."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

import aiohttp

from bot.settings import settings

logger = logging.getLogger(__name__)

# Не тянуть health дольше типичного интервала мониторинга
_TELEGRAM_DEEP_TIMEOUT_SEC = 12.0
_AI_DEEP_TIMEOUT_SEC = 12.0
_DB_DEEP_TIMEOUT_SEC = 5.0


async def check_telegram_getme() -> tuple[bool, str | None]:
    """GET getMe у Telegram; учитывает BOT_PROXY_URL."""
    token = (settings.telegram_bot_token or "").strip()
    if not token:
        return False, "TELEGRAM_BOT_TOKEN пуст"
    url = f"https://api.telegram.org/bot{token}/getMe"
    timeout = aiohttp.ClientTimeout(total=min(_TELEGRAM_DEEP_TIMEOUT_SEC, settings.telegram_http_timeout))
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            kwargs: dict[str, Any] = {}
            proxy = (settings.bot_proxy_url or "").strip()
            if proxy:
                kwargs["proxy"] = proxy
            async with session.get(url, **kwargs) as resp:
                data = await resp.json(content_type=None)
                if resp.status == 200 and isinstance(data, dict) and data.get("ok"):
                    return True, None
                err = None
                if isinstance(data, dict):
                    err = data.get("description") or str(data)
                return False, err or resp.reason or f"HTTP {resp.status}"
    except asyncio.TimeoutError:
        return False, "timeout"
    except Exception as e:
        logger.warning("Deep health: Telegram getMe failed: %s", e)
        return False, str(e)[:300]


async def check_ai_provider() -> tuple[str, str | None]:
    """Проверка доступности провайдера ИИ: models.list() (OpenAI) или короткий запрос (Anthropic)."""
    if not (settings.openai_api_key or "").strip():
        return "skipped", None
    try:
        if (settings.ai_api_style or "").lower() == "anthropic":
            from bot.services.ai_chat import _get_anthropic_client  # noqa: SLF001

            client = _get_anthropic_client()
            await asyncio.wait_for(
                client.messages.create(
                    model=(settings.openai_model or "claude-haiku-4.5").strip(),
                    max_tokens=1,
                    messages=[{"role": "user", "content": "ping"}],
                ),
                timeout=_AI_DEEP_TIMEOUT_SEC,
            )
            return "ok", None

        from bot.services.ai_service import _get_client  # noqa: SLF001

        client = _get_client()
        lst = await asyncio.wait_for(client.models.list(), timeout=_AI_DEEP_TIMEOUT_SEC)
        _ = lst.data  # убедиться, что ответ разобран (Groq/OpenAI и др.)
        return "ok", None
    except asyncio.TimeoutError:
        return "error", "AI timeout"
    except Exception as e:
        logger.warning("Deep health: AI models.list failed: %s", e)
        return "error", str(e)[:300]


async def check_database() -> tuple[bool, str | None]:
    """Run a simple SELECT 1 against the SQLite database."""
    try:
        from bot.models.database import get_db

        db = await asyncio.wait_for(get_db(), timeout=_DB_DEEP_TIMEOUT_SEC)
        cur = await asyncio.wait_for(db.execute("SELECT 1"), timeout=_DB_DEEP_TIMEOUT_SEC)
        row = await cur.fetchone()
        if row and row[0] == 1:
            return True, None
        return False, "unexpected result from SELECT 1"
    except RuntimeError as e:
        # DB not initialized
        return False, str(e)[:300]
    except asyncio.TimeoutError:
        return False, "timeout"
    except Exception as e:
        logger.warning("Deep health: database check failed: %s", e)
        return False, str(e)[:300]


async def build_deep_health_body() -> tuple[bool, dict[str, Any]]:
    """Собрать тело ответа и общий флаг ok (для HTTP 200/503)."""
    tg_ok, tg_err = await check_telegram_getme()
    ai_status, ai_err = await check_ai_provider()
    db_ok, db_err = await check_database()

    ai_ok = ai_status in ("ok", "skipped")
    overall = tg_ok and ai_ok and db_ok

    body: dict[str, Any] = {
        "ok": overall,
        "telegram": {"ok": tg_ok},
        "ai": {"status": ai_status},
        "database": {"ok": db_ok},
    }
    if not tg_ok and tg_err:
        body["telegram"]["error"] = tg_err
    if ai_err:
        body["ai"]["error"] = ai_err
    if not db_ok and db_err:
        body["database"]["error"] = db_err

    return overall, body
