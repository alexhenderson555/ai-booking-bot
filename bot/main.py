"""Bot entry point — initializes all components and starts polling or webhook."""

from __future__ import annotations

import asyncio
import logging
import random
import signal
import sys
from pathlib import Path

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.exceptions import (
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
    TelegramUnauthorizedError,
)
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# Add project root to path so `bot` package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.settings import settings
from bot.models.database import init_db, close_db
from bot.utils.config_loader import init_config
from bot.handlers import start, booking, catalog, faq, admin, ai_callbacks, voice, reviews
from bot.services.gcal_service import init_gcal
from bot.services.reminder_service import check_and_send_reminders
from bot.services.backup_service import create_db_backup
from bot.services.dashboard_service import start_dashboard_server
from bot.services.chat_history import create_history_store
from bot.services.ai_service import set_history_store
from bot.services import channel_delivery
from bot.services.sentry_service import init_sentry
from bot.services.metrics_service import log_metrics_summary
from bot.middlewares.rate_limit import RateLimitMiddleware, set_rate_limiter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s [%(funcName)s]: %(message)s",
)

if settings.log_format == "json":
    import json as _json

    class _JsonFormatter(logging.Formatter):
        def format(self, record: logging.LogRecord) -> str:
            obj = {
                "ts": self.formatTime(record, self.datefmt),
                "level": record.levelname,
                "logger": record.name,
                "func": record.funcName,
                "msg": record.getMessage(),
            }
            if record.exc_info and record.exc_info[1]:
                obj["exc"] = self.formatException(record.exc_info)
            return _json.dumps(obj, ensure_ascii=False)

    for _handler in logging.root.handlers:
        _handler.setFormatter(_JsonFormatter())

logger = logging.getLogger(__name__)


def _polling_backoff(attempt: int, base: float, cap: float) -> float:
    """Exponential backoff with full jitter, capped at `cap`. ``attempt`` starts at 1."""
    deterministic = min(base * (2 ** max(0, attempt - 1)), cap)
    return random.uniform(0, deterministic)


async def main() -> None:
    storage = None  # set before polling; used in shutdown
    history_store = None
    logger.info("Starting AI Booking Bot...")

    # 0. Initialize Sentry for error tracking (optional)
    init_sentry()

    # 1. Load salon config
    cfg = init_config(settings.config_path)
    logger.info("Loaded config for: %s", cfg.business.name)

    # 2. Initialize database
    await init_db()
    logger.info("Database initialized")

    # 3. Initialize Google Calendar (optional)
    gcal_ok = await init_gcal(
        settings.google_credentials_file,
        settings.google_calendar_id,
        auto_calendar_summary=cfg.business.name,
    )
    if gcal_ok:
        logger.info("Google Calendar connected")
    else:
        logger.info("Google Calendar not configured — running without it")

    # 4. Create bot and dispatcher
    proxy_url = settings.bot_proxy_url.strip()
    tg_timeout = settings.telegram_http_timeout
    if proxy_url:
        session = AiohttpSession(proxy=proxy_url, timeout=tg_timeout)
        logger.info("Using outbound proxy: %s (HTTP timeout %.0fs)", proxy_url, tg_timeout)
    else:
        session = AiohttpSession(timeout=tg_timeout)
        logger.info("Outbound proxy is disabled (HTTP timeout %.0fs)", tg_timeout)
    bot = Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(parse_mode="Markdown"),
        session=session,
    )

    redis_url = settings.redis_url.strip()
    if redis_url:
        storage = RedisStorage.from_url(redis_url)
        logger.info("FSM storage: Redis (safe for multiple bot processes)")
    else:
        storage = MemoryStorage()
        logger.info("FSM storage: in-memory (single process; set REDIS_URL for multi-worker)")

    dp = Dispatcher(storage=storage)
    rate_limiter = RateLimitMiddleware()
    dp.message.middleware(rate_limiter)
    set_rate_limiter(rate_limiter)

    history_store = await create_history_store()
    set_history_store(history_store)

    # 5. Set bot reference for admin notifications + доставка в Telegram
    admin.set_bot(bot)
    channel_delivery.configure(telegram_bot=bot)

    # 6. Register routers (order matters: specific handlers first, fallback last)
    dp.include_router(start.router)
    dp.include_router(admin.router)
    dp.include_router(ai_callbacks.router)  # AI inline button callbacks
    dp.include_router(voice.router)  # Voice message handler
    dp.include_router(reviews.router)  # Post-visit review callbacks
    dp.include_router(booking.router)
    dp.include_router(catalog.router)
    dp.include_router(faq.router)  # Catch-all, must be last

    # 7. Set up reminder scheduler
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        check_and_send_reminders,
        "interval",
        minutes=5,
        args=[bot],
    )
    scheduler.add_job(
        create_db_backup,
        "cron",
        hour=3,
        minute=30,
    )
    scheduler.add_job(
        log_metrics_summary,
        "interval",
        hours=1,
    )
    scheduler.start()
    logger.info("Schedulers started: reminders every 5 min, backups daily at 03:30, metrics hourly")

    dashboard_runtime = await start_dashboard_server()

    # Choose between webhook and polling mode
    webhook_url = settings.webhook_url.strip()

    if webhook_url:
        # ── Webhook mode (faster, lower resource usage) ──
        logger.info("Starting in webhook mode: %s", webhook_url)

        # Set up webhook with Telegram
        webhook_path = settings.webhook_path
        secret_token = settings.webhook_secret.strip() or None

        await bot.set_webhook(
            url=webhook_url,
            secret_token=secret_token,
            drop_pending_updates=True,
        )
        logger.info("Webhook registered with Telegram")

        # Create aiohttp app for webhook
        app = web.Application()
        webhook_handler = SimpleRequestHandler(
            dispatcher=dp,
            bot=bot,
            secret_token=secret_token,
        )
        webhook_handler.register(app, path=webhook_path)
        setup_application(app, dp, bot=bot)

        # Run webhook server on the dashboard port + 1 (or use a different port)
        webhook_port = settings.admin_dashboard_port + 1
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, settings.admin_dashboard_host, webhook_port)
        await site.start()
        logger.info("Webhook server running on http://%s:%d%s",
                    settings.admin_dashboard_host, webhook_port, webhook_path)

        tasks: list[asyncio.Task[None]] = []
    else:
        # ── Polling mode (default) ──
        max_retries = settings.telegram_polling_max_retries
        base_delay = settings.telegram_polling_retry_base_delay
        max_delay = settings.telegram_polling_retry_max_delay

        async def run_telegram_polling() -> None:
            """Poll Telegram with classified error handling and bounded retries.

            - ``TelegramUnauthorizedError`` → stop immediately (bad token, retrying won't help).
            - ``TelegramRetryAfter`` → sleep exactly the duration Telegram requested, no penalty.
            - Network / server errors → exponential backoff with jitter, counted against max_retries.
            - Anything else → logged with traceback, same bounded retry path.

            The retry counter resets after 60s of uptime so rare transient issues
            don't accumulate toward the limit over long-running processes.
            """
            attempts = 0
            loop = asyncio.get_running_loop()
            while True:
                started_at = loop.time()
                reason: str
                try:
                    await dp.start_polling(bot, polling_timeout=60)
                    return
                except TelegramUnauthorizedError:
                    logger.critical(
                        "Telegram rejected bot token (401) — check TELEGRAM_BOT_TOKEN. Exiting."
                    )
                    raise
                except TelegramRetryAfter as e:
                    wait = float(getattr(e, "retry_after", base_delay))
                    logger.warning("Telegram flood control: sleeping %.0fs as requested", wait)
                    await asyncio.sleep(wait)
                    continue
                except (TelegramNetworkError, TelegramServerError) as e:
                    reason = f"{type(e).__name__}: {e}"
                    logger.warning("Telegram transport issue: %s", reason)
                except Exception as e:  # noqa: BLE001 — classified above; last-resort bucket
                    reason = f"{type(e).__name__}: {e}"
                    logger.exception("Unexpected polling error")

                if loop.time() - started_at > 60:
                    attempts = 0
                attempts += 1

                if max_retries and attempts > max_retries:
                    logger.critical(
                        "Polling failed %d times in a row — giving up (%s)",
                        attempts - 1,
                        reason,
                    )
                    raise RuntimeError(
                        f"Telegram polling failed after {max_retries} retries: {reason}"
                    )

                delay = _polling_backoff(attempts, base_delay, max_delay)
                logger.warning(
                    "Polling retry %d/%s in %.1fs (%s)",
                    attempts,
                    max_retries or "∞",
                    delay,
                    reason,
                )
                await asyncio.sleep(delay)

        tasks: list[asyncio.Task[None]] = [asyncio.create_task(run_telegram_polling())]

    if settings.vk_group_token.strip():
        from bot.channels.vk_runner import run_vk_bot

        tasks.append(asyncio.create_task(run_vk_bot()))
    if settings.max_bot_token.strip():
        from bot.channels.max_runner import run_max_bot

        tasks.append(asyncio.create_task(run_max_bot()))

    # 8. Telegram + опционально VK и MAX
    mode_label = "webhook" if webhook_url else "polling"
    logger.info("Bot is running in %s mode! Press Ctrl+C to stop.", mode_label)

    # Graceful shutdown via signals
    shutdown_event = asyncio.Event()
    loop = asyncio.get_running_loop()

    def _signal_handler() -> None:
        logger.info("Received shutdown signal, stopping…")
        shutdown_event.set()
        for t in tasks:
            t.cancel()

    try:
        loop.add_signal_handler(signal.SIGTERM, _signal_handler)
        loop.add_signal_handler(signal.SIGINT, _signal_handler)
    except NotImplementedError:
        # Windows: add_signal_handler is not supported; KeyboardInterrupt
        # from Ctrl+C will naturally trigger the finally block.
        pass

    try:
        if tasks:
            await asyncio.gather(*tasks)
        else:
            # Webhook mode — just wait for shutdown signal
            await shutdown_event.wait()
    except asyncio.CancelledError:
        logger.info("Tasks cancelled, shutting down…")
    finally:
        scheduler.shutdown()
        if webhook_url:
            await bot.delete_webhook()
            logger.info("Webhook deleted")
        if dashboard_runtime:
            runner, _site = dashboard_runtime
            await runner.cleanup()
        await close_db()
        if history_store is not None:
            try:
                await history_store.close()
            except Exception:
                logger.exception("Failed to close chat history store")
        if storage is not None:
            try:
                await storage.close()
            except Exception:
                logger.exception("Failed to close FSM storage")
        await bot.session.close()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    # Proactor + aiohttp к api.telegram.org иногда даёт WinError 121 / таймауты; Selector чаще стабилен.
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(main())
