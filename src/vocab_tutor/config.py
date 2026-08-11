"""Load configuration from the environment (.env)."""

from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def _get(name: str, default: str | None = None, required: bool = False) -> str:
    value = os.getenv(name, default)
    if required and not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value or ""


@dataclass(frozen=True)
class Config:
    telegram_bot_token: str
    bot_password: str
    openai_api_key: str
    openai_model_generate: str
    openai_model_check: str
    openai_model_pregen: str   # cold path (batch pre-generation) — can be cheaper/slower
    db_path: str
    default_language: str
    daily_session_limit: int
    reminder_time: str  # "HH:MM"
    timezone: str
    # HTTP API (second entry point): session storage and token signing.
    redis_url: str          # empty → in-memory SessionStore
    auth_secret: str        # empty → derived from bot_password
    auth_token_ttl: int     # API token lifetime, seconds

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            telegram_bot_token=_get("TELEGRAM_BOT_TOKEN", required=True),
            bot_password=_get("BOT_PASSWORD", required=True),
            openai_api_key=_get("OPENAI_API_KEY", required=True),
            openai_model_generate=_get("OPENAI_MODEL_GENERATE", "gpt-4o-mini"),
            openai_model_check=_get("OPENAI_MODEL_CHECK", "gpt-4o-mini"),
            # By default batch pre-generation uses the same model as generate.
            openai_model_pregen=(_get("OPENAI_MODEL_PREGEN", "")
                                 or _get("OPENAI_MODEL_GENERATE", "gpt-4o-mini")),
            db_path=_get("DB_PATH", "vocab.db"),
            default_language=_get("DEFAULT_LANGUAGE", "es"),
            daily_session_limit=int(_get("DAILY_SESSION_LIMIT", "25")),
            reminder_time=_get("REMINDER_TIME", "09:00"),
            timezone=_get("TIMEZONE", "Europe/Madrid"),
            redis_url=_get("REDIS_URL", ""),
            auth_secret=_get("AUTH_SECRET", ""),
            auth_token_ttl=int(_get("AUTH_TOKEN_TTL", str(30 * 24 * 3600))),
        )
