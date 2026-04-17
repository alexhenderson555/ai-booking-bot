"""Per-user sliding-window rate limiter for incoming messages.

Provides separate limits for:
- General messages (10 per minute)
- AI requests (5 per minute) - tracked by observing AI intent/tool calls
"""

from __future__ import annotations

import time
from typing import Any, Awaitable, Callable

from aiogram import BaseMiddleware
from aiogram.types import Message

# General rate limit: 10 messages per 60 seconds per user.
_MAX_MESSAGES = 10
_WINDOW_SECONDS = 60.0

# AI-specific rate limit: 5 AI requests per 60 seconds (more expensive operation).
_MAX_AI_REQUESTS = 5
_AI_WINDOW_SECONDS = 60.0

_RATE_LIMIT_TEXT = "Пожалуйста, подождите немного перед следующим сообщением."
_AI_RATE_LIMIT_TEXT = "Слишком много запросов к AI. Подождите минуту или используйте кнопки меню."


class RateLimitMiddleware(BaseMiddleware):
    """Sliding-window rate limiter attached to ``dp.message.middleware``."""

    def __init__(
        self,
        max_messages: int = _MAX_MESSAGES,
        window_seconds: float = _WINDOW_SECONDS,
        max_ai_requests: int = _MAX_AI_REQUESTS,
        ai_window_seconds: float = _AI_WINDOW_SECONDS,
    ) -> None:
        super().__init__()
        self.max_messages = max_messages
        self.window_seconds = window_seconds
        self.max_ai_requests = max_ai_requests
        self.ai_window_seconds = ai_window_seconds
        self._timestamps: dict[int, list[float]] = {}
        self._ai_timestamps: dict[int, list[float]] = {}

    def _check_rate_limit(
        self,
        timestamps_dict: dict[int, list[float]],
        user_id: int,
        now: float,
        window: float,
        max_count: int,
    ) -> tuple[bool, list[float]]:
        """Check if user exceeds rate limit. Returns (is_limited, pruned_timestamps)."""
        cutoff = now - window
        timestamps = timestamps_dict.get(user_id, [])
        timestamps = [t for t in timestamps if t > cutoff]
        is_limited = len(timestamps) >= max_count
        return is_limited, timestamps

    def record_ai_request(self, user_id: int) -> None:
        """Record an AI request for rate limiting. Called from AI chat handler."""
        now = time.monotonic()
        cutoff = now - self.ai_window_seconds
        timestamps = self._ai_timestamps.get(user_id, [])
        timestamps = [t for t in timestamps if t > cutoff]
        timestamps.append(now)
        self._ai_timestamps[user_id] = timestamps

    def is_ai_rate_limited(self, user_id: int) -> bool:
        """Check if user has exceeded AI rate limit."""
        now = time.monotonic()
        is_limited, timestamps = self._check_rate_limit(
            self._ai_timestamps, user_id, now, self.ai_window_seconds, self.max_ai_requests
        )
        self._ai_timestamps[user_id] = timestamps
        return is_limited

    async def __call__(
        self,
        handler: Callable[[Message, dict[str, Any]], Awaitable[Any]],
        event: Message,
        data: dict[str, Any],
    ) -> Any:
        user = event.from_user
        if user is None:
            return await handler(event, data)

        user_id = user.id
        now = time.monotonic()

        # Check general rate limit
        is_limited, timestamps = self._check_rate_limit(
            self._timestamps, user_id, now, self.window_seconds, self.max_messages
        )

        if is_limited:
            await event.answer(_RATE_LIMIT_TEXT)
            self._timestamps[user_id] = timestamps
            return  # stop processing

        timestamps.append(now)
        self._timestamps[user_id] = timestamps

        # Pass rate limiter instance to handlers via data dict
        data["rate_limiter"] = self

        return await handler(event, data)


# Global instance for access from AI chat
_rate_limiter: RateLimitMiddleware | None = None


def get_rate_limiter() -> RateLimitMiddleware | None:
    """Get the global rate limiter instance."""
    return _rate_limiter


def set_rate_limiter(limiter: RateLimitMiddleware) -> None:
    """Set the global rate limiter instance."""
    global _rate_limiter
    _rate_limiter = limiter
