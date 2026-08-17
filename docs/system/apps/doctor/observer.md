# System — observer proposals (conveyor-2-messaging, f7)

> **REWORKED 2026-08-17 — the no-button rework (owner's live order).** On the
> DOCTOR surface everything below about confirm screens, ✅ presses, press
> gates, proposal fates and relays is RETIRED: the brain now records a rights
> holder's pronounced decision through `record_response` / `record_decision`
> in the same batch turn (the cited-author rights check is the whole
> authorization), closes with a one-line human acknowledgement, and the
> doctor⇄manager correspondence no longer flows through the bot (the manager
> writes in the doctor group herself; `propose_relay` + `RelayExecutor` are
> deleted). The verdict surface commits quietly
> (`DoctorBoardService.commit_verdict_quiet`: card repaints + a forced
> two-step topic retitle + `VERDICT_COMMITTED` with `text=""` — no record
> message, nothing for a rebuild to resurrect). The LAB surface still uses
> the confirm machinery described here. This file awaits its full rewrite;
> until then read every doctor-side row below as HISTORY.

Technical twin of the silent-observer layer over BOTH group surfaces (doctor + lab): the brain stops leading dialogs and raises PROPOSALS — every raise persists a fate row in `call_bot.observer_proposals`, ✅ commits what is on screen, relays execute as pure code from the row payload, and the manager gets a per-girl inbox of doctor messages. Source of truth: `libs/flows/observer_proposals.py` + `apps/doctor/` + `apps/lab/features/dialog/` + `apps/potential/`.
Cross-links: `system/apps/doctor/questions.md` (f9 — the `pre_entry` kind), `system/apps/doctor/verdict.md` (the verdict commit chain), `system/apps/doctor/core.md`, `system/libs/flows/topic-turns.md`, `system/apps/potential/events-catalog.md`, `system/apps/potential/producer-dialog.md`, `system/apps/doctor/logging-events.md`.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| Clarify / question raise — plain body, NO keyboard (f8b row 22: observer questions are permanent correspondence, not tracked for cleanup) | `libs/flows/brain_dialog.py::_reply_keyboard` returns None under `BrainTurnDeps.observer_seam` (`_edit_cancel_keyboard` deleted) |
| Decision proposal — the ONE blue «Подтвердить» confirm (F2-53 §3: no ✏️, no ◀; the confirm's evidence files ride IN it) | `libs/flows/group_confirm.py::group_confirm_keyboard` + `post_group_confirm` (wired at `libs/flows/brain_dialog.py::_reply_keyboard`/`_turn_task_body`) + `[[FACTS:]]` stash |
| Relay proposal message in the doctor topic (preview body + attached files, single blue button) | `apps/doctor/mcp_tools_observer.py::propose_relay` → `libs/flows/group_confirm.py::post_group_confirm` |
| Confirmation STAYS in the group after ✅ (F2-53 §8: bot messages are never deleted — a passed ✅ only STRIPS the pressed keyboard; the fate row + journal event are the record) | `apps/doctor/features/dialog/handlers.py::_ack_and_strip_press` (raw `cb.bot.edit_message_reply_markup` — the capped handler holds no GroupSender) / `apps/lab/features/dialog/handlers.py::_run_lab_confirm` (via the injected `GroupSender`) |
| Wrong-finger press toast — a clinic member (nurse/chief) who is not the designated presser | `apps/doctor/features/dialog/handlers.py::_press_gate` + `ObserverTemplates.press_owner_toast(name)` — RU «Подтвердить может: {name}» / UZ «Tasdiqlashi mumkin: {name}» |
| Outdated-press toast + stripped keyboard — the pressed proposal is superseded, a newer one is pending | `…::_press_gate` + `ObserverTemplates.outdated_toast()` — RU «⬇️ Устарело — новое предложение ниже» / UZ «⬇️ Eskirdi — yangi taklif quyida» |
| Strip-at-press — F2-53 §8: a passed ✅ STRIPS the pressed keyboard (never deletes); the ✏️/◀ handlers RETIRED (only the CONFIRM press survives on the group routers) | `apps/doctor/features/dialog/handlers.py::_ack_and_strip_press` · `apps/lab/features/dialog/handlers.py::_run_lab_confirm`/`_run_general_relay` |
| Button lift/return around a re-judged turn (F2-53 §4) | `libs/flows/group_confirm.py::run_turn_with_confirm_lift` (both runners wrap `run_topic_turn` in it) → `lift_pending_confirm_keyboards` / `restore_pending_confirm_keyboards` |
| Anchored reply to one earlier message (`[[REPLY:#id]]`, F2-12) | `libs/flows/brain_markers.py::split_reply_line` + `libs/flows/group_confirm.py::reply_marker_params` |
| Relay to a girl with NO assigned manager — paged, not retried (the proposal's keyboard is already stripped, so recovery is a manual owner op) | `apps/doctor/services/relay_executor.py::_deliver_manager` (`observer_relay_no_manager` at ERROR) |
| Doctor→manager delivery — the correspondence THREAD, not a DM (fix-2 change 17b: the named DM was a pure duplicate once change 17 posts the thread on arrival; `_compose_dm` deleted with it). `_deliver_manager` only resolves the manager (a girl with none pages) — the `doctor_message` event lands and `ThreadNotifier` posts her thread | `apps/doctor/services/relay_executor.py::_deliver_manager` · `apps/potential/services/thread_notify.py::ThreadNotifier` (fired by `apps/potential/adapters/doctor_sink.py`) |
| Doctor→lab topic delivery (native reply to the p-anchor) | `…::_deliver_lab` → `libs/lab_link` `LabDispatcher.deliver(lab_id=…, reply_to_message_id=…)` |
| Manager-side correspondence surface — ONE thread message under her card with `[Ответить]` / `[Прочитано]` (fix-2: the inbox-item flow is deleted) | `apps/potential/features/potential_pipeline/render/thread_message.py::build_thread_view` + `handlers/track_b/thread.py::create_thread_router` |
| List-row 💬 unread badge (lab + doctor combined) | `apps/potential/features/potential_pipeline/render/list_view.py::_with_unseen_badge` |
| Voice / video-note / bare file in a doctor topic → transcript / `[file f{id}]` marker line | `apps/doctor/features/dialog/media.py::handle_media` → `transcribe_audio` (voice) / `FileCaptureService.capture_and_classify` + `file_marker_line` (bare file, f8b) |

## The fate table — `call_bot.observer_proposals` (migration `db/migrations/conduit/007_observer_proposals.sql`)

Namespace `conduit` (ops data of both surfaces — the `llm_usage`/`brain_dialogs` precedent). No FK on `contact_id` (analytics outlives the contact). No db enums — a new kind/fate is a new text value.

| Column | Meaning |
|---|---|
| `surface` | `doctor_1st` \| `doctor_2nd` \| `lab` |
| `kind` | `relay_out` \| `verdict` \| `repeat_entry` \| `program_switch` \| `clarify` (`ObserverProposalKind`) |
| `confidence` | `confident` \| `unsure` (`ProposalConfidence` — drove the confirm-button presence) |
| `summary` | human one-liner composed at raise time |
| `payload` | outgoing text(s), file_nos, recipient, decision facts (`[[FACTS:]]` json when present) |
| `trigger_span` | the observed message-id window (`{from_message_id, to_message_id}`) — the replay anchor |
| `brain_version` | git sha of `ai/` at boot (`brain_version_at_boot`; "unknown" outside a repo) |
| `proposal_msg_id` | the posted proposal message (back-filled by `set_msg_id`) |
| `fate` | NULL=pending \| `confirmed` \| `edited_confirmed` \| `cancelled` \| `superseded` \| `expired` (`ProposalFate`; first terminal fate wins — `set_fate` guards `fate IS NULL`) |
| `edit_diff` | `{first, final}` payloads when the committed content differs from the FIRST raise of the chain (`chain_first_payload` — recursive CTE over `superseded_by`) |
| `wrong_role_presses` | rights-refused ✅ presses (analytics counter, `bump_wrong_role`) |
| `effect_event_id` | the produced `candidate_events` row (decisions) |
| `relay` | `{recipient, sent_msg_ids, sent_at, event_id}` merged with `{answered_at, answer_msg_id}` when the open question closes (`record_relay_sent` / `record_relay_answered`; `event_id` is the idempotency marker — f8a §4.6) |
| `designated_presser_id` / `_role` / `_name` | the single finger the buttons wait for, stamped at raise (f8a §4.1, migration `009`); NULL → the gate falls back to the case duty doctor (decision) or leaves a relay open (`_required_presser`) |
| `presser_criterion` | `doctor_decision` \| `author_relay` (`PresserCriterion` — WHY this finger) |
| `presser_rationale` | one-line WHY, from `press_rationale` |
| `last_press_error` | RETIRED (owner revision 2026-07-18): the column stays in the DB (migration 009 is applied history) but nothing writes or reads it — press failures page the error topic instead of stashing |

Repository: `libs/flows/observer_proposals.py::ObserverProposalsRepo` (REQUEST scope, `libs/providers/observer_proposals.py` — registered MANUALLY in `get_libs_providers()`). The six designated-presser/press-error columns are additive migration `db/migrations/conduit/009_designated_presser.sql`.

## Proposal lifecycle

1. **Raise.** A posted non-silent brain reply on a girl topic runs `build_reply_fate_hook` (wired by both group runners — `apps/doctor/features/dialog/runner.py` and `apps/lab/features/dialog/runner.py`, each passing a `FateHookSeams` with the `build_strip_keyboard_cb` strip callback + the case duty doctor as `decision_presser`): classify (`_classify_reply` — a confirm whose `[[FACTS:]]` kind maps to the enum → that kind, else `verdict`; a plain reply → `clarify`/`unsure`), insert the row (a decision raise stamps the duty doctor as `designated_presser` + `presser_criterion=doctor_decision`), back-fill `proposal_msg_id`, supersede the previous PENDING row of the same `(topic, kind)` (`mark_superseded` + immediately strip the superseded keyboard via `seams.strip_keyboard` — f8a §4.4; a strip miss is tolerated at WARNING), stash `pending_proposal_id` in the topic FSM. The hook owns its errors (`observer_fate_write_failed` — the reply is already posted, human first). Relay raises insert INSIDE `propose_relay`, which resolves the relay's own presser (`_relay_presser` — the duty doctor for an `instruction`, the cited author for a `qa`, `presser_criterion=author_relay`) and stamps `press_class` + `author_message_id` into the payload (insert-before-post, G4). The girl-less lab General thread passes `on_reply_posted=None` (C26 — proposal-free).
2. **STATE lines.** `build_observer_state_lines` composes up to three English-labelled lines — `pending proposal:` (`[p<id>] kind: summary`), `open questions:` (`[p<id>]` sent relays with `relay.answered_at IS NULL` + `[m<event_id>]` manager questions from `incoming_open`), `recent relays:` (last confirmed relays) — appended to the first-turn prompt by `apps/doctor/services/dialog_service.py` (STATE) and the lab runner's `_with_observer_head` (PLACE head).
3. **Press (f8a §4.1 gate).** ✅/✏️/◀ all pass `_press_gate` first: resolve the row by the PRESSED message's OWN id (`pending_by_msg_id` — side-by-side pending kinds are legal, Amendment 1); no row but a NEWER proposal pending → strip the pressed keyboard + the «⬇️ Устарело» outdated toast (`observer_outdated_press`); no row and nothing pending → a silent stale strip (`observer_confirm_stale_row`). Then the FINGER gate — the row's `designated_presser` (a decision falls back to `dialog.designated_presser_for` = the case duty doctor) must match the presser; a wrong CLINIC member (nurse/chief, `dialog.is_clinic_member`) gets the NAMED «Подтвердить может: {name}» toast, anyone else the no-access toast, either way a `bump_wrong_role` and the keyboard survives. The doctor voice/press split lives in `apps/doctor/services/decision_rights.py`: `resolve_voiced_actor` gates whose WORDS carry a decision (the matrix — chief/duty/nurse per group), `resolve_press_actor` gates whose FINGER confirms (the group duty doctor only, BOTH groups). The lab press is operator-only (`apps/lab/features/dialog/handlers.py::_confirm_gate` step 1), not decision-rights-gated. A decision row whose presser resolves to NOTHING (NULL columns AND no registry duty row) fails CLOSED — refuse + `observer_press_refused_no_designated_presser` at ERROR (post-work reviewer finding). On a passed gate the pressed keyboard is STRIPPED, never deleted (F2-53 §8 — bot messages in groups are never removed; `_ack_and_strip_press` flashes the toast then `cb.bot.edit_message_reply_markup(..., reply_markup=None)`, `observer_confirm_keyboard_stripped`), then the commit runs under the topic lock via `TopicTurnConductor.run_exclusive` (AWAITS an in-flight turn — commit-what-is-on-screen; a racing line lands next turn as an AMENDED raise that supersedes). Fate on success: `confirmed`, or `edited_confirmed` + `edit_diff` when the payload differs from the chain's first raise (the shared `write_confirmed_fate` helper). The ✏️ and ◀ handlers RETIRED with fix-2 (F2-53 §5): only the CONFIRM press survives on the group routers; a pending confirm ends by ✅, by supersede, or by the expiry sweep. A FAILED recording (Claude / DB / Telegram) leaves the screen on-screen with its keyboard stripped: `brain_dialog_confirm_failed` / `observer_relay_execute_failed` / `lab_dialog_sink_failed` page the error topic, the failure cleanup closes the dialog, the pending row stays in the DB for the manual owner operation (no press-retry stash — retired).
4. **Relay execution (✅ on `relay_out`)** — pure code, `apps/doctor/services/relay_executor.py::RelayExecutor.execute`, resolved via Dishka (`apps/doctor/providers/dialog.py`): manager → re-resolve `assigned_to` at send time (none → visible failure note, buttons kept, G7 retry) and compose the named DM (`{doctor}:\n{text}`; 1 file → captioned send, N same-kind → album, caption > 1024 or mixed kinds → text-then-files; plain `bot.*` — DMs are not the group budget); lab → `LabDispatcher.deliver` into the girl's lab topic, UZ Latin-guarded, natively quoting the p-anchor's first sent message. Success order: delivery → `record_relay_sent` (immediately — the stamp is the retry-safety marker) → `doctor_message` candidate event, written ONCE (f8a §4.6: `record_relay_event_id` stores the event id in `relay.event_id`, and a resumed press reuses it — the potential-side `doctor_sink.doctor_message` ALSO guards on `(event_type, group_key)` existence, `doctor_sink_message_duplicate_skipped`) → fate → **STRIP the pressed keyboard** (F2-53 §8 — the proposal message stays, `observer_confirm_keyboard_stripped`; the old `delete_messages_chunked` path retired). The press body re-resolves the row UNDER the topic lock (a double-press drops instead of re-sending), a mid-flight executor failure pages the error topic, and a retry press on a `relay`-stamped row resumes the bookkeeping (reusing the recorded event id) without re-delivering.
5. **Lab confirm.** `_commit_lab_verdict` writes the `lab_message` sink event FIRST (§4.3 sink-first — the manager's badge lights before any group edit), then `_write_fate_and_delete` closes the row (`confirmed` / `edited_confirmed`) and DELETES the confirm screen + every earlier bot draft (`draft_ids`); the operator's own human messages stay. No final Uzbek body is reposted — the sink event is the record, sent-stamps are retired.

## Relay claim seatbelt (`libs/llm/hooks/claim_guard.py`)

The observer brain historically claimed `[[SILENT: proposal posted]]` WITHOUT calling `propose_relay` (the f8b relay silent-drop — probes 06/15/16a red; the hand-off then vanished silently). `doctor_claim_guard()` (`apps/doctor/providers/operator.py`) wires SDK hooks into the operator manager: PostToolUse records the turn's tool calls; Stop compares the final text against the claim map — a `[[SILENT: proposal posted` claim with no `propose_relay` call this turn BLOCKS the stop once with a corrective reason (the brain finishes the SAME turn and normally makes the call, `claim_guard_retry` at INFO); a repeat violation passes but pages the error topic (`doctor_claim_without_tool_call` at ERROR — never a silent drop). The guard reads the CLI's `stop_hook_active` flag to cap the loop at one retry (the flag is informational — the CLI never stops the loop itself); a missing `last_assistant_message` field (CLI drift) logs `claim_guard_no_final_text` at WARNING. The guard alone can NOT catch the collapse form (the brain folds the relay into a different tool call — no said-vs-done contradiction); the fix-6 self-report belt below manufactures the missing half, and the residual stays polygon material. Claim wording is drift-locked to the brain contract in `tests/apps/doctor/providers/test_operator_claim_guard.py`.

Since fix-6 post-Execute (owner 2026-07-28) the same Stop hook also runs the
SELF-REPORT belt (`claim_guard.py::SelfReportCheck`; the duty is taught in
`ai/common/rules/self-report.md`, loaded by both GROUP surfaces): every reply ends
with `[[SELF: {"rests_on": […], "travels_out": […]}]]` — two FACTS about the
INPUT, parsed off by `brain_markers.py::split_self_line`, never shown to a person.
The comparison is mechanical, both directions: exactly ONE id in `rests_on` ⇒ the
reply must anchor `[[REPLY: #that-id]]`; zero or several ⇒ it must NOT anchor
(SILENT passes skip the anchor duty); a non-empty `travels_out` ⇒ a
`propose_relay` call this turn (on the lab surface the confirm IS the send —
`relay_by_confirm`). Asking for a FACT, not a reason, is the point: «I judged the
relay unnecessary» is uncheckable, «this reply is about #4471» is checkable
against the input. Only an HONEST mis-match is caught — an UNDER-report
(`travels_out: []` for words that should leave) still passes, so collapse
INCIDENCE stays with the polygon (`tests/test_belt_coverage.py` `self_report`
rows). Same escalation contract: one free in-turn retry, then exactly ONE
error-topic page. Wiring + parsing drift-locked in
`tests/libs/llm/hooks/test_self_report_guard.py`.

## Manager side

- **Inbox.** `EventType.DOCTOR_MESSAGE` rows render as inbox items (clustered by `group_key`, quoting the answered question via `answers_topic_message_id`); `Прочитано` writes `PARTNER_MESSAGES_SEEN` — the classic watermark `up_to_event_id` when the item is the OLDEST unread, additive `seen_event_ids` otherwise (Clarify 1); `Ответить` hides every item message and seeds the producer dialog with the reply anchor (see `system/apps/potential/producer-dialog.md`).
- **Manager → doctor.** The normalizer's `deliver_to_doctor` tool (confirm-gated) rides `DoctorDispatcher.deliver_manager_message` into the girl's doctor topic as a named message; the delivered question folds into the doctor STATE `open questions:` line as an `[m<event_id>]` token; the doctor's `propose_relay(answers_ref="[m…]")` answer closes it (`record_relay_answered`).

## Free derivative queries (documented, NOT built — design §4.8)

The fate table answers these with plain SQL; no code exists for them yet (grep empty):
- **Inbox / pending review**: `SELECT * FROM call_bot.observer_proposals WHERE fate IS NULL ORDER BY created_at`;
- **Brain scorecard per version**: `SELECT brain_version, fate, count(*) GROUP BY 1, 2` (confirm-rate vs cancel-rate per deployed brain sha);
- **Misses**: cancelled/superseded rows with `edit_diff` — what the brain got wrong and how humans fixed it;
- **Latencies**: `fate_at - created_at` per kind/surface;
- **Wrong-role pressure**: `sum(wrong_role_presses)` per group — who keeps pressing without rights.

## Edge rulings (design)

- **Edited / deleted Telegram messages are accepted as-is** — the conductor queues the line that arrived; a later human edit does not re-enter the queue (the observer reads the room like a human who already saw the original).
- **Bot-own messages never re-enter the conductor** — `on_doctor_dialog_text`/`on_lab_dialog_text` receive only human updates (the bot's posts arrive as bot messages, filtered by aiogram's own-identity), so a proposal can never trigger a proposal.
- **`expired` fate** — both topic sweeps (`scheduled_jobs.py::_run_doctor_topic_sweep_once` / `_run_lab_topic_sweep_once`) call `expire_pending_for_topic` on each deleted topic and log `observer_proposal_expired` when count > 0: a swept topic never leaves a zombie pending row.
- **A FAILED group turn stays SILENT and retries (f8a §4.5)** — an engine error on a GROUP turn returns `TurnOutcome.FAILED` (`brain_dialog.run_topic_turn`, `brain_dialog_claude_error_retry`): the batch is NOT consumed and NO banner is posted (a room of humans must not see the observer's plumbing). The conductor arms an escalating retry (`_arm_retry`, backoff `(60, 300, 900, 1800, 3600)` s, `topic_retry_armed`); the per-minute `_run_observer_retry_once` cron re-runs elapsed topics (`retry_pending`, `topic_retry_attempt`), and a healthy commit resets the streak + touches the heartbeat (`topic_retry_recovered`). A quiet-death watchman (`_run_observer_watchman_once`, every 30 min) pages the error topic when work is queued AND the heartbeat is ≥2 WORKING hours old (`observer_watchman_stalled`). See `system/libs/flows/topic-turns.md`.

## Voice + captioned media (doctor topics)

The media seam now lives in `apps/doctor/features/dialog/media.py` (`handle_media`, split out of `handlers.py` for size). Voice/video-note → supervised fire-and-forget download + `transcribe_audio` → a TopicLine `"[voice transcript] {text}"`; failure degrades to `[voice transcript unavailable]` + an error-topic page. Captioned photo/document/video → a TopicLine carrying additive `file_id`/`file_kind`. Album parts land as separate submits inside the debounce window → ONE batch (Clarify 11).

## f8b — file triage (design §4.7–§4.10)

**Typed payloads + slices.** `observer_proposals.py`: the jsonb `payload` is parsed at the boundary into `RelayOutPayload` / `DecisionPayload` / `ClarifyPayload` via `parse_payload(kind, dict)` — an unknown recipient/shape is a loud `ValidationError` (`RelayExecutor.execute` raises rather than silently routing to lab). `TriggerSpan` (frozen dataclass) replaces the 2-key span dict on `insert_raise` + `ProposalRow.trigger_span`. Narrow DI §14 slices live in `observer_protocols.py` (`ProposalRaiseSide` / `ProposalPressSide` / `ProposalStateReader` / `ProposalSweepSide`), re-exported from `observer_proposals`; the provider yields them via `AnyOf` so every slice key resolves to the one repo. `BrainTurnDeps.observer` + `on_reply_posted` collapsed into one `ObserverSeam` (`brain_dialog.py`); the G5 drift-lock re-pins on it (`tests/libs/flows/test_brain_dialog_keyboard_drift.py`). `GateCause`↔popup exhaustiveness is drift-locked (`tests/apps/potential/features/potential_pipeline/templates/test_gate_cause_popup_drift.py`).

**Deliveries map** (`call_bot.delivered_refs`, migration `conduit/010`, repo `libs/flows/delivered_refs.py`): `(chat_id, message_id) → kind + ref jsonb`, `thread_id` nullable (+ index for the f8c asking-manager scan; General stored NULL — C4). Four writers ride the degrading `record_delivered_ref` (C15): doctor dispatch/rebuild files (`board_service.py::record_round`/`_resend_file`), `deliver_manager_message` (`adapters/doctor_link.py`, `sender_id` kwarg), `RelayExecutor` manager DMs (real `doctor_message` event id, C5), lab `deliver_message` (`apps/lab/services/board_service.py`, text + per-file refs).

**Reply→file resolution** (row 17): `dialog_service.py::compose_batch` (+ lab `runner.py::_resolve_lab_replies`) resolve every batched `reply_to_message_id` against the map once per batch; a `kind=file` hit becomes `(reply to: file {no} — {label})` via `delivered_refs.reply_line_suffix`, else the raw quote survives. Lab General is excluded (C13 — girl topics only).

**Bare doctor files** (row 18): `media.py`'s bare branch (no caption) supervises a download → `FileCaptureService.capture_and_classify` (`source=FileSource.DOCTOR`, AWAITED classify — C12) → a TopicLine `file_marker_line(record_id, category)` = `[file f{id}] {category}` (`libs/files/markers.py`); capture failure degrades to `[file] unclassified` with the file id. `read_case_file` gains `captured_file_id`: exactly one of `file_no`/`captured_file_id`, the captured file girl-scoped via `FilesRepository.by_id`.

**Always-show-the-file** (row 20, revised at F2-53 §3): a confident decision confirm carries `evidence_file_nos` in `[[FACTS:]]`; the files now ride IN the confirm itself — the engine's `ObserverSeam.confirm_files` seam (`runner.py` passes `confirm_files=partial(resolve_evidence_pairs, …)` → `dialog_service.evidence_pairs`) resolves nos→`(file_id, kind)`, and `post_group_confirm` posts them WITH the body + the single blue button (1 file → captioned + button; 2+ → album with the body under the LAST item, the button as its own carrier message). The old under-proposal album + its `record_album_msg_ids`/`album_ids_for_topic`/`collect_dialog_screen_ids` bookkeeping RETIRED (bot messages are never deleted now). A confident decision that cites NO evidence still WARNs (`observer_confirm_no_evidence`, `observer_proposals.py::_warn_if_no_evidence`). `write_confirmed_fate` still strips a legacy row's `album_msg_ids` before the edit compare (C8 — old rows carry the key; `_without_album_ids`). The verdict record keeps its evidence album (`board_service.py::commit_verdict_surface`, posted after the pin, permanent).

**No-button questions** (row 22): an observer non-confirm reply gets NO keyboard (`brain_dialog.py::_reply_keyboard` returns None under a seam) and is NOT appended to `dialog_msg_ids` (permanent correspondence; `_edit_cancel_keyboard` deleted). **Named relay header** (row 21): `ObserverTemplates.relay_preview_to_manager(name)` — the manager pseudonym resolves at raise (`mcp_tools_observer.py::_require_assigned_manager`).

## f8c — LAB PARITY (lab General observer + R4 routing)

**The lab General thread is a full relay observer.** `apps/lab/features/dialog/runner.py::_lab_observer_seam` now builds the fate-hook seam for the General slot too (girl-less), so a girl-less operator confirm on the General thread raises a `RELAY_OUT` row exactly as a doctor topic does. `RelayOutPayload.recipient` is `Literal["manager", "lab", "doctor"]` (`observer_proposals.py:133`) — the lab surface uses `manager` and `doctor`; an unknown recipient is a loud `ValidationError` in the fate hook (`FateHookSeams`, T8), never a silent route. The seam carries `pending_files` so a file glanced on the General thread rides the same confirm.

**Recipient resolution + refusal (`_run_general_relay`, `apps/lab/features/dialog/handlers.py`).** The ✅ press gate for a General `RELAY_OUT` runs `_resolve_relay_target(payload, data, delivered, chat_id)`:
- `recipient=="manager"` → the reply-ref sender (`delivered_refs` → `recent_manager_senders`) resolves a `_ManagerTarget`;
- `recipient=="doctor"` → the reply-ref ORIGIN (`delivered_refs.latest_with_origin`) resolves a `_DoctorTarget` carrying the `RelayOrigin`;
- neither resolves → `None` → the operator sees the toast `ObserverTemplates.relay_no_recipient()` and the keyboard SURVIVES (`observer_relay_no_recipient` at INFO — the operator names the addressee and retries). No strip until a recipient resolves; a resolved one strips the pressed keyboard via the injected `GroupSender` (F2-53 §8, never deletes).

**Delivery (`_general_relay_body`).** On a resolved target the screen deletes at the press, then under the topic lock: a `_ManagerTarget` → `send_named_dm` (the shared DM composer, T10); a `_DoctorTarget` → girl-bound (`origin.contact_id` + `duty`) rides `DoctorDispatcher.deliver_manager_message(..., files=…)` into the girl's doctor topic, else girl-less rides a `GroupSender` post into the doctor group's General thread. This is the R4 origin rule: a lab→doctor answer travels back along the ORIGIN of the question the doctor asked, and the shared «Заключения» doctor-General thread is a legal delivery target for a girl-less question. `RelayOrigin` (`libs/lab_link`, stdlib-only, drift-locked) threads `{pid, contact_id, case_id, duty, doctor_group_id}` through `LabDispatcher.deliver(origin=…)` and is stored on the `manager_msg` `delivered_ref` so the back-route survives (T9).

**Complaint-relay rule (brain, row 28).** The lab-operator brain routes a material-quality complaint (a spoiled/wrong sample the manager reports) to the LAB, and treats a visible panel-slot gap as the clinic's own defect to fix, never a manager errand — the analogous doctor-brain rule («Material-quality complaints go to the lab») lives in `ai/surfaces/doctor-operator/.claude/rules/1-observer.md`.

## Files

`libs/flows/observer_proposals.py` · `libs/providers/observer_proposals.py` · `db/migrations/conduit/007_observer_proposals.sql` · `db/migrations/conduit/009_designated_presser.sql` · `libs/templates/observer.py` · `libs/flows/brain_dialog.py` · `libs/flows/topic_turns.py` · `libs/vision/transcribe.py` · `apps/doctor/mcp_tools_observer.py` · `apps/doctor/mcp_tools_decision.py` · `apps/doctor/services/{decision_rights,relay_executor,dialog_service,board_service}.py` · `apps/doctor/features/dialog/{handlers,runner,media}.py` · `libs/flows/{delivered_refs,observer_protocols}.py` · `libs/providers/delivered_refs.py` · `libs/telegram/media_albums.py` · `libs/telegram/dm_files.py` (f8c — shared named-DM composer) · `libs/lab_link/__init__.py` (f8c — `RelayOrigin`) · `libs/files/{capture,markers,repo,bare_capture}.py` · `db/migrations/conduit/010_delivered_refs.sql` · `apps/doctor/adapters/doctor_link.py` · `apps/lab/features/dialog/{handlers,runner}.py` · `apps/potential/adapters/{doctor_sink,doctor_history}.py` · `apps/potential/mcp_producer_tools.py` · `apps/potential/features/potential_pipeline/render/thread_message.py` · `apps/potential/features/potential_pipeline/handlers/track_b/thread.py` · `apps/potential/services/thread_notify.py` · `libs/repositories/unseen_lab_messages.py` · `ai/surfaces/doctor-operator/` · `ai/surfaces/lab-operator/CLAUDE.md`.


## f9 — the `pre_entry` decision kind

`ObserverProposalKind.PRE_ENTRY = "pre_entry"` joins the FACTS vocabulary as a
fourth decision kind: mapped to `DecisionPayload` in `_PAYLOAD_MODEL_BY_KIND`, a
member of `_DECISION_HOOK_KINDS` (so the duty doctor is stamped as its presser at
raise), and mapped to `DecisionKind.PRE_ENTRY` in
`apps/doctor/features/dialog/handlers.py::_DECISION_KINDS`.

The pairing is drift-locked by
`tests/apps/doctor/test_facts_kind_vocabulary_drift.py`, and the enum-driven
`test_brain_contract.py::test_decision_kind_vocabulary_pinned` forces the brain to
name every member (the fix-2 F2-06 `DONOR_ANSWER` scope-out died with the kind at
fix-6 T5b).

### fix-2 F2-06 — the CLARIFY default (the `donor_answer` kind itself is RETIRED)

fix-2 added `ObserverProposalKind.DONOR_ANSWER` as a fifth decision kind; fix-6
T5b DELETED it end to end (owner clean-slate ruling — the donor-try node died at
fix-5 T14 and the brain never named the kind), so a stray `donor_answer` FACTS is
now just an unknown kind. What SURVIVES is fix-2's default flip in
`_classify_reply`: an ABSENT `[[FACTS:]]` kind still reads a confident `VERDICT`
(the legacy lenient default, so a bare doctor confirm stays a verdict), but a
PRESENT yet UNRECOGNIZED kind files `CLARIFY`/unsure — a forgotten (or deleted)
kind can never masquerade as a confident verdict (the 2026-07-21 donor-answer
row-17 lie). Rights code never branched on the kind (`resolve_voiced_actor` gates
only the nurse path), so the deletion touched no rights logic
(`apps/doctor/services/decision_rights.py`). Pinned by
`test_observer_proposals_properties.py` (the two-way contract) +
`test_facts_kind_vocabulary_drift.py`.

The full flow lives in `system/apps/doctor/questions.md`.
