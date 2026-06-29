# Coke-stop = green-on-DIF-only + list expandable bold — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task in the main context (subagents FORBIDDEN per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Coke (КОК) course is auto-stopped ONLY by a DIF injection (rendered 🟢 + expandable reason); the flight auto-stop is removed; the list active-stage expandable renders Markdown bold like the card. Bundles an already-coded analyses-reschedule bugfix (Part C) so all three ship in one deploy.

**Architecture:** Event-sourced fold → frozen state → pure render. Part A removes one event-write (flight coke auto-stop), adds one fold-captured field (`CokeState.closed_auto_trigger`), and branches two render functions on it. Part B swaps one escape call for the Markdown-aware helper already used by the card. No DB migration — the green glyph + reason are produced at RENDER time keyed on the closing event's `auto_trigger == "dif_injected"`, so old DIF-stop events render correctly with no backfill.

**Tech Stack:** Python 3.13, asyncpg, aiogram 3.x, Dishka, structlog, pytest-asyncio. Bilingual UI via `libs.i18n._t(ru, uz)`.

## Global Constraints

- **Test scope each task:** `pytest tests/potential/` (~design baseline 2702 passed). Full gate `pytest tests/` only at post-work.
- **NO edits to** `CLAUDE.md`, `.claude/rules/*.md`, `.claude/settings.json`, `.claude/hooks/*`, `.claude/commands/*`. Spec sync touches `docs/potential/` ONLY.
- **NO DB migration, NO backfill.** Render-time keying on `auto_trigger == "dif_injected"`.
- **Bilingual:** every trainee-facing string via `_t(ru, uz)`; every templates change carries a UZ-branch test (`_lang_var.set("uz")`).
- **Structured logging:** removal must not introduce a silent path — touched service methods keep their existing `*_txn_started`/`*_txn_committed` events.
- **Spec style (finalize task):** manager skills English-only prose + a `## All strings (RU / UZ)` table with UZ taken VERBATIM from the `_t(...)` in code; STRICT-RULE banner; no Cyrillic outside the RU/UZ tables.

## Owner-locked corrections to the design (resolved 2026-06-19)

The design (`2026-06-17-coke-stop-green-and-list-bold-design.md`) §1.1/§2/§3.1/§4/§9 contains a **factual code-map error** that this plan corrects. Confirmed by exhaustive grep of every `STOPPED_COKE` writer:

1. **There is NO "donor verdict" coke auto-stop.** `record_donor_verdict` (the 2nd-doctor / donor verdict, `analysis_service.py:474`) writes only `ANALYSIS_DONOR_RESULT`; it never touches the coke. The design's quoted snippet at "L651-660" actually lives inside **`global_stop_on_doctor_rejection`** (`analysis_service.py:595`) — the **1st-doctor rejection** cascade (trigger: `verdict_rejected_flow.py`, `track_context="doctor_1st"`) that closes ALL of a rejected girl's open tracks at once (period, coke, treatment, track_c, dif).
2. **Owner decision (2026-06-19): DO NOT touch `global_stop_on_doctor_rejection`.** When the 1st doctor rejects the girl she is out — closing everything (including coke) is correct terminal behaviour and stays.
3. **Therefore Part A removes ONLY the flight (`mark_flown`) coke auto-stop.** DIF injection stop kept (→ 🟢 + reason). Manual stop unchanged (→ ❌). 1st-doctor-rejection cascade unchanged (→ its coke-stop still renders ❌, it is not `dif_injected`).

**`stopped_coke` emitters AFTER this phase** (used in the spec-sync task): `mark_dif_injected` (auto, `auto_trigger="dif_injected"`) + `period_service.stop_coke` (manual) + `global_stop_on_doctor_rejection` (1st-doctor reject cascade). **REMOVED:** `mark_flown` (flight).

## Read before executing — skill audit trail

**READ (relevant):**
- `superpowers:writing-plans` — this plan is its output.
- `~/.claude/skills/structured-logging/SKILL.md` — Part A removes an event-append inside a logged transaction; confirmed `mark_flown` keeps `flown_txn_started`/`flown_txn_committed` (only the inner coke-append + its `auto_stop_coke` log field go) → no silent path, "log OR raise" intact.
- `~/.claude/skills/python-testing-strategies/SKILL.md` — service tests mock at the repo boundary (`AsyncMock(spec=...)`), assert appended-event list; render/fold tests are pure functions; UZ branch via `_lang_var.set("uz")`.
- `~/.claude/skills/test-quality/SKILL.md` — the render glyph branch (`dif_injected` → 🟢 else ❌) and the fold trigger-capture are the mutation-sensitive lines; each gets a paired dif/manual test so a flipped condition is caught.

**SKIPPED (proof):**
- `postgres-patterns` — no SQL / migration / query; design §10 "No migration. No new dependency"; only reads an existing `payload.get("auto_trigger")`.
- `python-layered-architecture` — no new layer/boundary; reuses the existing fold→state→render→template placement (one dataclass field, one template method, two render branches).
- `python-design-patterns` — no new abstraction or class hierarchy.
- `python-performance` — no hot-path / data-structure change; render complexity unchanged (a removed branch is strictly cheaper).
- `async-python-patterns` — no new task/concurrency; `mark_flown`'s transaction shape is unchanged (still FLOWN append + `mark_in_program_on_conn`).
- `error-handling-patterns` — removal only; no new `except` / retry / fallback.
- `telegram-features` — Part B reuses the already-shipped `md_to_telegram_html` helper inside an existing `<blockquote expandable>`; NO new Bot API method or update type → no `/mock-sync` needed.
- `fastapi-patterns`, `docker-*`, `redis-patterns`, `python-idioms` — no files of those kinds touched.

## File Structure

| Path | Responsibility / change |
|---|---|
| `potential/services/dif_service.py` | `mark_flown`: remove the coke auto-stop append + drop `previous_coke_event_id` param + drop `auto_stop_coke` log field. `mark_dif_injected`: UNCHANGED (keeps its stop + param). |
| `potential/services/protocols.py` | `FlownMarker.mark_flown`: drop `previous_coke_event_id` param. `DifInjector`: UNCHANGED. |
| `potential/features/potential_pipeline/handlers/track_d/fly_ok_picker.py` | `handle_fly_ok_save`: drop the lead `fetch_card` + `previous_coke` + the kwarg. `dif_ok_picker.py`: UNCHANGED. |
| `potential/models/track_state.py` | `CokeState`: add `closed_auto_trigger: str | None = None`. |
| `potential/services/track_state/period.py` | `compute_coke` STOPPED branch: capture `closed_auto_trigger` from `payload.get("auto_trigger")`. |
| `potential/features/potential_pipeline/templates/period_templates.py` | `CokeStopTemplates`: add `auto_stop_reason(trigger)` `_t(ru, uz)`. |
| `potential/features/potential_pipeline/render/track_a_line.py` | `build_coke_lines` STOPPED branch: 🟢 + reason when `dif_injected`, else ❌ + own text. |
| `potential/features/potential_pipeline/render/idle_line.py` | coke-STOPPED candidate: `CLOSED_SUCCESS` + reason when `dif_injected`, else `CLOSED_NEGATIVE` + own text. |
| `potential/features/potential_pipeline/templates/list.py` | line ~147: `md_to_telegram_html(raw)` instead of `_html.escape(raw)` (Part B). Name escape at line 122 UNCHANGED. |
| `potential/services/track_state/compute_analyses.py` | **Part C (already coded, unstaged):** `ACTION_EXTENDED` carries `appointment_event_id=ev.id`. |
| `docs/potential/{track-a,track-d,list}.md` + `system/*` + `system/events-catalog.md` + `system/logging-events.md` | spec sync (final task). `track-b.md` gets NO coke-stop claim (correction). |

**Do NOT touch** the finale concept's identically-named `previous_coke_event_id` (`potential/models/finale.py`, `potential/services/finale_service.py`, `potential/services/track_state/finale_preconditions.py`, `potential/models/card_data.py`, and their tests `test_button_styles.py` / `test_archive_flow.py` / `test_finale_service_mark_joined.py` / `test_compute_finale_preconditions.py`) — it is `FinalePreconditions.previous_coke_event_id`, unrelated to `mark_flown`.

---

### Task 1 (Part A1): Remove the flight coke auto-stop + drop `previous_coke_event_id` plumbing

**Files:**
- Modify: `potential/services/dif_service.py` (`mark_flown`, ~209-258)
- Modify: `potential/services/protocols.py` (`FlownMarker`, ~627-636)
- Modify: `potential/features/potential_pipeline/handlers/track_d/fly_ok_picker.py` (`handle_fly_ok_save`, ~58-116)
- Test: `tests/potential/services/test_dif_service.py` (~235-266)
- Test: `tests/potential/features/potential_pipeline/handlers/track_d/test_fly_ok_picker.py` (~13-63)

**Interfaces:**
- Produces: `DifService.mark_flown(*, contact_id: int, telegram_id: int, flight_date: date) -> int` (no `previous_coke_event_id`).
- `mark_dif_injected` keeps `previous_coke_event_id: int | None` — UNCHANGED.

- [ ] **Step 1: Rewrite the two `mark_flown` service tests to the new contract**

In `tests/potential/services/test_dif_service.py`, replace `test_mark_flown_without_coke` and `test_mark_flown_with_coke_auto_stop` with:

```python
async def test_mark_flown_writes_only_flown_event(
    service: DifService,
    events_repo: AsyncMock,
    contacts: AsyncMock,
    conn: MagicMock,
) -> None:
    # Flight no longer auto-stops the coke (owner 2026-06-19): exactly ONE
    # append (FLOWN) + mark_in_program, never an ACTION_CANCELLED/stopped_coke.
    events_repo.append_on_conn.return_value = 300
    eid = await service.mark_flown(
        contact_id=1,
        telegram_id=999,
        flight_date=date(2026, 5, 20),
    )
    assert eid == 300
    assert events_repo.append_on_conn.call_count == 1
    flown_kw = events_repo.append_on_conn.call_args.kwargs
    assert flown_kw["event_type"] == EventType.FLOWN
    contacts.mark_in_program_on_conn.assert_called_once_with(conn, 1)
```

- [ ] **Step 2: Run the tests — verify they fail**

Run: `pytest tests/potential/services/test_dif_service.py -k mark_flown -q`
Expected: FAIL — `mark_flown()` still requires the removed `previous_coke_event_id` kwarg (TypeError) / old `test_mark_flown_with_coke_auto_stop` gone.

- [ ] **Step 3: Remove the coke auto-stop from `mark_flown`**

In `potential/services/dif_service.py`, change `mark_flown` to:

```python
    async def mark_flown(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        flight_date: date,
    ) -> int:
        payload: dict[str, Any] = {"date": flight_date.isoformat()}
        logger.info(
            "flown_txn_started",
            contact_id=contact_id,
            telegram_id=telegram_id,
        )
        try:
            async with self._pool.acquire() as conn, conn.transaction():
                eid = await self._events.append_on_conn(
                    conn,
                    contact_id=contact_id,
                    event_type=EventType.FLOWN,
                    payload=payload,
                    created_by=telegram_id,
                )
                await self._contacts.mark_in_program_on_conn(conn, contact_id)
        except (asyncpg.PostgresError, asyncpg.InterfaceError) as e:
            raise DifWriteError(
                f"flown txn failed: {e!s}",
            ) from e

        logger.info(
            "flown_txn_committed",
            contact_id=contact_id,
            telegram_id=telegram_id,
            event_id=eid,
        )
        return eid
```

(Removed: the `if previous_coke_event_id is not None:` ACTION_CANCELLED/stopped_coke append, the `previous_coke_event_id` param, and the `auto_stop_coke=` log field. `mark_dif_injected` above it is untouched.)

- [ ] **Step 4: Drop the param from the `FlownMarker` protocol**

In `potential/services/protocols.py`, the `FlownMarker.mark_flown` signature becomes:

```python
@runtime_checkable
class FlownMarker(Protocol):
    async def mark_flown(
        self,
        *,
        contact_id: int,
        telegram_id: int,
        flight_date: date,
    ) -> int: ...
```

- [ ] **Step 5: Drop the caller's `previous_coke` plumbing**

In `potential/features/potential_pipeline/handlers/track_d/fly_ok_picker.py`, `handle_fly_ok_save`: delete the lead `card = await card_fetcher.fetch_card(...)` + `previous_coke = card.coke.coke_event_id` (lines ~73-77, now unused — the success path re-fetches the list, the error path fetches `card_err` separately) and drop the kwarg:

```python
    try:
        await marker.mark_flown(
            contact_id=contact_id,
            telegram_id=telegram_id,
            flight_date=flight_date,
        )
    except DifWriteError:
```

(`card_fetcher` param stays — still used on the error path.)

- [ ] **Step 6: Fix the fly_ok_picker handler test**

In `tests/potential/features/potential_pipeline/handlers/track_d/test_fly_ok_picker.py`, update `test_fly_ok_save_calls_mark_flown`: drop the `card.coke.coke_event_id = 50` arrangement line and remove `previous_coke_event_id=50` from the `marker.mark_flown.assert_called_once_with(...)`:

```python
    marker.mark_flown.assert_called_once_with(
        contact_id=...,
        telegram_id=...,
        flight_date=...,
    )
```

(Match the existing kwargs already asserted on lines 60-62; only the `previous_coke_event_id=50` line is removed.)

- [ ] **Step 7: Run the affected tests — verify they pass**

Run: `pytest tests/potential/services/test_dif_service.py tests/potential/features/potential_pipeline/handlers/track_d/test_fly_ok_picker.py -q`
Expected: PASS.

- [ ] **Step 8: Run the full potential suite — catch any other flight call-site**

Run: `pytest tests/potential/ -q`
Expected: PASS. If a scenario/E2E test calls `mark_flown(..., previous_coke_event_id=...)`, drop that kwarg there too (only flight call-sites — never the finale `previous_coke_event_id`).

- [ ] **Step 9: Commit**

```bash
git add potential/services/dif_service.py potential/services/protocols.py \
  potential/features/potential_pipeline/handlers/track_d/fly_ok_picker.py \
  tests/potential/services/test_dif_service.py \
  tests/potential/features/potential_pipeline/handlers/track_d/test_fly_ok_picker.py
git commit -m "feat(potential): flight no longer auto-stops the КОК course

Owner 2026-06-19: only the DIF injection auto-stops the coke. Removes the
mark_flown coke auto-stop + the now-unused previous_coke_event_id plumbing.
mark_dif_injected and the 1st-doctor-rejection cascade are unchanged.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 2 (Part A2): Capture `closed_auto_trigger` in the coke fold

**Files:**
- Modify: `potential/models/track_state.py` (`CokeState`, ~42-57)
- Modify: `potential/services/track_state/period.py` (`compute_coke` STOPPED branch, ~221-249)
- Test: `tests/potential/services/track_state/test_compute_coke.py` (near `test_coke_stopped`, ~62)

**Interfaces:**
- Produces: `CokeState.closed_auto_trigger: str | None` — `"dif_injected"` for a DIF auto-stop, `None` for manual / 1st-doctor-rejection stops (whose payload has no `auto_trigger`). Read by Tasks 4 & 5.

- [ ] **Step 1: Write the failing fold tests**

In `tests/potential/services/track_state/test_compute_coke.py`, add (mirror the existing `test_coke_stopped` arrangement; the active coke event id is the `previous_event_id`):

```python
    def test_coke_stopped_dif_trigger_is_captured(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_CANCELLED,
                {
                    "reason_code": "stopped_coke",
                    "stop_date": "2026-05-10",
                    "previous_event_id": 1,
                    "auto_trigger": "dif_injected",
                },
                ev_id=2,
            ),
        ]
        result = compute_coke(events, now=_NOW)
        assert result.kind == CokeKind.STOPPED
        assert result.closed_auto_trigger == "dif_injected"

    def test_coke_stopped_manual_has_no_trigger(self) -> None:
        events = [
            _ev(
                EventType.ACTION_SCHEDULED,
                {"kind": "coke_course", "start_date": "2026-05-01"},
                ev_id=1,
            ),
            _ev(
                EventType.ACTION_CANCELLED,
                {
                    "reason_code": "stopped_coke",
                    "stop_date": "2026-05-10",
                    "previous_event_id": 1,
                    "full_ru": "Перестала",
                    "full_uz": "Toxtatdi",
                },
                ev_id=2,
            ),
        ]
        result = compute_coke(events, now=_NOW)
        assert result.kind == CokeKind.STOPPED
        assert result.closed_auto_trigger is None
```

(Match the `_ev(...)` helper signature already in the file — check whether it takes `ev_id=`; if the helper auto-assigns ids, drop the `ev_id=`/`previous_event_id` and rely on the existing `test_coke_stopped` shape.)

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/potential/services/track_state/test_compute_coke.py -k "trigger" -q`
Expected: FAIL — `AttributeError: 'CokeState' object has no attribute 'closed_auto_trigger'`.

- [ ] **Step 3: Add the field to `CokeState`**

In `potential/models/track_state.py`, inside `CokeState` (after `closed_reason_uz`):

```python
    closed_auto_trigger: str | None = None
```

- [ ] **Step 4: Capture it in the fold**

In `potential/services/track_state/period.py`, `compute_coke` STOPPED branch, add `closed_auto_trigger=p.get("auto_trigger")` to the `CokeState(kind=CokeKind.STOPPED, ...)` construction:

```python
                state = CokeState(
                    kind=CokeKind.STOPPED,
                    coke_start=coke_start,
                    closed_at=closed_at,
                    coke_total_days=total_days,
                    closed_reason_code=p.get("reason_code"),
                    closed_reason_ru=str(p.get("full_ru", "") or p.get("short_ru", "")),
                    closed_reason_uz=str(p.get("full_uz", "") or p.get("short_uz", "")),
                    extension_count=extension_count,
                    full_ru=full_ru,
                    full_uz=full_uz,
                    closed_event_id=ev.id,
                    closed_auto_trigger=p.get("auto_trigger"),
                )
```

- [ ] **Step 5: Run — verify pass**

Run: `pytest tests/potential/services/track_state/test_compute_coke.py -q`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add potential/models/track_state.py potential/services/track_state/period.py \
  tests/potential/services/track_state/test_compute_coke.py
git commit -m "feat(potential): capture coke stop auto_trigger in the fold

CokeState.closed_auto_trigger lets the renderer tell a DIF auto-stop
(dif_injected) from a manual / doctor-rejection stop, render-time, no backfill.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 3 (Part A3a): `CokeStopTemplates.auto_stop_reason` bilingual template

**Files:**
- Modify: `potential/features/potential_pipeline/templates/period_templates.py` (`CokeStopTemplates`, ~196)
- Test: `tests/potential/features/potential_pipeline/templates/` (add or extend a `period_templates` test)

**Interfaces:**
- Produces: `CokeStopTemplates.auto_stop_reason(trigger: str) -> str` — for `"dif_injected"` returns `_t(ru="Причина закрытия: был укол ДИФ", uz="Yopilish sababi: DIF ukoli qilindi")`; for any other trigger returns `""`. Used by Tasks 4 & 5.

- [ ] **Step 1: Write the failing template test**

Create/extend `tests/potential/features/potential_pipeline/templates/test_period_templates_auto_stop.py`:

```python
from libs.i18n import _lang_var
from potential.features.potential_pipeline.templates.period_templates import (
    CokeStopTemplates,
)


def test_auto_stop_reason_dif_ru() -> None:
    _lang_var.set("ru")
    assert CokeStopTemplates.auto_stop_reason("dif_injected") == (
        "Причина закрытия: был укол ДИФ"
    )


def test_auto_stop_reason_dif_uz() -> None:
    _lang_var.set("uz")
    assert CokeStopTemplates.auto_stop_reason("dif_injected") == (
        "Yopilish sababi: DIF ukoli qilindi"
    )


def test_auto_stop_reason_unknown_trigger_is_empty() -> None:
    _lang_var.set("ru")
    assert CokeStopTemplates.auto_stop_reason("flown") == ""
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/potential/features/potential_pipeline/templates/test_period_templates_auto_stop.py -q`
Expected: FAIL — `AttributeError: ... has no attribute 'auto_stop_reason'`.

- [ ] **Step 3: Add the template method**

In `potential/features/potential_pipeline/templates/period_templates.py`, add to `CokeStopTemplates`:

```python
    @staticmethod
    def auto_stop_reason(trigger: str) -> str:
        # Render-time reason for a coke course auto-stopped by a DIF injection.
        # Old DIF-stop events carry no payload reason, so it is synthesized here.
        if trigger == "dif_injected":
            return _t(
                ru="Причина закрытия: был укол ДИФ",
                uz="Yopilish sababi: DIF ukoli qilindi",
            )
        return ""
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/potential/features/potential_pipeline/templates/test_period_templates_auto_stop.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/templates/period_templates.py \
  tests/potential/features/potential_pipeline/templates/test_period_templates_auto_stop.py
git commit -m "feat(potential): add CokeStopTemplates.auto_stop_reason (RU/UZ)

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 4 (Part A3b): Card render — DIF-stopped coke shows 🟢 + reason

**Files:**
- Modify: `potential/features/potential_pipeline/render/track_a_line.py` (`build_coke_lines` STOPPED branch, ~89-102)
- Test: `tests/potential/features/potential_pipeline/render/test_track_a_card_line.py` (TestBuildCokeLines)

**Interfaces:**
- Consumes: `CokeState.closed_auto_trigger` (Task 2), `CokeStopTemplates.auto_stop_reason` (Task 3).

- [ ] **Step 1: Write the failing render tests**

In `tests/potential/features/potential_pipeline/render/test_track_a_card_line.py`, add to the coke-lines test class (mirror existing `CokeState(kind=CokeKind.STOPPED, ...)` arrangements in the file for `closed_at`/`coke_total_days`):

```python
    def test_stopped_by_dif_renders_green_with_reason(self) -> None:
        coke = CokeState(
            kind=CokeKind.STOPPED,
            coke_start=date(2026, 5, 1),
            closed_at=date(2026, 5, 10),
            coke_total_days=10,
            closed_auto_trigger="dif_injected",
        )
        lines = build_coke_lines(coke, TODAY)
        assert lines[0].text.startswith("🟢 💊")
        assert lines[0].full_ru == "Причина закрытия: был укол ДИФ"

    def test_stopped_manually_renders_red_with_own_text(self) -> None:
        coke = CokeState(
            kind=CokeKind.STOPPED,
            coke_start=date(2026, 5, 1),
            closed_at=date(2026, 5, 10),
            coke_total_days=10,
            closed_auto_trigger=None,
            full_ru="Перестала пить",
            full_uz="Toxtatdi",
        )
        lines = build_coke_lines(coke, TODAY)
        assert lines[0].text.startswith("❌ 💊")
        assert lines[0].full_ru == "Перестала пить"
```

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/potential/features/potential_pipeline/render/test_track_a_card_line.py -k stopped -q`
Expected: FAIL — current STOPPED branch always emits `❌`.

- [ ] **Step 3: Branch the STOPPED render**

In `potential/features/potential_pipeline/render/track_a_line.py`, add the import near the top:

```python
from potential.features.potential_pipeline.templates.period_templates import (
    CokeStopTemplates,
)
```

Replace the `if coke.kind == CokeKind.STOPPED:` block in `build_coke_lines` with:

```python
    if coke.kind == CokeKind.STOPPED:
        if coke.closed_at is None:
            return []
        total = COKE_COURSE_DAYS * (1 + coke.extension_count)
        counter_str = f" {coke.coke_total_days}/{total}"
        day_str = format_day_month_short(coke.closed_at, today=today)
        if coke.closed_auto_trigger == "dif_injected":
            # DIF auto-stop: green + synthesized reason. _t resolves to the
            # manager's current language; the same string goes into both slots
            # so the lang-picking accordion returns it regardless.
            reason = CokeStopTemplates.auto_stop_reason("dif_injected")
            return [
                TrackLine(
                    sort_date=coke.closed_at,
                    text=f"🟢 {ActionIcon.COKE.value} {day_str}{counter_str}",
                    full_ru=reason,
                    full_uz=reason,
                )
            ]
        return [
            TrackLine(
                sort_date=coke.closed_at,
                text=f"❌ {ActionIcon.COKE.value} {day_str}{counter_str}",
                full_ru=coke.full_ru,
                full_uz=coke.full_uz,
            )
        ]
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/potential/features/potential_pipeline/render/test_track_a_card_line.py -q`
Expected: PASS (new tests + existing manual-stop tests still green).

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/render/track_a_line.py \
  tests/potential/features/potential_pipeline/render/test_track_a_card_line.py
git commit -m "feat(potential): card renders DIF-stopped КОК green with reason

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 5 (Part A3c): Idle/list render — DIF-stopped coke is a success line

**Files:**
- Modify: `potential/features/potential_pipeline/render/idle_line.py` (coke-STOPPED candidate, ~60-70)
- Test: `tests/potential/features/potential_pipeline/render/test_idle_line.py`

**Interfaces:**
- Consumes: `CokeState.closed_auto_trigger`, `CokeStopTemplates.auto_stop_reason`.
- Note: idle "success" status icon is `✅` (existing convention — coke FINISHED already shows `✅` in idle vs `🟢` on the card). A DIF-stopped coke follows the SAME convention: idle `✅`, card `🟢`. This is the design §3.2 "glyph parity" point — parity here means "both read success", not identical glyphs.

- [ ] **Step 1: Write the failing idle tests**

In `tests/potential/features/potential_pipeline/render/test_idle_line.py`, add (build a `CandidateRow` the same way the file's existing coke-STOPPED idle test does — reuse its row factory/helper):

```python
    def test_idle_dif_stopped_coke_is_success(self) -> None:
        row = _row_with_coke(
            CokeState(
                kind=CokeKind.STOPPED,
                coke_start=date(2026, 5, 1),
                closed_at=date(2026, 5, 10),
                coke_total_days=10,
                closed_event_id=2,
                closed_auto_trigger="dif_injected",
            )
        )
        line, full = build_idle_line(row, TODAY)
        assert line.startswith("💤 ✅ 💊")
        assert "Причина закрытия: был укол ДИФ" in full

    def test_idle_manual_stopped_coke_is_negative(self) -> None:
        row = _row_with_coke(
            CokeState(
                kind=CokeKind.STOPPED,
                coke_start=date(2026, 5, 1),
                closed_at=date(2026, 5, 10),
                coke_total_days=10,
                closed_event_id=2,
                closed_auto_trigger=None,
                full_ru="Перестала",
                full_uz="Toxtatdi",
            )
        )
        line, _ = build_idle_line(row, TODAY)
        assert line.startswith("💤 ❌ 💊")
```

(Use the file's existing helper for building a `CandidateRow` with a given coke state — match its name; if none exists, construct `CandidateRow` directly the way the nearest existing idle-coke test does.)

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/potential/features/potential_pipeline/render/test_idle_line.py -k "dif_stopped or manual_stopped" -q`
Expected: FAIL — STOPPED coke currently always classifies `CLOSED_NEGATIVE` (→ `❌`).

- [ ] **Step 3: Branch the coke-STOPPED candidate**

In `potential/features/potential_pipeline/render/idle_line.py`, add the import:

```python
from potential.features.potential_pipeline.templates.period_templates import (
    CokeStopTemplates,
)
```

Replace the `elif ck.kind == CokeKind.STOPPED and ck.closed_at is not None:` block with:

```python
    elif ck.kind == CokeKind.STOPPED and ck.closed_at is not None:
        if ck.closed_auto_trigger == "dif_injected":
            reason = CokeStopTemplates.auto_stop_reason("dif_injected")
            candidates.append(
                _IdleCandidate(
                    ck.closed_at,
                    ck.closed_event_id,
                    TrackStateKind.CLOSED_SUCCESS,
                    ActionIcon.COKE.value,
                    reason,
                    reason,
                )
            )
        else:
            candidates.append(
                _IdleCandidate(
                    ck.closed_at,
                    ck.closed_event_id,
                    TrackStateKind.CLOSED_NEGATIVE,
                    ActionIcon.COKE.value,
                    ck.closed_reason_ru or ck.full_ru,
                    ck.closed_reason_uz or ck.full_uz,
                )
            )
```

- [ ] **Step 4: Run — verify pass**

Run: `pytest tests/potential/features/potential_pipeline/render/test_idle_line.py -q`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/render/idle_line.py \
  tests/potential/features/potential_pipeline/render/test_idle_line.py
git commit -m "feat(potential): idle/list line shows DIF-stopped КОК as success+reason

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 6 (Part B): List active-stage expandable renders Markdown bold

**Files:**
- Modify: `potential/features/potential_pipeline/templates/list.py` (~line 147; add import)
- Test: `tests/potential/features/potential_pipeline/render/test_list_row_s47.py`

**Interfaces:**
- Consumes: `libs.telegram.markdown_html.md_to_telegram_html(text) -> str` — escapes HTML AND converts the `**bold**`/`*italic*`/`` `code` `` subset; same helper the card + idle accordion already use.

- [ ] **Step 1: Write the failing test (and keep the escape guarantee)**

In `tests/potential/features/potential_pipeline/render/test_list_row_s47.py`, add:

```python
def test_expandable_renders_markdown_bold() -> None:
    view = CandidateListView(
        main_line="🧪 22 мая",
        is_overdue=False,
        expandables=[ListExpandable(icon="", full_ru="**жирный**", full_uz="")],
    )
    result = ListTemplates.row(index=8, name="X", view=view)
    assert "<b>жирный</b>" in result
    assert "**жирный**" not in result
```

(`test_expandable_html_escapes_user_text` stays green — `md_to_telegram_html` escapes too: `text <b>bold</b>` → `text &lt;b&gt;bold&lt;/b&gt;`.)

- [ ] **Step 2: Run — verify fail**

Run: `pytest tests/potential/features/potential_pipeline/render/test_list_row_s47.py -k markdown -q`
Expected: FAIL — current `_html.escape` leaves the literal `**жирный**`.

- [ ] **Step 3: Swap escape → Markdown-aware converter (active-stage expandable ONLY)**

In `potential/features/potential_pipeline/templates/list.py`, add the import near the top:

```python
from libs.telegram.markdown_html import md_to_telegram_html
```

At line ~147, change ONLY the expandable body (leave the name escape at line 122 as `_html.escape`):

```python
                if raw:
                    icon_prefix = f"{exp.icon} " if exp.icon else ""
                    converted = md_to_telegram_html(raw)
                    parts.append(
                        f"<blockquote expandable>{icon_prefix}{converted}"
                        "</blockquote>"
                    )
```

- [ ] **Step 4: Run — verify pass (incl. the escape test)**

Run: `pytest tests/potential/features/potential_pipeline/render/test_list_row_s47.py -q`
Expected: PASS (markdown test + escape test + UZ branch test).

- [ ] **Step 5: Commit**

```bash
git add potential/features/potential_pipeline/templates/list.py \
  tests/potential/features/potential_pipeline/render/test_list_row_s47.py
git commit -m "fix(potential): list active-stage expandable renders **bold** like the card

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 7 (Part C): Verify the already-coded analyses-reschedule fix (NO code change)

**Files:**
- Already modified (unstaged): `potential/services/track_state/compute_analyses.py` (`ACTION_EXTENDED` → `appointment_event_id=ev.id`)
- Already added (unstaged): `tests/potential/services/track_state/test_compute_analyses.py` (`test_reschedule_keeps_appointment_event_id_live`)

This task only verifies + commits the pre-existing working-tree change so it rides through post-work and ships in this deploy. Do NOT re-implement.

- [ ] **Step 1: Confirm the working-tree diff is exactly the Part C fix**

Run: `git diff -- potential/services/track_state/compute_analyses.py tests/potential/services/track_state/test_compute_analyses.py`
Expected: the `ACTION_EXTENDED` branch sets `appointment_event_id=ev.id`; the test `test_reschedule_keeps_appointment_event_id_live` is present.

- [ ] **Step 2: Run the analyses fold tests**

Run: `pytest tests/potential/services/track_state/test_compute_analyses.py -q`
Expected: PASS (incl. `test_reschedule_keeps_appointment_event_id_live`).

- [ ] **Step 3: Commit Part C distinctly (clear, separate from Part A coke logic)**

```bash
git add potential/services/track_state/compute_analyses.py \
  tests/potential/services/track_state/test_compute_analyses.py
git commit -m "fix(potential): keep analyses appointment anchor across reschedule

Prod bug (Aynura, 2026-06-19): after a 📅 reschedule the analyses stage stayed
ACTIVE but dropped appointment_event_id → 🟢/❌/📅 buttons silently no-op.
ACTION_EXTENDED now advances the anchor to the newest event (same convention
as the doctor folds). Bundled with the coke-stop phase to ship in one deploy.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

### Task 8 (FINAL): Spec sync — refresh the manager + system spec pairs

Per `.claude/rules/development-plan.md`, the FINAL Execute task refreshes the spec PAIRs to match shipped code 100%. Re-review "what did we miss?" first. **Correct the design's donor-verdict error** — there is NO donor-verdict coke-stop; do not add that claim anywhere.

**Files:**
- Manager: `docs/potential/track-a.md`, `docs/potential/track-d.md`, `docs/potential/list.md`
- System: `docs/potential/system/track-a.md`, `docs/potential/system/track-d.md`, `docs/potential/system/list.md`, `docs/potential/system/events-catalog.md`, `docs/potential/system/logging-events.md`
- `docs/potential/track-b.md` + `system/track-b.md`: verify they make NO coke-stop claim (the 1st-doctor-rejection cascade is unchanged and out of this phase's scope; if a stale "donor verdict stops the coke" sentence exists, that is a pre-existing error — fix to reflect that only DIF/manual/doctor-rejection stop the coke, but do NOT invent the design's false donor-verdict statement).

- [ ] **Step 1: Build the RU/UZ strings delta from code**

Run: `grep -n "auto_stop_reason" potential/features/potential_pipeline/templates/period_templates.py`
Take the new pair VERBATIM into `track-a.md`'s `## All strings (RU / UZ)` table:
`Coke auto-stop reason | Причина закрытия: был укол ДИФ | Yopilish sababi: DIF ukoli qilindi`

- [ ] **Step 2: Update `track-a.md` (manager)**

Coke-stop section: a КОК stopped **by a DIF injection** shows **🟢** with an expandable «Coke auto-stop reason» (referenced by emoji + English meaning, string sourced from the table). A КОК stopped **manually** shows **❌** with the trainee's own reason. English prose only; STRICT-RULE banner intact.

- [ ] **Step 3: Update `track-d.md` (manager)**

DIF: injecting ДИФ stops the running КОК — now shown **🟢** with the reason. Flight: **no longer stops the КОК** (it keeps running until a DIF injection, a manual stop, or natural finish).

- [ ] **Step 4: Update `list.md` (manager)**

The КОК-stopped line mirrors the card: **🟢** for a DIF stop, **❌** for a manual stop; the expandable reason now renders **bold** like the card (Part B).

- [ ] **Step 5: Update the system twins**

- `system/track-a.md` — `CokeState.closed_auto_trigger`; render rule (🟢 iff `closed_auto_trigger == "dif_injected"`, else ❌); reason synthesized render-time via `CokeStopTemplates.auto_stop_reason`; idle line uses `✅` (success convention) vs card `🟢`.
- `system/track-d.md` — `mark_flown` no longer writes `stopped_coke` and no longer takes `previous_coke_event_id`; `mark_dif_injected` unchanged.
- `system/list.md` — active-stage expandable uses `md_to_telegram_html` (Markdown-aware), parity with card/idle.
- `system/events-catalog.md` + `system/logging-events.md` — `stopped_coke` emitters are now: `mark_dif_injected` (auto, `auto_trigger="dif_injected"`) + manual `period_service.stop_coke` + `global_stop_on_doctor_rejection` (1st-doctor reject cascade). **REMOVED:** `mark_flown`. Note `mark_flown`'s log no longer carries `auto_stop_coke`.

- [ ] **Step 6: Run the docs drift-lock + full potential suite**

Run: `pytest tests/libs/docs/ tests/potential/ -q`
Expected: PASS (no Cyrillic outside RU/UZ tables; STRICT-RULE banner present; no duplicated body-string inside "All strings").

- [ ] **Step 7: Commit**

```bash
git add docs/potential/
git commit -m "docs(potential): spec sync — DIF-stopped КОК green+reason, flight no-stop, list bold

Corrects the design's donor-verdict mislabel: there is no donor-verdict coke
auto-stop; the 1st-doctor-rejection cascade is unchanged. stopped_coke emitters
= DIF (auto) + manual + doctor-rejection; flight removed.

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Self-Review

**Spec coverage (design §§ + corrections):**
- §A1 remove flight auto-stop → Task 1. §A1 drop `previous_coke_event_id` plumbing → Task 1 (service + protocol + handler + tests).
- §A2 "donor verdict" removal → **CORRECTED to no-op** (no such stop exists; 1st-doctor-rejection cascade untouched per owner). Captured in Global Constraints + Task 8 spec correction.
- §A3 fold field → Task 2; reason template → Task 3; card render → Task 4; idle/list render → Task 5.
- §B list bold → Task 6.
- §C reschedule fix verify → Task 7.
- §4 logging (no silent path, emitter list) → Task 1 (keeps txn logs) + Task 8 (events-catalog/logging-events).
- §9 spec pair → Task 8 (with track-b correction).
- Edge cases §6: old empty-payload DIF events render 🟢 (render-time key) — covered by Task 4/5 `dif_injected` tests; historical flight/manual/rejection stops stay ❌ — covered by the manual-stop tests; coke surviving flight — covered by Task 1 (no stop written).

**Placeholder scan:** none — every code step shows the literal code; every run step shows command + expected result.

**Type consistency:** `closed_auto_trigger: str | None` defined in Task 2, read as `coke.closed_auto_trigger == "dif_injected"` in Tasks 4 & 5. `auto_stop_reason(trigger: str) -> str` defined in Task 3, called with `"dif_injected"` in Tasks 4 & 5. `mark_flown(*, contact_id, telegram_id, flight_date) -> int` consistent across service (Task 1 step 3), protocol (step 4), caller (step 5), tests (steps 1, 6).

**Post-work (separate clean session after `/clear`):** `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`, then deploy gate on owner's order.
