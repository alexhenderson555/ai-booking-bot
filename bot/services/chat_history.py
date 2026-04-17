"""Chat history storage with optional Redis backend and memory fallback."""

from __future__ import annotations

import json
import logging
from abc import ABC, abstractmethod
from collections import OrderedDict
from typing import Any

from redis.asyncio import Redis
from redis.exceptions import RedisError

from bot.settings import settings

logger = logging.getLogger(__name__)

HistoryMessage = dict[str, Any]
HistoryList = list[HistoryMessage]
MAX_USERS = 1000
MAX_HISTORY = 20
_REDIS_HISTORY_TTL_SECONDS = 24 * 60 * 60


class ChatHistoryStore(ABC):
    """Async storage interface for per-user chat message history."""

    @abstractmethod
    async def get(self, user_id: int) -> HistoryList:
        raise NotImplementedError

    @abstractmethod
    async def set(self, user_id: int, history: HistoryList) -> None:
        raise NotImplementedError

    @abstractmethod
    async def delete(self, user_id: int) -> None:
        raise NotImplementedError

    @abstractmethod
    async def trim(self, user_id: int, max_len: int) -> None:
        raise NotImplementedError

    async def evict(self) -> None:
        """Optional no-op for backends without explicit eviction logic."""

    async def close(self) -> None:
        """Optional no-op for backends with open connections."""


class MemoryHistoryStore(ChatHistoryStore):
    def __init__(self, *, max_users: int = MAX_USERS, max_history: int = MAX_HISTORY) -> None:
        self.max_users = max_users
        self._histories: OrderedDict[int, HistoryList] = OrderedDict()

    async def get(self, user_id: int) -> HistoryList:
        if user_id in self._histories:
            self._histories.move_to_end(user_id)
            return list(self._histories[user_id])
        self._histories[user_id] = []
        await self.evict()
        return []

    async def set(self, user_id: int, history: HistoryList) -> None:
        self._histories[user_id] = list(history)
        self._histories.move_to_end(user_id)
        await self.evict()

    async def delete(self, user_id: int) -> None:
        self._histories.pop(user_id, None)

    async def trim(self, user_id: int, max_len: int) -> None:
        history = self._histories.get(user_id)
        if history and len(history) > max_len:
            self._histories[user_id] = history[-max_len:]
            self._histories.move_to_end(user_id)

    async def evict(self) -> None:
        while len(self._histories) > self.max_users:
            self._histories.popitem(last=False)


class RedisHistoryStore(ChatHistoryStore):
    def __init__(self, redis: Redis, *, ttl_seconds: int = _REDIS_HISTORY_TTL_SECONDS) -> None:
        self._redis = redis
        self._ttl_seconds = ttl_seconds

    def _key(self, user_id: int) -> str:
        return f"chat_history:{user_id}"

    async def get(self, user_id: int) -> HistoryList:
        raw = await self._redis.get(self._key(user_id))
        if raw is None:
            return []
        payload = json.loads(raw)
        if not isinstance(payload, list):
            logger.warning("Chat history payload is not a list for user %s", user_id)
            return []
        await self._redis.expire(self._key(user_id), self._ttl_seconds)
        return payload

    async def set(self, user_id: int, history: HistoryList) -> None:
        payload = json.dumps(history, ensure_ascii=False)
        await self._redis.set(self._key(user_id), payload, ex=self._ttl_seconds)

    async def delete(self, user_id: int) -> None:
        await self._redis.delete(self._key(user_id))

    async def trim(self, user_id: int, max_len: int) -> None:
        history = await self.get(user_id)
        if len(history) > max_len:
            await self.set(user_id, history[-max_len:])

    async def close(self) -> None:
        await self._redis.aclose()


async def create_history_store() -> ChatHistoryStore:
    redis_url = settings.redis_url.strip()
    if not redis_url:
        logger.info("Chat history storage: in-memory")
        return MemoryHistoryStore()

    try:
        redis = Redis.from_url(redis_url, decode_responses=True)
        await redis.ping()
        logger.info("Chat history storage: Redis")
        return RedisHistoryStore(redis)
    except (RedisError, OSError, ValueError):
        logger.exception("Redis unavailable for chat history, falling back to in-memory storage")
        return MemoryHistoryStore()
