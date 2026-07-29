"""Drift-lock for Phase S9 ContentFilterMiddleware state registrations.

Three assertions:
1. Source-grep: count waiting_(input|manual) State definitions across the
   potential pipeline handlers tree -- must be exactly 24.
2. Live container: bootstrap create_dp(MemoryStorage()) + run auto_discover
   for both features with content_mw=dp["content_filter_mw"]; walk every
   StatesGroup subclass under apps.potential.features.potential_pipeline.handlers
   and assert each waiting_input/waiting_manual State is in
   content_mw._rules.
3. Cross-check: the live-container registered_count must be at least the
   source_grep count (catches a silently-skipped flow's register_all).

Per .claude/rules/testing.md §29: source-grep counterpart is more robust
than aiogram introspection, which can break on internal refactors.
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil
import re
from pathlib import Path
from types import ModuleType

import pytest
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

import apps.potential.features.potential_pipeline.handlers as handlers_pkg
from apps.call_bot.features import auto_discover as discover_call_features
from apps.potential.features import auto_discover as discover_potential_features
from libs.middleware import ContentFilterMiddleware
from main import create_dp

pytestmark = [pytest.mark.timeout(30)]


# Phase A Bug 4: AnalysesResultRescheduleSG deleted (dead screen) → 20 SGs.
# Phase A Bug 8: each SG gains waiting_normalizing (busy) between waiting_input
# and waiting_llm_review → 16 SGs × 3 states = 48.
EXPECTED_WAITING_STATE_COUNT = 48  # fix-2 change 15: -12 (4 doctor flow SGs died)


def _iter_states_groups(package: ModuleType) -> list[type[StatesGroup]]:
    """Walk every submodule, return every StatesGroup subclass exported.

    No broad try/except: importlib returns cached modules. If any module
    fails to import, the test failure is the correct signal (broken handler).
    """
    seen: set[type[StatesGroup]] = set()
    assert package.__file__ is not None
    pkg_path = Path(package.__file__).parent
    for module_info in pkgutil.walk_packages(
        [str(pkg_path)], prefix=package.__name__ + "."
    ):
        module = importlib.import_module(module_info.name)
        for _, obj in inspect.getmembers(module, inspect.isclass):
            if issubclass(obj, StatesGroup) and obj is not StatesGroup:
                seen.add(obj)
    return sorted(seen, key=lambda c: c.__name__)


def test_source_grep_count_of_waiting_states_matches_expected() -> None:
    """Source-grep count of waiting_input + waiting_llm_review State declarations."""
    handlers_root = Path(handlers_pkg.__file__).parent
    pattern = re.compile(r"waiting_(input|normalizing|llm_review)\s*=\s*State\(\)")
    count = 0
    for path in handlers_root.rglob("*.py"):
        count += len(pattern.findall(path.read_text(encoding="utf-8")))
    assert count == EXPECTED_WAITING_STATE_COUNT, (
        f"Expected {EXPECTED_WAITING_STATE_COUNT} "
        f"waiting_(input|normalizing|llm_review) State "
        f"definitions in {handlers_root}, found {count}. If a new text-input "
        f"flow was added, update _TEXT_INPUT_GROUPS in handlers/__init__.py "
        f"AND bump EXPECTED_WAITING_STATE_COUNT here."
    )


@pytest.mark.asyncio(loop_scope="session")
async def test_every_waiting_state_is_registered_in_global_content_filter() -> None:
    """Live-container drift lock — catches a missing register() call.

    No DB / Redis required: feature setup() functions are sync 0-arg + content_mw
    (per .claude/rules/main.md step 5a + Phase S5b). auto_discover with
    container=None passes only content_mw to setup, which calls register_all
    which populates content_mw._rules.
    """
    # Arrange + Act
    dp = create_dp(storage=MemoryStorage())
    content_mw = dp["content_filter_mw"]
    assert isinstance(content_mw, ContentFilterMiddleware)
    await discover_call_features(content_mw=content_mw)
    await discover_potential_features(content_mw=content_mw)
    rules = content_mw._rules

    # Assert
    missing: list[str] = []
    for sg in _iter_states_groups(handlers_pkg):
        for attr_name in ("waiting_input", "waiting_normalizing", "waiting_llm_review"):
            state = getattr(sg, attr_name, None)
            if (
                isinstance(state, State)
                and state.state is not None
                and state.state not in rules
            ):
                missing.append(state.state)

    assert not missing, (
        f"ContentFilterMiddleware missing rules for: {missing}. "
        f"Add to _TEXT_INPUT_GROUPS in "
        f"apps/potential/features/potential_pipeline/handlers/__init__.py."
    )


@pytest.mark.asyncio(loop_scope="session")
async def test_waiting_llm_review_states_accept_typed_text() -> None:
    """fix-5 T6b INVERSION (owner 2026-07-27): the confirm card is WRITABLE.

    It used to block all content («используйте кнопки меню») and ✏️ Исправить was
    the only way back to typing. ✏️ is gone, so the card must take text — writing
    IS the correction. If this ever reverts to `frozenset()`, the manager is
    stranded on the card with only ✅ and ◀."""
    dp = create_dp(storage=MemoryStorage())
    content_mw = dp["content_filter_mw"]
    assert isinstance(content_mw, ContentFilterMiddleware)
    await discover_call_features(content_mw=content_mw)
    await discover_potential_features(content_mw=content_mw)

    for sg in _iter_states_groups(handlers_pkg):
        review_state = getattr(sg, "waiting_llm_review", None)
        if isinstance(review_state, State) and review_state.state is not None:
            rule = content_mw._rules.get(review_state.state)
            assert rule is not None, f"Missing rule for {review_state.state}"
            assert "text" in rule.allowed, (
                f"{review_state.state} must accept typed text (T6b) — "
                f"allows only {rule.allowed}"
            )


@pytest.mark.asyncio(loop_scope="session")
async def test_normalizing_busy_vs_review_card_error_messages() -> None:
    """Bug 8 + fix-5 T6b: waiting_normalizing (busy) still blocks EVERYTHING with
    «дождитесь ответа»; waiting_llm_review (confirm card) now ACCEPTS text, so the
    two states are no longer the same rule — that difference is what this pins."""
    from libs.templates.content_filter import ContentFilterTemplates

    dp = create_dp(storage=MemoryStorage())
    content_mw = dp["content_filter_mw"]
    assert isinstance(content_mw, ContentFilterMiddleware)
    await discover_call_features(content_mw=content_mw)
    await discover_potential_features(content_mw=content_mw)
    rules = content_mw._rules

    checked = 0
    for sg in _iter_states_groups(handlers_pkg):
        norm = getattr(sg, "waiting_normalizing", None)
        review = getattr(sg, "waiting_llm_review", None)
        if not (isinstance(norm, State) and isinstance(review, State)):
            continue
        assert norm.state is not None and review.state is not None
        busy_rule = rules.get(norm.state)
        review_rule = rules.get(review.state)
        assert busy_rule is not None and review_rule is not None
        # The busy window is unchanged: nothing may be typed while the model
        # streams. The confirm card is now WRITABLE (T6b) — that asymmetry is
        # the point of this lock.
        assert busy_rule.allowed == frozenset()
        assert "text" in review_rule.allowed
        assert busy_rule.error_msg is ContentFilterTemplates.translation_in_progress
        assert review_rule.error_msg is ContentFilterTemplates.send_text
        checked += 1
    # fix-2 change 15: four doctor flows deleted with their screens.
    assert checked == 16, f"expected 16 SGs with both states, checked {checked}"


@pytest.mark.asyncio(loop_scope="session")
async def test_total_registration_count_matches_source_grep() -> None:
    """Cross-check the live-container count against the source-grep count.

    Catches the case where the live container has FEWER registrations than the
    source has waiting_* states (something silently skipped), without raising
    on extra registrations from future features that legitimately register more.
    """
    # Arrange + Act
    dp = create_dp(storage=MemoryStorage())
    content_mw = dp["content_filter_mw"]
    await discover_call_features(content_mw=content_mw)
    await discover_potential_features(content_mw=content_mw)

    # Assert
    assert len(content_mw._rules) >= EXPECTED_WAITING_STATE_COUNT, (
        f"Live container registered {len(content_mw._rules)} rules but "
        f"source has {EXPECTED_WAITING_STATE_COUNT} waiting_* states. "
        f"Some flow's register_all is skipping a state."
    )
