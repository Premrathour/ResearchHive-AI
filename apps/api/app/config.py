from pathlib import Path
from typing import Literal

from pydantic import Field, HttpUrl, SecretStr, TypeAdapter, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

API_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=API_DIR.parents[1] / ".env", extra="ignore", hide_input_in_errors=True
    )

    database_url: str = "sqlite:///researchhive.db"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    llm_provider: Literal["mock", "openai"] = "mock"
    llm_base_url: HttpUrl = HttpUrl("https://api.openai.com/v1")
    llm_model: str = Field(default="gpt-4o-mini", min_length=1, max_length=128, pattern=r"^\S+$")
    llm_api_key: SecretStr | None = None
    llm_timeout_seconds: float = Field(15, gt=0, le=120)
    llm_max_retries: int = Field(2, ge=0, le=4)
    llm_max_tokens: int = Field(512, ge=1, le=8192)

    @field_validator("database_url")
    @classmethod
    def sqlite_only(cls, value: str) -> str:
        if not value.startswith("sqlite:///"):
            raise ValueError("Use sqlite:/// followed by a database path")
        url = make_url(value)
        if not url.database or url.query:
            raise ValueError("Expected a SQLite file path or :memory:")
        if url.database != ":memory:":
            url = url.set(database=str((API_DIR / url.database).resolve()))
        return str(url)

    @field_validator("cors_origins")
    @classmethod
    def validate_origins(cls, values: list[str]) -> list[str]:
        origins = []
        for value in values:
            url = TypeAdapter(HttpUrl).validate_python(value)
            if url.path != "/" or url.username or url.password or url.query or url.fragment:
                raise ValueError("Expected an HTTP(S) origin without a path or credentials")
            origins.append(str(url).rstrip("/"))
        return origins

    @model_validator(mode="after")
    def validate_provider(self) -> "Settings":
        url = self.llm_base_url
        if url.username or url.password or url.query or url.fragment:
            raise ValueError("LLM_BASE_URL must not contain credentials, query or fragment")
        if url.scheme != "https" and url.host not in {"localhost", "127.0.0.1", "[::1]"}:
            raise ValueError("Use HTTPS for remote providers")
        if self.llm_provider == "openai":
            key = self.llm_api_key.get_secret_value().strip() if self.llm_api_key else ""
            if not key:
                raise ValueError("LLM_API_KEY is required in openai mode")
            if not key.isascii() or not key.isprintable():
                raise ValueError("Invalid LLM_API_KEY format")
        return self
