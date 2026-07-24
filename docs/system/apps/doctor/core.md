# System — doctor conduit (conveyor-2-core, ф4)
Technical twin of the doctor conveyor: when a girl's lab work reads «собрано», a deterministic path delivers her card + personal topic + full file set into the right doctor's Telegram group and turns the manager card blue. Source of truth: `apps/doctor/` + `apps/potential/services/doctor_dispatch.py`.
Cross-links: `system/apps/potential/track-b.md`, `system/apps/lab/intake.md`, `system/apps/potential/events-catalog.md`, `system/apps/doctor/logging-events.md`.

## Data (migrations)

`db/migrations/call_bot/023_doctor_registry.sql` (registry — seeded by hand for acceptance):
- `doctor_groups` (`tg_group_id UNIQUE`, `label` = `doctor_1`/`doctor_2`, `is_active`)
- `doctor_partners` (`telegram_id UNIQUE`, `medical_role`, `language`, `is_active`)
- `doctor_duties` (`doctor_id` FK, `duty` = `surrogate_verdict`/`donor_verdict`/`verdict_override`, `group_id` FK, `is_primary`, `is_active`) — partial UNIQUE `idx_doctor_duties_one_primary` = exactly one active primary per duty
- `nurses` (`telegram_id UNIQUE`) + `doctor_nurse` (M2M)

`db/migrations/doctor/001_init.sql` (work pair, `doctor` namespace — LAST in `db/migrate.py::MIGRATION_NAMESPACES`):
- `doctor_cases` (`UNIQUE (contact_id, doctor_id)`, `topic_thread_id NULL`, `pending_question`, `snapshot jsonb`, `last_activity_at`; partial `idx_doctor_cases_sweep` on `last_activity_at WHERE topic_thread_id IS NOT NULL AND NOT pending_question`)
- `doctor_case_events` (append-only: `topic_created`/`card_posted`/`delivery_posted`/`topic_swept`)

Fresh-DB migration count: 39 (`tests/libs/test_migrate_fresh_db.py`).

## The snapshot (`apps/doctor/models/snapshot.py`)

`DoctorCaseSnapshot` (frozen Pydantic, `doctor_cases.snapshot`): `version`, `header: CaseHeader | None`, `rounds: list[CaseRound]`, `pinned_message_ids`.
- `CaseHeader` — the topic-rebuild constants: `passport_file_id · program · girl_name · passport_name · manager · checklist[]` (persisted once at first-round open so `ensure_topic` + the 📋 toggle work from a bare `case_id`).
- `CaseRound` — `no`, `kind` (`primary`), `send_id`, `board_card_message_id`, `topic_card_message_id`, `file_refs[FileRefEntry]` (append-only `file_no`).
- `next_file_no(snap)` = max(existing)+1 (append-only, Grill-3); `round_for_send(snap, send_id)` (idempotent re-entry).

## Dispatch flow (potential side → doctor side)

Trigger: `EventCandidateLabSink.analyses_collected` (`apps/potential/adapters/lab_sink.py`) fires `fire_dispatch` (supervised f&f, D2) after the `analyses_collected` milestone. Also fires on the duplicate-skip path (idempotent retry).

`DoctorDispatchService.dispatch_one` (`apps/potential/services/doctor_dispatch.py`) — the whole check→dispatch→insert body is serialized per `(contact_id, send_id)` by an in-process `asyncio.Lock` (`_DISPATCH_LOCKS`, ф5а D3): two concurrent triggers (the inline fire + the `*/5` sweep) can no longer both pass the pre-side-effect SELECT and double-post one girl; the second waits, then hits step 1. TRIPWIRE: this holds ONLY because the bot is single-process/single-worker (architecture-LOCKED); workers > 1 would need `pg_try_advisory_lock`. The at-least-once residue REMAINS by design (§4.5): a crash AFTER the Telegram sends but BEFORE the `sent_to_doctor` insert → the sweep re-sends.
1. SELECT-then-skip on `sent_to_doctor` per `send_id` → return True early (`doctor_dispatch_skipped_duplicate`).
2. contact `name` + effective program (`compute_effective_program`); an invalid program → False, `doctor_dispatch_failed` reason=`no_program`.
3. `DoctorDispatcher.dispatch_case` (port `libs/doctor_link`); `DoctorNotConfiguredError` → False, reason=`not_configured` (the sweep retries).
4. INSERT `sent_to_doctor` candidate_event (payload: `send_id · case_id · doctor_id · round_no · round_kind · duty · slots[{slot_id,label_ru}]`). ф6 T9: `round_kind` is `_round_kind_for_send(contact_id, send_id)` — `secondary` when the newest SENT_TO_LAB carries `is_retake`, else `primary` (a re-take dispatches a SECONDARY round: imprint card, reply chain to the prior round, subset delivery skipping анкета).

`BoardDoctorDispatcher.dispatch_case` (`apps/doctor/adapters/doctor_link.py`): program→duty (`surrogate`/`surrogate_donor` → `surrogate_verdict`; `donor` → `donor_verdict`) → `registry.primary_for` → `reader.collected_set(send_id)` (the `CollectedSetReader` port, `libs/lab_link`) → `case_repo.get_or_create` → idempotent re-entry on `round_for_send` → `board.open_case_surface` → `delivery.deliver(compose_delivery(cs, round_kind=))` → `board.record_round(round_kind)` → `delivery_posted` event.

**ОЖИДАЕТСЯ line (ф6 T14).** The doctor STATE (`build_verdict_state`) appends a one-line `ОЖИДАЕТСЯ:` summary (`apps/doctor/services/expected_line.py`) — current round/kind · a tapped-but-unconfirmed verdict type · the girl's remaining doctor-plan steps (from `CaseBrainFacts.plan_remaining_ru`, filled potential-side from `card.verdict_plan.remaining()`) · else «ждём вердикт». The composed line also rides `brain_dialogs.context.expected` (runner `expected_line_for` + FSM stash). The lab has its own composer (`apps/lab/services/expected_line.py`: empty panel slots + the «идёт пачка» freshness heuristic) joined into its first-turn prompt.

Retry sweep: `DoctorDispatchService.run_sweep_once` — `analyses_collected` without `sent_to_doctor` per `send_id`, older than the 2-min in-flight window (`_PENDING_SQL`, C6 no new index); a row stuck > 1 h escalates `doctor_dispatch_stuck` at ERROR. Job `doctor-dispatch-sweep` (`*/5` Tashkent) + a startup catch-up (`main.py`).

## Board card + personal topic (`apps/doctor/services/board_service.py`)

`DoctorBoardService` — every render entrypoint calls `force_ru()` (parent design §5.1 family: dispatch runs in the lab operator's `uz` context). Sequential awaits, no f&f (a render failure must surface).
- `open_case_surface` — board card (General thread) + eager personal topic + pinned passport card; returns `(board_mid, thread_id, topic_card_mid)`; idempotent on a recorded round.
- `post_to_topic` — THE post choke point (parent design §5.5): 0 items → `send_message`; 1 → `send_document/photo/video`; 2–10 documents → `send_media_group`; >10 → ≤10 chunks. F-Z4a self-heal: thread-gone → `mark_topic_swept` + `forget_thread` + `ensure_topic` + retry ONCE.
- `ensure_topic` — 📂 create/rebuild: `ensure_personal_topic(key=f"case:{id}")` + post+pin passport card; a rebuild re-posts `snapshot.rounds[].file_refs` 1:1.
- `record_round` — the ONE `file_no` assignment site (Grill-3): append the round with append-only ordinals + `card_posted` event. f8b (row 16): after the append it writes one `delivered_refs` FILE row per posted file (`record_delivered_ref`, `kind=file`, `ref={file_no, file_id, case_id, album_key, label}`) so a later reply onto the file resolves to `(reply to: file N — label)`; `_rebuild_rounds` re-writes the same on a 12h-sweep rebuild (`_resend_file` returns the re-posted message id). `deliver_manager_message` (`adapters/doctor_link.py`, `sender_id` kwarg) writes a `manager_msg` ref for the text + a FILE ref for any attached file. See `system/apps/doctor/observer.md` (f8b — file triage).
- `refresh_board_keyboard` (📂 blue↔green) · `toggle_list` (📋 checklist from `header.checklist`).
Drift-lock: `sender.send_*` appear ONLY in `board_service.py` + `features/board/card_ops.py` (+ the one-time board bootstrap) — `tests/apps/doctor/test_topic_post_seam_drift.py`.

## Delivery composition (`apps/doctor/services/delivery.py`, §4.6-5)

`compose_delivery(cs)` — order: 1 main УЗИ pack (video + clean бланки; caption `<b>УЗИ:</b> {organ labels} — без отклонений.` + key numbers эндометрий/фолликулы; warnings `⚠️ Заключение узиста не приложено` / `⚠️ Эндометрий в заключении не указан`) → 2 each finding бланк as its own `<b>{label}:</b>\n⚠️ {conclusion}` message → 3 clean-analysis packs ≤10 (`<b>Кровь:</b> {labels} — всё в норме.`, caption on first pack) → 4 deviation analyses each their own message → 5 анкета pack (`<b>Анкета</b>`). Captions HTML-escape free fields; owner-approved RU verbatim.

D6 video (`DoctorDeliveryService.deliver`): a video inside a documents album is 400 MEDIA_INVALID. In-cap (`≤ _CLOUD_UPLOAD_CAP_BYTES = 50 MiB`) + `gs_uri` → `BlobStore.download` to a tempdir → rides the album as `InputMediaDocument(FSInputFile)`; else → `doctor_delivery_video_fallback` WARNING + the video posts alone first, the album ships without it. Delivery never blocks on the video.

## Guard + bootstrap (`apps/doctor/features/board/`)

`setup(container)` — `DoctorGroupFilter(registry.group_ids())` + one `TopicGroupGuard` per group (`board_topic_id=GENERAL_THREAD_ID`). Whitelist (D5, owner-writer): duty holders + their nurses + an active OWNER WRITE; managers stay READ-ONLY (plain «нет доступа»). `_bootstrap_boards` renames General → RU «Заключения» / UZ «Xulosalar» + pins the header (isolated try/except per group).
Handlers (`handlers.py`, thin): `DoctorCardCb` (prefix `drc`) TOPIC → `ensure_topic` + repaint + toast; LIST_SHOW/HIDE → `toggle_list` + caption edit.

Topic sweep: `DoctorOverdueTopicSource` (`apps/doctor/services/topic_sweep_source.py`, 12 h idle) + job `doctor-topic-sweep` (`*/15`); `on_deleted` repaints 📂 blue (`force_no_topic=True`) BEFORE `mark_topic_swept` (C5).

## Seams

- `libs/lab_link` — `CollectedSetReader` read port (lab→doctor; the C2 file-selection rule is applied lab-side in `apps/lab/adapters/collected_set.py`).
- `libs/doctor_link` — the ONLY potential→doctor crossing: `DoctorDispatcher` port + `DispatchResult` (`duty` + `slots`). Cross-app imports forbidden (boundary drift-locks).

## Manager-side fold (`apps/potential`)

`sent_to_doctor` event → `compute_doctor_1st/2nd` add an ACTIVE + `awaiting_conclusion` state (`sent_on` in Tashkent) → the blue line `🔵 🥼 {дата} ждём заключение [N дн.]` (`render/track_b_doctor_1st_line.py`). Close seatbelt: `pending_doctor_verdict` blocks `close_send` until the verdict lands. Readers: advisor HISTORY, detailed report rows, funnel DOCTOR_1/DOCTOR_2 (C15).

## Scope (this spec = the dispatch half)

**ф5 has shipped: the topic now TALKS.** The doctor brain, the verdict-kind buttons, `record_response` with its code invariants, the `doctor_verdict` event and the manager card's 🟢/🔴 close all live in `system/apps/doctor/verdict.md` — this spec stays the DELIVERY half (registry, dispatch, board card, topic, files, the blue line).

Still absent everywhere: `doctor_message` storage / 💬 badges / media routing in topics (ф7), the ДИФ/Вылет gates + plan hints + rounds 2+ + the reject branching/donor forward (ф6), and the doctor-2 «Заключение 1-го врача» supplement, which stays EMPTY (`supplement=None`, C13). At-least-once delivery: a retried dispatch may re-post files; `sent_to_doctor` is the commit mark. NOT deployed (conveyor-2 waits for the owner's big-bang).


## Idempotent surface posting (fix-1 F2-27)

Every multi-step posting flow persists each step's message ids AS IT POSTS and
re-sends only the not-yet-posted part on a retry.

| Mechanism | File · symbol |
|---|---|
| Dispatch resume memory | `apps/doctor/models/snapshot.py::PendingSurface` (`thread_id`, `topic_card_mid`, `board_mid`), held on `DoctorCaseSnapshot.pending_surfaces` keyed by `str(send_id)` |
| Consult + fill | `board_service.py::DoctorBoardService.open_case_surface` → `_remember_pending` after each posted step; logs `doctor_surface_resumed` (`step`=`anchor`/`board`) when a step is skipped |
| Clear | `record_round`'s `mutate` drops the send's entry in the SAME snapshot write that appends the round |
| Early binding | `set_topic_thread` runs IMMEDIATELY after `ensure_personal_topic`, BEFORE any posting — a mid-crash leaves a case-linked topic, never an orphan a doctor's verdict would fall into |
| Rebuild resume | `DoctorCaseSnapshot.rebuild_pending` is set before `_rebuild_rounds` and cleared after `_heal_verdict`; the cheap touch path in `ensure_topic` requires `case.topic_thread_id == thread_id AND not rebuild_pending` |
| Per-round skip | `CaseRound.rebuilt_in_thread` is stamped (with the round's fresh anchor mid) AFTER that round's posts land; `_rebuild_rounds` skips a round already stamped for the current thread, logging `doctor_topic_rebuild_resumed` |

All fields are additive with defaults — every persisted snapshot parses
unchanged and NO migration was needed (database.md §20).

## File-kind discipline (fix-1 F2-18 / F2-28)

A stored `file_id`'s TYPE is frozen: reusing a photo id inside a documents album
400s on real Telegram.
- `delivery.py::_deliver_one` branches on «does this pack contain a document»
  (not on `carries_video`) and resolves EVERY non-document out of a documents
  pack: videos via `_resolve_video`, photos via `_resolve_photo` (GCS bytes →
  fresh document upload). A photo with `gs_uri IS NULL` degrades to a SEPARATE
  visual album (`doctor_delivery_photo_fallback`) — dispatch never dies.
- `board_service.py::_album_media` builds each album entry BY ITEM KIND
  (`InputMediaPhoto`/`Video`/`Document`).
- `board_service.py::_posted_file_id` records the RESPONSE message's actual file
  id whenever the item was a fresh upload — a later `_resend_file` would
  otherwise send the ORIGINAL id under the new kind and crash.
- Mock parity: `tests/mock_server/validators.py::validate_media_kind` /
  `validate_media_group_kinds` mirror the three live 400s.

## Brain-text formatting boundary (fix-1 F2-63)

All three verdict-record posts (`commit_verdict_surface`,
`_repost_round_verdict`, `_heal_verdict`) convert through
`libs/telegram/markdown_html.py::md_to_telegram_html` with `parse_mode="HTML"`;
`doctor_dispatch.py::_build_supplement` converts the motivation and each plan
step the same way (its code-authored `<b>` header HTML-escapes the doctor name).
Registry drift-lock: `tests/test_brain_text_boundary.py`.

## Album caption position (fix-1 F2-55)

A pack's caption rides the LAST album item (`_post_album`), where Telegram
renders it under the whole pack; on the first item it rendered mid-pack. The
same rule applies to `libs/telegram/dm_files.py::_send_album`.

## Files
- `apps/doctor/` — `config.py`, `models/`, `repositories/`, `services/`, `adapters/`, `features/board/`, `providers/`.
- `apps/potential/services/doctor_dispatch.py` · `apps/potential/adapters/lab_sink.py` · `apps/potential/services/track_state/{compute_doctor_1st,compute_doctor_2nd,pending_verdict,doctor_dispatch_fold}.py`.
- `apps/lab/adapters/collected_set.py` · `libs/lab_link/__init__.py` · `libs/doctor_link/__init__.py` · `libs/telegram/group_sender.py::send_media_group`.
- Migrations `db/migrations/call_bot/023_*`, `db/migrations/doctor/001_*` · jobs `scheduled_jobs.py`.
