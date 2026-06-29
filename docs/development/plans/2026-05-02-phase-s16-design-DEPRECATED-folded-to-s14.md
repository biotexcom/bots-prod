# Phase S16 — DEPRECATED — folded into S14 (session 2026-05-04)

> ⚠️ **THIS PHASE IS NO LONGER A SEPARATE PHASE.**
>
> **Decided session 2026-05-04:** S14 rewrites all 9 affected handlers anyway (per S14 §7.7 Rules 11-12 — `[📅 Перенести]` / `[📅 Продлить]` always LLM compound flow + Rule 14 — 3-line header on all sub-cards). Therefore the `StateFilter` fix from this design is **folded into S14 implementation** as a non-negotiable requirement — every CANCEL handler being touched must add `StateFilter(<flow_SG.state>)` adjacent to `FlowStepCb.filter(F.step == FlowStepAction.CANCEL)`.
>
> See `.claude/rules/development-plan.md` Phase S14 entry «S14 ALSO INCLUDES (folded from former Phase S16)» bullet.
> See `.claude/rules/handlers.md §36a` for the rule + drift-lock test contract.
>
> Phase numbers shifted in session 2026-05-04: S17 (DIF/Финал) → S16; S18 (preconfirm) → S17; S19 (list overhaul) → S18.
>
> The remainder of this document is retained as ARCHIVE — describes the original bug observed in production 2026-05-02.

---

**Status (HISTORICAL):** Design (not yet implementation plan)
**Authoritative source (HISTORICAL):** this document; `.claude/rules/development-plan.md` references it.
**Author:** session 2026-05-02 (runtime log review).
**Implementation plan:** N/A — folded into S14.
**Severity (HISTORICAL):** **production bug** — affects user-visible "buttons stop working" symptom.
**Sequencing (HISTORICAL):** independent of S14/S15. Originally recommended ship BEFORE S14, now folded into S14.

## 0. Symptom + root cause

**Reproduction (from production log 2026-05-02 17:26):**
1. Trainee opens main card for contact 14.
2. Taps Track B → sub_treatment renders.
3. Taps `[❌ Не лечилась]` → enters `TreatmentCancelSG.waiting_input` (LLM text input flow).
4. Taps `[◀ Отмена]` (callback `flow:cancel`).
5. **Wrong handler fires** — `period_cancel_flow.on_cancel` (instead of `treatment_cancel_flow.on_cancel`) — tries to render `sub_period`.
6. `sub_period.build_sub_period_text` asserts `state.expected is not None` (line 57). The contact's `track_a` is `EMPTY` (no period was scheduled), so `state.expected = None`. **AssertionError** → background render task fails silently (logged as `background_sub_period_render_failed`).
7. From the trainee's perspective: the message edit never lands → the sub-card is stuck → subsequent button taps go to stale callbacks.

```
2026-05-02T17:26:30.187 pipeline_flow_started flow_type=text_input_llm:TreatmentCancelSG
2026-05-02T17:26:34.363 Answer to callback query [first cancel tap]
2026-05-02T17:26:34.427 background_sub_period_render_failed AssertionError: state.expected is not None
2026-05-02T17:26:38.154 Answer to callback query [retry cancel tap]
2026-05-02T17:26:38.205 background_sub_period_render_failed AssertionError [SAME]
```

**Root cause:** 9 flow CANCEL handlers register the SAME callback filter without state isolation:

```python
@parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))
```

`FlowStepCb` is just `(step,)` — no flow identifier. All 9 handlers match the same callback. aiogram's "first match wins" routes any cancel-tap to whichever handler was registered first (which happens to be `period_cancel_flow` per the include order in `register_all`).

The wrong handler fetches a track-state that doesn't satisfy the consumer's pre-conditions (e.g. `period_cancel_flow` expects `track_a.kind = WAITING_PERIOD`, but the actual track_a is `EMPTY` because the contact never had a period scheduled) → assertion-style failure.

## 1. The 9 affected handler files

| # | File | Line | StatesGroup | State to pin |
|---|---|---|---|---|
| 1 | `potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py` | 125 | `PeriodCancelSG` | `waiting_input` |
| 2 | `potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py` | 119 | `CokeStopSG` | `waiting_input` |
| 3 | `potential/features/potential_pipeline/handlers/track_b/analyses_cancel_flow.py` | 123 | `AnalysesCancelSG` | `waiting_input` |
| 4 | `potential/features/potential_pipeline/handlers/track_b/treatment_cancel_flow.py` | 126 | `TreatmentCancelSG` | `waiting_input` |
| 5 | `potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py` | 126 | `VerdictRejectedSG` | `waiting_input` |
| 6 | `potential/features/potential_pipeline/handlers/track_c/other_cancel_flow.py` | 118 | `OtherCancelSG` | `waiting_input` |
| 7 | `potential/features/potential_pipeline/handlers/finale/not_joined_flow.py` | 151 | `FinaleNotJoinedSG` | `waiting_input` |
| 8 | `potential/features/potential_pipeline/handlers/archive/archive_flow.py` | 401 | `ArchiveFlowSG` | `step0_suggestions` + `waiting_input` (preconfirm consumer) |
| 9 | `potential/features/potential_pipeline/handlers/callback/return_flow.py` | 462 | `CallbackFlowSG` | `step0_suggestions` + `waiting_input` (preconfirm consumer) |

For consumers #8 + #9 (`PreconfirmTextInputFlow`) — CANCEL is reachable from BOTH the step-0 suggestion screen AND the inner waiting_input state. The StateFilter must accept both. During implementation verify the exact state names by reading each file's `StatesGroup` definition.

## 2. The fix pattern

For each of the 9 files, add `StateFilter(<SG>.<state>)` as the first positional argument to the `@parent.callback_query(...)` decorator:

```python
# Before
@parent.callback_query(FlowStepCb.filter(F.step == FlowStepAction.CANCEL))
@inject
async def on_cancel(...): ...

# After
@parent.callback_query(
    StateFilter(TreatmentCancelSG.waiting_input),
    FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
)
@inject
async def on_cancel(...): ...
```

Order of args matters for readability but not for correctness — aiogram applies all filters as AND. Keep StateFilter first (state check is cheap, callback-data parsing is cheap, both are sub-microsecond).

For #8 + #9 (preconfirm consumers) — pass a list of states:

```python
@parent.callback_query(
    StateFilter(
        ArchiveFlowSG.step0_suggestions,
        ArchiveFlowSG.waiting_input,
    ),
    FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
)
```

Verify the exact state names by reading the consumer's `StatesGroup` class.

## 3. Drift-lock test

`tests/potential/features/potential_pipeline/handlers/test_cancel_handlers_have_state_filter.py` (NEW):

```python
"""DL-S16-1 — every flow CANCEL handler MUST carry a StateFilter to
prevent first-match-wins routing collisions on the shared FlowStepCb
callback."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_FLOW_FILES = [
    "potential/features/potential_pipeline/handlers/track_a/period_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/track_a/coke_stop_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/analyses_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/treatment_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/track_b/verdict_rejected_flow.py",
    "potential/features/potential_pipeline/handlers/track_c/other_cancel_flow.py",
    "potential/features/potential_pipeline/handlers/finale/not_joined_flow.py",
    "potential/features/potential_pipeline/handlers/archive/archive_flow.py",
    "potential/features/potential_pipeline/handlers/callback/return_flow.py",
]


@pytest.mark.parametrize("path", _FLOW_FILES)
def test_cancel_handler_has_state_filter(path: str) -> None:
    """For every @parent.callback_query(FlowStepCb.filter(F.step == ...CANCEL))
    decorator in the file, a StateFilter(...) must be present in the
    same decorator block (within ~3 lines).
    """
    text = Path(path).read_text()
    # Find the cancel decorator block(s)
    pattern = re.compile(
        r"@parent\.callback_query\([^)]*FlowStepCb\.filter\(F\.step\s*==\s*FlowStepAction\.CANCEL\)[^)]*\)",
        re.DOTALL,
    )
    matches = pattern.findall(text)
    assert matches, f"{path}: no CANCEL decorator found (file changed?)"
    for match in matches:
        assert "StateFilter(" in match, (
            f"{path}: CANCEL decorator missing StateFilter — routing collision risk:\n{match}"
        )
```

This test fails for any future flow that forgets the StateFilter.

## 4. Pre-mortem

| ID | Risk | Mitigation |
|---|---|---|
| **PM-S16-1** | Adding `StateFilter` breaks flows where CANCEL is reachable from a state OTHER than `waiting_input` (e.g. step-0 of preconfirm consumers) | Per-file audit during implementation. Pass list of valid states to `StateFilter(...)`. |
| **PM-S16-2** | DatePicker CANCEL handlers in pickers (`period_waiting_picker`, `coke_start_picker`, `analyses_reschedule_picker`, etc.) — do they have the same bug? | They already pair `FlowStepCb.filter(F.step == FlowStepAction.CANCEL)` with `StateFilter(<picker_SG.waiting_date>)`. Verify with grep during implementation. If any are missing — add to S16 scope. |
| **PM-S16-3** | SAVE handlers via `@parent.message` registrations — same routing bug? | `@parent.message(<SG.waiting_input>, F.text)` already has StateFilter built in via the SG positional arg. No bug there. Confirm with grep. |
| **PM-S16-4** | Test scenario fixtures might not catch this regression in unit tests because they exercise one flow at a time; collision only manifests in multi-flow conversations | Add an E2E scenario `tests/potential/scenarios/test_cancel_routing_isolation.py` that: (1) opens contact, (2) enters TreatmentCancelSG, (3) presses CANCEL, (4) asserts that ONLY treatment_cancel_flow.on_cancel fired (not period_cancel_flow). Use spy/log assertion. |
| **PM-S16-5** | After S16 lands, S14's planned «navigation back-stack» (§2.8 in S14 design) becomes more important — currently the handler hardcodes which surface to render on cancel. With StateFilter the routing is correct, but the rendered surface is still hardcoded per handler. S14 makes it dynamic. | Document in S14 implementation plan that S14 §2.8 work builds on top of S16's correctness fix. |

## 5. Implementation order

1. Land S16 first (this phase) — restores production correctness.
2. Then S14 (icon unification + sub-card layouts + button colors + navigation back-stack) — touches the same 9 files but for different reasons (text/style rewrites).
3. Then S15 (two-doctor verdict).

This ordering minimizes merge conflicts AND ensures S14 is built on a correct CANCEL-routing foundation.

## 6. Out of scope (deferred)

- **Other "first match wins" callbacks** beyond CANCEL — e.g. `PotCard.filter(F.action == ...)` → covered by S10 (contact_id from session, not FSM). No further work needed.
- **`pot_card_action_no_opened_contact` warnings** seen in same log — different issue (post-restart Redis is empty, `opened_contact_id` not yet set). Separate diagnostic task; track if reproduces in normal use.
- **`pot_back_no_msg_id` warnings** — same root cause (Redis empty). Same separate task.

## 7. Workflow to implementation

1. This design-doc commits.
2. Implementation can start IMMEDIATELY (no `/clear` needed — trivial scope, ~1h work).
3. Implementation steps:
   - For each of the 9 files: read the `StatesGroup` to get the correct state name, then add `StateFilter(...)` to the decorator.
   - Add the drift-lock test.
   - Add the E2E scenario (PM-S16-4).
   - Run pytest — all passing.
4. Post-work cycle per `development-plan.md §3.2`: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit` → `/progress`.
5. Spec update: `.claude/rules/handlers.md §38` — add the rule «every flow CANCEL handler MUST pair `FlowStepCb.filter` with `StateFilter`».
