# Design — Pipeline Entry: wire the three "enter Потенциальные" actions

> **One-line:** Three trainee actions are supposed to put a woman into the
> «Потенциальные» list, but none of them actually does. This phase wires all
> three so the contact enters the pipeline **atomically and permanently**.
>
> Cycle step: **Design**. Next step: **Plan** (`superpowers:writing-plans`) in a
> FRESH session — see handoff at the end.

## 0. Context for a clean-context session (READ FIRST)

This design exists because of a **production bug found 2026-06-01**. A trainee
(Sabina) called a woman who wants the program, pressed `🟢 Хочет в программу`,
and the woman **never appeared in «Потенциальные»**. Investigation on prod
(`bots-prod`, Postgres `call_bot` schema) proved:

- The contact (id 6833) ended up `status='hot'`, `disposition='wants_program'`,
  `assigned_to=Sabina`, **but `pipeline_added_at = NULL`** and **no fresh
  `added_to_pipeline` event**.
- The «Потенциальные» list query requires
  `status IN ('hot','warm') AND pipeline_added_at IS NOT NULL`
  (`potential/repositories/contact_potential_repo.py:50-72`). The NULL marker
  filters the contact out.
- Across the WHOLE prod DB: 354 contacts have an `added_to_pipeline` event but
  **0** have `pipeline_added_at` set, and only 1 contact is currently `hot/warm`.
  So «Потенциальные» is effectively empty for everyone.

**Root cause.** There is **no live code path** that adds a contact to the
pipeline. The pipeline was populated **once** by a data backfill from old Google
Sheets (`db/migrations/potential/001_init.sql`, steps 5–6, applied 2026-05-29).
After those contacts were reset to `new` by a later contact re-import (which
cleared `pipeline_added_at`), nothing re-adds them, because the call-flow
disposition handler and the Mini-App "add contact" endpoint **never** create the
`added_to_pipeline` event nor set `pipeline_added_at`. They only change
`contacts.status`.

This phase implements the missing live wiring. It does **NOT** restore the
already-affected contacts (explicit owner decision — code only).

## 1. Goal

When a trainee performs any of the three "this woman is a candidate" actions, the
contact must appear in «Потенциальные» immediately and stay there, exactly as the
business spec already describes (`docs/potential/list.md` §16-18,
`docs/potential/db-schema.md`).

The three actions and their target `contacts.status`:

| Action (trainee-facing) | disposition value | target status |
|---|---|---|
| `🟢 Хочет в программу` (after a call) | `wants_program` | `hot` |
| `💬 Думает` (after a call) | `thinking` | `warm` |
| `➕ Добавить анкету` (Mini App web form) | `manually_added` | `hot` |

For each, **in a single DB transaction**:
1. set `contacts.status` (hot/warm per table above);
2. insert an `added_to_pipeline` event into `candidate_events` with payload
   `{disposition, previous_queue_return_event_id?}` (shape per
   `docs/potential/db-schema.md` §1);
3. set `contacts.pipeline_added_at = now()` (the list sorts by it, DESC).

Atomic = all-or-nothing: we must never again leave `status='hot'` without the
pipeline marker (that is the exact bug we are fixing).

## 2. Scope

**In:**
- Live wiring for all three entry points (call-flow disposition + Mini-App form).
- A shared transactional write so the event + marker are always paired.
- Status change for the Mini-App form: currently the new contact is created
  `status='assigned'` (sits in the call queue); change to `hot` so it lands in
  «Потенциальные» as the spec requires.
- Structured logging + tests + spec sync.

**Out (explicit owner decisions):**
- **No one-time data restore** of already-affected contacts (e.g. 6833). New
  presses work after deploy; the pre-deploy press will not be backfilled.
- **No `managers` table / ad-routing column changes.** (The
  `receives_telegram_ad_leads` rename discussed earlier stays entirely in the
  WhatsApp epic designs W1–W4; it does not exist in code/DB yet and does not
  affect this fix or the database.)
- Fixing the re-import that wipes `pipeline_added_at` — separate concern, not
  this phase.

## 3. Architecture & key decisions

**Approach A — transaction in Python (owner-approved).** Mirror the existing
proven pattern of `potential/services/callback_service.py::ReturnToQueueService`:
open `pool.acquire() + conn.transaction()`, do every write on that `conn`.

**Monorepo boundary (CRITICAL).** `call_bot` initiates and owns the `contacts`
table (incl. `pipeline_added_at`). The `added_to_pipeline` event lives in the
`potential` domain (`candidate_events`, `EventType` enum). `call_bot` MUST NOT
import `potential`. Per `.claude/rules/dependency-injection.md` §6/§9/§11 (the
same approach already used for `ContactReturnToQueueWriter`,
`ContactArchiveWriter`), `call_bot` reaches the event write through a **new libs
Protocol** implemented by the `potential` repository and injected via Dishka
`AnyOf`. `potential` keeps **read-only** knowledge of these events.

**Why a libs Protocol that hides `EventType`.** The protocol method takes only
primitives (`contact_id`, `disposition: str`, `created_by`). The `potential`
implementation owns the `EventType.ADDED_TO_PIPELINE` value, the payload shape,
and the `previous_queue_return_event_id` lookup. So `call_bot` never references a
`potential` symbol or the persisted enum string.

## 4. File map (what changes / why)

**New — `libs/repositories/protocols.py`**
- `PipelineEntryWriter` Protocol — `add_to_pipeline_on_conn(conn, *, contact_id,
  disposition, created_by) -> int`. The single seam `call_bot` uses to write the
  potential-domain event.

**`potential/repositories/candidate_events_repo.py`** (implement the protocol)
- New `add_to_pipeline_on_conn(...)`: looks up the contact's
  `contact_returned_to_queue` event id (→ `previous_queue_return_event_id`,
  nullable; uses existing `get_for_contact`, which returns events
  `ORDER BY created_at, id` — take the last matching one). There is at most ONE
  such event per contact (partial UNIQUE index
  `idx_unique_contact_returned_to_queue`), so the lookup yields 0 or 1. Builds
  payload `{disposition, previous_queue_return_event_id?}`, then calls the
  existing `append_on_conn` with `EventType.ADDED_TO_PIPELINE`
  (value `"added_to_pipeline"`). All potential-domain specifics stay here.
  **No UNIQUE index exists on `added_to_pipeline`** — repeated inserts are
  allowed by design (multi-cycle re-entry); no dedup logic is needed.
- `potential/providers/candidate_events.py` — add `PipelineEntryWriter` to the
  `AnyOf[...]` return (one-line wiring).

**`call_bot/repositories/contact_repo.py`** (new conn-aware methods on the
contacts table — `call_bot` owns this table)
- `apply_disposition_on_conn(conn, ...)` — same `SELECT call_bot.apply_disposition(...)`
  RPC but on the supplied conn (so the status/disposition write joins the txn).
- `set_pipeline_added_at_on_conn(conn, contact_id)` —
  `UPDATE call_bot.contacts SET pipeline_added_at = now() WHERE id = $1`.
- `create_contact_on_conn(conn, ...)` — INSERT with `status='hot'`,
  `disposition='manually_added'`, `pipeline_added_at = now()` (today's INSERT at
  line 449-456 sets `'assigned'` and no marker).
- Surface these via their `call_bot` protocols (`ContactDispositionWriter`,
  `ContactCreator`).

**New — `call_bot/services/pipeline_entry.py`** (DRY single source)
- `PipelineEntryService.record_on_conn(conn, *, contact_id, disposition,
  telegram_id)` — pairs the two always-together writes: event (via
  `PipelineEntryWriter`) + marker (`set_pipeline_added_at_on_conn`). Both entry
  points call this inside their own transaction.
- New provider file `call_bot/providers/pipeline_entry.py` (per DI rule "new
  provider = new file").

**`call_bot/services/disposition_service.py`** (call-flow path)
- For `wants_program`/`thinking` (frozensets `HOT_DISPOSITIONS`/`WARM_DISPOSITIONS`
  already exist in `call_bot/models/enums.py`): wrap in `pool.acquire() +
  conn.transaction()` → `apply_disposition_on_conn` (sets hot/warm) →
  `PipelineEntryService.record_on_conn`. All other dispositions: unchanged.
- `call_bot/providers/disposition.py` — inject `pool` + `PipelineEntryService`.
- Handler `call_bot/features/trainee/handlers/disposition.py` is **unchanged** in
  shape (still `await disposition_service.apply_disposition(...)`); the txn is
  encapsulated in the service.

**`call_bot/services/contact_form_service.py`** (Mini-App path)
- `create_contact` (line 158) becomes ONE transaction covering **all** writes:
  `create_contact_on_conn` (hot + marker + `manually_added`) →
  `replace_phones_on_conn` (phones) → `PipelineEntryService.record_on_conn`
  (`disposition='manually_added'`, no previous return → None).
- **Why phones join the txn:** today `create_contact` and
  `replace_phones` are two separate pool calls (already non-atomic — a crash
  between them leaves a contact with no phones). Since we are opening a
  transaction anyway, fold phones in so the woman appears in «Потенциальные»
  complete (contact + phones + pipeline) or not at all. Needs a conn-aware
  `replace_phones_on_conn` (the `replace_contact_phones` RPC called on the conn);
  `_validate_phones` stays a pre-transaction guard (fail fast). The contact lands
  in «Потенциальные» as 🆕.

## 5. Data flow (per entry point)

```
Хочет/Думает (call flow):
  on_disposition handler
    → DispositionService.apply_disposition(disposition)
        if disposition in {wants_program, thinking}:
            async with pool.acquire() as conn, conn.transaction():
                apply_disposition_on_conn(conn)         # status hot/warm + disposition
                PipelineEntryService.record_on_conn(conn):
                    add_to_pipeline_on_conn(conn)        # candidate_events INSERT (potential repo)
                    set_pipeline_added_at_on_conn(conn)  # contacts.pipeline_added_at = now()
        else: existing behaviour (trash / streak / called)

➕ Добавить анкету (Mini App):
  POST /api/webapp/contact → ContactFormService.create_contact
    _validate_phones(phones)                             # fail fast, before txn
    async with pool.acquire() as conn, conn.transaction():
        create_contact_on_conn(conn)                     # INSERT status=hot, manually_added, marker=now()
        replace_phones_on_conn(conn)                     # phones (atomic with contact)
        PipelineEntryService.record_on_conn(conn)        # candidate_events INSERT
    # render / _close_add_contact_block runs AFTER commit (fire-and-forget)
```

## 6. Error handling (`.claude/rules/error-handling.md`)

- The transaction context manager rolls back on any `asyncpg.PostgresError`; we do
  NOT catch inside the `conn.transaction()` body (would suppress rollback).
- Disposition path: a pipeline-write failure rolls back the status change too —
  correct, since a half-written `hot`-without-marker is the bug. The handler must
  not go silent: on failure surface a bilingual fallback to the trainee and
  `logger.exception` so `TelegramErrorHandler` forwards it to the error topic
  (`.claude/rules/logging.md` §5, no silent bot failure).
- Mini-App path: webapp endpoint already maps domain errors to HTTP; a DB failure
  must return 500 (so nothing is silently lost) and log.

## 7. Logging (`.claude/rules/logging.md`)

- INFO behavioural events with stable snake_case names, e.g.
  `pipeline_entry_started` / `pipeline_entry_added`, carrying `contact_id`,
  `disposition`, `source` (`disposition` | `webapp`), `pipeline_added_at`,
  and manager attribution (`telegram_id` + pseudonym already bound by middleware).
- Update the event registry `docs/potential/logging-events.md`.
- Drift-lock per §13: flow has both `*_started` and `*_completed/added` events.

## 8. Tests (`.claude/rules/testing.md`)

- **Unit** — `PipelineEntryService.record_on_conn` writes event + marker together;
  `DispositionService` opens a txn only for pipeline dispositions; status mapping
  (wants_program→hot, thinking→warm, manually_added→hot).
- **Integration** — disposition handler via `MockTelegramBot` (real services +
  real repos, mocked external APIs): after press, contact is `hot/warm`,
  `pipeline_added_at` set, one `added_to_pipeline` event with correct payload and
  `previous_queue_return_event_id` (null for first cycle, set after a prior
  return-to-queue). Mini-App `POST /api/webapp/contact`: contact created `hot`,
  marker set, event present.
- **E2E happy-path** — each of the three entry points ends with the contact
  visible in the «Потенциальные» list query.
- **E2E failure-path** — pipeline write fails → whole txn rolls back → contact is
  NOT left `hot` without marker (asserts the bug cannot recur).
- **Multi-cycle** — return-to-queue then re-press `wants_program` → new event,
  `previous_queue_return_event_id` points at the return event, `pipeline_added_at`
  bumped to the newer time.

## 9. Spec sync (FINAL task — `docs/potential/` only)

`docs/potential/list.md` §16-18 already states all three entry points produce a
🆕 candidate; `docs/potential/db-schema.md` already documents the status
transition and the `added_to_pipeline` payload. Verify both still match the
implemented behaviour (esp. the Mini-App `assigned → hot` change) and tighten any
wording. Update `docs/potential/logging-events.md` for the new events. No
technical terms leak into the business spec.

## 10. Edge cases (verified against code 2026-06-01)

1. **Webapp atomicity incl. phones** — see §4/§5: contact + phones + event +
   marker in one transaction (the one new non-obvious bit; phones today are a
   separate non-atomic call).
2. **Multi-cycle re-press** — a contact returned to обзвон once (the return event
   is UNIQUE per contact) can be re-called and re-dispositioned. Each press writes
   a NEW `added_to_pipeline` (no unique index) and bumps `pipeline_added_at` to
   `now()` so it re-sorts to the top. `previous_queue_return_event_id` points at
   that single return event.
3. **Double-click on a disposition button** — no unique index ⇒ two clicks could
   write two events. Mitigated by `ThrottleMiddleware` (1s, keyed by
   `(user_id, callback_data)`) and `events_isolation` (serialises handlers per FSM
   key). Acceptable: worst case is a duplicate event + same marker; no crash, no
   user-visible harm. No extra dedup logic.
4. **`assigned_to` preserved** — the `apply_disposition` RPC does NOT touch
   `assigned_to`; the called contact stays assigned to the trainee, so a `hot`/
   `warm` result shows in THAT trainee's «Потенциальные»
   (`WHERE assigned_to = $1 AND status IN ('hot','warm')`). Webapp INSERT keeps
   `assigned_to = telegram_id` too.
5. **Pipeline dispositions never archive** — `wants_program`/`thinking` are not in
   `STREAK_DISPOSITIONS`, so the RPC's "5 no-answers ⇒ archived" branch never
   fires; resulting status is always `hot`/`warm`. Guard the pipeline write on the
   actual resulting status anyway (defensive).
6. **No external calls inside the transaction** (`database.md` §10) — only DB
   writes inside `conn.transaction()`. Telegram render / `_close_add_contact_block`
   run AFTER commit, fire-and-forget.
7. **FK on `candidate_events.contact_id`** — `call_bot/005` dropped the CASCADE FK
   (append-only log), so the event INSERT cannot fail on a stale FK; for our flows
   the `contact_id` is always fresh anyway.
8. **Webapp `status: assigned → hot` side effects** — a manually-added contact no
   longer appears in the обзвон batch (it is `hot`, not `assigned`). This is the
   intended spec behaviour (`list.md` §18: it belongs in «Потенциальные», not the
   call queue). `_close_add_contact_block`'s batch re-render simply omits it.

## 11. Out of scope / follow-ups (not this phase)

- One-time restore of contacts marked before deploy (incl. 6833).
- Investigating the contact re-import that nulled `pipeline_added_at` on 354
  contacts (separate phase — otherwise the next re-import empties «Потенциальные»
  again).
- `managers.receives_telegram_ad_leads` rename — stays in WhatsApp epic W1–W4.
