"""Sentry integration for error tracking and performance monitoring."""

from __future__ import annotations

import logging
from bot.settings import settings

logger = logging.getLogger(__name__)

_initialized = False


def init_sentry() -> bool:
    """Initialize Sentry SDK if DSN is configured.

    Returns True if Sentry was initialized successfully.
    """
    global _initialized

    if _initialized:
        return True

    dsn = settings.sentry_dsn.strip()
    if not dsn:
        logger.info("Sentry DSN not configured, error tracking disabled")
        return False

    try:
        import sentry_sdk
        from sentry_sdk.integrations.aiohttp import AioHttpIntegration
        from sentry_sdk.integrations.logging import LoggingIntegration

        sentry_sdk.init(
            dsn=dsn,
            environment=settings.sentry_environment,
            # Capture INFO and above as breadcrumbs, ERROR and above as events
            integrations=[
                LoggingIntegration(
                    level=logging.INFO,
                    event_level=logging.ERROR,
                ),
                AioHttpIntegration(),
            ],
            # Set traces_sample_rate to 1.0 to capture 100% of transactions for performance monitoring.
            # Adjust in production for high-volume apps.
            traces_sample_rate=0.1,
            # Set profiles_sample_rate to profile a sample of transactions
            profiles_sample_rate=0.1,
            # Send PII like user IDs (telegram_id)
            send_default_pii=True,
        )
        _initialized = True
        logger.info("Sentry initialized: %s", settings.sentry_environment)
        return True

    except ImportError:
        logger.warning("sentry-sdk not installed, error tracking disabled")
        return False
    except Exception:
        logger.exception("Failed to initialize Sentry")
        return False


def capture_exception(exc: Exception | None = None) -> None:
    """Capture an exception in Sentry (if initialized)."""
    if not _initialized:
        return
    try:
        import sentry_sdk
        sentry_sdk.capture_exception(exc)
    except Exception:
        pass


def set_user(telegram_id: int, username: str | None = None) -> None:
    """Set user context for Sentry events."""
    if not _initialized:
        return
    try:
        import sentry_sdk
        sentry_sdk.set_user({
            "id": str(telegram_id),
            "username": username,
        })
    except Exception:
        pass


def add_breadcrumb(message: str, category: str = "info", data: dict | None = None) -> None:
    """Add a breadcrumb for debugging context."""
    if not _initialized:
        return
    try:
        import sentry_sdk
        sentry_sdk.add_breadcrumb(
            message=message,
            category=category,
            data=data or {},
        )
    except Exception:
        pass
