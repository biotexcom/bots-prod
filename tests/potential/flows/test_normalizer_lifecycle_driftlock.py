"""Drift-locks for the normalizer lifecycle + error-severity routing.

1. Each error category maps to the documented severity (the routing contract).
2. The CLI engine routes serious → logger.error, transient → logger.warning.
3. Process-per-question dropped the deliberate CLI kills: fresh_start/confirm/
   error must NOT appear in the CLI source — the ONLY remaining deliberate
   kill is the Cancel-button safety net in the kill middleware."""

from __future__ import annotations

from pathlib import Path

import pytest

from libs.templates.claude_banners import ClaudeBannerTemplates

_CLI_SRC = Path("potential/flows/text_input_cli.py").read_text()
_MW_SRC = Path("potential/middleware/normalizer_kill.py").read_text()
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
    assert ClaudeBannerTemplates.classify_error(error_text).severity == (
        expected_severity
    )


def test_cli_routes_log_level_by_severity() -> None:
    # The severity→level routing (serious → logger.error → error topic,
    # transient → logger.warning → banner only) lives in EXACTLY ONE place —
    # log_claude_error in claude_banners.py — and BOTH CLI error branches
    # (normalization + translation) must go through it. Assert count == 2 so a
    # mutant that hand-rolls one branch back to a hardcoded level is caught.
    routing = 'logger.error if classified.severity == "serious" else logger.warning'
    banners_src = Path("libs/templates/claude_banners.py").read_text()
    assert banners_src.count(routing) == 1
    assert _CLI_SRC.count("log_claude_error(") == 2


def test_normalizer_kill_middleware_wired_for_both_managers() -> None:
    # The cancel-kill protection (design §3.2.4) is only real if register_all
    # actually attaches the middleware with BOTH manager types. The unit test
    # builds the middleware directly and the injection drift-lock excludes
    # __init__.py, so without this grep a dropped attachment / manager type
    # regresses silently.
    assert "NormalizerKillMiddleware(" in _REGISTER_SRC
    assert "NormalizerProcessManager" in _REGISTER_SRC
    assert "TreatmentNormalizerProcessManager" in _REGISTER_SRC


def test_process_per_question_drops_deliberate_cli_kills() -> None:
    # Process-per-question (design §2.1): every send() spawns a fresh process and
    # reaps it in run_once's finally, so the CLI no longer issues deliberate kills
    # (fresh_start / confirm / error). The ONLY remaining deliberate kill is the
    # Cancel-button safety net in the kill-middleware (design §4.1).
    assert 'reason="fresh_start"' not in _CLI_SRC
    assert 'reason="confirm"' not in _CLI_SRC
    assert 'reason="error"' not in _CLI_SRC
    assert 'reason="cancel"' in _MW_SRC
