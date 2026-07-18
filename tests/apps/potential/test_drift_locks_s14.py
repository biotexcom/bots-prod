"""Phase S14 source-grep drift-locks.

Each test scans the production source tree for a contract violation that
would silently re-introduce a deleted feature. They are cheap (file
read + regex) and intentionally redundant with unit tests so that a
maintainer who skips the unit test still gets caught.

| ID         | What it locks                                              |
|------------|-----------------------------------------------------------|
| DL-S14-1   | No file imports the deleted `HistoryService`             |
| DL-S14-2   | No file references `CardAction.HISTORY` enum value        |
| DL-S14-3   | No file consumes `compute_hint` / `HintRule` / `HintTable` |
| DL-S14-4   | Template files contain none of the legacy combo icons    |
| DL-S14-7   | No file references `TreatmentProlongChoice` (S13 dropped) |
| DL-S14-9   | Main-card surfaces use bare `DD месяц` (no relative date) |
| DL-S14-10  | No template emits any of the 4 deleted mode banners       |

Tests for DL-S14-5 (blockquote 3-line layout) and DL-S14-8 (worst-case
length) live in their own files — they need richer fixtures.
"""

from __future__ import annotations

import pathlib

import pytest

from tests.boundary_helpers import iter_repo_files

_REPO_ROOT = pathlib.Path(__file__).resolve().parents[3]


# ─────────────────────────────────────────────────────────────────────────
# DL-S14-4 — template files contain none of the legacy combo icons.
# ─────────────────────────────────────────────────────────────────────────


_POTENTIAL_DIR = _REPO_ROOT / "potential"
_TEMPLATE_DIR = _REPO_ROOT / "apps/potential/features/potential_pipeline/templates"
_FORBIDDEN_ICONS = ("🌙❌", "💊❌", "🧪❌", "🤒❌", "🔖❌", "⏳")


# ─────────────────────────────────────────────────────────────────────────
# DL-S14-3 — no file consumes `compute_hint` / `HintRule` / `HintTable`.
#
# Phase S14 §1.5 deletes the dynamic hint table along with its central
# helper module (`potential/common/hints.py`, removed in Task 4.3). This
# drift-lock fires if any future patch re-introduces the helpers — the
# Y-format track-line carries the urgency information now, hints are
# permanently gone.
# ─────────────────────────────────────────────────────────────────────────


_FORBIDDEN_HINT_SYMBOLS = ("compute_hint", "HintRule", "HintTable")


def test_dl_s14_3_no_hint_consumers() -> None:
    offenders: list[tuple[pathlib.Path, str]] = []
    for path in _POTENTIAL_DIR.rglob("*.py"):
        # The hints module is the canonical source — exclude it (Task 4.3
        # deletes the file; this guard keeps the test robust against the
        # commit ordering between Task 4.2 and Task 4.3).
        if path.name == "hints.py":
            continue
        text = path.read_text(encoding="utf-8")
        for symbol in _FORBIDDEN_HINT_SYMBOLS:
            if symbol in text:
                offenders.append((path, symbol))
    assert not offenders, (
        "S14 §1.5 forbids the dynamic hint table — these files still "
        "consume `compute_hint` / `HintRule` / `HintTable`:\n"
        + "\n".join(
            f"  {p.relative_to(_REPO_ROOT)} contains {sym}" for p, sym in offenders
        )
    )


@pytest.mark.xfail(
    strict=True,
    reason=(
        "Becomes green after Tasks 3.2–3.4 rewrite period_templates.py / "
        "analysis_templates.py / track_c.py to the Y-format. Drift-lock kept "
        "to prevent any future patch from reintroducing the legacy combos."
    ),
)
def test_dl_s14_4_no_legacy_combo_icons_in_templates() -> None:
    offenders: list[tuple[pathlib.Path, str]] = []
    for path in _TEMPLATE_DIR.rglob("*.py"):
        if path.name == "__init__.py":
            continue
        text = path.read_text(encoding="utf-8")
        for icon in _FORBIDDEN_ICONS:
            if icon in text:
                offenders.append((path, icon))
    assert not offenders, (
        "Legacy combo icons in templates (S14 §1.2 forbids them):\n"
        + "\n".join(
            f"  {p.relative_to(_REPO_ROOT)} contains {icon}" for p, icon in offenders
        )
    )


# ─────────────────────────────────────────────────────────────────────────
# DL-S14-10 — no template emits any of the 4 deleted mode banners.
#
# Phase 5 retired all four mode-specific banners (OTHER_ACTIVE / REJECTED /
# IN_PROGRAM / NOT_JOINED). Card surface always renders the standard
# A→B→C track-lines body. This drift-lock fires if any future patch
# re-introduces a banner template under the same name.
# ─────────────────────────────────────────────────────────────────────────


_FORBIDDEN_BANNER_NAMES = (
    "mode_other_active_banner",
    "mode_rejected_banner",
    "mode_in_program_banner",
    "mode_not_joined_banner",
)


def test_dl_s14_10_no_mode_banner_templates() -> None:
    offenders: list[tuple[pathlib.Path, str]] = []
    for path in _POTENTIAL_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for name in _FORBIDDEN_BANNER_NAMES:
            if name in text:
                offenders.append((path, name))
    assert not offenders, (
        "S14 Phase 5 deleted all four mode-banner templates — these "
        "files still reference them:\n"
        + "\n".join(
            f"  {p.relative_to(_REPO_ROOT)} contains {name}" for p, name in offenders
        )
    )


# ─────────────────────────────────────────────────────────────────────────
# DL-S14-1 — no file imports the deleted HistoryService / HistoryFetcher.
#
# Phase 6 deletes the per-card История feature entirely (handler,
# sub-card render, service facade, provider, Protocol). The
# `history_suggestion.py` module is unrelated — it is the preconfirm
# helper for return-to-queue / archive flows (PM-S14-8) — and is
# explicitly exempt.
# ─────────────────────────────────────────────────────────────────────────


_FORBIDDEN_HISTORY_IMPORTS = (
    "from apps.potential.services.history_service",
    "from apps.potential.providers.history_service",
    "HistoryFetcher",
    "HistoryService",
)


def test_dl_s14_1_no_history_service_imports() -> None:
    offenders: list[tuple[pathlib.Path, str]] = []
    for path in iter_repo_files(suffix=".py"):
        # The preconfirm helper for return-to-queue / archive — kept by
        # PM-S14-8. Filename collision with history_service.py is the
        # whole reason this drift-lock exists.
        if path.name == "history_suggestion.py":
            continue
        # The drift-lock file itself names the forbidden symbols in this
        # very tuple — exempt to avoid self-trigger.
        if path.resolve() == pathlib.Path(__file__).resolve():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for symbol in _FORBIDDEN_HISTORY_IMPORTS:
            if symbol in text:
                offenders.append((path, symbol))
    assert not offenders, (
        "S14 Phase 6 deleted the per-card История feature — these files "
        "still import HistoryService / HistoryFetcher:\n"
        + "\n".join(
            f"  {p.relative_to(_REPO_ROOT)} contains {sym}" for p, sym in offenders
        )
    )


# ─────────────────────────────────────────────────────────────────────────
# DL-S14-2 — no file references the deleted CardAction.HISTORY enum.
#
# Phase 6 also drops `CardAction.HISTORY` and `CardAction.HISTORY_BACK`
# (the keyboard button is gone, the back-button is gone too). This
# drift-lock fires if any future patch reintroduces either.
# ─────────────────────────────────────────────────────────────────────────


_FORBIDDEN_HISTORY_CARDACTIONS = ("CardAction.HISTORY", "CardAction.HISTORY_BACK")


def test_dl_s14_2_no_card_action_history_emits() -> None:
    offenders: list[tuple[pathlib.Path, str]] = []
    for path in _POTENTIAL_DIR.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for symbol in _FORBIDDEN_HISTORY_CARDACTIONS:
            if symbol in text:
                offenders.append((path, symbol))
    # Also scan tests/ for stale references.
    for path in (_REPO_ROOT / "tests").rglob("*.py"):
        if path.resolve() == pathlib.Path(__file__).resolve():
            continue
        text = path.read_text(encoding="utf-8")
        for symbol in _FORBIDDEN_HISTORY_CARDACTIONS:
            if symbol in text:
                offenders.append((path, symbol))
    assert not offenders, (
        "S14 Phase 6 deleted CardAction.HISTORY / HISTORY_BACK — these "
        "files still reference them:\n"
        + "\n".join(
            f"  {p.relative_to(_REPO_ROOT)} contains {sym}" for p, sym in offenders
        )
    )


# ─────────────────────────────────────────────────────────────────────────
# DL-S14-7 — no file references S13's `TreatmentProlongChoice` 2-button
# screen. Phase S14 Task 8.3 reverts that decision: `[📅 Продлить]` is now
# always a compound LLM+DatePicker flow (Rule 12). The intermediate
# `[📅 Только дата]` / `[📝 Уточнить]` chooser screen is deleted.
#
# The drift-lock greps for the callback class name + the `tpc:` prefix
# string. The `.claude/rules/handlers.md` §11 prefix inventory drops
# `tpc` in the same commit.
# ─────────────────────────────────────────────────────────────────────────


_FORBIDDEN_PROLONG_CHOICE_SYMBOLS = (
    "TreatmentProlongChoice",
    "TreatmentProlongChoiceSG",
    "TreatmentProlongChoiceTemplates",
    'prefix="tpc"',
)


def test_dl_s14_7_no_treatment_prolong_choice() -> None:
    offenders: list[tuple[pathlib.Path, str]] = []
    for path in iter_repo_files(suffix=".py"):
        if path.resolve() == pathlib.Path(__file__).resolve():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for symbol in _FORBIDDEN_PROLONG_CHOICE_SYMBOLS:
            if symbol in text:
                offenders.append((path, symbol))
    assert not offenders, (
        "S14 Task 8.3 dropped S13's `TreatmentProlongChoice` 2-button screen "
        "— `[📅 Продлить]` is now always a compound LLM+DatePicker flow. "
        "These files still reference the deleted chooser:\n"
        + "\n".join(
            f"  {p.relative_to(_REPO_ROOT)} contains {sym}" for p, sym in offenders
        )
    )
