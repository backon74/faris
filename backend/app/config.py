"""Settings from the environment or backend/.env. Model names and
thresholds are not here: they live in the settings table (Section 6)."""

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND = Path(__file__).resolve().parents[1]


def project_url(value: str) -> str:
    """Only https://<project-ref>.supabase.co. The Supabase dashboard also shows
    the address of the Data API, which ends in /rest/v1/ and has no sign-in."""
    parts = urlsplit(value.strip())
    return f"{parts.scheme}://{parts.netloc}" if parts.scheme and parts.netloc else value


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND / ".env", extra="ignore")

    database_url: str
    # https://<project-ref>.supabase.co, for verifying sign-in tokens.
    supabase_url: str
    deepinfra_api_key: str = ""
    # The same embedding model on Cloudflare, used when DeepInfra has no key.
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    anthropic_api_key: str = ""
    # ElevenLabs (speech). Without a key, /speech answers 503 and the web app
    # reads answers with the browser's voice.
    elevenlabs_api_key: str = ""
    elevenlabs_voice_en: str = ""
    elevenlabs_voice_ar: str = ""
    elevenlabs_stt_model: str = "scribe_v2"
    elevenlabs_tts_model: str = "eleven_multilingual_v2"
    # The role the API uses in Postgres. RLS is bypassed, but the table
    # rights of service_role still apply (audit_log stays read only).
    database_role: str = "service_role"
    cors_origins: list[str] = ["http://localhost:3000"]
    # Vercel preview and production addresses of the web app.
    cors_origin_regex: str | None = r"https://faris(-[a-z0-9-]+)?\.vercel\.app"

    @field_validator("supabase_url")
    @classmethod
    def only_the_project(cls, value: str) -> str:
        return project_url(value)


@lru_cache
def get_config() -> Config:
    return Config()
