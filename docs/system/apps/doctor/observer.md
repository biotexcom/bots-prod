# System — observer proposals (conveyor-2-messaging, f7)
Technical twin of the silent-observer layer over BOTH group surfaces (doctor + lab): the brain stops leading dialogs and raises PROPOSALS — every raise persists a fate row in `call_bot.observer_proposals`, ✅ commits what is on screen, relays execute as pure code from the row payload, and the manager gets a per-girl inbox of doctor messages. Source of truth: `libs/flows/observer_proposals.py` + `apps/doctor/` + `apps/lab/features/dialog/` + `apps/potential/`.
Cross-links: `system/apps/doctor/verdict.md` (the verdict commit chain), `system/apps/doctor/core.md`, `system/libs/flows/topic-turns.md`, `system/apps/potential/events-catalog.md`, `system/apps/potential/producer-dialog.md`, `system/apps/doctor/logging-events.md`.

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| Clarify raise — plain body + `[✏️][◀]` (observer keyboard, no confirm) | `libs/flows/brain_dialog.py::_edit_cancel_keyboard` (via `BrainTurnDeps.observer=True`) |
| Decision proposal — confirm screen `[✅][✏️][◀]` | `libs/flows/brain_dialog.py` confirm path (unchanged shape) + `[[FACTS:]]` stash |
| Relay proposal message in the doctor topic (preview body + attached files) | `apps/doctor/mcp_tools_observer.py::propose_relay` |
| Sent-stamp appended to a delivered proposal (keyboard stripped) | `libs/flows/observer_proposals.py::append_sent_stamp` + `libs/templates/observer.py::ObserverTemplates.proposal_sent_stamp` — RU «✅ Отправлено — {name}» / UZ «✅ Yuborildi — {name}» |
| Relay failure note (no assigned manager; buttons kept, G7 retry) | `apps/doctor/services/relay_executor.py::_append_failure_note` + `ObserverTemplates.relay_no_manager` |
| Doctor→manager named DM (text / captioned file / album) | `apps/doctor/services/relay_executor.py::_compose_dm` |
| Doctor→lab topic delivery (native reply to the p-anchor) | `…::_deliver_lab` → `libs/lab_link` `LabDispatcher.deliver(lab_id=…, reply_to_message_id=…)` |
| Manager inbox items under the doctor-1st / analyses sub-cards (`Ответить` / `Прочитано`) | `apps/potential/features/potential_pipeline/render/inbox_items.py::build_inbox_items` + `handlers/track_b/inbox.py::create_inbox_router` + `templates/inbox.py` |
| List-row 💬 unread badge (lab + doctor combined) | `apps/potential/features/potential_pipeline/render/list_view.py::_with_unseen_badge` |
| Voice / video-note in a doctor topic → `[voice transcript]` line | `apps/doctor/features/dialog/handlers.py::_handle_media` → `libs/vision/transcribe.py::transcribe_audio` |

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
| `relay` | `{recipient, sent_msg_ids, sent_at}` merged with `{answered_at, answer_msg_id}` when the open question closes (`record_relay_sent` / `record_relay_answered`) |

Repository: `libs/flows/observer_proposals.py::ObserverProposalsRepo` (REQUEST scope, `libs/providers/observer_proposals.py` — registered MANUALLY in `get_libs_providers()`).

## Proposal lifecycle

1. **Raise.** A posted non-silent brain reply on a girl topic runs `build_reply_fate_hook` (wired by both group runners — `apps/doctor/features/dialog/runner.py` and `apps/lab/features/dialog/runner.py`): classify (`_classify_reply` — a confirm whose `[[FACTS:]]` kind maps to the enum → that kind, else `verdict`; a plain reply → `clarify`/`unsure`), insert the row, back-fill `proposal_msg_id`, supersede the previous PENDING row of the same `(topic, kind)` (`mark_superseded` — row only; the keyboard strip is the press handler's job), stash `pending_proposal_id` in the topic FSM. The hook owns its errors (`observer_fate_write_failed` — the reply is already posted, human first). Relay raises insert INSIDE `propose_relay` (insert-before-post, G4). The girl-less lab General thread passes `on_reply_posted=None` (C26 — proposal-free until f8).
2. **STATE lines.** `build_observer_state_lines` composes up to three English-labelled lines — `pending proposal:` (`[p<id>] kind: summary`), `open questions:` (`[p<id>]` sent relays with `relay.answered_at IS NULL` + `[m<event_id>]` manager questions from `incoming_open`), `recent relays:` (last confirmed relays) — appended to the first-turn prompt by `apps/doctor/services/dialog_service.py` (STATE) and the lab runner's `_with_observer_head` (PLACE head).
3. **Press.** ✅ resolves the row at press time (`_resolve_row`: FSM stash → `latest_pending` fallback; none → stale keyboard), gates by the row's decision kind (`decision_rights.resolve_decision_actor` — doctor side; the lab press is not rights-gated), then runs under the topic lock via `TopicTurnConductor.run_exclusive` (AWAITS an in-flight turn — commit-what-is-on-screen; a racing line lands next turn as an AMENDED raise that supersedes). Fate on success: `confirmed`, or `edited_confirmed` + `edit_diff` when the payload differs from the chain's first raise. ◀ writes `cancelled`. `✏️` is silent (a typed correction is the edit).
4. **Relay execution (✅ on `relay_out`)** — pure code, `apps/doctor/services/relay_executor.py::RelayExecutor.execute`, resolved via Dishka (`apps/doctor/providers/dialog.py`): manager → re-resolve `assigned_to` at send time (none → visible failure note, buttons kept, G7 retry) and compose the named DM (`{doctor}:\n{text}`; 1 file → captioned send, N same-kind → album, caption > 1024 or mixed kinds → text-then-files; plain `bot.*` — DMs are not the group budget); lab → `LabDispatcher.deliver` into the girl's lab topic, UZ Latin-guarded, natively quoting the p-anchor's first sent message. Success order (post-work CR): delivery → `record_relay_sent` (immediately — the stamp is the retry-safety marker) → `doctor_message` candidate event → fate → sent-stamp + strip (stamp edit failures tolerated at WARNING, G9 — the row is the truth). The press body re-resolves the row UNDER the topic lock (a double-press drops instead of re-sending), a mid-flight executor failure pages the error topic and keeps the buttons, and a retry press on a stamped row resumes the bookkeeping without re-delivering.
5. **Lab confirm.** `_commit_lab_verdict` posts the final Uzbek text, writes the `lab_message` sink event, then `_write_fate_and_stamp` closes the row and appends the UZ sent-stamp («✅ Yuborildi — menejer», `ObserverTemplates.recipient_manager_name`) to the FINAL posted message.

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

## Voice + captioned media (doctor topics)

`_handle_media`: voice/video-note → supervised fire-and-forget download + `transcribe_audio` (Gemini flash via the existing Vertex client; one `llm_usage` row `purpose=transcribe`) → a TopicLine `"[voice transcript] {text}"`; failure degrades to the honest `[voice transcript unavailable]` line + an error-topic page. Captioned photo/document/video → a TopicLine carrying additive `file_id`/`file_kind` (old queued lines still load). Bare media stays log-and-ignore until f8. Album parts land as separate submits inside the debounce window → ONE batch (Clarify 11).

## Files

`libs/flows/observer_proposals.py` · `libs/providers/observer_proposals.py` · `db/migrations/conduit/007_observer_proposals.sql` · `libs/templates/observer.py` · `libs/flows/brain_dialog.py` · `libs/flows/topic_turns.py` · `libs/vision/transcribe.py` · `apps/doctor/mcp_tools_observer.py` · `apps/doctor/mcp_tools_decision.py` · `apps/doctor/services/{decision_rights,relay_executor,dialog_service}.py` · `apps/doctor/features/dialog/{handlers,runner}.py` · `apps/doctor/adapters/doctor_link.py` · `apps/lab/features/dialog/{handlers,runner}.py` · `apps/potential/adapters/{doctor_sink,doctor_history}.py` · `apps/potential/mcp_producer_tools.py` · `apps/potential/features/potential_pipeline/render/inbox_items.py` · `apps/potential/features/potential_pipeline/handlers/track_b/inbox.py` · `apps/potential/features/potential_pipeline/templates/inbox.py` · `libs/repositories/unseen_lab_messages.py` · `ai/surfaces/doctor-operator/` · `ai/surfaces/lab-operator/CLAUDE.md`.
