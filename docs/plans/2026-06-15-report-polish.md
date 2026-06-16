# report-polish Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans`
> to implement this plan task-by-task IN MAIN CONTEXT (subagents are FORBIDDEN
> in Execute per `.claude/rules/development-plan.md`). Steps use checkbox
> (`- [ ]`) syntax for tracking.

**Goal:** Clean up the session's Потенциальные-report code (strings→templates,
dedup→`event_query`, enum/Literal typing, fold-once) WITHOUT changing the
generated `.xlsx` (Part A, locked by a golden snapshot), AND ship the eight
approved owner/assistant/infra fixes found this session (Part B, §11.1–§11.8).

**Architecture:** Part A is a behaviour-preserving refactor of
`potential/services/report/*` + `pipeline_report_service.py`; a per-language
golden-snapshot test captured from CURRENT code (Task 0) guards every step.
Part B touches the `report_potential` tool, the QA handler, the owner `/start`,
a new idle-sweep scheduled job, the bot session timeout, the card-render retry,
and the skill-packaging build — none of which change the `.xlsx` grid.

**Tech Stack:** Python 3.13, aiogram 3.x, Dishka DI, asyncpg, Redis, openpyxl,
APScheduler, stamina, structlog, pytest-asyncio, claude-agent-sdk (in-process MCP).

---

## Read before executing — skill audit trail (MANDATORY)

Skills READ IN MAIN CONTEXT for this plan (why):
- `python-design-patterns` — Part A introduces report-local enums + a pure
  `event_query` module; checks God-class / unnecessary-abstraction smells.
- `python-layered-architecture` — confirms monorepo boundary (event helpers stay
  in `potential/`, never `libs/`), thin handlers, Protocol placement.
- `python-performance` — §7 fold-once (each girl folded 1× not 3×); dict/set use.
- `python-idioms` — guard clauses, truthiness, comprehensions, `dataclasses.asdict`.
- `async-python-patterns` — §11.5 scheduled job + §11.7 fire-and-forget render
  retry (strong-ref set, no fire-and-forget without supervision), `to_thread`.
- `error-handling-patterns` — §11.2 no-silent-owner, §11.7 `stamina.retry` on
  `TelegramNetworkError` only, narrow except, log-OR-raise.
- `structured-logging` — §13.3 every new path logs at INFO; `*_started`/`*_completed`.
- `python-testing-strategies` — AsyncMock at boundaries, factory fixtures, no sleep.
- `test-quality` — golden snapshot as a regression net; edge-case enumeration.
- `telegram-features` — §11.2 `send_document` caption, §11.4 `pin_chat_message`,
  §11.8 custom `AiohttpSession` timeout; mock-server parity.

Project rules already in main context (auto-loaded `.claude/rules/*`):
`templates.md`, `handlers.md`, `middleware.md`, `dependency-injection.md`,
`logging.md`, `error-handling.md`, `timezone.md`, `testing.md`, `database.md`.

Skills SKIPPED (proof):
- `postgres-patterns` — NO SQL / schema / migration change (`report_repo.py`
  unchanged by Part A; Part B adds no query). File map has zero `db/migrations/`.
- `fastapi-patterns` — NO new HTTP route (Part B is tools + handler + job).
- `docker-patterns` / `docker-networking-images` — `.dockerignore` §11.6 is a
  whitelist line, not a Dockerfile/compose/lifecycle change; no container patterns.
- `redis-patterns` — only EXISTING Redis structures (`RedisQASession`
  string keys) get one new key; no new data-structure decision.
- `fastapi`/`webapp`/`mini-apps` skills — no web surface touched.

---

## Spec re-review — "what did we miss?" (MANDATORY, design §13.1)

Both specs (`docs/qa/report.md` manager + `docs/qa/system/report.md` system) are
re-verified here before coding; the FINAL task rewrites them to shipped code.

Every possible OUTCOME covered by this phase:
- Typed report SUCCESS → ONE message (file + caption), no second bubble (§11.2).
- Typed report FAILURE (`ReportBuildError`) → file NOT sent, Claude's apology DOES
  reach the owner (no silent owner) (§11.2 edge / §13.5).
- Typed report EMPTY window → no file, Claude narrates "no girls" (§11.2 edge).
- Data question, scoped (one girl / one manager / overdue / donors) → answered in
  text from the file's dataset; OFFER the file; NEVER punt (§11.3).
- Data question for a field NOT in the file (phone/age/BMI) → answer what is known
  + offer card/file, do not hallucinate (§11.3 edge).
- Empty/zero data result ("сегодня никто не зашёл") → valid answer, not a refusal.
- Owner `/start` → Home pinned; pin fails (blocked/already pinned) → suppressed,
  no crash (§11.4 edge).
- Owner chat idle ≥ 60 min → swept to the pinned Home only; active (<60 min) →
  untouched; empty → no-op; one owner errors → batch continues (§11.5 edges).
- A SKILL_PROJECTS project with zero generated skills → build FAILS loudly (§11.6).
- Transient card-render `TelegramNetworkError` → retried, self-heals; persistent →
  one `background_render_failed` ERROR after retries; non-network → not retried (§11.7).
- Any hung Telegram call → fails at ~28 s (< 60 s FSM lock TTL) → no
  `LockNotOwnedError` (§11.8).

GAP CHECK — nothing new found beyond the design's §11 list. The "orphaned hot/warm
girls without a manager" coverage gap stays explicitly deferred (design §2 OUT).

---

## File map (created / modified)

Part A (refactor — `.xlsx` byte-for-content identical):
```
potential/services/report/templates/__init__.py    CREATE (re-exports)
potential/services/report/templates/detail.py       CREATE (detail strings)
potential/services/report/templates/summary.py       CREATE (summary labels, enum-keyed)
potential/services/report/templates/headers.py        CREATE (detail headers + COLUMN_COUNT)
potential/services/report/templates/caption.py         CREATE (tool caption — §11.2, kept here for B3)
potential/services/report/event_query.py                CREATE (has/in_window/scheduled/cancelled/disposition/resolve_date/parse_date)
potential/services/report/enums.py                       CREATE (FunnelColumn, FailureColumn)
potential/services/report/display_tokens.py    MODIFY (logic only → calls templates)
potential/services/report/summary_tables.py     MODIFY (labels from templates; enum-keyed; uses event_query; drop _fold)
potential/services/report/detailed_rows.py       MODIFY (uses event_query + templates; optional folded param)
potential/services/report/girl_sort.py            MODIFY (uses event_query.has; optional folded param)
potential/services/pipeline_report_service.py      MODIFY (fold-once; pass CandidateRow down; §11.3 compact_data)
tests/potential/services/report/test_report_golden.py            CREATE (Task 0)
tests/potential/services/report/report_golden_ru.json / _uz.json  CREATE (Task 0 baselines)
tests/potential/services/report/test_event_query.py               CREATE
tests/potential/services/report/test_report_templates.py          CREATE (UZ-branch per file)
```

Part B:
```
libs/mcp/registry.py                              MODIFY (ToolSignals side-channel on ToolContext)
potential/mcp_tools.py                            MODIFY (§11.2 caption+suppress; §11.3 scope filters)
potential/services/pipeline_report_service.py     MODIFY (§11.3 compact_data full per-manager dataset + filters)
qa/features/qa_assistant/handlers/handler.py      MODIFY (§11.2 suppress 2nd msg on delivered file)
call_bot/features/trainee/handlers/start.py       MODIFY (§11.4 pin owner Home)
qa/repositories/redis_qa_session.py               MODIFY (§11.5 last_activity stamp + getters)
scheduled_jobs.py                                 MODIFY (§11.5 owner-chat idle sweep job)
call_bot/features/trainee/render_card.py          MODIFY (§11.7 stamina retry on render)
libs/providers/infra.py                           MODIFY (§11.8 AiohttpSession timeout ~28s)
scripts/setup_qa_assistant.sh                     MODIFY (§11.6 per-project build guard)
docs/qa/system/assistant-claude.md                MODIFY (§11.1/2/3 brain)
docs/qa/report.md + docs/qa/system/report.md      MODIFY (FINAL spec sync)
tests/...                                          CREATE (per task below)
```

`.dockerignore` §11.6 part 1 — ALREADY done (commit `7f33be18`); parts 2–3 below.
`potential/services/track_state/fold.py` + shared enums + `llm_normalizer.py` +
`libs/excel/workbook.py` + `libs/common/report_window.py` — **MUST have empty
`git diff`** at the end (contract §1.3 / §12).

---

# PART A — behaviour-preserving refactor

> Golden invariant: after EVERY Part A task run
> `pytest tests/potential/services/report/test_report_golden.py` — it MUST stay
> green (the `.xlsx` is unchanged). Run the full report suite too:
> `pytest tests/potential/services/report/ tests/potential/services/test_pipeline_report_service.py tests/potential/services/test_report_logging.py`.

## Task 0: Capture the golden snapshot from CURRENT code (DO THIS FIRST)

**Files:**
- Create: `tests/potential/services/report/test_report_golden.py`
- Create: `tests/potential/services/report/report_golden_ru.json`
- Create: `tests/potential/services/report/report_golden_uz.json`

- [ ] **Step 1: Write the snapshot extractor + the all-branch fixture + the test**

The test builds the report via `PipelineReportService.build_file` with AsyncMock
repos (mirrors `test_pipeline_report_service.py`), extracts a per-sheet snapshot,
and compares it to a committed baseline. Fixture covers every branch: active
(open period), idle (💤), 🆕 fresh (entry only), ✈️🟢 flown (joined), returned-at-
period vs returned-at-doctor, archived (exit row + reason), reschedule `↳` subrow,
analyses repeat (`is_retake`), donor reject (🔴), multi-event manager, two managers.

```python
"""Golden-snapshot contract (design §7.1.1): the .xlsx is byte-for-content
identical across the Part A refactor. Baseline captured from CURRENT code BEFORE
any refactor; ANY drift fails. Captured per language (locks RU AND UZ strings)."""
from __future__ import annotations

import io
import json
from datetime import UTC, date, datetime
from pathlib import Path
from unittest.mock import AsyncMock

import openpyxl
import pytest

from libs.i18n import _lang_var
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ProgramType
from potential.models.report import ReportContactRow
from potential.services.pipeline_report_service import PipelineReportService

_BASELINE_DIR = Path(__file__).parent


def _ev(eid: int, etype: EventType, payload: dict, day: int, contact_id: int = 1) -> CandidateEvent:
    return CandidateEvent(
        id=eid, contact_id=contact_id, event_type=etype, payload=payload,
        created_at=datetime(2026, 6, day, tzinfo=UTC), created_by=1,
    )


def _contact(cid: int, name: str, mgr: str, *, program: str | None = "surrogate",
             status: str = "hot", source: str | None = None) -> ReportContactRow:
    return ReportContactRow(
        id=cid, name=name, source=source,
        program_type=ProgramType(program) if program else None,
        pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
        assigned_to=100 + cid, status=status, manager_name=mgr,
    )


def _fixture() -> tuple[list[ReportContactRow], dict[int, list[CandidateEvent]]]:
    contacts = [
        _contact(1, "Лола", "Сабина"),           # active open period
        _contact(2, "Гуля", "Сабина"),           # flown (joined)
        _contact(3, "Нилу", "Сабина", status="archived"),  # archived exit
        _contact(4, "Зухра", "Камола"),          # analyses repeat (retake)
        _contact(5, "Феруза", "Камола"),         # donor reject
        _contact(6, "Озода", "Камола"),          # idle (closed period, nothing open)
        _contact(7, "Дина", "Камола", program=None),  # 🆕 fresh, no program
    ]
    events = {
        1: [_ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 1),
            _ev(2, EventType.ACTION_SCHEDULED, {"kind": "period_waiting", "expected_date": "2026-06-08"}, 2, 1)],
        2: [_ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 2),
            _ev(2, EventType.CONTACT_JOINED_PROGRAM, {"reason_code": "joined"}, 10, 2)],
        3: [_ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 3),
            _ev(2, EventType.CONTACT_ARCHIVED, {"criteria_matched": "5 misses",
                "full_ru": "Архив: не отвечает", "full_uz": "Arxiv: javob bermaydi"}, 9, 3)],
        4: [_ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 4),
            _ev(2, EventType.ACTION_SCHEDULED, {"kind": "analysis", "appointment_date": "2026-06-03"}, 2, 4),
            _ev(3, EventType.ANALYSIS_SUBMITTED, {"submitted_at": "2026-06-03"}, 3, 4),
            _ev(4, EventType.ACTION_SCHEDULED, {"kind": "analysis", "appointment_date": "2026-06-09", "is_retake": True}, 5, 4)],
        5: [_ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 5),
            _ev(2, EventType.ACTION_SCHEDULED, {"kind": "doctor_2nd", "scheduled_date": "2026-06-04"}, 2, 5),
            _ev(3, EventType.ANALYSIS_DONOR_RESULT, {"verdict": "rejected", "previous_event_id": 2,
                "donor_full_ru": "Не подходит как донор", "donor_full_uz": "Donor sifatida mos emas"}, 6, 5)],
        6: [_ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1, 6),
            _ev(2, EventType.ACTION_SCHEDULED, {"kind": "period_waiting", "expected_date": "2026-06-03"}, 2, 6),
            _ev(3, EventType.ACTION_COMPLETED, {"reason_code": "period_started", "period_date": "2026-06-03"}, 3, 6)],
        7: [_ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "thinking"}, 1, 7)],
    }
    return contacts, events


def _build(lang: str) -> bytes:
    contacts, events = _fixture()
    repo = AsyncMock()
    repo.get_report_contacts.return_value = contacts
    evrepo = AsyncMock()
    evrepo.get_batch_for_contacts.return_value = events
    svc = PipelineReportService(report_repo=repo, events_repo=evrepo)
    token = _lang_var.set(lang)
    try:
        import asyncio
        report = asyncio.get_event_loop().run_until_complete(
            svc.build_file(date(2026, 6, 1), date(2026, 6, 10), kind="custom")
        )
    finally:
        _lang_var.reset(token)
    assert report is not None
    return report.data


def _snapshot(data: bytes) -> dict:
    wb = openpyxl.load_workbook(io.BytesIO(data))
    out: dict = {}
    for ws in wb.worksheets:
        rows = []
        for row in ws.iter_rows():
            rows.append([
                {
                    "v": "" if c.value is None else str(c.value),
                    "b": bool(c.font.bold),
                    "fill": c.fill.fgColor.rgb if c.fill and c.fill.patternType else None,
                    "wrap": bool(c.alignment.wrap_text),
                }
                for c in row
            ])
        out[ws.title] = rows
    return out


@pytest.mark.parametrize("lang", ["ru", "uz"])
def test_report_golden(lang: str) -> None:
    snap = _snapshot(_build(lang))
    baseline_path = _BASELINE_DIR / f"report_golden_{lang}.json"
    if not baseline_path.exists():  # capture mode — first run writes the baseline
        baseline_path.write_text(json.dumps(snap, ensure_ascii=False, indent=1), encoding="utf-8")
        pytest.skip(f"captured baseline {baseline_path.name}; re-run to assert")
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    assert snap == baseline
```

NOTE on `_build`: this plan uses `asyncio.get_event_loop().run_until_complete`
inside a SYNC test so the golden test does not depend on the async fixture loop.
If the suite's strict-async config rejects a sync test calling the loop, make the
test `async def` + `@pytest.mark.asyncio` and `await svc.build_file(...)` directly
(set/reset `_lang_var` around the await). Prefer the async form if unsure.

- [ ] **Step 2: Run once to CAPTURE the baselines (current code)**

Run: `pytest tests/potential/services/report/test_report_golden.py -v`
Expected: both params `skip` ("captured baseline … re-run to assert"), and two
JSON files now exist.

- [ ] **Step 3: Run again to ASSERT green against current code**

Run: `pytest tests/potential/services/report/test_report_golden.py -v`
Expected: PASS (2 passed). The baseline now reflects CURRENT (pre-refactor) output.

- [ ] **Step 4: Commit the contract guard**

```bash
git add tests/potential/services/report/test_report_golden.py \
        tests/potential/services/report/report_golden_ru.json \
        tests/potential/services/report/report_golden_uz.json
git commit -m "test(report): golden-snapshot contract captured from current code (Part A guard)"
```

---

## Task A1: Strings → templates package

Move EVERY report `_t(ru,uz)` out of service code into
`potential/services/report/templates/`. UZ literals copied VERBATIM (R3 — golden
+ UZ-branch tests catch any re-translation).

**Files:**
- Create: `potential/services/report/templates/__init__.py`
- Create: `potential/services/report/templates/detail.py`
- Create: `potential/services/report/templates/summary.py`
- Create: `potential/services/report/templates/headers.py`
- Modify: `potential/services/report/display_tokens.py`
- Modify: `potential/services/report/summary_tables.py`
- Test: `tests/potential/services/report/test_report_templates.py`

- [ ] **Step 1: Write the UZ-branch failing test (templates.md mandate)**

```python
"""UZ-branch coverage for the report template package (templates.md §11)."""
from __future__ import annotations

from libs.i18n import _lang_var
from potential.features.potential_pipeline.render.action_icon import ActionIcon
from potential.services.report.templates.detail import DetailTemplates
from potential.services.report.templates.headers import HeaderTemplates
from potential.services.report.templates.summary import SummaryTemplates


def test_detail_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert DetailTemplates.action_word(ActionIcon.PERIOD) == "Hayz"
        assert DetailTemplates.exit_archive() == "🗑 Arxiv"
        assert DetailTemplates.subrow_reschedule() == "↳ **ko'chirish**"
        assert DetailTemplates.entry_token("thinking") == "💬 O'ylayapti"
    finally:
        _lang_var.reset(token)


def test_summary_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        assert SummaryTemplates.manager_col() == "Menejer"
        assert SummaryTemplates.summary_sheet_title() == "📊 Hisobot"
    finally:
        _lang_var.reset(token)


def test_headers_uz_branch() -> None:
    token = _lang_var.set("uz")
    try:
        cols = HeaderTemplates.column_headers()
        assert cols[0] == "Qiz"
        assert HeaderTemplates.COLUMN_COUNT == 14
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/services/report/test_report_templates.py -v`
Expected: FAIL (`ModuleNotFoundError: potential.services.report.templates`).

- [ ] **Step 3: Create the three template modules + `__init__`**

Each file is a `@dataclass(frozen=True, slots=True)` class with `@staticmethod`
methods returning `_t(ru=…, uz=…)` (templates.md CRITICAL #2/#3 + design §4 — the
mandated style; matches `QATemplates`/`ClaudeBannerTemplates`). The pre-existing
module-function style in `display_tokens.py` is NOT carried over — that file was
the smell this phase fixes.

- `HeaderTemplates` (`headers.py`) — `@staticmethod column_headers() -> list[str]`
  (verbatim from `display_tokens.column_headers`) + class attr `COLUMN_COUNT = 14`.
- `DetailTemplates` (`detail.py`) — `@staticmethod` methods: `program_token`,
  `source_token`, `entry_token`, `reentry_tag`, `action_word` (was `_action_word`,
  now public), `action_label`, `subrow_reschedule`, `subrow_extension`,
  `exit_archive`, `exit_to_calling`, `exit_reassigned` — each VERBATIM `_t(...)`.
  `DASH = "—"` is a module-level constant (not a `_t`), kept importable.
- `SummaryTemplates` (`summary.py`) — `@staticmethod` methods for every summary
  title/label (`summary_sheet_title`…`flew_col`, `source_col`, `manager_col`,
  `entered_col`, `left_col`, `conv_col`, `total_row`) + module-level `FLEW_RU`/
  `FLEW_UZ` consts (A3 adds `funnel_label`/`failure_label`).

`__init__.py` re-exports the three classes + `DASH`. Copy the exact `uz=` literals
from the current `display_tokens.py` (read above) — do not re-translate (R3).

- [ ] **Step 4: Rewrite `display_tokens.py` to LOGIC-only**

`display_tokens.py` keeps NO `_t(...)`. It re-exports `column_headers`,
`COLUMN_COUNT` from `templates.headers` (callers/`pipeline_report_service.py`
import path stays stable), and the token assembly delegates to `templates.detail`
/ `templates.summary`. Keep `FLEW_RU`/`FLEW_UZ` importable from `display_tokens`
too (re-export from `templates.summary`) so `summary_tables.py` import path is
unbroken this task (it is rewritten in A3).

- [ ] **Step 5: Point `summary_tables.py` imports at `templates.summary`**

Replace the `from potential.services.report.display_tokens import (...)` block
with imports from `templates.summary` (labels) — behaviour identical.

- [ ] **Step 6: Run the UZ test, the report suite, and the GOLDEN**

Run: `pytest tests/potential/services/report/ tests/potential/services/test_pipeline_report_service.py tests/potential/services/test_report_logging.py -q`
Expected: PASS, including `test_report_golden` (2 passed) — strings unchanged.

- [ ] **Step 7: Commit**

```bash
git add potential/services/report/ tests/potential/services/report/test_report_templates.py
git commit -m "refactor(report): move all RU/UZ strings into templates package (golden green)"
```

---

## Task A2: Duplication → one `event_query` module + one fold entry

**Files:**
- Create: `potential/services/report/event_query.py`
- Modify: `potential/services/report/girl_sort.py`
- Modify: `potential/services/report/summary_tables.py`
- Modify: `potential/services/report/detailed_rows.py`
- Test: `tests/potential/services/report/test_event_query.py`

- [ ] **Step 1: Write the failing test for the shared helpers**

```python
"""event_query: the single home for the report's event/payload predicates."""
from __future__ import annotations

from datetime import UTC, date, datetime

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.services.report import event_query as eq


def _ev(etype: EventType, payload: dict, day: int = 5) -> CandidateEvent:
    return CandidateEvent(id=1, contact_id=1, event_type=etype, payload=payload,
                          created_at=datetime(2026, 6, day, tzinfo=UTC), created_by=1)


def test_has() -> None:
    evs = [_ev(EventType.DIF_INJECTED, {})]
    assert eq.has(evs, EventType.DIF_INJECTED) is True
    assert eq.has(evs, EventType.FLOWN) is False


def test_in_window() -> None:
    evs = [_ev(EventType.ADDED_TO_PIPELINE, {}, day=3), _ev(EventType.FLOWN, {}, day=20)]
    win = eq.in_window(evs, (date(2026, 6, 1), date(2026, 6, 10)))
    assert [e.event_type for e in win] == [EventType.ADDED_TO_PIPELINE]


def test_scheduled_and_cancelled() -> None:
    sched = [_ev(EventType.ACTION_SCHEDULED, {"kind": "treatment"})]
    assert eq.scheduled(sched, "treatment") is True
    assert eq.scheduled(sched, "coke_course") is False
    canc = [_ev(EventType.ACTION_CANCELLED, {"reason_code": "no_show"})]
    assert eq.cancelled(canc, "no_show") is True


def test_disposition() -> None:
    evs = [_ev(EventType.ADDED_TO_PIPELINE, {"disposition": "manually_added"})]
    assert eq.disposition(evs) == "manually_added"
    assert eq.disposition([]) is None


def test_resolve_and_parse_date() -> None:
    assert eq.parse_date("2026-06-05") == date(2026, 6, 5)
    assert eq.parse_date("nonsense") is None
    assert eq.resolve_date({"appointment_date": "2026-06-05"}) == date(2026, 6, 5)
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/services/report/test_event_query.py -v`
Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 3: Create `event_query.py`**

Move (do not re-invent) the scattered predicates into pure module functions:
`has`, `in_window`, `scheduled`, `cancelled`, `disposition`, `resolve_date`,
`parse_date`. Source bodies VERBATIM from `summary_tables._in_window/_scheduled/
_has/_cancelled/_disposition` and `detailed_rows._resolve_date/_parse`. `_DATE_KEYS`
moves here (it is `resolve_date`'s data). Type `scheduled`'s `kind` and
`cancelled`'s `reason` as `str` for now (A3 tightens to `Literal`).

```python
"""Single home for the report's event/payload predicates over list[CandidateEvent]
(DRY: was duplicated across summary_tables + detailed_rows + girl_sort). Stays in
potential/ — CandidateEvent is a potential model (monorepo boundary, contract §1.4)."""
from __future__ import annotations
from datetime import date
from typing import Any
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType

_DATE_KEYS: tuple[str, ...] = ( ... )  # moved verbatim from detailed_rows.py

def has(events: list[CandidateEvent], etype: EventType) -> bool:
    return any(e.event_type == etype for e in events)
# ... in_window / scheduled / cancelled / disposition / resolve_date / parse_date
```

- [ ] **Step 4: Replace the duplicates in the three consumers**

`girl_sort.py`: delete its local `_has`; `import ... event_query as eq`; use
`eq.has`. `summary_tables.py`: delete `_in_window/_scheduled/_has/_cancelled/
_disposition` and `_fold`; import `eq` + the single fold entry
`fold_report_contact` (use it directly where `_fold` was). `detailed_rows.py`:
delete `_resolve_date/_parse` and `_DATE_KEYS`; use `eq.resolve_date/parse_date`
(keep the local `_full`/`_fmt`/etc — those are text/format helpers, not queries).

- [ ] **Step 5: Run the report suite + GOLDEN**

Run: `pytest tests/potential/services/report/ tests/potential/services/test_pipeline_report_service.py tests/potential/services/test_report_logging.py -q`
Expected: PASS incl. `test_report_golden` (output unchanged — same predicates).

- [ ] **Step 6: Commit**

```bash
git add potential/services/report/ tests/potential/services/report/test_event_query.py
git commit -m "refactor(report): one event_query module + one fold entry (DRY, golden green)"
```

---

## Task A3: Typing — report-local `FunnelColumn` / `FailureColumn` enums + `Literal`

Replace the RU-string dict KEYS in the summary counting with report-local enums;
the RU/UZ display label per enum comes from `templates.summary` keyed by the enum
(ONE source — kills the "duplicated RU copy" drift risk, design §3/§6).

**Files:**
- Create: `potential/services/report/enums.py`
- Modify: `potential/services/report/summary_tables.py`
- Modify: `potential/services/report/templates/summary.py`
- Modify: `potential/services/report/event_query.py` (Literal types)
- Test: `tests/potential/services/report/test_summary_tables.py` (existing — keep green)

- [ ] **Step 1: Write a failing test asserting enum-keyed flags + labels**

Add to `test_summary_tables.py` (or a new `test_report_enums.py`):

```python
from potential.services.report.enums import FailureColumn, FunnelColumn
from potential.services.report.templates.summary import SummaryTemplates

def test_funnel_columns_have_one_label_source() -> None:
    # every enum member has a label; emoji-only members are identical RU==UZ
    for col in FunnelColumn:
        assert SummaryTemplates.funnel_label(col)  # non-empty
    for col in FailureColumn:
        assert SummaryTemplates.failure_label(col)
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/services/report/test_summary_tables.py -k label -v`
Expected: FAIL (`ModuleNotFoundError: ...report.enums`).

- [ ] **Step 3: Create `enums.py`**

```python
"""Report-LOCAL summary-column keys (contract §1.3: shared project enums are NOT
touched; these never leave the report module). Replace RU-string dict keys."""
from __future__ import annotations
from enum import Enum, auto

class FunnelColumn(Enum):
    NEW = auto(); BOOKMARK = auto(); PERIOD = auto(); COKE = auto()
    ANALYSES = auto(); TREATMENT = auto(); DOCTOR_1 = auto(); DOCTOR_2 = auto()
    DIF = auto(); FLIGHT_RESCHED = auto(); FLOWN = auto()

class FailureColumn(Enum):
    CANCELLED = auto(); PERIOD_REFUSED = auto(); COKE_STOPPED = auto()
    NO_SHOW = auto(); NOT_TREATED = auto(); REJECTED = auto()
    DONOR_REJECTED = auto(); DIF_SKIPPED = auto(); NOT_FLOWN = auto()
```

- [ ] **Step 4: Add enum→label `@staticmethod`s in `SummaryTemplates`**

`SummaryTemplates.funnel_label(col: FunnelColumn) -> str` and
`SummaryTemplates.failure_label(col: FailureColumn) -> str` returning the existing
strings (emoji-only via `_t(ru=x, uz=x)`; worded via the existing `_FAILURE_UZ`
pairs). The display ORDER is the enum definition order (matches the current
`_FUNNEL_COLS`/`_FAILURE_COLS` order). Move the `_FUNNEL_UZ`/`_FAILURE_UZ` data
into `summary.py` as module-level maps the staticmethods read.

- [ ] **Step 5: Rewrite `summary_tables.py` to enum keys**

`_funnel_flags` returns `dict[FunnelColumn, bool]`; `_failure_flags` returns
`dict[FailureColumn, bool]`. `_FUNNEL_COLS`/`_FAILURE_COLS` become
`tuple(FunnelColumn)`/`tuple(FailureColumn)`. Counting dicts key by enum. The
header row builds via `funnel_label(c)`/`failure_label(c)`. The `🛫 улетели`
bucket logic for sources reads `ff[FunnelColumn.FLOWN]`. Type
`event_query.scheduled`'s `kind` as `Literal["period_waiting","coke_course",
"analysis","doctor_1st","treatment","doctor_2nd","other"]` and `cancelled`'s
`reason` as `Literal[...]` of the actual reason codes used (grep the call sites:
`other_cancelled`, `period_cancelled`, `no_show`, `not_treated`). Behaviour is
byte-identical — only the dict key type changes.

- [ ] **Step 6: Run the report suite + GOLDEN + mypy on the module**

Run: `pytest tests/potential/services/report/ tests/potential/services/test_pipeline_report_service.py tests/potential/services/test_report_logging.py -q && mypy potential/services/report/`
Expected: PASS incl. `test_report_golden`; mypy clean.

- [ ] **Step 7: Commit**

```bash
git add potential/services/report/ tests/potential/services/report/
git commit -m "refactor(report): FunnelColumn/FailureColumn enums + Literal kinds (golden green)"
```

---

## Task A4: Optimization — fold each girl ONCE per build

**Files:**
- Modify: `potential/services/pipeline_report_service.py`
- Modify: `potential/services/report/girl_sort.py`
- Modify: `potential/services/report/detailed_rows.py`
- Modify: `potential/services/report/summary_tables.py`
- Test: `tests/potential/services/report/test_fold_once.py` (new)

- [ ] **Step 1: Write a failing test that the fold runs once per girl**

```python
"""Fold-once optimization (design §7): each girl is folded a single time."""
from __future__ import annotations
from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, patch
import pytest
from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType, ProgramType
from potential.models.report import ReportContactRow
from potential.services.pipeline_report_service import PipelineReportService

@pytest.mark.asyncio
async def test_fold_called_once_per_girl() -> None:
    contact = ReportContactRow(id=1, name="Лола", source=None,
        program_type=ProgramType.SURROGATE,
        pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
        assigned_to=1, status="hot", manager_name="Сабина")
    events = [CandidateEvent(id=1, contact_id=1, event_type=EventType.ADDED_TO_PIPELINE,
        payload={"disposition": "wants_program"}, created_at=datetime(2026, 6, 1, tzinfo=UTC), created_by=1)]
    repo = AsyncMock(); repo.get_report_contacts.return_value = [contact]
    evrepo = AsyncMock(); evrepo.get_batch_for_contacts.return_value = {1: events}
    svc = PipelineReportService(report_repo=repo, events_repo=evrepo)
    with patch("potential.services.pipeline_report_service.build_candidate_row",
               wraps=__import__("potential.services.track_state.fold", fromlist=["build_candidate_row"]).build_candidate_row) as spy:
        await svc.build_file(date(2026, 6, 1), date(2026, 6, 10), kind="custom")
    # one girl → exactly one fold, not three
    assert spy.call_count == 1
```

NOTE: the spy target depends on the wiring chosen in Step 3 (a single
`fold_report_contact` call in `_render_workbook`). Adjust the patch path to the
symbol actually invoked; the assertion `call_count == 1` is the contract.

- [ ] **Step 2: Run to verify it fails (folds 3×)**

Run: `pytest tests/potential/services/report/test_fold_once.py -v`
Expected: FAIL (`assert 3 == 1`).

- [ ] **Step 3: Thread a pre-folded `CandidateRow` through the three builders**

In `_render_workbook`: build `folded_by_id: dict[int, CandidateRow]` once
(`fold_report_contact(contact, evs, now=end)` per girl). Add an OPTIONAL keyword
to each builder that REUSES the fold when given, else folds (keeps existing unit
tests that call them directly green):
- `sort_report_items(items, *, now, folded: dict[int, CandidateRow] | None = None)`
- `build_detail_rows(contact, evs, *, now, folded: CandidateRow | None = None)`
- `build_summary_tables(grouped, *, window, folded: dict[int, CandidateRow] | None = None)`

Each internal `fold_report_contact(...)` call becomes
`folded[contact.id] if folded else fold_report_contact(contact, evs, now)`. The
fold is deterministic and `CandidateRow` is a read model (frozen) → output
identical (R4).

- [ ] **Step 4: Run fold-once test + report suite + GOLDEN**

Run: `pytest tests/potential/services/report/ tests/potential/services/test_pipeline_report_service.py tests/potential/services/test_report_logging.py -q`
Expected: PASS incl. `test_fold_once` (1 == 1) and `test_report_golden` (unchanged).

- [ ] **Step 5: Verify the contract files have ZERO diff**

Run: `git diff --stat HEAD~4 -- potential/services/track_state/fold.py potential/models/ potential/services/llm_normalizer.py libs/excel/ libs/common/report_window.py`
Expected: EMPTY (contract §1.3 / §12).

- [ ] **Step 6: Commit**

```bash
git add potential/services/ tests/potential/services/report/test_fold_once.py
git commit -m "perf(report): fold each girl once per build (3x→1x, golden green)"
```

---

# PART B — owner / assistant / infra fixes

> Each Part B task verifies the GOLDEN is still green (none change the `.xlsx`):
> `pytest tests/potential/services/report/test_report_golden.py`.

## Task B1 (§11.1): the assistant never says "тренер" — drift-lock + regenerate

**Files:**
- Create: `tests/libs/docs/test_no_trainee_in_skill_sources.py`
- (Build-time) run `scripts/setup_qa_assistant.sh` to regenerate live skills.

- [ ] **Step 1: Write the failing drift-lock**

Greps EVERY flat manager spec (`docs/<proj>/*.md` for each SKILL_PROJECTS proj,
parsed from the script) AND the brain (`docs/qa/system/assistant-claude.md`) for
the word `trainee`/`тренер` (case-insensitive, word-boundary). NEVER scans
`system/` or `docs/plans/` or code (R10).

```python
"""Drift-lock (§11.1): no 'trainee'/'тренер' in any skill SOURCE (flat manager
specs) or the assistant brain — those are what the assistant reads and would
echo to the manager. The CODE role token `trainee` is out of scope (not grepped)."""
from __future__ import annotations
import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_SKILL_PROJECTS = ("call", "potential", "qa", "webapp", "ad_telegram")
_WORD = re.compile(r"\b(trainee|тренер\w*)\b", re.IGNORECASE)


def _flat_specs() -> list[Path]:
    paths: list[Path] = []
    for proj in _SKILL_PROJECTS:
        paths.extend(sorted((_ROOT / "docs" / proj).glob("*.md")))  # non-recursive
    paths.append(_ROOT / "docs" / "qa" / "system" / "assistant-claude.md")
    return paths


def test_no_trainee_word_in_skill_sources() -> None:
    offenders = [str(p.relative_to(_ROOT)) for p in _flat_specs()
                 if p.exists() and _WORD.search(p.read_text(encoding="utf-8"))]
    assert offenders == [], f"'trainee'/'тренер' leaked into skill sources: {offenders}"
```

- [ ] **Step 2: Run — expect PASS (sources already clean per design)**

Run: `pytest tests/libs/docs/test_no_trainee_in_skill_sources.py -v`
Expected: PASS (design verified sources are clean, commit c59b4c5e). If it FAILS,
fix the offending flat spec/brain word to «менеджер»/«manager» first, then PASS.

- [ ] **Step 3: Regenerate the live skills + verify 0 "trainee"**

Run: `bash scripts/setup_qa_assistant.sh && grep -ric trainee qa-assistant/.claude/skills/ | awk -F: '{s+=$2} END{print s}'`
Expected: `0`. (The live, gitignored skills are now clean; they also regenerate
on every deploy. No source edit needed.)

- [ ] **Step 4: Commit the drift-lock**

```bash
git add tests/libs/docs/test_no_trainee_in_skill_sources.py
git commit -m "test(docs): drift-lock — no 'trainee'/'тренер' in skill sources or brain (§11.1)"
```

---

## Task B2 (§11.6): per-project skill build guard + `.dockerignore` drift-lock

**Files:**
- Modify: `scripts/setup_qa_assistant.sh`
- Create: `tests/libs/docs/test_dockerignore_skill_projects.py`

- [ ] **Step 1: Write the failing drift-lock (`.dockerignore` ↔ SKILL_PROJECTS)**

```python
"""Drift-lock (§11.6): every SKILL_PROJECTS project (parsed from the setup
script) has a matching `!docs/<proj>` re-include in .dockerignore, AND at least
one flat docs/<proj>/*.md spec exists — so a project can never be silently
dropped from the Docker build context (webapp + ad_telegram were)."""
from __future__ import annotations
import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def _skill_projects() -> list[str]:
    text = (_ROOT / "scripts" / "setup_qa_assistant.sh").read_text(encoding="utf-8")
    m = re.search(r"SKILL_PROJECTS=\(([^)]*)\)", text)
    assert m, "SKILL_PROJECTS not found in setup_qa_assistant.sh"
    return m.group(1).split()


def test_every_skill_project_reincluded_and_has_specs() -> None:
    ignore = (_ROOT / ".dockerignore").read_text(encoding="utf-8")
    missing_include, missing_specs = [], []
    for proj in _skill_projects():
        if not re.search(rf"^!docs/{re.escape(proj)}\b", ignore, re.MULTILINE):
            missing_include.append(proj)
        if not list((_ROOT / "docs" / proj).glob("*.md")):
            missing_specs.append(proj)
    assert missing_include == [], f".dockerignore missing !docs/<proj> for: {missing_include}"
    assert missing_specs == [], f"no flat specs for SKILL_PROJECTS: {missing_specs}"
```

- [ ] **Step 2: Run — expect PASS (.dockerignore fixed in 7f33be18)**

Run: `pytest tests/libs/docs/test_dockerignore_skill_projects.py -v`
Expected: PASS (webapp + ad_telegram re-includes already on lines 70–71).

- [ ] **Step 3: Add a PER-PROJECT "0 skills" guard to the build script**

In `scripts/setup_qa_assistant.sh`, inside the `for proj` loop, count skills
PER project; after the loop FAIL if any project produced zero (turn the existing
"zero TOTAL" guard into "zero for ANY project"):

```bash
# inside the loop, before `for f in ...`:  proj_count=0
# inside the inner loop, after skill_count++:  proj_count=$((proj_count + 1))
# after the inner loop, still inside `for proj`:
    if [ "$proj_count" -eq 0 ]; then
        echo "ERROR: SKILL_PROJECTS project '$proj' produced 0 skills — missing docs/$proj/*.md in build context (check .dockerignore)." >&2
        exit 1
    fi
```

- [ ] **Step 4: Verify the script still succeeds locally (all projects present)**

Run: `bash scripts/setup_qa_assistant.sh && echo OK`
Expected: `OK` (every SKILL_PROJECTS project has specs locally). Sanity-check the
guard fires: temporarily rename `docs/webapp` aside, re-run, expect non-zero exit
+ the new error, then restore.

- [ ] **Step 5: Commit**

```bash
git add scripts/setup_qa_assistant.sh tests/libs/docs/test_dockerignore_skill_projects.py
git commit -m "build(qa): per-project skill guard + .dockerignore↔SKILL_PROJECTS drift-lock (§11.6)"
```

---

## Task B3 (§11.2): typed report = ONE message (file + caption, no second bubble)

**Mechanism** (deterministic, no reliance on Claude staying silent): the
in-process SDK MCP server runs the tool in the SAME event loop as the handler, so
a mutable side-channel on `ToolContext` carries "a file was delivered (id=N)"
back. The handler suppresses Claude's text and tracks the file id ONLY when the
file was actually sent. The caption template lives in `potential/` (the tool's
project) — `potential` must NOT import `qa` (monorepo direction).

**Files:**
- Modify: `libs/mcp/registry.py` (add `ToolSignals` + optional field on `ToolContext`)
- Create: `potential/services/report/templates/caption.py`
- Modify: `potential/mcp_tools.py` (caption + period_label + set signal)
- Modify: `qa/features/qa_assistant/handlers/handler.py` (suppress on delivered)
- Test: `tests/qa/features/qa_assistant/handlers/test_report_handler.py` (typed-path);
  `tests/potential/test_report_tool_caption.py` (new)

- [ ] **Step 1: Write the failing handler test (suppress on delivered file)**

New `tests/qa/features/qa_assistant/handlers/test_question_suppress.py`:

```python
"""§11.2: on the TYPED path, when the tool delivered the file, on_question_logic
does NOT send Claude's final_text as a second message; it tracks the file id.
On failure/empty (no file delivered) it DOES still reply (no silent owner)."""
from __future__ import annotations
from unittest.mock import AsyncMock, patch
import pytest
from libs.mcp.registry import ToolContext, ToolSignals
from libs.models.enums import ManagerRole
from qa.features.qa_assistant.handlers.handler import on_question_logic
from qa.features.qa_assistant.states import QASg


def _ctx(signals: ToolSignals) -> ToolContext:
    return ToolContext(telegram_id=7, role=ManagerRole.OWNER, bot=AsyncMock(),
                       container=AsyncMock(), signals=signals)


@pytest.mark.asyncio
async def test_suppresses_second_message_when_file_delivered() -> None:
    signals = ToolSignals(); signals.delivered_message_id = 555
    state = AsyncMock(); state.get_state.return_value = QASg.waiting_response.state
    qa_session = AsyncMock()
    with patch("qa.features.qa_assistant.handlers.handler.run_once",
               AsyncMock(return_value=("Отчёт готов — файл выше!", None))), \
         patch("qa.features.qa_assistant.handlers.handler.send_llm_text",
               AsyncMock()) as send:
        await on_question_logic(telegram_id=7, question="за июнь", bot=AsyncMock(),
            process_manager=AsyncMock(), qa_session=qa_session, state=state,
            tool_context=_ctx(signals))
    send.assert_not_awaited()                       # no second bubble
    qa_session.add_msg_id.assert_any_await(7, 555)  # file id tracked


@pytest.mark.asyncio
async def test_failure_still_replies_when_no_file_delivered() -> None:
    signals = ToolSignals()  # delivered_message_id stays None (file failed)
    state = AsyncMock(); state.get_state.return_value = QASg.waiting_response.state
    with patch("qa.features.qa_assistant.handlers.handler.run_once",
               AsyncMock(return_value=("Не удалось собрать отчёт, попробуйте позже.", None))), \
         patch("qa.features.qa_assistant.handlers.handler.send_llm_text",
               AsyncMock(return_value=[])) as send:
        await on_question_logic(telegram_id=7, question="за июнь", bot=AsyncMock(),
            process_manager=AsyncMock(), qa_session=AsyncMock(), state=state,
            tool_context=_ctx(signals))
    send.assert_awaited()  # apology reaches the owner (no silent owner)
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/qa/features/qa_assistant/handlers/test_question_suppress.py -v`
Expected: FAIL (`ToolSignals` does not exist; `ToolContext` has no `signals`).

- [ ] **Step 3: Add `ToolSignals` + optional `signals` to `ToolContext`**

In `libs/mcp/registry.py` (generic foundation primitive — NOT a per-tool edit):

```python
@dataclass(slots=True)
class ToolSignals:
    """Mutable side-channel: the in-process SDK MCP server runs a tool in the
    SAME event loop as the calling handler, so a tool that already delivered a
    user-visible message records its id here; the handler then suppresses a
    duplicate text reply. None = nothing delivered → the handler replies as usual."""
    delivered_message_id: int | None = None
```

Add `signals: ToolSignals | None = None` as the last field of the frozen
`ToolContext` (frozen forbids reassigning the field, not mutating the referenced
object). Update the registry docstring note about the side-channel.

- [ ] **Step 4: Caption template (`potential/services/report/templates/caption.py`)**

```python
"""Caption for the TYPED report path (§11.2). Lives in potential (the tool's
project) — potential must not import qa. period_phrase is Claude-provided in the
manager's language, else a DD.MM–DD.MM fallback. Dataclass-template style per
templates.md CRITICAL #2/#3."""
from __future__ import annotations
from dataclasses import dataclass
from libs.i18n import _t

@dataclass(frozen=True, slots=True)
class ReportCaptionTemplates:
    @staticmethod
    def report_ready_caption(period_phrase: str) -> str:
        return _t(
            ru=f"📊 Отчёт за {period_phrase} готов! Если нужен другой период или "
               f"есть вопросы по данным — спрашивайте.",
            uz=f"📊 {period_phrase} uchun hisobot tayyor! Boshqa davr kerak bo'lsa "
               f"yoki ma'lumotlar bo'yicha savollar bo'lsa — so'rang.",
        )
```

(UZ wording is owner-pending per design — leave a `# OWNER-PENDING UZ` comment;
final wording lands at spec-sync after owner confirms.)

- [ ] **Step 5: Wire the tool (`potential/mcp_tools.py` `mode=file` branch)**

Add optional `period_label` to `_INPUT_SCHEMA.properties` (string, "the period in
the manager's language for the file caption, e.g. «за июнь»"). In the `mode=file`
success branch, send the document WITH the caption and set the signal:

```python
period_phrase = args.get("period_label") or f"{start:%d.%m}–{end:%d.%m}"
sent = await ctx.bot.send_document(
    ctx.telegram_id,
    BufferedInputFile(report.data, filename=report.filename),
    caption=ReportCaptionTemplates.report_ready_caption(period_phrase),
)
if ctx.signals is not None:
    ctx.signals.delivered_message_id = sent.message_id
logger.info("report_tool_file_sent", tid=ctx.telegram_id, start=str(start),
            end=str(end), msg_id=sent.message_id)
return _text("file sent — caption delivered; do not send another message")
```

The empty-window (`report is None → "no girls in window"`) and the
`except (ReportBuildError, …)` apology branches are UNCHANGED → they DON'T set the
signal → Claude's narration/apology still reaches the owner (edge / §13.5).

- [ ] **Step 6: Wire the handler (`on_question_logic`) to suppress on delivered**

After `run_once` returns and BEFORE sending `final_text`, check the signal carried
on `tool_context`:

```python
delivered = tool_context.signals.delivered_message_id if (
    tool_context is not None and tool_context.signals is not None) else None
if delivered is not None:
    # The tool already delivered the file WITH its caption — that IS the complete
    # answer (§11.2). Track the file id for the §11.5 sweep; send nothing more.
    await qa_session.add_msg_id(telegram_id, delivered)
    reply_sent = True
    logger.info("qa_report_file_is_answer", tid=telegram_id, msg_id=delivered)
    return
```

Place this AFTER the `error_text`/`not final_text` guards (a real Claude error
must still surface) but BEFORE `send_llm_text(final_text)`. Create a `ToolSignals()`
in `on_question` and pass it into the `ToolContext(...)` construction.

- [ ] **Step 7: Run the new tests + the EXISTING button-path tests (must stay green)**

Run: `pytest tests/qa/features/qa_assistant/handlers/ tests/qa/features/qa_assistant/test_question_tool_context.py tests/potential/ -q && pytest tests/potential/services/report/test_report_golden.py -q`
Expected: PASS — `test_report_handler` (button path) UNCHANGED, golden UNCHANGED.

- [ ] **Step 8: Mock parity check (caption already supported; verify)**

Run: `/mock-sync` is a post-work step, but verify now that `send_document` with
`caption=` is served by the mock (button path already uses it). No new method.

- [ ] **Step 9: Commit**

```bash
git add libs/mcp/registry.py potential/ qa/features/qa_assistant/handlers/handler.py tests/
git commit -m "feat(qa): typed report = one message (file+caption), suppress 2nd bubble on success (§11.2)"
```

---

## Task B4 (§11.3): `mode=data` returns the file's full per-manager dataset + scope filters

`compact_data` returns the SAME content the `.xlsx` is built from (per-girl chain
+ per-manager summary), grouped per manager, REUSING the fold + `event_query` +
`build_detail_rows` + `build_summary_tables` (no parallel extractor). Scope
filters keep the Agent-SDK token draw bounded (the hard flag, R6).

**Files:**
- Modify: `potential/services/pipeline_report_service.py` (`compact_data`)
- Modify: `potential/mcp_tools.py` (filter args in schema → service)
- Modify: `docs/qa/system/assistant-claude.md` (brain — see Step 6)
- Test: `tests/potential/services/test_pipeline_report_service.py` (compact-data)

- [ ] **Step 1: Write failing tests for the full dataset + each filter**

```python
@pytest.mark.asyncio
async def test_compact_data_carries_chain_and_summary(report_repo_two_managers, events_two):
    svc = PipelineReportService(report_repo=report_repo_two_managers, events_repo=events_two)
    data = await svc.compact_data(date(2026, 6, 1), date(2026, 6, 10))
    # per manager → girls (with per-step chain) + summary numbers
    mgr = data["Сабина"]
    assert "girls" in mgr and "summary" in mgr
    girl = mgr["girls"][0]
    assert "name" in girl and "chain" in girl          # chain = the detailed rows
    assert "funnel" in mgr["summary"]                   # the 5 summary tables' numbers

@pytest.mark.asyncio
async def test_compact_data_scope_one_girl(...):
    data = await svc.compact_data(s, e, name="Лола")
    assert all(g["name"] == "Лола" for m in data.values() for g in m["girls"])

@pytest.mark.asyncio
async def test_compact_data_scope_manager(...):
    data = await svc.compact_data(s, e, manager="Камола")
    assert set(data) == {"Камола"}

@pytest.mark.asyncio
async def test_compact_data_only_overdue_excludes_non_overdue(...):
    data = await svc.compact_data(s, e, only_overdue=True)
    # a girl whose only open stage is past `end` is kept; a not-overdue one dropped
```

- [ ] **Step 2: Run to verify they fail**

Run: `pytest tests/potential/services/test_pipeline_report_service.py -k compact_data -v`
Expected: FAIL (old `_compact_girl` returns only name/stage/status/program/notes;
no filter params).

- [ ] **Step 3: Rewrite `compact_data` to the file's dataset + filters**

Signature:
```python
async def compact_data(self, start, end, *, manager: str | None = None,
    name: str | None = None, only_overdue: bool = False,
    only_donors: bool = False) -> dict[str, Any]:
```
Pull → group → APPLY filters on the grouped set (manager → keep that key;
`name` → keep girls whose `contact.name` case-insensitively contains it;
`only_overdue` → keep girls where `girl_sort.is_overdue(folded, end)`;
`only_donors` → keep girls whose `program_type in (DONOR, SURROGATE_DONOR)`).
Fold each girl ONCE (reuse the Task A4 `folded_by_id`). Per manager emit:
```python
{
  "girls": [
     {"name": c.name or "—", "source": ..., "entered": fmt(added),
      "program": program_token(...),
      "chain": [dataclasses.asdict(r) for r in build_detail_rows(c, evs, now=end, folded=fr)]}
     for ...],
  "summary": _summary_numbers(build_summary_tables(scoped_grouped, window, folded=...)),
}
```
`_summary_numbers(tables)` flattens each `Table` into `{header: value}` per
manager row (the same cells the summary sheet shows). REUSE `build_detail_rows`
and `build_summary_tables` — do NOT re-derive (DRY / §13.4). Delete the old lean
`_compact_girl`/`_compact_status`. Log the scope + counts:
```python
logger.info("report_data_pulled", start=str(start), end=str(end),
    manager=manager, name=name, only_overdue=only_overdue, only_donors=only_donors,
    managers=len(out), girls=sum(len(m["girls"]) for m in out.values()))
```

- [ ] **Step 4: Add filter args to the tool schema + pass through**

In `potential/mcp_tools.py` add optional `manager`, `name`, `only_overdue`,
`only_donors` to `_INPUT_SCHEMA.properties`; in the `mode=data` branch call
`svc.compact_data(start, end, manager=args.get("manager"), name=args.get("name"),
only_overdue=bool(args.get("only_overdue")), only_donors=bool(args.get("only_donors")))`.

- [ ] **Step 5: Run the tests + GOLDEN (data path doesn't touch the .xlsx)**

Run: `pytest tests/potential/services/test_pipeline_report_service.py tests/potential/services/test_report_logging.py tests/potential/services/report/test_report_golden.py -q`
Expected: PASS (golden UNAFFECTED — `mode=data` is a separate method).

- [ ] **Step 6: Brain update (`docs/qa/system/assistant-claude.md`)**

Add: `report_potential mode=data` returns the file's FULL dataset per manager
(per-girl chain + per-manager summary numbers) with optional scope filters
(`manager`, `name`, `only_overdue`, `only_donors`). ANSWER any Потенциальные
question directly and precisely in the manager's language by re-presenting /
combining this data PER MANAGER; OFFER the file as an extra; NEVER punt a data
question to the file. Pass the NARROWEST scope that answers the question
(one-girl→`name`, one-manager→`manager`) to protect the $200/mo Agent-SDK pool.
For a field the file does not have (phone/age/BMI/city), say what is known + offer
the card/file; an empty result is a valid answer ("сегодня никто не зашёл"), not a
refusal. (This is the brain; the live `qa-assistant/CLAUDE.md` regenerates from it.)

- [ ] **Step 7: Commit**

```bash
git add potential/ docs/qa/system/assistant-claude.md tests/potential/services/test_pipeline_report_service.py
git commit -m "feat(qa): mode=data carries file's full per-manager dataset + scope filters (§11.3)"
```

---

## Task B5 (§11.4): pin the owner Home on `/start`

**Files:**
- Modify: `call_bot/features/trainee/handlers/start.py` (OWNER branch)
- Test: `tests/call_bot/features/trainee/test_owner_start.py`

- [ ] **Step 1: Write the failing test (pin awaited with the Home id)**

Add to `test_owner_start.py`:

```python
@pytest.mark.asyncio
async def test_owner_start_pins_home(...):
    # arrange owner start exactly like test_owner_start_installs_qa_only_surface,
    # bot.send_message returns a message with message_id=4242
    bot.pin_chat_message = AsyncMock()
    await handle_cmd_start(...)
    bot.pin_chat_message.assert_awaited_once_with(
        chat_id=tid, message_id=4242, disable_notification=True)


@pytest.mark.asyncio
async def test_owner_start_pin_failure_does_not_crash(...):
    bot.pin_chat_message = AsyncMock(side_effect=TelegramBadRequest(method=..., message="not enough rights"))
    await handle_cmd_start(...)   # must NOT raise
    assert await session.get_main_msg_id(tid) == 4242  # surface still installed
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_owner_start.py -k pin -v`
Expected: FAIL (`pin_chat_message` never awaited).

- [ ] **Step 3: Pin after saving the Home id (mirror `main_message_service.py:84`)**

In `start.py`, in the OWNER branch, after
`await trainee_session.save_main_msg_id(telegram_id, main.message_id)` (and before
`set_state`), add:

```python
try:
    await bot.pin_chat_message(
        chat_id=telegram_id, message_id=main.message_id, disable_notification=True)
    logger.info("owner_home_pinned", telegram_id=telegram_id, main_msg_id=main.message_id)
except (TelegramBadRequest, TelegramNotFound) as e:
    logger.debug("owner_home_pin_failed", telegram_id=telegram_id, error=str(e))
```

Import `TelegramBadRequest, TelegramNotFound` from `aiogram.exceptions` if not
already imported. (Editing keeps the pin; the next `/start` deletes the old Home,
clearing its pin, then pins the fresh one — design §11.4.)

- [ ] **Step 4: Run the test + the existing owner-start tests**

Run: `pytest tests/call_bot/features/trainee/test_owner_start.py -q`
Expected: PASS (pin asserted; failure path no crash; existing tests green).

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/handlers/start.py tests/call_bot/features/trainee/test_owner_start.py
git commit -m "feat(owner): pin the ❓ Home message on owner /start (§11.4)"
```

---

## Task B6 (§11.5): auto-clean the owner chat 1h after it goes idle

**Files:**
- Modify: `qa/repositories/redis_qa_session.py` (`last_activity` stamp + getters)
- Modify: `scheduled_jobs.py` (the idle sweep job + registration)
- Test: `tests/qa/repositories/test_redis_qa_session_activity.py` (new),
  `tests/test_owner_chat_sweep.py` (new), extend `tests/test_scheduled_jobs.py`

- [ ] **Step 1: Write failing tests for the activity stamp + getters**

```python
"""§11.5: add_msg_id stamps last_activity; getters read/clear it."""
from __future__ import annotations
import pytest
from fakeredis.aioredis import FakeRedis
from fakeredis import FakeServer
from qa.repositories.redis_qa_session import RedisQASession

@pytest.fixture
def qa_session() -> RedisQASession:
    return RedisQASession(FakeRedis(server=FakeServer(), decode_responses=True))

@pytest.mark.asyncio
async def test_add_msg_id_stamps_last_activity(qa_session, frozen_now):
    await qa_session.add_msg_id(7, 100)
    assert await qa_session.get_last_activity(7) is not None

@pytest.mark.asyncio
async def test_clear_activity(qa_session):
    await qa_session.add_msg_id(7, 100)
    await qa_session.clear_activity(7)
    assert await qa_session.get_last_activity(7) is None
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/qa/repositories/test_redis_qa_session_activity.py -v`
Expected: FAIL (`get_last_activity` does not exist).

- [ ] **Step 3: Stamp `last_activity` in `RedisQASession`**

```python
from datetime import datetime
from libs.common.timezone import now_tashkent

_ACT_KEY = lambda tid: f"{_KEY_PREFIX}:last_activity:{tid}"  # or inline f-strings

async def add_msg_id(self, telegram_id, msg_id) -> None:
    ...existing...
    await self._redis.set(f"{_KEY_PREFIX}:last_activity:{telegram_id}",
                          now_tashkent().isoformat(), ex=_TTL)

async def get_last_activity(self, telegram_id) -> datetime | None:
    raw = await self._redis.get(f"{_KEY_PREFIX}:last_activity:{telegram_id}")
    return datetime.fromisoformat(raw) if raw else None

async def clear_activity(self, telegram_id) -> None:
    await self._redis.unlink(f"{_KEY_PREFIX}:last_activity:{telegram_id}")
```

- [ ] **Step 4: Write the failing sweep-logic test**

`tests/test_owner_chat_sweep.py` — test the cleanup function directly (mock Bot +
the two sessions + the manager reader), covering: idle ≥ 60 min → delete the N
non-Home ids + clear + clear_activity; idle < 60 min → nothing; empty → no-op;
one owner errors → batch continues; `*_started`/`*_completed` emitted.

```python
@pytest.mark.asyncio
async def test_idle_owner_swept_keeping_home(frozen_now):
    # qa_session.get_msg_ids → [10, 11, 12]; trainee_session.get_main_msg_id → 11
    # last_activity 90 min ago → delete [10, 12] (not 11), clear, clear_activity
    ...
    delete_chunked.assert_awaited_once_with(bot, 7, [10, 12])
    qa_session.clear.assert_awaited_once_with(7)
    qa_session.clear_activity.assert_awaited_once_with(7)

@pytest.mark.asyncio
async def test_active_owner_not_swept(frozen_now):
    # last_activity 10 min ago → nothing deleted
    delete_chunked.assert_not_awaited()

@pytest.mark.asyncio
async def test_empty_owner_chat_noop():
    # get_msg_ids → [] → skip, no error

@pytest.mark.asyncio
async def test_one_owner_error_does_not_abort_batch():
    # owner A raises, owner B still swept
```

- [ ] **Step 5: Run to verify it fails**

Run: `pytest tests/test_owner_chat_sweep.py -v`
Expected: FAIL (`_run_owner_chat_sweep_once` does not exist).

- [ ] **Step 6: Implement the sweep job in `scheduled_jobs.py`**

```python
from datetime import timedelta
from libs.common.timezone import now_tashkent

_OWNER_IDLE = timedelta(minutes=60)

async def _run_owner_chat_sweep_once(app: FastAPI) -> None:
    from call_bot.repositories.redis_session import RedisTraineeSession
    from libs.models.enums import ManagerRole
    from libs.repositories.protocols import ManagerRoleReader
    from libs.telegram.delete_messages import delete_messages_chunked
    from qa.repositories.redis_qa_session import RedisQASession
    logger.info("owner_chat_sweep_started")
    container = app.state.dishka_container
    swept = 0
    async with container() as request:
        bot = await request.get(Bot)
        qa_session = await request.get(RedisQASession)
        trainee_session = await request.get(RedisTraineeSession)
        managers = await request.get(ManagerRoleReader)
        owners = await managers.get_active_by_role(ManagerRole.OWNER)
        now = now_tashkent()
        for owner in owners:
            tid = owner.telegram_id
            try:
                ids = await qa_session.get_msg_ids(tid)
                if not ids:
                    continue
                last = await qa_session.get_last_activity(tid)
                if last is not None and now - last < _OWNER_IDLE:
                    continue  # still in the conversation — never wipe mid-use
                main_id = await trainee_session.get_main_msg_id(tid)
                to_delete = [i for i in ids if i != main_id]
                if to_delete:
                    await delete_messages_chunked(bot, tid, to_delete)
                await qa_session.clear(tid)
                await qa_session.clear_activity(tid)
                swept += 1
                logger.info("owner_chat_swept", tid=tid, deleted=len(to_delete))
            except Exception:
                logger.exception("owner_chat_sweep_owner_failed", tid=tid)
    logger.info("owner_chat_sweep_completed", swept=swept)
```

`logger` already exists at module top? `scheduled_jobs.py` has no logger — add
`import structlog` + `logger = structlog.get_logger(__name__)`.

Register in `all_jobs`:
```python
ScheduledJob(
    id="owner-chat-sweep",
    func=_run_owner_chat_sweep_once,
    trigger=CronTrigger(minute="*/15", timezone=TASHKENT),
    args=(app,),
),
```

- [ ] **Step 7: Extend the scheduled-jobs drift-lock**

Add to `tests/test_scheduled_jobs.py`:
```python
def test_owner_chat_sweep_runs_every_15min_tashkent() -> None:
    jobs = all_jobs(app=cast(FastAPI, object()))
    sweep = next(j for j in jobs if j.id == "owner-chat-sweep")
    fields = {f.name: str(f) for f in sweep.trigger.fields}
    assert fields["minute"] == "*/15"
    assert str(sweep.trigger.timezone) == "Asia/Tashkent"
```

- [ ] **Step 8: Run sweep + activity + scheduled-jobs tests**

Run: `pytest tests/test_owner_chat_sweep.py tests/qa/repositories/test_redis_qa_session_activity.py tests/test_scheduled_jobs.py -q`
Expected: PASS.

- [ ] **Step 9: Commit**

```bash
git add qa/repositories/redis_qa_session.py scheduled_jobs.py tests/
git commit -m "feat(owner): idle-based owner-chat sweep (1h after last activity), keep pinned Home (§11.5)"
```

---

## Task B7 (§11.7): bounded retry on the background card render

**Files:**
- Modify: `call_bot/features/trainee/render_card.py`
- Test: `tests/call_bot/features/trainee/test_render_card_retry.py` (new)

- [ ] **Step 1: Write the failing retry tests**

```python
"""§11.7: a transient TelegramNetworkError on the card render is retried and
self-heals; a persistent one logs background_render_failed AFTER retries; a
non-network error (TelegramBadRequest) is NOT retried."""
from __future__ import annotations
from unittest.mock import AsyncMock, patch
import pytest
from aiogram.exceptions import TelegramNetworkError
from call_bot.features.trainee.render_card import render_card

@pytest.mark.asyncio
async def test_render_retries_then_succeeds(card_data):
    edit = AsyncMock(side_effect=[TelegramNetworkError(method=..., message="timeout"), None])
    with patch("call_bot.features.trainee.render_card._edit_message", edit):
        await render_card(AsyncMock(), 7, card_data)  # must NOT raise
    assert edit.await_count == 2

@pytest.mark.asyncio
async def test_render_retries_exhausted_raises(card_data):
    edit = AsyncMock(side_effect=TelegramNetworkError(method=..., message="timeout"))
    with patch("call_bot.features.trainee.render_card._edit_message", edit):
        with pytest.raises(TelegramNetworkError):
            await render_card(AsyncMock(), 7, card_data)  # fire-and-forget cb logs it
```

NOTE: `stamina.set_testing(active=True)` (root conftest autouse) disables backoff
sleeps so the retry runs instantly; with testing active stamina still retries the
configured attempts. If the autouse fixture makes stamina NOT retry at all, assert
the single-attempt behaviour instead and rely on the wiring being present (grep
drift-lock). Confirm stamina's testing-mode semantics during execution.

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/call_bot/features/trainee/test_render_card_retry.py -v`
Expected: FAIL (no retry — first `TelegramNetworkError` propagates).

- [ ] **Step 3: Wrap the render edit in `stamina.retry` on `TelegramNetworkError`**

Wrap the `_edit_message` call inside `render_card` (the retry sits AROUND the edit,
so `edit_message`/`_edit_message` itself still "propagates" per handlers.md §18):

```python
import stamina
from aiogram.exceptions import TelegramNetworkError

async def render_card(bot, telegram_id, data, *, webapp_url=""):
    if data.msg_id is None:
        return
    full_text, kb = build_card_content(data, webapp_url=webapp_url)
    attempt = 0
    async for attempt_ctx in stamina.retry_context(on=TelegramNetworkError, attempts=3, wait_initial=0.5, wait_max=1.0):
        with attempt_ctx:
            attempt += 1
            if attempt > 1:
                logger.warning("background_render_retry", telegram_id=telegram_id, attempt=attempt)
            await _edit_message(bot, telegram_id, data.msg_id, full_text, kb)
```

(Or the `@stamina.retry(on=TelegramNetworkError, attempts=3)` decorator on a tiny
inner async wrapper — pick the form that keeps the intermediate WARNING + lets the
FINAL failure propagate to `_on_render_done` which logs `background_render_failed`
ERROR once. A non-network error is not in `on=` → not retried, propagates as today.)

- [ ] **Step 4: Run retry tests + the existing render/card tests**

Run: `pytest tests/call_bot/features/trainee/test_render_card_retry.py tests/call_bot/features/trainee/ -q`
Expected: PASS — retry-then-success (no ERROR), exhaustion propagates (cb logs once).

- [ ] **Step 5: Commit**

```bash
git add call_bot/features/trainee/render_card.py tests/call_bot/features/trainee/test_render_card_retry.py
git commit -m "fix(card): bounded retry on transient TelegramNetworkError render (§11.7)"
```

---

## Task B8 (§11.8): bot Telegram timeout < FSM lock TTL

**Files:**
- Modify: `libs/providers/infra.py` (`InfraProvider.bot`)
- Test: `tests/libs/providers/test_bot_session_timeout.py` (new)

- [ ] **Step 1: Write the failing config test**

```python
"""§11.8: the bot's Telegram request timeout is strictly < the 60s FSM lock TTL,
so a hung Telegram call fails before the lock auto-expires → no LockNotOwnedError."""
from __future__ import annotations
from libs.config import Settings
from libs.providers.infra import InfraProvider

def test_bot_total_timeout_below_lock_ttl() -> None:
    bot = InfraProvider().bot(Settings(...minimal...))
    total = bot.session.timeout  # AiohttpSession.timeout (seconds)
    assert total is not None and total < 60
```

NOTE: build `Settings` via the test helper used elsewhere (grep an existing
`Settings(...)` construction in tests for the minimal kwargs / env fixture).

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/libs/providers/test_bot_session_timeout.py -v`
Expected: FAIL (default `AiohttpSession.timeout` is 60 → `assert 60 < 60`).

- [ ] **Step 3: Give the bot a custom `AiohttpSession` timeout ≈ 28s**

```python
from aiogram.client.session.aiohttp import AiohttpSession

@provide(scope=Scope.APP)
def bot(self, settings: Settings) -> Bot:
    # §11.8: a global session timeout strictly < the 60s FSM events_isolation lock
    # TTL. Any hung Telegram call (send/edit/delete) now fails at ~28s — the handler
    # unwinds and releases the lock while still owned → LockNotOwnedError cannot
    # occur. Covers the card edit too (supersedes §11.7's per-call timeout). 28s is
    # well above any legitimate call incl. the ~30 KB xlsx send_document.
    session = AiohttpSession(timeout=28)
    logger.info("bot_session_timeout_set", timeout_s=28)
    return Bot(
        token=settings.bot_token,
        session=session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True),
    )
```

(Confirm the `AiohttpSession(timeout=...)` kwarg name against the installed
aiogram — `python -c "import aiogram; print(aiogram.__version__)"`; if the attr
exposed for the test differs, assert the right one.)

- [ ] **Step 4: Run config test + the full infra/provider tests**

Run: `pytest tests/libs/providers/ -q`
Expected: PASS (`total < 60`).

- [ ] **Step 5: Commit**

```bash
git add libs/providers/infra.py tests/libs/providers/test_bot_session_timeout.py
git commit -m "fix(infra): bot session timeout 28s (< 60s FSM lock TTL) kills LockNotOwnedError (§11.8)"
```

---

## Task FINAL: Spec sync (manager + system + brain) — 100% to shipped code

The phase's FINAL task (design §13.1). Specs match the SHIPPED code exactly; the
drift-lock suite stays green.

**Files:**
- Modify: `docs/qa/report.md` (manager spec — clean prose + «All strings» table)
- Modify: `docs/qa/system/report.md` (system spec — technical)
- Modify: `docs/qa/system/assistant-claude.md` (brain — already touched in B3/B4; finalize)
- Test: `tests/libs/docs/` (drift-locks)

- [ ] **Step 1: Manager spec `docs/qa/report.md`**

Add/verify (manager-facing only, English prose + mock-ups, RU/UZ ONLY in «All
strings»):
- TYPED path: file arrives as ONE message with the caption, no extra bubble
  (button path unchanged). Add the typed caption to «All strings (RU / UZ)».
- The assistant answers Потенциальные DATA questions precisely in chat (one girl,
  re-sliced/combined tables, per manager) and offers the file; for a field the
  file lacks → what is known + offer. (No new on-screen strings — JSON is internal.)
- Owner `/start` pins the ❓ Home; the chat auto-tidies 1h after it goes idle,
  keeping only the pinned Home.
- Re-verify EVERY existing RU/UZ string still matches the MOVED template literals
  (the string move is a drift audit — Part A added no new manager strings).
- STRICT-RULE banner present; ≤ 500 lines.

- [ ] **Step 2: System spec `docs/qa/system/report.md`**

Update the technical map to shipped code: the `templates/` package, `event_query.py`,
`enums.py` (report-local `FunnelColumn`/`FailureColumn`), the SINGLE fold entry,
the fold-once optimization, the golden snapshot test; the §11.2 caption +
`ToolSignals` reply-suppression flow (success-only); the §11.3 `compact_data`
shape (== file's dataset per manager) + scope filters (note: same content as the
.xlsx, PII does not widen); §11.4 pin; §11.5 idle sweep (`last_activity` stamp +
15-min job, 60-min idle); §11.7 render retry; §11.8 session timeout. Add the new
log events to `docs/qa/system/` events catalog if one exists for qa
(`report_tool_file_sent`, `qa_report_file_is_answer`, `report_data_pulled`,
`owner_home_pinned`, `owner_chat_sweep_started`/`_completed`/`owner_chat_swept`,
`background_render_retry`, `bot_session_timeout_set`).

- [ ] **Step 3: Brain `docs/qa/system/assistant-claude.md` — finalize**

Confirm the §11.2 (file+caption IS the complete answer — don't add a 2nd message)
and §11.3 (answer data questions from `mode=data`; narrowest scope; never punt)
guidance reads cleanly and says «менеджер/manager», never «тренер/trainee».

- [ ] **Step 4: Regenerate skills + run the docs drift-locks + the two new ones**

Run: `bash scripts/setup_qa_assistant.sh && pytest tests/libs/docs/ -q`
Expected: PASS (Cyrillic only inside RU/UZ tables, STRICT-RULE banner, no
duplicated body strings, no "trainee" in sources, `.dockerignore`↔SKILL_PROJECTS).

- [ ] **Step 5: Full default suite + the contract-files zero-diff check**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ tests/qa/ -q`
Then: `git diff --stat main..HEAD -- potential/services/track_state/fold.py potential/services/llm_normalizer.py libs/excel/ libs/common/report_window.py`
Expected: suite green; the contract files show NO diff (§12).

- [ ] **Step 6: Commit the spec sync**

```bash
git add docs/qa/
git commit -m "docs(qa): sync report manager+system+brain specs to shipped code (report-polish)"
```

---

## Definition of done (design §12) — final checklist

Part A:
- [ ] All report strings in `templates/`; zero `_t()` in report service LOGIC.
- [ ] One `event_query`; one fold entry; no duplicated `_has`/`_fold`.
- [ ] Summary columns keyed by `FunnelColumn`/`FailureColumn`; `kind`/`reason` `Literal`.
- [ ] Each girl folded once per build (`test_fold_once` green).
- [ ] Golden snapshot (RU + UZ) + §7.1 tests added and green.
- [ ] `track_state/fold.py` + shared enums + normalizer: `git diff` EMPTY.

Part B:
- [ ] 11.1 drift-lock green; live skills regenerate with 0 "trainee".
- [ ] 11.2 typed report = ONE message; no 2nd text on success; apology/empty still
  replies; button-path tests green.
- [ ] 11.3 `mode=data` = full per-manager dataset + scope filters; brain says answer
  in text, never punt.
- [ ] 11.4 owner `/start` pins Home (`pin_chat_message` asserted); pin failure no crash.
- [ ] 11.5 idle sweep cleans 1h after last activity, keeps pinned Home, skips
  active/empty, per-owner try/except; `add_msg_id` stamps `last_activity`;
  job registered (`*/15` Tashkent); `*_started`/`*_completed` emitted.
- [ ] 11.6 per-project build guard; `.dockerignore`↔SKILL_PROJECTS drift-lock green.
- [ ] 11.7 card render retries transient `TelegramNetworkError`; final failure logs
  once; non-network not retried.
- [ ] 11.8 bot session timeout ≈28s (< 60s); config test asserts `< 60`.

Cross-cutting:
- [ ] Full default suite green; specs (manager+system+brain) == shipped code 100%;
  every new path logs at INFO; `tests/libs/docs/` green; no duplication introduced.
- [ ] DEV-ONLY — do NOT deploy. Owner still owes the UZ caption wording (§11.2).

---

## Self-review (against the design)

- Spec coverage — every §11.1–§11.8 fix has a task (B1–B8) + the spec-sync FINAL
  task; Part A §3–§8 → Tasks 0/A1–A4. No design section without a task.
- Placeholder scan — no "TBD"/"add error handling" left; each code step shows code.
  Two deliberate NOTES (golden test sync vs async form; stamina testing-mode
  semantics; `AiohttpSession.timeout` attr name) flag a thing to confirm against
  the installed lib at execution — each gives the fallback, not a blank.
- Type consistency — `ToolSignals.delivered_message_id` used identically in
  registry/tool/handler; `compact_data` filter kwargs identical in service + tool;
  `folded` param name identical across A4 builders; job id `owner-chat-sweep`
  identical in `all_jobs` + drift-lock.
- Boundary check — caption template + `event_query` live in `potential/` (not
  `libs/`, not `qa`); `potential` never imports `qa`; `ToolSignals` is generic
  (libs/mcp), not report-specific.
