"""Grill G2 canary: our turn-limit branch keys on a CLI subtype STRING. The SDK
sources still name it; if an upgrade renames it this goes red early.

Honest limit: the string is emitted by the CLI, not by the Python SDK, so this
only proves the SDK still DOCUMENTS it — the real backstop is that every error
result logs its `subtype`
(`test_claude_process_manager.py::test_every_error_result_logs_its_subtype`), so
a rename is visible in prod on its first hit.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from libs.llm.engine.claude_process_manager import TURN_ERROR_SUBTYPES


def _sdk_query_source() -> str:
    """The ONE SDK module that names the CLI's error subtypes.

    Read by path rather than walked: a tree walk is banned in tests
    (`test_tree_walk_helper_drift`) and its sanctioned helper is repo-scoped,
    so it cannot express «the installed package». Pointing at the exact module
    is also the sharper canary — if upstream MOVES the literal, that is equally
    a reason to go re-read the subtypes."""
    from claude_agent_sdk._internal import query as sdk_query

    assert sdk_query.__file__ is not None
    return Path(sdk_query.__file__).read_text(encoding="utf-8", errors="ignore")


def test_the_sdk_still_names_every_turn_error_subtype() -> None:
    try:
        corpus = _sdk_query_source()
    except (ImportError, OSError):  # pragma: no cover — wheel-only install
        pytest.skip("claude_agent_sdk sources unavailable")
    for subtype in TURN_ERROR_SUBTYPES:
        assert subtype in corpus, (
            f"the SDK no longer names {subtype!r} — re-read the CLI's error "
            "subtypes before trusting the turn-limit branch"
        )
