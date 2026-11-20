import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]

# ENV_FILE=.env.production to use the prod file. real env vars always win over the file
ENV_FILE = os.environ.get("ENV_FILE", ".env")


# https://docs.pydantic.dev/latest/concepts/pydantic_settings/
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ENV_FILE, extra="ignore")

    api_base_url: str = "http://localhost:8000"
    allowed_origins_pattern: str = r"^(chrome-extension://.*|http://localhost(:\d+)?)$"
    database_url: str = f"sqlite:///{BACKEND_DIR / 'financebro.db'}"

    llm_provider: str = "mock"  # mock, groq or gemini. mock = template nudges, no key needed
    llm_fallback_provider: str = ""  # "gemini" to fall back to it when groq fails
    nudge_timeout_seconds: float = 8.0
    groq_api_key: str = ""
    # https://console.groq.com/docs/models
    groq_nudge_model: str = "openai/gpt-oss-120b"
    groq_receipt_model: str = "openai/gpt-oss-20b"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.6-flash"

    google_client_id: str = ""
    google_client_secret: str = ""
    # read only, we can't send or delete anything: https://developers.google.com/workspace/gmail/api/auth/scopes
    gmail_scopes: list[str] = ["https://www.googleapis.com/auth/gmail.readonly"]
    gmail_search_query: str = "from:amazon.com subject:(order OR ordered)"
    gmail_max_emails_per_sync: int = 60
    gmail_seconds_between_emails: float = 3.0  # groq free tier is ~30 requests/min
    gmail_sync_hour_of_day: int = 6
    run_daily_gmail_sync: bool = True

    token_encryption_key: str = ""

    @property
    def google_redirect_url(self):
        return f"{self.api_base_url}/v1/gmail/callback"


@lru_cache
def get_settings():
    return Settings()
