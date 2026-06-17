# Report fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Each task runs in main context; subagents are FORBIDDEN until post-work `/pr-review-toolkit:review-pr`.

**Goal:** Make the in-bot assistant ANSWER aggregate "how many at stage X / per manager / now" questions instantly (instead of punting the whole file), resolve a manager by typed name, run on Opus 4.8, AND close the ~12 untested `detailed_rows` dispatch branches; plus a behaviour-preserving enum cleanup.

**Architecture:** Part A adds ONE new metrics MCP tool `potential_counts` (separate from `report_potential`) that returns ready per-manager stage counts (~300 tokens) computed in code — the model reads numbers, never counts. Heavy REUSE: `_pull` / `_group` / fold-once / `build_summary_tables` / `_furthest_stage_rank` / `_tier`. Manager-name resolution is BRAIN-only (the tool lists every active manager → the model maps `Айнура`→`Aynura`); NO code change to `data`/`_apply_scope`. Part B2 adds unit tests only. B3 is a byte-identical enum refactor proven by the golden snapshot.

**Tech Stack:** Python 3.13, asyncpg, Dishka, claude-agent-sdk in-process MCP, openpyxl, pytest-asyncio.

**SCOPE NOTE — B1 DROPPED (owner decision 2026-06-16):** The design's Part B1 (🔖→📌 relabel) is NOT done. The 🔖 "tofu" squares were a TRANSIENT Excel first-open font-load glitch (the owner re-opened the same .xlsx and the squares were gone; the file bytes — U+1F516 — were always correct). There is no code fix for a client-side first-open render-cache glitch, and swapping the glyph would not change first-open behaviour. So `summary.py` labels, the golden snapshot, and the report's RU/UZ "All strings" table are UNCHANGED. The golden stays 100% green (proof nothing in the file moved).

---

## Read before executing — audit trail (development-plan.md §"Skill checklist")

Skills READ in main context (why):
- **postgres-patterns** — Task A4 adds a new SQL query (active-manager roster) on the shared `call_bot.managers` table. Confirms `$1` params (no value param here), `pool.fetch`, snake_case, FK-order test cleanup.
- **test-quality** — Part B2 IS literally untested-branch closure; B2 expected values are derived from the SPEC (`docs/qa/system/report.md` + All-strings + events-catalog), not from running the code (mutation-aware: a test that just echoes the code can't catch a code bug).
- **structured-logging** — the new tool emits `counts_tool_*` events (INFO, snake_case, IDs only, no PII, no f-strings); mirrors `report_tool_*`.
- **python-testing-strategies** — pyramid: unit for the classifier/service, repo-integration for the roster reader, registration drift-lock; `AsyncMock` at the repo boundary; reuse the existing report conftest fixtures (no new fixtures).

Skills SKIPPED (proof from the file map):
- **telegram-features** — the tool returns TEXT to Claude and sends NO new Telegram API surface (no new `bot.<method>` / update type) → no mock-server parity work. The button/handler path is untouched.
- **error-handling-patterns** — Part A reuses the EXISTING `ReportBuildError` + `is_error` + `logger.exception` pattern VERBATIM from `report_potential._run` (mirror, not a new pattern).
- **python-design-patterns** — no new abstraction/hierarchy: one classifier function + one frozen dataclass + one enum sentinel, all mirroring existing report code.
- **python-layered-architecture** — placement mirrors `report_potential` exactly (tool → `PipelineReportService` → repo); no new layer/boundary. Monorepo boundary respected (potential queries the shared `call_bot.managers` schema via SQL, never imports call_bot code).
- **python-performance** — reuses the established fold-once + `asyncio.to_thread` patterns already in the service; the only new structure is a `collections.Counter` over a per-manager list (no new hot path / N+1).
- **async-python-patterns / fastapi-patterns / docker / redis / idioms** — File Map touches none of those surfaces.

Other context read in full this session: the design (`docs/plans/2026-06-16-report-fixes-design.md`), CLAUDE.md, `.claude/rules/development-plan.md`, and every touched source file (`mcp_tools.py`, `pipeline_report_service.py`, `summary_tables.py`, `enums.py`, `templates/summary.py`, `girl_sort.py`, `detailed_rows.py`, `report_repo.py`, `qa_provider.py`, `libs/mcp/registry.py`, `libs/mcp/server.py`, `assistant-claude.md`, the golden test + fixtures).

---

## File Structure

**Part A (additive — new tool + service method + classifier + roster + Opus + brain):**
- `potential/services/report/girl_sort.py` — ADD `_RANK_TO_FUNNEL` map + `NowBucket` enum + `now_bucket()` classifier (co-located with `_furthest_stage_rank`/`_tier`, which are UNCHANGED).
- `potential/services/report/templates/summary.py` — ADD `SummaryTemplates.idle_label()` (the 💤 standalone label — NOT a `FunnelColumn`).
- `potential/services/pipeline_report_service.py` — ADD `ManagerCounts` typed result + `compact_counts()` + `_compute_counts()` + helpers (`_now_counts`, `_now_label`, `_funnel_row_for`). `compact_data` / `_apply_scope` UNCHANGED.
- `potential/repositories/report_repo.py` — ADD `get_active_manager_names()`.
- `potential/repositories/protocols.py` — ADD the method to `ReportContactsReader`.
- `potential/mcp_tools.py` — register `potential_counts` + `_run_counts` + its input schema. `report_potential` UNCHANGED.
- `qa/providers/qa_provider.py` — `model=MODEL_OPUS`.
- `docs/qa/system/assistant-claude.md` — thin routing + manager-resolution rule.

**Part B2 (tests only):**
- `tests/potential/services/report/test_detailed_rows.py` — ADD the uncovered-branch tests (reuse the existing conftest fixtures `make_report_contact` / `_ev`).

**B3 (behaviour-preserving refactor):**
- `potential/services/report/enums.py` — ADD `StatusGlyph`, `ExitColumn`, `ProgramColumn`.
- `potential/services/report/detailed_rows.py` — use `StatusGlyph` constants instead of bare `"🟢"/"❌"/…`.
- `potential/services/report/summary_tables.py` + `templates/summary.py` — exits/programs columns keyed by the new enums (label maps in `summary.py`).

**Spec sync (final task):**
- `docs/qa/report.md` (manager Skill) + `docs/qa/system/report.md` (system) + run `scripts/setup_qa_assistant.sh`.

---

# PART A — assistant counts + Opus + manager resolution

### Task A1: rank→FunnelColumn map + `now_bucket` classifier

**Files:**
- Modify: `potential/services/report/girl_sort.py`
- Test: `tests/potential/services/report/test_girl_sort.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/potential/services/report/test_girl_sort.py` (reuse the module's existing import style; `make_report_contact` / `_ev` come from the report conftest):

```python
from potential.services.report.enums import FunnelColumn
from potential.services.report.girl_sort import (
    NowBucket,
    _RANK_TO_FUNNEL,
    now_bucket,
)
from potential.services.report.contact_fold import fold_report_contact
from potential.models.enums import EventType
from datetime import date


def test_rank_to_funnel_covers_every_open_stage_rank() -> None:
    # Drift-lock: _furthest_stage_rank returns 0..8 for a girl with any visible
    # stage (rank 9 = nothing reached = NEW/IDLE, handled before the map). If a
    # new stage is inserted, this fails until the map is updated.
    assert set(_RANK_TO_FUNNEL) == set(range(9))


def _bucket(contact, events, now=date(2026, 6, 15)):
    folded = fold_report_contact(contact, events, now)
    return now_bucket((contact, events), folded)


def test_now_bucket_fresh_girl_is_new(make_report_contact) -> None:
    contact = make_report_contact(id=1, name="Дина")
    events = [_ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "thinking"}, day=1)]
    assert _bucket(contact, events) is FunnelColumn.NEW


def test_now_bucket_idle_girl_is_idle_sentinel(make_report_contact) -> None:
    # Closed period, nothing new open → IDLE → 💤 (NOT a FunnelColumn).
    contact = make_report_contact(id=2, name="Озода")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(2, EventType.ACTION_SCHEDULED,
            {"kind": "period_waiting", "expected_date": "2026-06-03"}, day=2),
        _ev(3, EventType.ACTION_COMPLETED,
            {"reason_code": "period_started", "period_date": "2026-06-03"}, day=3),
    ]
    assert _bucket(contact, events) is NowBucket.IDLE


def test_now_bucket_active_stage_maps_to_furthest_funnel_column(make_report_contact) -> None:
    # Open analyses (nothing further) → 🧪 = FunnelColumn.ANALYSES.
    contact = make_report_contact(id=3, name="Азиза")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(2, EventType.ACTION_SCHEDULED,
            {"kind": "analysis", "appointment_date": "2026-06-20"}, day=2),
    ]
    assert _bucket(contact, events) is FunnelColumn.ANALYSES


def test_now_bucket_excludes_exited_girls(make_report_contact) -> None:
    # A returned-to-calling girl is GONE → not in any `now` bucket.
    contact = make_report_contact(id=4, name="Ушла")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, day=1),
        _ev(2, EventType.CONTACT_RETURNED_TO_QUEUE, {"reason_code": "no_contact"}, day=7),
    ]
    assert _bucket(contact, events) is None
```

(`_ev` already exists at top of `test_girl_sort.py`; if not, import from the conftest pattern — check the file and reuse, do NOT redefine.)

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/services/report/test_girl_sort.py -q`
Expected: FAIL — `ImportError: cannot import name 'now_bucket'`.

- [ ] **Step 3: Implement in `girl_sort.py`**

Add imports at the top (next to the existing enum imports):

```python
from enum import Enum, auto

from potential.services.report.enums import FunnelColumn
```

Add, directly below `_furthest_stage_rank` (co-located, as the design mandates):

```python
# rank (from _furthest_stage_rank) → the funnel column for the `now` snapshot.
# Ranks 0..8 are the open stages; rank 9 (nothing reached) is impossible here
# because a non-NEW / non-IDLE girl always has a visible stage. The mapping is
# the explicit form of the rank comments above; drift-locked in test_girl_sort.
_RANK_TO_FUNNEL: dict[int, FunnelColumn] = {
    0: FunnelColumn.FLIGHT_RESCHED,  # ✈️
    1: FunnelColumn.DIF,             # 💉
    2: FunnelColumn.DOCTOR_2,        # 🥼🥼
    3: FunnelColumn.DOCTOR_1,        # 🥼
    4: FunnelColumn.TREATMENT,       # 🤒
    5: FunnelColumn.ANALYSES,        # 🧪
    6: FunnelColumn.COKE,            # 💊
    7: FunnelColumn.PERIOD,          # 🌙
    8: FunnelColumn.BOOKMARK,        # 🔖
}


class NowBucket(Enum):
    """The 💤 idle bucket for the `now` snapshot. Deliberately NOT a FunnelColumn
    member: adding a member would inject a 💤 column into the Excel funnel sheet
    (a regression). The funnel/stage buckets reuse FunnelColumn directly."""

    IDLE = auto()


def now_bucket(item: _Item, folded: CandidateRow) -> FunnelColumn | NowBucket | None:
    """Classify a girl into EXACTLY ONE current-state bucket for the `now`
    snapshot, or None if she has EXITED (flown / returned / archived / rejected)
    — an exited girl is gone, not "currently at" any stage. Strict order:
    exited → None, fresh → 🆕, idle → 💤, else her furthest OPEN stage.
    Reuses `_tier` (exit/fresh detection) + `_furthest_stage_rank` — never
    re-derives."""
    contact, events = item
    tier = _tier(contact, events, folded)
    if tier not in (_STAGED, _FRESH):
        return None
    if tier == _FRESH:  # _tier returns _FRESH only for priority_group == NEW
        return FunnelColumn.NEW
    if folded.priority_group == PriorityGroup.IDLE:
        return NowBucket.IDLE
    return _RANK_TO_FUNNEL[_furthest_stage_rank(folded)]
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/potential/services/report/test_girl_sort.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/services/report/girl_sort.py tests/potential/services/report/test_girl_sort.py
git commit -m "feat(report): add now_bucket classifier + rank→FunnelColumn map for counts"
```

---

### Task A2: 💤 standalone idle label

**Files:**
- Modify: `potential/services/report/templates/summary.py`
- Test: `tests/potential/services/report/test_report_templates.py`

- [ ] **Step 1: Write the failing test**

```python
from libs.i18n import _lang_var
from potential.services.report.templates.summary import SummaryTemplates


def test_idle_label_is_emoji_only_both_languages() -> None:
    # 💤 carries no word in the bot (idle_line.py / keyboard_parts.py render the
    # bare emoji), so the counts label is emoji-only — identical RU/UZ.
    token = _lang_var.set("ru")
    try:
        assert SummaryTemplates.idle_label() == "💤"
    finally:
        _lang_var.reset(token)
    token = _lang_var.set("uz")
    try:
        assert SummaryTemplates.idle_label() == "💤"
    finally:
        _lang_var.reset(token)
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/services/report/test_report_templates.py -q -k idle`
Expected: FAIL — `AttributeError: ... 'idle_label'`.

- [ ] **Step 3: Implement** — add to `SummaryTemplates` in `templates/summary.py`:

```python
    @staticmethod
    def idle_label() -> str:
        # 💤 idle is a STANDALONE counts label, not a FunnelColumn (a member
        # would add a 💤 column to the Excel funnel). Emoji-only — the bot
        # renders 💤 with no word (idle_line.py), so RU == UZ.
        return _t(ru="💤", uz="💤")
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/potential/services/report/test_report_templates.py -q -k idle`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/services/report/templates/summary.py tests/potential/services/report/test_report_templates.py
git commit -m "feat(report): add 💤 idle counts label (standalone, not a FunnelColumn)"
```

---

### Task A3: `ManagerCounts` typed result + `compact_counts` service method

**Files:**
- Modify: `potential/services/pipeline_report_service.py`
- Test: `tests/potential/services/test_pipeline_report_service.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/potential/services/test_pipeline_report_service.py` (reuse the file's existing `AsyncMock` repo construction pattern; mirror how `compact_data` is tested there):

```python
from datetime import UTC, date, datetime
from unittest.mock import AsyncMock

from potential.models.candidate_event import CandidateEvent
from potential.models.enums import EventType
from potential.models.report import ReportContactRow
from potential.services.pipeline_report_service import (
    ManagerCounts,
    PipelineReportService,
)


def _c(cid, name, mgr, status="hot"):
    return ReportContactRow(
        id=cid, name=name, source=None, program_type=None,
        pipeline_added_at=datetime(2026, 6, 1, tzinfo=UTC),
        assigned_to=100 + cid, status=status, manager_name=mgr,
    )


def _e(eid, cid, etype, payload, day):
    return CandidateEvent(id=eid, contact_id=cid, event_type=etype,
                          payload=payload, created_at=datetime(2026, 6, day, tzinfo=UTC),
                          created_by=1)


def _svc(contacts, events, roster):
    repo = AsyncMock()
    repo.get_report_contacts.return_value = contacts
    repo.get_active_manager_names.return_value = roster
    evrepo = AsyncMock()
    evrepo.get_batch_for_contacts.return_value = events
    return PipelineReportService(report_repo=repo, events_repo=evrepo)


async def test_compact_counts_now_one_bucket_per_active_girl() -> None:
    contacts = [_c(1, "Лола", "Aynura"), _c(2, "Дина", "Aynura")]
    events = {
        1: [_e(1, 1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
            _e(2, 1, EventType.ACTION_SCHEDULED,
               {"kind": "analysis", "appointment_date": "2026-06-20"}, 2)],
        2: [_e(3, 2, EventType.ADDED_TO_PIPELINE, {"disposition": "thinking"}, 1)],
    }
    svc = _svc(contacts, events, ["Aynura"])
    out = await svc.compact_counts(date(2026, 6, 1), date(2026, 6, 15))
    assert isinstance(out["Aynura"], ManagerCounts)
    # Лола → 🧪 analyses, Дина → 🆕 ; each counted once.
    assert out["Aynura"].now == {"🧪": 1, "🆕": 1}
    # No per-girl chains leak into the counts payload.
    assert "girls" not in out["Aynura"].period


async def test_compact_counts_zero_girl_manager_in_roster_is_zero_filled() -> None:
    svc = _svc([], {}, ["Aynura", "Kamola"])
    out = await svc.compact_counts(date(2026, 6, 1), date(2026, 6, 15))
    assert set(out) == {"Aynura", "Kamola"}
    assert out["Aynura"].now == {}
    # period funnel row is present and zero-filled (Конв. shows «—»).
    assert out["Aynura"].period  # non-empty dict of zeros
    assert "Менеджер" not in out["Aynura"].period


async def test_compact_counts_period_matches_summary_funnel_row() -> None:
    contacts = [_c(1, "Лола", "Aynura")]
    events = {1: [_e(1, 1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1)]}
    svc = _svc(contacts, events, ["Aynura"])
    out = await svc.compact_counts(date(2026, 6, 1), date(2026, 6, 15))
    # Зашло = 1 for the girl added in the window.
    assert out["Aynura"].period["Зашло"] == 1
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/services/test_pipeline_report_service.py -q -k compact_counts`
Expected: FAIL — `ImportError: cannot import name 'ManagerCounts'`.

- [ ] **Step 3: Implement in `pipeline_report_service.py`**

Add imports near the top:

```python
from collections import Counter
from dataclasses import asdict, dataclass

from potential.services.report.girl_sort import (
    NowBucket,
    now_bucket,
    sort_report_items,
    is_overdue,
)
from potential.services.report.templates.summary import SummaryTemplates
```

(`sort_report_items`/`is_overdue` are already imported — merge, don't duplicate. `asdict` is already imported.)

Add the typed result near `_Item`/`_Grouped`:

```python
@dataclass(frozen=True, slots=True, kw_only=True)
class ManagerCounts:
    """One manager's counts for the assistant. `now` = current-stage snapshot
    (human label → count); `period` = the funnel row for the window (header →
    value, with «Менеджер»/conv as «—»). Typed, NOT dict[str, Any]."""

    now: dict[str, int]
    period: dict[str, object]
```

Add the method to `PipelineReportService` (after `compact_data`):

```python
    async def compact_counts(
        self, start: date, end: date
    ) -> dict[str, ManagerCounts]:
        """Ready per-manager stage counts for the assistant (~300 tokens): the
        model READS the numbers instead of counting per-girl chains. ONE pull,
        fold-once, CPU work in a thread. Lists EVERY active manager (roster
        union + zero-fill) so name-resolution never falsely fails and "0" is
        answerable. NO scope filters — counts are always all-managers."""
        try:
            contacts, events = await self._pull(start, end)
            roster = await self._report_repo.get_active_manager_names()
        except _BUILD_ERRORS as e:
            raise ReportBuildError("failed to read pipeline counts") from e
        counts = await asyncio.to_thread(
            self._compute_counts, contacts, events, start, end, roster
        )
        logger.info(
            "report_counts_pulled",
            start=str(start),
            end=str(end),
            managers=len(counts),
            girls=len(contacts),
        )
        return counts

    def _compute_counts(
        self,
        contacts: list[ReportContactRow],
        events: dict[int, list[CandidateEvent]],
        start: date,
        end: date,
        roster: list[str],
    ) -> dict[str, ManagerCounts]:
        grouped = self._group(contacts, events)
        folded_by_id: dict[int, CandidateRow] = {
            contact.id: fold_report_contact(contact, evs, end)
            for items in grouped.values()
            for contact, evs in items
        }
        tables = build_summary_tables(
            grouped, window=(start, end), folded=folded_by_id
        )
        funnel_headers = tables.funnel.headers[1:]  # drop «Менеджер»
        conv = SummaryTemplates.conv_col()
        zero_funnel: dict[str, object] = {
            h: ("—" if h == conv else 0) for h in funnel_headers
        }
        out: dict[str, ManagerCounts] = {}
        for name in sorted(set(roster) | set(grouped)):
            now = _now_counts(grouped.get(name, []), folded_by_id)
            period = _funnel_row_for(tables, name) or zero_funnel
            out[name] = ManagerCounts(now=now, period=period)
        return out
```

Add module-level helpers (near `_summary_for_manager`):

```python
def _now_counts(
    items: list[_Item], folded_by_id: dict[int, CandidateRow]
) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for contact, evs in items:
        bucket = now_bucket((contact, evs), folded_by_id[contact.id])
        if bucket is not None:
            counts[_now_label(bucket)] += 1
    return dict(counts)


def _now_label(bucket: object) -> str:
    if bucket is NowBucket.IDLE:
        return SummaryTemplates.idle_label()
    return SummaryTemplates.funnel_label(bucket)  # FunnelColumn → its emoji label


def _funnel_row_for(tables: SummaryTables, manager: str) -> dict[str, object]:
    row = _row_for(tables.funnel, manager)  # {} if she has no girls
    row.pop(SummaryTemplates.manager_col(), None)
    return row
```

NOTE: `_row_for` (existing) returns `{}` for a manager not in the table (the «Итого» row has manager == «Итого», never a real name, so it never leaks). For B3 mypy, `_now_label` takes `object` and narrows on the sentinel; `funnel_label` accepts a `FunnelColumn`.

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/potential/services/test_pipeline_report_service.py -q -k compact_counts`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/services/pipeline_report_service.py tests/potential/services/test_pipeline_report_service.py
git commit -m "feat(report): compact_counts service method + ManagerCounts typed result"
```

---

### Task A4: active-manager roster reader

**Files:**
- Modify: `potential/repositories/report_repo.py`, `potential/repositories/protocols.py`
- Test: `tests/potential/repositories/test_report_repo.py`

- [ ] **Step 1: Write the failing test**

Add to `tests/potential/repositories/test_report_repo.py` (this module already has the DB harness — reuse its `pytestmark`/pool fixture + any manager-seeding helper; if none, INSERT into `call_bot.managers` directly and clean up in FK order):

```python
async def test_get_active_manager_names_lists_active_operators_only(test_pool) -> None:
    repo = ReportContactsRepository(test_pool)
    await test_pool.execute(
        """
        INSERT INTO call_bot.managers (telegram_id, pseudonym, role, is_active)
        VALUES (90001, 'Aynura', 'manager', true),
               (90002, 'Kamola', 'trainee', true),
               (90003, 'Old',    'manager', false),
               (90004, 'Boss',   'owner',   true)
        ON CONFLICT (telegram_id) DO NOTHING
        """
    )
    names = await repo.get_active_manager_names()
    assert "Aynura" in names and "Kamola" in names
    assert "Old" not in names   # inactive
    assert "Boss" not in names  # owner is the asker, not a pipeline operator
    await test_pool.execute(
        "DELETE FROM call_bot.managers WHERE telegram_id IN (90001,90002,90003,90004)"
    )
```

(Confirm the actual `managers` columns first with the existing repo file; `pseudonym`/`role`/`is_active`/`telegram_id` are used by `manager_repo.py` so they exist.)

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/repositories/test_report_repo.py -q -k active_manager_names`
Expected: FAIL — `AttributeError: ... 'get_active_manager_names'`.

- [ ] **Step 3: Implement** — add to `ReportContactsRepository`:

```python
    async def get_active_manager_names(self) -> list[str]:
        """Pseudonyms of every active pipeline operator (manager/trainee) — the
        roster the counts tool zero-fills, so the assistant resolves a typed
        name and can answer "0". Owner/accountant excluded (not operators).
        Queries the shared call_bot.managers schema via SQL — no call_bot import
        (monorepo boundary)."""
        rows = await self._pool.fetch(
            """
            SELECT pseudonym FROM call_bot.managers
            WHERE is_active = true
              AND role IN ('manager', 'trainee')
              AND pseudonym IS NOT NULL
            ORDER BY pseudonym
            """
        )
        return [r["pseudonym"] for r in rows]
```

Add to `ReportContactsReader` Protocol in `protocols.py`:

```python
    async def get_active_manager_names(self) -> list[str]: ...
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/potential/repositories/test_report_repo.py -q -k active_manager_names`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/repositories/report_repo.py potential/repositories/protocols.py tests/potential/repositories/test_report_repo.py
git commit -m "feat(report): active-manager roster reader for counts zero-fill"
```

---

### Task A5: register `potential_counts` MCP tool

**Files:**
- Modify: `potential/mcp_tools.py`
- Test: `tests/potential/test_report_tool_registration.py`

- [ ] **Step 1: Write the failing tests**

Add to `tests/potential/test_report_tool_registration.py`:

```python
def test_counts_tool_registered_for_all_roles() -> None:
    clear_registry()
    import potential.mcp_tools
    importlib.reload(potential.mcp_tools)
    tool = next((t for t in all_tools() if t.name == "potential_counts"), None)
    assert tool is not None
    # Domain-scoped name + first words bind it to Потенциальные (MCP2 adds obzvon_counts).
    assert tool.description.startswith("Потенциальные")
    assert ManagerRole.OWNER in tool.roles and ManagerRole.MANAGER in tool.roles


@pytest.mark.asyncio
async def test_counts_tool_surfaces_build_failure_as_is_error() -> None:
    from potential.errors import ReportBuildError
    from potential.mcp_tools import _run_counts
    svc = AsyncMock()
    svc.compact_counts.side_effect = ReportBuildError("boom")
    container = MagicMock()
    container.get = AsyncMock(return_value=svc)
    ctx = ToolContext(telegram_id=7, role=ManagerRole.OWNER, bot=AsyncMock(), container=container)
    out = await _run_counts({"start": "2026-06-01", "end": "2026-06-15"}, ctx)
    assert out["is_error"] is True


@pytest.mark.asyncio
async def test_counts_tool_returns_json_payload() -> None:
    import json
    from potential.mcp_tools import _run_counts
    from potential.services.pipeline_report_service import ManagerCounts
    svc = AsyncMock()
    svc.compact_counts.return_value = {"Aynura": ManagerCounts(now={"🧪": 1}, period={"Зашло": 1})}
    container = MagicMock()
    container.get = AsyncMock(return_value=svc)
    ctx = ToolContext(telegram_id=7, role=ManagerRole.OWNER, bot=AsyncMock(), container=container)
    out = await _run_counts({"start": "2026-06-01", "end": "2026-06-15"}, ctx)
    assert "is_error" not in out
    payload = json.loads(out["content"][0]["text"])
    assert payload["Aynura"]["now"] == {"🧪": 1}
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/potential/test_report_tool_registration.py -q -k counts`
Expected: FAIL — no `potential_counts` / no `_run_counts`.

- [ ] **Step 3: Implement in `mcp_tools.py`**

Add `from dataclasses import asdict` (top). Add the schema + handler:

```python
_COUNTS_INPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "start": {"type": "string", "description": "ISO date YYYY-MM-DD"},
        "end": {"type": "string", "description": "ISO date YYYY-MM-DD"},
    },
    "required": ["start", "end"],
}


async def _run_counts(args: dict[str, Any], ctx: ToolContext) -> ToolResult:
    try:
        start = date.fromisoformat(args["start"])
        end = date.fromisoformat(args["end"])
        validate_window(start, end)
    except (ValueError, KeyError, TypeError) as e:
        logger.info("counts_tool_clarify", error=str(e))
        return _text(f"clarify: {e}")
    svc = await ctx.container.get(PipelineReportService)
    try:
        counts = await svc.compact_counts(start, end)
    except (ReportBuildError, OSError):
        # Mirror report_potential: no silent failure — log so the error topic
        # gets it, return is_error so Claude apologizes instead of hallucinating.
        logger.exception(
            "counts_tool_failed", tid=ctx.telegram_id, start=str(start), end=str(end)
        )
        return _text(
            "counts build failed — tell the user to try again later", is_error=True
        )
    payload = {name: asdict(mc) for name, mc in counts.items()}
    logger.info(
        "counts_tool_pulled",
        tid=ctx.telegram_id,
        start=str(start),
        end=str(end),
        managers=len(payload),
    )
    return _text(json.dumps(payload, ensure_ascii=False))
```

In `register()`, AFTER the `report_potential` block, add (idempotent guard, separate from the existing early-return):

```python
    if not any(t.name == "potential_counts" for t in all_tools()):
        register_tool(
            AssistantTool(
                name="potential_counts",
                description=(
                    "Потенциальные pipeline — ready per-manager stage COUNTS for a "
                    "date window. USE THIS to answer 'how many', 'how many at stage "
                    "X', 'compare managers', 'across how many managers' WITHOUT the "
                    "file: you READ the numbers, never recount chains. Per manager: "
                    "`now` (each active girl in EXACTLY ONE current bucket — 🆕 / 🌙 / "
                    "💊 / 🧪 / 🤒 / 🥼 / 🥼🥼 / 💉 / ✈️ / 🔖 / 💤 idle; exited girls "
                    "excluded) and `period` (the funnel row for the window: Зашло, "
                    "stages, 🛫, Конв.). Lists EVERY active manager (zero-filled) so "
                    "you can resolve a typed name and answer '0'. start/end ISO dates."
                ),
                input_schema=_COUNTS_INPUT_SCHEMA,
                roles=frozenset(ManagerRole),
                run=_run_counts,
            )
        )
```

NOTE: refactor `register()` so the existing `report_potential` early-`return` does NOT skip the counts registration — guard EACH tool with its own `if not any(...)` block (remove the top-level early return, or register counts before it). Keep idempotent.

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/potential/test_report_tool_registration.py -q`
Expected: PASS (both report_potential and potential_counts tests).

- [ ] **Step 5: Commit**

```bash
git add potential/mcp_tools.py tests/potential/test_report_tool_registration.py
git commit -m "feat(assistant): register potential_counts metrics tool"
```

---

### Task A6: assistant → Opus 4.8

**Files:**
- Modify: `qa/providers/qa_provider.py`
- Test: `tests/qa/providers/test_qa_provider_model.py` (new)

- [ ] **Step 1: Write the failing test**

```python
from unittest.mock import MagicMock

from libs.services.claude_process_manager import MODEL_OPUS
from qa.providers.qa_provider import QAProvider


def test_qa_process_manager_runs_on_opus() -> None:
    pm = QAProvider().process_manager(MagicMock(), MagicMock())
    assert pm._model == MODEL_OPUS  # budget-accepted owner decision 2026-06-16
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/qa/providers/test_qa_provider_model.py -q`
Expected: FAIL — `_model` is `MODEL_SONNET` (default).

- [ ] **Step 3: Implement** — in `qa_provider.py` change the import and add `model=MODEL_OPUS`:

```python
from libs.services.claude_process_manager import MODEL_OPUS, ClaudeProcessManager
```
```python
        return ClaudeProcessManager(
            cwd=settings.qa_project_path,
            max_turns=None,
            tools="Skill",
            model=MODEL_OPUS,
            session_store=RedisSessionStore(r, surface="qa"),
        )
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/qa/providers/test_qa_provider_model.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add qa/providers/qa_provider.py tests/qa/providers/test_qa_provider_model.py
git commit -m "feat(assistant): run QA assistant on Opus 4.8 (budget accepted)"
```

---

### Task A7: brain — routing + manager resolution

**Files:**
- Modify: `docs/qa/system/assistant-claude.md`
- Test: `tests/qa/test_assistant_brain_drift.py` (new — source-grep drift-lock)

- [ ] **Step 1: Write the failing test**

```python
from pathlib import Path

_BRAIN = Path("docs/qa/system/assistant-claude.md").read_text(encoding="utf-8")


def test_brain_routes_aggregates_to_counts_tool() -> None:
    assert "potential_counts" in _BRAIN


def test_brain_has_manager_resolution_rule() -> None:
    # Resolve a typed name against the roster BEFORE saying "not found".
    low = _BRAIN.lower()
    assert "roster" in low or "every active manager" in low
    assert "not found" in low  # the "never say not found without checking" rule
```

- [ ] **Step 2: Run to verify it fails**

Run: `pytest tests/qa/test_assistant_brain_drift.py -q`
Expected: FAIL (brain has no `potential_counts` yet).

- [ ] **Step 3: Implement** — in `docs/qa/system/assistant-claude.md`, in the "## The report (Potential analytics)" section, ADD a thin routing paragraph + the resolution rule (English; no RU/UZ strings in the brain):

```markdown
### Counts vs. data vs. file (routing)

- An AGGREGATE question — "how many", "how many at stage X", "compare managers",
  "across how many managers", "how many are idle / on the flight now" — call
  **`potential_counts`** (start/end). It returns ready per-manager numbers:
  `now` (the current-stage snapshot) and `period` (the funnel for the window).
  READ the numbers and answer; do NOT recount chains, do NOT open the file. For
  "now" use the `now` block, for "for May / last week" use `period`. To answer a
  cross-manager total, SUM the per-manager numbers yourself (the tool gives no
  grand total). Use the NARROWEST window that answers the question.
- ONE girl, or "why / what happened to her" → `report_potential mode=data`
  scoped (`name`/`manager`/`only_overdue`/`only_donors`).
- The .xlsx file itself → `report_potential mode=file`.

### Resolving a manager by name

`potential_counts` lists EVERY active manager (even with 0 girls). The stored
pseudonyms may be in a different script than the manager typed (e.g. they typed
«Айнура», the roster has «Aynura»). ALWAYS resolve the typed name against that
roster FIRST — match it to the closest pseudonym and use that. NEVER answer "not
found" / "no such manager" without checking the roster. If two names are equally
close, ASK which one. A manager with 0 girls is a valid "0" answer, not "not
found".
```

- [ ] **Step 4: Run to verify it passes**

Run: `pytest tests/qa/test_assistant_brain_drift.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add docs/qa/system/assistant-claude.md tests/qa/test_assistant_brain_drift.py
git commit -m "docs(assistant): brain routing for potential_counts + manager-name resolution"
```

---

# PART B2 — `detailed_rows` dispatch coverage (tests only)

All B2 tasks add tests to `tests/potential/services/report/test_detailed_rows.py`, reusing the existing `make_report_contact` fixture + the module-level `_ev` helper. Expected icons/words come from `docs/qa/report.md` §"All strings" (Action labels) + `docs/qa/system/report.md` §"Report shape", NOT from running the code. `now=date(2026, 6, 15)` unless a test needs an open/overdue boundary. Golden stays green (these are read-only assertions on the existing builder).

### Task B2.1: ACTION_SCHEDULED kinds (coke / doctor_1st / treatment / other)

**Files:** Test: `tests/potential/services/report/test_detailed_rows.py`

- [ ] **Step 1: Write failing tests**

```python
def test_scheduled_coke_doctor1_treatment_other_actions(make_report_contact) -> None:
    contact = make_report_contact(id=30, name="Стадии")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.ACTION_SCHEDULED, {"kind": "coke_course"}, 2),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert any(r.action == "💊 КОК" for r in rows)

    contact = make_report_contact(id=31, name="Док1")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.ACTION_SCHEDULED,
            {"kind": "doctor_1st", "scheduled_date": "2026-06-20"}, 2),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert any(r.action == "🥼 Врач 1" for r in rows)

    contact = make_report_contact(id=32, name="Лечение")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.ACTION_SCHEDULED,
            {"kind": "treatment", "end_date": "2026-06-25", "full_ru": "курс"}, 2),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert any(r.action == "🤒 Лечение" for r in rows)

    contact = make_report_contact(id=33, name="Другое")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.ACTION_SCHEDULED,
            {"kind": "other", "end_date": "2026-06-25", "full_ru": "что-то"}, 2),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert any(r.action == "🔖 Другое" for r in rows)
```

- [ ] **Step 2: Run** — `pytest tests/potential/services/report/test_detailed_rows.py -q -k scheduled_coke` → these PASS immediately (the branches already work; the tests just cover them). If any assertion FAILS, that is a REAL bug — STOP, capture it, and report (per the design: a wrong cell would otherwise ship silently). Do NOT change the test to match buggy output.
- [ ] **Step 3:** No implementation expected (coverage tests). If a real bug is found, fix it in `detailed_rows.py` in this task and note it in the commit.
- [ ] **Step 4: Run** the full file: `pytest tests/potential/services/report/test_detailed_rows.py -q`
- [ ] **Step 5: Commit**

```bash
git add tests/potential/services/report/test_detailed_rows.py
git commit -m "test(report): cover ACTION_SCHEDULED coke/doctor1/treatment/other dispatch"
```

### Task B2.2: COKE day-math + 🟡/🟠 boundary + COKE_EXTENDED

- [ ] **Step 1: Write failing tests** — assert `_apply_coke_state` math (`total = 21×(1+ext)`, `taken = coke_total_days or coke_day`), the `_coke_open_status` boundary (🟠 when `coke_day > total`, else 🟡), and that a `COKE_EXTENDED` event adds a `↳ продление` subrow:

```python
def test_coke_day_total_and_open_status(make_report_contact) -> None:
    contact = make_report_contact(id=34, name="Кок")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.ACTION_SCHEDULED,
            {"kind": "coke_course", "start_date": "2026-06-01"}, 1),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    coke = next(r for r in rows if r.action == "💊 КОК")
    assert coke.start == "01.06"
    assert coke.day.endswith("/21")          # 21×(1+0)
    assert coke.status in ("🟡", "🟠")        # open → live status

def test_coke_extended_adds_prolong_subrow(make_report_contact) -> None:
    contact = make_report_contact(id=35, name="КокПрод")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.ACTION_SCHEDULED, {"kind": "coke_course", "start_date": "2026-06-01"}, 1),
        _ev(3, EventType.COKE_EXTENDED, {"full_ru": "+21"}, 5),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert any(r.action.startswith("↳") for r in rows)
```

(For an exact 🟠-boundary assert, build a folded `CokeState` whose `coke_day > total`; consult `_coke_open_status` and use the fold — derive the expected from `total = 21×(1+ext)`.)

- [ ] **Steps 2-5:** as B2.1; commit `test(report): cover COKE day-math + open status boundary + extension subrow`.

### Task B2.3: ACTION_CANCELLED reasons

- [ ] **Step 1: Write failing tests** — one per reason, asserting the close status from §"Report shape" (success → 🟢, negative → ❌):

```python
def test_cancelled_reasons_status(make_report_contact) -> None:
    cases = [
        # (reason_code, extra_payload, expected_icon, expected_status)
        ("stopped_coke", {"auto_trigger": "dif_injected", "stop_date": "2026-06-10"}, "💊 КОК", "🟢"),
        ("stopped_coke", {"stop_date": "2026-06-10", "full_ru": "сама"}, "💊 КОК", "❌"),
        ("not_treated", {"full_ru": "не лечилась"}, "🤒 Лечение", "❌"),
        ("treatment_completed", {"completion_date": "2026-06-10"}, "🤒 Лечение", "🟢"),
        ("other_cancelled", {"cancel_date": "2026-06-10", "full_ru": "отмена"}, "🔖 Другое", "❌"),
    ]
    sched = {
        "💊 КОК": {"kind": "coke_course", "start_date": "2026-06-01"},
        "🤒 Лечение": {"kind": "treatment", "end_date": "2026-06-25", "full_ru": "курс"},
        "🔖 Другое": {"kind": "other", "end_date": "2026-06-25", "full_ru": "x"},
    }
    for i, (reason, extra, icon, status) in enumerate(cases):
        contact = make_report_contact(id=40 + i, name=f"C{i}")
        events = [
            _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
            _ev(2, EventType.ACTION_SCHEDULED, sched[icon], 2),
            _ev(3, EventType.ACTION_CANCELLED, {"reason_code": reason, **extra}, 10),
        ]
        rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
        row = next(r for r in rows if r.action == icon)
        assert row.status == status, (reason, row.status)
```

- [ ] **Steps 2-5:** as B2.1; commit `test(report): cover ACTION_CANCELLED reason dispatch (auto/manual coke, not_treated, completed, other)`.

### Task B2.4: results, DIF, flight, extension, reassign, reentry

- [ ] **Step 1: Write failing tests:**

```python
def test_analysis_result_ok_is_green(make_report_contact) -> None:
    contact = make_report_contact(id=50, name="Док1ОК")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.ACTION_SCHEDULED, {"kind": "doctor_1st", "scheduled_date": "2026-06-05"}, 2),
        _ev(3, EventType.ANALYSIS_RESULT, {"verdict": "ok", "verdict_date": "2026-06-06"}, 6),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert next(r for r in rows if r.action == "🥼 Врач 1").status == "🟢"

def test_donor_result_ok_is_green(make_report_contact) -> None:
    contact = make_report_contact(id=51, name="Док2ОК", program_type="surrogate_donor")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.ACTION_SCHEDULED, {"kind": "doctor_2nd", "scheduled_date": "2026-06-05"}, 2),
        _ev(3, EventType.ANALYSIS_DONOR_RESULT, {"verdict": "ok", "donor_expected_at": "2026-06-06"}, 6),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert next(r for r in rows if r.action.startswith("🥼🥼")).status == "🟢"

def test_dif_injected_skipped_rescheduled(make_report_contact) -> None:
    contact = make_report_contact(id=52, name="ДИФок")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.DIF_RESCHEDULED, {"new_date": "2026-06-08", "full_ru": "перенос"}, 3),
        _ev(3, EventType.DIF_INJECTED, {"date": "2026-06-08"}, 8),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    dif = next(r for r in rows if r.action == "💉 ДИФ-инъекция")
    assert dif.status == "🟢"

    contact = make_report_contact(id=53, name="ДИФскип")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.DIF_RESCHEDULED, {"new_date": "2026-06-08"}, 3),
        _ev(3, EventType.DIF_SKIPPED, {"skip_date": "2026-06-09", "full_ru": "не уколола"}, 9),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert next(r for r in rows if r.action == "💉 ДИФ-инъекция").status == "❌"

def test_flown_not_flown_rescheduled(make_report_contact) -> None:
    contact = make_report_contact(id=54, name="Летит")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.FLIGHT_RESCHEDULED, {"new_date": "2026-06-10"}, 3),
        _ev(3, EventType.FLOWN, {}, 10),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert next(r for r in rows if r.action == "✈️ Вылет").status == "🟢"

    contact = make_report_contact(id=55, name="НеЛетит")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.FLIGHT_RESCHEDULED, {"new_date": "2026-06-10"}, 3),
        _ev(3, EventType.NOT_FLOWN, {"not_flown_date": "2026-06-11", "full_ru": "не улетела"}, 11),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert next(r for r in rows if r.action == "✈️ Вылет").status == "❌"

def test_treatment_extension_subrow(make_report_contact) -> None:
    contact = make_report_contact(id=56, name="ЛечПрод")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.ACTION_SCHEDULED, {"kind": "treatment", "end_date": "2026-06-20", "full_ru": "курс"}, 2),
        _ev(3, EventType.ACTION_EXTENDED, {"previous_event_id": 2, "new_end_date": "2026-06-27", "full_ru": "+нед"}, 5),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert any(r.action.startswith("↳") for r in rows)

def test_reassigned_exit_row_shows_target(make_report_contact) -> None:
    contact = make_report_contact(id=57, name="Передана")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1),
        _ev(2, EventType.CONTACT_REASSIGNED, {"to_manager_name": "Камола"}, 8),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    exit_row = next(r for r in rows if r.action == "🔄 Передана")
    assert "Камола" in exit_row.full_text

def test_reentry_tag_on_entry(make_report_contact) -> None:
    contact = make_report_contact(id=58, name="Вернулась")
    events = [
        _ev(1, EventType.ADDED_TO_PIPELINE,
            {"disposition": "wants_program", "previous_queue_return_event_id": 99}, 1),
        _ev(2, EventType.ACTION_SCHEDULED, {"kind": "coke_course", "start_date": "2026-06-01"}, 2),
    ]
    rows = build_detail_rows(contact, events, now=date(2026, 6, 15))
    assert "(" in rows[0].entry  # reentry tag appended to the entry token
```

- [ ] **Steps 2-5:** as B2.1; commit `test(report): cover results/DIF/flight/extension/reassign/reentry dispatch`.

### Task B2.5: confirm CONTACT_REJECTED / CONTACT_NOT_JOINED_PROGRAM are intentionally unrendered

- [ ] **Step 1: Write the test** — these `EventType`s have NO `et ==` branch in `build_detail_rows`; confirm they produce no extra chain row (verify the enum member names first, then):

```python
def test_rejected_and_not_joined_program_render_no_extra_row(make_report_contact) -> None:
    # No dispatch branch exists for these (intentional, MCP1 scope) — they must
    # not crash and must not add a chain row. If they SHOULD show a row, that is
    # a real bug → fix + file it (design B2).
    contact = make_report_contact(id=59, name="Реджект")
    base = [_ev(1, EventType.ADDED_TO_PIPELINE, {"disposition": "wants_program"}, 1)]
    rows_base = build_detail_rows(contact, base, now=date(2026, 6, 15))
    for et in (EventType.CONTACT_REJECTED, EventType.CONTACT_NOT_JOINED_PROGRAM):
        evs = [*base, _ev(2, et, {}, 6)]
        rows = build_detail_rows(contact, evs, now=date(2026, 6, 15))
        assert len(rows) == len(rows_base)
```

(If `CONTACT_REJECTED`/`CONTACT_NOT_JOINED_PROGRAM` aren't real `EventType` members, drop the missing one and note it; the point is to lock the intentional no-render.)

- [ ] **Steps 2-5:** as B2.1; commit `test(report): lock intentional no-render of rejected / not-joined events`.

---

# PART B3 — behaviour-preserving enum cleanup (golden byte-identical)

### Task B3.1: status-glyph constants in `detailed_rows.py`

**Files:** Modify `potential/services/report/enums.py`, `potential/services/report/detailed_rows.py`; Test: golden snapshot.

- [ ] **Step 1: Add the enum** to `enums.py`:

```python
class StatusGlyph(StrEnum):
    """Per-row close status glyphs (StrEnum so a cell value is still the exact
    string — output is byte-identical, locked by the golden snapshot)."""

    OK = "🟢"
    FAIL = "❌"
    REJECT = "🔴"
    DUE_OK = "🟡"
    OVERDUE = "🟠"
```

(import `StrEnum` from `enum`.)

- [ ] **Step 2: Replace bare glyph literals** in `detailed_rows.py` with `StatusGlyph.*` (e.g. `status="🟢"` → `status=StatusGlyph.OK`, the overdue `f"🟠 {days} {…}"` → `f"{StatusGlyph.OVERDUE} {days} {…}"`, `_coke_open_status` returns `StatusGlyph.OVERDUE`/`DUE_OK`). Because `StrEnum` member == its string, every cell value is unchanged.

- [ ] **Step 3: Run the golden** — `pytest tests/potential/services/report/test_report_golden.py -q`
Expected: PASS unchanged (byte-identical proves zero output change). If it fails, a value drifted — revert the offending literal.

- [ ] **Step 4: Run** `pytest tests/potential/services/report/ -q` (all report tests green).

- [ ] **Step 5: Commit** `refactor(report): status glyphs → StatusGlyph enum (golden byte-identical)`.

### Task B3.2: exits/programs summary columns → enums

**Files:** Modify `enums.py`, `summary_tables.py`, `templates/summary.py`; Test: golden + summary-tables tests.

- [ ] **Step 1: Add `ExitColumn` / `ProgramColumn`** to `enums.py` (member order == displayed order), mirroring `FunnelColumn`/`FailureColumn`:

```python
class ExitColumn(Enum):
    LEFT = auto()        # Ушло
    ARCHIVED = auto()    # 🗑 архив
    RETURNED = auto()    # ↩️ в обзвон
    REASSIGNED = auto()  # 🔄 передано (не потеря)


class ProgramColumn(Enum):
    SURROGATE = auto()        # 🤰 Сурмама
    DONOR = auto()            # 🥚 Донор
    SURROGATE_DONOR = auto()  # 🤰🥚 Сурмама + донор
    NONE = auto()             # — не выбрана
```

- [ ] **Step 2: Add label maps + `exit_label`/`program_label`** to `templates/summary.py` (one source per column, like `_FUNNEL_LABELS`), taking the EXISTING RU/UZ strings VERBATIM (`🗑 архив`/`🗑 arxiv`, `↩️ в обзвон`/`↩️ obzvonga`, `🔄 передано (не потеря)`/`🔄 o'tkazildi (yo'qotish emas)`, `🤰 Сурмама`/`🤰 Surma'ma`, `🥚 Донор`/`🥚 Donor`, `🤰🥚 Сурмама + донор`/`🤰🥚 Surma'ma + donor`, `— не выбрана`/`— tanlanmagan`). Move the inline `_t(...)` headers in `summary_tables.py` to these maps. `_program_idx` keyed by `ProgramColumn`.

- [ ] **Step 3: Run the golden** — `pytest tests/potential/services/report/test_report_golden.py tests/potential/services/report/test_summary_tables.py -q`
Expected: PASS unchanged (strings identical → byte-identical).

- [ ] **Step 4: Run** `pytest tests/potential/services/report/ -q`.

- [ ] **Step 5: Commit** `refactor(report): exits/programs columns → enums (golden byte-identical)`.

---

# Spec sync (FINAL task — mandatory, drift-locked)

### Task S1: refresh the report spec pair + regenerate assistant skills

**Files:** `docs/qa/report.md` (manager), `docs/qa/system/report.md` (system), run `scripts/setup_qa_assistant.sh`.

- [ ] **Step 1 — system spec** (`docs/qa/system/report.md`): add a section for `potential_counts` — contract (`now` = exactly-one-bucket current snapshot via `now_bucket`/`_RANK_TO_FUNNEL`; `period` = funnel row; roster union + zero-fill via `get_active_manager_names`; 💤 standalone label NOT a FunnelColumn; reuse map `_pull`/`_group`/fold-once/`build_summary_tables`/`_furthest_stage_rank`/`_tier`; `ReportBuildError`+`is_error`; `to_thread`; logs `report_counts_pulled`/`counts_tool_*`), the Opus flip, the brain routing + manager-resolution rule, and the B3 enum cleanup. State B1 was NOT done (transient Excel glitch, not a data bug).

- [ ] **Step 2 — manager spec** (`docs/qa/report.md`): in the assistant-facing prose, add that the assistant answers "how many at stage X / now / per manager / compare / how many managers" instantly in the manager's language. The `now` buckets are emoji-only (🆕 🌙 💊 🧪 🤒 🥼 🥼🥼 💉 ✈️ 🔖 💤) — carry no language, so NO new RU/UZ "All strings" rows. Keep the STRICT-RULE banner. Do NOT change any existing RU/UZ string (B1 dropped → 🔖 stays, golden unchanged).

- [ ] **Step 3 — regenerate** the assistant skills:

Run: `bash scripts/setup_qa_assistant.sh`
Expected: `qa-assistant/.claude/skills/qa-report/SKILL.md` refreshed from `docs/qa/report.md`.

- [ ] **Step 4 — run the docs drift-locks + full report/qa suites:**

Run: `pytest tests/libs/docs/ tests/potential/services/report/ tests/potential/ tests/qa/ -q`
Expected: PASS (Cyrillic only inside RU/UZ tables; STRICT-RULE banner present; golden green).

- [ ] **Step 5: Commit**

```bash
git add docs/qa/report.md docs/qa/system/report.md qa-assistant/.claude/skills/
git commit -m "docs(report): sync spec pair for potential_counts + Opus + enum cleanup"
```

---

## Self-review (writing-plans §Self-Review)

**Spec coverage vs. design:**
- Part A A0/A1/A2 (counts tool, metrics layer, reuse) → Tasks A1–A5. ✔
- A3 manager resolution brain-only (no `_apply_scope` change) → A7 (brain) + A4 (roster in the tool). ✔
- A4 Opus → A6. ✔
- A5 thin brain, detail in tool description → A5 description + A7. ✔
- 💤 standalone (NOT FunnelColumn) trap → A1 `NowBucket` + A2 `idle_label` + drift-lock. ✔
- Typed result (not dict[str,Any]) → `ManagerCounts` frozen+slots (A3). ✔
- rank→FunnelColumn co-located + drift-lock (0–8) → A1. ✔
- roster union + zero-fill → A3 `_compute_counts` + A4. ✔
- B2 ~12 branches + CONTACT_REJECTED/NOT_JOINED check → B2.1–B2.5. ✔
- B3 optional enum cleanup → B3.1/B3.2 (owner said "сразу с енумами"). ✔
- Spec sync pair + setup script → S1. ✔
- **B1 (🔖→📌) intentionally OMITTED** — owner decision 2026-06-16 (transient Excel glitch, not a bug); golden stays green = proof the file is unchanged. ✔ (deviation from design, owner-approved)

**Placeholder scan:** no TBD/"handle errors"/"similar to" — every code + test step shows real content.

**Type consistency:** `now_bucket` returns `FunnelColumn | NowBucket | None` (A1) consumed by `_now_label`/`_now_counts` (A3); `ManagerCounts(now: dict[str,int], period: dict[str,object])` used identically in A3 tests + A5 tool (`asdict`); `get_active_manager_names` signature matches across repo (A4), protocol (A4), and service call (A3); `idle_label`/`funnel_label` both return `str`.

**Edge cases covered:** girl at multiple open stages → counted once (furthest, A1); 0-girl manager → zero-filled (A3 test); exited girl → excluded (A1 test); empty pipeline → `{}` per manager (A3 test); UZ labels (A2 test, emoji-only); rank 9 impossible (drift-lock A1); infra failure → `ReportBuildError`+`is_error` (A5 test).

## Honesty / acceptance

Deterministic parts (counts correctness, typing, zero-fill, golden green) are guaranteed by the tests above. The LLM-facing behaviour (does Opus route to `potential_counts` and read the number; does it resolve `Айнура`→`Aynura`) is made RELIABLE by the metrics layer + clear tool description + brain rule, but is probabilistic — **acceptance = a dev re-test after Execute**: re-run the two questions that failed on 2026-06-16 — "сколько на вылете у всех" and "Айнура сколько на вылете" — and confirm a numeric answer (not a punt to the file). After deploy, re-check the Usage "Agent SDK" line (Opus draws the $200/mo pool faster).

## Out of scope
Обзвон counts (MCP2 `obzvon_counts`); any change to `report_potential` file/data behaviour; B1 🔖 relabel (dropped); casefold/transliteration in code (resolution is brain-only). Do NOT commit `docs/plans/2026-06-15-lab-conduit-design.md` (separate LAB work).
