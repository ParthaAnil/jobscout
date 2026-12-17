"""Fake settings for tests. Tests never read the real .env."""

from pathlib import Path
from typing import Any

from app.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[1]
TEST_API_KEY = "test-api-key-" + "x" * 40


def make_settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "environment": "test",
        "jobscout_api_key": TEST_API_KEY,
        "postgres_password": "test-password",
        "ollama_base_url": "http://ollama.test",
        "search_config_path": REPO_ROOT / "config.yaml",
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)
