# Obzvon list — yesterday-grace + re-render fix + APScheduler + icon/number cleanup — Design

Status: DESIGN (brainstorming complete, awaiting Plan)
Date: 2026-06-09
Cycle: Design → Plan → Execute → Post-work (per `CLAUDE.md`)

## 0. Overview — what ships in this phase

SIX connected changes plus one toast reword, ALL on the обзвон-list surface, in one feature. Three are the discipline-gate (A–C); three are obzvon-list icon/label fixes (D–F):
- **Part A — grace:** a girl who became a problem **today** no longer reds обзвон today (only from the next Tashkent day).
- **Part B — bug fix:** обзвон repaints the right colour the moment the lock flips, not only on the next entry / nightly sweep.
- **Part C — scheduler:** the nightly recheck moves from a hand-rolled `asyncio.sleep` loop to APScheduler (foundation for future timed features).
- **Part D — ad badge persists:** the Telegram-ad badge stays for the whole current list (until 🔄 Новый список rebuilds it), instead of flipping to the ordinary icon the moment an итог is chosen.
- **Part E — base contacts numbered:** ordinary (database) contacts show their position number instead of the `📇` icon; numbering is continuous after the ad-lead slots (2 ad leads ⇒ base = 3, 4, 5…).
- **Part F — one channel→icon convention `📣`/`💬` everywhere + drop custom emoji + unify markers:** Telegram = **`📣`** EVERYWHERE (the обзвон-list ad-lead badge AND the phone-capability marker in BOTH cards, replacing the old `📱`); WhatsApp = **`💬`** everywhere (the phone marker today, and the future WhatsApp-ad badge). One icon per channel, used for both "lead came from this channel's ad" and "number is reachable on this channel". Single source of truth: a tiny `libs/common/channel_icons.py` (`TELEGRAM_ICON="📣"`, `WHATSAPP_ICON="💬"`) replaces `libs/telegram/custom_emoji.py` (deleted). DRY: the duplicated phone-marker renderer in `potential/.../formatting.py` is dropped in favour of the shared `libs/.../phone_block.py` renderer (which already builds the clickable `⭐/💬/📱` markers for both cards).
- **Toast reword:** the red-button popup text becomes clearer (see §8).

This is a sizeable, coherent phase (touches `call_bot` + `potential` + `libs` + `main.py` + a new scheduler). Parts are independent enough to land as separate TDD task groups in the Plan.

## 1. Background a fresh reader needs

The **obzvon-lock gate** locks a trainee's WHOLE обзвон (all buttons red, every tap toast-blocked) whenever ANY girl in her Потенциальные roster is `fresh` / `idle` / `overdue`, and unlocks when the roster is clean. Mechanics:
- The lock is a single bool cached in Redis (`call:obzvon_lock:{tid}`, `"1"`/`"0"`, 2-day TTL, `RedisObzvonLock`).
- The обзвон render reads that cached bool O(1) (`is_obzvon_locked`) and NEVER folds on the UI path.
- The heavy fold (`recompute`, in `ObzvonGateService`) runs in the background on obzvon entry / pipeline entry / nightly, writes the bool, and is **fail-open** on a Redis/DB blip (keeps the previous flag).
- The per-contact verdict is `compute_gate_verdict(row, today) → "idle"|"overdue"|"fresh"|"clean"`; locked = any girl is bad.
- `call_bot` consumes the gate ONLY via the libs Protocol `ObzvonGateReader` (no `call_bot → potential` import).
Current behaviour: `docs/potential/system/obzvon-gate.md`, `docs/call/batch-list.md` §8, `docs/call/system/batch-list.md`.

## 2. Problem

The gate reds обзвон **same-day**: a girl added to Потенциальные today (or who became idle today) locks обзвон immediately, nagging the manager on the very day she got the work. Owner rule: **обзвон reds only when the problem has persisted since at least yesterday (Tashkent).** A problem that arose **today** gets a grace until the next Tashkent midnight.

While verifying this we found a pre-existing bug (Part B): обзвон can show a **stale colour** (red when the roster is already clean, or blue when it is dirty) because the entry render reads the cache but never repaints after the background recompute flips it.

The icon/number changes (D–F) are unrelated UX cleanups on the same list surface, bundled per the owner's request.

## 3. Decisions locked in brainstorming (each confirmed against code)

### Grace logic (Part A)
1. **`overdue` is already correct — do NOT touch it.** `track_days_to_event = (due_date − today).days`, red iff `< 0`; due today → `0` → clean, due yesterday → `−1` → red. `today = business_today()` (Tashkent). It already means "yesterday or earlier".
2. **Only `fresh` and `idle` need the grace.** `compute_priority_group` gives `PriorityGroup.NEW → fresh` and `PriorityGroup.IDLE → idle`; today neither checks any date.
3. **Unified rule:** `fresh` / `idle` are red **only if the girl entered that state before today (Tashkent)**. Entered today → `clean` (grace), red at the next Tashkent midnight.
4. **The signal is the date of the girl's LATEST event** — `max(created_at)` over her `candidate_events`, converted to the Tashkent date. NOT `pipeline_added_at`: `reassign` writes a today-dated `CONTACT_REASSIGNED` event but does NOT re-stamp `pipeline_added_at`, so a reassigned girl would falsely red on the denormalised column. The latest-event date is correct for every entry path (add / re-add / reassign / action-close).
5. **Re-entry & reassign get the grace (Variant A).** Confirmed in code: `return_to_queue` writes `CONTACT_RETURNED_TO_QUEUE` (today); a re-add from обзвон writes `ADDED_TO_PIPELINE` (today); `reassign` writes `CONTACT_REASSIGNED` (today). So a girl re-entering / reassigned today has her latest event dated today → grace; a girl re-added 2 days ago and never worked → latest event 2 days old → red. (`compute_is_fresh_cycle` sets `is_fresh=True` on every `ADDED_TO_PIPELINE`, so a re-add from обзвон is fresh again — the grace then keys off that event's date.)
6. **`idle` is event-driven, never date-driven.** A track never auto-expires by date — `state.kind` is set only by events; the three `now` uses in the fold (`other.py:191`, `period.py:134`, `period.py:252`) only fill display counters under `if kind == ...ACTIVE`, never flip the kind. So "became idle today" = the manager closed the last action today, captured exactly by the latest-event date.

### Scheduler (Part C)
7. **The nightly sweep is correctness-critical when a manager sits on the обзвон list overnight without leaving** (no re-entry ⇒ no on-entry recompute), so the cron must be reliable.
8. **Adopt APScheduler** (`AsyncIOScheduler`, in-process, memory jobstore) as the project's scheduling foundation. It is NOT a message broker, so it does not break the `CLAUDE.md` stack-lock; `taskiq` / `celery` / `arq` are rejected (they need a broker).
9. **Time = 00:01 Tashkent** (one-minute buffer past midnight) so the Tashkent date has definitively rolled over before recompute.

## 4. Part A — verdict logic (the grace)

`compute_gate_verdict` gains the girl's latest-event date and applies the grace in the two state branches; `overdue` stays byte-for-byte.

```python
# potential/services/track_state/gate_verdict.py
def compute_gate_verdict(
    row: CandidateRow, today: date, entered_state_on: date
) -> GateVerdict:
    group = row.priority_group
    if group == PriorityGroup.NEW:
        return "fresh" if entered_state_on < today else "clean"
    if group == PriorityGroup.IDLE:
        return "idle" if entered_state_on < today else "clean"
    if min_open_action_days(row, today) < 0:
        return "overdue"
    return "clean"
```

`entered_state_on` is computed in the service from the events already loaded for the fold (no extra query):
```python
# potential/services/obzvon_gate_service.py :: _verdict_for
last_event = max((e.created_at for e in events), default=None)
entered_state_on = last_event.astimezone(TASHKENT).date() if last_event else today
return compute_gate_verdict(row, today, entered_state_on)
```

- **No-events edge:** a roster girl always has ≥1 event (`pipeline_added_at IS NOT NULL` ⇒ an `ADDED_TO_PIPELINE` exists), but defensively `default=None` → `entered_state_on = today` → `fresh`/`idle` collapse to `clean` (a girl with no history can never lock; consistent with the existing corrupt-row drop). `overdue` is unaffected (it needs an active track with a date).
- **Unchanged helpers:** `min_open_action_days`, `track_days_to_event`, `compute_priority_group`, `compute_is_fresh_cycle`. The ONLY caller of `compute_gate_verdict` is the gate (`gate_verdict.py` + `obzvon_gate_service.py`), so the signature change is local and safe.
- **Cost:** one `max()` over an already-loaded list + one tz conversion per roster girl, inside the background `recompute` — zero effect on the render path (the render reads the cached bool).

## 5. Part B — stale-colour bug fix (re-render on flag change)

### The bug
The обзвон entry render reads the **cached** lock and never repaints after the background `recompute` flips it. So the keyboard colour is stale until the next entry or the nightly sweep.
- **Root cause:** `fire_and_forget_recompute` (`call_bot/features/trainee/gate_recompute.py`) only updates the Redis flag; its done-callback logs errors and does NOT re-render. Only the nightly sweep re-renders (`main.py::_run_lock_sweep_once` builds a `rerender` closure → `render_batch_list(locked=...)`).
- **Three entry points all have it** — each reads the cached flag, renders, and fires a bare recompute: `/start` (`handle_cmd_start`, `start.py`), tab-switch to обзвон (`TabRenderCoordinator._render_obzvon` → `_fetch_batch`), back-to-list (`handle_on_back`).
- **Manifestation 1 (reported):** roster clean but cache still `true` → buttons stay RED; taps still work because the action handlers (`batch.py`, `card.py`, `add_contact.py`) re-read the live (now-false) flag → stale **colour** only.
- **Manifestation 2:** cold cache (`get` → `None` → unlocked) → first-ever entry paints BLUE even if the roster is dirty, until a later render.
- **Aggravator (acceptable):** `recompute` is fail-open (a Redis/DB blip keeps the previous flag, `error-handling.md §5`); then `new == previous` ⇒ no re-render ⇒ a stale colour persists until a successful recompute (logged to the error topic). This is the documented degradation, not made worse here.
- **Ruled out (audited, NOT bugs):** `RedisObzvonLock` serialization is correct (`set "1"/"0"`; `get` returns `raw == "1"`, so `"0"` → `False`, no `bool("0")` trap); per-tap lock checks are consistent with the cache; recompute IS fired on every entry path.

### The fix (one mechanism, covers both colour directions)
Make the on-entry recompute **re-render the обзвон list when the flag changes**, exactly like the nightly sweep already does.
- **Shared unit** `recompute_and_rerender(tid, gate, rerender)` in `call_bot/services/lock_sweep.py`: read the previous flag, call `gate.recompute`, and call `rerender(tid, new_flag)` ONLY if `new_flag != previous`. Used by BOTH the nightly sweep AND the three entry points.
- **`rerender` is a shared closure** that reuses the existing guard `obzvon_list_rerender_target` (re-render only when the trainee is on the обзвон list with a live main message — never clobber a card or another tab) + `render_batch_list(locked=...)`. It currently lives only inside `main.py::_run_lock_sweep_once`; extract a factory `make_obzvon_rerender(bot, session, call_state, settings)` (in `lock_sweep.py`) so the sweep and the entry paths build the same closure.
- **Threading the deps — `rerender` is OPTIONAL.** Signature becomes `fire_and_forget_recompute(gate, telegram_id, rerender=None)`: if `rerender` is given, the task calls `recompute_and_rerender`; if `None`, it just recomputes (today's behaviour). WHY optional: the THREE obzvon-entry callers (`start.py`, `_render_obzvon`, `handle_on_back`) have `bot`/`session`/`call_state`/`settings` injected and build + pass the closure (via the factory); the TWO pipeline-entry callers (`disposition_service`, `contact_form_service`) have ONLY `gate` (webhook/disposition context, no render deps) and pass nothing — their flip repaints on the trainee's next obzvon entry. So pipeline-entry files are NOT touched (the default keeps them compiling). The strong-ref set + done-callback + `_drain_all_renders` wiring is unchanged.
- **Ordering (critical):** on entry, fire `recompute_and_rerender` AFTER the entry render has saved `main_msg_id` and set the обзвон tab, so the rerender guard reads the post-render session. Today the tab-switch (`_render_obzvon`) fires recompute BEFORE `_fetch_batch` — move it to after the switch completes. `/start` (`start.py`) and `handle_on_back` (`batch.py`) already fire after their render; just pass the `rerender`.
- **Rejected alternative:** `await recompute` before the entry render (first paint correct, no flash) — rejected because it puts the bounded fold on the trainee's ≤500ms critical path.

Effect: where the flag just flipped, the manager sees a brief red→blue (or blue→red) repaint within ~1s of entry; otherwise the cached colour is already right and nothing re-renders.

## 6. Part C — scheduler (APScheduler), three layers

Engine shared, schedules central, lifespan thin.

### 6.1 Engine — `libs/scheduler/scheduler.py` (generic, project-agnostic)
No imports of any feature project (keeps the dependency direction `projects → libs`).
```python
@dataclass(frozen=True, slots=True)
class ScheduledJob:
    id: str
    func: Callable[..., Awaitable[None]]
    trigger: CronTrigger
    args: tuple[object, ...] = ()
    misfire_grace_time: int = 3600
    coalesce: bool = True
    max_instances: int = 1

def create_scheduler() -> AsyncIOScheduler:
    return AsyncIOScheduler(timezone=TASHKENT)   # libs/common/timezone.TASHKENT

def register(scheduler: AsyncIOScheduler, jobs: Iterable[ScheduledJob]) -> None:
    for j in jobs:
        scheduler.add_job(j.func, trigger=j.trigger, args=j.args, id=j.id,
                          misfire_grace_time=j.misfire_grace_time,
                          coalesce=j.coalesce, max_instances=j.max_instances)
```
The engine ALSO attaches an error listener so a crashing job surfaces (APScheduler swallows job exceptions by default): `scheduler.add_listener(_log_job_error, EVENT_JOB_ERROR)` where `_log_job_error(event)` does `logger.error("scheduled_job_failed", job_id=event.job_id, exc_info=event.exception)` → error topic (replaces the old `obzvon_lock_sweep_loop_error`).

### 6.2 Schedules — ONE root file `scheduled_jobs.py` (beside `main.py`)
The single place that knows every project's timed jobs. It is the composition root — allowed to import any project (exactly as `main.py` already imports `call_bot` + `potential`). NOT in `libs/` (would force `libs → call_bot`), NOT scattered per project. A future timed feature = one more `ScheduledJob` here.
```python
def all_jobs(app: FastAPI) -> list[ScheduledJob]:
    return [
        ScheduledJob(
            id="obzvon-lock-sweep",
            func=_run_lock_sweep_once,      # opens a container, lists trainees, runs the sweep
            trigger=CronTrigger(hour=0, minute=1, timezone=TASHKENT),
            args=(app,),
        ),
        # future: ScheduledJob(id="...", trigger=CronTrigger(...), ...)
    ]
```
`_run_lock_sweep_once(app)` (open a request-scope container, list active trainees, build the shared `rerender` via the §5 factory, call `call_bot/services/lock_sweep.run_lock_sweep`) **moves from `main.py` into `scheduled_jobs.py`** and imports `run_lock_sweep` + `make_obzvon_rerender` from `call_bot`. `main.py` no longer owns it.

### 6.3 Lifespan — thin (`main.py`)
Delete the hand-rolled loop: `_seconds_until_tashkent_midnight`, `_lock_sweep_forever`, `_on_sweep_task_done`, the `asyncio.create_task(... name="obzvon-lock-sweep")` wiring + its shutdown cancel block. Wire the scheduler at the SAME lifespan point the old sweep task started — **after `dp.emit_startup()`** (the container + bot + routers are ready, since the job opens a request-scope container).
```python
# startup, AFTER dp.emit_startup()
scheduler = create_scheduler()
register(scheduler, all_jobs(app))
scheduler.start()
app.state.scheduler = scheduler
# shutdown (own try/except per main.md)
scheduler = getattr(app.state, "scheduler", None)
if scheduler is not None:
    scheduler.shutdown(wait=False)
```
`misfire_grace_time=3600` + `coalesce=True`: if the process was busy/restarting across 00:01, the sweep still fires once within the hour (the on-entry recompute is the other safety net). `max_instances=1`: never overlap two sweeps. Single process / single worker (`main.md`) ⇒ exactly one scheduler. In-process ⇒ full access to the Dishka container + Redis session + Bot (unlike OS cron).

## 7. Parts D + E + F — обзвон-list icon & number

All three live in ONE render function, `call_bot/features/trainee/render_batch.py` (`build_batch_keyboard`, per-contact loop ~line 86-105). The fresh-ad set (`fresh_ad_ids`) and ordering are unchanged.

**Part D — the Telegram badge persists until the list is rebuilt.** Today the badge condition is `cid in fresh_ad_ids AND not is_processed(state)`, so the icon flips to the ordinary one the moment an итог is chosen, even though the same list is still on screen. Drop the `not is_processed(state)` clause: the badge shows for `cid in fresh_ad_ids` for the whole current list. `fresh_ad_ids` is the per-list Redis set (`is_ad_source AND ad_first_called_at IS NULL` at build time, stored together with the batch), so on the NEXT 🔄 Новый список / rebuild a now-called lead is recomputed out → becomes an ordinary numbered contact. A trash итог still keeps `📣` (icon persists; colour goes red).

**Part E — ordinary (database) contacts show a position number, not `📇`.** Re-introduces numbering (previously removed), continuous after the ad-lead slots. The number is the contact's 1-based position in the rendered batch order. Ad leads are always a **contiguous prefix** (verified: `resume_batch` returns `fresh_ad + rest + added`; `assign_priority_batch` puts ad leads first), so base numbers are a clean tail with no gaps. Shown ONLY for non-ad contacts; ad-lead slots show `📣`.
- 2 ad leads + 3 base → `[📣] [📣] [3] [4] [5]`.
- 0 ad leads + 5 base → `[1] [2] [3] [4] [5]`.
- Max 10 per list ⇒ numbers `1`–`10` (two-char `10` renders fine as button text).
- Colour still reflects итог for both ad and base buttons.

**Part F — one channel→icon convention everywhere + drop custom emoji + DRY the phone markers.**

Convention: **Telegram = `📣`, WhatsApp = `💬`**, used for BOTH meanings — "lead from this channel's ad" and "number reachable on this channel". Single source of truth: NEW `libs/common/channel_icons.py` with `TELEGRAM_ICON = "📣"` and `WHATSAPP_ICON = "💬"`. Every call site imports these constants — no inline emoji literal repeated across files.

In the обзвон list, the ad-lead badge is `TELEGRAM_ICON` plain text (drop `icon_custom_emoji_id=TELEGRAM_EMOJI_ID` + `text=" "`). Net per-contact render rule (replaces the current `if cid in fresh_ad_ids and not is_processed`):
```text
for i, cid in enumerate(batch):
    if cid in fresh_ad_ids:                              # Part D: no is_processed check
        → text = TELEGRAM_ICON, style = _style(state)    # Part F: plain 📣, not custom
    else:
        → text = str(i + 1), style = _style(state)       # Part E: position number
```

The custom emoji `libs/telegram/custom_emoji.py` (`TELEGRAM_EMOJI_ID`, `WHATSAPP_EMOJI_ID`, `custom_emoji_tag()`) is used in exactly TWO places (grep-verified):
1. `call_bot/features/trainee/render_batch.py` — the обзвон ad badge (→ `TELEGRAM_ICON`, above).
2. `potential/features/potential_pipeline/render/formatting.py:~250` — a per-phone marker renderer (`has_telegram` → `custom_emoji_tag(TELEGRAM_EMOJI_ID, "📱")`, `has_whatsapp` → `custom_emoji_tag(WHATSAPP_EMOJI_ID, "💬")`) — these are PHONE-capability marks, and this code DUPLICATES `libs/.../phone_block.py::_markers`, which already renders the same `⭐/💬/📱` markers as clickable plain emoji for BOTH the обзвон and Потенциальные cards.

Fixes (DRY + convention):
- `libs/.../phone_block.py::_markers` — switch its Telegram marker `📱` → `TELEGRAM_ICON` (`📣`); keep `💬` as `WHATSAPP_ICON`; keep the clickable `<a href=…>` wrappers. This is the SHARED renderer for both cards, so both cards' phone marks become `📣`/`💬` in one edit.
- `potential/.../formatting.py` — STOP duplicating the marker logic; reuse the shared `phone_block` marker renderer (expose `format_phone_markers(phone) -> str` from `phone_block.py` if its numbered-list format needs only the suffix). Drops the custom-emoji path entirely.
- DELETE `libs/telegram/custom_emoji.py` + its tests (now unused).

Result: Telegram is `📣` and WhatsApp is `💬` on the обзвон ad badge AND every card phone line, defined ONCE in `libs/common/channel_icons.py`, with ONE marker renderer (`phone_block`). Forward-looking: when ad_whatsapp ships a WhatsApp-ad badge, it uses `WHATSAPP_ICON` (`💬`) — consistent for free. WHY drop custom emoji: the ids point to a premium custom-emoji set the bot must own; plain unicode renders identically for everyone and removes the dependency.

## 8. Toast reword

The toast shown when the manager taps ANY red button while обзвон is locked (contact / `➕ Добавить анкету` / `🔄 Новый список`) is reworded. One template method (`call_bot/features/trainee/templates/batch_list.py :: obzvon_locked()`), both languages, same string for all three buttons.

| | Old | New |
|---|---|---|
| RU | `🔒 Сначала назначь действия в Потенциальных` | `⚠️ В Потенциальных есть девушки без задачи. Назначь действие — и обзвон разблокируется` |
| UZ | `🔒 Avval Potensiallarda harakatlarni tayinlang` | `⚠️ Potensiallarda vazifasiz qizlar bor. Harakat tayinlang — qo'ng'iroq ochiladi` |

Emoji `🔒` → `⚠️`. The UZ is the proposed pairing for the chosen RU — confirm verbatim with the owner before shipping. The existing `obzvon_locked()` UZ-branch test updates to the new string.

For reference, the other обзвон-list strings are NOT changing: header `📋 Контакты для обзвона (X/Y обработано):`, empty `✅ Нет контактов для обзвона. Все контакты обработаны!`, unprocessed-guard `⚠️ Сначала обработай все контакты`.

## 9. File map

| File | Change | Part |
|---|---|---|
| `potential/services/track_state/gate_verdict.py` | `compute_gate_verdict` gains `entered_state_on: date`; grace in NEW/IDLE branches | A |
| `potential/services/obzvon_gate_service.py` | `_verdict_for` computes the latest-event Tashkent date and passes it; import `TASHKENT` | A |
| `call_bot/services/lock_sweep.py` | NEW shared `recompute_and_rerender(tid, gate, rerender)` + `make_obzvon_rerender(...)` factory (the closure moved from `main.py`); reused by sweep + entries | B |
| `call_bot/features/trainee/gate_recompute.py` | `fire_and_forget_recompute(gate, tid, rerender=None)` — re-renders on flag change when `rerender` given (via the shared unit) | B |
| `call_bot/services/tab_render_coordinator.py` | fire recompute-and-rerender AFTER the switch render saves session; build + pass the rerender closure | B |
| `call_bot/features/trainee/handlers/start.py` | `/start` builds + passes the rerender closure | B |
| `call_bot/features/trainee/handlers/batch.py` | `handle_on_back` builds + passes the rerender closure | B |
| `call_bot/services/disposition_service.py`, `call_bot/services/contact_form_service.py` | UNCHANGED — pipeline-entry recompute keeps `rerender=None` (no render deps; repaints on next obzvon entry) | B |
| `call_bot/features/trainee/render_batch.py` | Part D: drop `not is_processed`. Part E: base → `str(i+1)`. Part F: ad badge → `TELEGRAM_ICON` (`📣`) plain text | D, E, F |
| `libs/common/channel_icons.py` | Part F: NEW — `TELEGRAM_ICON="📣"`, `WHATSAPP_ICON="💬"` (single source of truth, replaces `custom_emoji.py`) | F |
| `libs/templates/phone_block.py` | Part F: `_markers` Telegram `📱`→`TELEGRAM_ICON` (`📣`), WhatsApp → `WHATSAPP_ICON`; expose a shared marker fn; clickable links kept. Shared by BOTH cards | F |
| `potential/features/potential_pipeline/render/formatting.py` | Part F: drop the duplicated custom-emoji marker code; reuse the shared `phone_block` marker renderer | F |
| `libs/telegram/custom_emoji.py` | Part F: DELETE (unused after both call sites switch) | F |
| `call_bot/features/trainee/templates/batch_list.py` | `obzvon_locked()` toast reworded (RU/UZ, `🔒`→`⚠️`) — §8 | toast |
| `libs/scheduler/scheduler.py` | NEW engine: `ScheduledJob`, `create_scheduler()`, `register()`, `EVENT_JOB_ERROR` listener (no project imports) | C |
| `scheduled_jobs.py` (repo root) | NEW central registry: `all_jobs(app)` + `_run_lock_sweep_once` (moved from `main.py`) | C |
| `main.py` | lifespan: `create_scheduler()` + `register(all_jobs())` + start/shutdown after `dp.emit_startup()`; delete the hand-rolled midnight loop | C |
| `pyproject.toml` | add `apscheduler` dependency | C |

No DB migration (reuses `candidate_events.created_at`). No new Redis key. No new Protocol. `overdue` untouched.

## 10. Behaviour change & spec impact

1. **Intended behaviour change (Part A) → manager spec.** `docs/call/batch-list.md` §8 "not moving" paragraph currently locks a fresh/just-returned girl **immediately**; Part A makes `fresh`/`idle` lock only from the **next** Tashkent day. Deliberate (owner-requested), not a regression.
2. **`overdue` — no change.** §8 already says "due today is fine, past locks" — kept verbatim.
3. **Part B is NOT a break — it fulfils a documented promise.** `docs/call/system/batch-list.md` already claims the entry recompute "self-heals (fix in Потенциальные → switch to Обзвон → unlocked)" and `docs/call/batch-list.md` §8 says "the call list unlocks on its own"; the code under-delivered (no repaint). Part B makes it literally true on the SAME entry.
4. **Part C scheduler — invisible to the manager.** §8 "re-checked once every night… at midnight" stays true (00:01). Only system specs change.
5. **Parts D/E/F — visible UX change.** Ad badge `📣` persists per list; base contacts numbered; Telegram/WhatsApp icons are plain `📣`/`💬`.

**Tests asserting OLD behaviour MUST be updated (expected):** "fresh/idle locks same-day", "entry does not re-render" (`test_obzvon_entry_locked.py`, `test_gate_recompute.py`, parts of `test_obzvon_gate_service.py`), and the `📱`/`📇` icon assertions in the batch-render tests.

### Spec-file checklist — EVERY file to edit (finalised as Execute's LAST task, 100% match to shipped code)
Manager specs (clean prose + RU/UZ tables + mock-ups; NO code):
- `docs/call/batch-list.md` — (a) §8 grace reword (fresh/idle lock only ≥ yesterday; overdue unchanged); (b) the icon mock-ups: ordinary contacts now show **numbers** (3,4,5…), ad leads show `📣` and the badge persists until 🔄; (c) the frontmatter `description` mentions "the 📇 card icon" → update to numbers; (d) the `## Все строки (RU / UZ)` table → new toast pair; (e) "unlocks on its own / colours return to normal" now happens on the same entry.
- `docs/call/tabs.md` — switching to Обзвон now repaints the lock state immediately (one line; check whether it currently implies a delay).
- `docs/call/obzvon-guide.md` — grep for `📇` / `📱` / numbering; update any icon mention to numbers + `📣`.
- Card phone markers (Part F) — the Telegram phone marker `📱` → `📣` on BOTH cards (shared `phone_block`), WhatsApp stays `💬`. Update every manager spec whose mock-ups show a phone line with markers: `docs/potential/main-card.md` (+ `docs/potential/list.md` if it shows them) AND the обзвон card spec under `docs/call/` (grep `📱` in the card / phone-block mock-ups). Note in the spec that `📣`/`💬` now mean BOTH "ad lead from this channel" and "number reachable on this channel".

System specs (technical, `system/`):
- `docs/potential/system/obzvon-gate.md` — verdict gated by `entered_state_on < business_today()` (Tashkent date of `max(created_at)`) + signal rationale (why not `pipeline_added_at`); re-render contract (entry recompute repaints on flag change via shared `recompute_and_rerender`, guarded by `obzvon_list_rerender_target`); scheduler section rewritten (`_lock_sweep_forever` → APScheduler engine `libs/scheduler/` + root `scheduled_jobs.py`, cron 00:01 Asia/Tashkent, misfire 3600, coalesce, `max_instances=1`, `EVENT_JOB_ERROR` listener); edge table (re-entry, reassign-while-idle, no-events default, midnight flip with screen open).
- `docs/call/system/batch-list.md` — (a) "Obzvon-lock gate" §: the self-heal claim now backed by an actual re-render; (b) `contact_button_style` / icon section: base = position number, ad badge = plain `📣` persisting per list (drop the `not is_processed` clause + `icon_custom_emoji_id`); (c) the reworded toast.
- `docs/potential/system/main-card.md` (+ the обзвон card system spec under `docs/call/system/` that documents `phone_block`) — phone markers render `📣` (Telegram) / `💬` (WhatsApp) as plain clickable emoji from `libs/common/channel_icons.py` via the shared `phone_block` renderer; `formatting.py` no longer duplicates marker logic; `libs/telegram/custom_emoji.py` deleted.
- Logging-events registry (`docs/<project>/system/logging-events.md`) — add `scheduled_job_failed`, remove `obzvon_lock_sweep_loop_error`; note the new `entered_state_on` field on `obzvon_lock_recomputed`.

NOTE on the `📱` drift-lock: scope it to the marker/badge PATHS only — `📱` legitimately remains in the unrelated `batch_list.py` "📱 Введите номер телефона" phone-input prompt, which is NOT a channel marker and stays.

No new RU/UZ on-screen strings beyond the reworded toast (numbers + `📣` / `💬` carry no language). The toast UZ is sourced verbatim from the shipped `obzvon_locked()` `_t(...)` after Execute.

## 11. Pre-mortem / edge cases

- **Don't regress the sweep.** The shared `recompute_and_rerender` + `make_obzvon_rerender` extraction must keep the nightly sweep byte-identical — `test_lock_sweep.py` stays green; the sweep keeps the `obzvon_list_rerender_target` guard.
- **No flicker on normal entry.** Re-render ONLY when the flag changed (`new != previous`); a same-value recompute must not edit the message.
- **Ordering race (Part B).** Fire `recompute_and_rerender` AFTER the entry render saved `main_msg_id` + set the обзвон tab; else the guard reads a stale session and no-ops (or edits the wrong surface). Covered by an entry-ordering test.
- **Never clobber a card / other tab.** Keep `obzvon_list_rerender_target` on every re-render path (it returns None unless on the обзвон LIST with a live main message).
- **Reassign resets the grace (by design).** A reassigned long-stale fresh/idle girl writes a today event ⇒ latest date = today ⇒ graced one day for the receiving manager. Variant A (owner-approved) — note so it is not "fixed".
- **`overdue` + `fresh`/`idle` never co-occur** for one girl (NEW/IDLE have no active track; overdue needs one).
- **APScheduler restart.** Memory jobstore ⇒ the job re-registers from code on boot; a restart spanning 00:01 is covered by `misfire_grace_time=3600` + the on-entry recompute. Scheduler started AFTER `dp.emit_startup()` (container ready before the job can fire).
- **APScheduler job crash** is surfaced by the `EVENT_JOB_ERROR` listener → error topic (replaces the old loop's except).
- **Number contiguity (Part E)** relies on ad leads being a prefix of `batch` — verified in `resume_batch`/`assign_priority_batch`; add an assertion-style test so a future ordering change can't silently break numbering.
- **Timezone.** Both `today` and the event date are Tashkent (`business_today()`, `.astimezone(TASHKENT)`), per `.claude/rules/timezone.md`. An event at 23:30 UTC is already the next Tashkent day.
- **`phone_block` is SHARED by both cards (Part F).** Changing its Telegram marker `📱→📣` repaints the phone line on the обзвон card AND the Потенциальные card — intended (one convention). Keep `test_phone_block` green; the clickable `<a href>` wrappers must stay (only the emoji literal changes). `📣`/`💬` come from `libs/common/channel_icons.py` — no inline emoji literal anywhere (drift-locked).

## 12. Logging

Per `.claude/rules/logging.md` every changed path emits structlog; behaviour capture (buttons/popups) is inherited from `BehaviourLogMiddleware` — handlers add only business events.
- **Part A:** `obzvon_lock_recomputed` already carries `reason` (= verdict) + `bad_contact_id`; a today-entered girl now yields `reason="clean"`. ADD `entered_state_on` (iso) for the locking girl so a grace/red decision is reconstructable. No new event name.
- **Part B:** the re-render rides the existing render path; no new event. The recompute keeps `obzvon_lock_recomputed` / `obzvon_lock_recompute_failed`.
- **Part C:** the sweep keeps `obzvon_lock_sweep_started` / `_completed`. The removed `_lock_sweep_forever` error log is REPLACED by the engine's `EVENT_JOB_ERROR` listener → `scheduled_job_failed` (`job_id`, exc_info) → error topic. (Update the logging-events registry: add `scheduled_job_failed`, remove `obzvon_lock_sweep_loop_error`.)
- **Parts D/E/F + toast:** pure render/string changes — no new events (behaviour capture covers the taps/popups).
Drift-locks (`test_obzvon_gate_logging.py`) for `*_started`/`*_completed` stay; adjust the loop-error assertion to the new listener event.

## 13. Testing

- **Unit — `compute_gate_verdict`** (pure, parametrised): fresh entered yesterday → `fresh`; fresh entered today → `clean`; idle entered yesterday → `idle`; idle entered today → `clean`; overdue due yesterday → `overdue` (unchanged); active due today → `clean`; no-events default → `clean`. Mutation-checked on the `<` boundary.
- **Service — `ObzvonGateService`** (fakeredis): girl whose latest event is today → `is_obzvon_locked` False; latest event yesterday → True; reassign-today girl → not locked.
- **Re-render (Part B)** — `recompute_and_rerender`: locked→unlocked repaints blue; `new == previous` → no edit; cold cache (None→unlocked) then dirty roster → flips to locked → repaints red. Entry-ordering test: rerender reads the post-render session (sees обзвон tab + main_msg). Card open / other tab → guard skips.
- **Scheduler (Part C)** — engine: `register` adds each `ScheduledJob` with the right id/trigger/options (assert via `scheduler.get_jobs()`); `create_scheduler` uses Tashkent tz; the `EVENT_JOB_ERROR` listener logs `scheduled_job_failed`. Schedules: drift-lock that `obzvon-lock-sweep` exists at exactly `hour=0, minute=1, tz=Asia/Tashkent`. Reuse `test_lock_sweep.py` for the body.
- **Обзвон-list render (Parts D + E + F)** — `build_batch_keyboard`: a fresh-ad lead keeps `📣` after an итог within the same list (Part D); base shows `str(i+1)`, ad slots show plain `📣` with NO `icon_custom_emoji_id` (E + F) — assert `[📣][📣][3][4][5]` for 2 ad + 3 base, `[1][2][3]` for 0 ad; colour still follows итог. Contiguity assertion (ad leads prefix). Extend `test_render_batch_locked.py`.
- **Part F icons** — `phone_block` markers render `📣` (telegram, `has_telegram`) / `💬` (whatsapp) as clickable plain emoji from `channel_icons` (both cards, since `phone_block` is shared — keep `test_phone_block` green and assert `📣`); `formatting.py` reuses the shared renderer (no `<tg-emoji>`); obзвон ad badge text == `TELEGRAM_ICON`. Drift-lock: grep asserts no `TELEGRAM_EMOJI_ID` / `WHATSAPP_EMOJI_ID` / `icon_custom_emoji_id` / `custom_emoji` anywhere, and the raw `📱` emoji literal is gone from the marker/badge paths.
- **E2E — `MockTelegramBot`**: girl added today → обзвон NOT red; advance the clock (freezegun on `business_today` / event date) past midnight → entry recompute → red; manager sitting on the list overnight → sweep body re-renders red; fix a girl in Потенциальные → switch to обзвон → repaints blue on the SAME switch (Part B).
