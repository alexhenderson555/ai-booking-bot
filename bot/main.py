"""Bot entry point — initializes all components and starts polling."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.fsm.storage.memory import MemoryStorage
from apscheduler.schedulers.asyncio import AsyncIOScheduler

# Add project root to path so `bot` package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bot.settings import settings
from bot.models.database import init_db, close_db
from bot.utils.config_loader import init_config
from bot.handlers import start, booking, catalog, faq, admin
from bot.services.gcal_service import init_gcal
from bot.services.reminder_service import check_and_send_reminders
from bot.services.backup_service import create_db_backup
from bot.services.dashboard_service import start_dashboard_server

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


async def main() -> None:
    logger.info("Starting AI Booking Bot...")

    # 1. Load salon config
    cfg = init_config(settings.config_path)
    logger.info("Loaded config for: %s", cfg.business.name)

    # 2. Initialize database
    await init_db()
    logger.info("Database initialized")

    # 3. Initialize Google Calendar (optional)
    gcal_ok = await init_gcal(settings.google_credentials_file, settings.google_calendar_id)
    if gcal_ok:
        logger.info("Google Calendar connected")
    else:
        logger.info("Google Calendar not configured — running without it")

    # 4. Create bot and dispatcher
    proxy_url = os.getenv("BOT_PROXY_URL", "").strip()
    if proxy_url:
        session = AiohttpSession(proxy=proxy_url)
        logger.info("Using outbound proxy: %s", proxy_url)
    else:
        session = AiohttpSession()
        logger.info("Outbound proxy is disabled")
    bot = Bot(
        token=settings.telegram_bot_token,
        default=DefaultBotProperties(parse_mode="Markdown"),
        session=session,
    )
    dp = Dispatcher(storage=MemoryStorage())

    # 5. Set bot reference for admin notifications
    admin.set_bot(bot)

    # 6. Register routers (order matters: specific handlers first, fallback last)
    dp.include_router(start.router)
    dp.include_router(admin.router)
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
    scheduler.start()
    logger.info("Schedulers started: reminders every 5 min, backups daily at 03:30")

    dashboard_runtime = await start_dashboard_server()

    # 8. Start polling (auto-retry on transient network failures)
    logger.info("Bot is running! Press Ctrl+C to stop.")
    try:
        while True:
            try:
                await dp.start_polling(bot, polling_timeout=60)
                break
            except Exception:
                logger.exception("Polling failed due to network error, retrying in 5 seconds")
                await asyncio.sleep(5)
    finally:
        scheduler.shutdown()
        if dashboard_runtime:
            runner, _site = dashboard_runtime
            await runner.cleanup()
        await close_db()
        await bot.session.close()
        logger.info("Bot stopped.")


if __name__ == "__main__":
    asyncio.run(main())
