# System — pre-entry doctor questions (conveyor-2-questions, f9)
Technical twin of the manager's doctor-bound question BEFORE any lab workup: the first question births the girl's doctor case + topic (❓), the doctor answers in words, the observer raises a `pre_entry` decision proposal, the duty doctor presses ✅, and the ruling lands as a candidate event that feeds her card gates. Source of truth: `apps/potential/mcp_producer_tools.py` + `apps/doctor/adapters/doctor_link.py` + `apps/doctor/services/board_service.py` + `apps/potential/services/track_state/question_state.py`.
Cross-links: `system/apps/doctor/observer.md` (the proposal + press machinery), `system/apps/doctor/core.md` (case/topic/sweep), `system/apps/doctor/verdict.md`, `system/apps/potential/events-catalog.md`, `system/apps/potential/producer-dialog.md`, `system/apps/potential/main-card.md`, `system/apps/potential/list.md`.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| Scene 1 — the girl's doctor topic BORN from a question: title `❓ …` | `apps/doctor/services/board_service.py::DoctorBoardService.open_question_surface` → `topic_title(glyphs="❓")` |
| Scene 1 — the pinned first-stage card (passport photo when one exists, plain text otherwise), NO buttons | `apps/doctor/services/board_service.py::DoctorBoardService._post_question_card` |
| Scene 1 — the board card, posted EXACTLY once at birth, keyboard = only 📂 jump | `board_service.py::open_question_surface` + `apps/doctor/features/board/render.py::question_board_keyboard` |
| The question itself — a plain UNPINNED named message `{sender}:\n{text}` | `apps/doctor/adapters/doctor_link.py::BoardDoctorDispatcher._deliver_named` |
| Scene 2 — a follow-up question into her live topic (board + title untouched) | `doctor_link.py::BoardDoctorDispatcher.ask_question` (header-exists branch) |
| Ruling repaint ❓→🟢 / 🔴 on both cards + the topic title | `board_service.py::DoctorBoardService.repaint_question_stage` |
| Cancel repaint ❓→🚫 (glyph only, no text tail) | `doctor_link.py::BoardDoctorDispatcher.cancel_question` → `repaint_question_stage` |
| Dispatch re-title ❓/🟢→🔵 when she enters real workup | `board_service.py::DoctorBoardService.open_case_surface` (`edit_forum_topic` step) |
| The manager's card question line `{circle} {performer icon} {date} {вопрос врачу \| вопрос лаборатории} [N дн.]` + Q/A expandable | `apps/potential/features/potential_pipeline/render/question_line.py::build_question_line` |
| The SAME line on the LIST row — as a ladder winner, never beside one (fix-5 T11) | `apps/potential/features/potential_pipeline/render/track_b_stage_view.py::build_b_winner_line` |
| A closed ruling as the 💤 idle winner | `apps/potential/features/potential_pipeline/render/idle_line.py::build_idle_line` |
| The answer in the manager's card inbox (💬 badge) | `apps/potential/adapters/doctor_sink.py::EventCandidateDoctorSink._write_question_answer` |
| Full-stop card — the WHOLE grid, blocked actions red (fix-5 F2-65 T2) | `apps/potential/features/potential_pipeline/render/main_card.py::_build_stop_grid` |
| Stop popup RU «🔴 Врач отказал до анализов — девушку можно только в архив» / UZ «🔴 Shifokor tahlillargacha rad etdi — qizni faqat arxivga» | `apps/potential/features/potential_pipeline/templates/main_card.py::MainCardTemplates.popup_pre_entry_stop` |
| DIF popup RU «🔴 Врач отказал в программе сурмама — ДИФ закрыт» / UZ «🔴 Shifokor surmama dasturini rad etdi — DIF yopiq» | `templates/main_card.py::MainCardTemplates.popup_dif_surrogate_pre_entry` |

## Tools

| Tool | Surface | File · symbol |
|---|---|---|
| `ask_doctor` | `MANAGER_ANALYSES` (producer) | `apps/potential/mcp_producer_tools.py::_run_ask_doctor` |
| `cancel_doctor_question` | `MANAGER_ANALYSES` (producer) | `apps/potential/mcp_producer_tools.py::_run_cancel_doctor_question` |
| `record_decision(kind="pre_entry")` | `DOCTOR_OPERATOR` (observer) | `apps/doctor/mcp_tools_decision.py::_commit_pre_entry` |
| `ask_lab` — the LAB's mirror of `ask_doctor` (fix-5 T12) | `MANAGER_ANALYSES` (producer) | `apps/potential/mcp_producer_tools.py::_run_ask_lab` |

`ask_doctor` args: `text_ru`, `text_uz`, `program`, `kind` (`pre_entry` · `repeat_entry` · `other`), plus `repeat_source` / `repeat_birth` / `repeat_cesarean` — all three REQUIRED when `kind="repeat_entry"` (`mcp_producer_tools.py::_repeat_facts`). The girl and any captured file are CODE-supplied from `ToolContext`, never model args.

## State + events

| Event | Payload keys | Writer |
|---|---|---|
| `DOCTOR_MESSAGE` (direction=`manager`) with an additive `question` key | `question: {kind, program, repeat: {source, birth, cesarean} \| null}` beside the shipped relay keys | `mcp_producer_tools.py::_run_ask_doctor` |
| `PRE_ENTRY_DECISION` | `question_event_id, case_id, program, answer, when_date, condition, motivation, note, clinician_id, clinician_kind, dialog_id, full_ru, full_uz` | `apps/potential/adapters/doctor_sink.py::EventCandidateDoctorSink.pre_entry_decision` |
| `DOCTOR_QUESTION_CANCELLED` | `question_event_id, full_ru, full_uz, dialog_id` | `mcp_producer_tools.py::_run_cancel_doctor_question` |
| `REPEAT_ENTRY_DECISION` (f7) gains | `question_event_id, full_ru, full_uz` | `doctor_sink.py::EventCandidateDoctorSink.repeat_entry_decision` |

Doctor-side snapshot fields (additive, read-both — `apps/doctor/models/snapshot.py`): `question_board_mid`, `question_card_mid`, `question_glyph`. `CaseHeader.passport_file_id` is `str | None` — a question-born case may hold no passport. `doctor_cases.pending_question` (column + partial index shipped in ф4, `db/migrations/doctor/001_init.sql:11,20`) gets its first writer here: `apps/doctor/repositories/case_repo.py::DoctorCaseRepository.set_pending_question`.

Title glyph lifecycle: `❓` open → `🟢` allowed / `🔴` denied / `🚫` withdrawn before an answer → `🔵` on entering real workup (then the standard verdict glyphs).

## The ONE fold

`apps/potential/services/track_state/question_state.py::compute_question_state` is the ONLY question-state source. An anchor is a `DOCTOR_MESSAGE` **or** `LAB_MESSAGE` (direction=manager) carrying a `question` key; it stays `OPEN` until a later event names its id in `question_event_id`. `PRE_ENTRY_DECISION` / `REPEAT_ENTRY_DECISION` close it (`answer == "no"` → `DENIED`, else `ALLOWED`); `DOCTOR_QUESTION_CANCELLED` returns it to `NONE`; a lab reply carrying `reply_to_event_id` closes a lab question as `ALLOWED` (the lab has no allow/deny to record). Latest ruling wins.

### One anchor per PERFORMER (fix-5 T10)

The anchor used to be ONE per girl, so a scout ask to the donor doctor while
doctor-1 was reviewing erased the older question. It is now one per
`QuestionPerformer` — `DOCTOR_1ST` · `DOCTOR_2ND` (donor-family asks) · `LAB` —
exposed as `QuestionState.by_performer` / `.for_performer(p)`. The object still
carries every field the pre-fix-5 consumers read (the LATEST ask overall), so
nothing broke in the step that introduced the map.

### The two histories (owner 2026-07-27)

«вопрос во время действия держит его открытым; вопрос после закрытия — новое
действие, которое перезаписывает» — `QuestionHistory`:

- `DURING_OPEN_ACTION` (История А) — asked while the performer's action was open.
  The question RIDES that line's accordion and adds no line of its own
  (`host_active=True`). When the verdict lands with the answer still owed,
  `host_active` flips to False and the question OWNS the line, so the manager
  sees what is still missing.
- `AFTER_CLOSE` (История Б) — asked after the action closed: a NEW action that
  rewrites the line whole.

Whether the performer's action is open is read from the fold that OWNS it: the
doctor pairing (`SENT_TO_DOCTOR` opens, `DOCTOR_VERDICT` closes) inline, and the
LAB's through `compute_analyses` — its lifecycle (no-show, cancel, submit,
retake) is far too rich to mirror by hand, and a second «is the lab busy»
derivation is exactly the drift this section forbids.

The two closure flags — `surrogate_denied_pre_entry`, `donor_denied_pre_entry` — are CHRONOLOGICAL per program family (surrogate ∈ {surrogate, surrogate_donor}, donor ∈ {donor, surrogate_donor}) and independent of the current question: a pre-entry deny sets its family, a later allow clears it, and a REAL `DOCTOR_VERDICT` for that duty supersedes it.

Every consequence consumer reads this fold — a second derivation is a defect. Threaded as `FoldedStates.question` → `PotentialCardData.question` / `CandidateRow.question` (`services/track_state/fold.py`).

## Flows

**Ask (`_run_ask_doctor`).** `_not_confirmed` → `_no_contact` → arg parse (`_parse_ask_args`) → fetch card → belt 1: one open question per DOCTOR (`QUESTION_ALREADY_OPEN`; a lab question does not block it) → belt 2: `_program_gate` (age gates + the pre-entry closures) → resolve the manager pseudonym + the CODE-supplied file → read the package (`DoctorDispatchService.question_package`, below) → `DoctorDispatcher.ask_question(QuestionAsk)` → signals → the question event.

**The ask PACKAGE (fix-5 F2-68 case-1 T13).** When she HAS submitted analyses by
ask time, ANY doctor-bound question about her — a scout «можно ей …?» included,
transition decided or not — carries them ALL beside the pinned card + passport,
plus the prior doctor's conclusion VERBATIM. `QuestionAsk.send_id` names the
cycle whose collected set rides along and `QuestionAsk.supplement` carries the
conclusion; both empty → the original card+passport shape, byte-identical.
`apps/potential/services/doctor_dispatch.py::DoctorDispatchService.question_package`
is the ONE reader of «what a question carries» (the newest cycle whose lab set
actually reached the clinic + the latest doctor-1 conclusion through the shipped
`_build_supplement`) — case-3's forward reads the same two pieces, so a scout ask
and a decided transition cannot show the doctor different things. The adapter
posts `compose_delivery(cs, supplement=…)` into the question's own topic BEFORE
the question message: evidence first, then what is asked of it. `DoctorNotConfiguredError` is NOT caught — a mis-seeded registry is a bug that rides the `mcp_tool_crashed` choke point.

**Birth (`ask_question`).** Duty is ALWAYS `surrogate_verdict` (`doctor_link.py::_QUESTION_DUTY`) — routing is not an argument; the asked program only picks the topic icon. No surface header → scene 1 (`open_question_surface`); header present → scene 2 on the live topic, and a swept topic self-heals through `ensure_topic`. Both scenes end with `set_pending_question(case.id, value=True)`.

**Round-less case.** A question-born case has `rounds == []`. `apps/doctor/services/dialog_service.py::_first_turn_prompt` branches on that and never calls `collected_set` (the old `send_id=0` crash is structurally unreachable); `apps/doctor/services/expected_line.py::build_expected_line(open_question=True)` returns `ОЖИДАЕТСЯ: решение врача по открытому вопросу`; `board_service.py::_rebuild_rounds` re-posts + re-pins the first-stage card so a healed topic is never bodyless.

**Ruling cascade (on ✅, under the topic lock).** 1) `sink.pre_entry_decision` writes the ruling event; 2) it code-resolves the open question (`_open_question_event_id`) and delivers the answer into the manager's inbox through the shipped `doctor_message` seam — the `[m…]` anchor closes and the 💬 badge lights with zero new inbox code, and the `(event_type, group_key)` dedup makes a press retry idempotent (`group_key` = the proposal row id, carried by `ToolContext.proposal_id`); 3) `board_service.py::commit_question_ruling_surface` repaints ❓→🟢/🔴; 4) it clears `pending_question` + touches, so the 12h sweep clock counts from the ANSWER. Wired at `apps/doctor/features/dialog/handlers.py::_commit_question_ruling`.

Error split, deliberate: the event writes PROPAGATE (they are the record), the surface repaints DEGRADE at `logger.error("question_ruling_repaint_failed")` (error topic), and the `pending_question` clear PROPAGATES — losing it would hold the topic forever.

**Cancel.** Only while unanswered. The event is written FIRST, then `DoctorDispatcher.cancel_question` delivers the reason as a named message and flips ❓→🚫 on a question-stage topic (a topic already in workup repaints nothing). A missing case logs `cancel_question_surface_failed` and the cancel still succeeds — the record is the truth.

## Gate feed (§4.7)

- **Donor deny** — an OR-input at the `compute_program_age_block(donor_rejected=…)` call site that reads events (`apps/potential/services/card_service.py`), so the 🥼🥼 button, its shipped popups and the send gate all follow through `donor_blocked_by == "doctor"`. (The second call site lived in `adapters/donor_try_sink.py`, deleted at fix-5 T14 with the donor-try node.)
- **Surrogate deny** — `GateCause` gains `"surrogate_pre_entry"`: DIF reddens, the 🧪 analyses stay ALIVE and the flight chain is deliberately NOT extended.
- **Both closed** — `GateCause` gains `"pre_entry_stop"`: a full stop with its own popup. A REAL d1 reject keeps `"rejected_stop"`; `apps/potential/features/potential_pipeline/handlers/card.py::_stop_cause` reads the STOP cause, because a program cause (surrogate_donor) masks it on `dif_cause`.
- **Tools** — `mcp_producer_tools.py::_program_gate` refuses the closed program with `SURROGATE_DENIED_PRE_ENTRY` / `DONOR_DENIED_PRE_ENTRY`.
- **Brain STATE** — `apps/potential/services/advisor_context.py::_question_block_lines` emits the donor-closed-pre-entry cause, the donor HINT (the manager decides — never auto-chained) and the open-question line.

## Invariants

- The girl MUST exist in потенциальные — there is no girl-less ask path.
- ONE open question per PERFORMER (fix-5 T12); a second ask to the SAME performer is refused in code before he is bothered, but an open doctor question never blocks a lab one (`ProducerMsg.QUESTION_ALREADY_OPEN` / `LAB_QUESTION_ALREADY_OPEN`).
- EXACTLY ONE action line per list row (fix-5 T11, owner «всегда без исключений одно действие в списке») — the question competes in the ladder instead of riding beside the winner. This REVOKES f9 clarify 11.
- An allow is PROVISIONAL and never demands a motivation; a deny must carry the doctor's reason.
- `_classify_reply` falls back to `VERDICT` on an unknown FACTS kind, so the enum member must exist before any brain rule names it — pinned by `tests/apps/doctor/test_facts_kind_vocabulary_drift.py`.
- The question first-stage card has NO keyboard by design (it is not a missed `ensure_verdict_keyboard` derivation).
- A closed door never REMOVES a button (fix-5 F2-65 T2): both the age door and the full-stop door keep the whole grid and paint their blocked set red. Detail: `system/apps/potential/card-modes.md`.

## Files

- `apps/potential/mcp_producer_tools.py` · `apps/potential/mcp_producer_messages.py`
- `apps/potential/services/track_state/question_state.py` · `services/track_state/fold.py`
- `apps/potential/services/program_age_block.py` · `services/advisor_context.py` · `services/card_service.py`
- `apps/potential/adapters/doctor_sink.py`
- `apps/potential/features/potential_pipeline/render/{question_line,main_card,list_view,idle_line,track_line}.py`
- `apps/potential/features/potential_pipeline/templates/{main_card,analysis_templates}.py`
- `apps/potential/features/potential_pipeline/handlers/card.py`
- `apps/doctor/adapters/doctor_link.py` · `apps/doctor/services/board_service.py` · `services/dialog_service.py` · `services/expected_line.py` · `services/decision_rights.py`
- `apps/doctor/mcp_tools_decision.py` · `apps/doctor/features/dialog/{handlers,runner}.py` · `apps/doctor/features/board/render.py`
- `apps/doctor/models/snapshot.py` · `apps/doctor/repositories/case_repo.py`
- `libs/doctor_link/__init__.py` (`QuestionAsk`, `PreEntryRuling`, the two port methods) · `libs/flows/observer_proposals.py` · `libs/llm/mcp/registry.py`
- Brains: `ai/surfaces/doctor-operator/.claude/rules/1-observer.md` + `CLAUDE.md`; `ai/surfaces/potential-normalizer/.claude/rules/{8-producer,9-responsibility-map}.md`
