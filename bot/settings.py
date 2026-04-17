"""Application settings loaded from environment variables."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Telegram
    telegram_bot_token: str
    admin_chat_id: int
    # Исходящий HTTP(S) прокси для Telegram API (локальный Clash/Hiddify и т.д.) — см. .env.example
    bot_proxy_url: str = ""
    # Таймаут HTTP к api.telegram.org (сек). Через прокси из РФ лучше 90–120; иначе sendMessage/getUpdates могут обрываться.
    telegram_http_timeout: float = 90.0
    # Таймаут запросов к LLM (OpenAI-compatible). Цепочка: прокси → провайдер.
    openai_http_timeout: float = 35.0

    # ВКонтакте (сообщество, longpoll). Пусто — не запускать.
    vk_group_token: str = ""
    # Мессенджер MAX (dev.max.ru). Пусто — не запускать.
    max_bot_token: str = ""

    # AI Provider (OpenAI-compatible: OpenRouter, Groq, Google Gemini, OpenAI, Ollama, …)
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    # openai = AsyncOpenAI chat.completions; anthropic = Anthropic /v1/messages (часть прокси только так)
    ai_api_style: str = "openai"
    # Groq: можно задать auto — см. bot.services.ai_service.effective_openai_model
    openai_model: str = "gpt-4o-mini"
    # Только для OpenRouter (опционально, для атрибуции в openrouter.ai)
    openrouter_http_referer: str = ""
    openrouter_app_title: str = ""

    # Google Calendar (optional)
    google_credentials_file: str = "config/credentials.json"
    google_calendar_id: str = "primary"

    # General
    timezone: str = "Europe/Moscow"
    database_url: str = "sqlite+aiosqlite:///data/bookings.db"
    # Ежедневные копии в data/backups/; оставляем последние N файлов bookings-*.db (0 = не удалять)
    backup_keep_count: int = 30
    # FSM: leave empty for in-memory (single process). Set for multiple workers / restarts.
    # Example: redis://localhost:6379/0  or  redis://redis:6379/0 in Docker Compose
    redis_url: str = ""
    config_path: str = "config/salon.yaml"
    cancellation_cutoff_hours: int = 2
    admin_dashboard_host: str = "127.0.0.1"
    admin_dashboard_port: int = 8787
    admin_dashboard_token: str = ""
    self_booking_token: str = ""
    # Демо-чат на лендинге (POST /api/v1/demo-chat). Без записи в БД; нужен OPENAI_API_KEY.
    demo_chat_secret: str = ""
    # Для CORS с лендинга на другом домене, например https://your-site.pages.dev
    demo_chat_cors_origin: str = "*"
    # Базовый URL API для tools/sync_landing_demo.py → demo-chat.local.js (бот не читает напрямую)
    demo_chat_api_base: str = "http://127.0.0.1:8787"

    # Structured logging: "text" (default) or "json" (for production / log aggregation)
    log_format: str = "text"

    # YooKassa — онлайн-депозит (опционально). В ЛК YooKassa укажите webhook URL: POST /api/v1/payments/yookassa
    yookassa_shop_id: str = ""
    yookassa_secret_key: str = ""
    yookassa_return_url: str = ""  # redirect после оплаты (HTTPS), например страница «Спасибо» на вашем сайте

    # Webhook mode (instead of polling). Set to a public HTTPS URL where Telegram can reach the bot.
    # Example: https://api.yourdomain.com/webhook/telegram
    # Leave empty to use polling (default).
    webhook_url: str = ""
    webhook_path: str = "/webhook/telegram"
    webhook_secret: str = ""  # Optional token for Telegram to verify webhook requests

    # Polling resilience: 0 = retry forever; N = give up after N consecutive failures.
    # Counter resets after 60s of successful uptime (so rare transient issues don't exhaust it).
    telegram_polling_max_retries: int = 30
    telegram_polling_retry_base_delay: float = 5.0   # seconds (doubles each retry, capped below)
    telegram_polling_retry_max_delay: float = 300.0  # seconds (hard ceiling for backoff)

    # Markdown: база знаний для демо-чата на лендинге (B2B о продукте). Не путать с salon.yaml для TG.
    landing_demo_knowledge_file: str = "docs/knowledge_bases/LANDING_B2B_DEMO.md"
    # Контакт команды в TG для демо-чата (постобработка «**Telegram** на странице» → markdown-ссылка)
    landing_demo_telegram_url: str = "https://t.me/alexhenderson"

    # Sentry error tracking (optional). Get DSN from sentry.io project settings.
    sentry_dsn: str = ""
    # Environment tag for Sentry (e.g., "production", "staging")
    sentry_environment: str = "production"

    # REG_RU_FTP_* и прочие локальные ключи (upload_landing_ftp.py) не читает бот — игнорируем лишнее из .env
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()  # type: ignore[call-arg]
