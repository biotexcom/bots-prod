# conveyor-2-core (ф4) — design

> Date: 2026-07-14 · Status: DRAFT for owner review.
> Phase design refining the PARENT spec `2026-07-09-conveyor-2-doctor-design.md`
> §4.23-A map row ф4 + its sliced sections (§4.10 · §4.5 · §4.16-C · §4.6-1..5/9/10 ·
> §4.1-1..5 + §4.15-5 · §4.2 · §4.4-4 · §4.8-1 · §4.11 `sent_to_doctor` · the blue 🥼 line).
> The parent is the spec of record and SURVIVES until ф9's Post-work; this file
> IMPLEMENTS its ф4 slice — it re-designs nothing. Where a fact is already fixed in the
> parent, this doc CITES it instead of restating; everything genuinely decided HERE
> (hook points, seams, module layout, degradation paths) is written in full.

## 1. Problem

When a girl's lab panel reads «собрано» (`ANALYSES_COLLECTED` lands in
`candidate_events`), nothing happens today — the doctor half of the conduit does not
exist. ф4 builds the CORE: the doctor-side tables (§4.10), the silent code trigger that
dispatches her full set to the RIGHT doctor's group (§4.1-1..5), the doctor board card +
personal topic + full delivery composition (§4.6-1..5/9/10), the guard/whitelist
mechanics (§4.5, §4.16-C), and the manager-facing blue 🥼 line (§4.1-3) — so the manager
passively sees «ждём заключение N дн.» on card and list.

**Decision drivers** (inherited from parent §1 + phase-specific):
1. Determinism — dispatch is CODE, no brain in the chain (§4.1-1); it must ALWAYS leave
   (§4.1-5): retry until it lands, error topic when genuinely broken, the girl is never lost.
2. Maximum reuse of Конвейер-1 machinery — `TopicService`, `GroupSender`,
   `TopicGroupGuard`, the board/topic card discipline; new code only where the doctor
   domain genuinely differs.
3. Boundary discipline — `potential` ↔ `lab` ↔ `doctor` cross only via `libs/` Protocol
   seams with primitive payloads (the `libs/lab_link` precedent; hand-off GOTCHA).
4. Zero deploy-day movement — every existing card renders exactly as the day before
   (§4.11 legacy events read as-is; the new tables start empty).
5. Budget — the §4.23-A ≤16 task ceiling is RELAXED for ф4 by the owner (2026-07-14, in
   chat: «можно больше задач чем 16, если будет 18 тоже сойдёт») → the ф4 ceiling is 18;
   this design carries a task-count feasibility check (§4.16 below).

**Success criteria:** (a) «собрано» → the girl's card + topic + full file delivery appear
in the right doctor group with zero manager taps, no toasts, no pings; (b) a
`surrogate`/`surrogate_donor` girl reaches doctor 1, a pure `donor` girl reaches doctor 2
(§4.1-1); (c) the manager card + list show `🔵 🥼 {дата} ждём заключение N дн.` computed
from the event fold; (d) a dispatch that fails mid-way is retried automatically and
escalates to the error topic — never silently lost; (e) a manager attempt to close the
girl's stage while «у врача» is refused by code (§4.15-5); (f) deploy day changes NOTHING
for existing girls; (g) the full suite green + a live LAB acceptance scene (dispatch of a
real collected set into a real doctor group).

**Out of scope of ф4** (later phases per §4.23-A): verdicts and the doctor brain (ф5),
gates/plans/rounds 2+/reply chain (ф6), messaging/inbox/`read_case_file` (ф7), file
triage (ф8), program questions (ф9). Full list in §7.

## 2. Decision

**Reuse verdict: EXTEND existing components — `libs.topics.topic_service` + `libs.telegram.group_sender` + `libs/lab_link` + `apps.lab.services.board_service` (pattern).**
Anchors (probe + catalog, §New
components/concepts below): `libs.topics.topic_service` (topic lifecycle + sweep, reused
1:1 — its card even records the doctor conduit as the awaited 2nd consumer),
`libs.telegram.group_sender` (all group traffic; gains ONE additive method
`send_media_group`), `libs/lab_link` (the seam PATTERN — extended with a read port),
`apps.lab.services.board_service` / `apps.lab.features.board.card_ops` (the mechanism
template `apps/doctor` mirrors — deliberately NOT merged, see D7). Built NEW (narrow, no
catalog neighbour): the §4.10 doctor tables + registry, `libs/doctor_link` (the
potential→doctor seam), the dispatch trigger + retry sweep, the delivery composer.

Architecture per parent §2: `apps/doctor/` mirrors `apps/lab/` (features/board · services
· repositories · adapters · providers); migrations: registry in `call_bot` namespace,
cases in NEW `db/migrations/doctor/`; shared additions in `libs/`.

The load-bearing choices made in THIS design (each argued in §4; two-option calls — no
matrix, per-decision reasons given):
- **D1 — collected-set access = a READ PORT, not a fat sink payload.** New
  `CollectedSetReader` Protocol in `libs/lab_link`, implemented lab-side; the doctor
  adapter re-reads the set fresh on every (re)try. The shipped ф3 sink protocol stays
  untouched; a retry after restart needs no stored payload. (§4.3)
- **D2 — trigger hook = the potential sink adapter, commit-first + supervised
  fire-and-forget + a DB-derived retry sweep.** The DB is the queue: pending = an
  `ANALYSES_COLLECTED` whose `send_id` has no `SENT_TO_DOCTOR`; restart-safe with zero new
  state stores (State rule satisfied by Postgres, not Redis). (§4.5)
- **D3 — program→duty routing lives doctor-side** (`surrogate`/`surrogate_donor` →
  `surrogate_verdict`, `donor` → `donor_verdict`); potential passes the program and knows
  nothing of doctors. (§4.4)
- **D4 — doctor renders run `force_ru()`.** The dispatch executes inside the lab
  operator's update context where `_lang_var` is `uz` — without forcing, doctor cards
  would render Uzbek. Mirror of the lab's `force_uz()`. (§4.7)
- **D5 — guard whitelist = duty holders + their nurses + the active OWNER** (owner
  decision 2026-07-14, superseding the §4.5-5 owner-half: «владелец может писать» in the
  lab AND the doctor groups — lab-guard parity). Managers stay read-only (§4.16-C plain
  «нет доступа» unchanged). The owner's messages are STORED with full attribution (who ·
  when · in what context) by the SAME machinery as everyone's — see §4.8 for the phase
  split. (§4.8)
- **D6 — video delivery degradation:** primary path = re-upload from captured bytes into
  the documents album (parent §4.6-5, live-probed); deterministic fallback when bytes are
  unavailable or over the transport cap = the video rides as its OWN `sendVideo` by
  `file_id` directly above the pack. The dispatch NEVER fails on the video. (§4.9;
  surfaced to the owner as an additive-resilience proposal — the parent fixed only the
  primary path.)
- **D7 — doctor card ops are the lab DISCIPLINE mirrored, not the lab code shared.**
  `post_card_photo`/caption helpers take lab types (`LabSend`, `LabSnapshot`); merging
  would demand per-consumer branches — the wrong-abstraction tripwire (dry §2). The
  doctor gets its own thin `card_ops`/`render` with the same one-choke-point rule. (§4.7)

## 3. Changes — overview

| № | What changes | Files (new °/touched) |
|---|---|---|
| 1 | Registry migration — `doctor_groups` · `doctor_partners` · `doctor_duties` · `nurses` · `doctor_nurse` (§4.10 DDL verbatim) | °`db/migrations/call_bot/023_doctor_registry.sql` |
| 2 | Work-pair migration + namespace — `doctor_cases` · `doctor_case_events`; `doctor` namespace registered; fresh-DB applied-count test moves | °`db/migrations/doctor/001_init.sql`, `db/migrate.py`, `tests/db/test_migrate_fresh_db.py` |
| 3 | `apps/doctor` skeleton — config/registry snapshot, repositories, models (case snapshot), providers, `module` log tag, `main.py` wiring | °`apps/doctor/…` (layout §4.2), `main.py`, `libs/core/logging_config.py` |
| 4 | `libs/lab_link` read port — `CollectedSetReader` + frozen `CollectedSet`/`CollectedSlot` primitives; lab adapter; carry-forward items 2+4 folded in | `libs/lab_link/__init__.py`, °`apps/lab/adapters/collected_set.py`, `apps/lab/mcp_tools.py`, `apps/lab/models/snapshot.py` |
| 5 | `libs/doctor_link` seam — `DoctorDispatcher` port + `DispatchResult`; doctor-side adapter (the ONLY potential→doctor crossing) | °`libs/doctor_link/__init__.py`, °`apps/doctor/adapters/doctor_link.py` |
| 6 | Dispatch trigger — hook in `EventCandidateLabSink.analyses_collected`, `DoctorDispatchService` (potential side), `sent_to_doctor` writer, idempotency on `send_id` | `apps/potential/adapters/lab_sink.py`, °`apps/potential/services/doctor_dispatch.py`, provider file |
| 7 | Dispatch retry sweep — pending = collected-without-sent_to_doctor; scheduled job; stale-pending → `logger.error` (error topic) | `scheduled_jobs.py`, dispatch service (№6) |
| 8 | Doctor board/topic machinery — `DoctorBoardService`: board card `[📂 Топик][📋 Список]`, eager topic + pinned passport card, 📂 blue/green rebuild lifecycle, topic title, snapshot `rounds[]` with FROZEN file ordinals, ONE topic-post seam | °`apps/doctor/services/board_service.py`, °`apps/doctor/features/board/…` (render, card_ops, callbacks, handlers, templates) |
| 9 | Delivery composition — pure composer (`CollectedSet` → ordered messages: УЗИ pack, finding files separate with ⚠️ captions, clean packs ≤10, анкета pack, key numbers, warnings) + sender (documents albums, video re-upload + D6 fallback); `GroupSender.send_media_group` + mock parity | °`apps/doctor/services/delivery.py`, `libs/telegram/group_sender.py`, `tests/mock_server/*` |
| 10 | Doctor-side 📋 checklist render — the collected list, all-✅ («loaded» state) from `CollectedSet` labels | inside №8 render |
| 11 | Guard + bootstrap — writers-derived `is_allowed` (D5), `TopicGroupGuard` per group, «Заключения» board bootstrap, feature `setup(container)` + auto-discovery | °`apps/doctor/features/board/__init__.py` |
| 12 | Topic sweep — `DoctorOverdueTopicSource` (12 h idle; `pending_question` column respected — always false in ф4) + scheduled job | °`apps/doctor/services/topic_sweep_source.py`, `scheduled_jobs.py` |
| 13 | Event + fold — `EventType.SENT_TO_DOCTOR`; blue-waiting branches in `compute_doctor_1st/2nd` (one chronological walk, legacy branches untouched); §4.4-4 invariant; readers checklist: advisor renderer + `_DOCTOR_EVENTS`, report rows, logging-events registry | `apps/potential/models/enums.py`, `compute_doctor_1st/2nd.py`, state models, `advisor_context.py`, `services/report/*` |
| 14 | Manager card renders — blue `🔵 🥼/🥼🥼 {дата} ждём заключение N дн.` line (card + list, `_t(ru, uz)` + UZ test); bold «Отклонения:» header (§4.1-2); carry-forward item 1 (malformed finding entry → loud log) | `render/track_b_doctor_1st_line.py`, `…_2nd_line.py`, `track_b_analyses_line.py` or `full_text_block.py`, `compute_analyses.py` |
| 15 | Close seatbelt — `close_send` refuses in code while a verdict is pending (reusable predicate over the fold state) | `apps/potential/mcp_producer_tools.py`, fold helper |
| 16 | 👑 replace everywhere + knowledge sync — program icon `🤰👶` → `👑` (5 code sites + topic-icon id `5357107601584693888`), system spec draft `docs/system/apps/doctor/`, manager-skill rows, E2E happy+failure paths | `list_view.py`, report `summary.py`/`detail.py`, lab `render.py` ×2 dicts, docs, skills, tests |

## 4. Detail

### 4.1. What ф4 delivers, in one walkthrough

The lab operator confirms the final slot → `mark_collected` flips the snapshot →
`_report_collected` calls the sink → the potential adapter writes `ANALYSES_COLLECTED`
(existing, unchanged) **and then fires the dispatch** (№6): route by effective program →
the doctor adapter resolves the primary duty holder + group → doctor case row (or the
existing one), eager personal topic + pinned passport card, board card in «Заключения»,
full delivery (№9) into the topic → the potential side writes `SENT_TO_DOCTOR` → the fold
turns the manager's card blue: `🔵 🥼 сегодня ждём заключение`. The manager pressed
nothing; the doctor group saw a card + topic + every file with every deviation visible
without opening a single file (§4.6-5). No toast, no ping (§4.1-1).

### 4.2. `apps/doctor` package layout (proposed — owner approves with this doc)

Mirrors `apps/lab` one-to-one (parent §2 placement; python-layered-architecture reread —
same layering: features → services → repositories, adapters at the edges, providers
per-file):

```
apps/doctor/
  __init__.py
  config.py                 # DoctorGroupConfig + registry snapshot types (frozen)
  models/
    enums.py                # DoctorDuty, DoctorEventType, RoundKind (StrEnum)
    snapshot.py             # DoctorCaseSnapshot: rounds[] + pinned_message_ids (§4.10)
    case.py                 # DoctorCase row model
  repositories/
    registry_repo.py        # doctor_groups/partners/duties/nurses reads
    case_repo.py            # doctor_cases + doctor_case_events + snapshot CAS
  services/
    board_service.py        # topic/card lifecycle (№8)
    delivery.py             # composer + sender (№9)
    topic_sweep_source.py   # (№12)
  adapters/
    doctor_link.py          # implements libs/doctor_link.DoctorDispatcher (№5)
  features/board/
    __init__.py             # setup(container): guard + filters + bootstrap (№11)
    handlers.py callbacks.py render.py card_ops.py templates.py filters.py
  providers/                # one file per domain provider (DI §6 auto-discovery)
    registry.py board.py dispatch.py
```

`main.py` gains the same three lines every app has (import `get_all_providers as
get_doctor_providers`, add to `make_async_container`, add the `auto_discover` loop
entry); `libs/core/logging_config.py::_add_module` gains `doctor` → `doctor` (logging.md
§1 — new top-level project). NOT «zero edits elsewhere» at the app level — that clause
covers providers WITHIN an app; a new app is wired in the composition root by design.

### 4.3. `libs/lab_link` — the `CollectedSetReader` port (D1)

```python
class CollectedSlot(frozen dataclass):     # primitives only (seam discipline)
    slot_id: str            # PanelItem.id
    label_ru: str           # PanelItem.label_ru (rides the seam as text, as today)
    kind: Literal["analysis", "ultrasound"]
    is_document: bool       # анкета pages
    file_id: str | None     # Telegram file_id as captured
    file_kind: Literal["photo", "document", "video"] | None
    form_date: date | None
    conclusion: str | None; recommendation: str | None; has_finding: bool
    parameters: tuple[CollectedParameter, ...]   # name/value/unit/reference/flag

class CollectedSet(frozen dataclass):
    send_id: int; program: LabLinkProgram
    passport_file_id: str; passport_name: str | None
    slots: tuple[CollectedSlot, ...]

class CollectedSetReader(Protocol):
    async def collected_set(self, send_id: int) -> CollectedSet: ...
```

Implemented by °`apps/lab/adapters/collected_set.py` over `LabRepository.read_snapshot` +
`panel_items` (labels). Provided by `LabProvider`, consumed by the doctor adapter (№5) —
`apps/doctor` imports `libs/lab_link` only, never `apps/lab` (hand-off GOTCHA respected).
Why a port and not a fat sink payload: (a) the retry sweep re-reads the CURRENT truth
after any failure/restart — no payload persistence problem; (b) the ф3-shipped
`CandidateLabSink` protocol stays untouched; (c) the same reader serves ф6's re-dispatch
and ф7's `read_case_file` resolution later.

**Multi-file slot resolution (verified in code 2026-07-14 — deterministic, no open
question):** the snapshot's `Slot.file_id` holds only the LATEST accepted file
(`slotting.py::_is_newer` replacement); the per-file journal is
`lab_events(ANALYSIS_SLOTTED)` — one append-only event per accepted (file_id,
panel_item), written at `lab_intake_service.py::record` (the existing
`idx_lab_events_slotted_file_id` serves the lookup). File transport kind, size, and the
GCS ref come from `call_bot.files` via `libs/files` `FilesRepository` (`FileRecord`:
`telegram_file_id` · `gs_uri` · `mime` · `size_bytes` — capture stores every partner file
unconditionally, foundation §10). The adapter's selection rule per slot: `analysis`
slots → the current `Slot.file_id` only (an older superseded fill never rides);
`ultrasound` slots → the current file (бланк) + every slotted file of that slot whose
`mime` is `video/*` (video and бланк legitimately coexist in one slot — LAB2d); the
`is_document` анкета slot → ALL slotted files (the pages). `file_kind` in `CollectedSlot`
derives from `mime`; `size_bytes` feeds the D6 transport-cap check.

**Carry-forward folded in here (hand-off «NOT DONE» items):**
- item 2 — a rejected `blood_type` value from the LLM tool now logs
  `lab_blood_type_rejected` (WARNING) in `apps/lab/mcp_tools.py` instead of silent drop;
- item 4 — `finding_entries()` (`apps/lab/models/snapshot.py`) additionally requires the
  slot's panel kind to be `ultrasound` — a hallucinated `has_finding` on a blood slot can
  no longer render as a ⚠️ УЗИ line (defense-in-depth the ф3 reviewers left open).
- item 1 rides №14 (same file family); item 3 (BloodType end-to-end typing) is DEFERRED —
  a type-hardening refactor with no ф4 behaviour, stays in the owner-proposals ledger.

### 4.4. `libs/doctor_link` — the dispatch seam (D3)

```python
class DispatchResult(frozen dataclass):
    case_id: int; doctor_id: int; round_no: int

class DoctorDispatcher(Protocol):
    async def dispatch_case(
        self, *, contact_id: int, program: LabLinkProgram, send_id: int,
        girl_name: str, manager: str | None,
    ) -> DispatchResult: ...
```

Stdlib/typing-only module (the `lab_link` drift-lock pattern — same test added).
The doctor adapter resolves: program → duty (`surrogate`/`surrogate_donor` →
`surrogate_verdict`; `donor` → `donor_verdict`) → the active PRIMARY `doctor_duties` row
(§4.10 partial-unique guarantees exactly one) → its group; pulls the set via
`CollectedSetReader` (§4.3); runs №8 + №9; returns ids for the event payload. A missing
registry row (no active primary for the duty) raises a dedicated `DoctorNotConfiguredError`
— the trigger logs and the sweep keeps retrying (§4.5): after the owner seeds/fixes the
registry and restarts, the pending girls dispatch themselves (§4.1-5 «the girl is never
lost»). Registry is a boot snapshot like the lab's (`LabNotLoadedError` precedent).

### 4.5. Dispatch trigger + always-leaves retry (D2)

**Hook point** (the parent left it to this phase): `EventCandidateLabSink
.analyses_collected`, AFTER the milestone insert commits. The inline attempt runs as a
supervised fire-and-forget task (strong-ref set + done-callback, error-handling.md §7) so
the lab's `mark_collected` tool never waits on doctor-group Telegram I/O. Rejected
alternative — hooking inside `apps/lab`: the lab knows neither `candidate_events` nor the
effective program, and the seam would invert.

**The retry sweep** (№7) — the DB is the queue, no new state store:
```sql
pending := ANALYSES_COLLECTED events (payload->>'send_id') having NO
           SENT_TO_DOCTOR event with the same send_id for the same contact
```
One indexed query per run (piggybacks the existing `(contact_id, event_type)` access
paths; exact index — Plan). Runs from `scheduled_jobs.py` every ~5 min + once at startup
(the lab-topic-sweep precedent). Skips rows younger than ~2 min (closes the race with the
in-flight inline attempt). A pending row older than 1 h → `logger.error
("doctor_dispatch_stuck", …)` every sweep → error topic (§4.1-5's «genuinely cannot»
notification; TelegramErrorHandler dedup keeps it from spamming).

**Idempotency & commit point:** `SENT_TO_DOCTOR` is written (milestone-style
SELECT-then-skip on `send_id`, the sink's own C17 pattern) only AFTER `dispatch_case`
returns — it IS the commit mark the sweep keys on. Doctor-side idempotency: `doctor_cases`
UNIQUE `(contact_id, doctor_id)` + `ensure_personal_topic`'s Redis-keyed create; a round
with this `send_id` already in `snapshot.rounds[]` → the adapter returns the recorded
result without re-posting. Delivery is AT-LEAST-ONCE: a crash between file posts and the
event write re-delivers into the same topic on retry — visible, harmless duplicates
accepted over any chance of a lost girl (grill §5.4).

**Event payload** (§4.11 shape + the additive idempotency key):
```
sent_to_doctor: case_id · doctor_id · round_no · round_kind='primary' · send_id ·
                slots: [{slot_id, label_ru}]        # what was dispatched, for HISTORY
```

### 4.6. Registry + work tables (№1–2)

DDL exactly as parent §4.10 (registry in `call_bot/023_doctor_registry.sql`; work pair in
°`db/migrations/doctor/001_init.sql`). `db/migrate.py` namespace list gains `doctor`;
`test_migrate_fresh_db.py` applied-count moves (37 → 39 — the ф3 GOTCHA flip: ф4 DOES
migrate, `/db-audit` becomes a triggered Post-work gate). Indexes per §4.10 comments:
`doctor_duties` partial UNIQUE `(duty) WHERE is_primary AND is_active`; `doctor_cases`
`(doctor_id)` + sweep partial `(last_activity_at) WHERE topic_thread_id IS NOT NULL AND
NOT pending_question`; `doctor_case_events` `(case_id, created_at)` + `(event_type)`.
`DoctorCaseSnapshot` (frozen Pydantic, `LabSnapshot` pattern): `rounds: [{no, kind,
send_id, board_card_message_id, topic_card_message_id, verdict_message_id: null,
chosen_kind: null, file_refs: […]}]` + `pinned_message_ids` — ф5/ф6 fill the null fields
additively (extension principle §4.10). Deploy day: both tables start EMPTY; the only
manual step is seeding the registry (setup, not data) — LAB acceptance seeds by
hand/script; the lab-access-mcp extension arrives separately (§4.5-5).

**Grill-3 HARD constraint (parent §5.3) laid HERE:** `file_refs` entries carry a per-case
append-only ordinal `file_no` FROZEN at dispatch capture — `max(existing) + 1…`, never
re-sorted, shared later by ф5's STATE file list and ф7's `read_case_file`/`deliver
file_no`. The ordinal is assigned in exactly one place (the №8 capture step).

### 4.7. Doctor board/topic machinery (№8, №10; D4, D7)

Mirrors the lab flow verbatim with doctor renders:
- **Board card** in «Заключения» (renamed General, `GENERAL_THREAD_ID` — the lab's
  F-2A-1 handling comes free with `GroupSender._general_to_none`): photo = passport,
  caption `🤰 Каримова Камила · 28 мая` (program emoji · girl name · dispatch date; no
  verdict tail in ф4 — it is ф5's additive edit), keyboard `[📂 Топик] [📋 Список]`
  (§4.6-1). No arrival buttons — documents travel, not the girl.
- **Eager topic** at dispatch (the `_maybe_eager_topic` pattern: any Telegram failure
  degrades to the lazy blue 📂, the dispatch itself never fails on it) + pinned passport
  card = the topic anchor; topic title `🔵 Фамилия И.О. (Manager)` (§4.6-3 glyph rule —
  ф4 knows only the 🔵-waiting glyph; ф5 adds verdict glyphs); topic icon by program
  (🤰/👶/👑 ids, §4.6-4).
- **📂 lifecycle** = lab copy (§4.6-2): swept → blue callback button → press → 1:1
  rebuild from `snapshot.rounds[].file_refs` + re-pin from `pinned_message_ids`, link in,
  toast, green. The F-Z4a thread-gone self-heal is copied with the delivery path.
- **📋 Список** (№10): the collected checklist, all-✅ «loaded» rows from
  `CollectedSet` labels — the doctor sees the set is complete (§4.6-1).
- **ONE topic-post seam** (grill-5 §5.5): every message the doctor side posts into a
  topic goes through a single `post_to_topic(...)` choke point in
  `DoctorBoardService` — ф7's deliveries-map write will attach there; a drift-lock test
  enumerates senders already in ф4 so no second path grows in the meantime.
- **`force_ru()`** (D4) wraps every doctor render — the dispatch runs inside the lab
  operator's `uz` context; without forcing, `_t` would emit Uzbek into a hard-RU group
  (§4.5-3). Doctor templates are `_t(ru, uz)` like everything (bilingual rule) but the
  surface pins RU exactly as the lab pins UZ.
- Pins in ф4: the passport card per round (§4.8-1's passport pin). Verdict pins are ф5.

### 4.8. Guard + membership (№11; D5 — owner decision 2026-07-14)

`is_allowed(chat_id, user_id)` = user has an active `doctor_duties` row in THIS group's
registry OR is a nurse of such a duty holder (`doctor_nurse`) — derived at check time
from the boot snapshot + a request-scope nurse lookup, never stored (§4.10) — **OR is an
active OWNER** (owner 2026-07-14: «в лаборатории и в группе врача владелец может
писать»; the exact lab-guard bypass, `apps/lab/features/board/__init__.py::
_make_is_allowed` precedent). This SUPERSEDES the parent §4.5-5 owner-half (a dated
amendment is recorded there); MANAGERS stay read-only members — a manager write gets the
plain deleted-message + «нет доступа» hint (§4.16-C unchanged).

**Owner-message attribution + storage** (the second half of the owner's decision: «и это
так же сохраняется в базу под чётким айди — кто, когда, зачем»): in the LAB this already
holds (guard bypass + the ф2 `brain_dialogs` capture records every turn with `actor_id`;
`lab_events.created_by` attributes writes). In the DOCTOR group ф4 ships NO message
handler at all (the brain is ф5) — nobody's messages, doctors' included, are consumed or
stored yet; that is the phase map, not a hole. ф4's obligations: (a) the guard lets the
owner through (this section); (b) this decision is RECORDED for the later phases — ф5's
§4.18-A1 ROLE attribution must resolve the OWNER as a named speaker (role from the
managers table, not `doctor_partners`), and ф7's `doctor_message` envelope + the ф2
capture then store his messages exactly like a doctor's, id + timestamp + dialog context.
Carried into the hand-off so the ф5/ф7 sessions cannot miss it.

`TopicGroupGuard` itself is reused 1:1 with `board_topic_id=GENERAL_THREAD_ID`.
Bootstrap: rename General → «Заключения» + pinned header (lab `_bootstrap_boards`
pattern; header text minimal — the full board-header wording belongs to the
lab-access-mcp design per §4.6-4).

### 4.9. Delivery composition (№9; D6)

Split PURE from I/O so the packing logic is table-testable:
- **Composer** (pure function): `CollectedSet` → ordered `DeliveryMessage` list per
  §4.6-5: main УЗИ pack (video + clean заключения, one bold `УЗИ:` caption naming organs
  + the always-visible key numbers: эндометрий, АФК справа/слева — from `parameters`),
  each `has_finding` file as its OWN message with `⚠️` caption (conclusion verbatim +
  key numbers + `Рекомендовано:`), clean lab analyses in packs ≤10 grouped with bold
  `Кровь:`-style captions, deviation-carrying analyses separate with ⚠️ lines, the анкета
  pack (`<b>Анкета</b>`, §4.6-5 harvest rule — PRIMARY rounds always carry it), warnings:
  `⚠️ Заключение узиста не приложено` (video without бланк), `⚠️ Эндометрий в заключении
  не указан`. Captions are CODE-composed from stored slot data — nothing invented, the
  sonographer's words verbatim (§4.6-5). Doctor-2 composition (§4.6-9): for a PURE donor
  girl her panel already IS the donor slice; the «Заключение 1-го врача» supplement
  physically cannot exist before ф5/ф6 verdicts — the composer's supplement slot ships
  EMPTY in ф4 and ф6 fills it (recorded so ф6 does not re-design).
- **Sender**: albums via NEW `GroupSender.send_media_group` (paced like every send;
  all items `type=document` — «как файлы», live-probed in the parent §4.6-5); the video
  re-uploaded from captured bytes (GCS / local Bot API disk — capture stores GCS
  unconditionally, foundation §10) as a document inside the album; **D6 fallback**: bytes
  unavailable / transport cap (cloud Bot API upload ≤50 MB — the 171 MB acceptance video
  needs the local Bot API server, a known conveyor deploy prerequisite) → the video goes
  as its own `send_video(file_id)` directly above the pack (file_id re-send is free and
  size-unlimited) and the album ships without it. Either way the dispatch completes.
- **Mock parity (testing.md MANDATORY):** `sendMediaGroup` exists in
  `tests/mock_server/methods/media.py`; `GroupSender.send_media_group` is new production
  surface → verify the route serves the documents-album shape, add the mock-feature test
  if missing, run `/mock-sync` — same phase.

### 4.10. Event + folds + readers checklist (№13)

`EventType.SENT_TO_DOCTOR = "sent_to_doctor"` (payload §4.5). Fold: `compute_doctor_1st`
/ `compute_doctor_2nd` each gain ONE new branch in the SAME chronological walk (the
`compute_analyses` precedent §4.11 — legacy `ACTION_SCHEDULED(kind=doctor_*)` /
`ANALYSIS_RESULT` branches untouched, latest event wins): `SENT_TO_DOCTOR` (routed to
this doctor) → state kind `ACTIVE` + additive fields `sent_on: date`, `awaiting_conclusion
= True`, `send_id`. Kind `ACTIVE` keeps the existing `PriorityGroup.DOCTOR_1ST/2ND`
ladder working with ZERO new priority code (§4.2 — doctor girls float up automatically).
§4.4-4 invariant: routing is single-target at «собрано», so two blue dispatch lines
cannot coexist; asserted by a fold unit test, and later phases may rely on it.

**Readers checklist (§4.11 — every consumer, tasked explicitly at Plan):**
1. folds — the two branches above (+ the state models);
2. `advisor_context.py` — `SENT_TO_DOCTOR` joins `_DOCTOR_EVENTS` (`HistoryScope.DOCTOR`
   awaits exactly this) + a renderer line «отправлена 1-му/2-му врачу» (§4.15-2 wording);
3. reports — `detailed_rows.py` / `summary_tables.py` rows for the new type;
4. the unseen fold — NOT touched in ф4 (`doctor_message` is ф7); recorded here so the
   checklist shows a conscious skip, not a miss;
5. `docs/potential/logging-events.md` + the doctor project's own registry — new events.
Plan-stage rule: `grep` every consumer of `candidate_events` and task each one.

### 4.11. Manager card renders (№14)

- Blue line, `track_b_doctor_1st_line.py` / `…_2nd_line.py`: the `awaiting_conclusion`
  state renders `🔵 {🥼|🥼🥼} {date} ждём заключение` (+ `N дн.` from day 1, the
  `waiting_results` template family, counter via `business_today()` — timezone.md; the
  date format via the existing `format_date_with_relative` family §4.1-3). List shows it
  automatically (fold → same computed state, §0). All strings `_t(ru, uz)` + a UZ-branch
  test (templates.md §11).
- §4.1-2: bold `<b>Отклонения:</b>` header above the deviation bullets in the collected-
  analyses expandable (clean panel line unchanged); HTML-escape discipline per the
  existing accordion boundary (templates.md §13).
- Carry-forward item 1: a malformed finding entry in `compute_analyses.py` now logs
  loudly enough to reach the error topic (`logger.error`, tolerant-parse C22 pattern
  kept — render never crashes).

### 4.12. Close seatbelt (№15; §4.15-5 / §4.1-4)

A reusable pure predicate (fold-level, e.g. `pending_doctor_verdict(card) -> str | None`
returning the blocking doctor's label) checked inside `_run_close_send` BEFORE any write:
pending verdict (either doctor's `awaiting_conclusion`) → the tool refuses with the
bilingual reason (refusal written per §D-4.6 discipline; the brain also sees the pending
verdict in HISTORY and refuses in words first — that brain rule ships with ф5's brain
work, the CODE seatbelt ships NOW). Designed reusable for later stages (treatment,
analyses-other) per §4.1-4 — the predicate takes the card state, not the tool context.

### 4.13. 👑 replace (№16 first half; §4.6-4)

`🤰👶` → `👑` at every code site (enumerated by repo grep 2026-07-14):
`apps/potential/features/potential_pipeline/render/list_view.py:63` (`_PROGRAM_ICONS`) ·
`apps/potential/services/report/templates/summary.py:62` · `…/detail.py:30` ·
`apps/lab/features/board/render.py::program_emoji` · `PROGRAM_TOPIC_ICON
[SURROGATE_DONOR]` → `"5357107601584693888"` (the 👑 sticker id, live-fetched in the
parent) · the `enums.py:59` comment. Doctor-side icons are born 👑-correct. Plan re-runs
the grep repo-wide (relocation-completeness rule) — manager-skill/spec tables
(`potential-track-b`, `potential-main-card`, `qa-report` — currently showing the stale
`🤰🥚`) sync in the same phase via the knowledge-sync gate. Existing lab topics keep
their old icon (icons are set at creation; no retro-edit — accepted, they age out).

### 4.14. Logging & error discipline

Every new path emits `structlog` per logging.md: `module=doctor` tag (№3);
`doctor_dispatch_started/completed` with `contact_id`/`send_id`/`case_id`/`round_no`;
`doctor_topic_opened_*`, `doctor_delivery_*` (the lab event-name family);
`doctor_dispatch_stuck` at ERROR (§4.5). The guard logs denials as the lab does. No PII
rules change (names ARE logged per logging.md §2). Retry: external Telegram I/O rides
`GroupSender`'s built-in pacing/RetryAfter handling; DB/Redis per the standing
no-stamina-for-local rule.

### 4.15. Knowledge sync (№16 second half)

Draft with this design; finalize at Execute (knowledge-sync gate): °`docs/system/apps/
doctor/core.md` (system spec: tables, dispatch flow, delivery composition, guard) ·
`docs/system/apps/lab/*` touched rows (collected-set reader) · manager skills: the
potential card/list skills gain the blue 🥼 line + 👑; `docs/potential/logging-events.md`
+ doctor registry. NO LLM brain ships in ф4 (doctor brain = ф5) → no `dev-ai-brain` pass.

### 4.16. Task-count feasibility (ceiling relaxed by the owner)

**The ф4 ceiling is 18** — owner 2026-07-14 in chat («можно больше задач чем 16, если
будет 18 тоже сойдёт»), a ф4-specific relaxation of the §4.23-A ≤16 rule (dated note
added at the parent's task-budget bullet; the general rule stands for ф5+).
Change→task clustering estimate: №1+№2 = 2 · №3 = 1 · №4 = 2 (port+adapter / carry-forward
pins) · №5 = 1 · №6+№7 = 2 · №8+№10+№11 = 3 · №9 = 2 (composer / sender+mock-parity) ·
№12 = 1 · №13 = 1 · №14 = 1 · №15 = 1 · №16 = 1 (+E2E inside the feature tasks) — **≈ 15–16
tasks** with 2 tasks of slack under the relaxed ceiling: Plan may split the two widest
clusters (№8 board/topic; №13 fold+readers) instead of cramming. Verdict: fits
comfortably; no re-slice needed. If Plan somehow counts 19+ → STOP, back to the owner
(the §4.23-A hatch, now at 18); the natural ф4b cut remains №9 delivery composition.

## 5. Grill results

Pre-mortem («3 months later it failed — why?»), red-team, inversion, prerequisite
feasibility — run 2026-07-14:

1. **Uzbek doctor cards** — the dispatch runs in the lab operator's `uz` render context;
   without `force_ru()` every doctor caption comes out Uzbek. MITIGATED NOW (D4 + a test
   asserting the RU branch under `_lang_var.set("uz")`).
2. **Double dispatch** (inline attempt vs sweep vs poller replay) → duplicate topics/
   cards. MITIGATED: commit mark = `SENT_TO_DOCTOR` (milestone SELECT-then-skip on
   `send_id`); UNIQUE `(contact_id, doctor_id)` case; round keyed by `send_id`; the sweep
   skips rows younger than the in-flight window (§4.5).
3. **Video kills the dispatch** — 171 MB re-upload impossible on cloud Bot API / GCS byte
   fetch fails → without a fallback the girl never reaches the doctor. MITIGATED NOW (D6
   deterministic fallback: video by `file_id` as its own message; dispatch never blocks
   on the video). Residual: on plain-cloud prod the album carries no inline video —
   accepted, the file still arrives.
4. **Partial delivery + retry re-posts files** (crash between album 2 and the event
   write). ACCEPTED: at-least-once, visible duplicates in the topic, zero data loss; a
   dedup ledger is deliberate YAGNI (§4.5). The acceptance scene includes a forced retry.
5. **Deploy-day drift on legacy girls** — a fold edit that touches the legacy branches
   would repaint old cards (§1(e)). MITIGATED: branches are ADDITIVE in the same walk; a
   fixture test replays prod-shaped legacy doctor events (`ok`/`treatment_needed`/
   `rejected`) and asserts byte-identical states before/after.
6. **Registry mis-seed** (no active primary duty) → dispatch has no target. MITIGATED:
   `DoctorNotConfiguredError` + sweep retry + 1 h stale escalation to the error topic;
   the girl dispatches after the fix with no manual replay (§4.4/§4.5).
7. **File-number instability** (parent grill-3) — ordinals frozen at capture, one
   assignment site, append-only across rounds (§4.6). MITIGATED NOW.
8. **A second topic-post path grows** (parent grill-5) — the deliveries map in ф7 would
   miss it. MITIGATED NOW: single `post_to_topic` seam + a drift-lock enumerating senders.
9. **Inline trigger slows the lab tool** — dispatch is supervised fire-and-forget; the
   lab's `mark_collected` returns immediately; failures land on the sweep. MITIGATED (§4.5).
10. **A manager writing into a doctor group gets deleted-with-hint** and is confused.
    ACCEPTED per §4.16-C (the plain «нет доступа» hint is shown, not silence). The OWNER
    writes freely — decided 2026-07-14 (D5), lab parity; his messages' storage phase
    split is recorded in §4.8 so ф5/ф7 cannot drop it.

**Red-team extras:** concurrent «собрано» for the same girl is impossible (one active
send per girl — existing invariant); a swept topic mid-delivery self-heals via the F-Z4a
copied branch; `CollectedSetReader` returning a set whose slots changed since the trigger
(operator re-filled) is FINE — the reader is the current truth and the retry delivers the
newer set. Inversion: no pings, no stored round/gate state, no brain in the chain, no
verdicts without ф5 — none of the failure-guaranteeing moves is present. Prerequisite
feasibility: owner-side setup = two forum groups + registry seed rows + bot admin — the
exact proven lab rollout; every external bet (documents album with mp4, topic icon id,
GCS capture, local Bot API for big files) was live-spiked in the parent design (§5
Prerequisite block) — no new external dependency is introduced by ф4, so no new spike is
required.

## 6. Self-review

Passed 2026-07-14: **contradictions** — checked against the parent slices item-by-item
(§4.1-1..5, §4.5, §4.6-1..5/9/10, §4.8-1, §4.10, §4.11, §4.15-5, §4.16-C, §4.4-4, §4.2 —
each lands in exactly one §3 row; §4.6-9's doctor-1-conclusion supplement explicitly
deferred to ф6 with the reason); **duplication** — cites the parent, restates nothing
normative; **ambiguity** — every «Plan detail» is named as such with its owning task row;
**scope** — feasibility argued in §4.16 against the owner-relaxed ceiling of 18, with a
named hatch; **edge cases** — grill items 1–10; **unproven assumptions** — the one soft
spot flagged at first review (multi-file slot resolution) was ELIMINATED by reading the
code (2026-07-14 second pass): the §4.3 selection rule now cites `slotting.py::_is_newer`,
`lab_intake_service.py::record` (ANALYSIS_SLOTTED journal) and `libs/files` `FileRecord`
(`mime`/`size_bytes`/`gs_uri`) — nothing load-bearing remains assumed. Owner decisions of
2026-07-14 (owner-write + attribution; ceiling 18) folded into §1/§2-D5/§4.8/§4.16 and
amended in the parent (§4.5-5, §4.16-C, §4.23-A budget bullet) — decision-reversal sweep
run over both docs. Language: English throughout, RU UI strings verbatim.

## 7. Out of scope

- Verdicts, verdict-kind buttons, the doctor brain, interrogation, §4.18-A group dialog
  mechanics — ф5. ДИФ/Вылет gate arming, plan hints, rounds 2+/secondary cards/reply
  chain, the §4.1-6..8 branching and stop renders, ОЖИДАЕТСЯ/CALENDAR — ф6.
- Messaging both ways, 💬 badges/inbox, `doctor_message`, `read_case_file`,
  `deliver_to_topic file_no`, the deliveries map itself (ф4 only lays the single seam) — ф7.
- File triage, girl-less shelf — ф8; program questions, repeat entries — ф9.
- lab-access-mcp doctor-group management (groups are seeded by hand for acceptance).
- BloodType end-to-end typing (carry-forward item 3) — deferred, owner-proposals.
- Deployment — owner-authorized big-bang, unchanged.

## New components/concepts

Reuse probe run 2026-07-14 — `uv run python -m tooling.dry.probe.reuse_probe "doctor
group registry duties table partner nurse whitelist, doctor case work table case events
snapshot rounds, doctor dispatch trigger on analyses collected retry sweep reconciler,
collected set reader port lab snapshot slice primitives, doctor board card topic delivery
pinned passport card checklist render, delivery composition media packs findings separate
captions video re-upload, blue doctor waiting line ждём заключение fold branch
sent_to_doctor, doctor topic sweep source overdue idle, program icon crown replace
surrogate donor, close send seatbelt pending verdict refuse" --area apps/lab --area
apps/potential --area libs`. Report (condensed):
- **Similar symbols:** generic-word noise only (`libs.core.i18n` `current_lang`/
  `detect_lang`, `libs.core.config` `LabBindingConfig`/`Settings`) — no functional twin
  for any ф4 piece; 1801 raw matches, top hits all infrastructure the design already
  REUSES rather than rebuilds.
- **Similar features:** `docs/system/apps/lab/general-board.md` (the lab board — the SAME
  mechanism the doctor board extends; confirms the mirror-not-merge shape) ·
  `history-scoping.md` (HistoryScope.DOCTOR — the ready slice §4.10 consumes) · the
  logging-events registries (the doctor events extend the same registry pattern).
- **Duplicate families in area: 0** (repo total 34 — none touched; the doctor
  handlers/renders MUST NOT add instances to the pre-existing potential render families —
  re-probe at Plan per the standing rule).

**Reuse verdict: extend existing components** — `libs.topics.topic_service` ·
`libs.telegram.group_sender` (+1 additive method) · `libs/lab_link` (read port added) ·
`TopicGroupGuard` · the `apps.lab.services.board_service`/`apps.lab.features.board.
card_ops` discipline mirrored (NOT merged — wrong-abstraction tripwire, D7). Build new
(no catalog neighbour): §4.10 tables + registry snapshot, `libs/doctor_link`, the
dispatch trigger/sweep, the delivery composer. Consistent with the parent's catalog
re-probe (2026-07-12), which already confirmed «build new» for the doctor case tables.
