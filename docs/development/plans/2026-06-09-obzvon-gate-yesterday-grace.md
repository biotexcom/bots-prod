# Obzvon list — yesterday-grace + re-render fix + APScheduler + icon/number cleanup — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task in MAIN CONTEXT (subagents FORBIDDEN per `.claude/rules/development-plan.md`). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Stop обзвон from reding the manager on the same day a girl becomes a problem (grace until next Tashkent midnight), repaint the lock colour the instant it flips, move the nightly recheck to APScheduler, and clean up the обзвон-list icons (persistent ad badge, numbered base contacts, one `📣`/`💬` channel-icon convention with custom-emoji removed).

**Architecture:** Seven independent TDD task groups (A grace · B re-render · C scheduler · D render numbers+badge · E phone-marker DRY+delete custom-emoji · F toast · G spec sync). Each lands the suite green on its own. Pure verdict logic stays in `potential/services/track_state/`; the re-render mechanism and scheduler engine are extracted so the nightly sweep and the on-entry recompute share one code path; the icon convention gets a single source of truth in `libs/common/channel_icons.py`.

**Tech Stack:** Python 3.13, aiogram 3.x (colored buttons `style` + plain-unicode text), Dishka DI, asyncpg, redis-py + fakeredis, APScheduler 3.x (`AsyncIOScheduler`, in-process memory jobstore), structlog, pytest-asyncio + MockTelegramBot E2E, freezegun for the clock.

---

## Read before executing — MANDATORY skill audit trail

Skills were read IN MAIN CONTEXT with the Read tool (subagents forbidden — they summarize). Numbering follows `.claude/rules/development-plan.md` § "Skill checklist".

**READ (relevant — why):**
- **6. async-python-patterns** — Part B keeps the strong-ref-set + `add_done_callback` fire-and-forget contract; Part C wires an `AsyncIOScheduler` lifecycle into the FastAPI lifespan and fixes an ordering race (fire recompute AFTER the entry render). Confirms: never bare `create_task`, always re-raise `CancelledError`, eager-task factory already set.
- **4. python-layered-architecture** — Part C splits the scheduler into a project-agnostic **engine** (`libs/scheduler/`, imports NO feature project) + a **composition-root registry** (`scheduled_jobs.py` beside `main.py`, allowed to import any project). Confirms dependency direction `projects → libs` and Protocol-at-consumer.
- **12. telegram-features** — Parts D/E/F: `style` + `icon_custom_emoji_id` are orthogonal additions to a button's action; dropping the custom emoji and using plain button `text` is supported; phone markers stay clickable `<a href>` (custom `<tg-emoji>` cannot nest in a link). `deleteMessages` cap 100 (unchanged in `/start`).
- **14. structured-logging** — Part A adds `entered_state_on` to `obzvon_lock_recomputed`; Part C replaces the loop-error log with the engine's `EVENT_JOB_ERROR` listener (`scheduled_job_failed`). `capture_logs()` for asserting both; snake_case event names are analytics keys (registry update in Task G).
- **7. error-handling-patterns** — `recompute` keeps its NARROW fail-open `except (ConnectionError, TimeoutError, OSError)`; the scheduler listener logs-OR-raises once; `from e` chaining; no bare `except`.
- **11. redis-patterns** — `recompute_and_rerender` reads the cached flag (`is_obzvon_locked`, O(1)) before recompute; tests use `FakeRedis(decode_responses=True)`; `RedisObzvonLock` `"1"/"0"` serialization unchanged.
- **13. python-testing-strategies** — AAA, one concept per test, `AsyncMock(spec=...)`, factory fixtures, `frozen_now`/freezegun for the clock, E2E via the `e2e_bot` fixture (MockTelegramBot driving real `create_dp`).
- **15. test-quality** — Part A mutation target is the `entered_state_on < today` boundary (`<` vs `<=`); parametrised grace cases kill it.

**SKIPPED (proof):**
- **1. python-design-patterns** — no new class hierarchy/God class/Strategy; the only new type is a plain `@dataclass(frozen=True, slots=True) ScheduledJob` plus free factory functions.
- **2. python-performance** — the sole added cost is one `max()` over an already-loaded events list + one tz-conversion per roster girl, inside the BACKGROUND fold (off the ≤500ms UI path); no data-structure or hot-loop change.
- **3. postgres-patterns** — no SQL and no migration (design §9 "No DB migration"); reuses `candidate_events.created_at`.
- **5. python-idioms** — modern syntax already in place; only `enumerate`/guard-clause edits, no anti-pattern introduced.
- **8. fastapi-patterns** — no new route/schema/`DishkaRoute`; only lifespan wiring, governed by `.claude/rules/main.md`, not endpoint patterns.
- **9. docker-patterns** — `apscheduler` is an in-process pyproject dependency; no Dockerfile/compose/volume change (log rotation already mandated, untouched).
- **10. docker-networking-images** — no networking, image, or healthcheck change.

Also read: the design (`docs/plans/2026-06-09-obzvon-gate-yesterday-grace-design.md`), `.claude/rules/{timezone,logging,error-handling,middleware,handlers,templates,main}.md`, and the touched source listed in the File Map.

---

## Deviations from the design (found while grounding the plan in code — FIX in this plan)

1. **Custom emoji has THREE production call sites, not two.** The design (§7) says `libs/telegram/custom_emoji.py` is used in "exactly TWO places". Grep proves a third: `ad_telegram/channel.py` sets `Channel(icon_emoji_id=TELEGRAM_EMOJI_ID)`. The `Channel.icon_emoji_id` field is stored but NOT rendered anywhere yet (W2 not shipped — grep: only `TELEGRAM_CHANNEL` passed to the intake service, never to a renderer). Task E therefore also retires this field (rename `Channel.icon_emoji_id` → `Channel.icon`, holding the plain `TELEGRAM_ICON`) before deleting `custom_emoji.py`. Without this the delete won't compile. W2 cross-impact: when it ships a WhatsApp-ad badge it uses `WHATSAPP_ICON` — consistent with the new convention.
2. **`formatting.py` and `phone_block.py` are NOT byte-identical renderers.** The design (§7) calls `potential/.../formatting.py::_format_phone_row` a duplicate of `phone_block._markers`. They share the CONCEPT (star/telegram/whatsapp marks) but differ in: marker ORDER (`formatting` = star→tg→wa; `phone_block` = star→wa→tg), CLICKABILITY (`formatting` uses non-clickable `<tg-emoji>`; `phone_block` uses clickable `<a href>`), and line format. Reusing `phone_block`'s marker renderer therefore makes the main-card phone marks **clickable** and **reorders** them to star→wa→tg — an intended unification, documented in Task G's spec sync. Task E exposes `format_phone_markers(phone, *, show_star)` so `formatting` keeps its conditional star (`has_uz_phone`).
3. **`recompute_and_rerender` re-renders only on flip — the nightly sweep adopts this too.** The design says "byte-identical sweep" (§11) AND "rerender ONLY if new != previous" (§5). These conflict for the sweep, which today re-renders unconditionally. Resolution (design §5 intent wins): ONE shared `recompute_and_rerender` (flip-only) used by both the sweep and the entries; `run_lock_sweep`'s body delegates to it; the two affected sweep tests are updated to the flip-only contract (previous≠new ⇒ render). The `obzvon_list_rerender_target` guard and its 4 tests stay green. Flip-only is correct for the sweep (re-editing an unchanged message would only risk "message is not modified").
4. **`main._seconds_until_tashkent_midnight` is DELETED in Part C** — its two unit tests in `tests/call_bot/test_lock_sweep.py` (`test_seconds_until_tashkent_midnight*`) are removed with it.

---

## File Map

| File | Create/Modify | Part | Responsibility |
|---|---|---|---|
| `potential/services/track_state/gate_verdict.py` | Modify | A | `compute_gate_verdict` gains `entered_state_on: date`; grace in NEW/IDLE branches; `overdue` untouched |
| `potential/services/obzvon_gate_service.py` | Modify | A | `_verdict_for` returns `(verdict, entered_state_on)` from `max(created_at)`→Tashkent; `_compute`/`recompute` log `entered_state_on` of the locking girl |
| `tests/potential/services/track_state/test_gate_verdict.py` | Modify | A | 3-arg signature + grace parametrisation + `<` boundary |
| `tests/potential/services/test_obzvon_gate_service.py` | Modify | A | patched-lambda gains the 3rd arg; add latest-event-date fakeredis cases |
| `call_bot/services/lock_sweep.py` | Modify | B | NEW `recompute_and_rerender(...)` (flip-only) + `make_obzvon_rerender(...)` factory; `run_lock_sweep` delegates to it |
| `call_bot/features/trainee/gate_recompute.py` | Modify | B | `fire_and_forget_recompute(gate, tid, rerender=None)` |
| `call_bot/services/tab_render_coordinator.py` | Modify | B | add `bot`; fire recompute-and-rerender AFTER the obzvon render (not before `_fetch_batch`) |
| `call_bot/providers/tab_render_coordinator.py` | Modify | B | inject `Bot` into the coordinator |
| `call_bot/features/trainee/handlers/start.py` | Modify | B | 3 fire sites build + pass the rerender closure |
| `call_bot/features/trainee/handlers/batch.py` | Modify | B | `handle_on_back` builds + passes the rerender closure |
| `call_bot/services/disposition_service.py`, `call_bot/services/contact_form_service.py` | **UNCHANGED** | B | pipeline-entry recompute keeps `rerender=None` |
| `tests/call_bot/test_lock_sweep.py` | Modify | B,C | flip-only sweep contract; delete the 2 `_seconds_until` tests |
| `tests/call_bot/features/trainee/test_gate_recompute.py` | Modify | B | re-render-on-flip + ordering tests |
| `pyproject.toml` | Modify | C | add `apscheduler>=3.10,<4.0` |
| `libs/scheduler/__init__.py`, `libs/scheduler/scheduler.py` | Create | C | engine: `ScheduledJob`, `create_scheduler()`, `register()`, `EVENT_JOB_ERROR` listener (no project imports) |
| `scheduled_jobs.py` (repo root) | Create | C | `all_jobs(app)` + `_run_lock_sweep_once(app)` moved from `main.py` |
| `main.py` | Modify | C | lifespan: start/shutdown scheduler after `dp.emit_startup()`; delete hand-rolled midnight loop + helpers |
| `tests/libs/scheduler/test_scheduler.py` | Create | C | engine unit tests |
| `tests/test_scheduled_jobs.py` | Create | C | drift-lock: obzvon-lock-sweep at 00:01 Asia/Tashkent |
| `libs/common/channel_icons.py` | Create | D/E | `TELEGRAM_ICON="📣"`, `WHATSAPP_ICON="💬"` (single source of truth) |
| `call_bot/features/trainee/render_batch.py` | Modify | D | drop `not is_processed`; base→`str(i+1)`; ad badge→`TELEGRAM_ICON` plain text |
| `tests/call_bot/features/trainee/test_render_batch_icon_and_button.py` | Modify | D | numbers + persistent plain-`📣` badge |
| `tests/call_bot/features/trainee/test_badge_keyboard.py` | Modify | D | badge persists after итог; base shows number |
| `tests/call_bot/features/trainee/test_render_batch_locked.py` | Modify | D | plain badge under lock |
| `tests/call_bot/scenarios/test_ad_priority_badge_e2e.py` | Modify | D | badge persists across `/start` until rebuild |
| `libs/templates/phone_block.py` | Modify | E | `_markers` `📱`→`TELEGRAM_ICON`, `💬`→`WHATSAPP_ICON`; expose `format_phone_markers(phone, *, show_star)` |
| `potential/features/potential_pipeline/render/formatting.py` | Modify | E | reuse `format_phone_markers`; drop the custom-emoji block |
| `libs/ad_intake/channel.py` | Modify | E | `Channel.icon_emoji_id` → `Channel.icon` (plain icon) |
| `ad_telegram/channel.py` | Modify | E | `icon=TELEGRAM_ICON` |
| `libs/telegram/custom_emoji.py` | **DELETE** | E | unused after all 3 call sites switch |
| `tests/libs/telegram/test_custom_emoji.py` | **DELETE** | E | module gone |
| `tests/potential/features/potential_pipeline/render/test_custom_emoji_markers.py` | Modify | E | assert plain clickable `📣`/`💬` |
| `tests/libs/templates/test_phone_block.py`, `test_phone_block_both_cards.py` | Modify | E | `📣` Telegram marker |
| `tests/libs/ad_intake/test_channel.py` + 5 ad-intake tests | Modify | E | `icon=` kwarg |
| `tests/libs/test_channel_icons_drift.py` | Create | E | drift-lock: no custom-emoji symbols; no raw `📱` in marker/badge paths |
| `call_bot/features/trainee/templates/batch_list.py` | Modify | F | `obzvon_locked()` reword (`🔒`→`⚠️`) |
| `tests/call_bot/features/trainee/templates/...` (obzvon_locked UZ-branch test) | Modify | F | new toast strings |
| `docs/call/*`, `docs/potential/*`, `docs/**/system/*`, logging-events registry | Modify | G | spec sync (FINAL task) |

---

## Task A — Grace verdict (Part A)

A girl whose latest event is **today** (Tashkent) no longer locks обзвон as `fresh`/`idle`; she is `clean` until the next Tashkent midnight. `overdue` is byte-for-byte unchanged.

**Files:**
- Modify: `potential/services/track_state/gate_verdict.py`
- Modify: `potential/services/obzvon_gate_service.py`
- Test: `tests/potential/services/track_state/test_gate_verdict.py`
- Test: `tests/potential/services/test_obzvon_gate_service.py`

- [ ] **Step 1 — Write the failing verdict tests (grace + `<` boundary).** Open `tests/potential/services/track_state/test_gate_verdict.py`. The existing calls pass two args; update EVERY `compute_gate_verdict(row, TODAY)` to add `entered_state_on`, and add the grace cases. Replace the fresh/idle assertions with:

```python
from datetime import date, timedelta

TODAY = date(2026, 6, 9)
YESTERDAY = TODAY - timedelta(days=1)

def test_fresh_entered_yesterday_is_fresh() -> None:
    assert compute_gate_verdict(make_fresh_cycle_row(), TODAY, YESTERDAY) == "fresh"

def test_fresh_entered_today_is_clean_grace() -> None:
    assert compute_gate_verdict(make_fresh_cycle_row(), TODAY, TODAY) == "clean"

def test_idle_entered_yesterday_is_idle() -> None:
    assert compute_gate_verdict(make_idle_row(), TODAY, YESTERDAY) == "idle"

def test_idle_entered_today_is_clean_grace() -> None:
    assert compute_gate_verdict(make_idle_row(), TODAY, TODAY) == "clean"
```

Keep the two `overdue` tests but add the new arg (it is ignored on the overdue path); pass `entered_state_on=TODAY`:

```python
def test_overdue_due_yesterday_is_overdue_unaffected_by_grace() -> None:
    row = make_overdue_row()  # an active track due strictly before today
    assert compute_gate_verdict(row, TODAY, TODAY) == "overdue"  # grace must NOT save overdue

def test_active_due_today_is_clean() -> None:
    row = make_due_today_row()
    assert compute_gate_verdict(row, TODAY, YESTERDAY) == "clean"
```

(Reuse the existing `make_*` row helpers in that file; if a `make_due_today_row`/`make_overdue_row` helper is missing, build it from the existing fixtures already used at lines ~22-51.)

- [ ] **Step 2 — Run, expect fail (wrong arg count).**

Run: `pytest tests/potential/services/track_state/test_gate_verdict.py -q`
Expected: FAIL — `TypeError: compute_gate_verdict() takes 2 positional arguments but 3 were given`.

- [ ] **Step 3 — Add the grace to `compute_gate_verdict`.** In `potential/services/track_state/gate_verdict.py`:

```python
def compute_gate_verdict(
    row: CandidateRow, today: date, entered_state_on: date
) -> GateVerdict:
    """fresh / idle / overdue / clean for one roster contact.

    Grace (owner rule): a girl who entered the fresh/idle state TODAY (Tashkent)
    does NOT lock обзвон — она red only from the next Tashkent day. `overdue` is
    date-driven by the track due-date and is unaffected (a track due strictly
    before today is already "yesterday or earlier").
    """
    group = row.priority_group
    if group == PriorityGroup.NEW:
        return "fresh" if entered_state_on < today else "clean"
    if group == PriorityGroup.IDLE:
        return "idle" if entered_state_on < today else "clean"
    if min_open_action_days(row, today) < 0:
        return "overdue"
    return "clean"
```

- [ ] **Step 4 — Run, expect pass.**

Run: `pytest tests/potential/services/track_state/test_gate_verdict.py -q`
Expected: PASS (all grace + overdue cases).

- [ ] **Step 5 — Write the failing service test (latest-event date drives the grace).** In `tests/potential/services/test_obzvon_gate_service.py`: (a) fix the patched lambda to the 3-arg signature; (b) add fakeredis cases where the events (not a stub verdict) decide. First update the fixture line:

```python
monkeypatch.setattr(
    "potential.services.obzvon_gate_service.compute_gate_verdict",
    lambda row, today, entered_state_on: verdicts[row.id],
)
```

Then add a second, un-patched fixture + tests that exercise the real `_verdict_for` date path. Append:

```python
from datetime import date
from libs.common.timezone import TASHKENT
from potential.models.candidate_event import CandidateEvent

def _fresh_event(cid: int, *, day: date) -> CandidateEvent:
    # ADDED_TO_PIPELINE on `day` 12:00 Tashkent → latest-event date == day.
    return CandidateEvent(
        id=cid * 10, contact_id=cid, event_type="ADDED_TO_PIPELINE",
        payload={}, created_at=datetime(day.year, day.month, day.day, 12,
                                        tzinfo=TASHKENT), created_by=1,
    )

async def test_latest_event_today_does_not_lock(monkeypatch) -> None:
    # A NEW-group girl whose only event is dated TODAY → grace → clean → unlocked.
    today = date(2026, 6, 9)
    monkeypatch.setattr("potential.services.obzvon_gate_service.business_today",
                        lambda: today)
    reader = AsyncMock(); reader.get_page.return_value = [_contact(1)]
    events = AsyncMock()
    events.get_batch_for_contacts.return_value = {1: [_fresh_event(1, day=today)]}
    store = RedisObzvonLock(FakeRedis(decode_responses=True))
    svc = ObzvonGateService(reader=reader, events=events, lock_store=store)
    # Force NEW group so the verdict is governed purely by the grace date.
    monkeypatch.setattr("potential.services.obzvon_gate_service.build_candidate_row",
                        lambda contact, ev, *, now: _new_group_row(contact))
    assert await svc.recompute(7) is False
```

(`_new_group_row` returns a `CandidateRow` with `priority_group=PriorityGroup.NEW`; build it from the existing list-page model. Add a twin `test_latest_event_yesterday_locks` with `day=date(2026, 6, 8)` asserting `recompute(7) is True`.) Patch `business_today` where it is USED — `potential.services.obzvon_gate_service.business_today` (per `.claude/rules/timezone.md` Tests).

- [ ] **Step 6 — Run, expect fail.**

Run: `pytest tests/potential/services/test_obzvon_gate_service.py -q`
Expected: FAIL — `_verdict_for` still calls `compute_gate_verdict(row, now)` (2 args) and computes no date.

- [ ] **Step 7 — Compute the latest-event Tashkent date in the service + log it.** In `potential/services/obzvon_gate_service.py`: add `from datetime import date` (already present) and `from libs.common.timezone import TASHKENT`. Rewrite `_verdict_for` to return `(verdict, entered_state_on)` and thread the date through `_compute`/`recompute`:

```python
@staticmethod
def _verdict_for(
    contact: ContactRow, events: list[CandidateEvent], now: date
) -> tuple[GateVerdict, date]:
    last_event = max((e.created_at for e in events), default=None)
    entered_state_on = last_event.astimezone(TASHKENT).date() if last_event else now
    row = build_candidate_row(contact, events, now=now)
    return compute_gate_verdict(row, now, entered_state_on), entered_state_on
```

In `_compute`, capture the locking girl's date and return it:

```python
async def _compute(
    self, telegram_id: int
) -> tuple[bool, str, int | None, int, date | None]:
    roster = await self._reader.get_page(
        telegram_id, filter_=None, offset=0, limit=_ROSTER_LIMIT
    )
    if not roster:
        return False, "clean", None, 0, None
    events = await self._events.get_batch_for_contacts([r.id for r in roster])
    now: date = business_today()
    for cr in roster:
        try:
            verdict, entered_on = self._verdict_for(cr, events.get(cr.id, []), now)
        except (ValueError, KeyError):
            logger.exception(
                "obzvon_gate_fold_failed", manager_id=telegram_id, contact_id=cr.id
            )
            continue
        if verdict in _BAD:
            return True, verdict, cr.id, len(roster), entered_on
    return False, "clean", None, len(roster), None
```

Update `recompute` to unpack 5 values and log `entered_state_on`:

```python
try:
    locked, reason, bad_id, roster_size, entered_on = await self._compute(telegram_id)
except (ConnectionError, TimeoutError, OSError):
    logger.exception("obzvon_lock_recompute_failed", manager_id=telegram_id)
    previous = await self._lock_store.get(telegram_id)
    return bool(previous)

await self._lock_store.set(telegram_id, locked)
logger.info(
    "obzvon_lock_recomputed",
    manager_id=telegram_id,
    locked=locked,
    reason=reason,
    roster_size=roster_size,
    bad_contact_id=bad_id,
    entered_state_on=entered_on.isoformat() if entered_on else None,
)
return locked
```

- [ ] **Step 8 — Run the gate suite, expect pass.**

Run: `pytest tests/potential/services/ -q`
Expected: PASS (the pre-existing fold/fail-open/corrupt-skip tests still pass; the patched lambda now has 3 params).

- [ ] **Step 9 — Commit.**

```bash
git add potential/services/track_state/gate_verdict.py potential/services/obzvon_gate_service.py tests/potential/services/
git commit -m "feat(gate): yesterday-grace — fresh/idle lock only from the next Tashkent day

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task B — Re-render on flag flip (Part B)

The on-entry recompute now repaints the обзвон list when the lock flips (red→blue or blue→red), via the SAME `recompute_and_rerender` the nightly sweep uses. The two pipeline-entry callers stay unchanged.

**Files:**
- Modify: `call_bot/services/lock_sweep.py`
- Modify: `call_bot/features/trainee/gate_recompute.py`
- Modify: `call_bot/services/tab_render_coordinator.py`
- Modify: `call_bot/providers/tab_render_coordinator.py`
- Modify: `call_bot/features/trainee/handlers/start.py`
- Modify: `call_bot/features/trainee/handlers/batch.py`
- Test: `tests/call_bot/test_lock_sweep.py`
- Test: `tests/call_bot/features/trainee/test_gate_recompute.py`

- [ ] **Step 1 — Write the failing `recompute_and_rerender` tests (flip-only).** In `tests/call_bot/test_lock_sweep.py`, add:

```python
from unittest.mock import AsyncMock
from call_bot.services.lock_sweep import recompute_and_rerender

async def test_recompute_and_rerender_repaints_on_flip() -> None:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = True   # previous = locked
    gate.recompute.return_value = False         # new = unlocked → FLIP
    rerender = AsyncMock()
    new = await recompute_and_rerender(7, gate=gate, rerender=rerender)
    assert new is False
    rerender.assert_awaited_once_with(7, False)

async def test_recompute_and_rerender_no_edit_when_unchanged() -> None:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = True
    gate.recompute.return_value = True          # new == previous → NO flip
    rerender = AsyncMock()
    new = await recompute_and_rerender(7, gate=gate, rerender=rerender)
    assert new is True
    rerender.assert_not_awaited()
```

- [ ] **Step 2 — Run, expect fail (ImportError).**

Run: `pytest tests/call_bot/test_lock_sweep.py -q`
Expected: FAIL — `cannot import name 'recompute_and_rerender'`.

- [ ] **Step 3 — Add `recompute_and_rerender` + `make_obzvon_rerender` and delegate the sweep.** In `call_bot/services/lock_sweep.py` add imports + the two functions, and route `run_lock_sweep` through `recompute_and_rerender`:

```python
from aiogram import Bot

from call_bot.features.trainee.render_batch import render_batch_list
from call_bot.repositories.redis_call_state import RedisCallState
from call_bot.repositories.redis_session import RedisTraineeSession
from libs.config import Settings


async def recompute_and_rerender(
    telegram_id: int,
    *,
    gate: ObzvonGateReader,
    rerender: Callable[[int, bool], Awaitable[None]],
) -> bool:
    """Recompute the lock; re-render ONLY when the cached flag flips.

    Reads the previous cached flag (O(1)), recomputes, and re-renders the обзвон
    list only when `new != previous` — so a flip (red↔blue) repaints within ~1s
    while an unchanged flag never edits the message. Shared by the nightly sweep
    AND every обзвон-entry recompute. Returns the new flag (callers count locks).
    """
    previous = await gate.is_obzvon_locked(telegram_id)
    new = await gate.recompute(telegram_id)
    if new != previous:
        await rerender(telegram_id, new)
    return new


def make_obzvon_rerender(
    *,
    bot: Bot,
    session: RedisTraineeSession,
    call_state: RedisCallState,
    settings: Settings,
) -> Callable[[int, bool], Awaitable[None]]:
    """Build the shared rerender closure (guard + render_batch_list).

    No-op unless the trainee is on the обзвон LIST (not a card, obzvon tab,
    live main message) — never clobbers a card / another tab. Identical for the
    nightly sweep and every entry path.
    """
    async def rerender(telegram_id: int, locked: bool) -> None:
        main_msg_id = await obzvon_list_rerender_target(session, telegram_id)
        if main_msg_id is None:
            return
        batch = await session.get_batch(telegram_id) or []
        states = (
            await call_state.get_batch_states(telegram_id, batch) if batch else {}
        )
        fresh = await session.get_batch_ad_fresh(telegram_id)
        await render_batch_list(
            bot, telegram_id, batch, states, main_msg_id,
            webapp_url=settings.call.webapp_url,
            fresh_ad_ids=frozenset(fresh), locked=locked,
        )
    return rerender
```

Then change the loop body in `run_lock_sweep`:

```python
for tid in trainee_ids:
    try:
        locked = await recompute_and_rerender(tid, gate=gate, rerender=rerender)
        locked_count += int(locked)
    except Exception:
        errors += 1
        logger.exception("obzvon_lock_sweep_trainee_failed", manager_id=tid)
```

- [ ] **Step 4 — Update the sweep body tests to the flip-only contract.** In `tests/call_bot/test_lock_sweep.py`, the gate mock now needs `is_obzvon_locked`. In `test_sweep_rerenders_with_locked_flag`, make previous≠new so the rerender fires:

```python
async def test_sweep_rerenders_with_locked_flag() -> None:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = False   # previous = unlocked
    gate.recompute.return_value = True           # new = locked → flip
    rerender = AsyncMock()
    await run_lock_sweep(trainee_ids=[1], gate=gate, rerender=rerender)
    rerender.assert_awaited_once_with(1, True)
```

In `test_sweep_recomputes_every_trainee_and_isolates_failures`, set `gate.is_obzvon_locked` so each trainee flips (e.g. `is_obzvon_locked.return_value = False`, `recompute.side_effect = [True, ...]`) and keep the failure-isolation assertion. Leave the 4 `obzvon_list_rerender_target` guard tests untouched.

- [ ] **Step 5 — Run the sweep suite, expect pass.**

Run: `pytest tests/call_bot/test_lock_sweep.py -q`
Expected: PASS (flip-only + guard tests).

- [ ] **Step 6 — Make `fire_and_forget_recompute` accept an optional rerender.** Write the failing test in `tests/call_bot/features/trainee/test_gate_recompute.py`:

```python
async def test_fire_and_forget_with_rerender_repaints_on_flip() -> None:
    gate = AsyncMock()
    gate.is_obzvon_locked.return_value = True
    gate.recompute.return_value = False
    rerender = AsyncMock()
    fire_and_forget_recompute(gate, 99, rerender)
    await drain_pending_recomputes()
    rerender.assert_awaited_once_with(99, False)

async def test_fire_and_forget_without_rerender_only_recomputes() -> None:
    gate = AsyncMock()
    fire_and_forget_recompute(gate, 99)         # pipeline-entry callers
    await drain_pending_recomputes()
    gate.recompute.assert_awaited_once_with(99)
```

Run: `pytest tests/call_bot/features/trainee/test_gate_recompute.py -q` → FAIL (arg count).

- [ ] **Step 7 — Implement the optional rerender.** In `call_bot/features/trainee/gate_recompute.py`:

```python
from collections.abc import Awaitable, Callable

from call_bot.services.lock_sweep import recompute_and_rerender


def fire_and_forget_recompute(
    gate: ObzvonGateReader,
    telegram_id: int,
    rerender: Callable[[int, bool], Awaitable[None]] | None = None,
) -> None:
    """Recompute the trainee's obzvon lock in the background (never blocks UI).

    When `rerender` is given (обзвон-entry callers), repaint the list on a flip
    via the shared `recompute_and_rerender`. When None (pipeline-entry callers
    with no render deps) just recompute — the flip repaints on the next entry.
    """
    coro = (
        recompute_and_rerender(telegram_id, gate=gate, rerender=rerender)
        if rerender is not None
        else gate.recompute(telegram_id)
    )
    task = asyncio.create_task(coro, name=f"gate-recompute-{telegram_id}")
    _pending.add(task)
    task.add_done_callback(_on_done)
```

Run: `pytest tests/call_bot/features/trainee/test_gate_recompute.py -q` → PASS.
**Watch out:** `lock_sweep` now imports `render_batch`, and `gate_recompute` imports `lock_sweep` — verify no import cycle (`gate_recompute` → `lock_sweep` → `render_batch` is acyclic; `render_batch` imports neither). Run `python -c "import call_bot.features.trainee.gate_recompute"`.

- [ ] **Step 8 — Wire the obzvon-entry callers.** `/start` (`start.py`): at each of the 3 `fire_and_forget_recompute(gate, telegram_id)` sites build the closure once near the top (after the deps are in scope) and pass it:

```python
rerender = make_obzvon_rerender(
    bot=bot, session=trainee_session, call_state=call_state, settings=settings
)
# ... at each fire site:
fire_and_forget_recompute(gate, telegram_id, rerender)
```

Add `from call_bot.services.lock_sweep import make_obzvon_rerender`. `handle_on_back` (`batch.py`): same — build `rerender = make_obzvon_rerender(bot=bot, session=trainee_session, call_state=call_state, settings=settings)` and pass it to the existing fire at line ~69.

- [ ] **Step 9 — Fix the coordinator ordering + inject Bot.** In `call_bot/services/tab_render_coordinator.py`: add `"_bot"` to `__slots__`, `bot: Bot` to `__init__`, and `self._bot = bot`. In `_render_obzvon`, DELETE the top `fire_and_forget_recompute(self._gate, telegram_id)`. In `switch_tab`'s `elif target == "obzvon":` branch, AFTER `await self._main_msg.render_main(...)` (which is awaited, so `active_tab="obzvon"` + `main_msg_id` are persisted before the fire), add:

```python
rerender = make_obzvon_rerender(
    bot=self._bot, session=self._session,
    call_state=self._call_state, settings=self._settings,
)
fire_and_forget_recompute(self._gate, telegram_id, rerender)
```

Add `from call_bot.services.lock_sweep import make_obzvon_rerender`. In `call_bot/providers/tab_render_coordinator.py` add `from aiogram import Bot`, a `bot: Bot` provider param, and pass `bot=bot` to the constructor.

- [ ] **Step 10 — Add the ordering test.** In `tests/call_bot/features/trainee/test_gate_recompute.py` (or a small coordinator test) assert the guard reads the post-render session — i.e. when `make_obzvon_rerender` runs against a session reporting `active_tab="obzvon"` + a `main_msg_id` + no open card, it calls `render_batch_list`; when the session reports a card open, it does not. Use a fake session object exposing `get_main_msg_id`/`get_active_tab`/`get_current_contact_id`/`get_batch`/`get_batch_ad_fresh` and a stub `call_state`/`bot`:

```python
async def test_make_obzvon_rerender_renders_only_on_list(monkeypatch) -> None:
    rendered: list[int] = []
    async def fake_render(bot, tid, batch, states, msg_id, **kw):
        rendered.append(tid)
    monkeypatch.setattr("call_bot.services.lock_sweep.render_batch_list", fake_render)
    on_list = _fake_session(main_msg_id=10, tab="obzvon", contact=None, batch=[1])
    rerender = make_obzvon_rerender(bot=AsyncMock(), session=on_list,
                                    call_state=_fake_call_state(), settings=_fake_settings())
    await rerender(7, True)
    assert rendered == [7]
    rendered.clear()
    on_card = _fake_session(main_msg_id=10, tab="obzvon", contact=99, batch=[1])
    rerender2 = make_obzvon_rerender(bot=AsyncMock(), session=on_card,
                                     call_state=_fake_call_state(), settings=_fake_settings())
    await rerender2(7, True)
    assert rendered == []  # card open → guard skips
```

- [ ] **Step 11 — Run the trainee + lock-sweep + handler suites, expect pass.**

Run: `pytest tests/call_bot/ -q -k "lock_sweep or gate_recompute or tab or start or batch"`
Expected: PASS. Then the full call_bot slice: `pytest tests/call_bot/ -q`.

- [ ] **Step 12 — Commit.**

```bash
git add call_bot/services/lock_sweep.py call_bot/features/trainee/gate_recompute.py call_bot/services/tab_render_coordinator.py call_bot/providers/tab_render_coordinator.py call_bot/features/trainee/handlers/start.py call_bot/features/trainee/handlers/batch.py tests/call_bot/test_lock_sweep.py tests/call_bot/features/trainee/test_gate_recompute.py
git commit -m "fix(obzvon): repaint the lock colour the instant it flips on entry

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task C — APScheduler (Part C)

Replace the hand-rolled midnight `asyncio.sleep` loop with a project-agnostic APScheduler engine (`libs/scheduler/`) driven by a root composition-root registry (`scheduled_jobs.py`).

**Files:**
- Modify: `pyproject.toml`
- Create: `libs/scheduler/__init__.py`, `libs/scheduler/scheduler.py`
- Create: `scheduled_jobs.py` (repo root)
- Modify: `main.py`
- Test: `tests/libs/scheduler/test_scheduler.py`
- Test: `tests/test_scheduled_jobs.py`
- Test: `tests/call_bot/test_lock_sweep.py` (delete the 2 `_seconds_until` tests)

- [ ] **Step 1 — Add the dependency.** In `pyproject.toml` add to `[project] dependencies` (NOT a dev group — it runs in prod): `"apscheduler>=3.10,<4.0"`. Then:

Run: `uv sync`
Expected: apscheduler 3.x resolved and installed.

- [ ] **Step 2 — Write the failing engine tests.** Create `tests/libs/scheduler/__init__.py` (empty) and `tests/libs/scheduler/test_scheduler.py`:

```python
from datetime import datetime
import structlog
from apscheduler.triggers.cron import CronTrigger
from structlog.testing import capture_logs

from libs.common.timezone import TASHKENT
from libs.scheduler.scheduler import (
    ScheduledJob, create_scheduler, register, _log_job_error,
)


async def _noop() -> None: ...


def test_create_scheduler_uses_tashkent_tz() -> None:
    sched = create_scheduler()
    assert sched.timezone == TASHKENT


def test_register_adds_each_job_with_its_options() -> None:
    sched = create_scheduler()
    register(sched, [ScheduledJob(
        id="job-x", func=_noop,
        trigger=CronTrigger(hour=0, minute=1, timezone=TASHKENT),
    )])
    job = sched.get_job("job-x")
    assert job is not None
    assert job.max_instances == 1
    assert job.coalesce is True


def test_job_error_listener_logs_scheduled_job_failed() -> None:
    class _Evt:
        job_id = "job-x"
        exception = ValueError("boom")
    with capture_logs() as logs:
        _log_job_error(_Evt())
    assert any(e["event"] == "scheduled_job_failed" and e["job_id"] == "job-x"
               for e in logs)
```

- [ ] **Step 3 — Run, expect fail (no module).**

Run: `pytest tests/libs/scheduler/test_scheduler.py -q`
Expected: FAIL — `ModuleNotFoundError: libs.scheduler`.

- [ ] **Step 4 — Write the engine.** Create `libs/scheduler/__init__.py` (empty) and `libs/scheduler/scheduler.py`:

```python
"""Project-agnostic APScheduler engine (no feature-project imports).

In-process AsyncIOScheduler, memory jobstore, Tashkent timezone. A job that
raises is surfaced via an EVENT_JOB_ERROR listener (APScheduler swallows job
exceptions by default) → error topic. The schedule registry lives at the repo
root (`scheduled_jobs.py`), the composition root that may import any project.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from dataclasses import dataclass, field

import structlog
from apscheduler.events import EVENT_JOB_ERROR, JobExecutionEvent
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from libs.common.timezone import TASHKENT

logger = structlog.get_logger(__name__)


@dataclass(frozen=True, slots=True)
class ScheduledJob:
    id: str
    func: Callable[..., Awaitable[None]]
    trigger: CronTrigger
    args: tuple[object, ...] = field(default_factory=tuple)
    misfire_grace_time: int = 3600
    coalesce: bool = True
    max_instances: int = 1


def _log_job_error(event: JobExecutionEvent) -> None:
    logger.error(
        "scheduled_job_failed", job_id=event.job_id, exc_info=event.exception
    )


def create_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone=TASHKENT)
    scheduler.add_listener(_log_job_error, EVENT_JOB_ERROR)
    return scheduler


def register(scheduler: AsyncIOScheduler, jobs: Iterable[ScheduledJob]) -> None:
    for j in jobs:
        scheduler.add_job(
            j.func, trigger=j.trigger, args=j.args, id=j.id,
            misfire_grace_time=j.misfire_grace_time,
            coalesce=j.coalesce, max_instances=j.max_instances,
        )
```

Run: `pytest tests/libs/scheduler/test_scheduler.py -q` → PASS.

- [ ] **Step 5 — Write the schedule drift-lock test.** Create `tests/test_scheduled_jobs.py`:

```python
from apscheduler.triggers.cron import CronTrigger
from scheduled_jobs import all_jobs


def test_obzvon_lock_sweep_runs_at_0001_tashkent() -> None:
    jobs = all_jobs(app=object())  # all_jobs must not touch app at build time
    sweep = next(j for j in jobs if j.id == "obzvon-lock-sweep")
    fields = {f.name: str(f) for f in sweep.trigger.fields}
    assert fields["hour"] == "0"
    assert fields["minute"] == "1"
    assert str(sweep.trigger.timezone) == "Asia/Tashkent"
```

Run: `pytest tests/test_scheduled_jobs.py -q` → FAIL (no `scheduled_jobs`).

- [ ] **Step 6 — Create the root registry; move `_run_lock_sweep_once` out of `main.py`.** Create `scheduled_jobs.py` at the repo root:

```python
"""Central timed-job registry (composition root — may import any project).

The single place that knows every project's scheduled jobs. A future timed
feature = one more ScheduledJob here. NOT in libs/ (would force libs→call_bot).
"""

from __future__ import annotations

from aiogram import Bot
from apscheduler.triggers.cron import CronTrigger
from fastapi import FastAPI

from libs.common.timezone import TASHKENT
from libs.scheduler.scheduler import ScheduledJob


async def _run_lock_sweep_once(app: FastAPI) -> None:
    """One pass of the nightly obzvon-lock sweep (recompute every active trainee
    and repaint those sitting on the обзвон list)."""
    from call_bot.repositories.redis_call_state import RedisCallState
    from call_bot.repositories.redis_session import RedisTraineeSession
    from call_bot.services.lock_sweep import make_obzvon_rerender, run_lock_sweep
    from libs.config import Settings
    from libs.models.enums import ManagerRole
    from libs.repositories.protocols import ManagerRoleReader, ObzvonGateReader

    container = app.state.dishka_container
    async with container() as request:
        gate = await request.get(ObzvonGateReader)
        managers = await request.get(ManagerRoleReader)
        bot = await request.get(Bot)
        session = await request.get(RedisTraineeSession)
        call_state = await request.get(RedisCallState)
        settings = await request.get(Settings)

        trainees = await managers.get_active_by_role(ManagerRole.TRAINEE)
        ids = [m.telegram_id for m in trainees]
        rerender = make_obzvon_rerender(
            bot=bot, session=session, call_state=call_state, settings=settings
        )
        await run_lock_sweep(trainee_ids=ids, gate=gate, rerender=rerender)


def all_jobs(app: FastAPI) -> list[ScheduledJob]:
    return [
        ScheduledJob(
            id="obzvon-lock-sweep",
            func=_run_lock_sweep_once,
            trigger=CronTrigger(hour=0, minute=1, timezone=TASHKENT),
            args=(app,),
        ),
    ]
```

Run: `pytest tests/test_scheduled_jobs.py -q` → PASS.

- [ ] **Step 7 — Rewire the lifespan; delete the hand-rolled loop.** In `main.py`:
  - DELETE `_seconds_until_tashkent_midnight`, `_lock_sweep_forever`, `_on_sweep_task_done`, `_run_lock_sweep_once` (moved to `scheduled_jobs.py`).
  - DELETE the startup block `app.state.lock_sweep_task = asyncio.create_task(_lock_sweep_forever(app), ...)` + `.add_done_callback(_on_sweep_task_done)`.
  - DELETE the shutdown `sweep_task` cancel block.
  - Add imports: `from libs.scheduler.scheduler import create_scheduler, register` and `from scheduled_jobs import all_jobs`.
  - After `await dp.emit_startup(bot=bot, dispatcher=dp)` add:

```python
        scheduler = create_scheduler()
        register(scheduler, all_jobs(app))
        scheduler.start()
        app.state.scheduler = scheduler
```

  - In shutdown (own try/except, per `.claude/rules/main.md`), replace the sweep-cancel block with:

```python
    scheduler = getattr(app.state, "scheduler", None)
    if scheduler is not None:
        try:
            scheduler.shutdown(wait=False)
        except Exception:
            logger.exception("shutdown_error", step="scheduler_shutdown")
```

  - Remove now-unused imports: `now_tashkent` (only `_seconds_until` used it) and `from datetime import datetime, time, timedelta` (verify with `grep -n "now_tashkent\|datetime\|timedelta\|time\." main.py` — keep any still-used name).

- [ ] **Step 8 — Delete the obsolete helper tests.** In `tests/call_bot/test_lock_sweep.py` remove `test_seconds_until_tashkent_midnight` and `test_seconds_until_tashkent_midnight_just_after_midnight` (and the `import main` if now unused).

- [ ] **Step 9 — Run scheduler + lock-sweep + import-smoke, expect pass.**

Run: `pytest tests/libs/scheduler/ tests/test_scheduled_jobs.py tests/call_bot/test_lock_sweep.py -q`
Then: `python -c "import main; import scheduled_jobs; print('ok')"`
Expected: PASS + `ok` (no import cycle; `main` imports `scheduled_jobs` which lazily imports `call_bot` inside the job function).

- [ ] **Step 10 — Commit.**

```bash
git add pyproject.toml uv.lock libs/scheduler/ scheduled_jobs.py main.py tests/libs/scheduler/ tests/test_scheduled_jobs.py tests/call_bot/test_lock_sweep.py
git commit -m "refactor(scheduler): move nightly sweep to APScheduler engine + root registry

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task D — Obzvon-list numbers + persistent badge + channel icons (Parts D, E-badge, F-badge)

Base contacts show their 1-based position; the Telegram ad badge becomes a plain `📣` that persists for the whole current list (until 🔄 rebuilds it).

**Files:**
- Create: `libs/common/channel_icons.py`
- Modify: `call_bot/features/trainee/render_batch.py`
- Test: `tests/call_bot/features/trainee/test_render_batch_icon_and_button.py`, `test_badge_keyboard.py`, `test_render_batch_locked.py`
- Test: `tests/call_bot/scenarios/test_ad_priority_badge_e2e.py`

- [ ] **Step 1 — Create the channel-icon constants.** Create `libs/common/channel_icons.py`:

```python
"""Single source of truth for channel→icon: Telegram = 📣, WhatsApp = 💬.

One icon per channel, used for BOTH meanings — "lead came from this channel's
ad" (обзвон badge) and "number is reachable on this channel" (card phone marks).
Replaces the premium custom-emoji ids in libs/telegram/custom_emoji.py (deleted)
with plain unicode that renders identically for everyone.
"""

from __future__ import annotations

TELEGRAM_ICON: str = "📣"
WHATSAPP_ICON: str = "💬"
```

- [ ] **Step 2 — Rewrite the render tests (numbers + persistent plain badge).** Replace the body of `tests/call_bot/features/trainee/test_render_batch_icon_and_button.py` assertions and `test_badge_keyboard.py` to the new convention. Key new assertions:

```python
from libs.common.channel_icons import TELEGRAM_ICON

def test_base_contacts_show_position_numbers() -> None:
    kb = build_batch_keyboard([11, 12, 13], {})
    btns = _contact_buttons(kb)
    assert [b.text for b in btns] == ["1", "2", "3"]
    assert all(b.icon_custom_emoji_id is None for b in btns)

def test_ad_leads_are_contiguous_prefix_then_numbers() -> None:
    # 2 ad leads + 3 base → [📣][📣][3][4][5]
    kb = build_batch_keyboard([1, 2, 3, 4, 5], {}, fresh_ad_ids=frozenset({1, 2}))
    texts = [b.text for b in _contact_buttons(kb)]
    assert texts == [TELEGRAM_ICON, TELEGRAM_ICON, "3", "4", "5"]

def test_ad_badge_is_plain_text_not_custom_emoji() -> None:
    kb = build_batch_keyboard([1], {}, fresh_ad_ids=frozenset({1}))
    btn = _contact_buttons(kb)[0]
    assert btn.text == TELEGRAM_ICON
    assert btn.icon_custom_emoji_id is None
```

In `test_badge_keyboard.py`, replace `test_processed_fresh_ad_reverts_to_card_icon` with the Part-D persistence assertion:

```python
def test_processed_fresh_ad_keeps_badge_until_rebuild() -> None:
    # An итог is chosen but the same list is on screen → badge PERSISTS (Part D).
    states = {101: ContactState(result=CallResult.ANSWER, disposition="wants_program")}
    kb = build_batch_keyboard([101], states, fresh_ad_ids=frozenset({101}))
    btn = next(b for b in _flatten(kb) if "contact" in (b.callback_data or ""))
    assert btn.text == TELEGRAM_ICON          # still the badge
    assert btn.icon_custom_emoji_id is None    # plain unicode now
```

Update the `from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID` imports in these two files to `from libs.common.channel_icons import TELEGRAM_ICON`, and drop `_CARD_INDEX_ICON`/`📇` assertions. In `test_render_batch_locked.py` replace the custom-emoji lookup with `next(b for b in _btns(kb) if b.text == TELEGRAM_ICON)` and keep the `style == "danger"` assertion (colour still forced under lock).

- [ ] **Step 3 — Run, expect fail.**

Run: `pytest tests/call_bot/features/trainee/test_render_batch_icon_and_button.py tests/call_bot/features/trainee/test_badge_keyboard.py tests/call_bot/features/trainee/test_render_batch_locked.py -q`
Expected: FAIL (still renders `📇` / custom emoji / `text==" "`).

- [ ] **Step 4 — Implement the new per-contact render.** In `call_bot/features/trainee/render_batch.py`: replace `from libs.telegram.custom_emoji import TELEGRAM_EMOJI_ID` with `from libs.common.channel_icons import TELEGRAM_ICON`. Rewrite the per-contact loop and update the docstring:

```python
    buttons: list[InlineKeyboardButton] = []
    for i, cid in enumerate(batch):
        state = states.get(cid, _DEFAULT_STATE)
        cd = TraineeAction(action="contact", contact_id=cid).pack()
        if cid in fresh_ad_ids:
            # Part D/F: persistent plain-📣 badge (no is_processed check, no
            # custom emoji). fresh_ad_ids is recomputed only on a list rebuild.
            text = TELEGRAM_ICON
        else:
            text = str(i + 1)  # Part E: 1-based position (ad leads are a prefix)
        buttons.append(
            InlineKeyboardButton(text=text, callback_data=cd, style=_style(state))
        )
```

Update the `build_batch_keyboard` docstring to: "Fresh ad leads show a persistent `📣` badge for the whole current list; every other contact shows its 1-based position number. Colour is `button_style`; when `locked` every button is forced red."

- [ ] **Step 5 — Run, expect pass.**

Run: `pytest tests/call_bot/features/trainee/ -q`
Expected: PASS.

- [ ] **Step 6 — Fix the ad-badge E2E to the persistence contract.** In `tests/call_bot/scenarios/test_ad_priority_badge_e2e.py`: import `TELEGRAM_ICON` from `libs.common.channel_icons` (drop `TELEGRAM_EMOJI_ID`). First-`/start` assertions become:

```python
    assert ad_btn.get("text") == TELEGRAM_ICON
    assert ad_btn.get("icon_custom_emoji_id") is None
```

After the disposition + second `/start` (same stable Redis batch → `fresh_ad_ids` unchanged), the badge PERSISTS (Part D). Replace the revert assertions and rewrite the docstring:

```python
    # Second /start re-renders the SAME stable Redis batch → fresh_ad_ids is
    # unchanged → the badge persists until 🔄 Новый список rebuilds the list.
    assert ad_btn2.get("text") == TELEGRAM_ICON
```

Docstring → "A fresh ad lead shows the 📣 badge on /start; choosing an итог does NOT drop it — the badge persists for the whole current list and only reverts to a number on the next 🔄 Новый список rebuild." (The rebuild→number path is covered by the unit contiguity test; no extra E2E step.)

- [ ] **Step 7 — Run the scenario suite, expect pass.**

Run: `pytest tests/call_bot/scenarios/test_ad_priority_badge_e2e.py -q`
Expected: PASS.

- [ ] **Step 8 — Commit.**

```bash
git add libs/common/channel_icons.py call_bot/features/trainee/render_batch.py tests/call_bot/features/trainee/ tests/call_bot/scenarios/test_ad_priority_badge_e2e.py
git commit -m "feat(obzvon): numbered base contacts + persistent plain-📣 ad badge

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task E — Phone-marker DRY + delete custom emoji (Part F)

One marker renderer in `phone_block.py` feeds both cards; `formatting.py` stops duplicating it; the `Channel` field and `custom_emoji.py` are retired.

**Files:**
- Modify: `libs/templates/phone_block.py`
- Modify: `potential/features/potential_pipeline/render/formatting.py`
- Modify: `libs/ad_intake/channel.py`, `ad_telegram/channel.py`
- Delete: `libs/telegram/custom_emoji.py`, `tests/libs/telegram/test_custom_emoji.py`
- Test: `tests/potential/features/potential_pipeline/render/test_custom_emoji_markers.py`, `tests/libs/templates/test_phone_block.py`, `test_phone_block_both_cards.py`, `tests/libs/ad_intake/test_channel.py` (+5 ad-intake tests)
- Create: `tests/libs/test_channel_icons_drift.py`

- [ ] **Step 1 — Write the failing phone-marker tests.** In `tests/libs/templates/test_phone_block.py` (and mirror in `test_phone_block_both_cards.py`) assert the Telegram marker is `📣` and exported standalone:

```python
from libs.common.channel_icons import TELEGRAM_ICON, WHATSAPP_ICON
from libs.templates.phone_block import format_phone_markers

def test_telegram_marker_is_megaphone_clickable() -> None:
    phone = _make_phone(has_telegram=True, telegram_username="alice")
    markers = format_phone_markers(phone)
    assert TELEGRAM_ICON in markers
    assert "<a href=" in markers and "t.me/alice" in markers  # still clickable

def test_whatsapp_marker_is_speech_clickable() -> None:
    phone = _make_phone(has_whatsapp=True)
    markers = format_phone_markers(phone)
    assert WHATSAPP_ICON in markers and "wa.me/" in markers

def test_show_star_false_omits_star() -> None:
    phone = _make_phone(is_primary=True)
    assert "⭐" not in format_phone_markers(phone, show_star=False)
```

- [ ] **Step 2 — Run, expect fail (no `format_phone_markers`).**

Run: `pytest tests/libs/templates/test_phone_block.py -q`
Expected: FAIL — `cannot import name 'format_phone_markers'`.

- [ ] **Step 3 — Expose the shared marker renderer + switch the icon.** In `libs/templates/phone_block.py` add `from libs.common.channel_icons import TELEGRAM_ICON, WHATSAPP_ICON` and replace `_markers` with a public `format_phone_markers`:

```python
def format_phone_markers(phone: ContactPhone, *, show_star: bool = True) -> str:
    """Clickable channel markers for one phone: ⭐ (primary) 💬 (wa.me) 📣 (t.me).

    Shared by both cards. The emoji literals come from libs/common/channel_icons
    (no inline literal). Custom <tg-emoji> cannot nest in <a href>, so the marks
    are plain unicode inside the link.
    """
    parts: list[str] = []
    if phone.is_primary and show_star:
        parts.append("⭐")
    if phone.has_whatsapp:
        parts.append(f'<a href="https://wa.me/{_digits(phone.phone)}">{WHATSAPP_ICON}</a>')
    if phone.has_telegram:
        parts.append(f'<a href="{_telegram_href(phone)}">{TELEGRAM_ICON}</a>')
    return "".join(parts)
```

Update `_phone_lines` to call `format_phone_markers(phone)` (default `show_star=True`). Update the module docstring's "markers" note: `📱` → `📣` for the Telegram marker.

Run: `pytest tests/libs/templates/test_phone_block.py tests/libs/templates/test_phone_block_both_cards.py -q` → PASS.

- [ ] **Step 4 — Make `formatting.py` reuse the shared renderer.** In `potential/features/potential_pipeline/render/formatting.py::_format_phone_row` delete the local `from libs.telegram.custom_emoji import (...)` block and the `marks` construction; use:

```python
    from libs.templates.phone_block import format_phone_markers

    markers = format_phone_markers(p, show_star=show_star)
    suffix = f" {markers}" if markers else ""
    lines = [f"  {index}. {_html.escape(p.phone)}{suffix}"]
```

(Keep the existing `TG: @username` continuation line below.) Rewrite `tests/potential/.../test_custom_emoji_markers.py` to assert the plain clickable markers instead of `<tg-emoji>`:

```python
from libs.common.channel_icons import TELEGRAM_ICON, WHATSAPP_ICON

def test_telegram_marker_plain_and_clickable() -> None:
    out = "\n".join(_format_phone_row(_phone(has_telegram=True), 1, show_star=True))
    assert TELEGRAM_ICON in out and "<tg-emoji" not in out and "t.me/" in out

def test_whatsapp_marker_plain_and_clickable() -> None:
    out = "\n".join(_format_phone_row(_phone(has_whatsapp=True), 1, show_star=True))
    assert WHATSAPP_ICON in out and "wa.me/" in out
```

Run: `pytest tests/potential/features/potential_pipeline/render/test_custom_emoji_markers.py -q` → PASS.
**Note (intended UX change, document in Task G):** the main card's markers are now clickable and ordered star→💬→📣 (was star→📱→💬, non-clickable).

- [ ] **Step 5 — Retire the `Channel` custom-emoji field.** In `libs/ad_intake/channel.py` rename the field and update the comment:

```python
    icon: str  # plain-unicode channel badge (e.g. 📣 / 💬) — used by the fresh-lead badge
```

In `ad_telegram/channel.py`:

```python
from libs.common.channel_icons import TELEGRAM_ICON
...
TELEGRAM_CHANNEL = Channel(
    source=TELEGRAM_AD,
    pool_flag_column="receives_ad_leads",
    icon=TELEGRAM_ICON,
)
```

Update the kwarg `icon_emoji_id=` → `icon=` in the 6 ad-intake test files (`test_intake_service.py`, `test_cap_and_park.py`, `test_cap_concurrency.py`, `test_intake_has_uz_phone.py`, `test_ad_lead_parked_log.py`, `test_channel.py`) and the `ch.icon_emoji_id` assertion in `test_channel.py` → `ch.icon`.

Run: `pytest tests/libs/ad_intake/ -q` → PASS.

- [ ] **Step 6 — Delete `custom_emoji.py` + its test.**

```bash
git rm libs/telegram/custom_emoji.py tests/libs/telegram/test_custom_emoji.py
```

Run: `grep -rn "custom_emoji\|TELEGRAM_EMOJI_ID\|WHATSAPP_EMOJI_ID" --include="*.py" . | grep -v tests/mock_server`
Expected: no production hits remain (mock_server's unrelated `icon_custom_emoji_id` forum field is fine — it is the Telegram API field for forum topics, not our badge).

- [ ] **Step 7 — Write the drift-lock.** Create `tests/libs/test_channel_icons_drift.py`:

```python
"""Drift-lock: the custom-emoji era is gone; channel icons come from one place."""

import pathlib
import re

_ROOT = pathlib.Path(__file__).resolve().parents[2]
_BANNED = re.compile(r"TELEGRAM_EMOJI_ID|WHATSAPP_EMOJI_ID|custom_emoji_tag|libs\.telegram\.custom_emoji")
# Raw 📱 must be gone from the channel marker/badge paths (NOT batch_list.py,
# where "📱 Введите номер телефона" is a legitimate phone-input prompt).
_MARKER_FILES = [
    "libs/templates/phone_block.py",
    "potential/features/potential_pipeline/render/formatting.py",
    "call_bot/features/trainee/render_batch.py",
]


def _prod_py() -> list[pathlib.Path]:
    return [p for p in _ROOT.rglob("*.py")
            if "tests/" not in str(p) and ".venv" not in str(p)]


def test_no_custom_emoji_symbols_in_production() -> None:
    offenders = [str(p) for p in _prod_py() if _BANNED.search(p.read_text())]
    assert offenders == [], f"custom-emoji symbols still referenced: {offenders}"


def test_no_raw_phone_emoji_in_marker_paths() -> None:
    for rel in _MARKER_FILES:
        text = (_ROOT / rel).read_text()
        assert "\U0001f4f1" not in text, f"raw 📱 in marker/badge path: {rel}"
```

Run: `pytest tests/libs/test_channel_icons_drift.py -q` → PASS.

- [ ] **Step 8 — Run the whole touched slice, expect pass.**

Run: `pytest tests/libs/ tests/potential/features/potential_pipeline/render/ tests/call_bot/features/trainee/ -q`
Expected: PASS.

- [ ] **Step 9 — Commit.**

```bash
git add -A
git commit -m "refactor(icons): one 📣/💬 channel convention; DRY phone markers; drop custom emoji

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task F — Toast reword

The red-button popup becomes clearer (`🔒`→`⚠️`, explains the unlock action).

**Files:**
- Modify: `call_bot/features/trainee/templates/batch_list.py`
- Test: the `obzvon_locked()` UZ-branch test (locate via `grep -rn "obzvon_locked" tests/`)

- [ ] **Step 1 — Find the existing UZ-branch test.**

Run: `grep -rn "obzvon_locked" tests/`
Note the file (a batch-list templates test asserting the RU + UZ strings via `_lang_var`).

- [ ] **Step 2 — Update the test to the new strings (failing).**

```python
def test_obzvon_locked_ru() -> None:
    assert BatchListTemplates.obzvon_locked() == (
        "⚠️ В Потенциальных есть девушки без задачи. "
        "Назначь действие — и обзвон разблокируется"
    )

def test_obzvon_locked_uz() -> None:
    _lang_var.set("uz")
    try:
        assert BatchListTemplates.obzvon_locked() == (
            "⚠️ Potensiallarda vazifasiz qizlar bor. "
            "Harakat tayinlang — qo'ng'iroq ochiladi"
        )
    finally:
        _lang_var.set("ru")
```

Run: `pytest <that test file> -q` → FAIL.

- [ ] **Step 3 — Reword `obzvon_locked()`.** In `call_bot/features/trainee/templates/batch_list.py`:

```python
    @staticmethod
    def obzvon_locked() -> str:
        """Toast shown when the obzvon is locked by the potential-roster gate."""
        return _t(
            ru=(
                "⚠️ В Потенциальных есть девушки без задачи. "
                "Назначь действие — и обзвон разблокируется"
            ),
            uz=(
                "⚠️ Potensiallarda vazifasiz qizlar bor. "
                "Harakat tayinlang — qo'ng'iroq ochiladi"
            ),
        )
```

Run: `pytest <that test file> -q` → PASS.
**Watch out:** owner has not verbatim-confirmed the UZ pairing (design §8). Ship as-is; the spec sync (Task G) sources the RU/UZ table from THIS shipped `_t`, so the spec can never drift from the code. Flag the UZ for owner review in the handoff.

- [ ] **Step 4 — Commit.**

```bash
git add call_bot/features/trainee/templates/batch_list.py tests/
git commit -m "feat(obzvon): clearer locked-toast wording (⚠️ + how to unlock)

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Task G — Spec sync (FINAL — must match shipped code 100%)

Refresh the manager + system specs for every behaviour this phase changed. Spec sync touches `docs/` ONLY — never `CLAUDE.md` / `.claude/rules/*`. Manager specs = clean English prose + screen mock-ups + RU/UZ tables (NO code/columns); system specs = technical. Build the RU/UZ toast row VERBATIM from the shipped `obzvon_locked()` `_t(...)`.

**Files (every one — design §10 checklist):**

- [ ] **Step 1 — Manager spec `docs/call/batch-list.md`.**
  - §8 grace reword: fresh/idle lock only when the problem has persisted **since at least yesterday (Tashkent)**; a problem that arose **today** gets a grace until the next Tashkent midnight; `overdue` (due-date) unchanged — "due today is fine, past locks".
  - Icon mock-ups: ordinary contacts now show **numbers** (`[1] [2] [3] …`), ad leads show `📣` and the badge **persists** for the whole current list until 🔄 Новый список; replace every `📇`/`📱` glyph in the fences (lines ~15-22, 36-47, 59, 79).
  - Frontmatter `description`: replace "the 📇 card icon" with "the position numbers and the 📣 ad badge".
  - "unlocks on its own / colours return to normal" now happens on the SAME entry (no delay).
  - `## Все строки (RU / UZ)` table: replace the toast pair with the new `⚠️ …` strings sourced verbatim from `obzvon_locked()`.

- [ ] **Step 2 — Manager spec `docs/call/tabs.md`.** One line: switching to Обзвон now repaints the lock state immediately (remove any wording implying a delay).

- [ ] **Step 3 — Manager spec `docs/call/obzvon-guide.md`.** Grep `📇` / `📱` / "number"; update icon mentions to numbers + `📣`.

- [ ] **Step 4 — Manager specs: card phone markers.** In `docs/potential/main-card.md` (and `docs/potential/list.md` if it shows phone marks) AND the обзвон card spec under `docs/call/` (`docs/call/phones.md` / `docs/call/calling.md` / `docs/call/add-contact.md` — grep `📱`): change the Telegram phone marker `📱` → `📣`, keep `💬` for WhatsApp, note that `📣`/`💬` now mean BOTH "ad lead from this channel" and "number reachable on this channel", and that the marks are clickable.

- [ ] **Step 5 — System spec `docs/potential/system/obzvon-gate.md`.**
  - Verdict gated by `entered_state_on < business_today()` (Tashkent date of `max(created_at)`), with the signal rationale (why not `pipeline_added_at`: reassign re-stamps the event, not the column).
  - Re-render contract: the entry recompute repaints on flag flip via the shared `recompute_and_rerender`, guarded by `obzvon_list_rerender_target`.
  - Scheduler section rewritten: `_lock_sweep_forever` → APScheduler engine `libs/scheduler/` + root `scheduled_jobs.py`, cron 00:01 Asia/Tashkent, `misfire_grace_time=3600`, `coalesce`, `max_instances=1`, `EVENT_JOB_ERROR` listener.
  - Edge table: re-entry, reassign-while-idle (grace by design), no-events default → clean, midnight flip with the screen open.
  - Remove the `obzvon_lock_sweep_loop_error` mention.

- [ ] **Step 6 — System spec `docs/call/system/batch-list.md`.**
  - "Obzvon-lock gate" §: the self-heal claim is now backed by an actual re-render on the same entry.
  - `contact_button_style` / icon §: base = 1-based position number; ad badge = plain `📣` persisting per list (drop the `not is_processed` clause + `icon_custom_emoji_id`).
  - The reworded toast.
  - Remove the `📱` marker mention or point it at the shared `phone_block`.

- [ ] **Step 7 — System specs: phone markers + custom-emoji removal.** In `docs/potential/system/main-card.md` and the обзвон card system spec that documents `phone_block` (`docs/call/system/contact-phones.md` / `docs/call/system/batch-list.md` — grep `phone_block`/`📱`): phone marks render `📣` (Telegram) / `💬` (WhatsApp) as plain clickable emoji from `libs/common/channel_icons.py` via the shared `phone_block.format_phone_markers`; `formatting.py` no longer duplicates marker logic (now clickable, order star→💬→📣); `libs/telegram/custom_emoji.py` deleted; `Channel.icon_emoji_id` → `Channel.icon`.

- [ ] **Step 8 — Logging-events registry.** Add `scheduled_job_failed` (`job_id`, `exc_info`) to the ROOT registry `docs/logging-events.md` (scheduler is a `main.py`/`libs` concern, not potential-specific); note the new `entered_state_on` field on `obzvon_lock_recomputed` where that event is documented (`docs/potential/system/obzvon-gate.md`); remove `obzvon_lock_sweep_loop_error` from `obzvon-gate.md`.

- [ ] **Step 9 — Run the docs drift-locks + the full call/libs/potential suite.**

Run: `pytest tests/libs/docs/ -q` (Cyrillic-outside-RU/UZ-table drift-lock)
Then: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS — no Cyrillic outside the RU/UZ tables; suite green.

- [ ] **Step 10 — Regenerate the in-bot assistant skills (manager specs → Skills).**

Run: `bash setup_qa_assistant.sh`
Expected: idempotent regeneration of `qa-assistant/.claude/skills/<project>-<feature>/SKILL.md` from the updated flat manager specs (never `system/`). Verify `git status` shows only expected skill diffs.

- [ ] **Step 11 — Commit.**

```bash
git add docs/ qa-assistant/
git commit -m "docs(obzvon): spec sync — grace, instant repaint, APScheduler, numbers + 📣/💬 icons

Co-Authored-By: Claude Opus 4.8 (1M context) <noreply@anthropic.com>"
```

---

## Final verification (before handoff to Post-work)

- [ ] **Full default suite green.**

Run: `pytest tests/call_bot/ tests/libs/ tests/potential/ -q`
Expected: PASS (~15s). Note: the `call_bot_db` xdist group is pre-existingly flaky in parallel — re-run a failing DB test alone to confirm.

- [ ] **App boots (lifespan + scheduler).**

Run: `python -c "import main, scheduled_jobs; from libs.scheduler.scheduler import create_scheduler, register; from scheduled_jobs import all_jobs; s=create_scheduler(); register(s, all_jobs(app=object())); print('jobs:', [j.id for j in s.get_jobs()])"`
Expected: `jobs: ['obzvon-lock-sweep']`.

- [ ] **Tree clean, ahead of `main`.**

Run: `git status && git log --oneline main..HEAD`
Expected: clean tree; 7 phase commits (A–G).

Then `/clear` and start Post-work (`/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`) per `.claude/rules/development-plan.md`.

---

## Self-review (run against the design)

**Spec coverage (design §0 parts → tasks):** A→Task A · B→Task B · C→Task C · D→Task D · E (numbers)→Task D · F (badge + markers + delete custom emoji + channel field)→Tasks D+E · toast→Task F · spec sync §10→Task G. All covered.

**Design-stated tests (§13) → plan steps:** unit verdict grace + `<` boundary (A1) · service latest-event-date fakeredis (A5) · recompute_and_rerender flip-only + cold-cache + ordering (B1, B6, B10) · scheduler engine + 00:01 drift-lock (C2, C5) · render numbers + persistent plain badge + contiguity (D2) · phone markers `📣`/`💬` clickable + reuse + drift-lock (E1, E4, E7) · E2E badge-persist (D6). The full midnight-flip-with-screen-open E2E from §13 is covered structurally by the sweep flip-only tests (B4) + the `make_obzvon_rerender` guard test (B10); a heavier freezegun E2E is OPTIONAL and may be added in Post-work if time permits — noted, not silently dropped.

**Discrepancies surfaced + handled:** 3rd custom-emoji call site (`ad_telegram/channel.py`) → Task E5; `formatting`≠`phone_block` divergence → Task E4 (intended clickable + reorder, documented in G7); sweep "byte-identical" vs flip-only → reconciled in Task B (flip-only wins, tests updated); deleted `_seconds_until` tests → Task C8.

**Placeholder scan:** none — every code/test step shows the actual content.

**Type/name consistency:** `compute_gate_verdict(row, today, entered_state_on)`, `recompute_and_rerender(tid, *, gate, rerender) -> bool`, `make_obzvon_rerender(*, bot, session, call_state, settings)`, `fire_and_forget_recompute(gate, tid, rerender=None)`, `ScheduledJob`/`create_scheduler`/`register`/`all_jobs`, `TELEGRAM_ICON`/`WHATSAPP_ICON`, `format_phone_markers(phone, *, show_star)`, `Channel.icon` — used consistently across all tasks.
