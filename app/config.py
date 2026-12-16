"""All configuration in one place, validated at startup so bad values fail fast."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL

MIN_API_KEY_LENGTH = 32
PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Secrets and machine-specific values, read from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        env_ignore_empty=True,  # "KEY=" means "not set", not "empty string"
        extra="ignore",
        hide_input_in_errors=True,  # never print secret values in validation errors
    )

    environment: Literal["dev", "test", "prod"] = "dev"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    jobscout_api_key: SecretStr  # no default = required

    postgres_user: str = "jobscout"
    postgres_password: SecretStr
    postgres_db: str = "jobscout"
    postgres_host: str = "localhost"
    postgres_port: int = Field(default=5432, ge=1, le=65535)

    ollama_base_url: str = "http://localhost:11434"
    ollama_smart_model: str = "qwen2.5:7b"
    ollama_fast_model: str = "llama3.2:3b"

    tavily_api_key: SecretStr | None = None
    adzuna_app_id: str | None = None
    adzuna_app_key: SecretStr | None = None

    langfuse_public_key: str | None = None
    langfuse_secret_key: SecretStr | None = None
    langfuse_host: str = "https://cloud.langfuse.com"

    search_config_path: Path = PROJECT_ROOT / "config.yaml"
    health_timeout_s: float = Field(default=3.0, gt=0)

    @field_validator("jobscout_api_key")
    @classmethod
    def _api_key_long_enough(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < MIN_API_KEY_LENGTH:
            raise ValueError(f"must be at least {MIN_API_KEY_LENGTH} characters")
        return value

    @property
    def database_url(self) -> URL:
        """A URL object, so special characters in the password can't break it."""
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def adzuna_enabled(self) -> bool:
        return self.adzuna_app_id is not None and self.adzuna_app_key is not None

    @property
    def required_models(self) -> list[str]:
        return [self.ollama_smart_model, self.ollama_fast_model]


@lru_cache
def get_settings() -> Settings:
    """Read the environment once per process."""
    return Settings()  # type: ignore[call-arg]


class Company(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    domain: str = Field(pattern=r"^[a-z0-9.-]+\.[a-z]{2,}$")


class AtsWatchlist(BaseModel):
    model_config = ConfigDict(extra="forbid")

    greenhouse: list[str] = Field(default_factory=list)
    lever: list[str] = Field(default_factory=list)
    ashby: list[str] = Field(default_factory=list)


class SearchSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    titles: list[str] = Field(min_length=1)
    locations: list[str] = Field(min_length=1)
    country: str = Field(default="in", min_length=2, max_length=2)


class SearchConfig(BaseModel):
    """The shape of config.yaml. Unknown keys are rejected, so typos can't pass silently."""

    model_config = ConfigDict(extra="forbid")

    search: SearchSpec
    companies: list[Company] = Field(default_factory=list)
    ats: AtsWatchlist = Field(default_factory=AtsWatchlist)


def load_search_config(path: Path) -> SearchConfig:
    """safe_load never runs code hidden in the YAML; plain load can."""
    with path.open(encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return SearchConfig.model_validate(data)
