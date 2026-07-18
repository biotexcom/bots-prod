# conveyor-2-triage-buttons (f8) — design

**Status:** APPROVED by the owner 2026-07-17 (chat review): R1 three-phase slice ·
R2 both wordings fixed · R3 delete · R4 origin-routing — resolutions recorded in §3.1.
**Parent:** `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` §4.23-A f8 row +
§4.17-B/C (superseded parts marked below) · §4.19 (shelf DEFERRED; only the lab-General
observer lands, LAB PARITY item 11).
**Normativity:** THIS design is the single f8 spec — the owner protocol packs (decided
2026-07-16/17, originally recorded in the pre-Design f8 hand-off) are incorporated here
in full, so the design stays self-contained while the per-phase hand-offs are rewritten
and deleted (hand-offs are ephemeral; this design lives until the last f8 phase's
Post-work). The current phase briefing is
`docs/development/handoff/conveyor-2-lab-parity.md` (f8c) — it POINTS here; the
finished f8a + f8b briefings live in git log (f8a `8576fadc` and earlier; f8b
`eb0c5bff` and earlier).
**Phase tags:** this doc writes the three phases as f8a / f8b / f8c
(= `conveyor-2-press-protocol` / `conveyor-2-file-triage` / `conveyor-2-lab-parity`);
the parent map's §4.23-A blockquote spells the same phases in its own Cyrillic tag
convention.

## 1. Problem

The f7 silent observer is shipped and suite-pinned, but four owner protocol packs
(2026-07-16/17) change how it looks and who presses it, and the §4.23-A f8 map row (bare
files + triage) is still unbuilt:

1. **RIGHTS & PRESS PROTOCOL** — the shipped f7 morning matrix (chief presses in G1, nurse
   presses repeat-entry) is superseded: the duty doctor is the only deciding finger; Q&A
   relays are pressed by their author; named toasts on all three buttons; owner and
   managers lose doctor-group write access; lab buttons become operator-only; every
   proposal records its designated presser.
2. **FILE-REFERENCE & BARE-FILE + LAB PARITY & FILE-INTAKE SIMPLIFICATION** — reply-onto-file
   is the doctor's main pattern (164/yr) and today the brain sees only the reply quote
   text; bare files are log-and-ignore; the lab intake speaks through a 3-stage ladder the
   owner has killed (silent reading, one outcome reply per file); known files are re-read with paid
   vision; questions carry buttons they must not have; the lab General thread is
   deliver-only (C26) and now gets the observer.
3. **FAILURE-HANDLING & AUTO-RECOVERY** — a failed turn today posts a ⚠️ banner into the
   group and consumes the batch; the owner wants silent groups, an un-consumed batch, an
   escalating retry alarm, and a quiet-death watchman.
4. **DELETION & TOPIC-APPEARANCE** — sent-stamps are retired; a confirmed relay's bot
   message is deleted (dupl principle: DELETE WHEREVER IT IS A DUPLICATE); a verdict is
   edited in place into the pinned record; superseded messages lose their keyboards
   immediately.

Plus owner-ORDERED fixes: the RelayExecutor analytics-dup window, the type-design bundle
(typed payloads, `TriggerSpan`, narrow repo Protocols, `BrainTurnDeps` seam merge,
`GateCause`↔popup exhaustiveness), and the ONE CARD CORE extraction (the two board renders
are structural twins).

**Decision drivers:** owner protocols are LOCKED (no re-litigation) · big-bang (never
`main`) · zero interim stubs · brain instruction text English-only, principles not canned
phrases · every per-user state restart-safe · plan cap 16 tasks per phase → the scope MUST
be sliced · Execute-end probe duty: one corpus-anchored probe per new protocol.

**Success criteria:** probe belt green after re-pointing (10/10 + the new probes, incl.
the Dusbaeva live-case anchor, LAB PARITY item 14) · full `pytest tests/` green · every LOCKED
protocol item traceable to a §4 change · specs re-aimed at the new behaviour.

**Out of scope:** §4.19 girl-less SHELF storage + DM items + broadcast announcements ·
f9 QUESTIONS protocol (record-keeping block rides the hand-off; carried to the f9 seed) ·
conveyor-3 · manager potential-pipeline UX · deployment · TIMING-PATTERNS and
action-precedents roadmaps (ZERO f8 code — f8 only records the improvement-loop data).

## 2. Decision

No solution-space matrix: the WHAT is owner-locked; the design decides the HOW (code
mapping, placement, sequencing). The three genuinely open architecture choices, each a
2-option call decided by stated reason (no matrix needed per dev-design §7):

1. **Deliveries map home** — (a) extend per-surface snapshots vs **(b) one shared table
   `call_bot.delivered_refs`** (chosen): the lab General thread has no snapshot, the map
   must serve BOTH surfaces + album membership + the asking-manager resolution, and the
   parent design §4.17-A5 already fixed exactly this shape («deliveries map:
   (chat_id, message_id) → event/ref, written for EVERY delivered message AND file»).
   Home `libs/flows/delivered_refs.py` (repo-beside-flow, the `observer_proposals`
   precedent), provider file manually listed in `get_libs_providers()` (DI §6).
2. **Retry alarm home** — (a) a new scheduler subsystem vs **(b) extend
   `TopicTurnConductor`** (chosen): the conductor already owns `scan_pending`, per-topic
   workers and `flush_pending_on_startup`; the alarm is one periodic `retry_pending()`
   entry driven by a `scheduled_jobs.py` cron row. Escalation state is process-local BY
   DESIGN (mirrors the conductor's locks; a restart resets the backoff — and a deploy is
   itself a recovery trigger, FAILURE item 4).
3. **ALWAYS-SHOW-THE-FILE shape** — (a) native reply onto the delivered file message vs
   **(b) re-attach copies by `file_id`** (chosen): native reply anchors break on every
   12h-sweep rebuild (new message ids) and show only a thumbnail-sized quote; re-sending
   by `file_id` is free (no re-upload), sweep-proof, and the existing `propose_relay`
   preview already posts attached files this way. Concretely: the files ride as ONE media
   group posted DIRECTLY UNDER the proposal/record message via `GroupSender`
   (`send_media_group`, video items included — closes the preview's missing-video gap);
   the pinned record keeps its evidence adjacent; superseded drafts delete their album
   with them.

**Reuse verdict:** extend `libs.flows.observer_proposals` (designated-presser columns +
typed per-kind payloads + `TriggerSpan`) · extend `libs.flows.topic_turns` (FAILED
outcome, retry alarm, watchman heartbeat) · compose `libs.vision.classifier` +
`libs.files.repo` (`category_by_hash` / `by_telegram_file_id`) for the glance +
known-file reuse · every group send/edit stays on `libs.telegram.group_sender` · extract
the twin board renders into a shared card core in `libs/` (PLACE rule 2 — 2nd project =
MUST) · build new (no catalog neighbour — `delivered_refs`, shape fixed by parent
§4.17-A5).

**Supersession record (decision-reversal sweep).** The LAB PARITY protocol (owner
2026-07-17) SUPERSEDES parts of the parent design's §4.17-B/C:
- §4.17-C smart buttons (brain-composed labels, closed action registry, the free-text "other" button,
  dynamic layout) are DEAD — replaced by GUESS-THE-OUTCOME-FIRST confirm proposals (one
  ✅) and no-button plain questions (LAB PARITY items 5–7). Buttons exist ONLY on action
  proposals; the engine's `[✅ ✏️][◀]` is the single keyboard vocabulary.
- §4.17-B's ladder reuse note (item 10, the reading/crosscheck stage lines) is DEAD — silent reading
  (LAB PARITY item 3). §4.17-B's glance survives as the vision-classify fork (§4.11).
- §4.17-B item 2's per-file bot QUESTION with buttons → the no-button combined ask.
The parent design file is NOT edited (it is the frozen agreed record; §4.23-A row text
stays) — this block is the authoritative override, and the f8 phase hand-offs point here.

## 3. Changes — overview

Phases: the scope does not fit one plan (cap 16); the slice = THREE phases run as
standard cycles, dependencies pointing backward only (owner-APPROVED — §3.1 R1).

| № | Change | Phase | Files (primary) |
|---|---|---|---|
| 1 | Press matrix: duty doctor = only deciding finger (both groups); voice/press split | f8a | `apps/doctor/services/decision_rights.py`, `verdict_rights.py` |
| 2 | Press gate on ✅/✏️/◀ + named toast to clinic members, standard toast otherwise | f8a | `apps/doctor/features/dialog/handlers.py`, `libs/templates/observer.py`, `libs/templates/topic_group.py` |
| 3 | ◀ under the same lock; wrong ◀/✏️ bumps `wrong_role_presses` | f8a | same as 2 |
| 4 | Owner OUT of the doctor-group allow-list (one line) | f8a | `apps/doctor/features/board/__init__.py::_make_is_allowed` |
| 5 | Lab: all three buttons operator-only (handler-level gate) | f8a | `apps/lab/features/dialog/handlers.py` |
| 6 | Designated-presser columns + resolution at raise (id/role/name/criterion/rationale) | f8a | `libs/flows/observer_proposals.py`, mig `conduit/009`, `apps/doctor/mcp_tools_observer.py` |
| 7 | DELETION protocol: relay confirmations deleted after ✅; verdict edited-in-place + pinned; repeat-entry + program-switch deleted; stamps retired | f8a | `apps/doctor/services/{relay_executor,board_service}.py`, `apps/lab/features/dialog/handlers.py`, `libs/flows/observer_proposals.py`, `libs/templates/observer.py` |
| 8 | Superseded message: immediate keyboard strip + `outdated_toast` on late presses | f8a | `libs/flows/observer_proposals.py` (hook seam), both runners, both press handlers |
| 9 | FAILURE handling: silent groups (`TurnOutcome.FAILED`, batch not consumed), press-error toasts, strip-on-success unification | f8a | `libs/flows/brain_dialog.py`, `libs/flows/topic_turns.py`, both press handlers |
| 10 | Retry alarm (escalating re-drain 1→5→15→30→60 min) + deploy catch-up kept | f8a | `libs/flows/topic_turns.py`, `scheduled_jobs.py` |
| 11 | Quiet-death watchman (zero completed turns + non-empty queues → page) | f8a | `libs/flows/topic_turns.py`, `scheduled_jobs.py` |
| 12 | RelayExecutor: idempotent `doctor_message` event on retry press (owner-ORDERED) | f8a | `apps/doctor/services/relay_executor.py`, `apps/potential/adapters/doctor_sink.py` |
| 13 | Brain tuning: propose-first · «do X, decide after» = cure_first · companion relay; voice/press split table | f8a | `ai/surfaces/doctor-operator/.claude/rules/1-observer.md` (via `dev-ai-brain`) |
| 14 | Probe re-points (2/4/5/6/7/8) + belt re-run with per-turn latency proof | f8a | `others/acceptance/conveyor-2/observer/` |
| 15 | Type-design bundle: typed per-kind payloads, `TriggerSpan`, narrow repo Protocols, `BrainTurnDeps` observer-seam merge, `GateCause`↔popup drift-lock | f8b | `libs/flows/{observer_proposals,brain_dialog}.py`, both runners, `apps/potential/.../main_card.py` test |
| 16 | Deliveries map `call_bot.delivered_refs` + writers (doctor dispatch, manager delivery, relay executor, lab deliver) | f8b | NEW `libs/flows/delivered_refs.py`, mig `conduit/010`, `libs/providers/delivered_refs.py` |
| 17 | Reply→file resolution into INPUT lines (doctor + lab girl topics) | f8b | both dialog handlers/runners, `apps/doctor/services/dialog_service.py` |
| 18 | Doctor bare files: capture + glance + conductor line + combined-ask protocol (brain) | f8b | `apps/doctor/features/dialog/handlers.py::_handle_media`, `libs/files/*`, brain |
| 19 | Brain file-reference rules: no-reply contextual ref · whole-pack subset · wrong-reply corrected proposal | f8b | `1-observer.md` |
| 20 | ALWAYS SHOW THE FILE: `[[FACTS:]]` gains `evidence_file_nos`; album under every file-grounded proposal + pinned record; preview album gains video | f8b | `libs/flows/observer_proposals.py` (hook), both runners, `apps/doctor/mcp_tools_observer.py` |
| 21 | Relay preview header names the manager (`relay_preview_to_manager(name)`) | f8b | `libs/templates/observer.py`, `apps/doctor/mcp_tools_observer.py` |
| 22 | No-button questions: observer non-confirm keyboard → NONE; questions permanent (never deleted) | f8b | `libs/flows/brain_dialog.py`, both press/cancel handlers |
| 23 | GUESS-THE-OUTCOME-FIRST + plain human style + at-most-one-question (both group brains) | f8b | `1-observer.md`, `ai/surfaces/lab-operator/CLAUDE.md` |
| 24 | Lab silent intake: ladder dead, ONE outcome reply per file, QUEUED silent, dead-letter/download lines stay | f8c | `apps/lab/features/board/{intake_batch,templates}.py`, `apps/lab/services/lab_intake_service.py` |
| 25 | ONE quiet window: lab collector 1.5 s → the conductor's `QUIET_WINDOW_S` (3 s) | f8c | `apps/lab/features/board/intake_batch.py` |
| 26 | KNOWN-FILE reuse: hash/file-id hit → reuse stored extraction, no paid vision; duplicate machinery recognize-vs-reject split | f8c | `apps/lab/services/lab_intake_service.py`, `libs/files/repo.py` |
| 27 | Non-analysis fork: glance → no-button combined ask / straight confirm (caption rules); glance-vs-human eval pair logged | f8c | intake service, lab brain, logging registry |
| 28 | MATERIAL-QUALITY COMPLAINT rule + panel-gap invariant (brain) + multi-kind probe | f8c | `1-observer.md`, probes |
| 29 | LAB GENERAL observer: fate hook ON for the girl-less thread; operator presses; manager-recipient resolution; relay execution; deletion rules identical | f8c | `apps/lab/features/dialog/{runner,handlers}.py` |
| 30 | Files in the lab General thread: guard passes operator files → known-check → glance → ask/relay | f8c | `libs/middleware/feature/topic_group_guard.py`, lab board/intake |
| 31 | ONE CARD CORE: twin board renders extracted to `libs/` (line-by-line identity check at Plan) | f8c | NEW `libs/telegram/board_card.py`, both `features/board/render.py` |
| 32 | Probe-belt extensions: one probe per new protocol, corpus-anchored (incl. the Dusbaeva live case, LAB PARITY item 14) | per phase | `others/acceptance/conveyor-2/observer/` |
| 33 | Knowledge-sync: `observer.md` · `verdict.md` · `general-board.md` · `topic-turns.md` · logging registries · manager skill; brains via `dev-ai-brain` | per phase | `docs/system/…`, `ai/…` |

Phase budgets: f8a ≈ 15–16 (rows 1–14) · f8b ≈ 13–15 (rows 15–23) · f8c ≈ 14–16 (rows
24–31). Rows 32–33 distribute into each phase's Execute-end + knowledge-sync gate.
Dependencies: f8b needs f8a's press/keyboard rework (row 22 touches the same handlers);
f8c needs f8b's deliveries map (row 29 resolves the asking manager through row 16).

### 3.1 Review items — owner RESOLUTIONS (chat, 2026-07-17)

- **R1 — the slice: APPROVED.** Three phases: `conveyor-2-press-protocol` (f8a) →
  `conveyor-2-file-triage` (f8b) → `conveyor-2-lab-parity` (f8c), each a standard
  Plan → Execute → Post-work cycle reading its §3 rows; this design is the single spec
  and lives until f8c's Post-work.
- **R2 — wordings: APPROVED, now owner-FIXED verbatims** — the named press toast
  `ObserverTemplates.press_owner_toast(name)` and the named relay header
  `ObserverTemplates.relay_preview_to_manager(name)` — the RU verbatims are stored in the
  conveyor-2 verbatims memory (`project_conveyor2_f7_observer_verbatims.md`, the single
  home of display strings) and land in code at Execute; cycle docs reference them by
  symbol only.
- **R3 — program-switch confirmation: DELETE after ✅ (APPROVED).** The owner restated
  the general rule while approving: after ✅ EVERY bot confirmation message leaves the
  group, on BOTH surfaces (lab and doctor). The verdict is not an exception — its
  confirmation does not survive as a confirmation: it is EDITED into the pinned decision
  record (§4.3), which is the one message class that remains.
- **R4 — lab-General doctor-bound relays: ALLOWED, routed by the question's ORIGIN
  (owner REVISION of the draft refusal rule).** The owner's ruling (chat, paraphrased):
  deliver a doctor-bound relay to WHERE the doctor's question came from. A doctor-bound
  relay from the lab General thread therefore routes: girl-bound → her doctor topic (the
  existing named-delivery seams); girl-less or asked from the doctor board thread → a
  named message into the doctor group's board/General thread, which hereby becomes a
  legal DELIVERY TARGET for lab answers.
  Accepted residual (flagged at review): at f8 nothing OBSERVES the doctor General
  thread (the standing «doctor group needs no general machinery» ruling) — a doctor's
  SPOKEN reply there is not captured; if that traffic materializes, flipping the same
  girl-less observer there is a cheap follow-up (the §4.12 lab-General shape is the
  template).

## 4. Detail

### 4.1 Rights & press protocol (f8a — rows 1–6)

**Voice/press split — the one non-obvious consequence of the protocol.** The owner's rule
gates the FINGER, not the WORDS: a chief-authored repeat-entry ruling is still a
recordable decision (its cost — it waits for the doctor's press). So the shipped single
matrix splits into two explicit resolvers in `apps/doctor/services/decision_rights.py`:

- `resolve_press_actor(...)` — WHO MAY PRESS ✅/✏️/◀ on a decision proposal: the case
  duty's doctor ONLY, in BOTH groups. Chief → None for all kinds; nurse → None; manager /
  owner → None. Replaces `resolve_decision_actor` in `_press_gate` /
  `DoctorDialogService.decision_actor_for`.
- `resolve_voiced_actor(...)` — WHOSE WORDS may carry a decision (the
  `authorized_by_message_id` cited-author gate in `record_response` /
  `record_decision`): UNCHANGED f7 matrix (G1: chief Y/Y/Y, doctor Y/Y/Y, nurse
  repeat-entry only; G2: duty doctor only). Keeps chief-authored rulings and
  nurse-voiced repeat-entry recordable.

`verdict_rights.resolve_verdict_actor` stays the kind=verdict slice of the VOICED matrix.
The brain's rights table (`1-observer.md`) is rewritten to teach the split: «who decides
in words» (unchanged) vs «who presses» (the duty doctor; relays — their author). Suite
re-points: `test_decision_rights.py`, `test_confirm_commit.py` — one deliberate RED wave,
never weakened piecemeal (hand-off gotcha).

**Relays press-gated by AUTHOR.** Today relays are ungated (f7 Clarify 6). f8: the
designated presser of a `relay_out` is its AUTHOR — the clinic member whose words the
relay carries. `propose_relay` gains two required args supplied by the brain:
`author_message_id` (the `#id` of the authored line — same citation mechanic as
`authorized_by_message_id`) and `press_class` (`qa` — author presses | `instruction` —
a medical instruction, the duty doctor presses) plus `press_rationale` (one line). Code
resolves the author's id through `ToolContext.speakers` (never the model's word) and the
name/role through the registry; `press_class=instruction` overrides the designated
presser to the duty doctor. The smart toast is the safety net for a wrong classification
(owner accepts the model-judgment risk).

**Designated-presser columns** (migration `db/migrations/conduit/009_designated_presser.sql`,
additive): `designated_presser_id bigint`, `designated_presser_role text`,
`designated_presser_name text`, `presser_criterion text`
(`author_relay` | `doctor_decision`), `presser_rationale text`. Writers: the reply fate
hook (decision kinds → the case duty doctor, criterion `doctor_decision`, rationale from
`[[FACTS:]]` when present) and `propose_relay` (author or duty per `press_class`).
Joined with fate / `edit_diff` / `wrong_role_presses` / `brain_version` this is the
wrong-presser scorecard (improvement loop). Rows predating the migration carry NULLs —
acceptable: nothing is on prod (big-bang), and the gate falls back to
`resolve_press_actor` for decisions / any-operator for lab rows when the columns are NULL.

**The press gate (all three buttons, doctor group).** `_press_gate` grows: resolve row →
resolve the required presser (columns, with the fallback above) → presser mismatch:
- presser IS a registry clinic member of this group (duty holder, chief via
  `duty_row_for`, nurse via `is_nurse_of_group`) → the named-variant toast
  `ObserverTemplates.press_owner_toast(name)` (R2; RU verbatim in the verbatims memory);
- anyone else → the standard `TopicGroupTemplates.no_access()` toast;
- either way `bump_wrong_role(row.id)`, nothing runs, keyboard survives.
The SAME gate wraps ◀ (`on_doctor_cancel` — today ungated) and ✏️ (`on_doctor_edit` —
stays a no-op for the designated presser; a wrong-presser ✏️ answers the toast). The
gotcha invariants survive verbatim: `_pending_or_drop` re-resolve under the topic lock;
`RelayExecutor` resumability.

**Doctor-group writers** (row 4): drop the OWNER branch from
`apps/doctor/features/board/__init__.py::_make_is_allowed` (duty holders + nurses only).
`TopicGroupGuard` already deletes everyone else's messages; the owner's channel remains
assistant → `deliver_to_doctor`. The LAB `_make_is_allowed` keeps its owner bypass for
MESSAGES (unchanged — the protocol restricts only the lab BUTTONS).

**Lab button gate** (row 5): `on_lab_confirm` / `on_lab_edit` / `on_lab_cancel` refuse
any presser failing `LabPartnersRepository.is_operator(user_id, lab_id)` with the
standard toast + `bump_wrong_role`. (Today group membership was the only fence; the
owner bypass in the guard let the owner press — closed.)

### 4.2 Brain tuning (f8a — row 13)

Three owner-agreed text changes in `1-observer.md` (each under the T13 pins, applied via
`dev-ai-brain`, eval-guarded by the belt):
1. *Propose-first on clear content* — a concrete executable option voiced by the duty
   doctor (WHAT and WHERE clear) raises the proposal directly; the confirm screen IS the
   question; clarifies are reserved for unclear CONTENT.
2. *«Do X, decide after» = a `cure_first` verdict proposal* with a one-step plan (named
   investigation, `closing=true`) — never a relay (a verdict plugs her into the conveyor
   cycle; a relay is an untracked letter).
3. *Companion relay after a confirmed decision* — one-press-one-action kept, but after a
   confirmed verdict the brain may immediately raise the companion relay when the doctor
   asked in words to tell the manager something (side-by-side kinds already supported).
Verification: probe 2's checks re-pointed FIRST (turn 1 now expects `[[CONFIRM]]` with
`kind=verdict / decision=cure_first`), then
`cd others/acceptance/conveyor-2/observer/probes && ENV=test uv run python run_all.py` —
10/10 expected, every report carrying the `--- timing … ---` block (the never-exercised
latency wiring must be proven on this first sweep — hand-off NOT-DONE).

### 4.3 Deletion & topic appearance (f8a — row 7)

> **OWNER REVISION (2026-07-18, at f8a Post-work — supersedes the press-timing and
> press-retry lines of §4.3/§4.5 below):** the confirmation is deleted **AT THE PRESS**,
> not after the background recording finishes. ✅ passes the rights gate → every bot
> dialog message (pressed confirm + drafts + a relay's tool-posted proposal) is deleted
> immediately; the recording runs in the background and the presser never learns about
> it. Consequences, all owner-decided:
> - The verdict record is always POSTED FRESH + pinned (edit-in-place is dead — the
>   pressed confirm no longer exists by commit time). RelayExecutor's post-delivery
>   delete and its edit-based no-manager failure note die for the same reason.
> - The press-error stash / next-press re-toast / press retry (§4.5 last bullet) is
>   RETIRED — there is no next press. A background failure (Claude / DB / Telegram)
>   pages the error topic LOUDLY with enough context for a manual replay (the proposal
>   row persists in the DB); recovery is an owner operation, per the project-wide
>   error-topic norm. During a Claude outage each affected press is replayed manually —
>   accepted frequency cost.
> - ◀/✅ double-taps in the sub-second window before the delete lands are serialized
>   under the topic lock (the cancel's fate-write moves into `run_exclusive` with a
>   re-resolve; `_pending_or_drop` already guards ✅✅).

The owner principle: **DELETE WHEREVER IT IS A DUPLICATE** — a bot message dies after ✅
when its content is visible elsewhere (the humans' own words, a recolored title/card, the
journal); it stays (pinned) only when it has no other visible home.

- **Relay ✅ (both groups):** after delivery succeeds and bookkeeping closes, DELETE the
  confirmation message (and its attached-file album, §4.9) instead of stamping it.
  `append_sent_stamp` + `ObserverTemplates.proposal_sent_stamp` / `recipient_*_name` /
  `relay_preview_to_lab`'s stamp path die; the lab `_write_fate_and_stamp` becomes
  `_write_fate_and_delete`. Success signal = the message disappearing (DELETION item 4).
- **Verdict ✅:** `commit_verdict_surface` stops post-then-delete: it EDITS the pressed
  confirmation message in place into the final record (buttons stripped, clean wording),
  PINS it, keeps the evidence album beneath it, deletes only superseded drafts. Degrade
  semantics keep the f7 shape (pin/repaint degrade loud; snapshot + case event
  propagate); `_heal_verdict` re-posts on rebuild exactly as today. Edge decided now: a
  confirm body that split across several messages (`send_llm_text` splits over the 4096
  limit) edits its LAST message (the one carrying the keyboard) into the record and
  deletes the earlier parts — the record is one pinned message, never a fragment chain.
- **Repeat-entry and program-switch ✅ (R3):** confirmation DELETED after the journal
  event commits (the words + journal + manager card are the record; the f9 card/recolor
  adds more homes later).
- **Never deleted:** everything humans typed; every NAMED bot delivery carrying a
  person's words into a group; questions (§4.10 — they are correspondence).
- **48 h edge corrected at source:** per Bot API (verified against
  `telegram-features/references/messages.md` permission matrix) a bot deletes its OWN
  group messages at ANY age — the 48 h cap binds USER messages only. The hand-off's
  item-6 edge therefore does not apply to confirmations; the nightly sweep stays as the
  general safety net, no special-case code.
- Spec re-aims: `observer.md` (stamp rows → deletion), `verdict.md` (commit chain),
  lab `general-board.md` (stamp sentence) — knowledge-sync gate, per phase.

### 4.4 Superseded-message keyboards (f8a — row 8)

The moment a NEW raise supersedes a hanging proposal, the OLD message's keyboard is
stripped IMMEDIATELY (today: lazy strip on next press, `_press_gate`). Seam:
`build_reply_fate_hook` gains a runner-supplied
`strip_keyboard: Callable[[int msg_id], Awaitable[None]]` (GroupSender-backed,
edit-failure tolerated at WARNING) called right after `mark_superseded`; `propose_relay`
does the same for a tool-raised supersede. The accepted race gap (Telegram processing the
strip / a failed strip): a press on ANY button of an outdated message answers with the
toast `ObserverTemplates.outdated_toast` (owner's exact RU wording incl. the icon —
stored in the verbatims memory) — shown when the topic holds a NEWER proposal row
than the resolved-stale one; a stale press with nothing newer keeps today's silent strip.
Covers both keyboard kinds until §4.10 removes the unsure pair — then the confident
keyboard alone.

### 4.5 Failure handling & auto-recovery (f8a — rows 9–11)

- **Silent groups.** `run_topic_turn` (group seam) on an engine error: NO banner post,
  return NEW `TurnOutcome.FAILED`. The conductor treats FAILED as no-commit (lines stay
  queued) + arms the retry state. DM surfaces (`_turn_task`) keep their banners
  unchanged. The lab intake's per-file QUEUED line also goes silent (§4.11); its
  download-failure and dead-letter lines STAY (a real event the human must act on).
- **First-failure page.** The conductor tracks per-topic consecutive failures; the
  transition 0→1 routes the classified error through `log_claude_error` (error topic);
  retries log INFO; recovery logs INFO (`topic_retry_recovered`).
- **Retry alarm.** `TopicTurnConductor.retry_pending()` — for every `scan_pending` key
  with no live worker and an elapsed backoff, spawn the worker. Backoff per topic:
  60 s → 300 → 900 → 1800 → 3600 cap, reset on any successful turn; state process-local
  (deliberate, §2 choice 2). Driven by a new `scheduled_jobs.py` row
  (`CronTrigger(minute="*")` — the existing lab-intake-poller cadence precedent). Covers
  Claude outages AND our own mid-turn crashes (a crashed batch no longer waits for the
  next human message).
- **Watchman.** Both group runners touch a Redis heartbeat key
  (`observer:last_turn_done`, ISO timestamp) on every completed turn. A scheduled job
  (every 30 min) pages the error topic when queues are non-empty (`scan_pending`) AND the
  heartbeat is older than 2 working hours (09:00–21:00 Tashkent window; N=2h is the
  design default — cheap to tune). Restart-safe via Redis. (Ties into the future SELFOPT
  night-watchman; this is the minimal in-bot net.)
- **Press-error toasts + strip-on-success.** Decisions stop stripping on the flash
  (`_flash_toast(strip=…)` → strip only on success, matching relays G7) so a failed
  confirm keeps live buttons with no banner. A press failure stores the classified
  category on the row (`last_press_error text`, same 009 migration); the NEXT press
  flashes that category's banner text as its toast (the classified set,
  `claude_banners.py`) and retries; synchronous refusals (stale row, rights) toast
  immediately. Double-commit stays code-blocked (`_pending_or_drop` + relay stamp + lab
  FSM re-check — all preserved).

### 4.6 RelayExecutor idempotent event (f8a — row 12, owner-ORDERED)

The residual window: crash between the `doctor_message` sink insert and the fate write →
a retry press re-runs bookkeeping and re-inserts the event (analytics dup). Fix:
immediately after the sink insert, merge `{'event_id': id}` into the row's `relay` jsonb
(`record_relay_event_id`); the resume path (`row.relay` present) checks it — present →
skip the insert and reuse the id for the fate write. Belt-and-braces: the sink insert
itself becomes existence-checked (`SELECT id FROM candidate_events WHERE
event_type='doctor_message' AND payload->>'group_key' = $pid` — `group_key` is already
the proposal id) so even a crash between insert and marker cannot duplicate. Both halves
RED-proven at Plan (kill the marker → the existence check still holds).

### 4.7 Type-design bundle (f8b — row 15, owner-ORDERED)

- **Typed per-kind payloads** for `observer_proposals.payload`: frozen models
  (`RelayOutPayload` with `recipient: Literal["manager","lab"]`, texts, file refs,
  `press_class`; `DecisionPayload`; `ClarifyPayload`) with `parse`/`dump` at the repo
  boundary; `RelayExecutor` consumes the typed shape — an unknown recipient becomes a
  loud refusal instead of silently routing to lab.
- **`TriggerSpan`** frozen dataclass (`from_message_id`, `to_message_id`) replacing the
  2-key dict convention in both runners + the repo.
- **Narrow Protocol slices** for `ObserverProposalsRepo` (DI rule 14): per-consumer
  slices (raise-side, press-side, state-side, sweep-side) via `AnyOf`; handlers inject
  only their slice.
- **`BrainTurnDeps` seam merge:** `observer: bool` + `on_reply_posted` collapse into ONE
  field `observer_seam: ObserverSeam | None` (dataclass carrying `on_reply_posted` +
  the §4.4 strip callback); the G5 drift-lock (DM surfaces byte-identical) re-pins on the
  new field.
- **`GateCause`↔popup exhaustiveness:** a drift-lock test asserting every `GateCause`
  member resolves in `_FLIGHT_CAUSE_POPUPS`/`_DIF_CAUSE_POPUPS`
  (`apps/potential/…/templates/main_card.py`).

### 4.8 Deliveries map (f8b — row 16)

`call_bot.delivered_refs` (mig `conduit/010`): `chat_id bigint`, `message_id bigint`,
`kind text` (`file` | `manager_msg` | `lab_answer`), `ref jsonb` (per kind: `file`:
{`file_no`, `file_id`, `case_id`|`send_id`, `album_key`}; `manager_msg`: {`sender_id`,
`event_id`}; `lab_answer`: {`event_id`}), `created_at timestamptz`; PK
`(chat_id, message_id)`; no FK (delivery log outlives cases). Repo
`libs/flows/delivered_refs.py` (`record`, `get(chat_id, message_id)`,
`album(chat_id, album_key)`, `recent_manager_senders(chat_id, thread_id, limit)`),
provider `libs/providers/delivered_refs.py` — manually listed (DI §6). Writers (each one
call at its existing post site): doctor dispatch file posts, `deliver_manager_message`,
`RelayExecutor` deliveries, `LabDispatcher.deliver` / lab `deliver_message` (girl topics
AND General). Rows for swept topics go stale harmlessly (rebuilds re-write). Restart-safe
by construction (DB).

### 4.9 Doctor file-reference pack (f8b — rows 17–21)

- **Reply→file resolution (164/yr):** when an incoming line replies to a message found in
  `delivered_refs` with `kind=file`, the composed INPUT line carries the resolved
  reference — `(reply to: file {no} — {slot/kind label})` — instead of only the quote
  text; the raw quote stays as fallback. Both group surfaces. Brain rule: a resolved
  reply reference IS the file the doctor means; zero vision (the file is already ours).
- **Bare files from clinic members:** `_handle_media`'s bare branch stops log-and-ignore:
  capture the file (`FileCaptureService`, new `FileSource.DOCTOR`; hash + classify per
  the existing capture path — `category_by_hash` reuses a known label, else
  `FileClassifier`), then submit a `TopicLine` with `file_id`/`file_kind` and an
  English marker text (`[file] {category}` — brain-facing, pinned in the contract test)
  through the SAME 3 s conductor. The brain's combined-ask protocol: derive the outcome
  first (GUESS-FIRST, §4.10); when both halves are missing — ONE combined question
  (recipient AND the outgoing words); one half known — ask only the other; caption/reply
  already carries everything → straight confirm proposal with the file attached. The
  vision glance makes the ask concrete («I see a CBC dated 12.07») — the capture-time
  classify result rides the marker line; a deep read happens only if the brain calls
  `read_case_file`-equivalent on the captured file (extend the tool to resolve a
  captured-but-unslotted doctor file by its files-row id).
- **No save-analysis tool for the doctor** (corpus: all 120 doctor uploads are argument
  screenshots of known materials) — a doctor file's outcome = relay or decision material only.
- **Brain rules (row 19):** no-reply contextual reference resolves against the STATE
  deviation/file list (41/yr); whole-pack requests pick the needed SUBSET (~5/yr);
  wrong-reply contradiction with unambiguous words → CORRECTED proposal immediately (the
  right file substituted, an explicit substitution line in the body, file attached);
  ambiguous (2+ fits) → one focused question. Live-thread anchors ride the probes, not
  the brain text.
- **ALWAYS SHOW THE FILE (row 20):** every file-grounded bot message carries the file(s)
  as a media group directly under it (§2 choice 3). Mechanics: on decision confirms the
  brain includes `evidence_file_nos` in `[[FACTS:]]`; the reply fate hook resolves nos →
  (file_id, kind) via the snapshot and posts the album (GroupSender `send_media_group`,
  now including video items — also fixes `propose_relay`'s preview posting videos as
  documents); album message ids stored on the proposal row (`payload.album_msg_ids`) so
  ✅-cleanup / supersede-cleanup delete them with the proposal, while the verdict record
  KEEPS its album (evidence stays).
- **Named relay header (row 21, R2):** `relay_preview_to_manager(name)` (RU verbatim in
  the verbatims memory) — the manager is
  already resolved at raise (`_require_assigned_manager`); reassignment window accepted
  (delivery re-resolves at press; no stamp exists anymore).

### 4.10 No-button questions + guess-first (f8b — rows 22–23)

- A brain question is a PLAIN reply: `_reply_keyboard` for observer surfaces returns NO
  keyboard on non-confirm replies (`_edit_cancel_keyboard` dies with its `[✏️][◀]` pair;
  DM surfaces keep cancel-only — G5 drift-lock re-pinned). CLARIFY fate rows keep being
  inserted (analytics; confidence=unsure) — a question is still a raise, just buttonless.
- Questions are permanent correspondence: observer non-confirm replies are NOT appended
  to `dialog_msg_ids` (nothing to retire, and ✅/◀ cleanup must not delete them). Only
  confirm proposals + their albums are tracked for cleanup. Multi-person synthesis
  questions post as plain NO-REPLY messages (short synthesis + the one question).
- **GUESS-THE-OUTCOME-FIRST (both group brains):** before asking anything, pull what is
  already there (file content, the anketa, the card, topic history) and derive the outcome so the
  human presses ONE ✅ instead of answering questions; at most ONE question, phrased so a
  single answer suffices; interrogation forbidden. Free bot text is plain human style —
  no forced icons, no ❓ prefixes (icons live only in the coded outcome line and existing
  glyphs). Brains get PRINCIPLES ONLY — zero canned phrases; examples only as data
  shapes. (Corpus anchors 700671 / 710643–46 / 721539 go into probes.)

### 4.11 Lab intake simplification (f8c — rows 24–28)

- **Silent reading (row 24):** `intake_batch` stops posting ⏳ anchors;
  `_LADDER_POOLS` + `ladder_stage` + the `on_stage` painting die (the `ToolContext.on_stage`
  seam itself stays for other consumers; intake passes None). Per file exactly ONE bot
  reply, posted onto the file when processing completes: analysis → the coded
  `FileVerdict` status line + the model's `seen_description` (the existing `file_reply`
  render — all 12 status lines stay CODE); non-analysis → the ask/confirm (row 27);
  doctor-bound silence never applies here (lab files always get their outcome reply). The QUEUED
  intermediate line goes SILENT (park without speech; the retrying poller repaints
  nothing until terminal); `download_retrying` and `dead_letter_line` STAY (human-action
  events). The poller's repaint path posts the outcome reply when a trail exists and the
  dead-letter line when attempts exhaust.
- **ONE quiet window (row 25):** `_QUIET_WINDOW_S` in `intake_batch` = import
  `QUIET_WINDOW_S` from `libs/flows/topic_turns.py` (3.0 s) — one debounce constant for
  messages AND files on both surfaces. The collector mechanics stay (recorded
  wrong-abstraction verdict: do NOT unify with the conductor — different durability
  substrate and unit).
- **Known-file reuse (row 26):** the intake's FIRST step after the journal row is a DB
  lookup — `by_telegram_file_id`, then `content_hash` after download — against the girl's
  OWN trail/slots: a hit on an already-processed file reuses the stored extraction (trail
  verdict + `seen_description`) with NO paid vision; the reply acknowledges the known
  file (existing `DUPLICATE` status line where the slot outcome is unchanged). The
  foreign-girl guard (`REJECTED_DUPLICATE_FOREIGN`) is untouched — recognize-and-reuse
  applies only to the SAME girl's legitimate re-sends. Doctor replies onto bot-delivered
  files are zero-vision by construction (§4.9); screenshots of known materials (different
  bytes) are caught by the glance, not the hash.
- **Non-analysis fork (row 27):** capture-time classify (existing `FileClassifier` +
  `category_by_hash` reuse) forks: `analysis_form` / `ultrasound_video` → the full
  per-file operator pipeline exactly as today; anything else LEAVES the per-file operator
  run and rides the DIALOG path — a file-marker `TopicLine` (the §4.9 shape) submitted to
  the topic conductor, so the OBSERVER raises the no-button combined ask or the straight
  confirm (recipient guessed from content — lab recipients: manager | doctor; missing
  both halves → one combined question; one half → ask only it; caption/reply complete →
  straight confirm proposal, file attached). Riding the dialog is what makes the
  standard supersede machinery fold later operator text into the hanging ask. Every glance verdict + the human's
  eventual outcome is logged as an eval pair (`lab_glance_evaluated` — registry row) —
  live accuracy for the improvement loop (§4.17-B item 5 survives).
- **Material-quality complaint + panel-gap invariant (row 28, brain):** quality
  criticism of delivered material (the live Dusbaeva-case complaint family) is a
  SIGNAL TO THE LAB → the doctor brain raises a lab-bound complaint relay
  (what is wrong + what is needed) WITH confirm, ALONGSIDE whatever else the message
  yields (typically the verdict) — multi-kind side-by-side is shipped; per-kind fates
  per §4.3. A doctor-visible panel GAP cannot occur by construction (dispatch only on
  COLLECTED); the brain rule: NEVER ask the manager to fetch an analysis — a perceived
  gap is OUR bug → say so and the error topic is paged by the humans' report path.

### 4.12 Lab General observer (f8c — rows 29–30)

Terminology (code-verified): "General" = the forum's renamed General thread
(`GENERAL_THREAD_ID = 1`; real updates arrive with `message_thread_id=None`, F-2A-1) —
titled by `BoardTemplates.board_topic_title()` in the lab group and
`DoctorBoardTemplates.board_topic_title()` in the doctor group. The DOCTOR group needs
NOTHING (no general discussion exists there by design). The LAB General thread flips
from deliver-only (C26) to the full observer MINUS girl-bound tools:

- **Fate hook ON:** the lab runner passes `build_reply_fate_hook` for the General branch
  too (contact_id=None — the repo and STATE lines are already NULL-topic-safe via
  `thread_id IS NOT DISTINCT FROM`), and `_with_observer_head` runs for the General
  place head. Silent default, no-button questions, deletion rules — identical to girl
  topics. No verdicts, no card writes (the lab brain's General rules already exclude
  them; re-pinned).
- **Presses:** the §4.1 lab operator gate covers General presses automatically (the
  confirm handler's girl-topic-only assertion is lifted; General confirms commit the
  relay path, not the sink-event path).
- **Recipient declaration (the lab surface has NO MCP tools):** a lab General relay
  confirm declares its recipient inside `[[FACTS:]]` (`recipient: "manager" | "doctor"`,
  validated through the §4.7 typed payload — an unknown value is a loud refusal, never a
  silent default); the press commit routes by it.
- **Relay execution (R4, owner-revised):** recipient=manager — a named DM to the ASKING
  manager, resolved from `delivered_refs` (`manager_msg` rows in this thread; the reply
  target first, else the latest sender); unresolvable → the raise-side check refuses
  with a directive to ask in words (the G7 pattern). recipient=doctor — delivered to
  the QUESTION'S ORIGIN: girl-bound (the answered ask arrived from a girl's doctor
  topic, resolved via `delivered_refs`) → a named message into HER doctor topic through
  the existing named-delivery seams; girl-less → a named message into the doctor
  group's board/General thread — now a legal delivery target (§3.1 R4; the
  guard already ignores bot-authored messages there, and the board bootstrap pin is
  untouched). Accepted residual: the doctor General thread is delivery-only — nothing
  observes a spoken reply there (§3.1 R4).
- **Files in General (row 30):** `TopicGroupGuard` passes an ALLOWED OPERATOR's files on
  the board/General thread through to the lab board router (today: deleted with a hint);
  a new general-file path runs the standard intake look WITHOUT slots: capture
  (contact_id=None) → known-file check → glance → the non-analysis fork of §4.11 (an
  analysis-looking file with no girl gets the ask too — there is no panel to slot it
  into, and §4.17-A11 says a General file can never be an analysis). Non-operator files
  stay deleted.

### 4.13 ONE CARD CORE (f8c — row 31)

Code-verified this session: `apps/lab/features/board/render.py` and
`apps/doctor/features/board/render.py` are structural twins — same function set
(`jump_link` · `short_name` · `topic_title` · `program_emoji` · `card_keyboard` ·
`_list_toggle_btn` · topic-button 🔵-callback→🟢-URL flip · `_SUPERGROUP_OFFSET` ·
`TITLE_MAX` · `PROGRAM_TOPIC_ICON`), same list-toggle + topic-jump button pair, same blue→green
semantics. Extract the shared core to NEW `libs/telegram/board_card.py` (beside
`colored_button` / `group_sender`): the pure geometry — deep-link builder, short-name,
title clamp/composition, the two-button keyboard assembly parameterized by
(labels, callback packs, style flags), the icon/emoji maps keyed by the shared program
literal. Surface flavor STAYS per app: language forcing, templates, callback classes,
glyph derivations (`status_glyph` vs `verdict_glyphs`), caption bodies. Plan MUST verify
identity line-by-line (popups, repaint mechanics, pinned anchor, post-sweep rebuild)
before extraction; the wrong-abstraction tripwire applies — any piece needing
per-surface branches inside the core stays per-surface. The potential pipeline's manager
cards are the rule-of-three third — NOT migrated in f8, only kept in mind for the core's
shape. Extraction proven by `/prove-pure-move` where the move is mechanical.

### 4.14 Probe-belt extensions + re-points (row 32 — each phase's Execute-end)

Re-points (f8a): probes 4/5/7 (press matrix — chief → None for all kinds in BOTH groups;
nurse decision-press → None; relay ✅/◀ author-only), probe 2 (brain tuning), probes 6/8
(stamps → deletion-after-✅). New probes, EACH anchored on a real `others/harvest` or
live-group situation (owner's standing rule — never stage a synthetic dialog where a
real one exists):
- named rights toasts on all three buttons (f8a);
- silent-group failure + retry alarm + press-error toast (f8a; harness kills the engine);
- deletion-after-✅ / verdict edit-in-place+pin (f8a);
- immediate keyboard-strip on supersede + the `outdated_toast` (f8a; thread 709513
  family);
- reply-onto-file cases 1–4 on the live thread ids (695591 / 698152-99001 family ·
  699074-699101 · 698206/716539/717009/719352/729882) + the case-5 corrected proposal
  (f8b);
- file-always-shown incl. a verdict basis album (f8b);
- bare-file combined ask (700673→700674 pair family) (f8b);
- LAB PARITY: silent-reading outcome reply · known-file reuse · guess-first · no-button questions
  · the quality-complaint + verdict pair · the lab-General observer (f8c);
- **the Dusbaeva Dilshoda live anchor** (LAB PARITY item 14; 3 turns, 17 h state-carry,
  verdict+complaint side-by-side, silent known-file delivery, screenshot-of-known-file
  recognition, amend/supersede) (f8c).
Every sweep reports per-turn wall seconds + names the conductor's 3 s debounce when
quoting production numbers (owner requirement).

### 4.15 Knowledge-sync inventory (row 33 — per phase gate)

- `docs/system/apps/doctor/observer.md` — press protocol, designated presser, deletion,
  failure handling, FAILED outcome, retry alarm/watchman, no-button questions, file
  albums, deliveries map.
- `docs/system/apps/doctor/verdict.md` — press gate split (voice vs press), edit-in-place
  commit chain.
- `docs/system/apps/lab/general-board.md` — silent intake, 3 s window, known-file reuse,
  General observer, operator button gate.
- `docs/system/libs/flows/topic-turns.md` — FAILED outcome, retry alarm, watchman
  heartbeat, General-slot note update.
- Logging registries (doctor + lab + libs) — new events (`topic_retry_*`,
  `observer_press_owner_refused`, `lab_glance_evaluated`, deletion events, watchman).
- Manager skill (`potential-track-b`) — only if manager-visible behaviour changes (the
  named DM relays and inbox are unchanged; expected: no touch — verify at each phase).
- Brains: `1-observer.md` + lab `CLAUDE.md` — per the §4.16 brain-authoring rule
  (English-only content; Plan drafts in English; Execute invokes `dev-ai-brain` first),
  belt-verified.
- `.claude/rules/timezone.md` — one row for the watchman's working-hours window (its
  keep-in-sync clause requires it; applied-sync exception).

### 4.16 Brain-authoring rule (ALL three phases — owner directive 2026-07-17)

Applies to EVERY task in any f8 phase that creates or edits brain content
(`ai/surfaces/doctor-operator/**`, `ai/surfaces/lab-operator/**`, shared
`ai/common/rules/**`) — rows 13, 19, 23, 28 and any brain touch that emerges later:
1. **The brain and its rules are ENGLISH-ONLY — zero Cyrillic** anywhere in the operator
   bundles: rule prose, examples, comments (pinned by
   `test_operator_brains_are_pure_english`). Display strings the brain must emit
   verbatim are never inlined as Russian text in a brain file — they are referenced as
   code enums / template symbols (the `SpeakerRole` pin pattern), and the code emits
   them.
2. **The PLAN drafts its brain-rule content in English only.** A plan (or a plan task
   body) carrying Russian brain text is a defect — reject at the plan self-verify.
3. **EXECUTE invokes the `dev-ai-brain` skill BEFORE editing any brain file** — every
   brain-touching task's DoD names the invocation, and the probe-belt re-run is the
   eval guard for the change.

## 5. Grill results (pre-mortem, design-grill mode)

«It is 3 months later and f8 failed — why?» — causes + dispositions:

1. **The voice/press split was missed and chief-authored rulings became unrecordable**
   (the tool refused the cited chief). Mitigated: §4.1 makes the split explicit with two
   named resolvers + a dedicated test re-point; probe 5 keeps a chief-authored
   repeat-entry recorded via the doctor's press.
2. **Silent groups + a dead retry alarm = invisible outage** (the old banner at least
   showed failure). Mitigated: first-failure page (0→1 transition), the watchman
   heartbeat (Redis, restart-safe), and the alarm probed with a killed engine (§4.14).
   Accepted residual: a paged failure the developers ignore has no in-group fallback —
   owner's explicit choice (detection duty is OURS).
3. **Deleting confirmations deletes the only record of WHAT was sent** when the relay
   text differed from the humans' words (brain-composed synthesis). Mitigated: the fate
   row keeps the full payload (`edit_diff` chain incl. final text) — the record moves
   from the pixel to the DB, which the owner's principle explicitly intends; the journal
   `doctor_message` event carries the delivered text for the girl's history.
4. **The no-button change strands an ask forever** (no ◀ to kill it; the human ignores
   the question). Mitigated: questions ARE permanent by design (real correspondence);
   the supersede machinery still folds later text; the 12 h sweep + `expire_pending_for_topic`
   close the fate row; nothing blocks the topic (group dialogs never content-block).
5. **Known-file reuse resurrects a WRONG stored extraction** (the first read was bad).
   Mitigated: reuse is scoped to the SAME girl's byte-identical re-sends and the reply
   still shows the stored outcome reply — a wrong one is as visible as it was the first time;
   the operator's typed correction path is unchanged.
6. **The card-core extraction quietly changes a pixel** (the twins were not 100%
   identical). Mitigated: Plan-stage line-by-line identity verification is a hard gate
   (§4.13); anything divergent stays per-surface; `/prove-pure-move` for the mechanical
   part; the wrong-abstraction tripwire recorded.
7. **The General relay resolves the WRONG asking manager** (two managers wrote
   interleaved). Mitigated: reply-target first; latest-sender only as fallback; the
   proposal preview NAMES the recipient (R2 header) so a wrong guess is visible before
   ✅; unresolvable → refuse-and-ask-in-words.
8. **Redis heartbeat lies after a deploy** (fresh process, old timestamp). Non-issue:
   the heartbeat only ever moves forward on completed turns; a deploy replays queues via
   `flush_pending_on_startup`, which completes turns and refreshes it.

Second pass against the pre-mortem fragility catalogue (stringly-typed contracts ·
invisible invariants · non-atomic compounds):
9. **New string vocabularies drift brain↔code↔DB** — `press_class` (`qa`|`instruction`),
   `presser_criterion` (`author_relay`|`doctor_decision`), `delivered_refs.kind`. Each is
   a `Literal`/`StrEnum` at the code boundary and the brain-facing ones are pinned in
   `test_brain_contract.py` exactly like `DecisionKind` (the §4.7 typed-payload models
   make an unknown value a loud parse failure, not a silent lab-route).
10. **Two cleanup-tracking homes** — proposal message ids live in the FSM
   (`dialog_msg_ids`) while the §4.9 evidence-album ids live on the row
   (`payload.album_msg_ids`); ✅/◀/supersede cleanup must read BOTH or albums leak as
   orphan messages. Mitigation: ONE cleanup helper owns both reads (Plan tasks it; a
   test deletes a superseded proposal and asserts its album died with it).
11. **A rejected-verdict confirm with an empty FACTS `evidence_file_nos` silently
   violates ALWAYS-SHOW-THE-FILE** (the album post is raise-side best-effort).
   Mitigation: the commit-side tool already refuses a rejected verdict without
   evidence (policy B), so the gap is only the raise-side preview; the §4.14 verdict-
   basis probe pins the album's presence, and the fate hook logs a WARNING when a
   decision confirm carries no nos while STATE deviations exist.

**Red team:** the biggest structural risk is f8a's RED wave (suite-pinned f7 behaviour):
mitigated by the hand-off gotcha rule — re-point pins deliberately in the same tasks as
the behaviour change, never weaken piecemeal. **Inversion:** guaranteed failure =
implementing the old §4.17-C smart buttons from the parent design — prevented by the §2
supersession record. **Prerequisite feasibility:** no owner-side or external setup is
required (bot admin rights already granted; no new cloud resources; migrations additive).

## 6. Self-review

Checked: no §3 row without a §4 home; every hand-off LOCKED item mapped (rights 1–9 →
§4.1/§4.14; FILE-REFERENCE 1–8 → §4.9/§2; LAB PARITY 1–14 → §4.9–§4.13; FAILURE 1–7 →
§4.5; DELETION 1–8 → §4.3/§4.4); the two owner-ordered fix bundles present (§4.6/§4.7);
supersessions recorded once with pointers (no contradictory restatements); phase
dependencies backward-only; no speculative abstraction (the deliveries map and card core
each have ≥2 concrete consumers at birth); conventions honored (StrEnum/frozen/Literal,
structlog event families named, DI provider-per-file, i18n via `_t`, additive
migrations, drift-lock re-points named). Fixed during review: the QUEUED-line silence
was initially left ambiguous (now explicit in §4.11); the lab owner-bypass scope
(messages stay, buttons refused) stated in §4.1.

Second review pass (owner-requested, 2026-07-17 evening): the doc was swept to ZERO
Cyrillic (`grep -c` = 0 — owner-fixed display verbatims moved to the conveyor-2 verbatims
memory and referenced by template symbol; phase tags latinized to f8a/f8b/f8c); the
stale normativity header (it still pointed at the pre-rename hand-off as the protocol
source) was inverted to "this design is the spec"; §4.16 added (brain content
English-only · Plan drafts in English · Execute invokes `dev-ai-brain`); three gaps
closed — the lab-side `[[FACTS:]]` recipient declaration for General relays (§4.12), the
non-analysis fork riding the DIALOG conductor rather than the per-file operator run
(§4.11 — this is what makes supersede work on hanging asks), and the multi-message
confirm-body edge for the edit-in-place record (§4.3).

## 7. Out of scope

See §1 «Out of scope» + the §2 supersession record. Additionally: no nightly
draft-cleanup (owner declined), no typing indicator (owner declined — do not re-propose),
no reaction marks, no lab-access-mcp (queued after conveyor-4), no changes to the DM
producer/normalizer surfaces beyond the shared-engine seams named here.

## New components/concepts

Probe run (scoped `--area apps/doctor --area apps/lab --area libs`):

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  [symbols] `current_lang` — libs/core/i18n.py:28
  [symbols] `detect_lang` — libs/core/i18n.py:14
  [registry] `libs.core.i18n` — Bilingual i18n helpers via ContextVar
  [symbols] `CallBotConfig` / `LabBindingConfig` / `Settings` — libs/core/config.py
  showing 7 of 1778 raw matches (no direct neighbour for: deliveries map, retry alarm,
  watchman, card core, designated presser, glance/known-file — those resolve to the
  catalog components named in the Reuse verdict instead)
== similar FEATURES ==
  general-board.md · logging-events registries · history-scoping.md (7 of 47 raw)
== duplicate families in your area ==
families in your area: 0 (repo total: 34)
```

New: `libs/flows/delivered_refs.py` (+ provider, mig `conduit/010`) ·
`libs/telegram/board_card.py` (extraction, not invention) · `TopicTurnConductor.retry_pending`
+ watchman job · `TurnOutcome.FAILED` · designated-presser columns (mig `conduit/009`) ·
`ObserverTemplates.press_owner_toast` / `.outdated_toast` / named
`relay_preview_to_manager(name)`. Everything else extends the catalog components cited
in the Reuse verdict.
