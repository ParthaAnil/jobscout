from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings, load_search_config
from tests.helpers import REPO_ROOT, make_settings

TAVILY_ADAPTERS = 5  # naukri, foundit, indeed, career_sites, open_web
TAVILY_BUDGET_PER_RUN = 10


def test_database_url_uses_async_driver_and_settings() -> None:
    url = make_settings(postgres_host="db", postgres_port=5433).database_url
    assert url.drivername == "postgresql+asyncpg"
    assert (url.host, url.port, url.database) == ("db", 5433, "jobscout")


def test_secrets_do_not_appear_in_repr() -> None:
    text = repr(make_settings())
    assert "test-password" not in text
    assert "test-api-key" not in text


def test_short_api_key_is_rejected_without_echoing_it() -> None:
    with pytest.raises(ValidationError, match="at least 32 characters") as exc_info:
        make_settings(jobscout_api_key="too-short")
    assert "too-short" not in str(exc_info.value)


def test_missing_api_key_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JOBSCOUT_API_KEY", raising=False)
    with pytest.raises(ValidationError, match="jobscout_api_key"):
        Settings(_env_file=None, postgres_password="test-password")


def test_empty_env_value_counts_as_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "")
    assert make_settings().tavily_api_key is None


def test_adzuna_is_enabled_only_with_both_keys() -> None:
    assert not make_settings().adzuna_enabled
    assert not make_settings(adzuna_app_id="id").adzuna_enabled
    assert make_settings(adzuna_app_id="id", adzuna_app_key="key").adzuna_enabled


def test_repo_config_yaml_is_valid_and_within_tavily_budget() -> None:
    config = load_search_config(REPO_ROOT / "config.yaml")
    searches = len(config.search.titles) * len(config.search.locations) * TAVILY_ADAPTERS
    assert searches <= TAVILY_BUDGET_PER_RUN


def test_unknown_config_key_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "config.yaml"
    path.write_text(
        "search:\n  titles: [Python Developer]\n  locations: [Kochi]\n  tittles: [typo]\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError, match="tittles"):
        load_search_config(path)


def test_empty_title_list_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "config.yaml"
    path.write_text("search:\n  titles: []\n  locations: [Kochi]\n", encoding="utf-8")
    with pytest.raises(ValidationError):
        load_search_config(path)
