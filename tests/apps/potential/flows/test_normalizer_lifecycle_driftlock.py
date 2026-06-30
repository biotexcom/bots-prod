"""Drift-locks for the normalizer lifecycle + error routing.

1. Every error category routes to the error topic (the routing contract).
2. Process-per-question dropped the deliberate CLI kills: fresh_start/confirm/
   error must NOT appear in the CLI source — the ONLY remaining deliberate
   kill is the Cancel-button safety net in the kill middleware."""

from __future__ import annotations

from pathlib import Path

_CLI_SRC = Path("apps/potential/flows/text_input_cli.py").read_text()
_MW_SRC = Path("apps/potential/middleware/normalizer_kill.py").read_text()
_REGISTER_SRC = Path(
    "apps/potential/features/potential_pipeline/handlers/__init__.py"
).read_text()


def test_all_categories_route_to_error_topic() -> None:
    # Design §2.5 (claude-sdk-memory): the transient/serious split is deleted —
    # log_claude_error is the ONE routing choke point and it is logger.error
    # unconditionally. Lock the absence of a level switch so a hand-rolled
    # warning branch cannot sneak back.
    banners_src = Path("libs/templates/claude_banners.py").read_text()
    assert "logger.error(event" in banners_src
    assert "logger.warning" not in banners_src
    assert "_SEVERITY" not in banners_src
    # Both CLI error branches still go through the choke point.
    assert _CLI_SRC.count("log_claude_error(") == 2


def test_clarification_branch_uses_review_state_not_input() -> None:
    # Design §2.6 (uniform ✏️ rule): typing reaches the model ONLY from
    # waiting_input — the ❓ branch must not transition there directly.
    assert '"waiting_input" if is_clarification' not in _CLI_SRC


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
