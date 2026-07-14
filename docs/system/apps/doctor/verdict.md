# System — doctor verdict (conveyor-2-verdict, ф5)
Technical twin of the verdict flow: the doctor pronounces in the girl's topic — kind buttons, a brain-led interrogation to completeness, `record_response` with the code invariants, the `doctor_verdict` event carrying motivation + evidence, the pinned normalized verdict, and the manager card closing its blue 🥼 line. Source of truth: `apps/doctor/` + `apps/potential/services/track_state/compute_doctor_{1st,2nd}.py`.
Cross-links: `system/apps/doctor/core.md`, `system/apps/doctor/logging-events.md`, `system/apps/potential/track-b.md`, `system/apps/potential/events-catalog.md`.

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
| The doctor's text turn → the brain | `apps/doctor/features/dialog/handlers.py::on_doctor_dialog_text` |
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

`Surface.DOCTOR_OPERATOR` — registered from `apps/doctor/providers/operator.py::DoctorOperatorProvider` via `libs/llm/engine/normalizer_surface.py::build_doctor_operator_config`: `output_language="ru"`, `tools=""`, `model=MODEL_SONNET`, `memory_namespace=None` (memory-less — STATE/HISTORY are rebuilt per dialog), `disallowed_tools=DENY_ALL_FS`, own `DoctorOperatorPool` (`libs/llm/engine/claude_pool.py`). Brain bundle: `ai/surfaces/doctor-operator/CLAUDE.md` + `.claude/rules/1-verdict.md` + the shared fragments (messaging · conductor · dialog-output · refusal-tone; deliberately NO `uzbek-latin.md` — the one Uzbek field is code-guarded, see invariant 7). Brain dir: `Settings.doctor_operator_project_path` (`libs/core/config.py`, defaults in-repo).

Prompt blocks (`apps/doctor/features/dialog/handlers.py::_first_turn_prompt`), first turn only:
`PLACE: {passport_name} · {program RU}` · `HISTORY:` (DOCTOR scope, `apps/potential/adapters/doctor_history.py::AdvisorCaseHistoryReader`) · `STATE:` (`apps/doctor/services/verdict_context.py::build_verdict_state`) · `INPUT:`. Later turns send `INPUT:` only (+ `REPLY-TO:` on a swipe-reply).

Every INPUT line is speaker-attributed — `apps/doctor/services/speakers.py::speaker_prefix` → `[HH:MM] Имя (роль): текст`, the time from `now_tashkent()`, the role resolved from the registry by `…::resolve_speaker` (closed set: врач · главврач · медсестра · менеджер).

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
3. **Rights by actor id** — `apps/doctor/services/verdict_rights.py::resolve_verdict_actor`: the group's active duty holder → `doctor`; a `verdict_override` holder → `chief_doctor`; a nurse ONLY with the repeat flag (ф5 passes `repeat_flag=False` at both call sites — the tool and the tap handler — so she is always refused); anyone else → refusal.
4. **Cure-first needs a closing step** — `kind=cure_first` is refused unless ≥1 plan step has `closing=true`.
5. **Supersede is allowed** — same rights check, append-only (latest-wins in the fold).
6. **Numbers, not ids** — `evidence_file_nos` are resolved to `file_ids` through the snapshot's `file_refs`; an unknown number is refused with the valid range.
7. **Uzbek is Latin** — every `plan[].text_uz` passes `libs/core/uzbek_latin.py::guard_uzbek_latin` at this seam (`_latinize_plan`).
8. **Confirm gate** — the tool runs only on the ✅ turn (`ToolContext.confirmed`, set in `on_doctor_confirm` and nowhere else).

Each refusal is a brain-facing directive naming the missing thing (never a user popup) and logs `doctor_tool_record_response_refused`.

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

## Engine addition

`libs/flows/brain_dialog.py::split_silent_line` + `SILENT_PREFIX = "[[SILENT:"` — the fifth marker of the whole-line family. A reply that is ONLY the marker posts nothing, logs `brain_dialog_silent_pass` (INFO, with the reason) and reopens input; a marker mixed with a body drops the line, logs `brain_dialog_silent_line_ignored` (WARNING) and delivers the body.

## Known residuals

- **FSM keying is `USER_IN_TOPIC`** (`main.py`): two writers in one topic hold two dialog states over ONE Claude session (`dialog_key=case_id`), and only the FSM owner can press ✅ on the screen his own turn produced. Accepted for ф5 and documented at the top of `apps/doctor/features/dialog/handlers.py`; the per-topic re-key is ф5а.
- **No General (girl-less) dialog** — text in the General thread returns early (C26 status quo; ф8/ф9).
- **No media route** in a doctor topic — logged `doctor_dialog_media_ignored` (INFO) and left unanswered until ф7.
- **The nurse's verdict right never activates** — `repeat_flag=False` is a literal at both call sites until ф9 wires the repeat-entry machinery.
- **A `[[SILENT:]]` marker split across two lines leaks RAW to the human** — `_split_marker_line` matches a whole line only, so `[[SILENT:` on one line and `]]` on the next is stripped by nothing and logged by nothing; the raw directive is posted into the topic. Found by a hypothesis property at ф5's Post-work (`tests/libs/flows/test_brain_dialog_silent.py` documents it and filters it out of the property). The parser is shared by the lab + producer surfaces, so closing it is an engine-wide decision → carried to ф5а.
- **A doctor holding duties in TWO groups mis-routes** — `DoctorRegistry.duty_row_for_doctor` / `config_for_doctor` return his FIRST duty row and `DoctorCase` stores only `doctor_id`, never the group the case was routed under. The DB permits that shape (the one-primary unique index is per-duty, clinic-wide). Not reachable with today's one-group-per-doctor seed; the structural fix (route by the case's own group) belongs with ф5а's routing work.
- **Duplicate `evidence_file_nos`** (`[3, 3]`) are tolerated — the verdict cites one file twice. Judged harmless: file IDENTITY is protected by the snapshot's `file_no` uniqueness validator.

## Files

`apps/doctor/mcp_tools.py` · `apps/doctor/services/{verdict_rights,verdict_context,speakers,board_service}.py` · `apps/doctor/features/board/{callbacks,templates,render,handlers}.py` · `apps/doctor/features/dialog/{__init__,handlers,templates}.py` · `apps/doctor/providers/operator.py` · `apps/doctor/repositories/{case_repo,registry_repo}.py` · `apps/doctor/models/{enums,snapshot}.py` · `apps/potential/adapters/{doctor_sink,doctor_history}.py` · `apps/potential/providers/{doctor_sink,doctor_history}.py` · `apps/potential/services/track_state/compute_doctor_{1st,2nd}.py` · `apps/potential/services/advisor_context.py` · `apps/potential/services/report/detailed_rows.py` · `libs/doctor_link/__init__.py` · `libs/flows/brain_dialog.py` · `libs/llm/mcp/registry.py` · `libs/llm/engine/{claude_pool,normalizer_surface}.py` · `libs/providers/claude_pools.py` · `ai/surfaces/doctor-operator/`.
