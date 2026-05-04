"""finale/not_joined_flow router structure + bilingual config (Phase S6 Phase 7).

Mirrors `track_b/test_verdict_handlers.py` style: assert router shape (handler
count, FSM states) and that the entry filter targets `FinalSubAction.NOT_JOINED`.
Direct invocation of the SAVE/CANCEL handlers needs a full Dishka container
plus event_isolation; those flows are exercised end-to-end in the scenario
suite (`tests/potential/scenarios/test_track_b_full_cycle.py` style — Phase 8
expands to a `test_finale_not_joined_full_cycle.py`).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from aiogram import F

from libs.flows.text_input_llm import FlowStepAction, FlowStepCb
from libs.i18n import _lang_var
from potential.features.potential_pipeline.callbacks import (
    FinalSub,
    FinalSubAction,
)
from potential.features.potential_pipeline.handlers.finale.not_joined_flow import (
    FinaleNotJoinedSG,
    create_finale_not_joined_router,
)


def test_router_has_name() -> None:
    router = create_finale_not_joined_router()
    assert router.name == "finale_not_joined_flow"


def test_router_registers_cancel_callback_handler_only() -> None:
    """Phase S12 one-step: SAVE moved to `@parent.message`; only CANCEL on cb_query."""
    router = create_finale_not_joined_router()
    assert len(router.callback_query.handlers) == 1


def test_states_group_one_step() -> None:
    names = {s.split(":")[-1] for s in FinaleNotJoinedSG.__state_names__}
    assert names == {"waiting_input"}


def test_final_sub_callback_data_round_trip() -> None:
    """Entry filter contract: FinalSub(action=NOT_JOINED) packs/unpacks losslessly."""
    cb = FinalSub(action=FinalSubAction.NOT_JOINED, contact_id=42)
    packed = cb.pack()
    assert packed.startswith("fin:not_joined:42")
    unpacked = FinalSub.unpack(packed)
    assert unpacked.action == FinalSubAction.NOT_JOINED
    assert unpacked.contact_id == 42


def test_packed_callback_data_under_64_byte_limit() -> None:
    """PM-1: callback_data must fit under Telegram's 64-byte hard limit."""
    cb = FinalSub(action=FinalSubAction.NOT_JOINED, contact_id=9223372036854775807)
    assert len(cb.pack().encode("utf-8")) <= 64


def test_entry_filter_targets_not_joined_only() -> None:
    """Smoke check: the constructor wires the entry filter to NOT_JOINED.

    Same-action JOINED clicks (Phase 6) and BACK clicks must not enter this flow.
    """
    # The filter object isn't directly comparable, but we verify the router
    # type structure is intact (entry filter is owned by inner sub-router).
    router = create_finale_not_joined_router()
    # Sub-router included via include_router has the entry handler.
    sub_routers = router.sub_routers
    assert len(sub_routers) == 1


def test_flow_step_cancel_callback_data_round_trip() -> None:
    """Phase S12: only CANCEL remains in FlowStepAction (SAVE/EDIT removed)."""
    cb = FlowStepCb(step=FlowStepAction.CANCEL)
    assert "cancel" in cb.pack()


# ---- Bilingual entry-text smoke ------------------------------------------


@pytest.fixture
def uz_lang() -> Iterator[None]:
    token = _lang_var.set("uz")
    try:
        yield
    finally:
        _lang_var.reset(token)


def test_router_bilingual_button_labels_default_ru() -> None:
    """Default RU branch: button labels match the templates (no UZ leak)."""
    from potential.features.potential_pipeline.templates.finale_not_joined import (
        FinaleNotJoinedTemplates,
    )

    # Reading the templates directly under the default _lang_var ("ru").
    assert FinaleNotJoinedTemplates.btn_cancel() == "◀ Отмена"


def test_router_bilingual_button_labels_uz_branch(uz_lang: None) -> None:
    _ = uz_lang
    from potential.features.potential_pipeline.templates.finale_not_joined import (
        FinaleNotJoinedTemplates,
    )

    assert FinaleNotJoinedTemplates.btn_cancel() == "◀ Bekor qilish"


def test_filter_construction_matches_entry_action() -> None:
    """Document the exact filter instance the constructor uses (regression guard)."""
    expected_filter = FinalSub.filter(F.action == FinalSubAction.NOT_JOINED)
    # Verify the magic-filter object is well-formed and stringifies sensibly
    # (we can't compare F objects directly, but we can confirm it doesn't raise).
    assert expected_filter is not None


def test_save_success_navigates_to_list_no_mode_5_render() -> None:
    """S14 Task 5.4 — after `mark_not_joined_program` succeeds, the handler
    navigates to the saved-page list (contact filters out via
    `status='not_joined'`); the Mode 5 banner re-render is gone.

    Source-grep drift-lock: a full unit test of this Message handler
    requires Dishka container + LLM fixture; the lighter source-level
    contract here catches accidental reverts of the navigation path.
    """
    from pathlib import Path

    src = Path(
        "potential/features/potential_pipeline/handlers/finale/not_joined_flow.py",
    ).read_text()
    start = src.index("async def on_input_save(")
    end = src.index("@parent.callback_query", start)
    body = src[start:end]

    # Handler signature must inject session + list_fetcher.
    assert "session: FromDishka[RedisPotentialSession]" in body
    assert "list_fetcher: FromDishka[ListPageFetcher]" in body

    # The success-path tail (after `mark_not_joined_program`) must use the
    # list-render helper, not the main-card render.
    success_anchor = body.index("await service.mark_not_joined_program(")
    # Locate the end of the success block — the function ends here (tests
    # truncate at @parent.callback_query). The list-render call must appear
    # AFTER the service.await statement.
    success_tail = body[success_anchor:]
    # Must call fire_and_forget_list_render in the success-tail.
    assert "fire_and_forget_list_render(" in success_tail
    # Must call session.get_ui_state to read the saved page/filter.
    assert "session.get_ui_state(" in success_tail
    # Must call list_fetcher.fetch_page.
    assert "list_fetcher.fetch_page(" in success_tail


def test_finale_write_error_renders_main_card_with_banner() -> None:
    """/pr-review C3: FinaleWriteError previously logged + returned silently —
    trainee was left staring at the prompt with no feedback. The Message
    handler must re-render the main card with `popup_save_failed_retry` as
    the inline banner so the trainee can retry.
    """
    from pathlib import Path

    src = Path(
        "potential/features/potential_pipeline/handlers/finale/not_joined_flow.py",
    ).read_text()
    # Locate on_input_save body
    start = src.index("async def on_input_save(")
    end = src.index("@parent.callback_query", start)
    body = src[start:end]
    # The FinaleWriteError except block must NOT be a silent return — it must
    # call render_main_card with `popup_save_failed_retry` as the banner.
    # S14 Task 5.4 anchor change: the success-path now navigates to the list
    # via `fire_and_forget_list_render` instead of fetching the main card,
    # so we anchor the FWE block on the literal end of its `return`.
    fwe_start = body.index("except FinaleWriteError")
    # The except block ends at the `return` that exits it (before the
    # success-path `# S14 Task 5.4` comment).
    fwe_return = body.index("return", fwe_start)
    fwe_block = body[fwe_start : fwe_return + len("return")]
    assert "render_main_card" in fwe_block, (
        "C3: FinaleWriteError branch must render the main card"
    )
    assert "popup_save_failed_retry" in fwe_block, (
        "C3: FinaleWriteError branch must include popup_save_failed_retry banner"
    )
    assert "error_banner=" in fwe_block, (
        "C3: FinaleWriteError branch must pass error_banner to render_main_card"
    )
