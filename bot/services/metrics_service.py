"""Basic metrics tracking for the booking bot.

Tracks key business metrics in-memory with periodic logging.
Can be extended to push to external monitoring systems.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class MetricsStore:
    """Simple in-memory metrics store with counters and gauges."""

    counters: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    gauges: dict[str, float] = field(default_factory=dict)
    timings: dict[str, list[float]] = field(default_factory=lambda: defaultdict(list))
    _start_time: float = field(default_factory=time.time)

    def increment(self, name: str, value: int = 1) -> None:
        """Increment a counter."""
        self.counters[name] += value

    def set_gauge(self, name: str, value: float) -> None:
        """Set a gauge value."""
        self.gauges[name] = value

    def record_timing(self, name: str, duration_ms: float) -> None:
        """Record a timing measurement."""
        timings = self.timings[name]
        timings.append(duration_ms)
        # Keep only last 1000 measurements to prevent memory growth
        if len(timings) > 1000:
            self.timings[name] = timings[-500:]

    def get_timing_stats(self, name: str) -> dict[str, float]:
        """Get timing statistics for a metric."""
        timings = self.timings.get(name, [])
        if not timings:
            return {"count": 0, "avg_ms": 0, "min_ms": 0, "max_ms": 0}
        return {
            "count": len(timings),
            "avg_ms": sum(timings) / len(timings),
            "min_ms": min(timings),
            "max_ms": max(timings),
        }

    def uptime_seconds(self) -> float:
        """Return bot uptime in seconds."""
        return time.time() - self._start_time

    def snapshot(self) -> dict[str, Any]:
        """Return a snapshot of all metrics."""
        return {
            "uptime_seconds": self.uptime_seconds(),
            "counters": dict(self.counters),
            "gauges": dict(self.gauges),
            "timings": {k: self.get_timing_stats(k) for k in self.timings},
        }

    def reset(self) -> None:
        """Reset all metrics."""
        self.counters.clear()
        self.gauges.clear()
        self.timings.clear()


# Global metrics store
_metrics = MetricsStore()


def get_metrics() -> MetricsStore:
    """Get the global metrics store."""
    return _metrics


# ── Convenience functions ──


def count_message(channel: str = "telegram") -> None:
    """Count an incoming message."""
    _metrics.increment("messages_total")
    _metrics.increment(f"messages_{channel}")


def count_booking_created() -> None:
    """Count a successful booking creation."""
    _metrics.increment("bookings_created")


def count_booking_cancelled() -> None:
    """Count a booking cancellation."""
    _metrics.increment("bookings_cancelled")


def count_ai_request() -> None:
    """Count an AI chat request."""
    _metrics.increment("ai_requests_total")


def count_ai_error() -> None:
    """Count an AI request error."""
    _metrics.increment("ai_errors_total")


def record_ai_latency(duration_ms: float) -> None:
    """Record AI response latency."""
    _metrics.record_timing("ai_latency_ms", duration_ms)


def count_voice_transcription() -> None:
    """Count a voice message transcription."""
    _metrics.increment("voice_transcriptions")


def log_metrics_summary() -> None:
    """Log a summary of current metrics."""
    snapshot = _metrics.snapshot()
    logger.info(
        "Metrics summary: uptime=%.0fs, messages=%d, bookings=%d, ai_requests=%d",
        snapshot["uptime_seconds"],
        snapshot["counters"].get("messages_total", 0),
        snapshot["counters"].get("bookings_created", 0),
        snapshot["counters"].get("ai_requests_total", 0),
    )
    ai_timing = snapshot["timings"].get("ai_latency_ms", {})
    if ai_timing.get("count", 0) > 0:
        logger.info(
            "AI latency: count=%d, avg=%.0fms, min=%.0fms, max=%.0fms",
            ai_timing["count"],
            ai_timing["avg_ms"],
            ai_timing["min_ms"],
            ai_timing["max_ms"],
        )
