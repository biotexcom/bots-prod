from __future__ import annotations

import pytest

from libs.core.config import REPO_ROOT, Settings


def _settings() -> Settings:
    return Settings(
        bot_token="x",
        database_url="postgresql://localhost/test",
        debug=True,
        _env_file=None,
    )


def test_gemini_defaults_present(monkeypatch: pytest.MonkeyPatch) -> None:
    # conftest load_dotenv(.env.test) + ambient GCP env leak these two → delete
    # so we assert the code-level defaults, not the loaded placeholders.
    monkeypatch.delenv("GEMINI_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    s = _settings()
    assert s.gemini_location == "global"
    assert s.gemini_model == "gemini-3.1-pro-preview"
    assert s.gemini_ledger_path == "docs/development/gemini-costs.csv"
    assert s.gemini_reviewer_project_path == str(
        REPO_ROOT / "ai/surfaces/gemini-reviewer"
    )
    # Vertex creds default empty → the builder fail-fasts (Task 4).
    assert s.gemini_project == ""
    assert s.google_application_credentials == ""


def test_gcs_files_bucket_defaults_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    # conftest load_dotenv(.env.test) leaks the dev bucket → delete to assert the
    # code-level default (empty → GcsStore fail-fasts at resolution, Task 15).
    monkeypatch.delenv("GCS_FILES_BUCKET", raising=False)
    s = _settings()
    assert s.gcs_files_bucket == ""
