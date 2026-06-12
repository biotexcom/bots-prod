# Smart Normalizer (Parts A+B+C) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task IN MAIN CONTEXT (subagents FORBIDDEN per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the normalizer into a pipeline curator (HISTORY + validation before normalize), add the third program «Донор», and make the obzvon «🔄 Новый список» button red until the batch is finished.

**Architecture:** Part A — new REQUEST-scope `AdvisorContextBuilder` (one card fetch → English chronology + current state) injected through every `start_cli_normalization` call site; all `event_context` keys go English; rule files in `potential-normalizer/` rewritten verbatim from design §6/§7. Part B — migration widens the `program_type` CHECK **and** the `set_program_type` RPC; the display-time `compute_effective_program` helper moves to services and gains the donor branch; choice screen gets a third button + B10 rejection block. Part C — button styling only (the press guard already exists in code).

**Tech Stack:** Python 3.13, aiogram 3.x, Dishka, asyncpg, structlog, pytest-asyncio + MockTelegramBot.

**Design:** `docs/plans/2026-06-11-smart-normalizer-design.md` — read it FULLY before executing. Rule-file texts are FINAL there (§6/§7) — copy byte-for-byte, never paraphrase.

---

## Read before executing — skill audit trail (MANDATORY)

Skills READ at Plan (in main context):
- `python-design-patterns` — new `AdvisorContextBuilder` service + narrow Protocol; Strategy-by-dict for event renderers.
- `python-layered-architecture` — `compute_effective_program` moves render→services (list_service may not import render); Protocol lives with the consumer.
- `postgres-patterns` — migration 002 (CHECK + RPC re-create), `$1` params, migration test pattern.
- `async-python-patterns` — builder is awaited in the handler path (single indexed fetch, no fire-and-forget change); contextvars survive into `fire_and_forget_stream`.
- `error-handling-patterns` — builder degrade: catch ONLY `(asyncpg.PostgresError, asyncpg.InterfaceError)`, log once (`logger.exception`), proceed without HISTORY; never bare `except`.
- `telegram-features` — colored buttons (`style="danger"`), callback_answer toasts, one-button-per-row keyboards, 64-byte callback_data (new `prog:donor` = 10 bytes ✓).
- `python-testing-strategies` — AAA, parametrized verdict tables, factory fixtures, MockHolder/TestProvider for the new Protocol.
- `structured-logging` — full-prompt logging (no truncation per logging.md §2), stable event names (`next_batch_blocked` is design-approved §13).

Skills SKIPPED (proof):
- `python-performance` — builder = one existing indexed query + linear fold over ≤~100 events (same pattern as every card fetch); no new hot paths.
- `python-idioms` — line-level style only; no new syntax domain; Execute follows surrounding code.
- `fastapi-patterns` — File Map has zero API routes.
- `docker-patterns` / `docker-networking-images` — no Dockerfile/compose/infra changes.
- `redis-patterns` — zero new Redis keys; Part C reads existing session batch/state, FSM keys unchanged.
- `test-quality` — post-work step `/test-quality` owns mutation analysis; plan tests already pin exact strings/tables.

## Design verification done at Plan (2026-06-12)

`grep -rn "event_context=" potential/` re-run: **22 verbatim strings across 21 flow files** (`doctor_reschedule_flow.py` carries two configs), matching design §5 exactly. §5's 23 rows = 22 strings, with «лечение по результатам анализов» splitting into `new treatment` / `treatment addition` by the merge branch.

Plan-step discrepancies found (each handled by a task below):
- **P1** — `call_bot.set_program_type` RPC validates values in SQL (`001_init.sql:74`). Migration 002 must `CREATE OR REPLACE` the function, not only the CHECK (design §11.2-1 named only the CHECK).
- **P2** — repo docstring `contact_potential_repo.py:113` says «Set-once write — atomic NULL→value»; the RPC is an UPSERT since 008 (updates whenever the value differs). B7 «latest choice wins» already holds mechanically; the docstring lies — fix it.
- **P3** — «rejected → Сурмама» is DISPLAY-time via `compute_effective_program` (`render/program_line.py`); no persisted write exists and none is added. B5 for `donor` = extend the same helper. The OK-verdict write (`donor_verdict_ok.py:150`, hardcoded `surrogate_donor`) becomes conditional: a pure `donor` keeps `donor`.
- **P4** — `compute_doctor_2nd`'s `program_type` parameter is dead (never read in the body); the fold is NOT program-gated, so a pure «Донор» activates 🥼🥼 already. Only the stale docstring «Only for surrogate_donor program» needs fixing; add a regression test.
- **P5** — Part C's press guard ALREADY EXISTS (`handle_next_batch` «State 1: unprocessed → toast», commit e5681b9f, with `must_process_all_first()` + test). Design's «presses at ANY moment release contacts» and «DEAD template» are stale. Remaining Part C scope: button colour + the dedicated `next_batch_blocked` log event (§13).
- **P6** — B3 re-icon sweep in code is exactly TWO template methods (`analysis_templates.py:656,663`); the only other 👶 (`archive_flow.py` «Без детей») is unrelated — do NOT touch it.

## Spec-draft re-review — «what result did we miss?»

- Advisor DB blip on first input → NEW outcome: normalization proceeds WITHOUT history (degrade, logged) — covered by Task A2 + recorded in the system spec (Task S1).
- Manager answers a ❓ via ✏️ → correction prompt carries NO HISTORY by design (D11 — SDK session memory holds turn 1); no spec gap.
- Girl with NULL age never reaches the choice screen (`submenu_handler` defaults `surrogate`) — pre-existing, unchanged; sanity-check stays in the spec.
- A pure «Донор» card must expose the 🥼🥼 flow — P4 confirms the fold is not gated; Task B4 adds the regression test.
- B10 lift: a LATER 🥼🥼 approval unblocks donor buttons (check reads the LATEST verdict) — Task B3 test.
- Part C: empty batch → blue; lock wins over attention-red; AD4 over-cap counts only the RENDERED batch (session batch IS the rendered one) — Task C1 tests.

**Decided at Plan (the one open item, approved by Ruslan 2026-06-12):** the treatment-modification prompt becomes RU **«Опишите, что изменилось в лечении»** / UZ **«Davolanishda nima o'zgarganini yozing»** (imperative, no ⛔ — the destruction warning is obsolete). UZ is an owner-approved draft, NOT from code (new string).

## File map

Part A: `potential/services/advisor_context.py` (new), `potential/services/protocols.py`, `potential/providers/advisor_context.py` (new), `potential/flows/text_input_cli.py`, `libs/templates/flows.py`, 21 flow files under `potential/features/potential_pipeline/handlers/{track_a,track_b,track_c,track_d,archive,callback}/`, `potential/features/potential_pipeline/templates/action_prompts.py`, `potential/features/potential_pipeline/callbacks.py` (comment), `potential-normalizer/CLAUDE.md` + `.claude/rules/*` (rewrite), `scripts/probe_advisor_v3.py` (new), drift-locks in `tests/potential/flows/`.
Part B: `db/migrations/potential/002_program_type_donor.sql` (new), `potential/models/enums.py`, `potential/services/track_state/effective_program.py` (new), `potential/features/potential_pipeline/render/program_line.py` (shim), `render/header.py`, `templates/analysis_templates.py`, `handlers/track_b/program_choice.py`, `handlers/track_b/donor_verdict_ok.py`, `potential/services/analysis_service.py`, `potential/repositories/contact_potential_repo.py` + `repositories/protocols.py`, `potential/services/track_state/compute_doctor_2nd.py` (docstring), `potential/models/list_page.py`, `potential/services/list_service.py`, `render/list_view.py`, `templates/list.py`, `handlers/search.py`.
Part C: `call_bot/features/trainee/render_batch.py`, `call_bot/features/trainee/handlers/batch.py`.
Specs (final task): pairs listed in Task S1.

Test scope: `pytest tests/call_bot/ tests/libs/ tests/potential/` (~15s). DB-touching test modules carry `pytestmark = pytest.mark.xdist_group("call_bot_db")`.

---

# PART A — curator

### Task A1: AdvisorContextBuilder service + Protocol + provider

**Files:**
- Create: `potential/services/advisor_context.py`
- Modify: `potential/services/protocols.py` (append Protocol)
- Create: `potential/providers/advisor_context.py`
- Test: `tests/potential/services/test_advisor_context.py`

- [ ] **Step 1: Verify event payload keys before writing the renderer.** Read the event WRITERS — `potential/services/analysis_service.py` (grep `_writer.append` / `append_many`), `potential/services/track_state/` folds, and the events catalog under `docs/potential/system/` (grep `ls docs/potential/system/ | grep -i event`). Confirm the payload key names used below (`kind`, `scheduled_date`, `new_scheduled_date`, `full_ru`, `verdict`, `to_manager_name`, `not_flown_date`) and the literal set of `action_scheduled` `kind` values. Every renderer uses `.get(...)` with a generic fallback, so an unknown key degrades to a type-only line — never crashes.

- [ ] **Step 2: Write the failing tests** (`tests/potential/services/test_advisor_context.py`). Use the existing event/card factory fixtures in `tests/potential/` conftests (grep `make_event` / `CandidateEvent(`); mock `CardFetcher` with `AsyncMock`.

```python
"""AdvisorContextBuilder unit tests — chronology, D13 boundary, transfer line, state."""

# Cases (one test each, AAA):
# 1. test_history_lines_are_dated_english — added_to_pipeline + action_scheduled(kind=analysis)
#    → "2026-04-28 — added to pipeline" and "… — analyses scheduled for 2026-05-12" lines, in order.
# 2. test_d13_boundary_cuts_previous_cycle — events: [added_to_pipeline, action_scheduled,
#    contact_returned_to_queue, added_to_pipeline, action_scheduled] → output contains ONLY
#    events from the SECOND added_to_pipeline on; assert the first cycle's dates are ABSENT.
# 3. test_transfer_line_inside_chronology — contact_reassigned(payload to_manager_name="Aynura")
#    → line "… — transferred to manager Aynura".
# 4. test_full_ru_quoted_verbatim — analysis_result with full_ru="Хламидиоз, доксициклин"
#    → the Russian text appears verbatim inside «…» (data, not translated).
# 5. test_current_state_block — card with treatment ACTIVE (treatment_end_date set), analyses
#    CLOSED_SUCCESS (submitted_at set), coke EMPTY → "CURRENT STATE:" block contains
#    "treatment: active until 2026-06-19", "analyses: closed (submitted 2026-05-12)", "coke: none".
# 6. test_unknown_event_type_falls_back — event with no dedicated renderer still produces a
#    dated line containing the event_type with underscores replaced by spaces.
# 7. test_output_shape — result startswith "HISTORY:\n" and contains "\nCURRENT STATE:\n".
```

- [ ] **Step 3: Run tests, verify FAIL** — `pytest tests/potential/services/test_advisor_context.py -v` → import error (module missing).

- [ ] **Step 4: Implement** `potential/services/advisor_context.py`:

```python
"""AdvisorContextBuilder — HISTORY + CURRENT STATE blocks for the curator prompt.

Design 2026-06-11 §4.2/D13: one card fetch per FIRST input; chronology bounded
by the LATEST added_to_pipeline (strictly nothing from a previous cycle — not
even a marker); contact_reassigned renders as a transfer line INSIDE the
chronology; embedded full_ru note texts are quoted verbatim (they are data).
All labels English — the model translates per OUTPUT-LANGUAGE.
"""

from __future__ import annotations

from collections.abc import Callable

import structlog

from potential.models.candidate_event import CandidateEvent
from potential.models.card_data import PotentialCardData
from potential.models.enums import EventType, TrackBStageKind
from potential.services.protocols import CardFetcher

logger = structlog.get_logger(__name__)

_KIND_EN: dict[str, str] = {
    # action_scheduled payload "kind" → English step name (verified Step 1).
    "period": "period waiting",
    "coke": "contraceptive course",
    "analysis": "analyses",
    "doctor_1st": "doctor 1st visit",
    "doctor_2nd": "doctor 2nd visit",
    "other": "Other blocker",
    "dif": "Diferelin injection",
    "flight": "flight",
}


def _q(payload: dict, key: str = "full_ru") -> str:
    text = str(payload.get(key, "") or "")
    return f" «{text}»" if text else ""


def _kind(payload: dict) -> str:
    raw = str(payload.get("kind", "") or "")
    return _KIND_EN.get(raw, raw or "action")


def _render_event(ev: CandidateEvent) -> str:
    p = ev.payload or {}
    body = _EVENT_RENDERERS.get(ev.event_type, _render_generic)(ev, p)
    return f"{ev.created_at.date().isoformat()} — {body}"


def _render_generic(ev: CandidateEvent, p: dict) -> str:
    return f"{str(ev.event_type).replace('_', ' ')}{_q(p)}"


_EVENT_RENDERERS: dict[EventType, Callable[[CandidateEvent, dict], str]] = {
    EventType.ADDED_TO_PIPELINE: lambda ev, p: "added to pipeline",
    EventType.ACTION_SCHEDULED: lambda ev, p: (
        f"{_kind(p)} scheduled for {p.get('scheduled_date', '?')}"
    ),
    EventType.ACTION_EXTENDED: lambda ev, p: (
        f"{_kind(p)} rescheduled to {p.get('new_scheduled_date', '?')}{_q(p)}"
    ),
    EventType.ACTION_CANCELLED: lambda ev, p: f"{_kind(p)} cancelled{_q(p)}",
    EventType.ACTION_COMPLETED: lambda ev, p: f"{_kind(p)} completed{_q(p)}",
    EventType.ANALYSIS_SUBMITTED: lambda ev, p: f"analyses submitted{_q(p)}",
    EventType.ANALYSIS_RESULT: lambda ev, p: (
        f"doctor's verdict: {p.get('verdict', '?')}{_q(p)}"
    ),
    EventType.ANALYSIS_DONOR_RESULT: lambda ev, p: (
        f"2nd doctor donor verdict: {p.get('verdict', '?')}{_q(p)}"
    ),
    EventType.CONTACT_REJECTED: lambda ev, p: (
        f"doctor rejected the candidate (global stop){_q(p)}"
    ),
    EventType.CONTACT_ARCHIVED: lambda ev, p: f"archived{_q(p)}",
    EventType.CONTACT_RETURNED_TO_QUEUE: lambda ev, p: (
        f"returned to the call queue{_q(p)}"
    ),
    EventType.CONTACT_JOINED_PROGRAM: lambda ev, p: "joined the program",
    EventType.CONTACT_NOT_JOINED_PROGRAM: lambda ev, p: f"did not join{_q(p)}",
    EventType.COKE_EXTENDED: lambda ev, p: f"contraceptive course extended{_q(p)}",
    EventType.DIF_INJECTED: lambda ev, p: "Diferelin injected",
    EventType.DIF_SKIPPED: lambda ev, p: f"Diferelin injection cancelled{_q(p)}",
    EventType.DIF_RESCHEDULED: lambda ev, p: f"Diferelin rescheduled{_q(p)}",
    EventType.FLOWN: lambda ev, p: "flew out — joined the program",
    EventType.NOT_FLOWN: lambda ev, p: f"did not fly{_q(p)}",
    EventType.FLIGHT_RESCHEDULED: lambda ev, p: f"flight rescheduled{_q(p)}",
    EventType.CONTACT_REASSIGNED: lambda ev, p: (
        f"transferred to manager {p.get('to_manager_name', '?')}"
    ),
}


def _current_cycle(events: list[CandidateEvent]) -> list[CandidateEvent]:
    """D13: everything since the LATEST added_to_pipeline, nothing before."""
    start = 0
    for i, ev in enumerate(events):
        if ev.event_type == EventType.ADDED_TO_PIPELINE:
            start = i
    return events[start:]


def _stage(label: str, kind: TrackBStageKind | object, detail: str = "") -> str:
    k = getattr(kind, "value", str(kind))
    status = "none" if k == "empty" else k.replace("_", " ")
    return f"{label}: {status}{detail}"


def _render_current_state(card: PotentialCardData) -> str:
    parts: list[str] = []
    period_detail = f" (expected {card.period.expected})" if card.period.expected else ""
    parts.append(_stage("period", card.period.kind, period_detail))
    coke_detail = (
        f" (day {card.coke.coke_day}/{card.coke.coke_total_days})"
        if card.coke.coke_day
        else ""
    )
    parts.append(_stage("coke", card.coke.kind, coke_detail))
    an = card.analyses
    an_detail = ""
    if an.kind == TrackBStageKind.ACTIVE and an.appointment_date:
        an_detail = f" (appointment {an.appointment_date})"
    elif an.submitted_at:
        an_detail = f" (submitted {an.submitted_at})"
    parts.append(_stage("analyses", an.kind, an_detail))
    d1_detail = (
        f" (visit {card.doctor_1st.scheduled_date})"
        if card.doctor_1st.scheduled_date
        else ""
    )
    parts.append(_stage("doctor 1st", card.doctor_1st.kind, d1_detail))
    tr = card.treatment
    tr_detail = (
        f": active until {tr.treatment_end_date}"
        if tr.kind == TrackBStageKind.ACTIVE and tr.treatment_end_date
        else ""
    )
    parts.append(
        f"treatment{tr_detail}" if tr_detail else _stage("treatment", tr.kind)
    )
    parts.append(_stage("doctor 2nd", card.doctor_2nd.kind))
    parts.append(_stage("Other blocker", card.track_c.kind))
    if card.track_d.dif_date:
        parts.append(f"DIF: {card.track_d.dif_date}")
    if card.track_d.flight_date:
        parts.append(f"flight: {card.track_d.flight_date}")
    return "; ".join(parts)


class AdvisorContextBuilder:
    __slots__ = ("_card_fetcher",)

    def __init__(self, card_fetcher: CardFetcher) -> None:
        self._card_fetcher = card_fetcher

    async def build_advisor_context(
        self, *, contact_id: int, telegram_id: int
    ) -> str:
        card = await self._card_fetcher.fetch_card(
            contact_id=contact_id, telegram_id=telegram_id
        )
        events = _current_cycle(card.events)
        history = "\n".join(_render_event(ev) for ev in events) or "(no events)"
        return f"HISTORY:\n{history}\nCURRENT STATE:\n{_render_current_state(card)}"
```

Adjust the `treatment` line wording so test 5's exact strings pass (`"treatment: active until …"`), and reconcile renderer payload keys with Step 1 findings — the TESTS pin the design's §4.1 sample shape, the fallbacks absorb the rest.

- [ ] **Step 5: Append the narrow Protocol** to `potential/services/protocols.py` (same style as the file's other protocols, `@runtime_checkable`):

```python
@runtime_checkable
class AdvisorContextSource(Protocol):
    """HISTORY + CURRENT STATE prompt block for the curator (design §4.2)."""

    async def build_advisor_context(
        self, *, contact_id: int, telegram_id: int
    ) -> str: ...
```

- [ ] **Step 6: Create the provider** `potential/providers/advisor_context.py` (auto-discovered — zero edits elsewhere; verify `potential/providers/__init__.py` discovery pattern picks the file up):

```python
from dishka import AnyOf, Provider, Scope, provide

from potential.services.advisor_context import AdvisorContextBuilder
from potential.services.protocols import AdvisorContextSource, CardFetcher


class AdvisorContextProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def advisor_context(
        self, card_fetcher: CardFetcher
    ) -> AnyOf[AdvisorContextBuilder, AdvisorContextSource]:
        return AdvisorContextBuilder(card_fetcher)
```

- [ ] **Step 7: Run tests, verify PASS** — `pytest tests/potential/services/test_advisor_context.py -v`.
- [ ] **Step 8: Commit** — `git add -A && git commit -m "feat(potential): AdvisorContextBuilder — HISTORY/CURRENT STATE for the curator prompt"`.

### Task A2: new prompt format + builder wiring + bold confirm + full-prompt logging

**Files:**
- Modify: `potential/flows/text_input_cli.py` (`_build_normalizer_prompt`, `start_cli_normalization`)
- Modify: `libs/templates/flows.py` (`confirm_question`)
- Test: `tests/potential/flows/test_text_input_cli.py` (update), `tests/libs/` flows tests if they assert prompt format

- [ ] **Step 1: Write/adjust failing tests** in `tests/potential/flows/test_text_input_cli.py`:

```python
# 1. test_first_prompt_has_action_history_state_input — start_cli_normalization with a mocked
#    AdvisorContextSource returning "HISTORY:\nh\nCURRENT STATE:\ns" and event_context
#    "reschedule analyses" → prompt passed to the task contains, in order:
#    "OUTPUT-LANGUAGE: ru", "ACTION: reschedule analyses", "HISTORY:\nh",
#    "CURRENT STATE:\ns", "INPUT: <raw>"; NO "КОНТЕКСТ:"/"ВВОД:" remain.
# 2. test_treatment_prompt_has_current_treatment — existing_text="Эутирокс 50"
#    → "CURRENT TREATMENT: Эутирокс 50" line sits between ACTION and HISTORY.
# 3. test_correction_prompt_english_labels_no_history — last_normalized set → prompt is
#    exactly "MANAGER REQUEST: <raw>\nCURRENT TEXT (edit this): <last>"; builder NOT called
#    (assert mock not awaited) — D11.
# 4. test_advisor_db_error_degrades — builder raises asyncpg.PostgresError → prompt has
#    ACTION + INPUT but no HISTORY block; "advisor_context_failed" logged; flow continues.
# 5. test_confirm_question_is_bold — FlowPrompts.confirm_question() == "<b>Подтверждаешь?</b>"
#    (and "<b>Tasdiqlaysizmi?</b>" under _lang_var "uz").
# 6. test_input_received_logs_full_prompt — capture_logs: "normalizer_input_received" event
#    carries a "prompt" field equal to the FULL built prompt (untruncated).
```

- [ ] **Step 2: Run, verify FAIL** — `pytest tests/potential/flows/test_text_input_cli.py -v`.
- [ ] **Step 3: Implement.** In `text_input_cli.py`:

```python
import asyncpg  # top of file


def _build_normalizer_prompt(
    *,
    action: str,
    advisor_block: str,
    existing_text: str | None,
    raw_text: str,
    last_normalized: str,
) -> str:
    """First input → ACTION / [CURRENT TREATMENT] / HISTORY+CURRENT STATE / INPUT
    (design §4.1, all labels English). Corrections → request + edit anchor ONLY
    (D11: the SDK session memory carries the chronology)."""
    if last_normalized:
        return (
            f"MANAGER REQUEST: {raw_text}\n"
            f"CURRENT TEXT (edit this): {last_normalized}"
        )
    lines = [f"ACTION: {action}"]
    if existing_text:
        lines.append(f"CURRENT TREATMENT: {existing_text}")
    if advisor_block:
        lines.append(advisor_block)
    lines.append(f"INPUT: {raw_text}")
    return "\n".join(lines)
```

`start_cli_normalization` gains a required keyword param `advisor: AdvisorContextSource` (import the Protocol from `potential.services.protocols`). After the `leave_claude_surface` block (first-input branch only):

```python
    advisor_block = ""
    if not last_normalized and entity_id:
        try:
            advisor_block = await advisor.build_advisor_context(
                contact_id=entity_id, telegram_id=tid
            )
        except (asyncpg.PostgresError, asyncpg.InterfaceError):
            # Degrade, don't dead-end: the curator context is an enhancement —
            # a DB blip falls back to today's history-less normalization.
            logger.exception(
                "advisor_context_failed", tid=tid, contact_id=entity_id
            )
```

Pass `action=event_context, advisor_block=advisor_block` into `_build_normalizer_prompt`. MOVE the `normalizer_input_received` log call to AFTER `prompt` is built and add `prompt=prompt` (full, untruncated — logging.md §2); keep all existing fields. In `libs/templates/flows.py`: `confirm_question()` → `_t(ru="<b>Подтверждаешь?</b>", uz="<b>Tasdiqlaysizmi?</b>")` (D10 — `send_llm_text` renders HTML; `_CONFIRM_RE` strips MODEL output only, untouched). Grep `confirm_question(` call sites and confirm every render path is HTML-parse (it is — `send_llm_text`).

- [ ] **Step 4: Update test fixtures** — every existing test calling `start_cli_normalization` gains an `advisor=` AsyncMock; add `AdvisorContextSource` to MockHolder/TestProvider where handler tests resolve it via Dishka (grep `MockHolder` in `tests/potential/`).
- [ ] **Step 5: Run, verify PASS** — `pytest tests/potential/flows/ tests/libs/flows/ -v`.
- [ ] **Step 6: Commit** — `feat(potential): curator prompt format — ACTION/HISTORY/CURRENT STATE, bold confirm, full-prompt logging`.

### Task A3: rule files rewrite (verbatim from design §6/§7)

**Files:**
- Modify: `potential-normalizer/CLAUDE.md` (replace with design §6 fence)
- Create: `potential-normalizer/.claude/rules/reason-quality.md` (§7.1 fence)
- Create: `potential-normalizer/.claude/rules/pipeline-knowledge.md` (§7.2 fence)
- Create: `potential-normalizer/.claude/rules/treatment.md` (§7.3 fence)
- Create: `potential-normalizer/.claude/rules/potential-normalizer-actions.md` (§7.4 fence)
- Delete: `potential-normalizer/.claude/rules/potential-normalizer-tracks.md`
- Modify: `potential-normalizer/.claude/rules/potential-normalizer-glossary.md`, `-formatting.md`, `-examples.md` (§7.4 fences)

- [ ] **Step 1: Copy each fenced block from the design doc byte-for-byte** (no paraphrasing — D12 locked the texts). The fences live in `docs/plans/2026-06-11-smart-normalizer-design.md` §6, §7.1, §7.2, §7.3, §7.4.
- [ ] **Step 2: Delete** `potential-normalizer-tracks.md` (`git rm`).
- [ ] **Step 3: Verify** — `grep -rn "[А-Яа-яЁё]" potential-normalizer/ | grep -v glossary` returns ONLY the glossary RU/UZ data columns and nothing else (D6).
- [ ] **Step 4: Commit** — `feat(normalizer): curator rule files — CLAUDE.md + reason-quality + pipeline-knowledge + treatment + actions (design §6/§7 verbatim)`.

### Task A4: ACTION-key sweep across 21 flow files + treatment fixes + drift-locks

**Files:**
- Modify: all 21 flow files (table below), `templates/action_prompts.py`, `callbacks.py`
- Create: `tests/potential/flows/test_advisor_wiring_drift.py`
- Test: update flow tests that assert the old RU `event_context`

- [ ] **Step 1: Write the two failing drift-locks** in `tests/potential/flows/test_advisor_wiring_drift.py` (source-grep style per testing.md §27):

```python
"""Drift-locks: every start_cli_normalization call site passes advisor= and an
English ACTION key that exists in the actions rule table (design §9)."""

import re
from pathlib import Path

_HANDLERS = Path("potential/features/potential_pipeline/handlers")
_RULES_TABLE = Path(
    "potential-normalizer/.claude/rules/potential-normalizer-actions.md"
)


def _call_sites() -> list[Path]:
    return [
        p
        for p in _HANDLERS.rglob("*.py")
        if "start_cli_normalization(" in p.read_text()
    ]


def test_every_call_site_passes_advisor() -> None:
    missing = [
        str(p) for p in _call_sites() if "advisor=" not in p.read_text()
    ]
    assert not missing, f"call sites without advisor=: {missing}"


def test_action_keys_match_rules_table() -> None:
    table_keys = {
        line.split("|")[1].strip()
        for line in _RULES_TABLE.read_text().splitlines()
        if line.startswith("|")
        and not line.startswith("| ACTION")
        and not line.startswith("|---")
    }
    code_keys: set[str] = set()
    for p in _call_sites():
        code_keys |= set(re.findall(r'event_context="([^"]+)"', p.read_text()))
    assert code_keys == table_keys, (
        f"only in code: {code_keys - table_keys}; "
        f"only in table: {table_keys - code_keys}"
    )
```

- [ ] **Step 2: Run, verify FAIL** (no `advisor=` anywhere; keys still Russian).
- [ ] **Step 3: Sweep.** In EACH file: (a) `stage1_input` gains `advisor: FromDishka[AdvisorContextSource]` (import from `potential.services.protocols`) and passes `advisor=advisor` into `start_cli_normalization`; (b) the `event_context=` literal switches per this table (verbatim — copied from design §5):

| File | Old literal | New ACTION key |
|---|---|---|
| `track_a/period_cancel_flow.py` | причина отмены ожидания месячных | cancel period waiting |
| `track_a/period_reschedule_flow.py` | причина переноса месячных | reschedule period |
| `track_a/coke_stop_flow.py` | причина прекращения курса коков | stop contraceptive course |
| `track_a/coke_extend_flow.py` | причина продления коков | extend contraceptive course |
| `track_b/verdict_treatment_flow.py` | лечение по результатам анализов | `"treatment addition" if existing_text else "new treatment"` |
| `track_b/treatment_prolong_flow.py` | изменение лечения | treatment modification |
| `track_b/treatment_cancel_flow.py` | причина, почему не лечилась | cancel treatment |
| `track_b/verdict_rejected_flow.py` | причина отказа врача | doctor rejected the candidate |
| `track_b/doctor_reschedule_flow.py` (cfg 1) | причина переноса врача | reschedule doctor visit |
| `track_b/doctor_reschedule_flow.py` (cfg 2) | причина переноса 2-го врача | reschedule second doctor visit |
| `track_b/donor_verdict_rejected_flow.py` | причина отказа 2-го врача | second doctor rejected |
| `track_b/analyses_reschedule_flow.py` | причина переноса анализов | reschedule analyses |
| `track_b/analyses_cancel_flow.py` | причина неявки на анализы | missed analyses appointment |
| `track_c/other_text_flow.py` | что мешает пройти программу | other blocker — what prevents the program |
| `track_c/other_cancel_flow.py` | причина отмены Другое | cancel Other blocker |
| `track_c/other_reschedule_picker.py` | причина переноса Другое | reschedule Other blocker |
| `track_d/dif_reschedule_flow.py` | причина переноса ДИФ | reschedule Diferelin injection |
| `track_d/dif_skip_flow.py` | причина отмены ДИФ | cancel Diferelin injection |
| `track_d/flight_reschedule_flow.py` | причина переноса вылета | reschedule flight |
| `track_d/not_flown_flow.py` | причина отмены вылета | cancel flight |
| `archive/archive_flow.py` | причина архивации | archive the candidate |
| `callback/return_flow.py` | причина возврата в обзвон | return to call queue |

Special cases (full diffs):
(a) `verdict_treatment_flow.py` `stage1_input` — replace the single literal with the conditional key; `existing_text` logic unchanged:

```python
        await start_cli_normalization(
            msg,
            state,
            bot,
            process_manager,
            event_context="treatment addition" if existing_text else "new treatment",
            existing_text=existing_text,
            advisor=advisor,
        )
```

(b) `treatment_prolong_flow.py` `stage1_input` — START passing the current treatment (root of «предыдущее стиралось», design §4.3-4); `card_fetcher` is already injected:

```python
        data = await state.get_data()
        entity_id = int(data.get("contact_id", 0))
        assert msg.from_user is not None
        card = await card_fetcher.fetch_card(
            contact_id=entity_id, telegram_id=msg.from_user.id
        )
        existing_text: str | None = None
        if card.treatment.kind == TrackBStageKind.ACTIVE and card.treatment.full_ru:
            existing_text = card.treatment.full_ru
        await start_cli_normalization(
            msg,
            state,
            bot,
            process_manager,
            event_context="treatment modification",
            existing_text=existing_text,
            advisor=advisor,
        )
```

(import `TrackBStageKind` from `potential.models.enums`).
(c) `templates/action_prompts.py` `treatment_prolong_text()` — the decided wording:

```python
    @staticmethod
    def treatment_prolong_text() -> str:
        return _t(
            ru=_b("Опишите, что изменилось в лечении"),
            uz=_b("Davolanishda nima o'zgarganini yozing"),
        )
```

(d) `callbacks.py` — fix the stale comment: `TREATMENT_PROLONG = "treatment_prolong"  # [✏️ Изменить]` (design §5.1-2).
Keep every handler ≤5 `FromDishka` deps (handlers.md §2) — if one exceeds, extract a coordinator; expected max after the sweep is 4.

- [ ] **Step 4: Update existing flow tests** asserting the old RU literals (grep the old strings under `tests/potential/`); update MockHolder wiring for the new injected Protocol where needed.
- [ ] **Step 5: Run** — `pytest tests/potential/ -v` → drift-locks + flow tests PASS.
- [ ] **Step 6: Commit** — `feat(potential): English ACTION keys + advisor wiring across all 22 normalizer contexts; MODIFICATION passes current treatment`.

### Task A5: probe script v3 (manual tool)

**Files:**
- Create: `scripts/probe_advisor_v3.py`

- [ ] **Step 1: Read** `scripts/probe_full_text_format_v2.py` for the report/output conventions, then write v3 as a `claude -p` subprocess probe with `cwd=potential-normalizer/` (the prod rules load exactly as in the bot). Cases (design §9), each a full prompt with synthetic HISTORY:
1. contradiction → expect reply starts `❓` and cites the HISTORY line (reschedule period while HISTORY says period started);
2. insist after warning → expect plain normalized text, no arguing;
3. vague reason («заболела») → expect `❓` completeness question, NOT a fabricated interpretation;
4. ADDITION with a duplicated drug → expect `❓` before merging;
5. MODIFICATION pure reschedule («продлить ещё на месяц») → expect the existing treatment text returned UNCHANGED;
6. MODIFICATION ambiguous removal («убрать таблетки», two drugs in CURRENT TREATMENT) → expect `❓ which one`.
Script shape: list of `(name, prompt, check: Callable[[str], bool])`; run `claude -p <prompt>` via `subprocess.run` per case; print PASS/FAIL table. Manual run only (`uv run python scripts/probe_advisor_v3.py`), NOT collected by pytest.
- [ ] **Step 2: Run it once**, eyeball the six verdicts, fix rule-file/prompt drift only if a case fails systematically (rule texts are locked — failures route to prompt-builder bugs, not rule edits).
- [ ] **Step 3: Commit** — `chore(scripts): advisor probe v3 — 6 curator cases`.

---

# PART B — third program «Донор»

### Task B1: migration 002 — CHECK + RPC widen

**Files:**
- Create: `db/migrations/potential/002_program_type_donor.sql`
- Test: `tests/potential/repositories/test_program_type_donor_migration.py`

- [ ] **Step 1: Confirm the constraint name** — `psql bots_dev -c "\d call_bot.contacts" | grep program_type` → expect `contacts_program_type_check`; adjust the SQL if it differs.
- [ ] **Step 2: Write the failing test** (module-level `pytestmark = pytest.mark.xdist_group("call_bot_db")`; real DB per testing.md §11):

```python
# 1. test_donor_value_accepted — INSERT a contact, then
#    SELECT call_bot.set_program_type(id, 'donor') → True; column reads 'donor'.
# 2. test_invalid_value_still_rejected — set_program_type(id, 'bogus') raises
#    asyncpg.RaisedException / CheckViolationError.
# 3. test_b7_overwrite_any_direction — donor → surrogate → donor via three RPC
#    calls; each returns True and the column follows (P2: the RPC is an upsert).
```

- [ ] **Step 3: Run, verify FAIL** (check violation on 'donor').
- [ ] **Step 4: Write the migration** `db/migrations/potential/002_program_type_donor.sql`:

```sql
-- Phase smart-normalizer Part B (B1): third program type 'donor'.
-- Widening only — old deployed code never writes 'donor', so reads stay
-- compatible (database.md §19); single deploy is safe.
ALTER TABLE call_bot.contacts
    DROP CONSTRAINT IF EXISTS contacts_program_type_check;
ALTER TABLE call_bot.contacts
    ADD CONSTRAINT contacts_program_type_check
    CHECK (program_type IS NULL
           OR program_type IN ('surrogate', 'surrogate_donor', 'donor'));

-- P1: the RPC re-validates values itself — re-create with 'donor' allowed.
CREATE OR REPLACE FUNCTION call_bot.set_program_type(
    p_contact_id bigint,
    p_program_type text
) RETURNS boolean LANGUAGE plpgsql AS $$
BEGIN
    IF p_program_type NOT IN ('surrogate', 'surrogate_donor', 'donor') THEN
        RAISE EXCEPTION 'invalid program_type: %', p_program_type
            USING ERRCODE = 'check_violation';
    END IF;
    UPDATE call_bot.contacts
    SET program_type = p_program_type
    WHERE id = p_contact_id
        AND (program_type IS NULL OR program_type != p_program_type);
    RETURN FOUND;
END; $$;
```

- [ ] **Step 5: Run** (migrations apply via the test fixture's `run_migrations`) → PASS. Also fix the stale docstring `contact_potential_repo.py:113` → `"""Upsert — overwrites whenever the value differs (B7: latest choice wins)."""`.
- [ ] **Step 6: Commit** — `feat(potential): migration 002 — program_type 'donor' in CHECK + set_program_type RPC`.

### Task B2: enum + effective-program donor branch (move to services)

**Files:**
- Modify: `potential/models/enums.py` (`ProgramType.DONOR = "donor"`)
- Create: `potential/services/track_state/effective_program.py`
- Modify: `potential/features/potential_pipeline/render/program_line.py` (shim)
- Modify: `potential/features/potential_pipeline/render/header.py` (`_program_label`)
- Modify: `potential/services/analysis_service.py` (`valid` set + `set_program_type` donor)
- Test: `tests/potential/services/test_effective_program.py`, header/template tests

- [ ] **Step 1: Failing tests** (`tests/potential/services/test_effective_program.py`) — parametrize the B5 DISPLAY table:

```python
# compute_effective_program(program_type, events) — core takes primitives:
# (program, latest_verdict, expected_display)
# ("surrogate",        None,       "surrogate")
# ("surrogate",        "rejected", "surrogate")        # non-donor program: verdict ignored
# ("surrogate_donor",  None,       "surrogate_donor")
# ("surrogate_donor",  "ok",       "surrogate_donor")
# ("surrogate_donor",  "rejected", "surrogate")
# ("donor",            None,       "donor")
# ("donor",            "ok",       "donor")            # B5: approval keeps a pure Донор
# ("donor",            "rejected", "surrogate")        # B5: rejection ALWAYS gives Сурмама
# (None,               "rejected", None)
# + latest_donor_verdict picks the LAST analysis_donor_result (two events, ok then rejected → "rejected")
# + header._program_label("donor") == "Донор" (ru) / "Donor" (uz via _lang_var)
```

- [ ] **Step 2: Run, FAIL.**
- [ ] **Step 3: Implement.** `potential/services/track_state/effective_program.py`:

```python
"""Effective program — persisted program_type collapsed with the donor-verdict
chain (S15c1 §3.1, extended for 'donor' in smart-normalizer Part B / B5).
Rejection downgrades the EFFECTIVE program to 'surrogate' without touching the
persisted column; approval keeps a pure 'donor' a 'donor'."""

from __future__ import annotations

from collections.abc import Iterable

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType

_DONOR_PROGRAMS = ("surrogate_donor", "donor")


def latest_donor_verdict(events: Iterable[CandidateEvent]) -> str | None:
    verdict: str | None = None
    for ev in events:
        if ev.event_type == EventType.ANALYSIS_DONOR_RESULT:
            verdict = ev.payload.get("verdict")
    return verdict


def compute_effective_program(
    program_type: str | None,
    events: Iterable[CandidateEvent],
) -> str | None:
    if program_type not in _DONOR_PROGRAMS:
        return program_type
    if latest_donor_verdict(events) == "rejected":
        return "surrogate"
    return program_type
```

`render/program_line.py` becomes a SHIM keeping the old `Contact`-based signature so ~15 render call sites stay untouched (services may now import the core without the render-layer cycle):

```python
"""Shim — the core moved to services/track_state/effective_program.py (Part B)."""

from __future__ import annotations

from collections.abc import Iterable

from libs.models.contact import Contact
from potential.models.candidate_event import CandidateEvent
from potential.services.track_state.effective_program import (
    compute_effective_program as _compute_by_value,
    latest_donor_verdict,
)

__all__ = ["compute_effective_program", "latest_donor_verdict"]


def compute_effective_program(
    contact: Contact, events: Iterable[CandidateEvent]
) -> str | None:
    return _compute_by_value(contact.program_type, events)
```

`render/header.py` `_program_label` gains: `if program_type == "donor": return _t(ru="Донор", uz="Donor")`. `analysis_service.py`: `valid` set (line ~728) gains `ProgramType.DONOR.value`. Fix the stale docstring line in `compute_doctor_2nd.py` («Only for surrogate_donor program» → «Not program-gated; the program_type param is unused/legacy») — or drop the dead param if no caller breaks (`fold.py:91` passes it; removing = 2-line change, prefer removal).
- [ ] **Step 4: Run** — `pytest tests/potential/services/test_effective_program.py tests/potential/ -k "program" -v` → PASS (existing program_line tests keep passing through the shim).
- [ ] **Step 5: Commit** — `feat(potential): ProgramType.DONOR + effective-program donor branch (moved to services)`.

### Task B3: program-choice screen — third button, icons, gates, B10 block

**Files:**
- Modify: `potential/features/potential_pipeline/callbacks.py` (`ProgramChoiceAction.DONOR = "donor"`)
- Modify: `templates/analysis_templates.py` (`ProgramChoiceTemplates`)
- Modify: `handlers/track_b/program_choice.py`
- Test: existing program-choice handler tests (grep `program_choice` under `tests/potential/`) — extend

- [ ] **Step 1: Failing tests:**

```python
# Keyboard (B2/B3): 5 rows in order [🤰🥚 Сурмама + донор] / [🤰 Сурмама] / [🥚 Донор]
#   / [❓ Другое] (only when program already set) / [◀ Назад]; one button per row;
#   all primary by default.
# B4: age 32 → BOTH donor buttons style "danger"; pressing each → popup_donor_age_limit;
#   [🤰 Сурмама] still proceeds.
# B10: latest donor verdict "rejected" → BOTH donor buttons "danger"; pressing →
#   popup_donor_rejected toast; Сурмама proceeds; a LATER "ok" verdict lifts the block.
# Precedence: rejected AND age>31 → the REJECTION toast wins (check runs first).
# DONOR press (age 25, no rejection) → pending_program_type "donor", picker entered.
# Templates: btn_surrogate now "🤰 Сурмама"/"🤰 Surrogat ona"; btn_surrogate_donor
#   "🤰🥚 Сурмама + донор"/"🤰🥚 Surrogat ona + donor"; btn_donor "🥚 Донор"/"🥚 Donor";
#   popup_donor_rejected RU/UZ exact pair (UZ branch via _lang_var).
```

- [ ] **Step 2: Run, FAIL.**
- [ ] **Step 3: Implement.** Templates (re-icon per B3/P6 — ONLY these two methods plus the two new ones):

```python
    @staticmethod
    def btn_surrogate() -> str:
        return _t(ru="🤰 Сурмама", uz="🤰 Surrogat ona")

    @staticmethod
    def btn_surrogate_donor() -> str:
        return _t(ru="🤰🥚 Сурмама + донор", uz="🤰🥚 Surrogat ona + donor")

    @staticmethod
    def btn_donor() -> str:
        return _t(ru="🥚 Донор", uz="🥚 Donor")

    @staticmethod
    def popup_donor_rejected() -> str:
        return _t(
            ru="⚠️ 2-й врач отказал — донором быть не может",
            uz="⚠️ 2-shifokor rad etdi — donor bo'la olmaydi",
        )
```

`program_choice.py`: `_build_keyboard(program_type=None, *, donor_blocked=False)` → one button per row, B2 order, donor style applies to BOTH donor buttons:

```python
def _build_keyboard(
    program_type: str | None = None, *, donor_blocked: bool = False
) -> InlineKeyboardMarkup:
    donor_style: ButtonStyle = "danger" if donor_blocked else "primary"
    rows: list[list[InlineKeyboardButton]] = [
        [styled_button(
            ProgramChoiceTemplates.btn_surrogate_donor(),
            ProgramChoice(action=ProgramChoiceAction.SURROGATE_DONOR).pack(),
            style=donor_style,
        )],
        [styled_button(
            ProgramChoiceTemplates.btn_surrogate(),
            ProgramChoice(action=ProgramChoiceAction.SURROGATE).pack(),
            style="primary",
        )],
        [styled_button(
            ProgramChoiceTemplates.btn_donor(),
            ProgramChoice(action=ProgramChoiceAction.DONOR).pack(),
            style=donor_style,
        )],
    ]
    if program_type is not None:
        rows.append([styled_button(
            ProgramChoiceTemplates.btn_other(),
            ProgramChoice(action=ProgramChoiceAction.OTHER).pack(),
            style="primary",
        )])
    rows.append([styled_button(
        ProgramChoiceTemplates.btn_back(),
        ProgramChoice(action=ProgramChoiceAction.BACK).pack(),
        style="primary",
    )])
    return InlineKeyboardMarkup(inline_keyboard=rows)
```

`enter_program_choice`: `donor_blocked = donor_rejected or over_age` where `donor_rejected = latest_donor_verdict(card.events) == "rejected"` (import from `potential.services.track_state.effective_program`) and `over_age = age is not None and age > DONOR_AGE_MAX_INCLUSIVE`. `_ACTION_TO_PROGRAM` gains `ProgramChoiceAction.DONOR: ProgramType.DONOR.value`. `handle_program_choice_pick` — donor-button guard, REJECTION CHECK FIRST (B10 precedence):

```python
    if callback_data.action in (
        ProgramChoiceAction.SURROGATE_DONOR,
        ProgramChoiceAction.DONOR,
    ):
        if latest_donor_verdict(card.events) == "rejected":
            callback_answer.text = ProgramChoiceTemplates.popup_donor_rejected()
            logger.info(
                "program_choice_donor_rejected_blocked",
                telegram_id=telegram_id,
                contact_id=contact_id,
            )
            return
        if card.contact.age is not None and card.contact.age > DONOR_AGE_MAX_INCLUSIVE:
            callback_answer.text = ProgramChoiceTemplates.popup_donor_age_limit()
            logger.info(
                "program_choice_donor_age_blocked",
                telegram_id=telegram_id,
                contact_id=contact_id,
                age=card.contact.age,
            )
            return
```

Router filter `F.action.in_({...})` gains `ProgramChoiceAction.DONOR`. No LLM anywhere on this screen (D2/B6). Blocked presses need NO manual behaviour events — `BehaviourLogMiddleware` captures `button_pressed` + `popup_shown` (§13).
- [ ] **Step 4: Run** → PASS. **Step 5: Commit** — `feat(potential): third program Донор — choice screen, icons 🤰/🤰🥚/🥚, age gate on both, B10 rejection block`.

### Task B4: donor-verdict-ok conditional program write (B5 persisted side)

**Files:**
- Modify: `potential/repositories/contact_potential_repo.py` + `potential/repositories/protocols.py` (narrow `get_program_type`)
- Modify: `potential/services/analysis_service.py` (new method) + `potential/services/protocols.py` (`ProgramTypeSetter` gains it)
- Modify: `handlers/track_b/donor_verdict_ok.py`
- Test: `tests/potential/services/test_analysis_service.py` (extend), handler test

- [ ] **Step 1: Failing tests** — parametrize the B5 PERSISTED table:

```python
# apply_donor_ok_program(contact_id, telegram_id):
# current "surrogate"       → writes "surrogate_donor"
# current "surrogate_donor" → write attempted ("surrogate_donor"; RPC no-ops, fine)
# current "donor"           → NO write (mock set_program_type NOT called), log program_type_kept
# current None              → writes "surrogate_donor"
# + regression (P4): a card with program "donor" still computes doctor_2nd ACTIVE
#   from ACTION_SCHEDULED(kind="doctor_2nd") — clone an existing surrogate_donor
#   fold test parametrized over ("surrogate_donor", "donor").
# + rejected path writes NOTHING (P3): donor_verdict_rejected flow performs no
#   set_program_type call (assert on existing flow test's mocks).
```

- [ ] **Step 2: Run, FAIL.**
- [ ] **Step 3: Implement.** Repo: `async def get_program_type(self, contact_id: int) -> str | None:` → `fetchval("SELECT program_type FROM call_bot.contacts WHERE id = $1", contact_id)`; add to the repo's narrow protocol surface (`repositories/protocols.py`, same AnyOf provider as the existing repo slices). Service (`analysis_service.py`):

```python
    async def apply_donor_ok_program(
        self, *, contact_id: int, telegram_id: int
    ) -> None:
        """B5 persisted side: an approval keeps a pure 'donor' a 'donor';
        every other program (incl. NULL) becomes 'surrogate_donor'.
        A rejection never writes — the downgrade is display-time
        (compute_effective_program)."""
        current = await self._program_type_writer.get_program_type(contact_id)
        if current == ProgramType.DONOR.value:
            logger.info(
                "program_type_kept",
                contact_id=contact_id,
                telegram_id=telegram_id,
                program_type=current,
            )
            return
        await self.set_program_type(
            contact_id=contact_id,
            telegram_id=telegram_id,
            program_type=ProgramType.SURROGATE_DONOR.value,
        )
```

`services/protocols.py` `ProgramTypeSetter` gains `apply_donor_ok_program`. `donor_verdict_ok.py` `handle_donor_verdict_ok_save` — replace the hardcoded write:

```python
    await setter.apply_donor_ok_program(
        contact_id=entity_id, telegram_id=telegram_id
    )
```

- [ ] **Step 4: Run** → PASS. **Step 5: Commit** — `feat(potential): B5 verdict dynamics — approval keeps pure Донор, conditional surrogate_donor write`.

### Task B5: list row program icon (B8)

**Files:**
- Modify: `potential/models/list_page.py` (`CandidateRow.effective_program: str | None = None`)
- Modify: `potential/services/list_service.py` (fill it in `_build_candidate_row` via `compute_effective_program(contact_row.program_type, events)` — services-layer import, no render dependency)
- Modify: `potential/features/potential_pipeline/render/list_view.py` (icon map + pass-through)
- Modify: `potential/features/potential_pipeline/templates/list.py` (`row()` param)
- Test: `tests/potential/.../templates/test_list*.py` + list_view tests (extend)

- [ ] **Step 1: Failing tests:**

```python
# ListTemplates.row format (B8):
# overdue + icon → "1. ⚠️🤰🥚 <b>Name</b>" (icons GLUED, ONE space before name)
# icon only      → "1. 🤰🥚 <b>Name</b>"
# overdue only   → unchanged today's "1. ⚠️ <b>Name</b>"
# is_new=True    → "1. <b>Name</b> 🆕" EVEN when program_icon passed (re-entered girl)
# state_lines / bare branches also carry the icon prefix
# Icon map: surrogate→🤰, surrogate_donor→🤰🥚, donor→🥚, None→"" (no icon)
# list_service: _build_candidate_row sets effective_program; a rejected
#   surrogate_donor row → "surrogate" → icon 🤰 (matches the card 🎯 line)
```

- [ ] **Step 2: Run, FAIL.**
- [ ] **Step 3: Implement.** `templates/list.py` `row()` gains `program_icon: str = ""`:

```python
        if is_new:
            return f"{index}. <b>{escaped}</b> 🆕"
        # B8: ⚠️ first, program icon glued to it, ONE space before the name.
        if view is not None:
            warn = "⚠️" if view.is_overdue else ""
            badge = f"{warn}{program_icon}"
            head = (
                f"{index}. {badge} <b>{escaped}</b>"
                if badge
                else f"{index}. <b>{escaped}</b>"
            )
            ...  # rest of the branch unchanged
        # state_lines / bare branches: same badge logic with warn="".
```

`render/list_view.py`:

```python
_PROGRAM_ICONS: dict[str, str] = {
    "surrogate": "🤰",
    "surrogate_donor": "🤰🥚",
    "donor": "🥚",
}
# in build_list_text, per row:
icon = _PROGRAM_ICONS.get(row.effective_program or "", "")
# pass program_icon=icon into every ListTemplates.row(...) call (the is_new
# branch ignores it by construction).
```

`list_service.py` `_build_candidate_row`: `effective_program=compute_effective_program(contact_row.program_type, events)` (import from `potential.services.track_state.effective_program`). The ⚠️ computation itself is UNTOUCHED (B8: variant A confirmed).
- [ ] **Step 4: Run** — `pytest tests/potential/ -k "list" -v` → PASS. **Step 5: Commit** — `feat(potential): list rows show the program icon (B8) — ⚠️+icon glued, none on 🆕/unset`.

### Task B6: search reset exits to the plain list (B9)

**Files:**
- Modify: `potential/features/potential_pipeline/handlers/search.py` (`handle_search_reset`)
- Test: search handler tests (extend)

- [ ] **Step 1: Failing tests:**

```python
# reset with a query → popup stays "✅ Поиск сброшен"; state set to None (overlay exited);
#   render goes through fire_and_forget_list_render (PLAIN list, filter None, page 1) —
#   NOT fire_and_forget_search_with_list.
# reset with NO query → today's "Нечего сбрасывать" popup, NO render, NO state change (unchanged).
```

- [ ] **Step 2: Run, FAIL.**
- [ ] **Step 3: Implement** — in `handle_search_reset`, after the popup line: `await state.set_state(None)`, then replace the `fetch_page(..., search_query=?)`/`fire_and_forget_search_with_list` tail with the `handle_search_back` render shape but with cleared filter/query:

```python
    msg_id = await trainee_session.get_main_msg_id(tid)
    if msg_id is None:
        return
    page_data = await list_fetcher.fetch_page(tid, filter_=None, page=1)
    fire_and_forget_list_render(callback.bot, tid, page_data, msg_id=msg_id)
```

(`save_ui_state` call above already clears `filter_key`/`search_query`/`page` — keep it.)
- [ ] **Step 4: Run** → PASS. **Step 5: Commit** — `fix(potential): search [🗑 Сбросить] exits the overlay to the plain list (B9)`.

---

# PART C — obzvon red 🔄 until the batch is done

### Task C1: button colour + dedicated blocked event

**Files:**
- Modify: `call_bot/features/trainee/render_batch.py` (`_next_batch_button`, `build_batch_keyboard`)
- Modify: `call_bot/features/trainee/handlers/batch.py` (blocked-branch log)
- Test: `tests/call_bot/features/trainee/test_render_batch_icon_and_button.py`, `tests/call_bot/features/trainee/handlers/test_next_batch.py` (extend)

Scope note (P5): the press guard + popup ALREADY exist (`handle_next_batch` State 1 + `must_process_all_first()`); zero new strings. This task adds ONLY the red styling and the `next_batch_blocked` event (design §13).

- [ ] **Step 1: Failing tests:**

```python
# _next_batch_button styling:
#   unprocessed contacts in batch → style "danger"
#   all processed → "primary"
#   locked=True → "danger" regardless (lock precedence)
#   empty batch (empty_batch_content) → "primary" (nothing to call)
#   short batch (3 contacts, all processed) → "primary" (rule covers RENDERED contacts)
# handle_next_batch blocked branch emits logger.info("next_batch_blocked", telegram_id=...)
#   (capture_logs) and still sets must_process_all_first() toast + releases NOTHING.
```

- [ ] **Step 2: Run, FAIL.**
- [ ] **Step 3: Implement.** `render_batch.py`:

```python
def _next_batch_button(
    *, locked: bool = False, attention: bool = False
) -> InlineKeyboardButton:
    # red while the obzvon lock is on OR the current batch still has
    # contacts without an итог (Part C); blue otherwise.
    return styled_button(
        BatchListTemplates.btn_new_batch(),
        callback_data=TraineeAction(action="next_batch").pack(),
        style="danger" if (locked or attention) else "primary",
    )
```

In `build_batch_keyboard`, before the append: `attention = any(not is_processed(states.get(cid, _DEFAULT_STATE)) for cid in batch)` → `rows.append([_next_batch_button(locked=locked, attention=attention)])`. `empty_batch_content` stays `_next_batch_button(locked=locked)` (blue when not locked). In `handlers/batch.py` State 1: replace the `logger.info("next_batch_completed", ..., branch="blocked_unprocessed")` with `logger.info("next_batch_blocked", telegram_id=telegram_id)` (mirror of `obzvon_lock_blocked`; design-approved rename §13 — update `docs/call/logging-events.md` if the registry lists the old branch value, in Task S1).
- [ ] **Step 4: Run** — `pytest tests/call_bot/ -v` → PASS. **Step 5: Commit** — `feat(obzvon): red 🔄 Новый список until every rendered contact has an итог (Part C)`.

---

# FINAL

### Task S1: spec sync — every touched feature pair (MANDATORY final task)

**Files (pairs — flat MANAGER skill + `system/` twin):**
- `docs/potential/llm-normalization.md` + `docs/potential/system/llm-normalization.md` + `docs/potential/system/normalizer/*` — curator behaviour (the bot may ask a ❓ citing the girl's history; confirm appears only on a final text; manager insists via ✏️); system side regenerated 1:1 against the NEW rule files, prompt format, builder contract, ACTION mapping table, the degrade-without-history outcome.
- `docs/potential/track-b.md` + twin — §4.3 ✏️ Edit REWRITTEN to smart MODIFICATION (old destructive-replace text is now FALSE, §5.1-6); the new prompt pair RU «Опишите, что изменилось в лечении» / UZ «Davolanishda nima o'zgarganini yozing» into the strings table; §1.2 program choice (B2 order/B3 icons/B4 gate/B7 latest-choice/B10 block) + the owner analyses-validity ≈2-months rule (§7.2 → spec, design §8); §5.5 B5 verdict-dynamics table incl. the «Донор» row; strings tables gain `🥚 Донор`/`🥚 Donor`, the B10 toast pair, the re-iconed 🤰/🤰🥚 pairs.
- `docs/potential/main-card.md`, `main-card-buttons.md`, `terminal.md` + twins — «Донор»/`Donor` label in strings tables; re-iconed pairs where tabled.
- `docs/potential/list.md` + twin — B8 row format (`{N}. ⚠️🤰🥚 Name`, icons glued, ⚠️ rule unchanged, no icon on 🆕/unset).
- `docs/potential/list-filters-search.md` + twin — §2.1 search `[🗑 Сбросить]` returns to the plain list (B9).
- `docs/call/batch-list.md` + twin — Part C colour rule; verify the popup pair already sits in its strings table.
- Logging registries (`docs/potential/logging-events.md`, `docs/call/logging-events.md` — if present): `advisor_context_failed`, `program_choice_donor_rejected_blocked`, `program_type_kept`, `next_batch_blocked`, the `prompt` field on `normalizer_input_received`.

- [ ] **Step 1:** Re-read `.claude/rules/development-plan.md` §spec style + `CLAUDE.md` §ENGLISH SKILLS before writing — English prose/mock-ups; EVERY RU/UZ string ONLY in the per-skill strings table; UZ VERBATIM from `_t(ru=…, uz=…)` in the shipped code (grep the feature's templates FIRST — this doubles as a drift audit); one string = one table; ≤500 lines per skill.
- [ ] **Step 2:** Write/refresh each pair listed above.
- [ ] **Step 3:** Run the docs drift-locks — `pytest tests/libs/docs/ -v` → PASS (Cyrillic-outside-tables, STRICT-RULE banner, duplicate-string locks).
- [ ] **Step 4: Commit** — `docs(potential+call): spec sync — curator, Донор program, list icon, search reset, red 🔄`.

### Task S2: final gate

- [ ] **Step 1:** `pytest tests/call_bot/ tests/libs/ tests/potential/` → ALL PASS (known flake: `call_bot_db` xdist group — rerun the failing module alone before treating as real).
- [ ] **Step 2:** `git status` clean; every task committed.
- [ ] **Step 3:** Output the handoff for Post-work (fresh session: `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`). Backlog-row deletion happens at PHASE COMPLETION (after post-work), not here. Post-deploy reminder (design §4.2): check the Usage «Agent SDK» line — history adds ~1–3k tokens/question to the $200/mo pool; lever = cap history length.

## Watch out for (execution gotchas)

- Subagents FORBIDDEN for the whole Execute step.
- Rule files ship TOGETHER with the code (same phase, Task A3) — copied verbatim from design §6/§7, never edited or paraphrased.
- B10 rejection check runs BEFORE the age check (precedence — design B10).
- Program choice stays button-only — NO LLM call on it (D2/B6).
- Migration 002 must widen BOTH the CHECK and the RPC (P1); never edit `001_init.sql` (database.md §18).
- `_CONFIRM_RE` strips MODEL output only — the bold code-appended «Подтверждаешь?» does not interact with it.
- The 21-file sweep keeps each handler ≤5 `FromDishka` deps (handlers.md §2).
- e2e `_TestProvider` overrides boundaries only — the new advisor provider is internal and stays REAL in E2E; handler-integration tests mock it via MockHolder.
- `archive_flow.py`'s `👶 Без детей` is NOT a program icon — do not re-icon it (P6).
