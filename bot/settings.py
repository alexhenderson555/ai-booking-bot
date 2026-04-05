"""Application settings loaded from environment variables."""

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Telegram
    telegram_bot_token: str
    admin_chat_id: int

    # AI Provider (OpenAI-compatible: OpenAI, Groq, Google Gemini, Ollama …)
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    # Google Calendar (optional)
    google_credentials_file: str = "config/credentials.json"
    google_calendar_id: str = "primary"

    # General
    timezone: str = "Europe/Moscow"
    database_url: str = "sqlite+aiosqlite:///data/bookings.db"
    config_path: str = "config/salon.yaml"
    cancellation_cutoff_hours: int = 2
    admin_dashboard_host: str = "127.0.0.1"
    admin_dashboard_port: int = 8787
    admin_dashboard_token: str = ""
    self_booking_token: str = ""

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()  # type: ignore[call-arg]
