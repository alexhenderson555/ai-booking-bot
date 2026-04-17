"""Classification of LLM SDK exceptions for logging + user-facing messaging.

The OpenAI and Anthropic SDKs expose parallel hierarchies
(``AuthenticationError``, ``RateLimitError``, ``APITimeoutError``,
``APIConnectionError``, ``APIError``). We map both into a single small set of
categories so the rest of the codebase can log, alert, and fall back without
caring which provider is in use.
"""

from __future__ import annotations

import logging
from typing import Final

from openai import (
    APIConnectionError as OpenAIConnectionError,
    APIError as OpenAIAPIError,
    APITimeoutError as OpenAITimeoutError,
    AuthenticationError as OpenAIAuthError,
    RateLimitError as OpenAIRateLimitError,
)

logger = logging.getLogger(__name__)

# ── Categories ────────────────────────────────────────────────────────────────

AUTH: Final = "auth"            # bad API key / revoked credentials — do not retry
RATE_LIMIT: Final = "rate_limit"  # 429 — back off, try again later
TIMEOUT: Final = "timeout"      # request exceeded configured timeout
NETWORK: Final = "network"      # connection refused / DNS / TLS / socket reset
SERVER: Final = "server"        # provider-side 5xx
UNKNOWN: Final = "unknown"      # genuinely unexpected — logged with traceback

_USER_MESSAGES: dict[str, str] = {
    RATE_LIMIT: (
        "Сервис сейчас загружен, попробуй ещё раз через минуту — или воспользуйся кнопками меню."
    ),
    TIMEOUT: (
        "Не успел ответить вовремя. Попробуй повторить — или воспользуйся кнопками меню."
    ),
    NETWORK: (
        "Похоже, сейчас проблемы со связью. Попробуй чуть позже или выбери действие в меню."
    ),
    SERVER: (
        "Сервис временно недоступен. Попробуй ещё раз через минуту."
    ),
}


# ── Classification ────────────────────────────────────────────────────────────


def _match_anthropic(exc: BaseException) -> str | None:
    """Anthropic SDK is optional — import lazily and only classify if installed."""
    try:
        import anthropic as _anthropic
    except ImportError:
        return None

    if isinstance(exc, _anthropic.AuthenticationError):
        return AUTH
    if isinstance(exc, _anthropic.RateLimitError):
        return RATE_LIMIT
    if isinstance(exc, _anthropic.APITimeoutError):
        return TIMEOUT
    if isinstance(exc, _anthropic.APIConnectionError):
        return NETWORK
    if isinstance(exc, _anthropic.InternalServerError):
        return SERVER
    if isinstance(exc, _anthropic.APIError):
        # Some non-5xx transport errors surface as the base APIError; treat as server-side.
        return SERVER
    return None


def classify(exc: BaseException) -> str:
    """Return a stable category string for the exception.

    Order matters: the narrower subclasses are checked before ``APIError`` so
    things like ``RateLimitError`` (which is itself an ``APIError``) are
    categorized as ``RATE_LIMIT`` rather than the generic server bucket.
    """
    if isinstance(exc, OpenAIAuthError):
        return AUTH
    if isinstance(exc, OpenAIRateLimitError):
        return RATE_LIMIT
    if isinstance(exc, OpenAITimeoutError):
        return TIMEOUT
    if isinstance(exc, OpenAIConnectionError):
        return NETWORK
    if isinstance(exc, OpenAIAPIError):
        return SERVER

    anthropic_category = _match_anthropic(exc)
    if anthropic_category is not None:
        return anthropic_category

    return UNKNOWN


def user_message_for(category: str) -> str | None:
    """Return a soft, user-friendly reply for this category, or None if caller should
    fall back to its domain-specific template."""
    return _USER_MESSAGES.get(category)


def log_exception(category: str, exc: BaseException, context: str) -> None:
    """Log at the level appropriate for the category.

    - AUTH → CRITICAL (ops problem, needs a human).
    - RATE_LIMIT / TIMEOUT / NETWORK / SERVER → WARNING (expected, transient).
    - UNKNOWN → full traceback at ERROR level (genuine surprise).
    """
    exc_name = type(exc).__name__
    if category == AUTH:
        logger.critical(
            "LLM auth failed in %s: %s: %s — verify OPENAI_API_KEY / provider credentials",
            context,
            exc_name,
            exc,
        )
    elif category == UNKNOWN:
        logger.exception("LLM %s failed with unexpected error", context)
    else:
        logger.warning("LLM %s [%s]: %s: %s", context, category, exc_name, exc)
