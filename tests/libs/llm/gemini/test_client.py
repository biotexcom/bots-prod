from __future__ import annotations

import os
from unittest.mock import MagicMock

import pytest

from libs.core.config import Settings
from libs.llm.gemini.client import (
    _RETRY_OPTIONS,
    REVIEW_SEMAPHORE,
    build_gemini_client,
)

_CLIENT_TARGET = "libs.llm.gemini.client.genai.Client"


def _settings(**over: object) -> Settings:
    base: dict[str, object] = {
        "bot_token": "x",
        "database_url": "postgresql://localhost/test",
        "debug": True,
        "gemini_project": "proj",
        "google_application_credentials": "/tmp/sa.json",
        "_env_file": None,
    }
    base.update(over)
    return Settings(**base)  # type: ignore[arg-type]


def test_build_client_passes_vertex_args(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}
    monkeypatch.setattr(
        _CLIENT_TARGET,
        lambda **kw: captured.update(kw) or MagicMock(),
    )
    build_gemini_client(_settings(gemini_location="global"))
    assert captured["vertexai"] is True
    assert captured["project"] == "proj"
    assert captured["location"] == "global"


def test_build_client_sets_native_retry_and_credentials_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The native SDK retry is the ONLY reason review.py does not stamina-retry
    # transient 5xx — assert it is actually wired, plus the ADC env var.
    captured: dict[str, object] = {}
    monkeypatch.setattr(
        _CLIENT_TARGET,
        lambda **kw: captured.update(kw) or MagicMock(),
    )
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "sentinel")
    build_gemini_client(_settings(google_application_credentials="/tmp/sa.json"))
    assert getattr(captured["http_options"], "retry_options") is _RETRY_OPTIONS  # noqa: B009
    assert os.environ["GOOGLE_APPLICATION_CREDENTIALS"] == "/tmp/sa.json"


@pytest.mark.parametrize(
    "over",
    [{"gemini_project": ""}, {"google_application_credentials": ""}],
)
def test_build_client_fail_fast_on_empty_config(
    over: dict[str, object], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_CLIENT_TARGET, lambda **kw: MagicMock())
    with pytest.raises(ValueError, match=r"GEMINI_PROJECT|GOOGLE_APPLICATION"):
        build_gemini_client(_settings(**over))


def test_review_semaphore_cap_is_two() -> None:
    assert REVIEW_SEMAPHORE._value == 2
