"""Settings from the environment or backend/.env. Model names and
thresholds are not here: they live in the settings table (Section 6)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND = Path(__file__).resolve().parents[1]


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND / ".env", extra="ignore")

    database_url: str
    # https://<project-ref>.supabase.co, for verifying sign-in tokens.
    supabase_url: str
    deepinfra_api_key: str = ""
    anthropic_api_key: str = ""
    # The role the API uses in Postgres. RLS is bypassed, but the table
    # rights of service_role still apply (audit_log stays read only).
    database_role: str = "service_role"
    cors_origins: list[str] = ["http://localhost:3000"]
    # Vercel preview and production addresses of the web app.
    cors_origin_regex: str | None = r"https://faris(-[a-z0-9-]+)?\.vercel\.app"


@lru_cache
def get_config() -> Config:
    return Config()
