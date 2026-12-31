from pathlib import Path
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    SecretStr,
    TypeAdapter,
    field_validator,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import make_url

API_DIR = Path(__file__).resolve().parents[1]


class Budget(BaseModel):
    model_config = ConfigDict(extra="forbid")
    objectives: int = Field(2, ge=1, le=6)
    sources: int = Field(6, ge=1, le=30)
    chunks: int = Field(6, ge=1, le=24)
    additional: int = Field(1, ge=0, le=4)
    seconds: float = Field(180, gt=0, le=1200)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=API_DIR.parents[1] / ".env", extra="ignore", hide_input_in_errors=True
    )

    database_url: str = "sqlite:///researchhive.db"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    offline_mode: bool = False
    ollama_base_url: HttpUrl = HttpUrl("http://localhost:11434")
    ollama_cpu_only: bool = False
    llm_provider: Literal["mock", "ollama", "openai"] = "ollama"
    llm_base_url: HttpUrl = HttpUrl("https://api.openai.com/v1")
    llm_model: str = Field(default="qwen2.5:3b", min_length=1, max_length=128, pattern=r"^\S+$")
    llm_api_key: SecretStr | None = None
    llm_timeout_seconds: float = Field(90, gt=0, le=120)
    llm_max_retries: int = Field(2, ge=0, le=4)
    llm_max_tokens: int = Field(512, ge=1, le=8192)

    quick_budget: Budget = Budget()
    deep_budget: Budget = Budget(objectives=4, sources=15, chunks=12, additional=2, seconds=600)
    llm_context_tokens: int = Field(4096, ge=2048, le=32768)
    llm_concurrency: int = Field(1, ge=1, le=4)
    research_max_runs: int = Field(3, ge=1, le=8)

    web_provider: Literal["mock", "ddgs", "tavily"] = "ddgs"
    tavily_api_key: SecretStr | None = None
    tavily_depth: Literal["basic", "advanced"] = "basic"
    academic_provider: Literal["mock", "arxiv", "crossref", "free", "openalex", "both"] = "free"
    openalex_api_key: SecretStr | None = None
    arxiv_contact: str = Field("", max_length=200, pattern=r"^[ -~]*$")
    search_max_results: int = Field(5, ge=1, le=20)
    search_timeout_seconds: float = Field(12, gt=0, le=60)
    search_max_retries: int = Field(2, ge=0, le=3)
    embedding_provider: Literal["mock", "bge"] = "mock"
    embedding_device: Literal["cpu"] = "cpu"
    embedding_model: Literal["BAAI/bge-small-en-v1.5"] = "BAAI/bge-small-en-v1.5"
    embedding_batch_size: int = Field(16, ge=1, le=128)
    qdrant_path: Path = Path(".data/qdrant")
    chunk_size: int = Field(512, ge=4, le=512)
    chunk_overlap: int = Field(64, ge=0, le=509)
    retrieval_top_k: int = Field(5, ge=1, le=50)
    min_similarity: float = Field(0.2, ge=-1, le=1)
    max_pdf_mb: int = Field(10, ge=1, le=50)
    max_pdf_pages: int = Field(200, ge=1, le=500)

    @field_validator("qdrant_path")
    @classmethod
    def absolute_storage(cls, path: Path) -> Path:
        return (API_DIR / path).resolve()

    @model_validator(mode="after")
    def validate_retrieval(self) -> "Settings":
        if self.chunk_overlap >= self.chunk_size - 2:
            raise ValueError("Overlap must be smaller than the usable chunk size")
        return self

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
            if url.host not in {"localhost", "127.0.0.1", "[::1]"}:
                raise ValueError("CORS requires a loopback origin")
            if url.path != "/" or url.username or url.password or url.query or url.fragment:
                raise ValueError("Expected an HTTP(S) origin without a path or credentials")
            origins.append(str(url).rstrip("/"))
        return origins

    @model_validator(mode="after")
    def validate_provider(self) -> "Settings":
        if self.llm_provider == "ollama" and self.llm_max_tokens + 256 >= self.llm_context_tokens:
            raise ValueError("Reduce LLM_MAX_TOKENS to leave prompt space and 256 template tokens")
        local = self.ollama_base_url
        if (
            local.host not in {"localhost", "127.0.0.1", "[::1]"}
            or local.username
            or local.password
            or local.query
            or local.fragment
            or local.path != "/"
        ):
            raise ValueError("OLLAMA_BASE_URL must be a loopback origin")
        if self.llm_provider == "ollama" and self.llm_model not in {"qwen2.5:3b", "qwen2.5:7b"}:
            raise ValueError("Choose a local Qwen 2.5 model (3b or 7b)")
        if self.offline_mode and self.llm_provider == "openai":
            raise ValueError("Offline mode requires Ollama or mock")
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
