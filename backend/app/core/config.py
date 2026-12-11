import secrets
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Values come from environment variables or the .env file in the project folder."""

    model_config = SettingsConfigDict(env_file=PROJECT_DIR / ".env", extra="ignore")

    database_url: str = ""
    postgres_user: str = "somp"
    postgres_password: str = "somp_password"
    postgres_db: str = "somp"
    postgres_host: str = "localhost"
    postgres_port: int = 5432

    secret_key: str = Field(default_factory=lambda: secrets.token_hex(32))
    access_token_hours: int = 24
    admin_email: str = "admin@example.com"
    admin_password: str = ""
    app_url: str = "http://localhost:8000"

    resend_api_key: str = ""
    email_from: str = "SOMP <onboarding@resend.dev>"
    email_test_recipient: str = ""

    google_maps_api_key: str = ""
    google_maps_map_id: str = "DEMO_MAP_ID"
    weather_api_key: str = ""

    # AI services. Leave the keys empty and the AI parts simply say they are not set up.
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_api_style: str = "interactions"  # or "generatecontent" (the older style, still supported)
    gemini_api_revision: str = "2026-05-20"
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"
    groq_base_url: str = "https://api.groq.com/openai/v1"

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            url = self.database_url
            for prefix in ("postgres://", "postgresql://"):
                if url.startswith(prefix):
                    return "postgresql+psycopg2://" + url[len(prefix):]
            return url
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
