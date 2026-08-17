# System — doctor verdict (conveyor-2-verdict, ф5 + group engine ф5а + observer f7)

> **REWORKED 2026-08-17 — the no-button rework (owner's live order).** The
> confirm proposal and the ✅ press are GONE: the brain calls
> `record_response` directly in the batch turn the moment a rights holder
> (doctor / chief doctor; nurse for repeat-entry only) pronounces the final
> decision — the cited-author rights check inside the tool is the whole
> authorization. The tool itself then runs
> `DoctorBoardService.commit_verdict_quiet` (card repaints + forced two-step
> topic retitle 🟢/🔴/🤒🧪 + `VERDICT_COMMITTED` with `text=""`); NO verdict
> record message is posted — the brain's one-line human close («Записал: …»)
> is the only text the room sees, and a re-pronouncement records afresh and
> replaces. Press-gate / confirm rows below are HISTORY until this file's
> full rewrite.

Technical twin of the verdict flow: the doctor pronounces IN WORDS in the girl's topic — the silent-observer brain classifies the batch, `record_response` enforces the kind-dependent invariants (policy B) and the cited author's rights, the `doctor_verdict` event carries motivation + evidence, and the manager card closes its blue line. Source of truth: `apps/doctor/` + `apps/potential/services/track_state/compute_doctor_{1st,2nd}.py`.
Cross-links: `system/apps/doctor/core.md`, `system/apps/doctor/observer.md` (the f7 proposal lifecycle), `system/apps/doctor/logging-events.md`, `system/libs/flows/topic-turns.md`, `system/apps/potential/track-b.md`, `system/apps/potential/events-catalog.md`.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| Topic-card anchor keyboard — since f7 ALWAYS the single 📋 toggle (no kind buttons; the kind is classified from words) | `apps/doctor/features/board/render.py::ensure_verdict_keyboard` |
| No-access toast on a ✅ press without rights | `libs/templates/topic_group.py::TopicGroupTemplates.no_access` (no new wording) |
| A text line in the topic → ENQUEUE on the conductor (ф5а) | `apps/doctor/features/dialog/handlers.py::on_doctor_dialog_text` |
| Voice / video-note → transcribed into a `[voice transcript]` line; captioned media → a file-carrying line; bare media ignored (f7) | `…::_handle_media` (see `system/apps/doctor/observer.md`) |
| The batched brain turn (one per burst) | `apps/doctor/features/dialog/runner.py::build_doctor_batch_runner` |
| ✅ on a proposal — resolve row → matrix gate → commit under the topic lock | `apps/doctor/features/dialog/handlers.py::on_doctor_confirm` |
| ◀ cancel — drafts deleted, dialog closed, fate `cancelled` | `…::on_doctor_cancel` |
| The posted normalized verdict (unpinned — fix-4 F2-59 §1) | `apps/doctor/services/board_service.py::commit_verdict_surface` |
| Caption tail (`· 🟢 Подходит` …) | `apps/doctor/features/board/render.py::verdict_tail` |
| Topic-title glyphs (`🟢🤒🧪` / `🔴`) | `…::verdict_glyphs` + `…::topic_title(glyphs=…)` |
| Manager card — the bare close of the blue line | `apps/potential/features/potential_pipeline/render/track_b_doctor_1st_line.py::build_doctor_1st_lines` |

## The LLM surface

`Surface.DOCTOR_OPERATOR` — registered from `apps/doctor/providers/operator.py::DoctorOperatorProvider` via `libs/llm/engine/normalizer_surface.py::build_doctor_operator_config`: `output_language="ru"`, `tools=""` (the MCP tools register via the side-effect imports in the provider: `mcp_tools` · `mcp_tools_decision` · `mcp_tools_observer` — `mcp_tools_donor` is deleted at fix-5 T14), `model=MODEL_OPUS`, `memory_namespace="doctor"` (ф5а D6: `RedisSessionStore(surface="doctor")` — the interrogation RESUMES across turns; STATE/HISTORY are still rebuilt only on the FIRST turn), `disallowed_tools=DENY_ALL_FS`, own `DoctorOperatorPool` (`libs/llm/engine/claude_pool.py`). Brain bundle: `ai/surfaces/doctor-operator/CLAUDE.md` + `.claude/rules/1-observer.md` + the shared fragments (messaging · conductor · dialog-output · refusal-tone; deliberately NO `uzbek-latin.md` — the one Uzbek field is code-guarded, see invariant 7). Brain dir: `Settings.doctor_operator_project_path` (`libs/core/config.py`, defaults in-repo).

**Session keying (ф5а §4.4).** The Claude session is keyed by the DIALOG, not the chat: `libs/llm/engine/claude_runner.py::run_once` takes a `SessionRoute(thread_id, session_tid)`; the engine passes `session_tid=deps.dialog_key` (= `case_id` here), so the pointer `claude:sid:doctor:{case_id}`, `_active` and `stop()` all key per case. Without it every topic of one group shared one session. The 12 h idle sweep clears that memory: `scheduled_jobs.py::_run_doctor_topic_sweep_once` → `stop_background(case_id)` + `clear_memory(case_id)` (`doctor_topic_swept_memory_cleared`). The lab 24 h sweep deliberately does NOT clear lab session memory — a re-opened lab topic resumes the SAME girl's context (benign; the 7 d Redis TTL bounds it).

**Batched prompt (ф5а §4.5).** `apps/doctor/services/dialog_service.py::compose_batch` renders the buffered lines; the first turn wraps them into the whole picture via `…::_first_turn_prompt(case, input_block)`:
`PLACE: {passport_name} · {program RU}` · `HISTORY:` (DOCTOR scope, `apps/potential/adapters/doctor_history.py::AdvisorCaseHistoryReader`) · `STATE:` (`apps/doctor/services/verdict_context.py::build_verdict_state`) · `INPUT:` + one line per buffered message. Later turns send `INPUT:` + the block only. A discarded draft prepends `REBUILD_LINE` (`libs/flows/topic_turns.py`) so the brain answers afresh.

Every INPUT line is speaker-attributed — `apps/doctor/services/speakers.py::speaker_prefix` → `[HH:MM #id] Name (role): text`; the time is the line's own enqueue stamp (`TopicLine.ts`, Tashkent), the `#id` is the Telegram message id (the citation anchor for B1), a reply rides inline as ` (reply to: «…»)`. The role is the `SpeakerRole` enum (`apps/doctor/models/enums.py` — English values, brain-facing prompt data a human never sees): `doctor` · `chief_doctor` · `nurse` · `manager` · `owner` (the OWNER resolves to his own role via `ManagerRole.OWNER`, never a generic `manager`), resolved from the registry by `…::resolve_speaker`. The vocabulary is pinned brain↔enum by `tests/apps/doctor/test_brain_contract.py`.

## The conductor (ф5а)

Handlers are enqueue-only (§4.18-A6): `on_doctor_dialog_text` resolves the case, retires live keyboards (A4 — new input kills a stale ✅ via `_retire_live_keyboards`), and `submit`s a `TopicLine` to the APP-scope `TopicTurnConductor` (`libs/flows/topic_turns.py` — full contract in `system/libs/flows/topic-turns.md`). The widened `StateFilter(None, BrainDialogSG)` means a line arriving during `normalizing` queues instead of silently falling to the media catch-all. A reply to the bot or its @username/name token (`_is_direct_address`) flushes the batch immediately (`urgent=True`).

The runner (`build_doctor_batch_runner`) opens ONE request scope per batch, re-resolves the case (gone → `topic_batch_dropped_no_case`, batch dropped), resolves each line's speaker, accumulates `speaker_map` (message_id → sender, newest 500) + `dialog_msg_ids` + `initiator_id` (the FIRST writer — the capture identity for the whole topic-shared dialog) in the topic-shared FSM (CHAT_TOPIC key `(chat, chat, thread)` — D1, `main.py::create_dp`), and AWAITS `libs/flows/brain_dialog.py::run_topic_turn`. Rebuild-before-send: `pending_input` = `_newer_lines_pending` (queue size > the CURRENT batch size — the batch's own uncommitted lines still sit in the queue under peek-then-commit); a `REBUILD` outcome discards the draft and the conductor re-runs on the grown batch, capped at `MAX_REBUILD_STREAK` (then `force_post`).

**Press = commit-what-is-on-screen (f7 locked rule 5).** The ф6 T15 stale-✅ machinery (the lock/queue pre-check, the synthetic press re-queue, the runner drop-guard and the two hint toasts) is REMOVED: the press resolves the pending `observer_proposals` row, decision kinds pass the rights matrix, and the press body runs under the topic lock via `conductor.run_exclusive` — a racing line waits, the observer supersedes later. A missing/fated row strips the keyboard (`observer_confirm_stale_row`).

## State + events

`doctor_case_events` (doctor side, append-only — `apps/doctor/models/enums.py::DoctorCaseEventType`):
- `kind_chosen` — written until f7 (the kind buttons died with the observer rewrite); the enum member + the snapshot's `chosen_kind` field survive ONLY for persisted rows — no live writer (grep: the enum member and its "written until f7" comments are the only hits).
- `verdict_committed` — payload `{round_no, kind, text, tail, glyphs}`; written by `commit_verdict_surface` and read back by `DoctorCaseRepository.latest_verdict_committed` (the rebuild's truth).

`candidate_events` (the girl's history — `apps/potential/models/enums.py::EventType.DOCTOR_VERDICT`, written by `apps/potential/adapters/doctor_sink.py::EventCandidateDoctorSink.doctor_verdict`). Payload keys: `send_id` (always `None` — case/round are the keys) · `case_id` · `doctor_id` · `round_no` · `program` · `duty` (`surrogate_verdict`/`donor_verdict` — the fold discriminator) · `kind` (`approved`/`preliminary_approved`/`cure_first`/`rejected`) · `motivation` · `reason_code` · `evidence_file_ids` · `evidence_file_nos` · `plan[]` (`order`, `step` ∈ {`treatment`,`analyses`}, `text_ru`, `text_uz`, `drug`, `dose`, `duration`, `closing`) · `clinician_id` · `clinician_kind` (`doctor`/`nurse`/`chief_doctor`). `created_by` = the acting human's telegram id. Append-only: a second verdict on the same round is a legal supersede, and both rows stay.

Snapshot fields filled here (`apps/doctor/models/snapshot.py::CaseRound`): `chosen_kind: ChosenKind | None` (dormant since f7 — persisted rows only) and `verdict_message_id: int | None` (the posted verdict).

## Code invariants — `record_response` refuses (apps/doctor/mcp_tools.py)

The tool is surface-gated to `DOCTOR_OPERATOR`; it resolves `CandidateDoctorSink`, `DoctorCaseRepository`, `DoctorRegistry` and `DoctorRegistryRepository` from the APP parent container (an MCP tool never sees a request container — hence `DoctorRegistryRepository` is APP-scoped in `apps/doctor/providers/registry.py`).

1. **Substance — policy B (owner Q3, f7)** — `motivation` non-empty AND `evidence_file_nos` non-empty are required IFF `kind == rejected` (`_check_substance`); `approved`/`cure_first` record as voiced, empty both valid. Provided values are still validated (unknown file_no refusal unchanged); `reason_code` stays required on all kinds. `libs/doctor_link/__init__.py::DoctorVerdictRecord.__post_init__` mirrors the same conditioning.
2. **Structural kind** — one of the four literals (`_KINDS` is derived from `DoctorVerdictKind`, so the tool schema widens with the enum); never re-parsed from text.
3. **Rights of the CITED author, by id (B1, ф5а)** — the schema REQUIRES `authorized_by_message_id` (the `#id` of the INPUT line where the rights holder pronounced the decision). The tool resolves the author through `ToolContext.speakers` (CODE-supplied from the dialog's `speaker_map` — never the model's word; a bool id, an unknown id or a missing map is refused with the citation directive), then `_rights(…, telegram_id=author_id)` → `apps/doctor/services/verdict_rights.py::resolve_verdict_actor` — the `kind=verdict` slice of the VOICED matrix (`apps/doctor/services/decision_rights.py::resolve_voiced_actor` — f8a renamed it from `resolve_decision_actor` to name the voice/press split explicitly; `repeat_flag` is deleted): in group 1 the duty `doctor` and the `chief_doctor` hold the verdict right, the nurse never does (her right is `repeat_entry` only); in group 2 (the `donor_verdict` duty) only the duty doctor; anyone else → refusal. This gates whose WORDS carry the verdict — the confirming FINGER is the separate `resolve_press_actor` gate (D5 below). The verdict's `clinician_id/kind` is the CITED author; the event row's `created_by` is the PRESSER.
4. **Cure-first needs a closing step** — `kind=cure_first` is refused unless ≥1 plan step has `closing=true`.
4b. **Preliminary needs an analyses step** (fix-4 F2-67/F2-68 §7) — `kind=preliminary_approved` is refused unless ≥1 plan step has `step=analyses`: the state EXISTS only while something is still owed, and with an empty plan it is indistinguishable from a bare approved. `DoctorVerdictRecord.__post_init__` mirrors it.
5. **Supersede is allowed** — same rights check, append-only (latest-wins in the fold).
6. **Numbers, not ids** — `evidence_file_nos` are resolved to `file_ids` through the snapshot's `file_refs`; an unknown number is refused with the valid range.
7. **Uzbek is Latin** — every `plan[].text_uz` passes `libs/core/uzbek_latin.py::guard_uzbek_latin` at this seam (`_latinize_plan`).
8. **Confirm gate** — the tool runs only on the ✅ turn (`ToolContext.confirmed`, set in `on_doctor_confirm` and nowhere else).

Each refusal is a brain-facing directive naming the missing thing (never a user popup) and logs `doctor_tool_record_response_refused`.

**The D5 double lock (owner 2026-07-14; f8a shape).** The finger-half lives in the handler (`apps/doctor/features/dialog/handlers.py::_press_gate` → `_run_doctor_confirm`): the press first resolves the row by the PRESSED message's OWN id (`pending_by_msg_id` — side-by-side pending kinds are legal; a superseded press with a newer pending row → outdated toast + strip, `observer_outdated_press`; nothing pending → silent stale strip, `observer_confirm_stale_row`), then gates the PRESSER by the row's `designated_presser` (a decision falls back to `DoctorDialogService.designated_presser_for` = the case duty doctor, resolved via `resolve_press_actor` — the FINGER gate, the group duty doctor ONLY, both groups). A wrong CLINIC member (nurse/chief, `is_clinic_member`) gets the NAMED «Подтвердить может: {name}» toast (`observer_press_owner_refused`); anyone else the no-access toast (`observer_confirm_refused_no_rights`); either way a `wrong_role_presses` increment, nothing runs, the keyboard survives. The words-half (whose voice may carry the verdict) is invariant 3 above — the two gates are distinct. The model turn then runs OFF-handler via `conductor.run_exclusive` (the webhook never holds the per-topic isolation lock across a model turn); an in-flight turn finishes first, then the press body executes; on success the fate row closes `confirmed`/`edited_confirmed` (see `system/apps/doctor/observer.md`).

## Commit chain (§4.8) — `board_service.py::commit_verdict_surface`

The candidate event is the commit point; everything below is surface, and the order is fixed (`commit_verdict_surface` takes the pressed `record_msg_id` + the `draft_ids`):
1. POST the verdict record FRESH into the topic (`doctor_verdict_record_posted`) — owner revision 2026-07-18: the pressed confirm left the group AT the press (delete-at-press), so edit-in-place is retired; the record is always a new message;
2. ~~pin the record~~ — **RETIRED at fix-4 (F2-59 §1): the verdict is NEVER pinned.** The owner's rule: only the girl's CARD stays pinned in her topic; verdicts are ordinary dialogue messages. All three pin sites (`commit_verdict_surface`, `_repost_round_verdict`, `_heal_verdict`), their degrade wrappers and the `doctor_verdict_pin_failed` log are deleted, and the verdict id no longer joins `pinned_message_ids` (that list is the PIN ledger). The girl's card anchor pin is untouched;
2b. f8b row 20 — post the evidence album right after the record (fix-4 removed the pin that used to sit between): `commit_verdict_surface` takes `evidence: Sequence[tuple[str, str]]` (resolved from the confirm's `evidence_file_nos` by `dialog/runner.py::resolve_evidence_pairs` → `dialog_service.evidence_pairs`) and calls `post_file_albums` inside the `_DEGRADE_ERRORS` catch (`doctor_verdict_album_failed`, ERROR — the record is already posted, so the album degrades loud). The record's album ids are NOT tracked (a verdict record is permanent — C7);
3. delete the earlier interrogation drafts (`delete_messages_chunked`, EXCLUDING the record);
4. repaint the topic + board captions and re-title the topic with `verdict_glyphs(...)` (`_repaint_decided`). Since fix-4 (F2-60) the caption is recomposed WHOLE from the current state — header + status line + checklist — and the status is PASSED in (`doctor_status_line(kind, has_treatment=…)`), because the `verdict_committed` event is written only at step 6 and a lookup here would paint the PREVIOUS verdict. A twin copy that fails to edit is paged `doctor_card_copy_lost` and RE-POSTED (F2-62, `core.md`). The WHOLE step is wrapped in the `_DEGRADE_ERRORS` catch (`doctor_verdict_repaint_failed`, ERROR), and the re-title inside it logs `doctor_topic_retitle_failed` (ERROR). Post-work fix `9520cf8c`: the caption edits go through `card_ops._EDIT_ERRORS`, which deliberately does NOT swallow transients (that narrowness is the fire-and-forget contract, `error-handling.md` §5) — so a network blip used to propagate out and skip steps 5-6 entirely, leaving a verdict that was posted and pinned yet invisible to `has_verdict_committed` and to every rebuild, forever;
5. snapshot: `verdict_message_id` recorded (fix-4: no pin id — see step 2);
6. append the `verdict_committed` case event.

Steps 2-4 degrade; steps 5-6 propagate on failure (losing them would blind the heal). `_heal_verdict` carries the same wrapper — there the verdict is ALREADY re-posted, so losing `verdict_message_id` would make the next rebuild re-post it again, stacking a duplicate on every sweep. The ✅ seatbelt is `ToolSignals.verdict_committed` (`libs/llm/mcp/registry.py`) — set by the tool strictly AFTER the sink insert returned; the brain's words are never the truth.

**Passive heal (G10).** A crash between the event and the post leaves a decided case with no verdict in the topic. `ensure_topic` → `_heal_verdict` re-posts it (unpinned, fix-4) from the latest `verdict_committed` case event when the round's `verdict_message_id` is null, and the anchor keyboard comes from `ensure_verdict_keyboard(committed=…)` so a swept topic never resurrects the kind buttons.

## Manager side (the fold)

`compute_doctor_1st` / `compute_doctor_2nd` gain a `DOCTOR_VERDICT` branch (filtering on `payload.duty`): `rejected` → `CLOSED_NEGATIVE`, every non-reject kind (`approved`/`preliminary_approved`/`cure_first`) → `CLOSED_SUCCESS`; `closed_at` = the event's Tashkent date; `verdict` = the event kind verbatim; `awaiting_conclusion` returns to `False`, which releases the close seatbelt (`apps/potential/services/track_state/pending_verdict.py::pending_doctor_verdict`). Latest-wins: a supersede simply folds later. An unknown kind is ignored with `doctor_{1st,2nd}_unknown_verdict_ignored` (**ERROR** since `9520cf8c` — it means the girl's blue wait never closes, so the manager is left with a stuck card and WARNING never reaches the error topic).

The line renders BARE in ф5 — `🟢 🥼 {дата}` / `🔴 🥼 {дата}` with an empty expandable (plan hints + reject reasons are ф6). The legacy hide-rule keys on the legacy `treatment_needed` value only, so a conveyor `cure_first` close never hides the line.

Readers swept (K-1): `apps/potential/services/advisor_context.py` (`_DOCTOR_EVENTS` + a renderer line) and `apps/potential/services/report/detailed_rows.py::_on_doctor_verdict` (closes the 🥼 block 🟢/🔴). `report/summary_tables.py` is deliberately unchanged — the funnel counts stage-reach at dispatch (pinned by `tests/apps/potential/services/report/test_detailed_rows_doctor_verdict.py::test_funnel_unchanged_by_the_verdict`).

## Engine additions

- `libs/flows/brain_dialog.py::split_silent_line` + `SILENT_PREFIX = "[[SILENT:"` — the fifth marker of the whole-line family. A reply that is ONLY the marker posts nothing, logs `brain_dialog_silent_pass` (INFO, with the reason) and reopens input; a marker mixed with a body drops the line, logs `brain_dialog_silent_line_ignored` (WARNING) and delivers the body.
- `…::run_topic_turn` (ф5а) — the AWAITED group seam the batch runners drive: same body as the DM turn but it never touches the busy states (a group never content-blocks humans; state stays `in_dialog`), never fire-and-forgets (the conductor's worker IS the supervision), and returns a `TurnOutcome` (`POSTED`/`SILENT`/`REBUILD`/`DROPPED`; an error banner is POSTED — commit, no paid retry loop). The rebuild check runs after the silent resolution and BEFORE any confirm-stash write, so a discarded draft leaves `confirm_*` untouched. The DM producer path (`feed_input`/`_turn_task`) is behaviour-identical.
- `…::scrub_marker_fragments` (ф5а, closes the ф5 split-marker leak) — after the five well-formed whole-line splits, any surviving `[[SILENT:`/`[[TOAST:`/`[[FACTS:`/`[[PHOTO:` fragment (a second whole marker, or an unterminated one spilling onto following lines) is dropped with `brain_dialog_marker_scrubbed` (WARNING) — a raw `[[…` can no longer reach a person on ANY surface (hypothesis-pinned in `tests/libs/flows/test_brain_dialog_silent.py`).

## Known residuals

- **The flow has still never run against a real Telegram group or doctor** — live acceptance stays owed, including the f7 10-probe observer suite (`others/acceptance/conveyor-2/observer/`) and the earlier ф5/ф5а probes.
- **No General (girl-less) dialog** — text in the General thread returns early (C26 status quo; ф8/ф9).
- **Bare (caption-less) media** in a doctor topic stays log-and-ignore (`doctor_dialog_media_ignored`, INFO) until f8; voice/video-note transcription and captioned media ARE routed since f7 (`_handle_media`, spec: `system/apps/doctor/observer.md`).
- **The nurse's verdict right never activates by design** — the f7 matrix gives her `repeat_entry` only (recorded via `record_decision`); `repeat_flag` is deleted.
- **Duplicate `evidence_file_nos`** (`[3, 3]`) are tolerated — the verdict cites one file twice. Judged harmless: file IDENTITY is protected by the snapshot's `file_no` uniqueness validator.
- **G10 residual stands by design** — a crash between the candidate event and the pin is healed by the next rebuild (`_heal_verdict`).
- **`run_once` placeholder posts bypass `GroupSender` pacing** on group turns — pre-existing, net-improved by batching (one placeholder per BATCH, not per line); recorded, not fixed.

Closed by ф5а (were ф5 residuals): the `USER_IN_TOPIC` split-dialog keying (→ global `CHAT_TOPIC`, drift-locked in `tests/apps/call_bot/test_main.py`), the split `[[SILENT:]]` leak (→ `scrub_marker_fragments`), the two-group mis-route (→ `doctor_cases.group_db_id`, migration `db/migrations/doctor/002_case_group_and_thread_index.sql`, case-scoped readers `DoctorRegistry.config_for_db_id`/`duty_for`) and the missing `topic_thread_id` indexes (doctor 002 + `db/migrations/lab/008_thread_index.sql`).


## Composed-summary belt (fix-1 F2-59)

`record_response` accepts `composed_ru` + `composed_uz` — the doctor's LIVE 1–2
sentence human summary for the manager's card, composed fresh each turn.

- REQUIRED for a BARE approved verdict (`kind=approved` AND an empty `plan` —
  that card would otherwise carry nothing human) and ALWAYS for
  `kind=preliminary_approved` (fix-4 clarify #4: case-2's accordion opens with a
  «▎Предварительно подходит.» paragraph no plan step derives). Enforced in
  `apps/doctor/mcp_tools.py::_composed_summary`; a miss returns the refusal
  «refused: a bare approved verdict needs your live summary …», which IS the one
  free in-turn retry — NO event is written.
- `composed_uz` passes `guard_uzbek_latin(field="composed_uz")`.
- Stored on `libs/doctor_link.DoctorVerdictRecord` (both fields optional,
  default `None`) and threaded by `apps/potential/adapters/doctor_sink.py` into
  the `doctor_verdict` payload as additive keys `composed_ru`/`composed_uz`.
- **RENDERED since fix-4 (F2-59 §2/§3).** `Doctor1stState`/`Doctor2ndState` carry
  `composed_ru`/`composed_uz` (empty-string default), both folds read them off
  the payload, and both line builders open the accordion with the summary
  through `render/track_line.py::compose_accordion_body(label, summary, hints)` —
  the BOLD outcome label, blank line, summary, blank line, plan hints (the label
  arrived at fix-5 T16, below). A legacy verdict has neither and renders
  byte-identically to before; the REJECT branch is untouched (F2-59 §2 keeps its
  accordion the doctor's reason «как сейчас»).
- The CODE emergency fallback strings (for a Claude outage) are still absent —
  `grep` for a doctor fallback constant is empty.
- The brain text that TEACHES these args landed at **fix-6 T1** (§TEXTS-T1's
  `record_response` bullet); `tests/apps/doctor/test_brain_contract.py::
  _BRAIN_PENDING_ARGS` is now EMPTY and every schema argument is pinned.

## The verdict accordion opens with a BOLD label (fix-5 F2-59 T16)

Owner 2026-07-27 («записывай»): the doctor-verdict accordion OPENS with a bold
line naming the outcome in full, so the manager reads the verdict before the
prose. The six labels are a closed enum
(`apps/potential/features/potential_pipeline/templates/analysis_templates.py::VerdictLabel`)
rendered by `verdict_label_line`, and `verdict_label_for(verdict, has_treatment=…,
has_retake=…)` picks one from the verdict kind plus what the plan still owes:

| Label | RU | When |
|---|---|---|
| `APPROVED` | «Подходит» | approved, nothing owed |
| `APPROVED_TREATMENT` | «Подходит и лечение» | approved + a treatment step remains |
| `APPROVED_RETAKE` | «Подходит и досдача» | approved + an analyses step remains |
| `PRELIMINARY` | «Предварительно подходит» | `preliminary_approved` |
| `CURE_FIRST` | «Сначала лечение» | `cure_first` |
| `REJECTED` | «Не подходит» | `rejected` |

Both doctor-line builders compose it through the ONE helper
`render/track_line.py::verdict_opener(state, plan, stage)` (the stage is the only
difference), and the card and the list are identical because they share one
builder since T9. `test_the_label_set_is_exhaustive` uses `assert_never` over the
enum, so a NEW outcome cannot be forgotten here.

Ruling 2 of the same message — 🤒 treatment ABOVE 🧪 analyses in the plan hint —
is already how the code renders and SUPERSEDES F2-68 case-2's «анализы выше
лечения»; it is drift-locked by `test_treatment_paragraph_precedes_analyses` so a
future reader cannot «fix» it back.

## Files

`apps/doctor/mcp_tools.py` · `apps/doctor/mcp_tools_{decision,observer}.py` · `apps/doctor/services/{verdict_rights,decision_rights,verdict_context,speakers,dialog_service,board_service,relay_executor}.py` · `apps/doctor/features/board/{callbacks,templates,render,handlers}.py` · `apps/doctor/features/dialog/{__init__,handlers,runner}.py` · `apps/doctor/providers/operator.py` · `apps/doctor/repositories/{case_repo,registry_repo}.py` · `apps/doctor/models/{enums,snapshot}.py` · `apps/doctor/config.py` · `db/migrations/doctor/002_case_group_and_thread_index.sql` · `db/migrations/lab/008_thread_index.sql` · `apps/potential/adapters/{doctor_sink,doctor_history}.py` · `apps/potential/providers/{doctor_sink,doctor_history}.py` · `apps/potential/services/track_state/compute_doctor_{1st,2nd}.py` · `apps/potential/services/advisor_context.py` · `apps/potential/services/report/detailed_rows.py` · `libs/doctor_link/__init__.py` · `libs/flows/{brain_dialog,topic_turns}.py` · `libs/providers/topic_turns.py` · `libs/llm/mcp/registry.py` · `libs/llm/engine/{claude_pool,claude_runner,redis_session_store,normalizer_surface}.py` · `libs/providers/claude_pools.py` · `scheduled_jobs.py` · `ai/surfaces/doctor-operator/`.
