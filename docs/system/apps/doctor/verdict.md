# System — doctor verdict (conveyor-2-verdict, ф5 + group engine, ф5а)
Technical twin of the verdict flow: the doctor pronounces in the girl's topic — kind buttons, a many-writers batched brain interrogation over the per-topic conductor, the D5 double-locked ✅ (rights-gated press + code-verified cited author), `record_response` with the code invariants, the `doctor_verdict` event carrying motivation + evidence, the pinned normalized verdict, and the manager card closing its blue 🥼 line. Source of truth: `apps/doctor/` + `apps/potential/services/track_state/compute_doctor_{1st,2nd}.py`.
Cross-links: `system/apps/doctor/core.md`, `system/apps/doctor/logging-events.md`, `system/libs/flows/topic-turns.md`, `system/apps/potential/track-b.md`, `system/apps/potential/events-catalog.md`.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| Topic card, state 1 — the four kind buttons | `apps/doctor/features/board/render.py::ensure_verdict_keyboard` |
| Topic card, state 2 — the naming confirm row (`✅ Да, лечение` / `◀ Нет`) | same, `pending_choice` branch |
| Topic card, state 3 — collapsed after the kind is chosen | same, `rnd.chosen_kind` branch |
| Topic card, state 4 — collapsed forever after the verdict commits | same, `committed=True` branch |
| Button labels | `apps/doctor/features/board/templates.py::DoctorBoardTemplates.kind_*` / `.confirm_*` |
| Kind tap → confirm row | `apps/doctor/features/board/handlers.py::on_verdict_choose` |
| `◀ Нет` → back to the four kinds | `…::on_verdict_back` |
| `✅ Да, <kind>` → persist the choice | `…::on_verdict_confirm` |
| No-access toast on a tap without rights | `libs/templates/topic_group.py::TopicGroupTemplates.no_access` (no new wording) |
| A text line in the topic → ENQUEUE on the conductor (ф5а) | `apps/doctor/features/dialog/handlers.py::on_doctor_dialog_text` |
| The batched brain turn (one per burst) | `apps/doctor/features/dialog/runner.py::build_doctor_batch_runner` |
| ✏️ hint toast (a typed correction IS the edit) | `apps/doctor/features/dialog/templates.py::DoctorDialogTemplates.edit_hint` |
| ✅ on the brain's confirm screen | `apps/doctor/features/dialog/handlers.py::on_doctor_confirm` |
| ◀ cancel — drafts deleted, dialog closed | `…::on_doctor_cancel` |
| The posted + pinned normalized verdict | `apps/doctor/services/board_service.py::commit_verdict_surface` |
| Caption tail (`· 🟢 Подходит` …) | `apps/doctor/features/board/render.py::verdict_tail` |
| Topic-title glyphs (`🟢🤒🧪` / `🔴`) | `…::verdict_glyphs` + `…::topic_title(glyphs=…)` |
| Manager card — the bare close of the blue line | `apps/potential/features/potential_pipeline/render/track_b_doctor_1st_line.py::build_doctor_1st_lines` |

Verbatim on-screen strings (kept as full language pairs — `templates.md` §11; the doctor group renders hard-RU via `force_ru()`, the UZ mirror is dormant):
RU «🟢 Подходит» / UZ «🟢 Mos keladi» · RU «🟢🤒 Подходит, лечение» / UZ «🟢🤒 Mos keladi, davolash» · RU «🤒 Лечение» / UZ «🤒 Davolash» · RU «🔴 Не подходит» / UZ «🔴 Mos kelmaydi» · RU «◀ Нет» / UZ «◀ Yo'q».

## The LLM surface

`Surface.DOCTOR_OPERATOR` — registered from `apps/doctor/providers/operator.py::DoctorOperatorProvider` via `libs/llm/engine/normalizer_surface.py::build_doctor_operator_config`: `output_language="ru"`, `tools=""`, `model=MODEL_SONNET`, `memory_namespace="doctor"` (ф5а D6: `RedisSessionStore(surface="doctor")` — the interrogation RESUMES across turns; STATE/HISTORY are still rebuilt only on the FIRST turn), `disallowed_tools=DENY_ALL_FS`, own `DoctorOperatorPool` (`libs/llm/engine/claude_pool.py`). Brain bundle: `ai/surfaces/doctor-operator/CLAUDE.md` + `.claude/rules/1-verdict.md` + the shared fragments (messaging · conductor · dialog-output · refusal-tone; deliberately NO `uzbek-latin.md` — the one Uzbek field is code-guarded, see invariant 7). Brain dir: `Settings.doctor_operator_project_path` (`libs/core/config.py`, defaults in-repo).

**Session keying (ф5а §4.4).** The Claude session is keyed by the DIALOG, not the chat: `libs/llm/engine/claude_runner.py::run_once` takes a `SessionRoute(thread_id, session_tid)`; the engine passes `session_tid=deps.dialog_key` (= `case_id` here), so the pointer `claude:sid:doctor:{case_id}`, `_active` and `stop()` all key per case. Without it every topic of one group shared one session. The 12 h idle sweep clears that memory: `scheduled_jobs.py::_run_doctor_topic_sweep_once` → `stop_background(case_id)` + `clear_memory(case_id)` (`doctor_topic_swept_memory_cleared`). The lab 24 h sweep deliberately does NOT clear lab session memory — a re-opened lab topic resumes the SAME girl's context (benign; the 7 d Redis TTL bounds it).

**Batched prompt (ф5а §4.5).** `apps/doctor/services/dialog_service.py::compose_batch` renders the buffered lines; the first turn wraps them into the whole picture via `…::_first_turn_prompt(case, input_block)`:
`PLACE: {passport_name} · {program RU}` · `HISTORY:` (DOCTOR scope, `apps/potential/adapters/doctor_history.py::AdvisorCaseHistoryReader`) · `STATE:` (`apps/doctor/services/verdict_context.py::build_verdict_state`) · `INPUT:` + one line per buffered message. Later turns send `INPUT:` + the block only. A discarded draft prepends `REBUILD_LINE` (`libs/flows/topic_turns.py`) so the brain answers afresh.

Every INPUT line is speaker-attributed — `apps/doctor/services/speakers.py::speaker_prefix` → `[HH:MM #id] Name (role): text`; the time is the line's own enqueue stamp (`TopicLine.ts`, Tashkent), the `#id` is the Telegram message id (the citation anchor for B1), a reply rides inline as ` (reply to: «…»)`. The role is the `SpeakerRole` enum (`apps/doctor/models/enums.py` — English values, brain-facing prompt data a human never sees): `doctor` · `chief_doctor` · `nurse` · `manager` · `owner` (the OWNER resolves to his own role via `ManagerRole.OWNER`, never a generic `manager`), resolved from the registry by `…::resolve_speaker`. The vocabulary is pinned brain↔enum by `tests/apps/doctor/test_brain_contract.py`.

## The conductor (ф5а)

Handlers are enqueue-only (§4.18-A6): `on_doctor_dialog_text` resolves the case, retires live keyboards (A4 — new input kills a stale ✅ via `_retire_live_keyboards`), and `submit`s a `TopicLine` to the APP-scope `TopicTurnConductor` (`libs/flows/topic_turns.py` — full contract in `system/libs/flows/topic-turns.md`). The widened `StateFilter(None, BrainDialogSG)` means a line arriving during `normalizing` queues instead of silently falling to the media catch-all. A reply to the bot or its @username/name token (`_is_direct_address`) flushes the batch immediately (`urgent=True`).

The runner (`build_doctor_batch_runner`) opens ONE request scope per batch, re-resolves the case (gone → `topic_batch_dropped_no_case`, batch dropped), resolves each line's speaker, accumulates `speaker_map` (message_id → sender, newest 500) + `dialog_msg_ids` + `initiator_id` (the FIRST writer — the capture identity for the whole topic-shared dialog) in the topic-shared FSM (CHAT_TOPIC key `(chat, chat, thread)` — D1, `main.py::create_dp`), and AWAITS `libs/flows/brain_dialog.py::run_topic_turn`. Rebuild-before-send: `pending_input` = `_newer_lines_pending` (queue size > the CURRENT batch size — the batch's own uncommitted lines still sit in the queue under peek-then-commit); a `REBUILD` outcome discards the draft and the conductor re-runs on the grown batch, capped at `MAX_REBUILD_STREAK` (then `force_post`).

**Honest stale-✅ (ф6 T15, variant А).** `_run_doctor_confirm` runs `conductor.try_begin_exclusive(key)` BEFORE any toast (after the D5 rights gate): a clean press (lock free + empty queue) takes today's optimistic-toast path; a stale press (buffered lines / a turn in flight, or `submit_exclusive` later returns False) gets the honest toast `Пришли новые сообщения — покажу обновлённое подтверждение`, the pressed keyboard is stripped, and the press is re-queued as the `SYNTHETIC_CONFIRM_PRESS` INPUT line (`synthetic_confirm_line_enqueued`) so the brain re-presents a fresh confirm on the fuller picture — never a ghost commit. The runner's drop-guard filters that synthetic line once the round's verdict is committed (`has_verdict_committed` → `synthetic_confirm_line_dropped`; a synthetic-only batch is `DROPPED`), so a post-commit re-confirm is impossible; a human line is never dropped. The microsecond optimistic-toast TOCTOU window is the accepted §5-G4 residual.

## State + events

`doctor_case_events` (doctor side, append-only — `apps/doctor/models/enums.py::DoctorCaseEventType`):
- `kind_chosen` — payload `{round_no, chosen_kind}`; written by `on_verdict_confirm`.
- `verdict_committed` — payload `{round_no, kind, text, tail, glyphs}`; written by `commit_verdict_surface` and read back by `DoctorCaseRepository.latest_verdict_committed` (the rebuild's truth).

`candidate_events` (the girl's history — `apps/potential/models/enums.py::EventType.DOCTOR_VERDICT`, written by `apps/potential/adapters/doctor_sink.py::EventCandidateDoctorSink.doctor_verdict`). Payload keys: `send_id` (always `None` — case/round are the keys) · `case_id` · `doctor_id` · `round_no` · `program` · `duty` (`surrogate_verdict`/`donor_verdict` — the fold discriminator) · `kind` (`approved`/`cure_first`/`rejected`) · `motivation` · `reason_code` · `evidence_file_ids` · `evidence_file_nos` · `plan[]` (`order`, `step` ∈ {`treatment`,`analyses`}, `text_ru`, `text_uz`, `drug`, `dose`, `duration`, `closing`) · `clinician_id` · `clinician_kind` (`doctor`/`nurse`/`chief_doctor`). `created_by` = the acting human's telegram id. Append-only: a second verdict on the same round is a legal supersede, and both rows stay.

Snapshot fields filled here (`apps/doctor/models/snapshot.py::CaseRound`): `chosen_kind: ChosenKind | None` (the tap hook) and `verdict_message_id: int | None` (the posted verdict).

The 4 buttons collapse into the 3-valued event kind — `apps/doctor/features/board/render.py::kind_for_choice`: `approved` and `approved_with_plan` both record `approved` (the plan is what distinguishes them).

## Code invariants — `record_response` refuses (apps/doctor/mcp_tools.py)

The tool is surface-gated to `DOCTOR_OPERATOR`; it resolves `CandidateDoctorSink`, `DoctorCaseRepository`, `DoctorRegistry` and `DoctorRegistryRepository` from the APP parent container (an MCP tool never sees a request container — hence `DoctorRegistryRepository` is APP-scoped in `apps/doctor/providers/registry.py`).

1. **Substance** — `motivation` non-empty AND `evidence_file_nos` non-empty (`_check_substance`).
2. **Structural kind** — one of the three literals; never re-parsed from text.
3. **Rights of the CITED author, by id (B1, ф5а)** — the schema REQUIRES `authorized_by_message_id` (the `#id` of the INPUT line where the rights holder pronounced the decision). The tool resolves the author through `ToolContext.speakers` (CODE-supplied from the dialog's `speaker_map` — never the model's word; a bool id, an unknown id or a missing map is refused with the citation directive), then `_rights(…, telegram_id=author_id)` → `apps/doctor/services/verdict_rights.py::resolve_verdict_actor` in the case's OWN group (`case.group_db_id` → `DoctorRegistry.duty_for`; legacy NULL rows fall back to `duty_row_for_doctor`): the duty holder → `doctor`; a `verdict_override` holder → `chief_doctor`; a nurse ONLY with the repeat flag (ф5 passes `repeat_flag=False` everywhere — she is always refused); anyone else → refusal. The verdict's `clinician_id/kind` is the CITED author; the event row's `created_by` is the PRESSER.
4. **Cure-first needs a closing step** — `kind=cure_first` is refused unless ≥1 plan step has `closing=true`.
5. **Supersede is allowed** — same rights check, append-only (latest-wins in the fold).
6. **Numbers, not ids** — `evidence_file_nos` are resolved to `file_ids` through the snapshot's `file_refs`; an unknown number is refused with the valid range.
7. **Uzbek is Latin** — every `plan[].text_uz` passes `libs/core/uzbek_latin.py::guard_uzbek_latin` at this seam (`_latinize_plan`).
8. **Confirm gate** — the tool runs only on the ✅ turn (`ToolContext.confirmed`, set in `on_doctor_confirm` and nowhere else).

Each refusal is a brain-facing directive naming the missing thing (never a user popup) and logs `doctor_tool_record_response_refused`.

**The D5 double lock (owner 2026-07-14).** The finger-half lives in the handler (`apps/doctor/features/dialog/handlers.py::_run_doctor_confirm`): the ✅ PRESS itself is rights-gated — `DoctorDialogService.verdict_actor_for(topic, telegram_id=presser)`; no right → a self-dismissing no-access toast (`doctor_confirm_refused_no_rights`), nothing runs, the keyboard survives. The words-half is invariant 3 above. The model turn then runs OFF-handler via `conductor.submit_exclusive` (the webhook never holds the per-topic isolation lock across a model turn); if buffered lines exist or a worker holds the topic lock, the press is skipped stale (`topic_confirm_skipped_stale`) — the rebuild re-presents a fresh confirm, nobody commits a stale intent.

## Commit chain (§4.8) — `board_service.py::commit_verdict_surface`

The candidate event is the commit point; everything below is surface, and the order is fixed:
1. post the normalized verdict (the confirm body) into the topic;
2. pin it — a failure logs `doctor_verdict_pin_failed` (ERROR) and DEGRADES;
3. delete the interrogation drafts (`delete_messages_chunked`);
4. repaint the topic + board captions with `verdict_tail(...)` and re-title the topic with `verdict_glyphs(...)` (`_repaint_decided`). The WHOLE step is wrapped in the `_DEGRADE_ERRORS` catch (`doctor_verdict_repaint_failed`, ERROR), and the re-title inside it logs `doctor_topic_retitle_failed` (ERROR). Post-work fix `9520cf8c`: the caption edits go through `card_ops._EDIT_ERRORS`, which deliberately does NOT swallow transients (that narrowness is the fire-and-forget contract, `error-handling.md` §5) — so a network blip used to propagate out and skip steps 5-6 entirely, leaving a verdict that was posted and pinned yet invisible to `has_verdict_committed` and to every rebuild, forever;
5. snapshot: `verdict_message_id` + the pin id appended;
6. append the `verdict_committed` case event.

Steps 2-4 degrade; steps 5-6 propagate on failure (losing them would blind the heal). `_heal_verdict` carries the same wrapper — there the verdict is ALREADY re-posted, so losing `verdict_message_id` would make the next rebuild re-post it again, stacking a duplicate on every sweep. The ✅ seatbelt is `ToolSignals.verdict_committed` (`libs/llm/mcp/registry.py`) — set by the tool strictly AFTER the sink insert returned; the brain's words are never the truth.

**Passive heal (G10).** A crash between the event and the post leaves a decided case with no verdict in the topic. `ensure_topic` → `_heal_verdict` re-posts + re-pins it from the latest `verdict_committed` case event when the round's `verdict_message_id` is null, and the anchor keyboard comes from `ensure_verdict_keyboard(committed=…)` so a swept topic never resurrects the kind buttons.

## Manager side (the fold)

`compute_doctor_1st` / `compute_doctor_2nd` gain a `DOCTOR_VERDICT` branch (filtering on `payload.duty`): `rejected` → `CLOSED_NEGATIVE`, `approved`/`cure_first` → `CLOSED_SUCCESS`; `closed_at` = the event's Tashkent date; `verdict` = the event kind verbatim; `awaiting_conclusion` returns to `False`, which releases the close seatbelt (`apps/potential/services/track_state/pending_verdict.py::pending_doctor_verdict`). Latest-wins: a supersede simply folds later. An unknown kind is ignored with `doctor_{1st,2nd}_unknown_verdict_ignored` (**ERROR** since `9520cf8c` — it means the girl's blue wait never closes, so the manager is left with a stuck card and WARNING never reaches the error topic).

The line renders BARE in ф5 — `🟢 🥼 {дата}` / `🔴 🥼 {дата}` with an empty expandable (plan hints + reject reasons are ф6). The legacy hide-rule keys on the legacy `treatment_needed` value only, so a conveyor `cure_first` close never hides the line.

Readers swept (K-1): `apps/potential/services/advisor_context.py` (`_DOCTOR_EVENTS` + a renderer line) and `apps/potential/services/report/detailed_rows.py::_on_doctor_verdict` (closes the 🥼 block 🟢/🔴). `report/summary_tables.py` is deliberately unchanged — the funnel counts stage-reach at dispatch (pinned by `tests/apps/potential/services/report/test_detailed_rows_doctor_verdict.py::test_funnel_unchanged_by_the_verdict`).

## Engine additions

- `libs/flows/brain_dialog.py::split_silent_line` + `SILENT_PREFIX = "[[SILENT:"` — the fifth marker of the whole-line family. A reply that is ONLY the marker posts nothing, logs `brain_dialog_silent_pass` (INFO, with the reason) and reopens input; a marker mixed with a body drops the line, logs `brain_dialog_silent_line_ignored` (WARNING) and delivers the body.
- `…::run_topic_turn` (ф5а) — the AWAITED group seam the batch runners drive: same body as the DM turn but it never touches the busy states (a group never content-blocks humans; state stays `in_dialog`), never fire-and-forgets (the conductor's worker IS the supervision), and returns a `TurnOutcome` (`POSTED`/`SILENT`/`REBUILD`/`DROPPED`; an error banner is POSTED — commit, no paid retry loop). The rebuild check runs after the silent resolution and BEFORE any confirm-stash write, so a discarded draft leaves `confirm_*` untouched. The DM producer path (`feed_input`/`_turn_task`) is behaviour-identical.
- `…::scrub_marker_fragments` (ф5а, closes the ф5 split-marker leak) — after the five well-formed whole-line splits, any surviving `[[SILENT:`/`[[TOAST:`/`[[FACTS:`/`[[PHOTO:` fragment (a second whole marker, or an unterminated one spilling onto following lines) is dropped with `brain_dialog_marker_scrubbed` (WARNING) — a raw `[[…` can no longer reach a person on ANY surface (hypothesis-pinned in `tests/libs/flows/test_brain_dialog_silent.py`).

## Known residuals

- **The flow has still never run against a real Telegram group or doctor** — live acceptance stays owed, including the re-run of the ф5 9-probe suite over the batched INPUT format + the three ф5а probes (`probe_10_batch_citation` / `probe_11_rebuild` / `probe_12_disagreement`, `others/acceptance/conveyor-2/verdict/probes/`).
- **No General (girl-less) dialog** — text in the General thread returns early (C26 status quo; ф8/ф9).
- **No media route** in a doctor topic — logged `doctor_dialog_media_ignored` (INFO) and left unanswered until ф7 (owner-locked: no interim stub).
- **The nurse's verdict right never activates** — `repeat_flag=False` is a literal at both call sites until ф9 wires the repeat-entry machinery.
- **Duplicate `evidence_file_nos`** (`[3, 3]`) are tolerated — the verdict cites one file twice. Judged harmless: file IDENTITY is protected by the snapshot's `file_no` uniqueness validator.
- **G10 residual stands by design** — a crash between the candidate event and the pin is healed by the next rebuild (`_heal_verdict`).
- **`run_once` placeholder posts bypass `GroupSender` pacing** on group turns — pre-existing, net-improved by batching (one placeholder per BATCH, not per line); recorded, not fixed.

Closed by ф5а (were ф5 residuals): the `USER_IN_TOPIC` split-dialog keying (→ global `CHAT_TOPIC`, drift-locked in `tests/apps/call_bot/test_main.py`), the split `[[SILENT:]]` leak (→ `scrub_marker_fragments`), the two-group mis-route (→ `doctor_cases.group_db_id`, migration `db/migrations/doctor/002_case_group_and_thread_index.sql`, case-scoped readers `DoctorRegistry.config_for_db_id`/`duty_for`) and the missing `topic_thread_id` indexes (doctor 002 + `db/migrations/lab/008_thread_index.sql`).

## Files

`apps/doctor/mcp_tools.py` · `apps/doctor/services/{verdict_rights,verdict_context,speakers,dialog_service,board_service}.py` · `apps/doctor/features/board/{callbacks,templates,render,handlers}.py` · `apps/doctor/features/dialog/{__init__,handlers,runner,templates}.py` · `apps/doctor/providers/operator.py` · `apps/doctor/repositories/{case_repo,registry_repo}.py` · `apps/doctor/models/{enums,snapshot}.py` · `apps/doctor/config.py` · `db/migrations/doctor/002_case_group_and_thread_index.sql` · `db/migrations/lab/008_thread_index.sql` · `apps/potential/adapters/{doctor_sink,doctor_history}.py` · `apps/potential/providers/{doctor_sink,doctor_history}.py` · `apps/potential/services/track_state/compute_doctor_{1st,2nd}.py` · `apps/potential/services/advisor_context.py` · `apps/potential/services/report/detailed_rows.py` · `libs/doctor_link/__init__.py` · `libs/flows/{brain_dialog,topic_turns}.py` · `libs/providers/topic_turns.py` · `libs/llm/mcp/registry.py` · `libs/llm/engine/{claude_pool,claude_runner,redis_session_store,normalizer_surface}.py` · `libs/providers/claude_pools.py` · `scheduled_jobs.py` · `ai/surfaces/doctor-operator/`.
