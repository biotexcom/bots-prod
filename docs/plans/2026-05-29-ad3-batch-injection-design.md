# Phase AD3 — instant priority batch injection + Telegram badge

## Goal
Make a fresh ad lead appear in the assigned manager's обзвон **instantly and on top**, by injecting it into the current Redis batch (displacing already-called slots first), instead of waiting for the next batch build. Add the 📱 Telegram badge for `source='telegram_ad'` contacts, and live-render the list when the manager is looking at it. This is the riskiest piece (background mutation of an in-use batch) — isolated here.

## Why last / isolated
After AD2 the feature works end-to-end (lead → contact assigned → reaches обзвон via the normal assignment path, lazily). AD3 is pure UX upgrade: instant + priority + badge. Concentrating the concurrency-sensitive code in one small phase keeps planning, execution and post-work review focused.

## Background fact (verified)
`batch_service`: a NEW batch loads only when the current is done («Новый список» / exhausted); `resume_batch` tops up only when assigned < 10. So a lead assigned in AD2 would otherwise surface only after the manager finishes the current 10. Instant value requires mutating the CURRENT batch — by reusing an already-called slot.

## Cross-project boundary
Injection mutates `call_bot`'s Redis batch (`RedisTraineeSession`) — that is `call_bot` territory. ad_telegram must not import call_bot. Contract via `libs/`:
- NEW `libs` Protocol `BatchInjector` with `inject(manager_telegram_id: int, contact_id: int) -> None`, implemented in `call_bot`.
- ad_telegram's `intake_service`, after creating+assigning the contact (AD2), calls `BatchInjector.inject(...)` (injected via Dishka as the libs Protocol). For the dedup case 2 (re-surface existing) it calls the same.

## File map
```
libs/repositories/protocols.py        # + BatchInjector protocol
call_bot/services/batch_injector.py    # NEW: BatchInjector impl (lock + displace + render trigger)
call_bot/repositories/redis_session.py # + atomic batch-mutation op (Lua/transaction) under per-manager lock
call_bot/features/trainee/render_batch.py        # + 📱 badge by source; + render_if_on_list (live)
call_bot/repositories/contact_repo.py  # + release_displaced (set assigned_to=NULL for displaced)
call_bot/providers/...                  # wire BatchInjector
tests/...
```
(ad_telegram side: only swaps the no-op for a real `BatchInjector` call — already wired in AD2 via the Protocol, so AD2 can ship with a no-op default and AD3 provides the real impl.)

## Injection algorithm (`BatchInjector.inject(manager, contact_id)`)
Under a **per-manager Redis lock** (or one atomic Lua script) covering the whole read-modify-write:
1. Load the manager's Redis batch (list of contact_ids) + their call states + `current_contact_id`.
2. If no batch exists (manager not active today) → no-op (the contact is already assigned; lazy pickup at next build). 
3. Build the candidate slot to free, in order:
   a. a **called** slot (status/Redis state = called) — preferred (it's done);
   b. else an **uncalled** slot that is NOT `current_contact_id` (the active/open contact is never displaced);
   c. if every slot is the active contact / batch < 10 → just prepend (no displacement) keeping cap (see below).
4. Displace the chosen slot: remove from the Redis batch; **release in DB**: a *called* contact → keep `status='called'` (recycles later) but `assigned_to=NULL`; an *uncalled* contact → `status='new'`, `assigned_to=NULL` (back to pool, not lost). (Releasing is mandatory so `resume_batch` won't re-pull it.)
5. Prepend `contact_id` to the batch (top = priority). Cap the batch at 10 (`BATCH_SIZE`); if already 10 after displacement, fine.
6. Overflow: if no displaceable slot was free (all 10 active/ad), leave `contact_id` assigned but NOT in the visible batch — it enters on the next build/displacement as a slot frees. Log it (no silent cap).
7. Trigger render (below).

## Build-time priority — LIMITED to first 2 call attempts
Priority over regular `new` applies ONLY while the ad lead is still in обзвон and has been called fewer than 2 times. Condition: `source='telegram_ad' AND noanswer_streak < 2` (and she's still an active обзвон contact — once she becomes hot/warm/thinking she leaves to the pipeline, so the condition is naturally moot). `noanswer_streak` is a permanent column on `contacts` (Postgres), incremented on not-reached.
- attempt 1 (fresh, streak 0) → priority; attempt 2 (recall after 3-day recycle, streak 1) → priority; attempt 3+ (streak ≥ 2) → NORMAL queue, no priority.
- Rationale: without this cap, ad leads would jump the queue forever and regular `new` contacts would never be reached.
- Implementation (keeps keyset-paginated `assign_batch` intact): TWO-step in the batch service — (1) a small query first picks eligible priority ad leads (`source='telegram_ad' AND noanswer_streak<2`, same call-eligibility as assign_batch, assigned to NULL or this manager), prepended to the top; (2) normal `assign_batch` fills the rest to 10. Do NOT bolt priority onto assign_batch's ORDER BY (would break its id-keyset cursor). Cap 10 (ad first); overflow ad leads stay assigned, surface as slots free.
- Applies to BOTH the assigned-manager case and the empty-pool/general case; the 1st-touch instant injection also gates on the same `streak<2`.

## Render rule (live)
- Redis is ALWAYS updated immediately (above).
- Live re-render of the обзвон list ONLY when the manager is currently ON the list: `active_tab == obzvon` AND `current_contact_id is None`. In a card → do not re-render. On another tab → do not re-render. Precedent: `WebhookCardRenderer.render_if_active` — add an analogous `render_list_if_active`. fire-and-forget, errors suppressed/logged.

## Badge
In `render_batch`, a contact with `source='telegram_ad'` gets `custom_emoji_tag(TELEGRAM_EMOJI_ID, "📱")` (reuse existing libs constant — no new emoji). The badge is INDEPENDENT of button colour: contact-selection buttons keep the EXISTING `contact_button_style(state)` colouring — 🔵 primary (not called / calling / system error NOMONEY|BUSYOUT), 🟢 success (reached/ANSWER), 🔴 danger (not reached or WRONG_PHONE). A fresh ad lead is not-called → blue, then green/red per call result, like any contact. Buttons keyed by `contact_id` (NOT position) so live reorder/re-render never misfires a tap (verify current keying; fix if positional).

## Archive-history block in the обзвон card (re-applied-after-archive)
When a contact's phone matches one or more ARCHIVED records, the обзвон card shows at the BOTTOM of the card text a collapsible block:
- short header line: `🗂 Ранее была в архиве` + `(N раз)` when N>1;
- `<blockquote expandable>` with one line per archive: `▍ {date} — {short reason}`, NEWEST first. Show at most the **5 newest** (no «…ещё N» tail); the header `(N раз)` shows the TRUE total count.
- Reason = SHORT human label mapped from the archive reason (`contacts_trash.trash_reason` / disposition): `мужчина` (wrong_gender), `не дозвонились`, `отказ` (rejected), `заблокирован` (blocked), etc. (finalize the label map in the plan).
- Lookup BY PHONE (normalized, with/without `+`/spaces — reuse the `find_owner_by_phone` normalization) against `contact_phones_trash` → `contacts_trash` (multiple rows → list all). Only if ≥1 archive record; else NO block.
- `parse_mode="HTML"` (card already HTML); HTML-escape the reason. Matches the project «short» + `<blockquote expandable>` accordion (templates.md §13).
- **Policy (option A — manager decides):** even for "hard" reasons (мужчина / заблокирован / неверный номер) the contact IS still created and shown; the MANAGER reads the reason and decides to call or re-archive. The bot NEVER auto-skips (project rule: bot decides nothing). The block is the safeguard.
- Cross-project: `contacts_trash`/`contact_phones_trash` are call_bot tables → the обзвон card (call_bot) reads them directly (no boundary issue). General trigger (any re-created contact whose phone was trashed); ad case 3 is the main entry. Cheapest impl: lookup at card render (or attach at case-3 creation) — finalize in plan.

## Edge cases & weak spots (the audit — must be covered by tests)
- **A. Redis-batch races** — injection (background, different FSM key → events_isolation does NOT cover it) vs `CALL_END` webhook vs «Новый список» vs two simultaneous leads → per-manager Redis LOCK / atomic Lua around ALL batch mutations (injection AND existing batch writes that need it).
- **C. Release on displace** — always `assigned_to=NULL` for the displaced (called→stays called+recycle; uncalled→new) else `resume_batch` re-pulls it.
- **D. Cap at 10** at build (ad first); overflow waits assigned.
- **E. Buttons by contact_id**, not position.
- **F. No batch yet** → injection no-op; lazy pickup at first build.
- **H. Manager deactivated after assignment** → lead recycles to general pool eventually; injection to an inactive manager is harmless (no active batch).
- **I. Restart between DB and Redis writes** → order DB (assign/release) → Redis (batch) so a crash leaves the contact assigned (recoverable at next build); reconcile on startup.
- **Re-surface (dedup case 2)** uses the same `inject` (displaces a called slot, top).
- **J. Priority-query race** — the two-step build's priority query (pick ad leads with `source='telegram_ad' AND noanswer_streak<2`) MUST use `FOR UPDATE SKIP LOCKED` (like `assign_batch`), else two trainees building batches concurrently both grab the same ad lead → double-assign/double-call.
- **K. Lock hang** — the per-manager batch lock MUST have a TTL / auto-release; if a process crashes holding it, the lock auto-expires (seconds) so the manager's batch isn't frozen forever.
- **P. Archive-history lookup = at card render (DECIDED)** — query `contact_phones_trash`→`contacts_trash` by normalized phone on each card open (no new column, always fresh; card opens are infrequent + indexed lookup = cheap). NOT attached at creation.
- **O. Render burst → flicker** — several ad leads arriving within seconds re-render the list repeatedly; coalesce/debounce the list re-render (~1s) — Redis still updated per lead, only the screen render is batched.
- **Q. Unknown archive reason** — `trash_reason` is a CODE (e.g. `wrong_gender`/`rejected`/`blocked`/`dead_number`); map to short RU labels REUSING `DispositionTemplates` (append-only map, NEVER drop old codes → old trash rows always translate, per DB backward-read rule). Unmapped code → fallback label «архив» (never blank, never crash).
- **R. Many archive rows** — show only the 5 newest in the blockquote (no «…ещё»); header `(N раз)` = true total.

## Logging (INFO)
`ad_lead_injected` (manager, contact, displaced_id, displaced_kind=called|uncalled|none), `ad_lead_injection_overflow`, `batch_displaced_released`. No silent caps (log overflow). Per logging.md.

## Tests
- Unit: displacement algorithm — called-first; uncalled only when no called; never the active contact; release sets assigned_to NULL with correct status; overflow path; no-batch no-op.
- Concurrency: two simultaneous injects + a CALL_END under the lock → batch stays ≤10, no lost write (fakeredis + lock).
- Integration (`MockTelegramBot`): inject while on list → live re-render shows 📱 on top; inject while in card → no re-render, visible on return; tap a button after reorder opens the right contact.
- E2E: AD2 submit → contact injected at top of the round-robin manager's batch with 📱; displaced called released; displaced uncalled back in pool.

## Spec-sync (final task)
Update `docs/ad_telegram/ad-intake.md` (or add a manager-facing section) describing — non-technically — that ad leads jump to the top of the обзвон with a Telegram mark, push out already-called ones first, and never drop not-yet-called ones (they return for later). RU/UZ, STRICT-RULE style.

## Dependencies
Needs AD2 (contacts with `source`, assignment, the no-op BatchInjector seam). Final phase of the feature.
