"""In-process TTL cache for schedule slot lookups.

``get_available_slots`` is called several times per booking flow (once by the
LLM, again by ``create_booking`` for the preview) and occasionally by concurrent
users asking about the same popular master/date. Each call runs a DB query +
arithmetic. A tiny TTL cache collapses these duplicate calls down to one.

Invariants we rely on:
- Same ``(master_id, date_iso, duration_min, service_id, requested_units)`` →
  same result, provided no booking on that master/date has been added or
  cancelled.
- ``book_appointment`` / ``cancel_client_booking`` / ``reschedule_client_booking``
  MUST call :func:`invalidate` after a successful write so stale slots are not
  returned.

The TTL is a second-line defence for cases we miss an invalidation (e.g. an
out-of-band admin cancel). It is deliberately short so that drift cannot accrue.
"""

from __future__ import annotations

import asyncio
import time
from typing import Awaitable, Callable

# (master_id, date_iso, duration_min, service_id_or_empty, requested_units)
_Key = tuple[str, str, int, str, int]

_TTL_SEC = 30.0

_cache: dict[_Key, tuple[float, list[str]]] = {}
_lock = asyncio.Lock()


def _now() -> float:
    return time.monotonic()


async def get_or_compute(
    master_id: str,
    date_iso: str,
    duration_min: int,
    service_id: str | None,
    requested_units: int,
    compute: Callable[[], Awaitable[list[str]]],
) -> list[str]:
    """Return cached slots if fresh; otherwise compute + store.

    ``compute`` is the expensive callable (DB + arithmetic) that we want to
    avoid repeating. We serialise across the whole cache — concurrent callers
    with different keys still wait for each other, but the critical section is
    tiny, so contention is negligible in practice.
    """
    key: _Key = (master_id, date_iso, duration_min, service_id or "", requested_units)
    async with _lock:
        hit = _cache.get(key)
        if hit is not None:
            stored_at, slots = hit
            if _now() - stored_at < _TTL_SEC:
                return list(slots)
    slots = await compute()
    async with _lock:
        _cache[key] = (_now(), list(slots))
    return slots


def invalidate(master_id: str, date_iso: str) -> None:
    """Drop every cache entry for a given master/date after a booking mutation."""
    dead = [k for k in _cache if k[0] == master_id and k[1] == date_iso]
    for k in dead:
        _cache.pop(k, None)


def clear_all() -> None:
    """For tests — wipe the cache to get deterministic behaviour."""
    _cache.clear()


def size() -> int:
    """For tests / observability."""
    return len(_cache)
