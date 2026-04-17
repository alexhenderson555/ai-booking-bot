"""Unit tests for polling retry backoff."""

from __future__ import annotations

import random

import pytest

from bot.main import _polling_backoff


class TestPollingBackoff:
    def test_always_within_zero_and_cap(self) -> None:
        """With jitter the value is in [0, cap] regardless of attempt number."""
        random.seed(0)
        for attempt in range(1, 50):
            delay = _polling_backoff(attempt, base=5.0, cap=300.0)
            assert 0.0 <= delay <= 300.0

    def test_reaches_cap_on_large_attempt(self) -> None:
        """Deterministic upper bound saturates at the cap once 2**(n-1)*base >= cap."""
        random.seed(42)
        # 5 * 2**6 = 320 > 300 so by attempt 7 the deterministic bound equals the cap.
        delays = [_polling_backoff(10, base=5.0, cap=300.0) for _ in range(200)]
        assert max(delays) <= 300.0
        # With attempt=10 and uniform(0, 300) the sample spread should cover most of the range.
        assert max(delays) > 150.0

    def test_small_attempts_have_tighter_bound(self) -> None:
        """Attempt=1 means uniform(0, base); cannot exceed the base delay."""
        random.seed(1)
        for _ in range(100):
            assert _polling_backoff(1, base=5.0, cap=300.0) <= 5.0

    def test_attempt_zero_is_non_negative(self) -> None:
        """Defensive: attempt=0 uses 2**0 = 1, so upper bound equals base."""
        assert 0.0 <= _polling_backoff(0, base=5.0, cap=300.0) <= 5.0

    def test_respects_cap_below_base(self) -> None:
        """If cap < base, cap wins."""
        random.seed(0)
        for _ in range(50):
            assert _polling_backoff(5, base=100.0, cap=2.0) <= 2.0
