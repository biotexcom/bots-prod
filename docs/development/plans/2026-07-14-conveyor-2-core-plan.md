# conveyor-2-core (ф4) — implementation plan

> Date: 2026-07-14 · Stage: Plan (executor = `dev-execute`, fresh session, zero context).
> Design (the spec): `docs/development/plans/2026-07-14-conveyor-2-core-design.md` — §3 is the
> 16-change map this plan implements; §4 the detail. Parent spec of record:
> `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` (open ONLY the sections a task
> cites). Hand-off: `docs/development/handoff/conveyor-2-core.md`.

**Goal:** when a girl's lab panel reads «собрано» (`ANALYSES_COLLECTED`), a deterministic code
path delivers her card + personal topic + full file set into the RIGHT doctor's Telegram group,
retries until it lands, and turns the manager's card blue (`🔵 🥼 {дата} ждём заключение N дн.`).

**Architecture:** new `apps/doctor` package mirroring `apps/lab` (features/board · services ·
repositories · adapters · providers); two new migrations (registry in `call_bot`, work pair in a
NEW `doctor` namespace); a read port `CollectedSetReader` added to `libs/lab_link`; a new seam
`libs/doctor_link` (the ONLY potential→doctor crossing); the dispatch trigger hooks
`EventCandidateLabSink.analyses_collected` (supervised fire-and-forget) with a DB-derived retry
sweep (`ANALYSES_COLLECTED` without `SENT_TO_DOCTOR` per `send_id`).

**Tech stack:** Python 3.13, aiogram 3.29.1 (installed; probed 2026-07-14), asyncpg, Dishka,
structlog, pytest-asyncio (`asyncio_mode=auto`, `-n auto`). No new external dependency.

## 0. Context briefing — READ FIRST (in this order)

1. The design, in full: `docs/development/plans/2026-07-14-conveyor-2-core-design.md`.
2. Parent §4.10 (lines 859–979: DDL — copy verbatim), §4.6-1..5/9/10 (471–621: delivery renders,
   owner-approved RU captions verbatim), §4.1-1..5 (145–197), §4.5 (404–470), §4.16-C
   (1402–1413), §4.11 (980–1058), §4.8-1..4 (734–773), §4.4-4 (398–402).
3. Mirror sources (transcribe the discipline, never import across apps):
   `apps/lab/services/send_service.py` · `apps/lab/services/board_service.py` ·
   `apps/lab/features/board/__init__.py` · `apps/lab/features/board/render.py` ·
   `apps/lab/features/board/card_ops.py` · `apps/lab/providers/lab.py` ·
   `apps/lab/services/topic_sweep_source.py` · `scheduled_jobs.py`.
4. Trigger/seam sources: `apps/potential/adapters/lab_sink.py` · `libs/lab_link/__init__.py` ·
   `apps/lab/adapters/lab_link.py` · `libs/files/model.py` + `libs/files/repo.py` ·
   `libs/topics/topic_service.py` · `libs/telegram/group_sender.py`.
5. Ground truth for delivery renders: `others/acceptance/anylysis/` — 16 real files of one girl
   (5 УЗИ заключения, 9 lab PDFs, a 171 MB УЗИ video, a summary PDF). Open them at T9.
6. Rules already auto-loaded each session: `CLAUDE.md`, `.claude/rules/*` (notably
   `dependency-injection.md`, `handlers.md`, `middleware.md`, `error-handling.md`, `logging.md`,
   `templates.md`, `timezone.md`, `database.md`, `testing.md`).

### Global constraints (exact values)

- Task ceiling ф4 = **18** (owner 2026-07-14). This plan holds **18 tasks** — no scope may be
  added without going back to the owner.
- Commits: one commit per green task, pre-authorized. **Exclude the stray dirty files**
  `docs/development/plans/2026-07-10-dry-4-research-brief.md` and `tooling/dry/probe/kpi.json`
  from EVERY commit (they belong to the parallel dry-4 session) — always `git add` by explicit
  pathspec, never `git add -A`.
- Test command for any done/green claim: `pytest tests/` (full suite, ~30 s). Narrow to a
  subdir only inside a tight edit-run loop.
- Lint: `/lint` (ruff + mypy) per task; code in this plan already fits ≤88 cols.
- Telegram group traffic goes ONLY through `GroupSender` (never `bot.send_*` directly).
- Doctor renders are hard-RU: every doctor-facing render entrypoint calls `force_ru()`
  (Grill-1: the dispatch runs inside the lab operator's `uz` context). Templates still
  `_t(ru, uz)` + a UZ-branch test (templates.md §11).
- Cross-app imports FORBIDDEN: `apps/doctor` imports `libs/*` only (never `apps/lab`,
  `apps/potential`); `apps/potential` reaches doctor ONLY via `libs/doctor_link`.
- At-least-once delivery: a retried dispatch may re-post files into the same topic — accepted
  (grill §5.4). `SENT_TO_DOCTOR` is the commit mark.
- `file_no` ordinals: per-case append-only, FROZEN at dispatch capture, assigned in exactly ONE
  place (`DoctorCaseRepository.apply_to_snapshot` mutation inside
  `DoctorBoardService.record_round` — T8). Grill-3 HARD constraint.
- ONE topic-post choke point: every doctor-topic message goes through
  `DoctorBoardService.post_to_topic` (or the card helpers in `card_ops.py`) — drift-locked
  (T8). Grill-5 HARD constraint.
- Cloud Bot API upload cap: `50 MB` (`_CLOUD_UPLOAD_CAP_BYTES = 50 * 1024 * 1024`). Album size:
  2–10 items; a 1-file «pack» is sent as a single document, never `sendMediaGroup`.
- Deploy-day zero movement: fold branches are ADDITIVE; a legacy-events replay test asserts
  byte-identical states (T13).

## 1. Skill audit trail (§2 of dev-plan)

| Skill | Verdict | Why / proof |
|---|---|---|
| python-idioms | READ in full | every task writes new code (guard clauses, EAFP, comprehensions) |
| error-handling-patterns | READ in full | trigger/sweep/delivery error paths; handler matrix; narrow catches |
| structured-logging | READ in full | every new path emits events; contextvars `flow_run_id` |
| python-testing-strategies | READ in full | TDD steps at unit/integration/E2E layers |
| python-layered-architecture | READ in full | new `apps/doctor` package; Protocol seams; layer contracts |
| python-design-patterns | READ in full | new Protocols (`CollectedSetReader`, `DoctorDispatcher`), adapter pattern |
| async-python-patterns | READ in full | supervised f&f trigger (strong-ref set + done-callback), no bare create_task |
| telegram-features (+`references/messages.md` media groups) | READ in full | albums 2–10, documents homogeneity, caption placement, error matrix |
| postgres-patterns | READ in full | two migrations, partial/unique indexes, NOT EXISTS pending query |
| mock-telegram-server | READ in full | E2E via MockTelegramBot; sendMediaGroup mock parity |
| test-quality | READ in full | delivery composer = complex pure logic → parametrized table tests |
| dry (project skill) + dry-registry + symbol shards | READ | reuse verdict below; probe re-run 2026-07-14 |
| redis-patterns | SKIP | proof: D2 explicitly adds ZERO new Redis state (design §2-D2); the only Redis touch is `TopicService`'s existing key cache reused 1:1 |
| fastapi-patterns | SKIP | proof: no API route is touched (design §3 file column has no `api/` path) |
| python-performance | SKIP | proof: no hot path — dispatch is one girl at a time; sweep runs every 5 min over a tiny pending set (see index decision, Clarify C6) |
| docker-patterns / docker-networking-images | SKIP | proof: no deployment/compose change in ф4 (design §7: deployment out of scope) |
| context7 | SKIP (superseded) | the only external dep surface (aiogram sendMediaGroup family) was probed against the INSTALLED package 3.29.1 — stronger than docs (ledger §2 below) |

## 2. External-API verification ledger (§3 of dev-plan)

**aiogram 3.29.1 (api 10.1)** — the ONLY external dep this phase touches with a NEW surface.
Probed on the installed package 2026-07-14 (`uv run python -c "import aiogram, inspect; ..."`):

- [x] call — `Bot.send_media_group(chat_id, media, business_connection_id=None,
  message_thread_id=None, ...) -> list[Message]` (signature printed from installed pkg).
- [x] `InputMediaDocument` model fields: `type, media, thumbnail, caption, parse_mode,
  caption_entities, disable_content_type_detection`; `media` accepts a `file_id` **str** or an
  `InputFile` (upload).
- [x] upload types — `BufferedInputFile(file: bytes, filename: str)`,
  `FSInputFile(path: str | Path, filename: str | None = None)` (both printed from installed pkg).
- [x] `Bot.send_video(video: InputFileUnion, ...)` — accepts a bare `file_id` str (the D6
  fallback path).
- [x] errors — `TelegramRetryAfter` absorbed by `GroupSender`'s worker (existing, verified in
  `libs/telegram/group_sender.py:470-484`); `TelegramBadRequest` propagates to the caller
  (`group_sender.py:489-494`); a video `file_id` inside a documents album → `400 MEDIA_INVALID`
  (parent §4.6-5 LIVE probe 2026-07-10) — that is WHY re-upload/D6 exists.
- [x] retry — native: none needed; `GroupSender` is the repo's flood-control layer (pacing +
  RetryAfter). No `stamina` on Telegram calls (matches existing GroupSender consumers).
- [x] limits — album 2–10 items STRICT; documents must be ALL `InputMediaDocument`; the album
  caption belongs to the item carrying it; upload cap 50 MB cloud
  (`telegram-features/references/messages.md:232-235` + rate-limits table).
- [x] mock parity — `tests/mock_server/methods/media.py:169` already routes `sendMediaGroup`
  (rejects <2 items with 400, returns one Message per item) — T10 adds the documents-album
  mock-feature test + runs `/mock-sync`.

**asyncpg / Dishka / structlog / fakeredis** — no new surface beyond patterns already exercised
repo-wide; internal facts verified by file:line in the task specs below.
**GCS bytes** — via the internal `libs/storage/blob.py::BlobStore.download(gs_uri, dest: Path)`
Protocol (read 2026-07-14) — no new external surface (GCS SDK usage unchanged behind it).

## 3. Reuse-catalog ledger (§3 of dev-plan)

Catalog checked (dry SKILL.md cards + `docs/system/dry-registry.md` + shards `lab.md`,
`potential.md`, `libs.md`). **Reused:** `libs.topics.topic_service` (TopicService 1:1 — its
GroupApi already includes send_media-shaped members? no — it does NOT need media groups; topic
lifecycle only) · `libs.telegram.group_sender` (+1 additive method `send_media_group` — the
card itself vetoes demotion because the doctor conduit is the awaited 2nd project) ·
`libs/lab_link` (read port added) · `libs.middleware.feature.topic_group_guard.TopicGroupGuard`
1:1 · `libs.files.repo.FilesRepository.by_telegram_file_id` · `libs.storage.blob.BlobStore` ·
the `apps.lab.services.board_service` / `apps.lab.features.board.card_ops` DISCIPLINE mirrored,
NOT merged (design D7 — wrong-abstraction tripwire: `post_card_photo` takes `LabSend`/
`LabSnapshot`; merging would demand per-consumer branches). **Built new (no catalog
neighbour):** doctor tables + registry snapshot, `libs/doctor_link`, dispatch trigger/sweep,
delivery composer. **Probe re-run 2026-07-14** (`uv run python -m tooling.dry.probe.reuse_probe
"doctor dispatch trigger retry sweep …" --area apps/lab --area apps/potential --area libs`):
similar symbols = generic-word noise only (`current_lang`, `Settings`); similar features = the
lab board spec (the mirror source, as expected); **duplicate families in area: 0** (repo 34).
Verdict identical to the design's §New components — extend, don't rebuild.

## 4. Norms & safeguards

- **Naming:** dispatch verbs follow the glossary (`build_*`/`render_*` for surfaces,
  `*_for_*` for maps). New public symbols named in task specs — use them verbatim.
- **Logging (all INFO unless said):** `doctor_dispatch_started/completed/failed` ·
  `doctor_dispatch_skipped_duplicate` · `doctor_sweep_started/completed` ·
  `doctor_dispatch_stuck` (ERROR — reaches the error topic) · `doctor_topic_opened_started/
  completed` · `doctor_topic_card_pinned` · `doctor_board_card_posted` ·
  `doctor_delivery_started/completed` · `doctor_delivery_video_fallback` (WARNING) ·
  `doctor_topic_sweep_started/completed` · `doctor_board_bootstrapped` ·
  `lab_blood_type_rejected` (WARNING). Every dispatch binds
  `bound_contextvars(flow_run_id=str(uuid4()))` and carries `contact_id` + `send_id` (+
  `case_id`/`round_no` once known). Registry: T17 updates the logging-events docs.
- **Errors:** `DoctorNotConfiguredError(LookupError)` in `libs/doctor_link` (registry has no
  active primary for the duty — sweep retries). Trigger/sweep failures NEVER propagate into the
  lab tool (supervised f&f) — they log `doctor_dispatch_failed` via the done-callback
  (`logger.error`, error topic) and wait for the sweep. Telegram sends: BadRequest/NotFound/
  Forbidden handling mirrors the lab site-for-site (each task names its catches). No bare
  `except Exception` outside per-item batch boundaries (sweep loop — the TopicService.sweep
  precedent).
- **Invariants that must never break:** existing lab tests stay green untouched; legacy doctor
  folds byte-identical (T13 fixture); `libs/lab_link` stays importable with stdlib/typing only
  (existing drift-lock `tests/libs/lab_link/test_port_boundary.py` must stay green after T4);
  `EventType(...)` coercion (`apps/potential/models/candidate_event.py:23`) means the
  `SENT_TO_DOCTOR` enum member MUST land in the same task as (or before) any writer — T13
  precedes T14 in the graph.
- **DB:** `$1` params only; `timestamptz`; no edits to applied migrations; JSONB additive keys.
- **Security:** no secrets in code; doctor group ids come from the DB registry; guard denies
  by whitelist (T12).

## 5. Clarify log (every ambiguity → resolution; NOTHING left open)

- **C1 — fold routing discriminator.** Design §4.10 says the fold branch takes «SENT_TO_DOCTOR
  (routed to this doctor)» but the parent §4.11 payload (`case_id · doctor_id · round_no ·
  round_kind · slots[]`) carries no field a potential-side fold can split 1st/2nd on without a
  registry lookup (cross-app — forbidden). Resolution: `DispatchResult` gains
  `duty: Literal["surrogate_verdict", "donor_verdict"]` and the `sent_to_doctor` payload
  records it — an ADDITIVE JSONB key, explicitly the designed growth path (parent §4.10
  extension principle: adding a key is always safe). `compute_doctor_1st` takes
  `duty == "surrogate_verdict"`, `compute_doctor_2nd` takes `"donor_verdict"`. The funnel
  columns reuse the same key (T17).
- **C2 — `CollectedSlot` carries a files TUPLE, not one file_id.** The design's §4.3 field
  sketch shows a single `file_id`, but its own (code-verified) selection rule yields MULTIPLE
  files for `ultrasound` (бланк + `video/*`) and `is_document` slots (all pages). Resolution:
  `CollectedSlot.files: tuple[CollectedFile, ...]` where `CollectedFile` is a frozen dataclass
  of primitives (`file_id`, `file_kind`, `size_bytes`, `gs_uri`) — same seam discipline as the
  existing `parameters` tuple. Selection rule (design §4.3, verified): `analysis` → current
  `Slot.file_id` only; `ultrasound` → current file + every `ANALYSIS_SLOTTED` file of that slot
  whose `mime` starts `video/`; `is_document` → ALL slotted files in slotted order.
- **C3 — packs of ONE file.** Bot API rejects `sendMediaGroup` with <2 items (mock enforces the
  same 400). Resolution: the delivery sender sends a 1-item «pack» as a single
  `send_document` (or `send_photo` by kind) with the same caption. The composer stays
  size-agnostic; the sender picks the transport.
- **C4 — topic key naming** (design «Plan detail»): `ensure_personal_topic` key =
  `f"case:{case_id}"` (unique per group — one case per (girl, doctor), one group per doctor);
  inverse helper `case_id_from_key` mirrors `send_id_from_key`
  (`apps/lab/services/topic_sweep_source.py:23`).
- **C5 — sweep writeback mirror** (design «Plan detail»): `on_deleted` = repaint board 📂 to
  blue with `force_no_topic=True` BEFORE `mark_topic_swept` NULLs the thread — the exact F4
  ordering of `scheduled_jobs.py::_run_lab_topic_sweep_once:118-125`.
- **C6 — pending-query index** (design «Plan detail»): NO new index. The outer scan hits the
  existing `event_type` index (`analyses_collected` rows are per-collected-girl — hundreds per
  year); the `NOT EXISTS` probe per row uses the existing `(contact_id, created_at DESC)`
  index + an event_type/payload filter over one girl's ~tens of rows. Both verified in
  `.claude/rules/database.md` §18 (indexes list). Decision recorded here so nobody adds a
  speculative expression index.
- **C7 — no eager-anchor fire-and-forget on the doctor side.** The lab's `_maybe_eager_topic`
  f&f exists because a PRODUCER TOOL awaits `create_send`. The doctor dispatch already runs in
  the background (sink f&f / sweep) — nothing user-facing waits. Resolution: inside
  `dispatch_case` the topic + pinned card + delivery are plain sequential awaits. The ONLY
  fire-and-forget in this phase is the sink trigger itself (T14) — one strong-ref task set,
  one drain helper.
- **C8 — dispatch reads girl/manager via one SQL each**: `SELECT name, program_type,
  assigned_to FROM call_bot.contacts WHERE id=$1` + the `manager_pseudonym` JOIN pattern
  (`apps/lab/repositories/lab_repo.py:228-243`), executed potential-side in
  `DoctorDispatchService` (pool-only, APP scope — the `EventCandidateLabSink`/DI-§15
  precedent). Effective program via the existing
  `compute_effective_program(contact.program_type, events)`
  (`apps/potential/services/track_state/effective_program.py:35`), events via
  `CandidateEventsRepository.get_for_contact`.
- **C9 — blue-line dates in Tashkent.** New fold branches convert with
  `ev.created_at.astimezone(TASHKENT).date()` (manager-facing chronology — timezone.md rule 1;
  the advisor precedent `advisor_context.py:261`). `timezone.md`'s registry table gains the row
  in the same change — the rule's own «keep in sync» clause REQUIRES it (standing narrow
  exception 2; recorded as applied-sync in the hand-off).
- **C10 — `TopicService` provider stays in `LabProvider`** for ф4. Doctor providers declare
  `TopicService` as a dependency (import from `libs.topics` — no cross-app import); Dishka
  resolves it from the shared container (main + e2e harness always include lab providers).
  Moving the provide to `libs/providers/` is proposed to the owner in the hand-off (the
  provider docstring records that intent), NOT done here — zero functional need.
- **C11 — the «Отклонения:» bold header** is emitted as Markdown `**Отклонения:**` inside the
  accordion body — `format_full_text_block` runs `md_to_telegram_html`, which escapes AND
  renders the `**bold**` subset (`render/full_text_block.py:15-27`, `markdown_html.py:57`).
  Never raw `<b>` in `full_ru` (it would be escaped to text). Header prepends whenever the
  deviations block is non-empty (numeric bullets and/or ⚠️ finding lines); the clean-panel
  ✅ text is unchanged (parent §4.1-2).
- **C12 — doctor board card caption girl name** = `girl_name` passed over the seam (the
  contact's `name`); the TOPIC TITLE uses `short_name(passport_name)` with `girl_name`
  fallback (lab `topic_title` discipline, `render.py:87-103`).
- **C13 — Doctor-2 «Заключение 1-го врача» supplement slot ships EMPTY** — the composer
  exposes `supplement: str | None = None` on its input and ф4 always passes None (design
  §4.9; ф6 fills it — do not build more).
- **C14 — sink constructor stays backward-compatible**: `EventCandidateLabSink(pool,
  doctor_dispatch=None)` — keyword-only with default `None`, so the 2 existing test files
  (`tests/apps/potential/adapters/test_lab_sink.py`, `tests/apps/potential/scenarios/
  test_receive_loop_e2e.py`) construct unchanged (blast-grep 2026-07-14).
- **C15 — funnel report columns**: `FunnelColumn.DOCTOR_1` additionally counts a
  `sent_to_doctor` with `duty == "surrogate_verdict"` in the window; `DOCTOR_2` with
  `"donor_verdict"` (`summary_tables.py:88-93`) — the conveyor girl reaches the funnel stage
  at dispatch, matching the legacy scheduled/verdict semantics.
- **C16 — the `slots` HISTORY payload rides on `DispatchResult`.** The parent §4.5 payload
  stores `slots: [{slot_id, label_ru}]`, but the potential side never sees the
  `CollectedSet` (the reader is doctor-side). Resolution: `DispatchResult` gains
  `slots: tuple[tuple[str, str], ...]` — `(slot_id, label_ru)` pairs, primitives only,
  filled by the adapter from the `CollectedSet` it already holds. The seam stays one-way;
  T5 declares the field, T11 fills it, T14 serializes it into the event payload.
- **C17 — pack size ≤10 is the COMPOSER's rule** (design §4.9 «clean packs ≤10»): the
  composer splits clean-analyses groups into pack messages of ≤10 items (caption on the
  first pack of a split). `post_to_topic` keeps a defensive chunk-split as a belt, but a
  composer output never triggers it.

## 6. Task graph

Topological order = numbering. `[P]` = may run in parallel with its neighbours once its listed
deps are done.

| # | Task | Depends on |
|---|---|---|
| T1 | Migrations: registry 023 + doctor namespace 001 + counts | — |
| T2 | `apps/doctor` skeleton: enums · config/registry snapshot · models · log tag | — [P] |
| T3 | Repositories: registry load + case repo (CAS, sweep, events, nurse lookup) | T1, T2 |
| T4 | `libs/lab_link` read port + lab adapter + carry-forward pins 2+4 | — [P] |
| T5 | `libs/doctor_link` seam + boundary drift-lock | T2 |
| T6 | 👑 replace (5 code sites + topic icon id) | — [P] |
| T7 | Doctor render layer: `render.py` · `templates.py` · `card_ops.py` | T2 |
| T8 | `DoctorBoardService`: board card · topic · post seam · rounds/file_no · 📂/📋 | T3, T7 |
| T9 | Delivery composer (pure) | T4 [P] |
| T10 | `GroupSender.send_media_group` + mock parity + delivery sender (D6) | T8, T9 |
| T11 | Doctor adapter `dispatch_case` + providers | T5, T8, T10 |
| T12 | Guard + bootstrap + handlers + wiring (main.py, e2e harness) | T8, T11 |
| T13 | `SENT_TO_DOCTOR` enum + folds + state fields + invariant + legacy replay | — [P] |
| T14 | `DoctorDispatchService` + sink hook + drain + provider | T5, T13 |
| T15 | Dispatch retry sweep + stale escalation + scheduled job | T14 |
| T16 | Manager renders (blue line, header, loud finding log) + close seatbelt | T13 |
| T17 | Readers: advisor · reports · logging registries · events catalog + topic sweep job | T13, T12 |
| T18 | E2E scenes + knowledge sync (enumerated skills) | all |

Note on budget: 18 tasks = the owner ceiling exactly. If ANY task must split during Execute,
STOP and return to the owner (the §4.23-A hatch); the natural ф4b cut is delivery composition
(T9+T10).

---

### T1 — Migrations: registry + doctor namespace + counts

**Files:**
- Create: `db/migrations/call_bot/023_doctor_registry.sql`
- Create: `db/migrations/doctor/001_init.sql`
- Modify: `db/migrate.py:21-27` (`MIGRATION_NAMESPACES` gains `"doctor"` LAST)
- Modify: `tests/libs/test_migrate_fresh_db.py:77` (count 37 → 39) + table list

**Interfaces — produces:** tables `call_bot.doctor_groups / doctor_partners / doctor_duties /
nurses / doctor_nurse / doctor_cases / doctor_case_events` (T3 reads them).

- [ ] **Step 1 (RED):** edit `tests/libs/test_migrate_fresh_db.py:77` →
  `assert applied == 39  # 22 call_bot + 3 potential + 7 lab + 6 conduit + 1 doctor` and add
  `"doctor_cases"`, `"doctor_case_events"`, `"doctor_groups"`, `"doctor_partners"`, `"nurses"`
  to the table-exists tuple. Run
  `pytest tests/libs/test_migrate_fresh_db.py -v` → FAIL (`applied == 37`).
- [ ] **Step 2:** write `023_doctor_registry.sql` — the parent §4.10 DDL VERBATIM (5 registry
  tables) with explicit indexes:

```sql
CREATE TABLE call_bot.doctor_groups (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tg_group_id  bigint NOT NULL UNIQUE,
    label        text NOT NULL,          -- 'doctor_1' | 'doctor_2' (StrEnum in code)
    is_active    boolean NOT NULL DEFAULT true,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE call_bot.doctor_partners (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name     text NOT NULL,
    medical_role  text NOT NULL,         -- 'gynecologist' | 'chief_doctor' | ...
    telegram_id   bigint NOT NULL UNIQUE,
    language      text NOT NULL DEFAULT 'ru',
    is_active     boolean NOT NULL DEFAULT true,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE call_bot.doctor_duties (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    doctor_id   bigint NOT NULL
                REFERENCES call_bot.doctor_partners(id) ON DELETE CASCADE,
    duty        text NOT NULL,  -- 'surrogate_verdict' | 'donor_verdict' | 'verdict_override'
    group_id    bigint NOT NULL REFERENCES call_bot.doctor_groups(id),
    is_primary  boolean NOT NULL DEFAULT true,
    is_active   boolean NOT NULL DEFAULT true,
    created_at  timestamptz NOT NULL DEFAULT now()
);
-- ровно один активный primary на duty (§4.10)
CREATE UNIQUE INDEX idx_doctor_duties_one_primary
    ON call_bot.doctor_duties (duty) WHERE is_primary AND is_active;
CREATE INDEX idx_doctor_duties_doctor ON call_bot.doctor_duties (doctor_id);
CREATE INDEX idx_doctor_duties_group ON call_bot.doctor_duties (group_id);

CREATE TABLE call_bot.nurses (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name    text NOT NULL,
    telegram_id  bigint NOT NULL UNIQUE,
    language     text NOT NULL DEFAULT 'ru',
    is_active    boolean NOT NULL DEFAULT true,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE call_bot.doctor_nurse (
    doctor_id  bigint NOT NULL
               REFERENCES call_bot.doctor_partners(id) ON DELETE CASCADE,
    nurse_id   bigint NOT NULL REFERENCES call_bot.nurses(id) ON DELETE CASCADE,
    PRIMARY KEY (doctor_id, nurse_id)
);
CREATE INDEX idx_doctor_nurse_nurse ON call_bot.doctor_nurse (nurse_id);
```

- [ ] **Step 3:** write `db/migrations/doctor/001_init.sql` (work pair, parent §4.10 verbatim):

```sql
CREATE TABLE call_bot.doctor_cases (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    contact_id        bigint NOT NULL
                      REFERENCES call_bot.contacts(id) ON DELETE CASCADE,
    doctor_id         bigint NOT NULL REFERENCES call_bot.doctor_partners(id),
    topic_thread_id   bigint NULL,
    pending_question  boolean NOT NULL DEFAULT false,
    snapshot          jsonb NOT NULL DEFAULT '{}',
    created_at        timestamptz NOT NULL DEFAULT now(),
    last_activity_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (contact_id, doctor_id)
);
CREATE INDEX idx_doctor_cases_doctor ON call_bot.doctor_cases (doctor_id);
CREATE INDEX idx_doctor_cases_contact ON call_bot.doctor_cases (contact_id);
CREATE INDEX idx_doctor_cases_sweep ON call_bot.doctor_cases (last_activity_at)
    WHERE topic_thread_id IS NOT NULL AND NOT pending_question;

CREATE TABLE call_bot.doctor_case_events (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    case_id     bigint NOT NULL
                REFERENCES call_bot.doctor_cases(id) ON DELETE CASCADE,
    event_type  text NOT NULL,
    payload     jsonb NOT NULL DEFAULT '{}',
    created_at  timestamptz NOT NULL DEFAULT now(),
    created_by  bigint
);
CREATE INDEX idx_doctor_case_events_case
    ON call_bot.doctor_case_events (case_id, created_at);
CREATE INDEX idx_doctor_case_events_type ON call_bot.doctor_case_events (event_type);
```

- [ ] **Step 4:** `db/migrate.py` — add `"doctor": _ROOT / "doctor",` as the LAST entry with the
  comment `# After call_bot (023 doctor_partners) + conduit: doctor_cases FKs contacts +
  doctor_partners.` Apply-order proof = the fresh-DB test itself (namespace dict order is the
  apply order — `db/migrate.py:21`).
- [ ] **Step 5 (GREEN):** `pytest tests/libs/test_migrate_fresh_db.py -v` → PASS. Then full
  suite `pytest tests/` → green.
- [ ] **Step 6:** commit `feat(ф4 T1): doctor registry + case migrations, doctor namespace`.

**DoD:** fresh DB applies 39 migrations; `\d call_bot.doctor_duties` shows the partial unique.
**Risk/rollback:** migrations are additive (new tables only) — rollback = revert commit before
any deploy; never edit after apply (database.md §18).

---

### T2 — `apps/doctor` skeleton: enums, config, models, log tag

**Files:**
- Create: `apps/doctor/__init__.py` (empty), `apps/doctor/models/__init__.py`,
  `apps/doctor/models/enums.py`, `apps/doctor/models/case.py`,
  `apps/doctor/models/snapshot.py`, `apps/doctor/config.py`,
  `apps/doctor/features/__init__.py`, `apps/doctor/providers/__init__.py`,
  `apps/doctor/adapters/__init__.py`, `apps/doctor/services/__init__.py`,
  `apps/doctor/repositories/__init__.py`
- Modify: `libs/core/logging_config.py:18` (`_ModuleTag` gains `"doctor"`) + `_module_for`
  branch
- Test: `tests/apps/doctor/__init__.py` + mirrors, `tests/apps/doctor/models/test_snapshot.py`,
  `tests/libs/logging/test_module_tag_doctor.py` (or extend the existing module-tag test file —
  locate via `grep -rln "_module_for" tests/`)

**Interfaces — produces (exact):**

```python
# apps/doctor/models/enums.py
class DoctorGroupLabel(StrEnum):
    DOCTOR_1 = "doctor_1"
    DOCTOR_2 = "doctor_2"

class DoctorDutyKind(StrEnum):
    SURROGATE_VERDICT = "surrogate_verdict"
    DONOR_VERDICT = "donor_verdict"
    VERDICT_OVERRIDE = "verdict_override"

class RoundKind(StrEnum):
    PRIMARY = "primary"
    SECONDARY = "secondary"

class DoctorCaseEventType(StrEnum):
    TOPIC_CREATED = "topic_created"
    CARD_POSTED = "card_posted"
    DELIVERY_POSTED = "delivery_posted"
    TOPIC_SWEPT = "topic_swept"

# apps/doctor/config.py  (frozen dataclasses, slots=True)
@dataclass(frozen=True, slots=True)
class DoctorGroupConfig:
    group_db_id: int
    tg_group_id: int
    label: DoctorGroupLabel

@dataclass(frozen=True, slots=True)
class DutyRow:
    duty_id: int
    doctor_id: int
    doctor_telegram_id: int
    doctor_full_name: str
    duty: DoctorDutyKind
    group_db_id: int
    tg_group_id: int
    is_primary: bool

@dataclass(frozen=True, slots=True)
class DoctorRegistry:
    groups: tuple[DoctorGroupConfig, ...]
    duties: tuple[DutyRow, ...]

    def primary_for(self, duty: DoctorDutyKind) -> DutyRow | None: ...
    def group_ids(self) -> frozenset[int]: ...            # tg group ids
    def config_for(self, tg_group_id: int) -> DoctorGroupConfig | None: ...
    def duty_holder_ids(self, tg_group_id: int) -> frozenset[int]: ...  # telegram ids

# apps/doctor/models/snapshot.py  (frozen Pydantic — the LabSnapshot pattern)
class FileRefEntry(BaseModel):   # model_config = ConfigDict(frozen=True) on all three
    file_no: int
    file_id: str
    kind: Literal["photo", "document", "video"]
    caption: str = ""

class CaseRound(BaseModel):
    no: int
    kind: RoundKind
    send_id: int
    board_card_message_id: int | None = None
    topic_card_message_id: int | None = None
    verdict_message_id: int | None = None   # ф5 fills
    chosen_kind: str | None = None          # ф5 fills
    file_refs: list[FileRefEntry] = Field(default_factory=list)

class DoctorCaseSnapshot(BaseModel):
    version: int = 1
    rounds: list[CaseRound] = Field(default_factory=list)
    pinned_message_ids: list[int] = Field(default_factory=list)

def round_for_send(snap: DoctorCaseSnapshot, send_id: int) -> CaseRound | None: ...
def next_file_no(snap: DoctorCaseSnapshot) -> int: ...  # max(existing)+1, append-only

# apps/doctor/models/case.py
@dataclass(frozen=True, slots=True)
class DoctorCase:
    id: int
    contact_id: int
    doctor_id: int
    topic_thread_id: int | None
    pending_question: bool
    last_activity_at: datetime
```

- [ ] **Step 1 (RED):** test `_module_for("apps.doctor.services.x") == "doctor"` +
  `next_file_no` across rounds (`rounds=[{file_refs:[1,2]}, {file_refs:[3]}] → 4`; empty → 1)
  + `DoctorCaseSnapshot.model_validate({})` parses (old-rows-by-defaults, database.md §20).
  Run → FAIL (ImportError — trivially red, no probe needed).
- [ ] **Step 2:** implement the interfaces above. `logging_config.py`: extend the Literal +
  add `if name.startswith("doctor"): return "doctor"` after the `potential` branch (the
  `apps.` prefix is already stripped at `:36`).
- [ ] **Step 3 (GREEN):** `pytest tests/apps/doctor tests/libs/logging -v` → PASS; `/lint`.
- [ ] **Step 4:** commit `feat(ф4 T2): apps/doctor skeleton — enums, config, snapshot, log tag`.

**DoD:** `uv run python -c "from apps.doctor.config import DoctorRegistry"` imports;
`_module_for` maps doctor loggers. **Risk:** none (new package, one 2-line libs edit).

---

### T3 — Repositories: registry load + case repo

**Files:**
- Create: `apps/doctor/repositories/registry_repo.py`, `apps/doctor/repositories/case_repo.py`
- Test: `tests/apps/doctor/repositories/test_registry_repo.py`, `.../test_case_repo.py`
  (real per-worker Postgres — the `tests/apps/lab/.../lab_repo` test pattern; seed rows with
  plain INSERTs in fixtures)

**Interfaces — produces:**

```python
class DoctorRegistryRepository:      # pool-only, __slots__
    def __init__(self, pool: asyncpg.Pool) -> None: ...
    async def load(self) -> DoctorRegistry:
        # groups: WHERE is_active; duties: JOIN partners (both is_active),
        # JOIN groups for tg_group_id; one query each, $1-free constants.
    async def is_nurse_of_group(self, *, group_db_id: int, telegram_id: int) -> bool:
        # EXISTS over nurses JOIN doctor_nurse JOIN doctor_duties
        # WHERE duties.group_id=$1 AND duties.is_active AND nurses.is_active
        #   AND nurses.telegram_id=$2

class DoctorCaseRepository:          # pool-only, __slots__
    async def get_or_create(self, *, contact_id: int, doctor_id: int) -> DoctorCase
        # INSERT ... ON CONFLICT (contact_id, doctor_id) DO NOTHING; then SELECT
    async def get(self, case_id: int) -> DoctorCase | None
    async def read_snapshot(self, case_id: int) -> DoctorCaseSnapshot
    async def apply_to_snapshot(
        self, case_id: int,
        mutate: Callable[[DoctorCaseSnapshot], DoctorCaseSnapshot],
    ) -> DoctorCaseSnapshot
        # SELECT ... FOR UPDATE row-lock CAS — transcribe
        # apps/lab/repositories/lab_repo.py::apply_to_snapshot (:315) 1:1,
        # doctor_case_events insert NOT bundled (events go via insert_event)
    async def set_topic_thread(self, case_id: int, thread_id: int,
                               *, created_by: int) -> None
        # UPDATE topic_thread_id + touch last_activity_at
        # + insert_event(TOPIC_CREATED, {"thread_id": thread_id}, created_by)
    async def mark_topic_swept(self, case_id: int) -> None
        # UPDATE topic_thread_id=NULL + insert_event(TOPIC_SWEPT, {}, 0)
    async def touch_activity(self, case_id: int) -> None
    async def overdue_topics(self, cutoff: datetime) -> list[DoctorOverdueRow]
        # WHERE topic_thread_id IS NOT NULL AND NOT pending_question
        #   AND last_activity_at < $1   (hits idx_doctor_cases_sweep)
    async def insert_event(self, case_id: int, event_type: DoctorCaseEventType,
                           payload: dict[str, Any], created_by: int) -> None

@dataclass(frozen=True, slots=True)
class DoctorOverdueRow:
    case_id: int
    doctor_id: int
    topic_thread_id: int
```

- [ ] **Step 1 (RED):** repo tests — `get_or_create` twice returns the same id (UNIQUE);
  `apply_to_snapshot` mutation persists + returns the new snapshot; `overdue_topics` honors
  the partial-index predicate (`pending_question=true` row excluded);
  `is_nurse_of_group` true/false paths; `registry.load()` maps rows → `DoctorRegistry` and
  `primary_for` picks the single active primary. Run → FAIL (ImportError).
- [ ] **Step 2:** implement. `$1` params everywhere; `DoctorCaseSnapshot.model_validate` at
  the read boundary; `model_dump(mode="json")` at the write boundary (the lab snapshot
  precedent `lab_repo.py:286-313`).
- [ ] **Step 3 (GREEN):** `pytest tests/apps/doctor/repositories -v` → PASS; `/lint`; commit
  `feat(ф4 T3): doctor registry + case repositories`.

**DoD:** all repo tests pass against real PG; no query lacks an index (T1 indexes cover every
WHERE). **Risk:** CAS transcription error — mitigated by the lock test (two concurrent
`apply_to_snapshot` calls serialize; transcribe the lab's test for it).

---

### T4 — `libs/lab_link` read port + lab adapter + carry-forward pins

**Files:**
- Modify: `libs/lab_link/__init__.py` (append the port — existing protocols UNTOUCHED)
- Create: `apps/lab/adapters/collected_set.py`
- Modify: `apps/lab/providers/lab.py` (one `@provide`)
- Modify: `apps/lab/mcp_tools.py:212-215` (`_valid_blood_type` — carry-forward item 2)
- Modify: `apps/lab/models/snapshot.py:121-138` (`finding_entries` — carry-forward item 4)
- Test: `tests/libs/lab_link/test_port_boundary.py` (extend), 
  `tests/apps/lab/adapters/test_collected_set.py`, existing mcp_tools/snapshot tests extended

**Interfaces — produces (exact, appended to `libs/lab_link/__init__.py`; dataclasses import
from stdlib `dataclasses` — the module stays stdlib/typing-only, drift-lock green):**

```python
@dataclass(frozen=True, slots=True)
class CollectedParameter:
    name: str
    value: str
    unit: str
    reference: str
    flag: Literal["normal", "above", "below"]

@dataclass(frozen=True, slots=True)
class CollectedFile:
    file_id: str
    file_kind: Literal["photo", "document", "video"]
    size_bytes: int | None
    gs_uri: str | None

@dataclass(frozen=True, slots=True)
class CollectedSlot:
    slot_id: str                 # PanelItem.id
    label_ru: str                # rides the seam as text (potential never imports panels)
    kind: Literal["analysis", "ultrasound"]
    is_document: bool            # анкета pages
    form_date: date | None
    conclusion: str | None
    recommendation: str | None
    has_finding: bool
    parameters: tuple[CollectedParameter, ...]
    files: tuple[CollectedFile, ...]   # selection rule already applied (C2)

@dataclass(frozen=True, slots=True)
class CollectedSet:
    send_id: int
    program: LabLinkProgram
    passport_file_id: str
    passport_name: str | None
    slots: tuple[CollectedSlot, ...]

class CollectedSetReader(Protocol):
    async def collected_set(self, send_id: int) -> CollectedSet: ...
```

Adapter `apps/lab/adapters/collected_set.py`:

```python
class SnapshotCollectedSetReader:
    __slots__ = ("_files", "_pool", "_repo")
    def __init__(self, pool: asyncpg.Pool) -> None:
        self._repo = LabRepository(pool)
        self._files = FilesRepository(pool)
        self._pool = pool

    async def collected_set(self, send_id: int) -> CollectedSet: ...
```

Per-slot file selection (C2, design §4.3 — verified against
`apps/lab/services/slotting.py::_is_newer` + `lab_intake_service.py:203-237`):
- `analysis` (not `is_document`): the current `Slot.file_id` only (skip slot if None).
- `ultrasound`: current `Slot.file_id` + every `lab_events` `ANALYSIS_SLOTTED` payload
  `file_id` of this `panel_item` whose files-row `mime` starts `"video/"` (dedup, slotted
  order). SQL over `lab_events` mirrors
  `lab_repo.py::foreign_slotted_contact` (:244) — the `idx_lab_events_slotted_file_id`
  expression family.
- `is_document` (анкета): ALL `ANALYSIS_SLOTTED` file_ids of this slot, slotted order.
`file_kind`/`size_bytes`/`gs_uri` come from `FilesRepository.by_telegram_file_id`
(`libs/files/repo.py:136`): `mime` startswith `video/` → `"video"`, `image/` → `"photo"`,
else `"document"`; a MISSING files row → `file_kind="document"`, sizes None (log WARNING
`collected_set_file_row_missing`). `label_ru` from `panel_items(program)` (the
`finding_entries` labels precedent `snapshot.py:128`). Only slots with ≥1 file ride.

Provider (`apps/lab/providers/lab.py`, APP scope — pool-only; the LabSinkProvider/DI-§15
precedent, needed because the doctor adapter runs outside any request):

```python
@provide(scope=Scope.APP)
def collected_set_reader(self, pool: asyncpg.Pool) -> CollectedSetReader:
    return SnapshotCollectedSetReader(pool)
```

Carry-forward pins:
- `apps/lab/mcp_tools.py::_valid_blood_type` — signature becomes
  `_valid_blood_type(raw: object, *, send_id: int) -> str | None`; on
  `raw not in _VALID_BLOOD_TYPES and raw not in (None, "")` log
  `logger.warning("lab_blood_type_rejected", send_id=send_id, raw=str(raw))` before returning
  None (call site `:270` passes `send_id`).
- `apps/lab/models/snapshot.py::finding_entries` — additionally require the slot's PANEL kind
  to be `ultrasound`: build `kinds = {i.id: i.kind for i in panel_items(snap.program)}` and
  filter `kinds.get(slot.panel_item) == "ultrasound"`; update the docstring (the «filter here
  is has_finding alone» sentence flips).

- [ ] **Step 1 (RED):** (a) adapter test: seed a send with a snapshot holding one analysis
  slot (filled), one ultrasound slot (filled + one extra `ANALYSIS_SLOTTED` video file) and
  the анкета slot (2 pages), matching `files` rows → assert the selection tuple per slot,
  `file_kind` mapping, `size_bytes`/`gs_uri` pass-through; (b) `finding_entries` test: a
  BLOOD slot with `has_finding=True` no longer yields an entry (this is a REAL red — the
  current code emits it, `snapshot.py:124` «the filter here is has_finding alone»); (c)
  blood test: `_valid_blood_type("garbage", send_id=1)` logs `lab_blood_type_rejected`
  (capture_logs) — red because no such event exists. Run → FAIL.
- [ ] **Step 2:** implement all three. **Step 3 (GREEN):** 
  `pytest tests/apps/lab tests/libs/lab_link -v` → PASS (the existing port-boundary
  drift-lock stays green — dataclasses/typing are stdlib); `/lint`.
- [ ] **Step 4:** commit `feat(ф4 T4): CollectedSetReader port + lab adapter; ф3 carry-forward
  pins (blood-reject log, finding kind gate)`.

**DoD:** adapter returns the verified selection for all three slot kinds; both pins covered by
tests. **Risk:** selection over legacy snapshots (slots without ANALYSIS_SLOTTED events) —
covered: `analysis` uses the snapshot only; multi-file kinds degrade to the current file when
the journal is empty (assert in test).

---

### T5 — `libs/doctor_link` seam

**Files:**
- Create: `libs/doctor_link/__init__.py`
- Test: `tests/libs/doctor_link/test_port_boundary.py`

**Interfaces — produces:**

```python
"""libs/doctor_link — the ONLY potential→doctor seam (design D3/§4.4).
Imports: stdlib/typing + libs.lab_link (the program literal) ONLY — drift-locked."""
from libs.lab_link import LabLinkProgram

type DoctorLinkDuty = Literal["surrogate_verdict", "donor_verdict"]

class DoctorNotConfiguredError(LookupError):
    """No active PRIMARY doctor_duties row for the routed duty — the trigger
    logs, the sweep keeps retrying; after the owner seeds the registry the
    pending girls dispatch themselves (§4.1-5)."""

@dataclass(frozen=True, slots=True)
class DispatchResult:
    case_id: int
    doctor_id: int
    round_no: int
    duty: DoctorLinkDuty          # C1 — the fold's 1st/2nd discriminator
    slots: tuple[tuple[str, str], ...]   # C16 — (slot_id, label_ru) for HISTORY

class DoctorDispatcher(Protocol):
    async def dispatch_case(
        self, *, contact_id: int, program: LabLinkProgram, send_id: int,
        girl_name: str, manager: str | None,
    ) -> DispatchResult: ...
```

- [ ] **Step 1 (RED):** boundary test mirroring
  `tests/libs/lab_link/test_port_boundary.py` — parse `libs/doctor_link/__init__.py` AST and
  assert every import is stdlib/`typing`/`dataclasses` or `libs.lab_link`. FAIL: ImportError.
- [ ] **Step 2:** implement. **Step 3 (GREEN)** + `/lint` + commit
  `feat(ф4 T5): libs/doctor_link seam — DoctorDispatcher port + DispatchResult`.

**DoD:** port importable from both `apps/potential` and `apps/doctor` without cross-app
imports. **Risk:** none.

---

### T6 — 👑 replace (`🤰👶` → `👑`)

**Files (the complete repo-grep inventory, re-verified 2026-07-14 — code sites):**
- Modify: `apps/potential/features/potential_pipeline/render/list_view.py:63`
  (`_PROGRAM_ICONS[ProgramType.SURROGATE_DONOR] = "👑"`)
- Modify: `apps/potential/services/report/templates/summary.py:62`
  (`("👑 Сурмама + донор", "👑 Surma'ma + donor")`)
- Modify: `apps/potential/services/report/templates/detail.py:30` (same RU/UZ pair)
- Modify: `apps/lab/features/board/render.py:107-112` (`program_emoji` dict value + comment)
  and `:34-38` (`PROGRAM_TOPIC_ICON[LabProgram.SURROGATE_DONOR] = "5357107601584693888"`
  — the 👑 sticker id, live-fetched in the parent §4.6-4)
- Modify: `apps/potential/services/report/enums.py:59` (comment only: `🤰👶` → `👑`)
- Tests: adjust every test asserting the old glyph — find them ALL with
  `grep -rn "🤰👶" tests/` and flip the expectations (do NOT delete assertions).

Docs/skills showing the old icon sync in T18 (knowledge-sync), not here.

- [ ] **Step 1 (RED):** flip the strongest existing test expectation first (list row icon)
  → run its file → FAIL against current code. **Step 2:** apply the five code edits +
  remaining test flips. **Step 3 (GREEN):** `pytest tests/ -q` → green (full suite — the
  glyph leaks into many render tests); `grep -rn "🤰👶" apps/ libs/` → 0 hits.
- [ ] **Step 4:** commit `feat(ф4 T6): 👑 replaces 🤰👶 everywhere (icons + topic sticker id)`.

**DoD:** zero `🤰👶` in `apps/`+`libs/`; existing lab topics keep old icons (no retro-edit —
accepted, design §4.13). **Risk:** missed site — mitigated by the grep-zero DoD line.

---

### T7 — Doctor render layer: `render.py`, `templates.py`, `card_ops.py`

**Files:**
- Create: `apps/doctor/features/board/__init__.py` (placeholder docstring only — the real
  `setup()` lands in T12), `apps/doctor/features/board/render.py`,
  `apps/doctor/features/board/templates.py`, `apps/doctor/features/board/card_ops.py`,
  `apps/doctor/features/board/callbacks.py`
- Test: `tests/apps/doctor/features/board/test_render.py`, `.../test_templates_uz.py`

**Interfaces — produces:**

```python
# callbacks.py — prefix uniqueness verified: grep -rn "prefix=" apps/*/features/*/callbacks.py
class DoctorCardCb(CallbackData, prefix="drc"):
    act: DoctorCardAction        # StrEnum: TOPIC / LIST_SHOW / LIST_HIDE
    cid: int                     # case_id

# render.py  (transcribe apps/lab/features/board/render.py shapes, doctor deltas)
def force_ru() -> None:
    """The doctor group surface renders in Russian for everyone (D4)."""
    _lang_var.set("ru")

PROGRAM_TOPIC_ICON: dict[str, str] = {      # keyed by LabLinkProgram literal
    "surrogate": "5386609083400856174",     # 🤰
    "surrogate_donor": "5357107601584693888",  # 👑 (born correct)
    "donor": "5377675010259297233",         # 👶
}
def program_emoji(program: str) -> str      # 🤰 / 👑 / 👶
def jump_link(group_id: int, thread_id: int) -> str          # lab copy
def short_name(full: str) -> str                             # lab copy
def topic_title(*, passport_name: str | None, girl_name: str,
                manager: str | None) -> str
    # f"🔵 {short_name(passport_name or girl_name)}" + optional f" ({manager})",
    # clamp [:128] — ф4 knows ONLY the 🔵 glyph (ф5 adds verdict glyphs)
def board_caption(*, program: str, girl_name: str, dispatch_date: date) -> str
    # f"{program_emoji(program)} {escape(girl_name)} · {format_day_month(dispatch_date)}"
    # HTML-escape the free field; no verdict tail in ф4 (ф5 additive edit)
def card_keyboard(*, case_id: int, place: Literal["board", "topic"],
                  jump_url: str | None, expanded: bool) -> InlineKeyboardMarkup
    # board: [[📋 list toggle, 📂 Топик(🟢 url | 🔵 callback)]]
    # topic: [[📋 list toggle]]  — no arrival buttons (§4.6-1)
def checklist_block(cs: CollectedSet) -> str
    # «loaded» state: one "✅ {label_ru}" line per slot with files (§4.6-1, №10)

# templates.py — @dataclass(frozen=True, slots=True), all _t(ru, uz)
class DoctorBoardTemplates:
    board_topic_title() -> str        # _t("Заключения", "Xulosalar")
    topic_btn() -> str                # _t("📂 Топик", "📂 Mavzu")
    list_show() / list_hide()         # _t("📋 Список", ...) / _t("📋 Скрыть", ...)
    board_header() -> str             # minimal pinned header (§4.8 — full wording is
                                      # lab-access-mcp's; one line: _t("🥼 Доска заключений",
                                      # "🥼 Xulosalar doskasi"))
    uzi_header() -> str               # "УЗИ:" (bold applied by composer)
    blood_header() -> str             # "Кровь:"
    anketa_header() -> str            # "Анкета"
    recommended_prefix() -> str       # "Рекомендовано:"
    no_uzi_conclusion_warn() -> str   # "⚠️ Заключение узиста не приложено"
    no_endometrium_warn() -> str      # "⚠️ Эндометрий в заключении не указан"

# card_ops.py — the ONE doctor card post/edit site (D7 mirror of lab card_ops)
_CARD_PARSE_MODE = "HTML"
async def post_card_photo(sender: GroupSender, *, group_id: int, thread_id: int,
    photo: str, caption: str, kb: InlineKeyboardMarkup) -> Message
async def edit_card_keyboard(sender, group_id, message_id, kb) -> None
    # suppress+warn on (TelegramBadRequest, TelegramNotFound, TelegramForbiddenError)
    # — the lab _EDIT_ERRORS discipline (card_ops.py:36-44)
```

RU strings for delivery captions are OWNER-APPROVED VERBATIM (parent §4.6-5) — copy exactly;
UZ mirrors meaning (dormant — surface pins RU, bilingual rule still applies).

- [ ] **Step 1 (RED):** tests: `topic_title` clamps + composes `🔵 Фамилия И.О. (Manager)`;
  `board_caption` escapes `<b>`-breaking girl names; `card_keyboard(place="topic")` has NO
  📂; `force_ru()` under `_lang_var.set("uz")` → RU branch renders (grill-1 test);
  UZ-branch test via `_lang_var.set("uz")` on `DoctorBoardTemplates` (templates.md §11).
  FAIL: ImportError.
- [ ] **Step 2:** implement (transcribe lab shapes; buttons via
  `libs.telegram.colored_button.styled_button`, blue `primary` / green `success` URL — the
  lab `_mavzu_btn` pattern `render.py:181-190`).
- [ ] **Step 3 (GREEN)** + `/lint` + commit
  `feat(ф4 T7): doctor board render layer — force_ru, templates, card_ops`.

**DoD:** render pure-функции tested; UZ test present; no `bot.*` calls anywhere in render.
**Risk:** none (pure layer).

---

### T8 — `DoctorBoardService`

> **Execute amendment (2026-07-14, T8):** `ensure_topic` (the 📂 rebuild path)
> re-posts + re-pins the passport card and re-titles the topic, but the T2
> `DoctorCaseSnapshot` stored none of the case-surface constants and the 📂
> handler holds only `case_id` (the `CollectedSet` reader is lab-side and the
> girl_name/manager never travel in `cs`). Resolution: add a frozen `CaseHeader`
> (`passport_file_id · program · girl_name · passport_name · manager`) as an
> additive `header: CaseHeader | None = None` field on `DoctorCaseSnapshot`
> (`apps/doctor/models/snapshot.py`; database.md §20 — old rows parse via the
> default). `open_case_surface` persists it once (first round); `ensure_topic`
> reads it to rebuild 1:1. Purely additive — no migration, no reader breaks.
> `CaseHeader` also carries `checklist: list[str]` (collected slot labels) so the
> T12 📋 LIST toggle handler — which holds only a `case_id`, no `CollectedSet` —
> renders the «loaded» checklist from stored state (`toggle_list(cs=None)`).

**Files:**
- Create: `apps/doctor/services/board_service.py`
- Modify: `apps/doctor/models/snapshot.py` (additive `CaseHeader` + `header` field)
- Test: `tests/apps/doctor/services/test_board_service.py` (AsyncMock GroupSender/TopicService,
  real repos over test PG — the lab board-service test layering),
  `tests/apps/doctor/test_topic_post_seam_drift.py`

**Interfaces — produces:**

```python
class DoctorBoardService:
    __slots__ = ("_case_repo", "_registry", "_sender", "_topics")
    def __init__(self, *, case_repo: DoctorCaseRepository, topics: TopicService,
                 sender: GroupSender, registry: DoctorRegistry) -> None: ...

    async def open_case_surface(
        self, *, case: DoctorCase, cfg: DoctorGroupConfig, cs: CollectedSet,
        girl_name: str, manager: str | None, round_no: int,
    ) -> tuple[int, int, int]:
        """Board card + eager personal topic + pinned passport card.
        Returns (board_message_id, thread_id, topic_card_message_id).
        Sequential awaits — no f&f (C7). force_ru() first."""

    async def post_to_topic(
        self, *, cfg: DoctorGroupConfig, case_id: int, thread_id: int,
        items: tuple[DeliveryItem, ...], caption: str,
    ) -> list[PostedFile]:
        """THE choke point (grill-5). Transport by shape:
        0 items → send_message(caption, parse_mode='HTML');
        1 item → send_document/photo/video by kind with caption;
        2..10 documents → sender.send_media_group(InputMediaDocument…, caption
        on the FIRST item). Splits >10 into ≤10 chunks (caption on first chunk).
        F-Z4a self-heal: thread-gone → mark_topic_swept + forget_thread +
        rebuild via ensure_topic() + retry ONCE (the lab deliver_message
        branch, board_service.py:86-104)."""

    async def ensure_topic(self, case_id: int, *, operator_id: int) -> int:
        """ensure_personal_topic(key=f'case:{case_id}', title, icon) +
        post+pin passport card on create/rebuild; rebuild re-posts
        snapshot.rounds[].file_refs 1:1 + re-pins pinned_message_ids;
        set_topic_thread AFTER the anchor (lab open_topic order)."""

    async def record_round(
        self, case_id: int, *, send_id: int, round_no: int,
        board_mid: int, topic_mid: int, posted: list[PostedFile],
    ) -> None:
        """ONE file_no assignment site (grill-3): apply_to_snapshot appends the
        CaseRound with file_refs numbered next_file_no()… in posted order +
        appends topic_mid to pinned_message_ids; insert_event(CARD_POSTED)."""

    async def refresh_board_keyboard(self, case_id: int,
                                     *, force_no_topic: bool = False) -> None
    async def toggle_list(self, case_id: int, *, show: bool,
                          cs: CollectedSet | None) -> tuple[str, InlineKeyboardMarkup]

@dataclass(frozen=True, slots=True)
class PostedFile:
    file_id: str
    kind: Literal["photo", "document", "video"]
    caption: str
    message_id: int
```

`DeliveryItem` imports from T9's module (`apps/doctor/services/delivery.py`) — if executing
T8 before T9, declare `DeliveryItem` in `delivery.py` first (it is a 6-line frozen dataclass;
T9 Step 1 shows it) — the task order in this plan already handles it via the graph note: T8
tests may stub items with the dataclass only.

Idempotency inside `open_case_surface`: if `round_for_send(snapshot, send_id)` already exists
→ return the recorded ids without re-posting (design §4.5).

- [ ] **Step 1 (RED):** tests: (a) `record_round` freezes ordinals across two rounds (1..3
  then 4..5 — never re-sorted); (b) `open_case_surface` twice for one `send_id` posts ONCE;
  (c) `post_to_topic` picks transport by count (0/1/2/11 items → message/document/
  media_group/2 calls); (d) thread-gone self-heal retries once then re-raises; (e) drift-lock:
  source-grep `apps/doctor` — `sender.send_*` / `send_media_group` appear ONLY in
  `services/board_service.py` and `features/board/card_ops.py` (regex over file text — the
  testing.md §27 source-grep discipline). FAIL: ImportError.
- [ ] **Step 2:** implement (transcribe the lab discipline; every entrypoint calls
  `force_ru()`; log events per §4 Norms). **Step 3 (GREEN)** + `/lint` + commit
  `feat(ф4 T8): DoctorBoardService — board card, eager topic, post seam, frozen file ordinals`.

**DoD:** all five tests green incl. the seam drift-lock. **Risk:** rebuild fidelity — the 📂
rebuild test asserts re-post of exactly `file_refs` + re-pin.

---

### T9 — Delivery composer (pure)

**Files:**
- Create: `apps/doctor/services/delivery.py` (composer half)
- Test: `tests/apps/doctor/services/test_delivery_composer.py`

**Interfaces — produces:**

```python
@dataclass(frozen=True, slots=True)
class DeliveryItem:
    file_id: str
    kind: Literal["photo", "document", "video"]
    size_bytes: int | None
    gs_uri: str | None

@dataclass(frozen=True, slots=True)
class DeliveryMessage:
    items: tuple[DeliveryItem, ...]
    caption: str                  # HTML-ready (escaped free fields, our <b> only)
    carries_video: bool = False   # the main УЗИ pack flag (D6 lives in the sender)

def compose_delivery(
    cs: CollectedSet, *, supplement: str | None = None,   # C13 — ф4 passes None
) -> tuple[DeliveryMessage, ...]:
```

Composition rules (parent §4.6-5 — owner-approved renders; captions CODE-composed from stored
slot data, sonographer's words VERBATIM, free fields `html.escape`d):
1. **Main УЗИ pack:** every `ultrasound` slot's video file(s) + every CLEAN (`not has_finding`)
   ultrasound бланк. Caption: `<b>УЗИ:</b> {organ labels, comma-joined} — без отклонений.` +
   the always-visible key numbers line when found in `parameters` (эндометрий, АФК
   справа/слева — match parameter `name` case-insensitively on «эндометрий» / «фолликул»);
   missing endometrium → append `⚠️ Эндометрий в заключении не указан` (bold ⚠️ line);
   video without ANY бланк → `⚠️ Заключение узиста не приложено`.
2. **Each `has_finding` ultrasound бланк** = its OWN message:
   `<b>{label_ru}:</b>\n⚠️ {conclusion}\n{key numbers}\nРекомендовано: {recommendation}`
   (recommendation line only when present). The video NEVER travels here.
3. **Clean lab analyses** (`analysis`, no deviations: every parameter flag == "normal") →
   packs the COMPOSER splits at ≤10 items (C17; caption `<b>Кровь:</b> {labels} — всё в
   норме.` on the first pack of a split, label list comma-joined).
4. **Deviation-carrying analyses** (any parameter flag != normal) → each its OWN message:
   `<b>{label_ru}:</b>` + one line per parameter: `⚠️ {name}: {value} {unit}` for abnormal,
   plus a closing line naming normal ones (`{names} — отрицательно/в норме` when the slot
   mixes — parent ПЦР render) — implement as: abnormal lines first (⚠️), then
   `{normal names, comma-joined} — в норме.` when any normal parameters exist.
5. **Анкета pack:** all `is_document` slot files, caption `<b>Анкета</b>` — PRIMARY rounds
   always carry it (ф4 dispatches only primary rounds).
6. `supplement` non-None would append a final text-only message — ф4 never does (C13).
Empty groups produce no message; deterministic order: 1 → 2* → 3/4* → 5.

- [ ] **Step 1 (RED):** table-test against `others/acceptance/anylysis/` ground truth
  (transcribed as fixtures — build `CollectedSet` literals mirroring the real girl: 5 УЗИ
  slots of which 3 have findings, 9 analyses incl. ПЦР with deviations, video, анкета):
  assert message count, item grouping, caption texts (exact strings for the parent's four
  render examples), warnings on video-without-бланк and missing endometrium, 11 clean
  analyses → the composer emits TWO pack messages (10+1, caption on the first — C17).
  FAIL: ImportError.
- [ ] **Step 2:** implement pure function + helpers. **Step 3 (GREEN)** + `/lint` + commit
  `feat(ф4 T9): delivery composer — packs, findings separate, key numbers, warnings`.

**DoD:** parametrized tests cover: all-clean case (ONE pack), findings case, deviation
analysis case, video-no-бланк, no-video, анкета-only edge (missing passport impossible —
CollectedSet always has one). **Risk:** caption drift vs owner-approved wording — mitigated:
exact-string asserts transcribed from parent §4.6-5.

---

### T10 — `GroupSender.send_media_group` mock parity + delivery sender

> **Execute amendment (2026-07-14, T8→T10):** the `GroupSender.send_media_group`
> METHOD moved to T8 — it is the post-seam's first consumer, so `board_service.py`
> cannot type-check without it (the true dependency edge). T8 adds the additive
> method + its `tests/libs/telegram/test_group_sender.py` unit test. T10 keeps the
> mock-server route + mock-feature test + `/mock-sync` + the D6 delivery sender.

**Files:**
- Create: sender half in `apps/doctor/services/delivery.py` (`DoctorDeliveryService`)
- Test: `tests/mock_server/tests/test_send_media_group_documents.py` (mock-feature test),
  `tests/apps/doctor/services/test_delivery_sender.py`
- Run `/mock-sync` after (testing.md Mock parity — same phase).

**Interfaces — produces:**

```python
# group_sender.py — additive; kind="send"; General translate like every send
async def send_media_group(
    self,
    chat_id: int,
    media: list[InputMediaDocument],
    *,
    message_thread_id: int,
) -> list[Message]:
    return await self._submit(
        chat_id,
        kind="send",
        run=lambda: self._bot.send_media_group(
            chat_id=chat_id,
            media=media,
            message_thread_id=self._general_to_none(message_thread_id),
        ),
    )

# delivery.py sender half
_CLOUD_UPLOAD_CAP_BYTES = 50 * 1024 * 1024   # Bot API cloud upload cap

class DoctorDeliveryService:
    __slots__ = ("_blob", "_board")
    def __init__(self, *, board: DoctorBoardService, blob: BlobStore) -> None: ...

    async def deliver(
        self, *, cfg: DoctorGroupConfig, case_id: int, thread_id: int,
        messages: tuple[DeliveryMessage, ...],
    ) -> list[PostedFile]:
        """For each DeliveryMessage: resolve the D6 video decision, then
        board.post_to_topic(...). Returns every PostedFile in posted order
        (record_round input)."""
```

D6 video rule (per message with `carries_video`): for each video item — if `gs_uri` set AND
`size_bytes` is not None AND `size_bytes <= _CLOUD_UPLOAD_CAP_BYTES`: download via
`BlobStore.download(gs_uri, tmp)` to a `tempfile.TemporaryDirectory()` path and ride INSIDE
the documents album as `InputMediaDocument(media=FSInputFile(tmp_path, filename=...))`;
otherwise (`gs_uri` None / oversize / download raises `OSError`-family or any blob error —
catch narrow: the BlobStore impl's error surface + `OSError`) → log WARNING
`doctor_delivery_video_fallback` and post the video FIRST as its own
`sender.send_video(chat_id, video=file_id, ...)` via `post_to_topic` with a 1-item video
message, album ships without it. Either way delivery completes (dispatch NEVER blocks on the
video — D6).

- [ ] **Step 1 (RED):** (a) mock-feature test: two `InputMediaDocument`s through a real
  aiogram `Bot` against the mock server → 200, two messages, `media_group_id` shared, one-item
  album → `TelegramBadRequest`; (b) GroupSender test: `send_media_group` paces through the
  queue + translates thread 1 → None (existing test patterns in
  `tests/libs/telegram/test_group_sender.py`); (c) sender test: oversize video (200 MB) →
  fallback send_video(file_id) + album without it; in-cap video with gs_uri → FSInputFile in
  album (mock BlobStore writes bytes); pack of 1 → send_document (C3); the post_to_topic
  defensive chunk belt (>10 items → ≤10 chunks) is T8's test, not repeated here. FAIL.
- [ ] **Step 2:** implement; **Step 3 (GREEN)**; **Step 4:** run `/mock-sync` → report clean;
  `/lint`; commit `feat(ф4 T10): GroupSender.send_media_group + doctor delivery sender (D6)`.

**DoD:** mock serves the documents-album shape; D6 both branches tested; `/mock-sync` clean.
**Risk:** tmp-file lifetime — `TemporaryDirectory` context spans the album send (await inside
the `with`).

---

### T11 — Doctor adapter `dispatch_case` + providers

**Files:**
- Create: `apps/doctor/adapters/doctor_link.py`, `apps/doctor/providers/registry.py`,
  `apps/doctor/providers/board.py`, `apps/doctor/providers/dispatch.py`
- Test: `tests/apps/doctor/adapters/test_dispatch_case.py`,
  `tests/apps/doctor/providers/test_providers.py`

**Interfaces — produces:**

```python
# adapters/doctor_link.py
_DUTY_FOR_PROGRAM: dict[str, DoctorLinkDuty] = {
    "surrogate": "surrogate_verdict",
    "surrogate_donor": "surrogate_verdict",   # doctor 1 is always first (§4.1-1)
    "donor": "donor_verdict",
}

class BoardDoctorDispatcher:
    __slots__ = ("_board", "_case_repo", "_delivery", "_reader", "_registry")
    def __init__(self, *, registry: DoctorRegistry, reader: CollectedSetReader,
                 case_repo: DoctorCaseRepository, board: DoctorBoardService,
                 delivery: DoctorDeliveryService) -> None: ...

    async def dispatch_case(self, *, contact_id: int, program: LabLinkProgram,
                            send_id: int, girl_name: str,
                            manager: str | None) -> DispatchResult:
        # 1. duty = _DUTY_FOR_PROGRAM[program]; holder = registry.primary_for(duty)
        #    → None: raise DoctorNotConfiguredError(f"no active primary for {duty}")
        # 2. cfg = registry.config_for(holder.tg_group_id) (None → same error)
        # 3. cs = await reader.collected_set(send_id)
        # 4. case = await case_repo.get_or_create(contact_id, holder.doctor_id)
        # 5. snapshot round for send_id exists → return recorded DispatchResult
        #    (idempotent re-entry, §4.5)
        # 6. round_no = len(snapshot.rounds) + 1 (computed, never stored — §4.12-1)
        # 7. board.open_case_surface(...) → (board_mid, thread_id, topic_mid)
        # 8. delivery.deliver(...) → posted
        # 9. board.record_round(...); insert_event(DELIVERY_POSTED)
        # 10. return DispatchResult(case.id, holder.doctor_id, round_no, duty,
        #        slots=tuple((s.slot_id, s.label_ru) for s in cs.slots))  # C16
```

Providers (auto-discovered — DI §6; one file per domain):

```python
# providers/registry.py
class DoctorRegistryProvider(Provider):
    @provide(scope=Scope.APP)
    async def registry(self, pool: asyncpg.Pool) -> AsyncIterator[DoctorRegistry]:
        yield await DoctorRegistryRepository(pool).load()   # boot snapshot; seed+restart

# providers/board.py — APP scope THROUGHOUT (the dispatch runs outside any
# Telegram update — sink f&f / sweep; pool-only repos, APP-scoped
# GroupSender/TopicService deps; the LabSinkProvider / DI-§15 precedent)
class DoctorBoardProvider(Provider):
    @provide(scope=Scope.APP)
    def case_repo(self, pool: asyncpg.Pool) -> DoctorCaseRepository: ...
    @provide(scope=Scope.APP)
    def board(self, case_repo: DoctorCaseRepository, topics: TopicService,
              sender: GroupSender, registry: DoctorRegistry) -> DoctorBoardService: ...
    @provide(scope=Scope.APP)
    def delivery(self, board: DoctorBoardService,
                 blob: BlobStore) -> DoctorDeliveryService: ...

# providers/dispatch.py
class DoctorDispatchProvider(Provider):
    @provide(scope=Scope.APP)
    def dispatcher(self, registry: DoctorRegistry, reader: CollectedSetReader,
                   case_repo: DoctorCaseRepository, board: DoctorBoardService,
                   delivery: DoctorDeliveryService) -> DoctorDispatcher: ...
```

`apps/doctor/providers/__init__.py` gets the `get_all_providers()` discovery body — copy
`apps/lab/providers/__init__.py` verbatim (11 lines, `discover_providers`).

- [ ] **Step 1 (RED):** adapter unit tests with AsyncMock board/delivery/reader + real repos:
  happy path returns `DispatchResult(duty="surrogate_verdict")` for program
  `surrogate_donor`; pure `donor` routes to `donor_verdict`; empty registry raises
  `DoctorNotConfiguredError`; repeat call for the same `send_id` returns WITHOUT re-posting
  (board mock not called). Provider test: `make_async_container(InfraProvider(), …lab…,
  doctor providers, TestProvider overrides)` resolves `DoctorDispatcher` (guards
  GraphMissingFactoryError — the conduit-1b C3b lesson). FAIL.
- [ ] **Step 2:** implement; **Step 3 (GREEN)** + `/lint` + commit
  `feat(ф4 T11): doctor dispatcher adapter + DI providers (program→duty routing)`.

**DoD:** routing matrix tested for all three programs; idempotent re-entry proven.
**Risk:** APP-scope graph mistake → the provider test catches at container build.

---

### T12 — Guard + bootstrap + handlers + wiring

**Files:**
- Rewrite: `apps/doctor/features/board/__init__.py` (real `setup(container)`)
- Create: `apps/doctor/features/board/handlers.py`, `apps/doctor/features/board/filters.py`
- Modify: `main.py` (3 wiring points: import block ~`:33`, `features_discovered` block
  `:265-286` + router inclusion, container `:410-418`), `tests/mock_server/e2e_harness.py`
  (`get_doctor_providers` import + container line `:218-227`)
- Modify: `apps/doctor/features/__init__.py` (auto_discover body — copy
  `apps/lab/features/__init__.py`, `PRIORITY = {"doctor_board": 0}`)
- Test: `tests/apps/doctor/features/board/test_guard.py`, `.../test_setup.py`,
  `.../test_handlers.py`

**Behaviour (design §4.8, D5 — owner decision 2026-07-14):**

```python
def _make_is_allowed(container, registry: DoctorRegistry):
    async def is_allowed(chat_id: int, user_id: int) -> bool:
        cfg = registry.config_for(chat_id)
        if cfg is None:
            return False
        if user_id in registry.duty_holder_ids(chat_id):      # duty holders
            return True
        async with container() as request:
            repo = await request.get(DoctorRegistryRepository)
            if await repo.is_nurse_of_group(
                group_db_id=cfg.group_db_id, telegram_id=user_id
            ):
                return True                                    # their nurses
            checker = await request.get(ManagerAuthChecker)
            manager = await checker.get_by_telegram_id(user_id)
        return (manager is not None and manager.is_active
                and manager.role is ManagerRole.OWNER)         # active OWNER (D5)
    return is_allowed
```

MANAGERS stay read-only — they fail all three checks → the guard's plain «нет доступа»
delete+hint (§4.16-C — `TopicGroupGuard` copied 1:1 with
`board_topic_id=GENERAL_THREAD_ID`). `setup()` mirrors
`apps/lab/features/board/__init__.py:33-59`: group filter over `registry.group_ids()`, one
guard per group, `_bootstrap_boards` renames General → `DoctorBoardTemplates.board_topic_title()`
+ posts/pins the minimal header (isolated try/except per group — the lab `:62-91` shape,
`force_ru()` instead of `force_uz()`). `DoctorRegistryRepository` needs a REQUEST-scope
provide for the guard lookup — add to `providers/registry.py`
(`@provide(scope=Scope.REQUEST)`).

Handlers (`handlers.py` — thin, handlers.md §1):
- `DoctorCardCb.filter(F.act == DoctorCardAction.TOPIC)` → `board.ensure_topic(cid,
  operator_id=cb.from_user.id)` → repaint keyboard green + toast (the lab on_topic
  discipline; `@flags.callback_answer(pre=False)` + `callback_answer.text`).
- LIST_SHOW/LIST_HIDE → `board.toggle_list` + `edit_card_keyboard`/caption edit via card_ops.
- Registered via `create_board_router()` local factory (name=`"doctor_board"`).

`main.py` deltas (exact):
1. `from apps.doctor.features import auto_discover as discover_doctor_features` +
   `from apps.doctor.providers import get_all_providers as get_doctor_providers` (import
   block).
2. `doctor_routers = await discover_doctor_features(container, content_mw)` + include AFTER
   lab (group-scoped router — order vs DM surfaces irrelevant; keep last) + `doctor=` count
   in the `features_discovered` log call.
3. `*get_doctor_providers(),` in `make_async_container` (after `get_lab_providers()`).
`e2e_harness.py`: same import + `*_filter_providers(get_doctor_providers()),` after lab.

- [ ] **Step 1 (RED):** guard tests (MockTelegramBot supergroup): duty holder text passes on
  board thread; nurse passes (seeded doctor_nurse row); OWNER passes (D5); manager message →
  deleted + «нет доступа» hint; stranger button → toast. Setup test: empty registry → router
  matches no chats. Wiring: `pytest tests/mock_server/tests/test_bot_startup_against_mock.py`
  (boots main app factory) must stay green with doctor providers added. FAIL first on
  ImportError.
- [ ] **Step 2:** implement guard/bootstrap/handlers + wiring. **Step 3 (GREEN):** full
  `pytest tests/` (container graph touched — run everything); `/lint`; commit
  `feat(ф4 T12): doctor board feature — guard (D5 owner-writer), bootstrap, handlers, wiring`.

**DoD:** whitelist matrix (holder/nurse/owner/manager/stranger) fully tested; bot boots
against mock with the doctor app wired. **Risk:** container graph — mitigated by the startup
test + T11 provider test.

---

### T13 — `SENT_TO_DOCTOR` event + folds + state fields

**Files:**
- Modify: `apps/potential/models/enums.py` (EventType member),
  `apps/potential/models/doctor_1st_state.py`, `apps/potential/models/doctor_2nd_state.py`,
  `apps/potential/services/track_state/compute_doctor_1st.py`,
  `apps/potential/services/track_state/compute_doctor_2nd.py`,
  `.claude/rules/timezone.md` (ONE registry-table row — applied-sync, C9)
- Test: `tests/apps/potential/services/track_state/test_compute_doctor_1st.py` (extend),
  `.../test_compute_doctor_2nd.py` (extend),
  `.../test_doctor_fold_legacy_replay.py` (new), `.../test_no_two_blue_lines.py` (new)

**Interfaces — produces:**

```python
class EventType(StrEnum):
    ...
    SENT_TO_DOCTOR = "sent_to_doctor"   # ф4 §4.5: the conveyor dispatch commit mark

# both state dataclasses gain (additive, defaults keep every constructor valid):
    sent_on: date | None = None
    awaiting_conclusion: bool = False
    send_id: int | None = None

# compute_doctor_1st — ONE new branch in the SAME chronological walk:
        elif et == EventType.SENT_TO_DOCTOR:
            if p.get("duty") != "surrogate_verdict":
                continue
            chain.reset()
            state = Doctor1stState(
                kind=TrackBStageKind.ACTIVE,
                sent_on=ev.created_at.astimezone(TASHKENT).date(),
                awaiting_conclusion=True,
                send_id=_send_id_int(p),
            )
            logger.debug("doctor_1st_dispatched", event_id=ev.id,
                         contact_id=ev.contact_id)
# compute_doctor_2nd — identical with duty == "donor_verdict".
# _send_id_int(p): int(p["send_id"]) with tolerant None on absence/garbage
# (logger.warning "doctor_event_payload_malformed").
```

Legacy branches (`ACTION_SCHEDULED(kind=doctor_*)` / `ANALYSIS_RESULT` /
`ANALYSIS_DONOR_RESULT` / `CONTACT_REJECTED`) stay byte-untouched.

`timezone.md` row (append to the reference map table — required by the rule's own sync
clause): `| Doctor fold dispatch dates (blue 🥼 line) | **Asia/Tashkent** |
`ev.created_at.astimezone(TASHKENT).date()` in `compute_doctor_1st/2nd` SENT_TO_DOCTOR
branches | Manager-facing chronology — the advisor §_render_event precedent |`.

- [ ] **Step 1 (RED):** (a) fold tests: a SENT_TO_DOCTOR event with
  `duty="surrogate_verdict"` → `doctor_1st.kind is ACTIVE`, `awaiting_conclusion is True`,
  `sent_on` = Tashkent date, `doctor_2nd` untouched (and mirrored); a later legacy
  `ANALYSIS_RESULT` chained event does NOT resurrect old state (latest wins — the walk order
  already guarantees; assert anyway); (b) invariant test (§4.4-4): fold a history holding
  BOTH duties' dispatch events — assert at most one state has `awaiting_conclusion` per the
  single-target routing (construct the only reachable histories: surrogate_donor →
  doctor 1 only in ф4); (c) legacy replay: fixture list of prod-shaped legacy doctor events
  (`ACTION_SCHEDULED kind=doctor_1st` → `ANALYSIS_RESULT verdict=ok` / `treatment_needed` /
  `rejected`, + doctor_2nd variants) folded BEFORE and AFTER the branch addition —
  states equal (`==` on the frozen dataclasses; grill-5 deploy-day zero-change). Run: the
  new-branch tests FAIL (`SENT_TO_DOCTOR` not defined — trivially red); the replay test is
  written GREEN by construction (it pins the invariant for the future — mark it with a
  comment, it is a drift-lock not a TDD red).
- [ ] **Step 2:** implement enum + fields + branches + the timezone.md row.
- [ ] **Step 3 (GREEN):** `pytest tests/apps/potential/services/track_state -v` then full
  suite; `/lint`; commit `feat(ф4 T13): SENT_TO_DOCTOR event + blue-waiting fold branches
  (additive; legacy replay locked)`.

**DoD:** all fold tests green; `PriorityGroup.DOCTOR_1ST/2ND` float verified free (kind
ACTIVE drives `priority.py:55-58` — assert in one test). **Risk:** legacy repaint — the
replay drift-lock is the mitigation.

---

### T14 — `DoctorDispatchService` + sink hook + drain + provider

**Files:**
- Create: `apps/potential/services/doctor_dispatch.py`,
  `apps/potential/providers/doctor_dispatch.py`
- Modify: `apps/potential/adapters/lab_sink.py` (constructor + `analyses_collected` tail),
  `apps/potential/providers/lab_sink.py` (inject the service),
  `tests/mock_server/client.py::_drain_all_renders` (add the new drain — testing.md §21)
- Test: `tests/apps/potential/services/test_doctor_dispatch.py`,
  `tests/apps/potential/adapters/test_lab_sink.py` (extend)

**Interfaces — produces:**

```python
# services/doctor_dispatch.py
_DISPATCH_TASKS: set[asyncio.Task[None]] = set()

def fire_dispatch(service: DoctorDispatchService, *, contact_id: int,
                  send_id: int) -> None:
    """Supervised f&f (error-handling.md §7): strong-ref set + done-callback
    logging doctor_dispatch_failed at ERROR (error topic). The lab tool never
    waits on doctor Telegram I/O (D2)."""

async def drain_pending_dispatch_tasks() -> None:
    """E2E teardown helper — the lab drain_pending_anchor_tasks pattern."""

class DoctorDispatchService:
    __slots__ = ("_dispatcher", "_events", "_pool")
    def __init__(self, pool: asyncpg.Pool, dispatcher: DoctorDispatcher) -> None: ...

    async def dispatch_one(self, *, contact_id: int, send_id: int) -> bool:
        """True = SENT_TO_DOCTOR now exists (dispatched or already there).
        flow_run_id bound; doctor_dispatch_started/completed events.
        1. milestone SELECT-then-skip (the sink C17 pattern, same SQL shape as
           lab_sink._milestone_exists) → True early.
        2. contact row: SELECT name, program_type, assigned_to FROM
           call_bot.contacts WHERE id=$1; manager pseudonym via the
           lab_repo.manager_pseudonym JOIN shape (by contact, not send).
        3. events = CandidateEventsRepository(pool).get_for_contact(contact_id);
           program = compute_effective_program(program_type, events) — not a
           valid LabLinkProgram ('surrogate'/'surrogate_donor'/'donor') →
           logger.error("doctor_dispatch_failed", reason="no_program") → False
           (the stale-pending escalation surfaces it — §4.1-5).
        4. result = await self._dispatcher.dispatch_case(...)
        5. INSERT the SENT_TO_DOCTOR candidate_events row (created_by=0; payload:
           send_id · case_id · doctor_id · round_no · round_kind='primary' ·
           duty=result.duty · slots=[{"slot_id": sid, "label_ru": lbl}
           for sid, lbl in result.slots] — C16).
        6. doctor_dispatch_completed; return True."""

    async def run_sweep_once(self) -> int: ...   # T15
```

Sink hook (`lab_sink.py`):

```python
class EventCandidateLabSink:
    __slots__ = ("_doctor_dispatch", "_pool")
    def __init__(self, pool: asyncpg.Pool, *,
                 doctor_dispatch: DoctorDispatchService | None = None) -> None: ...
    # analyses_collected(): after the existing _write_milestone returns —
    #     if self._doctor_dispatch is not None:
    #         fire_dispatch(self._doctor_dispatch,
    #                       contact_id=contact_id, send_id=send_id)
    # (fires on the duplicate-skip path too — dispatch_one is idempotent and
    #  this doubles as the poller-replay retry; cheap SELECT when done.)
```

Providers: `LabSinkProvider.sink` gains the `DoctorDispatchService` dependency;
`apps/potential/providers/doctor_dispatch.py`:

```python
class DoctorDispatchProvider(Provider):
    @provide(scope=Scope.APP)
    def service(self, pool: asyncpg.Pool,
                dispatcher: DoctorDispatcher) -> DoctorDispatchService: ...
```

Drain: `tests/mock_server/client.py` — import `drain_pending_dispatch_tasks` and append to
`_drain_all_renders()` (`client.py:34-44`).

- [ ] **Step 1 (RED):** service tests (AsyncMock DoctorDispatcher, real PG):
  happy → SENT_TO_DOCTOR row written with the full payload incl. `duty` + `slots`; second
  call → skip (`doctor_dispatch_skipped_duplicate`), dispatcher called once;
  `DoctorNotConfiguredError` from the port → False, NO event row, `doctor_dispatch_failed`
  logged; missing program → False + reason="no_program". Sink test: `analyses_collected`
  with a wired service fires the task (drain + assert dispatcher awaited); with
  `doctor_dispatch=None` behaves exactly as today (existing tests untouched — C14). FAIL.
- [ ] **Step 2:** implement + wire providers + drain. **Step 3 (GREEN)** full suite; `/lint`;
  commit `feat(ф4 T14): dispatch trigger — potential DoctorDispatchService + supervised f&f
  sink hook`.

**DoD:** idempotency proven; failure paths logged not raised; existing sink tests pass
unmodified. **Risk:** f&f leak — the strong-ref set + drain in mock client (testing.md §21).

---

### T15 — Dispatch retry sweep + stale escalation + scheduled job

**Files:**
- Modify: `apps/potential/services/doctor_dispatch.py` (`run_sweep_once` + pending query),
  `scheduled_jobs.py` (job + registration), `main.py` (startup pass beside the lab sweep
  `:316-321`)
- Test: `tests/apps/potential/services/test_doctor_dispatch_sweep.py`

**Produces:**

```python
_IN_FLIGHT_WINDOW = timedelta(minutes=2)    # closes the race with the inline attempt
_STALE_AFTER = timedelta(hours=1)           # error-topic escalation

# pending = ANALYSES_COLLECTED with no SENT_TO_DOCTOR for the same send_id (C6: no new index)
_PENDING_SQL = """
SELECT ce.contact_id,
       (ce.payload->>'send_id')::bigint AS send_id,
       max(ce.created_at) AS collected_at
FROM call_bot.candidate_events ce
WHERE ce.event_type = 'analyses_collected'
  AND NOT EXISTS (
      SELECT 1 FROM call_bot.candidate_events s
      WHERE s.contact_id = ce.contact_id
        AND s.event_type = 'sent_to_doctor'
        AND s.payload->>'send_id' = ce.payload->>'send_id')
GROUP BY ce.contact_id, ce.payload->>'send_id'
HAVING max(ce.created_at) < $1
"""

async def run_sweep_once(self) -> int:
    # doctor_sweep_started; rows = fetch(_PENDING_SQL, now - _IN_FLIGHT_WINDOW)
    # per row (isolated try/except — the TopicService.sweep per-item precedent):
    #   dispatched = await self.dispatch_one(...)
    #   if not dispatched and now - collected_at > _STALE_AFTER:
    #       logger.error("doctor_dispatch_stuck", contact_id=..., send_id=...,
    #                    pending_for_s=...)   # every sweep — TelegramErrorHandler
    #                                          # dedup keeps it from spamming
    # doctor_sweep_completed(dispatched=n, pending=len(rows)); return n
```

`scheduled_jobs.py`: `_run_doctor_dispatch_sweep_once(app)` resolving
`DoctorDispatchService` from the container (the `_run_lab_topic_sweep_once` shape) +
`ScheduledJob(id="doctor-dispatch-sweep", trigger=CronTrigger(minute="*/5",
timezone=TASHKENT))`. `main.py`: startup pass in its own try/except beside the lab sweep
(`doctor_dispatch_sweep_startup_failed` on exception).

- [ ] **Step 1 (RED):** seed PG: collected 3 min ago w/o sent → sweep dispatches (mock port);
  collected 1 min ago → skipped (in-flight window); collected 2 h ago + port raising
  `DoctorNotConfiguredError` → `doctor_dispatch_stuck` at ERROR (capture_logs) and row stays
  pending; after the port recovers → next sweep dispatches (the girl is never lost). FAIL.
- [ ] **Step 2:** implement + register job + startup pass. **Step 3 (GREEN)** full suite;
  `/lint`; commit `feat(ф4 T15): dispatch retry sweep — DB-derived pending, stale escalation`.

**DoD:** all four sweep scenarios tested; job visible in `all_jobs()`. **Risk:** none beyond
C6 (decided).

---

### T16 — Manager renders + close seatbelt

**Files:**
- Modify: `apps/potential/features/potential_pipeline/render/track_b_doctor_1st_line.py`,
  `.../track_b_doctor_2nd_line.py`,
  `apps/potential/features/potential_pipeline/templates/analysis_templates.py`
  (`ReceiveTemplates` two methods), `.../render/track_b_analyses_line.py`
  (`_closed_success_accordion` header),
  `apps/potential/services/track_state/compute_analyses.py:30-70` (loud malformed log),
  `apps/potential/mcp_producer_tools.py::_run_close_send` (+ seatbelt),
  `apps/potential/mcp_producer_messages.py` (refusal text)
- Create: `apps/potential/services/track_state/pending_verdict.py`
- Test: render tests (extend both doctor-line files' tests), UZ-branch test, seatbelt tests
  in `tests/apps/potential/test_mcp_producer_tools.py`

**Produces:**

```python
# ReceiveTemplates (analysis_templates.py) — the waiting_results family (§4.1-3):
@staticmethod
def waiting_conclusion() -> str:
    return _t(ru="ждём заключение", uz="xulosani kutyapmiz")
@staticmethod
def waiting_conclusion_days(days: int) -> str:
    return _t(ru=f"ждём заключение {days} дн.",
              uz=f"xulosani kutyapmiz {days} kun")

# track_b_doctor_1st_line.py — NEW first branch in build_doctor_1st_lines
# (before the legacy ACTIVE branch; 2nd file mirrors with ActionIcon.DOCTOR_2ND):
    if (state.kind == TrackBStageKind.ACTIVE and state.awaiting_conclusion
            and state.sent_on is not None):
        fmt = format_day_month_short(state.sent_on, today=today)
        if state.sent_on >= today:
            tail = ReceiveTemplates.waiting_conclusion()
        else:
            tail = ReceiveTemplates.waiting_conclusion_days(
                (today - state.sent_on).days)
        return [TrackLine(sort_date=state.sent_on,
                          text=f"🔵 {ActionIcon.DOCTOR_1ST.value} {fmt} {tail}")]

# track_b_analyses_line.py::_closed_success_accordion — bold header (C11):
    if state.deviations:
        bullets = "\n".join(
            ReceiveTemplates.deviation_line(d) for d in state.deviations)
        block = f"**Отклонения:**\n{bullets}"     # md_to_telegram_html → <b>
        return block, block

# compute_analyses.py::_parse_deviations — malformed FINDING entry now loud
# (carry-forward item 1): in the except/skip path, when the entry claimed
# kind == "finding" → logger.error("deviation_payload_malformed", entry=...)
# (reaches the error topic); non-finding entries keep logger.warning.
# Render never crashes — the C22 tolerant skip stays.

# pending_verdict.py (pure, reusable per §4.1-4)
type PendingDoctor = Literal["doctor_1st", "doctor_2nd"]
def pending_doctor_verdict(card: PotentialCardData) -> PendingDoctor | None:
    if card.doctor_1st.awaiting_conclusion:
        return "doctor_1st"
    if card.doctor_2nd.awaiting_conclusion:
        return "doctor_2nd"
    return None

# mcp_producer_messages.py
@staticmethod
def close_pending_verdict(which: PendingDoctor) -> str:
    doc_ru = "1-го врача" if which == "doctor_1st" else "2-го врача"
    doc_uz = "1-shifokor" if which == "doctor_1st" else "2-shifokor"
    return (f"⛔ Ждём заключение {doc_ru} — закрыть можно после его вердикта. / "
            f"{doc_uz} xulosasini kutyapmiz — yopish undan keyin mumkin.")

# _run_close_send — insert AFTER the card fetch (mcp_producer_tools.py:875),
# BEFORE any write:
        if (blocking := pending_doctor_verdict(card)) is not None:
            return _refuse(ctx, "close_send", contact_id,
                           "doctor verdict pending",
                           reply=ProducerMsg.close_pending_verdict(blocking))
```

- [ ] **Step 1 (RED):** (a) render tests: state with `awaiting_conclusion, sent_on=today` →
  `🔵 🥼 … ждём заключение`; `sent_on=today-2d` → `… ждём заключение 2 дн.`; 🥼🥼 mirror;
  UZ branch via `_lang_var.set("uz")`; legacy states render EXACTLY as before (existing
  tests untouched); (b) accordion test: deviations present → block starts
  `**Отклонения:**` and the rendered card HTML (through `format_full_text_block`) contains
  `<b>Отклонения:</b>`; clean panel unchanged; (c) PROVEN-RED probe for the header: run the
  existing accordion test file first — current code has no header (red by exact-string
  assert); (d) seatbelt: card folded from a SENT_TO_DOCTOR history → `_run_close_send`
  returns the refusal, NO `ACTION_CANCELLED` written; without pending verdict → old
  behaviour intact; (e) malformed finding entry → `logger.error` captured. FAIL.
- [ ] **Step 2:** implement. **Step 3 (GREEN)** full suite; `/lint`; commit
  `feat(ф4 T16): blue 🥼 lines + Отклонения header + close seatbelt + loud finding parse`.

**DoD:** blue line on card AND list (list = same fold — assert via one list-render test);
seatbelt refusal bilingual; nothing legacy repainted. **Risk:** header wording — exact string
from parent §4.1-2.

---

### T17 — Readers: advisor, reports, registries + doctor topic sweep

**Files:**
- Modify: `apps/potential/services/advisor_context.py` (`_DOCTOR_EVENTS:45` + renderer map
  `:200-250`), `apps/potential/services/report/detailed_rows.py` (handler + `_HANDLERS`),
  `apps/potential/services/report/summary_tables.py:88-93` (funnel flags — C15),
  `docs/system/apps/potential/logging-events.md`,
  `docs/system/apps/potential/events-catalog.md`
- Create: `apps/doctor/services/topic_sweep_source.py`, doctor sweep job in
  `scheduled_jobs.py`, `docs/system/apps/doctor/logging-events.md`
- Test: advisor/report test extensions, `tests/apps/doctor/services/test_topic_sweep.py`

**Produces:**

```python
# advisor_context.py
_DOCTOR_EVENTS = frozenset({..., EventType.SENT_TO_DOCTOR})
# renderer (§4.15-2 wording, HISTORY is English like every renderer):
EventType.SENT_TO_DOCTOR: lambda ev, p: (
    f"sent to doctor {'1' if p.get('duty') == 'surrogate_verdict' else '2'} "
    f"(round {p.get('round_no', '?')}, "
    f"{len(p.get('slots') or [])} items)"
),

# detailed_rows.py — a dispatch OPENS the doctor block, mirroring
# _sched_doctor_1st (detailed_rows.py:  `self._open(icon, _Line(...), ev.id)`);
# register EventType.SENT_TO_DOCTOR: _on_sent_to_doctor in _HANDLERS:
def _on_sent_to_doctor(self, ev: _Ev, p: _P, created: date) -> None:
    is_first = p.get("duty") == "surrogate_verdict"
    icon = ActionIcon.DOCTOR_1ST if is_first else ActionIcon.DOCTOR_2ND
    if is_first:
        label = action_label(icon, repeat=self._seen_doctor_1st)
        self._seen_doctor_1st = True   # the _sched_doctor_1st repeat discipline
    else:
        label = action_label(icon)     # _sched_doctor_2nd tracks no repeat flag
    self._open(
        icon,
        _Line(
            action=label,
            created=_fmt(created),
            due=_fmt(created),  # dispatched = due now; no scheduled date exists
        ),
        ev.id,
    )

# summary_tables.py funnel (C15):
FunnelColumn.DOCTOR_1: (existing_any) or any(
    e.event_type == EventType.SENT_TO_DOCTOR
    and e.payload.get("duty") == "surrogate_verdict" for e in win),
FunnelColumn.DOCTOR_2: eq.scheduled(win, "doctor_2nd") or any(
    e.event_type == EventType.SENT_TO_DOCTOR
    and e.payload.get("duty") == "donor_verdict" for e in win),

# apps/doctor/services/topic_sweep_source.py — the lab source mirrored
_IDLE_HOURS = 12
def case_id_from_key(key: str) -> int: ...
class DoctorOverdueTopicSource:
    async def overdue(self, now: datetime) -> list[OverdueTopic]:
        # case_repo.overdue_topics(now - 12h) → OverdueTopic(group_id=cfg of
        # the case's doctor duty group, thread_id, key=f"case:{id}",
        # is_deletable=True)  — pending_question already excluded by SQL (ф4:
        # always false)
# scheduled_jobs.py: _run_doctor_topic_sweep_once — on_deleted repaints 📂 blue
# (force_no_topic=True) BEFORE mark_topic_swept (C5); CronTrigger(minute="*/15").
```

Doc registries: `docs/system/apps/potential/events-catalog.md` gains the `sent_to_doctor`
row (payload shape incl. `duty`, writer, readers); `logging-events.md` (potential) gains
`doctor_dispatch_*`/`doctor_sweep_*`; NEW `docs/system/apps/doctor/logging-events.md` lists
the doctor-side events (T8/T12/T17 names). Unseen fold NOT touched — `doctor_message` is ф7
(conscious skip, recorded in the coverage map).

- [ ] **Step 1 (RED):** advisor test: SENT_TO_DOCTOR renders the line + appears under
  `HistoryScope.DOCTOR`; report tests: detailed row emitted; funnel DOCTOR_1 counts a
  dispatch-only window; sweep test: overdue case swept via `TopicService.sweep` fake +
  writeback order (repaint before null — assert call order with AsyncMock). FAIL.
- [ ] **Step 2:** implement. **Step 3 (GREEN)** full suite; `/lint`; commit
  `feat(ф4 T17): SENT_TO_DOCTOR readers (advisor, reports) + doctor topic sweep + registries`.

**DoD:** grep-verified: every `candidate_events` consumer family from the design's checklist
(folds T13 · advisor T17 · reports T17 · unseen SKIP-by-design · registries T17) has its
change or recorded skip. **Risk:** none.

---

### T18 — E2E scenes + knowledge sync

**Files:**
- Create: `tests/apps/doctor/scenarios/test_doctor_dispatch_e2e.py`
  (`pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]`)
- Create/modify docs via the doc skills (Step 3).

- [ ] **Step 1 (RED→GREEN, happy path):** E2E via `e2e_bot` harness (doctor providers wired
  in T12): seed registry rows (group + partner + primary duty) by INSERT; seed a collected
  lab send (snapshot with 2 slots + files rows) + contact with program `surrogate`; call
  `EventCandidateLabSink(pool, doctor_dispatch=svc).analyses_collected(...)`; await
  `drain_pending_dispatch_tasks()`; assert: doctor group chat got board card (photo +
  caption `🤰 {name} · {date}`), topic created, delivery messages present (album + captions),
  `SENT_TO_DOCTOR` row exists with `duty="surrogate_verdict"`, manager card fold shows the
  blue line; replay `analyses_collected` → NO duplicate topic/card (message count stable).
- [ ] **Step 2 (failure path):** empty registry → drain → NO event row; sweep with a stale
  row → `doctor_dispatch_stuck` at ERROR; then seed the registry → `run_sweep_once()` →
  dispatched (the girl is never lost). Both scenes green; full `pytest tests/` green.
- [ ] **Step 3 — knowledge sync (enumerated; draft was made at Design, finalize now):**
  1. Invoke `dev-system-spec` → CREATE `docs/system/apps/doctor/core.md` (tables, registry
     model, dispatch flow + sweep, delivery composition, guard/whitelist, 📂 lifecycle,
     file_no rule); UPDATE `docs/system/apps/potential/track-b.md` (blue 🥼 line + close
     seatbelt), `docs/system/apps/potential/events-catalog.md` (done in T17 — verify),
     `docs/system/apps/lab/intake.md` (CollectedSetReader row + finding-kind gate),
     `docs/system/apps/potential/list.md` + `docs/system/apps/lab/general-board.md`
     (👑 icon rows).
  2. Invoke `dev-manager-skill` → UPDATE `ai/surfaces/qa-assistant/potential/skills/`
     `potential-track-b` (blue line wording RU/UZ verbatim from T16 templates + seatbelt
     answer), `potential-main-card`, `potential-list` (👑 + blue line row),
     `ai/surfaces/qa-assistant/qa/skills/qa-report` (👑 in the program tables — replaces the
     stale `🤰🥚`).
  3. `dev-ai-brain` — N/A: ф4 ships NO LLM surface (doctor brain = ф5; the manager brain's
     conversational seatbelt rule also ф5 per design §4.12) — recorded skip.
- [ ] **Step 4:** commit `feat(ф4 T18): doctor dispatch E2E scenes + knowledge sync`.

**DoD:** two E2E scenes green in the full suite; every doc/skill named above updated (diff
shows the rows). **Risk:** E2E flake via undreained f&f — the T14 drain hook is registered in
`_drain_all_renders`.

---

## 7. Spec-coverage map (design §3 № → tasks)

| Design change | Task(s) |
|---|---|
| №1 registry migration | T1 |
| №2 work-pair migration + namespace + count test | T1 |
| №3 `apps/doctor` skeleton + module tag + main.py wiring | T2 (skeleton) + T12 (wiring) |
| №4 `libs/lab_link` read port + adapter + carry-forward 2/4 | T4 |
| №5 `libs/doctor_link` seam | T5 (+C16 slots field, T11 fills) |
| №6 dispatch trigger + `sent_to_doctor` writer + idempotency | T14 (+enum in T13) |
| №7 retry sweep + stale escalation | T15 |
| №8 doctor board/topic machinery + rounds/file_no + post seam | T7 + T8 |
| №9 delivery composition + `send_media_group` + mock parity | T9 + T10 |
| №10 📋 checklist render | T7 (`checklist_block`) + T8 (`toggle_list`) |
| №11 guard + bootstrap + feature setup | T12 |
| №12 topic sweep source + job | T17 |
| №13 event + folds + readers checklist | T13 (folds) + T17 (advisor/reports/registries; unseen = recorded skip) |
| №14 manager card renders + carry-forward 1 | T16 |
| №15 close seatbelt | T16 |
| №16 👑 replace + knowledge sync + E2E | T6 (code) + T18 (docs/skills/E2E) |
| Grill-1 force_ru | T7 (+tests under `uz`) |
| Grill-2 double dispatch | T8 (round idempotency) + T14 (milestone skip) + T15 (window) |
| Grill-3 file_no frozen | T8 (`record_round` + test) |
| Grill-5 one post seam | T8 (drift-lock) |
| Grill-6 registry mis-seed | T11 (error) + T15 (retry + escalation) + T18 (scene) |
| D6 video fallback | T10 |
| §4.4-4 invariant | T13 |
| Owner D5 (owner writes; managers read-only) | T12 |

No orphan requirement; no orphan task (every task row maps back above).

## 8. Test scope

`pytest tests/` — the one canonical command (testing.md §1) for every done/green claim; task
steps may narrow to a subdir only inside the edit-run loop. `/lint` per task.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design decision D1–D7 + §3 №1–16 maps to a task (coverage
  map §7); terminology matches the design (CollectedSet/DispatchResult/SENT_TO_DOCTOR) and
  the code (force_ru mirrors `render.py:41` force_uz; `case:{id}` mirrors `send:{id}`).
- [x] COMPLETENESS: PASS — coverage map has no orphans; every error path has a task + test
  (DoctorNotConfiguredError T11/T15/T18; thread-gone T8; video fallback T10; malformed
  payload T13/T16); Clarify log C1–C17 closes every ambiguity, nothing left open.
- [x] GRANULARITY: PASS — 18 tasks, each with its own RED test set, run command and commit;
  no placeholder text (scanned for TBD/TODO/«handle errors»/«similar to» — the two «mirror/
  transcribe X» directives always name the exact source file:line and state the delta).
- [x] DEPENDENCY: PASS — graph §6 topologically ordered; [P] marks verified independent
  (T2/T4/T5/T6/T9/T13 touch disjoint files); migrations are single-deploy additive (no
  rename/drop — two-deploy rule N/A).
- [x] TESTABILITY: PASS — every task names exact test files, run commands and expected
  FAIL/PASS; exact-string asserts pin the owner-approved captions (T9) and toasts/lines (T16).
- [x] FRESH-EXECUTOR: PASS — §0 reads-first list, all signatures inline, mirror sources
  named by path:line, no fact left to recall.
- [x] SAFETY: PASS — per-task risk/rollback lines; the only hard-to-reverse artifact
  (migrations) is additive-only and never edited after apply; deploys are out of scope.
- [x] RELOCATIONS: N/A — the phase moves/renames NO file (verified: design §3 file column
  contains only new ° files and in-place edits; the 👑 change replaces VALUES, not paths).
- [x] OBSERVABILITY: PASS — §4 Norms names every event (started/completed/failed per flow,
  flow_run_id bound per dispatch, contact_id+send_id+case_id keys); registries updated (T17);
  INFO on prod per logging.md.
- [x] ERROR-SURFACING: PASS — `doctor_dispatch_failed` (done-callback) and
  `doctor_dispatch_stuck` (sweep) at ERROR → TelegramErrorHandler; no silent drop anywhere
  (the girl is never lost — T15 scene proves recovery); no user-waiting surface exists on
  the dispatch path (background), the manager-facing seatbelt refusal is bilingual (T16).
- [x] GROUND-TRUTH: PASS — external ledger §2 filled (aiogram probed on installed 3.29.1 —
  call/models/errors/limits/mock parity; no other new external surface); internal facts
  carry file:line throughout (sink `lab_sink.py:116-133`; coercion `candidate_event.py:23`;
  priority `priority.py:55-58`; funnel `summary_tables.py:88-93`; fresh-db
  `test_migrate_fresh_db.py:77`; md-bold `full_text_block.py:15-27`; drain
  `client.py:34-44`; container sites `main.py:410-418`, `e2e_harness.py:218-227`).
- [x] CROSS-REFS: PASS — after final numbering, grepped the finished doc for `T\d+` and
  `C\d+` refs: every pointer targets the intended task/clarify entry (C16 declared in T14 and
  applied in T5/T11 specs; T8↔T9 `DeliveryItem` ordering note present).
- [x] RED-FIXTURES: PASS — every claimed-red fixture is either trivially red (ImportError /
  missing enum member — exempt class) or was PROVEN against live code at Plan time: the
  T4 finding-gate red (current `snapshot.py:121-138` filters on `has_finding` alone — read
  2026-07-14), the T16 header red (current `_closed_success_accordion`
  `track_b_analyses_line.py:53-63` has no header string), the T1 count red
  (`test_migrate_fresh_db.py:77` asserts 37 today). The T13 legacy-replay test is declared
  green-by-construction (drift-lock, not TDD) explicitly in its step.
- [x] PATH-PIN: PASS — every cited path verified to exist by ls/grep during Plan (sources
  read; test files marked «create»; `others/acceptance/anylysis/` listed in the parent
  §4.6 ground-truth note); new paths are explicitly «Create:».
- [x] BLAST-GREP: PASS — (a) DI graph: container construction sites enumerated
  (`main.py:410`, `e2e_harness.py:218` — T12 edits both; T11 provider test guards
  GraphMissingFactoryError); sink constructor sites enumerated (2 test files + provider —
  kept valid via C14 default); (b) hardcoded counts: fresh-db `applied == 37 → 39` (T1);
  `grep -rn "🤰👶" tests/` sweep is a T6 step; (c) no ban-/scope-list contradicts the plan
  (the new T8 seam drift-lock's allowed set {board_service, card_ops} matches exactly the
  files this plan lets send).
- [x] REUSE-CATALOG: PASS — §3 ledger names reused components and the build-new list; probe
  re-run 2026-07-14 verdict identical to the design's (0 duplicate families in area).
