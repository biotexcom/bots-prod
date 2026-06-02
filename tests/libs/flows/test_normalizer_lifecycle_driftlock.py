"""Drift-locks for the normalizer lifecycle + error-severity routing.

1. Each error category maps to the documented severity (the routing contract).
2. The CLI engine routes serious → logger.error, transient → logger.warning.
3. All four kill reasons (fresh_start/confirm/cancel/error) are wired at a
   call site (regression guard against silently dropping a kill point)."""

from __future__ import annotations

from pathlib import Path

import pytest

from libs.templates.claude_streaming import ClaudeStreamingTemplates

_CLI_SRC = Path("libs/flows/text_input_cli.py").read_text()
_MW_SRC = Path("libs/middleware/dialog/normalizer_kill.py").read_text()
_REGISTER_SRC = Path(
    "potential/features/potential_pipeline/handlers/__init__.py"
).read_text()


@pytest.mark.parametrize(
    "error_text, expected_severity",
    [
        ("overloaded", "transient"),  # #1
        ("timeout", "serious"),  # #2
        ("rate limited", "transient"),  # #3
        ("usage limit", "serious"),  # #4
        ("auth failed", "serious"),  # #5
        ("garbage", "serious"),  # #6
    ],
)
def test_severity_contract(error_text: str, expected_severity: str) -> None:
    assert ClaudeStreamingTemplates.classify_error(error_text).severity == (
        expected_severity
    )


def test_cli_routes_log_level_by_severity() -> None:
    # The CLI engine must pick logger.error vs logger.warning by severity, not
    # hardcode one level (would send transient noise to the error topic, or hide
    # serious failures from it). BOTH error branches (normalization + translation)
    # must route — assert count == 2 so a mutant that hardcodes one branch to
    # logger.warning is caught (substring presence alone would survive it).
    routing = 'logger.error if classified.severity == "serious" else logger.warning'
    assert _CLI_SRC.count(routing) == 2


def test_normalizer_kill_middleware_wired_for_both_managers() -> None:
    # The cancel-kill protection (design §3.2.4) is only real if register_all
    # actually attaches the middleware with BOTH manager types. The unit test
    # builds the middleware directly and the injection drift-lock excludes
    # __init__.py, so without this grep a dropped attachment / manager type
    # regresses silently.
    assert "NormalizerKillMiddleware(" in _REGISTER_SRC
    assert "NormalizerProcessManager" in _REGISTER_SRC
    assert "TreatmentNormalizerProcessManager" in _REGISTER_SRC


def test_all_four_kill_reasons_are_wired() -> None:
    assert 'reason="fresh_start"' in _CLI_SRC
    assert 'reason="confirm"' in _CLI_SRC
    assert 'reason="error"' in _CLI_SRC  # appears in both error branches
    assert _CLI_SRC.count('reason="error"') == 2
    assert 'reason="cancel"' in _MW_SRC
