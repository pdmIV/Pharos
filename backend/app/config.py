from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore", env_ignore_empty=True)
    database_url: str = f"sqlite:///{(ROOT / 'data' / 'tos-monitor.db').as_posix()}"
    ai_enabled: bool = False
    seed_examples: bool = True
    llm_endpoint: str = ""
    llm_api_key: str = ""
    llm_model: str = ""
    llm_settings_revision: str = ""
    llm_timeout_seconds: float = Field(default=45, gt=0, le=120)
    llm_max_changes: int = Field(default=30, ge=1, le=100)
    llm_max_input_chars: int = Field(default=20000, ge=100, le=100000)
    llm_input_price_per_million: float | None = Field(default=None, ge=0)
    llm_output_price_per_million: float | None = Field(default=None, ge=0)
    trusted_policy_urls: list[str] = []

    @field_validator("llm_endpoint")
    @classmethod
    def safe_endpoint(cls, value: str) -> str:
        if value:
            parts = urlsplit(value)
            if not parts.hostname or parts.scheme not in ("http", "https") or parts.username or parts.password or parts.query or parts.fragment:
                raise ValueError("LLM_ENDPOINT must be an HTTP(S) URL without embedded credentials, query parameters or fragments.")
        return value
