# Trainee call-list fixes — design (2026-06-06)

Status: **DRAFT — design phase.** Three features in one design doc (recommended
to ship as separate implementation plans — see "Sequencing note").
- **Feature 1** — call-list hard cap of 10 + single "next batch" button + 📇 icon
  for DB contacts.
- **Feature 2** — obzvon locked (all buttons red + toast) until the trainee's
  potential roster is clean (no idle / overdue / fresh girl), recomputed on every
  obzvon entry + a nightly sweep.
- **Feature 3** — cosmetic: all obzvon contact-card buttons → `primary` (blue).

Projects touched: **Feature 1** — `call_bot` + `libs/ad_intake`. **Feature 2** —
`call_bot` (UI/handlers/nightly loop) + `potential` (gate compute impl) +
`libs` (the `ObzvonGateReader` Protocol). No `webapp` changes.

---

## Background — why

Observed in prod (screenshot 2026-06-06): the trainee call-list header read
`Контакты для обзвона (3/11 обработано)` — **11 contacts, but the cap is 10**
(`call_bot/common/constants.py:3` → `BATCH_SIZE = 10`).

Root cause (verified in code):
1. Ad-lead intake assigns a fresh ad lead to a trainee via round-robin
   (`libs/ad_intake/service.py::_pick_seat` → `create_ad_contact_on_conn`)
   **with no check of how many contacts the trainee already holds**, and the
   INSERT always writes `status='assigned'`. So a trainee already holding 10
   `assigned` contacts silently becomes 11.
2. `BatchService.resume_batch` (`call_bot/services/batch_service.py:174`) reads
   **all** assigned contacts (`get_assigned_contacts` has no `LIMIT`), computes
   `need = BATCH_SIZE - len(ordered)`; when `len(ordered) > 10` → `need < 0` →
   no top-up **and no trim** → returns all 11. The 11-list is then persisted to
   Redis and re-rendered verbatim on every `/start`.

Two secondary asks surfaced in the same review:
- The list has **two near-identical buttons** ("🔄 Новый список" when all
  processed, "🔄 Обновить" when empty) that the user perceives as one thing.
- Regular DB contacts render as **plain sequence numbers** `1,2,3…`; the user
  wants them rendered as an **icon** like ad leads (which already show ⏰).

---

## Feature 1 — hard cap 10 + single button + 📇 icon

Three coordinated changes. All three ship together (one phase).

### 1.1 Hard cap of 10 (never more)

**Rule (manager-facing):** a trainee's call-list holds **at most 10** contacts.
Ad leads fill it first (priority, unchanged); if there are fewer than 10 ad
leads, the rest is topped up from the database; if the database is also out of
contacts, the list is simply **shorter than 10**. It is **never** more than 10.

**Mechanism (system):**
- **Cap at assignment.** Ad-intake must not push a lead onto a trainee who
  already holds 10 `assigned` contacts. The seat-selection
  (`AdIntakeRepository._seats`, `libs/ad_intake/repo.py:90`) gains a per-manager
  count of current `status='assigned'` contacts and **excludes** any manager at
  `>= BATCH_SIZE`. Round-robin order is otherwise **unchanged** (we do NOT
  switch to "least-loaded"; we only drop full seats from the candidate list).
  - **Constant location collision (must fix):** `BATCH_SIZE` lives in
    `call_bot/common/constants.py`, but `libs/ad_intake` needs it and **libs must
    not import a feature project** (boundary rule, drift-locked). Move the cap
    constant to `libs/` (e.g. `libs/common/constants.py`) and have `call_bot`
    re-export / import it from there. Single source of truth — no duplicate `10`.
  - **Cap semantics — what "10" counts (must verify in Plan):** the cap counts
    `status='assigned'` rows. A processed contact becomes `called`/trash, so it
    no longer counts — meaning the cap is "≤10 *currently-assigned* (unprocessed)
    contacts", and freed slots let parked ad leads flow into the **next** batch
    build (the Redis batch the trainee sees is unchanged until the button /
    `/start` rebuild, which itself caps to 10). Plan MUST confirm exactly what
    `mark_called` / disposition set `status` to, so the count matches a list slot.
- **Park the overflow.** When no eligible (under-cap) seat exists, the lead is
  **parked**: created with `status='new'`, `assigned_to=NULL`. Parked ad leads
  are picked up automatically on the next batch build, because
  `assign_priority_batch` (migration 010) already selects ad-source rows with
  `assigned_to IS NULL AND status='new'`, newest-first. **This requires changing
  `create_ad_contact_on_conn`**, which today hard-codes `status='assigned'` even
  when `assigned_to` is `NULL`; the parked path must write `status='new'`.
  (Same applies to the `refresh_ad_contact_on_conn` resurface path: an
  under-cap seat → assigned; no seat → parked as `new`/`NULL`.)
  - **Bonus fix:** today the *no active trainee at all* path also produces
    `status='assigned'` + `assigned_to=NULL` — an **orphan** that no batch query
    picks up (known latent bug). Routing both "no seat" and "all full" through the
    `new`/`NULL` park makes those leads recyclable. One park path covers both.
- **Atomicity (edge #2).** Two concurrent intake webhooks must not each see a
  trainee at 9/10 and both assign (→ 11). The count + decision + INSERT run
  inside the existing `submit` transaction (`conn.transaction()`), guarded by a
  per-trainee lock so the count cannot change under us — e.g.
  `pg_advisory_xact_lock(<telegram_id>)` before counting, or `SELECT … FOR
  UPDATE` on the candidate's assigned rows. Exact lock form is a Plan decision;
  the **invariant** is: "count→assign is atomic per trainee, cap can never be
  exceeded under concurrency."
- **Defensive trim is NOT added** to `resume_batch`. Once the assignment cap is
  enforced, no new trainee can exceed 10. Legacy stuck 11+ (already in prod) are
  cleaned **manually**, not in code (see edge #1).

### 1.2 Single "next batch" button (merge two into one)

Today: `on_new_batch` (action `new_batch`, shown only when all processed,
server-guarded) + `on_refresh_batch` (action `refresh_batch`, shown only when
the list is empty). They feel like one button to the user.

**Merge into ONE button** — blue (`primary` style), icon **🔄**. One callback
action, one handler, dispatching on list state:
1. **Some contacts still unprocessed** → transient toast **"сначала обработай
   все"** (via `callback.answer`, NOT `show_alert` — it auto-disappears). No
   state change. (This is the old `on_new_batch` server-side guard, now surfaced
   as a toast instead of a silent `return`.)
2. **All contacts processed** → release the old assigned batch + assign a fresh
   batch of up to 10 (old `on_new_batch` happy path:
   `release_and_get_batch`).
3. **List empty** (no contacts were available) → load a batch (old
   `on_refresh_batch`: `load_batch`); if still empty → toast "контактов нет"
   (`batch_empty`).

**Edge #6 — stale keyboards after deploy.** The list lives in ONE main message
that is edited in place; after deploy everyone presses `/start` and it
re-renders with the new single button. Old `new_batch` / `refresh_batch`
callback data on a not-yet-refreshed message simply **no longer matches any
handler → harmless no-op** (no crash; `CallbackAnswerMiddleware(pre=True)` still
answers the query). **No alias handlers, no migration code.**

**Button label** — keep the existing string `🔄 Новый список` / `🔄 Yangi
ro'yxat` for the merged button (already blue, already 🔄). (Open: user mentioned
"Следующие 10" — if preferred, swap the RU/UZ label; behaviour identical.)

### 1.3 📇 icon for DB contacts (replace sequence numbers)

Today (`call_bot/features/trainee/render_batch.py:108-125`):
- fresh ad lead (ad source, not yet called) → custom emoji ⏰
  (`icon_custom_emoji_id=TELEGRAM_EMOJI_ID`), no number;
- every other contact → plain sequence number `str(number)` (1,2,3…).

**Change:** non-fresh contacts render with the icon **📇** in the button `text`
instead of the running number. Button **colour (status) is unchanged** —
`contact_button_style` still maps: unprocessed → blue, trash disposition → red,
answered+kept → green, not-reached → red. Fresh ad leads keep ⏰ unchanged.

**Edge #7 (confirmed OK):** an ad lead that has been called at least once
(`ad_first_called_at` set) is no longer "fresh" → it is excluded from
`fresh_ad_ids` → it renders as a normal contact with **📇** (not ⏰). Accepted:
after the first call an ad lead is just a regular list contact.

**Consequence (acknowledged):** numbering is gone — the trainee can no longer
say "open #3"; all DB contacts look identical (as the ⏰ ad leads already do).
User accepted this.

### Feature 1 — edge-case ledger (final decisions)

| # | Case | Decision |
|---|---|---|
| 1 | Legacy stuck 11+ already in prod | **No code.** One-off manual prod cleanup: in DB return the overflow to the pool (`status='new'`, `assigned_to=NULL`) **and** clear the trainee's Redis batch (Redis is rebuilt from DB on `/start`, so DB must be fixed too). |
| 2 | Race: two webhooks, trainee at 9/10 | **Code.** Count→assign atomic per trainee (advisory/​row lock in the submit transaction). Cap can never be exceeded. |
| 3 | Chosen trainee already at 10/10 | **Code.** Round-robin unchanged; full seats (`>=10 assigned`) dropped from candidates; lead goes to next eligible; if none → parked. |
| 4 | All trainees at 10/10 | **Code + verify.** Lead parked (`new`/`NULL`). Verified: `assign_priority_batch` picks parked ad leads on the next build (010 already filters `assigned_to IS NULL AND status='new'`). |
| 5 | Single button, 3 states | **Code.** One handler: unprocessed→toast / all-done→release+new / empty→load(→toast if still empty). |
| 6 | Stale keyboards post-deploy | **No code.** Removed actions = harmless no-op; `/start` re-renders. |
| 7 | Ad lead after 1st call → 📇 | **Confirmed.** Renders as normal DB contact (📇), display only. |
| 8 | What the cap counts | Counts `status='assigned'` (a list slot). Processed→`called` frees a slot. Plan verifies `mark_called`/disposition status so cap == visible slot. |
| 9 | `BATCH_SIZE` cross-boundary | Move cap constant to `libs/`; `call_bot` imports it from there. No duplicate literal `10`. |
| 10 | Merged button always visible | The single 🔄 button is **always** rendered in the footer (next to ➕ Добавить анкету); behaviour branches on state (toast / new / load). (Old buttons were conditionally shown.) |
| 11 | Callback prefix collision | New merged action prefix must be unique — `grep -r 'prefix=' */callbacks.py` before adding (handlers.md §15); old `new_batch`/`refresh_batch` removed. |

### Feature 1 — files affected

- `libs/ad_intake/repo.py` — `_seats` adds per-manager assigned-count + `<10`
  filter; `create_ad_contact_on_conn` / `refresh_ad_contact_on_conn` write
  `status='new'` when `assigned_to IS NULL` (park), `'assigned'` otherwise;
  per-trainee lock for atomic cap.
- `libs/ad_intake/service.py` — `_pick_seat` / `_create` / resurface path honour
  "no eligible seat → park", with logging (`ad_lead_parked` event).
- `call_bot/features/trainee/handlers/batch.py` — collapse `on_new_batch` +
  `on_refresh_batch` into one handler on one callback action; toast on the
  unprocessed guard.
- `call_bot/features/trainee/callbacks.py` — single merged action (e.g.
  `action="next_batch"`); old `new_batch`/`refresh_batch` removed.
- `call_bot/features/trainee/render_batch.py` — emit 📇 for non-fresh contacts;
  build the single button; keep `contact_button_style`.
- `call_bot/features/trainee/templates/batch_list.py` — single button label
  (reuse `btn_new_batch`); new toast string `must_process_all_first()`.
- `call_bot/services/batch_service.py` — no defensive trim (per edge #1); review
  `resume_batch` only to confirm it can no longer exceed 10 once cap is enforced.
- **No new migration** for Feature 1 (the cap/parking are query + INSERT-status
  changes; no schema change). Confirm in Plan that no index is needed for the
  per-manager assigned-count (existing `assigned_to` index covers it).
- Tests: ad-intake cap + park + concurrency; merged-button 3 states; render 📇;
  drift-locks unaffected.

### Feature 1 — strings (RU / UZ)

Buttons / toasts — UZ **verbatim from code** where the string already exists;
new strings authored in both languages (UZ to confirm against existing style).

| Key | RU | UZ | Source |
|---|---|---|---|
| Merged batch button | `🔄 Новый список` | `🔄 Yangi ro'yxat` | existing `btn_new_batch` |
| Toast: unprocessed remain (NEW) | `⚠️ Сначала обработай все контакты` | `⚠️ Avval barcha kontaktlarni qayta ishlang` | NEW — author both |
| Toast/text: nothing to call | `✅ Нет контактов для обзвона. Все контакты обработаны!` | `✅ Qo'ng'iroq uchun kontaktlar yo'q. Barcha kontaktlar qayta ishlangan!` | existing `batch_empty` |
| Header | `📋 Контакты для обзвона (X/Y обработано):` | `📋 Qo'ng'iroq uchun kontaktlar (X/Y qayta ishlangan):` | existing `batch_header` |

Icons (carry no language): `📇` regular DB contact, `⏰` fresh ad lead,
button colour = status.

### Feature 1 — spec sync targets (drafted here, finalized in Execute)

- Manager: `docs/call/batch-list.md` (📇 icon, max-10 rule, single button),
  `docs/call/refresh.md` (merged-button behaviour — likely folds into
  batch-list; Plan decides whether `refresh.md` is retired or kept).
- System: `docs/call/system/batch-list.md` (render: 📇 vs ⏰, button states),
  `docs/call/system/batch-distribution.md` (cap, parking, atomic assignment,
  priority pickup of parked leads), `docs/call/system/refresh.md`.

### Feature 1 — testing notes

- Ad-intake: trainee at 10 → new lead parked (`new`/`NULL`), not assigned;
  trainee at 9 → assigned (→10); concurrency: two parallel submits at 9 → exactly
  one assigned, one parked (no 11).
- Parked lead surfaces in the next `build_priority_batch` (priority, first).
- Merged button: unprocessed → toast, no state change; all processed → new batch;
  empty → load → (still empty → toast).
- Render: non-fresh contact button text == `📇`; fresh ad → ⏰; colours per
  `contact_button_style`; called-once ad → 📇.

---

## Feature 2 — obzvon locked until the trainee's potential roster is clean

A **discipline gate**. A trainee must keep every girl in her potential pipeline
moving — each must have an **open, future-dated action**. If even one of her
potential girls is in a bad state, her **entire obzvon is locked**: all obzvon
buttons turn red, and any tap shows a transient toast telling her to fix
потенциальные first.

This is a **global gate** (not per-contact): one bad girl locks all calling.

### 2.1 What makes a potential girl "bad" (any of three)

Evaluated per the trainee's potential roster (her contacts that are in the
pipeline — `status IN ('hot','warm')` with `pipeline_added_at` set,
`assigned_to = this trainee`), against **today's** business date
(`business_today()`, Asia/Tashkent):

1. **idle** — no open action on any track (every track is empty or closed).
2. **overdue** — an open action whose due date is **strictly before today**
   (yesterday or earlier) and not yet closed.
3. **fresh / 🆕** — re-entered the pipeline and **no action assigned yet in the
   current cycle**. Old actions from a previous cycle (same or another manager,
   before she went back to obzvon and returned) **do NOT count** — only the
   current cycle (events after the latest `ADDED_TO_PIPELINE` /
   `CONTACT_RETURNED_TO_QUEUE`) is considered. This is exactly the existing
   `compute_is_fresh_cycle` notion.

**Clean roster** = every potential girl has an open action with a due date of
**today or later**. Then obzvon is unlocked. An action due **today** (not yet
closed) is still OK — the day is not over.

### 2.2 The single compute function (extracted)

One pure-ish service function is the single source of truth, reused by every
entry point and the nightly job:

`recompute_obzvon_lock(trainee_telegram_id) -> bool` (with an optional reason for
logging). It:
- loads the trainee's potential roster (one query),
- batch-loads each contact's `candidate_events` (`= ANY(array[...])`, no N+1),
- folds per contact using the **existing** potential track-state /
  idle / fresh-cycle logic, against `business_today()` (**Asia/Tashkent**),
- returns `True` (locked) if **any** contact is idle / overdue / fresh.

**Performance — Redis-cached flag (cache-aside), so the UI never lags.** Folding
the whole roster on every obzvon render would risk the 500 ms UI budget. Instead
the boolean result is **cached in Redis per trainee**, and the obzvon render
reads it in O(1) — no fold on the UI path. The heavy `recompute_*` runs **only
when the result can change**:
- on every potential-pipeline event write for one of this trainee's contacts
  (action scheduled / extended / completed / cancelled, new girl added to
  pipeline) → recompute that one trainee + update the cached flag
  (`fire_and_forget`, off the manager's critical path);
- nightly (date rollover) → sweep all trainees.

The cache is a memo, **not** a new source of truth — it is always derived from
events + today's date and is fully rebuilt by the nightly sweep, so it cannot
drift. (Self-heal option: the obzvon entry render may also kick a background
recompute after reading the cached value, but never blocks on it.)

**No Celery / no new infra.** The project stack is locked (CLAUDE.md: modular
monolith, in-process calls, **no message broker / microservices** without
sign-off). The nightly job is a supervised in-process `asyncio` loop (precedent:
`_set_webhook_forever`); the per-event recompute is a plain in-process call. A
broker-backed task queue is explicitly out of scope.

**Cross-project boundary (mandatory).** This logic lives in `potential/`
(it owns track-state folding) and is exposed to `call_bot` through a **Protocol
defined in `libs/`** (e.g. `ObzvonGateReader.is_obzvon_locked(tid) -> bool`),
wired via Dishka. `call_bot` depends only on the libs Protocol — **no direct
`call_bot → potential` import** (drift-locked rule). Mirrors the existing
`ManagerRoleReader` / ad-intake Protocol pattern.

**DRY (mandatory).** The gate MUST **reuse** the existing potential folding —
`compute_is_fresh_cycle`, the per-track `compute_*` state functions, and the idle
notion — NOT reimplement "idle / overdue / fresh" (that would be a second source
of truth that silently drifts from the card). The gate only adds the per-contact
verdict (`idle | overdue | fresh | clean`) on top of those existing results.

**Roster definition (precise).** A girl is in the trainee's gate roster iff she
is a potential contact of THIS trainee: `assigned_to = trainee` AND
`pipeline_added_at IS NOT NULL` AND `status IN ('hot','warm')`. A pure obzvon
contact who was **never** in потенциальные (no `pipeline_added_at`) is NOT in the
roster and never gates. A returning **fresh** girl IS hot/warm with
`pipeline_added_at` → she is in the roster and gates until an action is assigned.

### 2.3 Where the lock is applied (UI)

When locked, the obzvon **list message**:
- every contact button → **red** (`danger` style), overriding Feature 1's
  status colour; the 📇 / ⏰ icon stays;
- `➕ Добавить анкету` and `🔄 Следующие 10` → also **red**;
- **any tap** on an obzvon button → transient toast (~3 s, `callback.answer`,
  not `show_alert`): **"сначала назначь действия в Потенциальных"**. Nothing
  opens, no card, no new batch, no add-contact.
- The **tab row stays usable** — she must be able to switch to the Потенциальные
  tab to fix things. The lock colours the obzvon **content**, not the tabs.
- Defensive: the `on_call` card handler also checks the lock and shows the toast
  if somehow reached while locked.

### 2.4 When the lock is recomputed / read

- **Read on every obzvon entry / render** (`/start`, switching to the obzvon tab,
  opening / refreshing the list, after the Feature-1 "Следующие 10" button): read
  the **cached** flag from Redis — O(1), no fold, no lag.
- **Recompute (and refresh the cache) on every event that can change a verdict OR
  roster membership**, `fire_and_forget` (never slows the triggering action):
  - in `potential`: action scheduled / extended / completed / cancelled, analysis
    result, archived / joined-program / rejected / returned-to-queue;
  - in `call_bot`: the obzvon→pipeline entry (`pipeline_entry.py` writes
    `added_to_pipeline` + flips status to warm/hot) — a girl ENTERING the roster
    must re-lock the owner. **So the recompute hook is NOT only in `potential`** —
    it must also fire from the call_bot entry path. (This is why "single funnel
    point" is an open question — writes originate in both projects; the recompute
    helper itself is one shared call behind the libs Protocol.)
- **Nightly sweep (confirmed wanted):** once per night at **Tashkent midnight** a
  supervised background loop recomputes every active trainee's lock, refreshes the
  cached flag, and **re-renders their obzvon main message** so a roster that
  became overdue at midnight turns red even if the trainee is just staring at the
  screen.
  - Pattern: a new `_lock_sweep_forever()` supervised loop in `main.py` lifespan,
    mirroring `_set_webhook_forever` (sleep until next Tashkent midnight via
    `now_tashkent()`, `try/except CancelledError`, strong-ref on `app.state`,
    cancel on shutdown). No APScheduler / Celery (single-process stack is locked;
    the loop pattern is the established precedent).
  - Re-render from non-handler context: resolve `Bot` / session /
    `MainMessageService` from `app.state.dishka_container`, read each trainee's
    `main_msg_id` from Redis, edit the obzvon list message (same path the Unitalk
    webhook uses via `MainMessageService` / a renderer). No-op if the trainee has
    no stored obzvon main message or isn't on the obzvon tab.

The cached flag is a **memo, not a source of truth** — always derived from events
+ today's Tashkent date, fully rebuilt nightly, so it cannot drift.

### 2.5 Feature 2 — edge cases

| # | Case | Decision |
|---|---|---|
| a | Returning girl has OLD (closed) actions + 🆕 | Old cycle ignored; only current cycle counts → she is "fresh" → locks until a new action is assigned. |
| b | Action due **today**, not closed | NOT bad (day not over). Only **< today** is overdue. |
| c | Trainee has **zero** potential contacts | Roster trivially clean → obzvon **unlocked** (nothing to discipline). |
| d | Action assigned by a **different** manager in the current cycle | Girl is assigned to the current trainee; an open future action makes her clean regardless of `created_by`. (`created_by` used only for logging; current-cycle openness is the test.) Confirm in Plan. |
| e | Lock flips while a card is open | List re-render on next entry handles it; `on_call` defensively re-checks. |
| f | Performance — must not lag the UI | Render reads a **Redis-cached** flag (O(1)); the heavy roster fold runs only on potential-event writes (`fire_and_forget`) + nightly sweep, off the UI path. One roster query + one batched events query (no N+1) in the recompute. |
| g | Nightly job partial failure (one trainee errors) | Per-trainee try/except + `logger.exception`; one failure must not abort the sweep. |
| h | Interaction with Feature 1 colours | Lock (red) overrides Feature-1 status colour while locked; when unlocked, Feature-1 colours return. |
| i | Recompute (DB) fails | **Fail-open + log**: keep the previous cached flag, `logger.exception`; never crash the render, never hard-lock on a transient DB blip. (Graceful degradation, error-handling.md §5.) |
| j | Cold cache (no key yet / Redis flushed) | Treat missing flag as **unlocked**, render, and kick a background recompute to populate it. No blocking fold on the UI path. |
| k | Redis key namespacing | New lock-flag key must be namespaced (per-bot, per-trainee) and not collide with existing trainee-session fields; document in `redis-keys.md`. TTL: none (rebuilt nightly) or a safety TTL ≥ 2 days — Plan decides. |
| l | Stale window after a write | Between a potential write and its `fire_and_forget` recompute finishing, the cached flag is briefly stale (~ms). Acceptable; next entry / recompute self-heals. |
| m | Roster-membership change writes from call_bot | Girl entering roster (obzvon disposition → warm/hot) must trigger recompute from the call_bot entry path (see 2.4). |

### 2.6 Feature 2 — files affected

- `libs/...protocols` — new `ObzvonGateReader` Protocol (`is_obzvon_locked`).
- `potential/services/...` — implement the gate (reuse track-state / idle /
  fresh-cycle folding); `potential/providers/...` — provide it (new provider
  file, zero edits elsewhere).
- `potential/repositories/...` — roster + batched-events read for the gate (or
  reuse existing readers).
- Redis — a per-trainee cached lock flag (new key under the existing
  trainee-session / a dedicated key; document in `docs/call/system/redis-keys.md`).
- `potential/...` event-write paths (action scheduled / extended / completed /
  cancelled, added-to-pipeline) — after the write, `fire_and_forget` a recompute
  of that contact's owner's lock flag. (Single hook point if all writes funnel
  through one appender/service — confirm in Plan; reuse, don't scatter.)
- `call_bot/features/trainee/render_batch.py` — accept a `locked` flag; when
  locked, force `danger` style on all buttons + keep icons.
- `call_bot/features/trainee/handlers/` — obzvon entry handlers (`/start`,
  tab-switch, list open/refresh, next-batch, on_contact, on_call, add-contact)
  inject the gate, recompute, and toast-block when locked.
- `call_bot/features/trainee/templates/batch_list.py` — new toast string
  `obzvon_locked()`.
- `main.py` — `_lock_sweep_forever()` nightly supervised loop + lifespan
  start/cancel; a small renderer to edit each trainee's obzvon message.
- DI wiring so `call_bot` consumes the libs Protocol.
- Tests: gate compute (idle / overdue / fresh / clean / empty-roster / other-
  manager-action / current-vs-old-cycle); render red-when-locked; handler toast-
  block on every obzvon entry; nightly sweep re-renders + per-trainee error
  isolation; cross-project-import drift-lock stays green.

### 2.7 Feature 2 — strings (RU / UZ)

| Key | RU | UZ | Source |
|---|---|---|---|
| Toast: obzvon locked (NEW) | `🔒 Сначала назначь действия в Потенциальных` | `🔒 Avval Potensiallarda harakatlarni tayinlang` | NEW — author both (UZ to confirm against existing потенциальные wording) |

(Button colour `danger` carries no language; icons 📇 / ⏰ unchanged.)

### 2.8 Feature 2 — spec sync targets

- Manager: `docs/call/batch-list.md` (the locked state + red buttons + toast),
  `docs/call/tabs.md` (obzvon-locked vs tabs usable). Possibly a short
  cross-reference in `docs/potential/` (why obzvon can lock) — Plan decides.
- System: `docs/call/system/batch-list.md`, `docs/call/system/tabs.md`,
  and a new/updated `docs/potential/system/...` describing the gate computation +
  the libs Protocol + nightly sweep. Plan finalizes exact files.

---

## Feature 3 — all contact-card buttons `primary` (cosmetic)

Purely aesthetic. On the obzvon **contact card** every button currently has **no
`style`** (default grey appearance): 📞 call, 🔄 refresh, ✏️ edit (web_app),
◀ back, and all disposition buttons (6 answer + 7 not-reached). Make **all of
them `style="primary"`** (blue).

**Mechanism:** in `call_bot/features/trainee/render_card.py` add
`style="primary"` to every `InlineKeyboardButton` in `build_card_keyboard`
(call / refresh / edit / back) and `build_disposition_keyboard` (every
disposition button). Single place each; no logic change.

**Edge cases:**
| # | Case | Decision |
|---|---|---|
| 1 | `style` on a `web_app` button (✏️ edit) | Verify aiogram + mock_server accept `style` together with `web_app`. If unsupported, leave the edit button unstyled and note it; everything else `primary`. |
| 2 | Interaction with Feature 2 lock | None — different surface. The lock reddens the **list**; a locked trainee cannot open a card anyway. Card buttons stay `primary` regardless. |
| 3 | Interaction with Feature 1 colours | None — Feature 1 colours the **list** contact buttons by status; the card is a separate surface. |
| 4 | Mock parity | If the mock server doesn't yet serve `style` on these button combos, add it + run `/mock-sync` (testing.md "Mock parity"). |

**Files affected:** `call_bot/features/trainee/render_card.py` only (+ possibly
`tests/mock_server/` per edge 4). No strings, no new logging (pure visual —
behaviour capture unchanged). No DB / Redis / migration.

**Spec sync:** `docs/call/calling.md` + `docs/call/disposition.md` (manager) and
their `system/` twins — note the card buttons are blue (`primary`). Minor; Plan
confirms exact wording. No RU/UZ string changes.

**Sequencing:** trivial and isolated — can ride in Feature 1's plan or be a tiny
standalone step. Lowest risk of the three.

---

## Logging (mandatory — `.claude/rules/logging.md`)

**Inherited for free (do NOT hand-log):** every button press, the toast text
(`popup_shown`), and message receipts are captured centrally by
`BehaviourLogMiddleware` and attributed to `manager_id` + `contact_id`. Handlers
emit only **business** events below. INFO level (visible on prod). Stable
snake_case names (analytics keys — add to `docs/call/system/` events catalog).

**Feature 1 — business events:**
- `ad_lead_parked` — lead parked (`new`/`NULL`) because no under-cap seat; fields:
  `contact_id`, `source`, `reason` (`all_full` | `no_active_trainee`).
- `ad_lead_capped_skip` (optional) — a candidate seat dropped for being at cap;
  fields: `manager_id`, `assigned_count`. (Keep if useful for tuning; else omit.)
- merged-batch handler: `next_batch_started` + `next_batch_completed` (a flow →
  drift-lock requires BOTH), with the branch taken
  (`blocked_unprocessed` | `released_new` | `loaded` | `still_empty`) and
  `batch_size`. The "unprocessed" toast itself is captured by the middleware.

**Feature 2 — business events:**
- `obzvon_lock_recomputed` — every recompute; fields: `manager_id`,
  `locked` (bool), `reason` (`idle` | `overdue` | `fresh` | `clean`),
  `roster_size`, `bad_contact_id` (first offender, for debugging), `trigger`
  (`event_write` | `nightly` | `cold_cache`).
- `obzvon_lock_blocked` — a locked obzvon action was attempted (which surface).
  (Button + popup also captured centrally; this adds the business reason.)
- nightly sweep: `obzvon_lock_sweep_started` + `obzvon_lock_sweep_completed`
  (BOTH — flow drift-lock) with `trainees`, `locked_count`, `errors`; per-trainee
  failures → `logger.exception("obzvon_lock_sweep_trainee_failed", manager_id=…)`
  and the sweep continues.
- gate recompute failure → `logger.exception("obzvon_lock_recompute_failed", …)`,
  fail-open (edge i).

**No silent failure:** any prod-reachable error path emits `logger.exception`
(→ Telegram error topic). The lock must never leave the trainee with a dead
screen — on error, render unlocked + log.

---

## Spec & skill sync (mandatory — 100% match, finalized in Execute)

Per CLAUDE.md § SPEC SYNC: each touched feature owns a PAIR — a clean MANAGER
spec (`docs/call/<feature>.md`, the SOURCE of the in-bot assistant's Skill) and a
technical SYSTEM spec (`docs/call/system/<feature>.md`). Rules that apply here:
- **Manager spec = the assistant Skill.** `setup_qa_assistant.sh` regenerates
  `qa-assistant/.claude/skills/call-<feature>/SKILL.md` from each manager spec.
  So the manager spec must explain, in plain manager language, the NEW behaviour:
  the call-list never exceeds 10; the single 🔄 button and its three outcomes; the
  📇 icon; and **why the whole obzvon can turn red** ("сначала разберись в
  Потенциальных") + how to clear it. The assistant answers managers from this.
- **English prose + RU/UZ table.** Manager spec body is English; every on-screen
  RU/UZ string lives ONLY in the `## Все строки (RU / UZ)` table with **UZ
  verbatim from the rendering code** (`_t(ru=…, uz=…)` in
  `templates/batch_list.py`). Grep `_t` pairs first (doubles as a drift audit).
  New strings (the two toasts) are authored in both and confirmed there.
- **Drift-lock** (`tests/libs/docs/`) fails on any Cyrillic outside the RU/UZ
  table — keep the new specs compliant.
- **When finalized:** drafted here, re-reviewed in Plan ("any outcome missed?"),
  and written to match shipped code 100% as the FINAL task of Execute (per
  feature/plan). Files: Feature 1 → `docs/call/batch-list.md` (+ retire/fold
  `refresh.md`) + `system/batch-list.md` + `system/batch-distribution.md`;
  Feature 2 → `docs/call/batch-list.md` + `docs/call/tabs.md` +
  `system/batch-list.md` + `system/tabs.md` + a potential-side system note for the
  gate + libs Protocol + nightly sweep. Update the system events catalog with the
  new log event names above.

---

## Sequencing note

Features 1, 2, 3 are **independent**. Feature 1 is small and self-contained;
Feature 3 is trivial/cosmetic (can fold into Feature 1's plan); Feature 2 is
larger — cross-project Protocol + nightly scheduler + gate compute. They share
only the obzvon list render (button colour/icon), so Feature 2's "force red when
locked" composes cleanly on top of Feature 1's icon/colour, and Feature 3 touches
a different surface (the card). Recommendation: **one design doc (this file), but
split into TWO plans** — Plan A = Feature 1 + Feature 3 (both small, same render
area / card), Plan B = Feature 2 — shipped/reviewed/deployed in that order.

---

## Open points (carry into Plan)

Feature 1:
1. Exact per-trainee lock form for the atomic cap (advisory vs row `FOR UPDATE`).
2. Whether `docs/call/refresh.md` is retired (folded into `batch-list.md`) once
   the two buttons merge.
3. Merged-button label: keep `Новый список` vs switch to `Следующие 10`.
4. Confirm no extra index needed for the per-manager assigned-count query.

Feature 2:
5. Confirm `➕ Добавить анкету` and `🔄 Следующие 10` are also blocked+red when
   locked (this design assumes yes, per "все кнопки красные").
6. Edge (d): an open current-cycle action by a *different* manager — does it make
   the girl clean? (design assumes yes; openness, not `created_by`, is the test).
7. Confirm whether tapping a contact while locked is fully blocked (toast, card
   does NOT open) — design assumes yes.
8. Nightly sweep time = **Tashkent midnight** (decided). Open only: whether to
   push a re-render when a trainee is NOT on the obzvon tab (design: no-op unless
   an obzvon main message exists).
9. UZ wording of the lock toast — confirm against existing потенциальные phrasing.
10. Single funnel point for the "recompute lock after a potential event write"
    hook (one appender vs per-service) — confirm in Plan to avoid scattering.
