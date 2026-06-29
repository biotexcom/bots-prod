# Potential pipeline — bug fixes (2026-05-30)

> Status: DRAFT (design capture from live observation + code/DB audit).
> ONE file, but each bug is an INDEPENDENT fix — separate root cause, separate
> files, independently shippable. When promoted to phases, each bug = its own
> plan + commit (project cycle: one phase = one design section → one plan).
> Needs full `superpowers:brainstorming` before plans are written; open questions
> per bug are NOT yet answered.

## Index

| # | Bug | Type | Root cause (one line) |
|---|---|---|---|
| 1 | Card sinks in the chat | UI / state | Card is edited in place instead of being re-posted at the bottom; new msg id must persist in Redis |
| 2 | Donor verdict 🥼🥼 stuck active | Data (+ latent code) | 2 DB rows lost `previous_event_id`; the fold's strict match drops the close event |
| 3 | Dead "Не попала в программу" finale | Dead code + spec drift | Old finale replaced by the flight (вылет) negative path; code never reached |
| 4 | Slow/janky list, card re-render, tab switch into Потенциальные | Performance | Every list click re-pulls ALL contacts + ALL events + re-folds; tab-switch render is awaited instead of fire-and-forget |

---

## Bug 1 — Card sinks in the chat (not the last message)

### Observed (2026-05-30, contact 53 Ситора)
The candidate card is NOT the last message. Newer items pile below it: Telegram
service line "Bitoexcom Bot закрепил(а) …" (from anchor pin) and the assistant
draft "🎵 Подбираю слова…" (`send_message_draft`). The card stays buried at its old
position; the trainee has to scroll up; "bot pinned" service lines accumulate.

### Evidence (code)
- `potential/features/potential_pipeline/render/main_card.py:350` — `render_main_card`
  calls `edit_message(message_id=msg_id, …)`. Card is ALWAYS edited at its original
  position; no "send fresh message" path.
- `fire_and_forget_card_render` (same file, :389) — same edit-in-place.
- Anchor pin: `main-card.md §25` — `pin_chat_message` per (re)pin → a Telegram
  **service message** the bot never deletes.
- `libs/services/claude_streaming.py:32` — assistant draft "🎵 Подбираю слова…".

### Proposed solution (trainee's idea)
On (re)render: **delete the clutter above** (old card + pin service messages +
leftover flow/toasts) and **send the card as a NEW message at the bottom**, then
track the new id. Mirrors the trainee `/start` drain pattern (`handlers.md §27`).

### DECISION (2026-05-30) — model on the coke-extension flow, but re-post fresh
Reference UX the trainee likes: the coke-extension flow
(`handlers/track_a/coke_extend_flow.py:179-203`) already deletes its intermediate
messages (`cli_msg_ids` = AI text + calendar) and re-renders the card. The ONLY change
the trainee wants on top of that pattern: instead of editing the card in place
(`entry_msg_id`), **delete everything above (old card + clutter) and post the card as a
NEW message at the bottom**.

Scope (Variant A — confirmed): re-post-fresh applies to the **calendar / compound /
AI flows** (coke-extend, treatment-prolong, period, DIF/flight reschedule, donor
verdict, archive/return — every flow that spawns intermediate messages) AND on tab
re-entry into потенциальные. Plain in-card button clicks that spawn NO junk (open a
sub-menu, switch sub-card) stay edit-in-place — no flicker. So: same cleanup as coke
today, plus "delete above + new bottom message" instead of in-place edit.

### Why NOT the "remove the clutter at source" alternative (rejected 2026-05-30)
The cheaper-looking alternative (blank each draft / stop re-pinning) was ALREADY
attempted and did NOT fix it — commit `30000d8b` "убрать висящий черновик ... после
CLI-перевода" blanked the translation waiting-animation draft in place (zero-width frame
on the same `draft_id`), WITH tests + mock-server `sendMessageDraft` support, and the
draft still lingers (see the 2026-05-30 screenshot: "🎵 Подбираю слова…" under the card).
It is whack-a-mole: multiple clutter sources (translation draft, QA-assistant streaming
draft, "X закрепил(а)…" pin service messages), each needing separate blanking; the draft
lives on a ~10 s server TTL while the animation re-sends a frame every 0.5 s → a blank
frame and a new animation frame race and the draft reappears. Re-post-fresh (Variant A)
closes ALL sources at once with one mechanism — robust, and the manager-facing behaviour
(card content, buttons) is unchanged; only the card's position changes and nothing is
left below it.

### Implementation guardrails for Variant A
- Re-post only AFTER the flow fully completes (AI answer received) so a still-running
  draft animation cannot land below the freshly posted card.
- "Delete above" must cover ALL clutter: the previous card message, leftover draft
  frames, and the pin service messages — not just the flow's own `cli_msg_ids`.

### HARD requirement (trainee, 2026-05-30) — Redis persistence
The new card `message_id` MUST be persisted in Redis (`RedisPotentialSession`,
per-card-view scratch, `handlers.md §35`), NOT only in memory:
- **Bot restart must not lose the card** — all pipeline state lives in Redis
  (project rule "State persistence"). In-memory id → restart orphans the message.
- **In-progress flow must keep working** — when the card is re-posted mid-flow
  (after an LLM/compound step), downstream handlers (date-picker SAVE, sub-card
  re-render) must edit the SAME new message. So the render writes the new id to
  Redis BEFORE the flow proceeds; every later step reads it from Redis.
- **Free navigation after re-post must keep working** — the new id becomes the single
  "current screen" address. ALL plain navigation reads it from Redis and edits that same
  message in place (NO second re-post for plain navigation): open a track / sub-card,
  `◀ К списку` (card → list), list pagination / filter / search, tab switch, S61 WebApp
  re-render. The list and card share ONE message (main message toggles content), so the
  re-post updates `main_msg_id` and BOTH list and card renders use the new value. The
  manager keeps navigating card ↔ list ↔ sub-cards without losing anything.

### Open questions (brainstorming — do NOT pre-decide)
1. Scope of "delete above": old card + pin service messages only, or also re-pin the
   anchor (which spawns a NEW "закрепил" service line → loop)? How to avoid that loop?
2. Which renders switch to send-new? Every in-card button edit is instant/cheap;
   delete+resend on every click = flicker + rate cost + lost scroll position. Likely
   ONLY after flows that inject bottom clutter (LLM/compound, tab switch). Need a
   precise trigger list.
3. Can the bot `deleteMessage` the "X закрепил(а) …" service message? (works within
   48h with rights) — confirm in `telegram-features` + mock parity.
4. Race with fire-and-forget renders (`_pending_card_renders`): delete-then-send must
   be ordered; concurrent renders must not duplicate/orphan; Redis id write atomic.
5. Cheaper alternative? Fix clutter at source (stop re-pinning every render / stop the
   assistant draft showing on potential cards) instead of rebuild-as-new-message.
6. Mock parity (`testing.md`): new `deleteMessage` on service messages + send-new path
   → mock server route + mock-feature test + `/mock-sync`.

### Test checklist — so Bug 1 does NOT break existing behaviour
Bug 1 is a DELIBERATE UX change (card moves to a new bottom message). It touches
integration points; each MUST be covered before shipping:
1. **New msg-id persisted in Redis** — after re-post, `RedisPotentialSession` holds the
   NEW card `message_id`; assert a subsequent render/edit targets the new id, not the old.
2. **Bot restart mid-card** — after restart, the persisted new id is still used (no
   orphaned message); next action edits the right message.
3. **S61 WebApp save → re-render** (`main-card.md §28`) — save form while card is open;
   the auto re-render must hit the NEW msg-id, button colour flips, no duplicate card.
4. **In-progress compound flow survives re-post** — re-post happens mid-flow; the date
   picker / sub-card SAVE still edits the SAME (new) message; flow completes.
5. **Anchor pin not spammed** — re-render does NOT re-pin every time (no growing stream
   of "X закрепил(а) …" service messages); tab buttons stay visible.
6. **Old clutter actually deleted** — previous card + leftover toasts/service messages
   are removed; assert via mock server `deleteMessage` calls.
7. **Return-from-card state preserved** (`list.md §1.10`, §9) — filter/search/sub-filter/
   page restored after the card is closed, unaffected by the re-post mechanism.
8. **Delete failures are non-fatal** — if `deleteMessage` 400s (already gone), the new
   card still posts; no silent crash, error logged.
9. **Mock parity** (`testing.md`) — `deleteMessage` (incl. service messages) + send-new
   path served by `tests/mock_server/` + mock-feature test + `/mock-sync`.

### Files likely affected
`render/main_card.py`; `RedisPotentialSession`; `tests/mock_server/`;
`docs/potential/main-card.md` (spec sync, final task).

---

## Bug 2 — Donor verdict 🥼🥼 stuck active (should be idle/closed)

### Observed (2026-05-30, contacts 53 + 54)
- Contact 53 (Ситора): donor doctor APPROVED on 15 May, but list AND card show
  `🟠 🥼🥼 13 мая ⚠️ 17 дн. назад` (active, overdue). Should be `🟢 🥼🥼 15 мая`.
- Contact 54 (Тахмина): donor doctor REJECTED on 15 May + global stop. List shows
  active overdue `🥼🥼`; card shows `🟢 🥼🥼 15 мая` (false success). Should be
  closed-negative `🔴 🥼🥼 15 мая` and the candidate idle (💤) per `list.md §1.8`.

### Root cause — primarily DATA
The `analysis_donor_result` rows are **missing `previous_event_id`** (the link to the
scheduled appointment):
```
healthy : {"previous_event_id": 652, "verdict": "ok", "donor_expected_at": "..."}
broken  : {"verdict": "ok", "donor_expected_at": "..."}   ← ev 653 (c.53), ev 661 (c.54)
```
DB audit: 12 donor-result events total, only **2** lack the field (653, 661). The
current writer `record_donor_verdict` (`analysis_service.py:484`) always sets it →
new prod data is fine. So the on-screen symptom is **stale data, not a code bug** —
with correct data the code renders correctly (proven by the other 10 rows).

Both folds drop the broken event via a strict match, then diverge:
- list `compute_track_b` (`analysis.py:464`): `if prev != … : continue` → stays ACTIVE
  (no CONTACT_REJECTED handler) → overdue 🥼🥼.
- card `compute_doctor_2nd` (`compute_doctor_2nd.py:54`): same drop, then the
  CONTACT_REJECTED branch (:99) closes it as **CLOSED_SUCCESS** → false 🟢.

### Latent code hardening (NOT the cause of the symptom — optional, LOW priority)
- **Two folds compute doctor_2nd** (list vs card) — on good data they agree; they
  diverged only because of the broken row. Maintainability risk (DRY).
- **`compute_doctor_2nd` CONTACT_REJECTED → CLOSED_SUCCESS** mislabels a rejected
  contact as approved. **Verified NOT reachable with correct prod data** (2026-05-30):
  the only writer of `CONTACT_REJECTED` is the 1st-doctor global stop, and at that
  moment doctor_2nd is still EMPTY (2nd is scheduled only after the 1st approves);
  the donor-rejection flow (`record_donor_verdict`) writes the verdict with a valid
  `previous_event_id` and does NOT write `CONTACT_REJECTED` at all. The false 🟢 on
  contact 54 was triggered ONLY by hand-seeded data (a manual `contact_rejected` row
  alongside a link-less donor result). So this branch is defensive code; still
  semantically wrong (should close negative), but not a live prod risk.
- **Silent `continue`** on an unmatched donor-result — violates `logging.md §5`
  (no warning). Could add tolerant match: one ACTIVE doctor_2nd + a donor-result →
  match by active state, not strictly by `previous_event_id`.

### Proposed fix (cheapest first)
1. **Data repair / migration** for the 2 rows (653, 661): backfill `previous_event_id`
   from the preceding `action_scheduled(doctor_2nd)`. Fixes the screen immediately.
2. (Optional, separate) harden the fold: tolerant match + warning log; converge
   list/card onto one doctor_2nd source; fix the rejection→success branch.

### Open questions
1. Are there PROD contacts with donor-result rows missing `previous_event_id`, or is
   it dev-only? (decides migration vs one-off dev fix)
2. If hardening: should `compute_track_b` delegate to `compute_doctor_2nd` (single
   source), and what is the correct closed state for "contact rejected while donor
   pending"?

### Files
Data: migration under `db/migrations/potential/` (or dev one-off). Code (optional):
`services/track_state/analysis.py`, `services/track_state/compute_doctor_2nd.py`;
`docs/potential/track-b.md` / `main-card.md` (spec sync).

---

## Bug 3 — Dead "Не попала в программу" finale code

### DECISION (2026-05-30) — flight (вылет) replaced the finale; remove dead WRITE side only
Re-verified against specs + code. The flight flow IS the enrollment finale now:
- `🟢 Улетела` → writes `contact_joined_program` → status `in_program`, contact leaves
  the list (`track-d.md §2`, `terminal.md §3.5`).
- `❌ Не улетела` (NOT_FLOWN) → negative outcome, card stays, retry possible.
So there is NO separate "Не попала в программу" button anymore — the feature is NOT
needed. The old finale screen in `terminal.md §3.2-3.5` is STALE.

### What is DEAD (safe to delete) vs ALIVE (must keep)
**DEAD — write side, no caller, no handler (re-verified 2026-05-30):**
| Dead symbol | File:line |
|---|---|
| `FinaleNotJoinedTemplates` (whole class, incl. `manual_prompt()` 🏁) | `templates/finale_not_joined.py:21` |
| `PeriodTemplates.manual_prompt()` (🌙 cancel prompt, 🏁-style) | `templates/period_templates.py:180` |
| `FinaleService.mark_not_joined_program(...)` + its tests | `services/finale_service.py:169` |
| `MainCardTemplates.popup_not_joined()` (verify no caller) | `templates/main_card.py:165` |
- No finale / "Не попала" handler exists in `handlers/`; `FinaleService` is not wired
  into any feature. The event is never WRITTEN by current code.
- `manual_prompt()` also violates the unified-prompt rule (`handlers.md §39`).

**ALIVE — must NOT touch (re-verified: trainee's rule "delete only if unused"):**
- `EventType.CONTACT_NOT_JOINED_PROGRAM` value — **READ** by folds:
  `track_state/dif.py:102` (explicit branch), `fresh_cycle.py:21`,
  `finale_preconditions.py:43`, `history_suggestion.py:40`, `card_mode.py`. Plus 7 tests
  + a migration test insert it. Keep the enum value AND its fold handling (old events
  may carry it — backward-read, `database.md §19`).

### Proposed approach
1. Delete the DEAD write-side symbols above (templates, service method + its tests,
   unused popup).
2. **Keep** the enum value and all fold read-handling — unchanged.
3. Update `terminal.md §3.2-3.5` to reality: the finale is the flight flow
   (`🟢 Улетела` = enrolled, `❌ Не улетела` = negative); remove the obsolete
   `[🏁❌ Не попала в программу]` button / not-enrolled screen description.
4. Check `filter_migration` "not_joined" mapping — keep if any fold reads it, drop only
   if truly orphan.

### Open questions
1. Confirm `popup_not_joined()` and the `filter_migration` "not_joined" mapping have no
   live reader before deleting them.
2. `test_unified_prompt_drift.py` — does it already assert the `manual_prompt`s' absence,
   or reference them? Update tests accordingly.

### Files
`templates/finale_not_joined.py` (delete), `templates/period_templates.py` (drop
`manual_prompt`), `templates/main_card.py` (drop `popup_not_joined` if unused),
`services/finale_service.py` (drop `mark_not_joined_program`),
`docs/potential/terminal.md` (spec sync), mirrored tests (delete the
`mark_not_joined` test). **Enum + folds untouched.**

---

## Improvement 4 — Faster & smoother list / card render + tab switch into Потенциальные

### Goal (trainee, 2026-05-30)
Потенциальные must open fast and feel smooth: list re-render (pagination, filter,
search), card re-render, and the tab switch обзвон/помощник → потенциальные.

### Findings (with code refs) — data layer is mostly fine, the waste is repetition
- **GOOD — no N+1.** List loads all contacts in one SQL and all events in one
  `= ANY($1)` query (`repositories/candidate_events_repo.py:188`,
  `services/list_service.py:94-107`). Card fetch parallelises its 3 reads via
  `asyncio.TaskGroup` (`services/card_service.py:52`).
- **BOTTLENECK 1 — full reload on EVERY list interaction.** `ListPageService.fetch_page`
  (`list_service.py:93-114`) pulls ALL active contacts + ALL their events and folds
  EVERY row on every click — pagination, filter, sub-filter, search, AND every tab
  switch into потенциальные. But filter / pagination / sub-filter / search are all
  **post-fold, pure in-memory** steps (`list_service.py:124-160`). So a mere page
  change or filter toggle wastes 2 DB round-trips + ~7×N fold calls + the counts pass.
- **BOTTLENECK 2 — `_compute_counts` is 6×N per render.** `matches_filter` runs for
  every category × every row on each render (`list_service.py:199-210`).
- **BOTTLENECK 3 — tab-switch render is awaited, not fire-and-forget.**
  `TabRenderCoordinator._render_potential` (`tab_render_coordinator.py:246-257`)
  builds the list then the coordinator AWAITS `main_msg.render_main` (Telegram edit
  ~100-300 ms) before the handler returns — even though `CallbackAnswerMiddleware(pre=True)`
  already stopped the spinner. Card action handlers already use
  `fire_and_forget_card_render`; the tab switch does not.

### Proposed optimizations (ranked by impact)
1. **Cache the folded `list[CandidateRow]` per trainee** (highest impact). Fold once,
   then pagination / filter / sub-filter / search / counts run on the cached set →
   zero DB, zero re-fold → instant + smooth. In-memory `TTLCache` is allowed here
   (project rule: "TTLCaches with acceptable post-restart cache miss" — the bot is
   single-process/single-worker per `main.md`). Short TTL (e.g. 10-30 s) AND explicit
   invalidation on any `candidate_event` append for that trainee. Counts (bottleneck 2)
   come for free from the cached rows.
2. **Fire-and-forget the tab-switch render into потенциальные** — mirror
   `fire_and_forget_card_render`: build text+kb, return the `SwitchResult` immediately,
   fire the `render_main` edit in the background (strong-ref task set + error log).
   Handler returns in ~ms; the edit lands ~200 ms later. Same for the обзвон direction
   if it also awaits.
3. (Lower) Single-query fold input via CTE (contacts + events in one round-trip) — saves
   one DB round-trip; marginal vs the cache win.
4. (Micro) Avoid the double `copy.replace` per row in `_build_candidate_row`
   (`list_service.py:246-248`) — build the row once with final group/sort_key.

### When the cache RESETS (invalidation rules)
The cache exists to make pure reads instant; it MUST drop the moment data changes:
- **Any event write for the trainee's contacts** → bust her cache entry. Every card
  action appends a `candidate_event` (verdict, reschedule, extend, archive, return,
  add-to-pipeline, donor verdict, …). The acting trainee = the assigned trainee, and
  the handler already has her `telegram_id`, so bust `cache[telegram_id]` right after
  the write. PRIMARY correctness guarantee.
- **`🔄 Обновить` button** → explicit bust + re-fetch (the trainee pressed refresh
  precisely to force fresh data).
- **Tab switch INTO Потенциальные** (обзвон/помощник → потенциальные) → re-fold fresh
  (decision 2026-05-30). Cheap (one fold pass), keeps the tab fast, AND refreshes `now`
  so the relative-date staleness window never survives a tab change. The cache then
  serves ONLY rapid in-list navigation (pagination / filter / sub-filter / search).
  **CRITICAL — re-fold ≠ reset UI.** Re-fold refreshes only the DATA (rows + `now`). The
  saved page / filter / search / sub-filter MUST still be re-applied on top, exactly as
  today via `fetch_list_preserving_ui` (`list.md §1.10` + §9 — tab return preserves the
  list state). The trainee returns to the SAME page she left, just with fresh data — NOT
  page 1. Only `/start` and `🔄 Обновить` reset to page 1 (`list.md §7.1`, §9).
- **Contact reassignment / status change to or from this trainee** (e.g. manager moves a
  contact, contact leaves the list) → bust the affected trainee(s).
- **Short TTL safety net (e.g. 10-30 s)** → self-heals even if some rare write path is
  missed, and bounds memory.
- **Bot restart** → in-memory cache is empty → first load re-fetches (acceptable cold
  miss — allowed by the "TTLCache with acceptable post-restart miss" rule).

What does NOT reset it (the whole point — these are pure reads, served from cache,
instant): pagination, filter, sub-filter, search, opening/closing a card (read-only)
WITHIN the потенциальные tab. (Re-entering the tab from обзвон/помощник DOES re-fold —
see above.)

### Skill-grounded notes (python-performance + python-design-patterns, read 2026-05-30)
- **Data types already optimal.** `CandidateRow` is `@dataclass(frozen=True, slots=True)`
  (`models/list_page.py:35`) — 56 B, no validation overhead (skill: dataclass+slots is
  the right internal record). Sort key is a `tuple` (hot-path correct). Keep `list` for
  rows (needs indexing/len/pagination). Use `frozenset` for any membership sets
  (categories, negative event types) per skill anti-pattern #1.
- **Library: reuse `cachetools.TTLCache`** — already a project dependency
  (`libs/middleware/dispatcher/throttle.py`, `manager_access.py`). No new dep. In-memory
  → **no serialization cost at all** (orjson/msgspec only needed for a Redis cache; avoid
  unless restart-freshness is required).
- **DRY — extract ONE reusable fold module (shortens code + kills Bug 2 divergence).**
  `ListPageService._build_candidate_row` (`list_service.py:212-248`) and
  `CardService.fetch_card` (`card_service.py:66-99`) both fold the SAME `compute_*`
  functions over the same events — two copies. Extract a single
  `fold_card_states(events, *, now, program_type)` into a reusable module (e.g.
  `services/track_state/fold.py`) used by BOTH. This (a) shortens both call sites, (b)
  removes the list/card divergence that Bug 2's latent section flagged (one source of
  truth for doctor_2nd etc.), (c) is justified by the rule-of-three (two concrete copies
  + a divergence bug already observed). Per `python-design-patterns`: start with a
  function, not a class.
- **No premature task creation** (skill anti-pattern #9): the fold is pure CPU — do NOT
  wrap per-row folds in tasks. Card's 3 I/O reads stay in `TaskGroup` (correct).
- `eager_task_factory` + `uvloop` already set (`main.md`) — good.

### Open questions (brainstorming — do NOT pre-decide)
1. **Measure first.** Add timing logs around `fetch_page`, the fold loop, and the
   Telegram edit to confirm where the ms actually go before optimizing (avoid blind
   optimization). Read `python-performance` + `async-python-patterns` skills before the
   plan (CLAUDE.md mandate).
2. **Cache key & invalidation.** Key by `telegram_id`. Invalidate on every event append
   (find the single choke-point writer) AND on reassignment / status change. What TTL
   balances freshness vs speed? Is a stale list for ≤30 s acceptable (it already is —
   the list is a snapshot until refresh)?
3. **Cache location.** In-memory TTLCache (simplest, allowed) vs Redis (survives restart
   but needs CandidateRow serialization). Lean in-memory unless restart-freshness matters.
4. **Concurrency.** events_isolation already serialises same-key handlers; confirm the
   cache read/write needs no extra lock.
5. **Interaction with Bug 1.** If the card is re-posted as a new message (Bug 1), ensure
   the perf cache and the new msg-id tracking don't fight.

### Files likely affected
`services/list_service.py` (cache + counts), a new cache holder (e.g.
`services/list_cache.py` or a provider), `services/card_service.py` (already parallel —
likely untouched), `call_bot/services/tab_render_coordinator.py` (fire-and-forget),
the event-append writer (cache invalidation), `tests/potential/` (cache hit/miss +
invalidation tests), `docs/potential/list.md` (spec sync only if user-visible behaviour
changes — perf alone usually doesn't).
