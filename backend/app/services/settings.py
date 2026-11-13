"""Local model preferences; responses never include the saved credential."""
import json
import os
import tempfile
import threading
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from app.config import Settings

OPENAI_ENDPOINT = "https://api.openai.com/v1/chat/completions"


def origin(endpoint: str) -> tuple:
    url = urlsplit(endpoint)
    return url.scheme, url.hostname, url.port or (443 if url.scheme == "https" else 80)


def is_configured(settings: Settings) -> bool:
    return bool(settings.ai_enabled and settings.llm_endpoint and settings.llm_model and
                (urlsplit(settings.llm_endpoint).hostname != "api.openai.com" or settings.llm_api_key))


class LLMSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    enabled: bool
    endpoint: str = Field(max_length=2000)
    model: str = Field(max_length=200)
    api_key: SecretStr | None = None
    clear_api_key: bool = False

    @field_validator("endpoint")
    @classmethod
    def valid_endpoint(cls, value: str) -> str:
        Settings.safe_endpoint(value)
        url = urlsplit(value)
        if value and url.scheme == "http" and url.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise ValueError("Remote API endpoints must use HTTPS.")
        _ = url.port
        return value

    @field_validator("model")
    @classmethod
    def valid_model(cls, value: str) -> str:
        if any(c.isspace() for c in value):
            raise ValueError("Model IDs cannot contain whitespace.")
        return value

    @model_validator(mode="after")
    def coherent(self):
        if self.clear_api_key and self.api_key and self.api_key.get_secret_value().strip():
            raise ValueError("Choose either a replacement key or removal of the existing key.")
        if self.enabled and (not self.model or not self.endpoint):
            raise ValueError("Enter a model ID and endpoint before enabling AI.")
        if self.api_key and (len(self.api_key.get_secret_value()) > 1000 or any(c.isspace() for c in self.api_key.get_secret_value().strip())):
            raise ValueError("The API key must be a single value without whitespace.")
        return self


class LLMSettingsView(BaseModel):
    enabled: bool
    endpoint: str
    model: str
    api_key_configured: bool
    ready: bool


class SettingsStore:
    def __init__(self, initial: Settings, path: Path | None):
        self._lock = threading.RLock()
        self.path = path
        self._current = initial.model_copy(deep=True)
        if path and path.exists():
            try:
                saved = json.loads(path.read_text(encoding="utf-8"))
                allowed = {"ai_enabled", "llm_endpoint", "llm_model", "llm_api_key", "llm_settings_revision"}
                if not isinstance(saved, dict) or set(saved) != allowed:
                    raise ValueError("Invalid settings fields")
                candidate = Settings(_env_file=None, **(initial.model_dump() | saved))
                LLMSettingsUpdate(enabled=candidate.ai_enabled, endpoint=candidate.llm_endpoint, model=candidate.llm_model)
                self._current = candidate
            except (ValueError, OSError, TypeError):
                raise ValueError("Saved model settings could not be loaded. Check the local settings file.") from None

    def snapshot(self) -> Settings:
        with self._lock:
            return self._current.model_copy(deep=True)

    def view(self) -> LLMSettingsView:
        s = self.snapshot()
        return LLMSettingsView(enabled=s.ai_enabled, endpoint=s.llm_endpoint, model=s.llm_model,
                               api_key_configured=bool(s.llm_api_key), ready=is_configured(s))

    def save(self, update: LLMSettingsUpdate) -> LLMSettingsView:
        with self._lock:
            current = self._current
            replacement = update.api_key.get_secret_value().strip() if update.api_key else ""
            if current.llm_api_key and origin(current.llm_endpoint) != origin(update.endpoint) and not (replacement or update.clear_api_key):
                raise ValueError("Replace or remove the saved API key when switching API origins.")
            key = "" if update.clear_api_key else replacement or current.llm_api_key
            if update.enabled and urlsplit(update.endpoint).hostname == "api.openai.com" and not key:
                raise ValueError("Enter an OpenAI API key before enabling AI.")
            saved = {"ai_enabled": update.enabled, "llm_endpoint": update.endpoint,
                     "llm_model": update.model, "llm_api_key": key, "llm_settings_revision": uuid.uuid4().hex}
            candidate = Settings(_env_file=None, **(current.model_dump() | saved))
            if self.path:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                temporary = None
                try:
                    descriptor, temporary = tempfile.mkstemp(prefix=".llm-settings-", suffix=".tmp", dir=self.path.parent)
                    # mkstemp creates owner-only files on POSIX; replacement is atomic.
                    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
                        json.dump(saved, stream, indent=2)
                        stream.flush()
                        os.fsync(stream.fileno())
                    os.replace(temporary, self.path)
                except OSError:
                    raise ValueError("Model settings could not be saved. Check write access to the local data directory.") from None
                finally:
                    if temporary and os.path.exists(temporary):
                        os.unlink(temporary)
            # In-flight analyses retain a complete configuration snapshot.
            self._current = candidate
            return self.view()
