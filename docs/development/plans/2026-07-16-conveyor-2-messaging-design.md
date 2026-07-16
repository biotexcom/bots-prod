# conveyor-2-messaging (f7) — design: the silent observer

> Phase design for f7 of the Conveyor-2 map (parent: `2026-07-09-conveyor-2-doctor-design.md`
> §4.23-A row f7). Built on the OWNER-LOCKED observer protocol in the phase hand-off
> (`docs/development/handoff/conveyor-2-messaging.md`, seeded 2026-07-16) — those decisions are
> restated here only where the design adds mechanics; they are never re-litigated.
> **LANGUAGE GUARD** (owner 2026-07-16, tightened same day): this doc is 100% English — ZERO
> Cyrillic. Display strings are referenced by template SYMBOL only (§4.15); their exact RU/UZ
> verbatims live in project memory `project-conveyor2-f7-observer-verbatims`; corpus quotes are
> referenced by message id; verdict/decision kinds by code enum. The Plan and Execute keep this
> discipline — never copy a display string into a plan step, an enum, a payload key, or a brain
> rule.

## Parent-design AMENDMENT (recorded per hand-off instruction)

The owner's 2026-07-16 redesign supersedes parts of the parent design:
- **§4.13 dialog-composer flow** — the bot-led interrogation UX (prompt/stub messages, dialog
  turns the brain leads) is DEAD. The brain becomes a silent observer that raises proposals. The
  §4.13 TOOLS (`record_response`, `read_case_file`, the file-number discipline) SURVIVE.
- **§4.7 verdict flow, states 1–3** — the verdict-kind buttons on the topic card and the
  `chosen_kind` tap hook are REMOVED; the kind is classified from the team's words alone.
  State 4 (collapsed after commit), the pin, glyphs, repaint and heal survive unchanged.
- **§4.17-A1/A2** — the sender-side `[✅ ✏️ ◀]` confirm of a typed relay is replaced by the
  proposal mechanism (same three buttons, but raised by the observer, not by a bot-led dialog);
  answer detection (A2) survives as an observer duty.
- **f6 T15 stale-confirm machinery** (pre-check + `SYNTHETIC_CONFIRM_PRESS` re-queue + drop-guard)
  — superseded by locked rule 5 («confirm always commits what is on screen»).
- Note for f8's Design (already in the hand-off): the observer model likely shrinks §4.17-C.

## 1. Problem

**Context.** The doctor/lab group surfaces currently run a bot-led dialog: the brain replies to
messages, presents confirm screens, and the doctor chooses a verdict kind with buttons. The owner
re-designed the interaction (2026-07-16): the team writes in the girl's topic exactly as in the
real clinic group; the brain reads everything, stays silent, and raises ONLY business proposals
carrying the standard three buttons. Cross-party messaging (doctor↔manager↔lab relays + the
manager inbox — the original f7 core) is delivered through that same proposal mechanism. Every
raise persists its fate for analytics and the brain-improvement loop.

**Decision drivers.** (1) Zero behaviour change for the humans' own writing habits — the group
reads like the old clinic group; (2) reuse of the shipped f5/f5a/f6 substrate (conductor, engine,
D5 locks, commit chain); (3) speed — debounce + ONE Sonnet 5 turn per burst (owner decision Q1,
2026-07-16); (4) auditability — every raise has a fate row; (5) ≤16 Plan tasks or an owner
re-slice.

**Success criteria.** The 10-probe real-dialog test (§4.16) is green on real corpus threads: zero
raises on ordinary chatter, exactly-once correctly-classified raises on decision threads, relays
delivered with resolved files and quoted answers, rights matrix enforced on ✅, every probe's fate
row lands correctly.

**Out of scope.** See §7.

## 2. Decision

**Fork A — how the observer rides the machinery.** (a) Reuse the f5a conductor + `brain_dialog`
engine with observer semantics mapped onto the EXISTING whole-line markers; (b) build a separate
observer engine. **Chosen: (a)** — dominant criterion: the conductor (queue, debounce, FIFO,
rebuild, capture) is exactly the listening substrate the protocol names, and the marker family
already expresses the three observer outcomes: `[[SILENT: …]]` = stay silent (the default),
`[[CONFIRM]]` = confident proposal (3 buttons), plain body = unsure raise / clarify question
(edit+cancel, physically unconfirmable). One new engine seam and one keyboard variant close the
gap (§4.2). (b) would duplicate a reviewed, mutation-proven subsystem.

**Fork B — what happens on ✅.** (i) Keep the f5 shape for DECISIONS — a `CONFIRMED` model turn
that calls the write tool (all code invariants + the B1 cited-author check run inside the tool);
(ii) pure-code execution from a stashed payload. **Chosen: split by kind** — decisions keep (i)
(reuses the entire proven invariant chain; a decision is rare, so the extra model turn is cheap);
relays get (ii) (the proposal already previews the EXACT outgoing text + resolved files, so ✅ is
a deterministic send — instant, free, and the lab's `_commit_lab_verdict` precedent). Reason over
matrix: two options, one dominant criterion each (invariant reuse vs. speed+determinism).

**Reuse verdict:** extend existing components — `libs.flows.topic_turns` (conductor substrate,
consumed as-is; one new `run_exclusive` method) + `libs.flows.brain_dialog` (engine: keyboard
variant + `on_reply_posted` seam) + `libs.llm.capture` stack (capture unchanged) +
`libs.telegram.group_sender` (all proposal edits/stamps ride it) + `libs.core.uzbek_latin`
(lab-facing halves) + `apps.doctor.services.verdict_rights` (generalized to the decision matrix);
build new (no catalog neighbour — a proposal-fate persistence concept does not exist in the
catalog; modelled on the `libs.llm.capture.repo` pattern): `libs/flows/observer_proposals.py`
+ its provider + migration.

## New components/concepts

Reuse-probe runs (dry-3 gate), 2026-07-16, `--area apps/doctor --area apps/lab --area libs/flows
--area apps/potential` and `--area libs --area apps/doctor --area apps/lab`:

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==  [registry] libs.core.i18n · [symbols] CallBotConfig/LabBindingConfig/
REPO_ROOT/Settings/get_settings · [registry] libs.core.config   (generic config matches only —
nothing close to a proposal/fate/rights concept)  showing 7 of 1651 raw matches
== similar FEATURES ==  advisor history scoping · logging registries · redis-keys …  (no feature
doc covers proposal fate persistence)  showing 7 of 52 raw matches
== duplicate families in your area: 0 (repo total: 34)
```

The probe surfaced no true neighbours; the real neighbours were found by reading ALL `dry`
cards (`cards-libs.md`, `cards-lab.md`) + `docs/system/dry-registry.md`: `libs.flows.topic_turns`,
`libs.flows.brain_dialog`, `libs.llm.capture.{model,repo,recorder}`, `libs.providers.*`,
`libs.telegram.group_sender`, `libs.telegram.direct_address`, `apps.lab.features.board.card_ops`.
New public symbols follow the glossary shapes: `resolve_decision_actor` (guard/validate),
`build_observer_state_lines` (build a surface), `stamp_for_recipient` (map value→value).

New components this phase introduces:
1. `libs/flows/observer_proposals.py` — `ObserverProposalKind`/`ProposalFate` vocabularies, the
   `observer_proposals` repo (asyncpg), sent-stamp/supersede helpers. New module (ladder: shared
   by `apps/doctor` + `apps/lab` → `libs/` is mandatory, PLACE rule 2).
2. `libs/providers/observer_proposals.py` — APP-scope DI provider, MANUALLY added to
   `get_libs_providers()` (DI §6).
3. `db/migrations/conduit/007_observer_proposals.sql` — ops/analytics data of BOTH surfaces →
   the conduit namespace (the `llm_usage`/`brain_dialogs` precedent; owner approved placement
   2026-07-16).
4. `apps/doctor/services/decision_rights.py` — the decision matrix (extends, not replaces,
   `verdict_rights.resolve_verdict_actor`).
5. Two new MCP tools on `Surface.DOCTOR_OPERATOR`: `propose_relay`, `record_decision`; plus
   `read_case_file` (parent §4.13, placed in this phase by the map).

## 3. Changes — overview (owner-approved 2026-07-16, 16 items)

| № | What changes | Where (primary files) |
|---|---|---|
| 1 | Doctor brain → silent observer (rules rewrite; kind classification WITHOUT buttons; justification policy B) | `ai/surfaces/doctor-operator/CLAUDE.md`, `.claude/rules/1-verdict.md` → `1-observer.md` |
| 2 | Engine: observer keyboard variant + `on_reply_posted` seam + sent-stamp + supersede | `libs/flows/brain_dialog.py`, `libs/flows/observer_proposals.py` |
| 3 | `propose_relay` MCP tool (relay proposal with file_no-resolved attachments) | `apps/doctor/mcp_tools.py` |
| 4 | `read_case_file` MCP tool (deep read of a stored case file) | `apps/doctor/mcp_tools.py`, `libs/vision/*` |
| 5 | Decision ✅ path: rights-matrix press gate + commit-what-is-on-screen (T15 removal) | `apps/doctor/features/dialog/handlers.py`, `libs/flows/topic_turns.py`, `apps/doctor/services/decision_rights.py` |
| 6 | `record_decision` MCP tool: repeat-entry + program-switch decisions | `apps/doctor/mcp_tools.py`, `apps/potential/models/enums.py`, `apps/potential/adapters/doctor_sink.py` |
| 7 | Kind-dependent invariants (motivation + evidence mandatory ONLY on `rejected`) | `apps/doctor/mcp_tools.py`, `libs/doctor_link/__init__.py`, consumers |
| 8 | `observer_proposals` fate table + repo + provider + fate writes everywhere | `db/migrations/conduit/007_*.sql`, `libs/flows/observer_proposals.py`, `libs/providers/observer_proposals.py` |
| 9 | Dead-code sweep: verdict-kind buttons, `edit_hint`/`confirm_stale` toasts, `SYNTHETIC_CONFIRM_PRESS` | `apps/doctor/features/board/*`, `apps/{doctor,lab}/features/dialog/*`, `libs/flows/topic_turns.py` |
| 10 | Relay doctor→manager: `doctor_message` event + 💬 badges + manager inbox items | `apps/potential/services/track_state/fold.py`, render/handlers of potential_pipeline, `apps/potential/models/enums.py` |
| 11 | Relay manager→doctor: normalizer routing + named message into the doctor topic | `apps/potential/mcp_producer_tools.py`, `ai/surfaces/potential-normalizer/*`, doctor delivery |
| 12 | Relay doctor↔lab: translation + delivery + native quote of answers | doctor/lab dialog adapters, `libs/telegram/group_sender.py` use sites |
| 13 | Voice transcription (Gemini) + captioned files as topic lines | `apps/doctor/features/dialog/handlers.py`, `libs/vision/*`, `libs/flows/topic_turns.py` (TopicLine additive fields) |
| 14 | Lab under the same comb: proposal-styled confirms, unsure raises; board buttons untouched | `apps/lab/features/dialog/*` |
| 15 | Carried bugs: №1 duty-scoped plan stamp (+5 bundled refactors); №3 `doctor2_rejected` popup | `apps/potential/services/track_state/verdict_plan.py`, `mcp_producer_tools.py`, `verdict_treatment_flow.py`, `services/program_age_block.py`, templates |
| 16 | End-of-phase REAL-DIALOG test (10 probes) — LAST Execute task | `others/acceptance/conveyor-2/observer/` |

Task-budget note (owner-acknowledged): if Plan exceeds the ≤16 cap, the natural re-slice seam is
f7 = items 1–9+15 (observer + decisions + fate + bugs), f7a = items 10–14 (relays + inbox +
voice). The owner decides at Plan.

## 4. Detail

### 4.1. The observer brain (doctor surface)

Follows `dev-ai-brain` path 2 (larger-brain rewrite): this section pins the decisions PER FILE;
verbatim prose is phrased at Execute under the eval guard (§4.16 probes + a baseline (before) snapshot run on
the OLD brain before any edit). Single-tier **Sonnet 5** (owner decision Q1, 2026-07-16 — the
two-tier idea was examined and rejected; `build_doctor_operator_config` keeps `MODEL_SONNET`).

**`CLAUDE.md` (rewrite, house structure kept):**
- *Role*: the silent observer of a partner doctor's group. The team talks to each other; the
  brain reads every batch and stays out of the conversation. It speaks ONLY by raising a
  proposal. Three jobs in order: (1) recognize FINAL decisions voiced by a rights holder and
  propose recording them; (2) recognize content that must reach another party and propose the
  relay; (3) answer direct questions addressed to the bot (existing `is_direct_address` urgent
  path) — still as its one reply type.
- *Input blocks*: PLACE / ROLE / HISTORY / STATE / INPUT unchanged in shape. STATE loses the
  `chosen_kind` line (buttons die) and GAINS three code-composed lines (§4.2): `pending
  proposal:` (the topic's undecided proposal, if any), `open questions:` (outgoing questions not
  yet answered — from the fate rows' relay effect), `recent relays:` (last N sent relays — the
  dedup source; locked rule 12's guard is THIS line, not the visible stamp alone).
- *Output discipline* — the reply is exactly ONE of: `[[SILENT: <reason>]]` (the default — most
  turns); a clarify raise (plain body — one focused question; the engine renders edit+cancel, no
  confirm, per locked rule 3); a decision proposal (confirm screen ending `[[CONFIRM]]`, carrying
  one `[[TOAST: …]]` line and one `[[FACTS: {json}]]` machine line — §4.5); or a
  relay raise, performed by CALLING `propose_relay` and then replying `[[SILENT: proposal
  posted]]`. Never a conversational reply, never a prompt, never a stub.
- *When to raise a decision* — only when the decision is FINAL and voiced by a holder of the
  right for THAT decision kind per the matrix (§4.5): conditional formulations (corpus: 95
  `conditional_verdict` cases) are NOT final; fragments accumulate across messages/batches until
  the final word lands (self-reply chains 759305→759310); a kind genuinely unclear → the one
  fixed clarify question (existing wording contract in `1-verdict.md`, kept). The «never stay
  silent on a duty-holder's message while the girl awaits a verdict and the message plausibly
  bears on her» rule survives, re-anchored on words instead of the button hook.
- *Justification policy B (owner FINAL 2026-07-16)* — ask «why» exactly once and only for
  `rejected` and program-switch; `approved`/`cure_first`/repeat-entry record as voiced, empty
  motivation valid; the plan remains mandatory for `cure_first` (closing-step rule unchanged); a
  doctor-driven donor-try switch after a `rejected` verdict NEVER re-asks — the verdict's
  motivation satisfies both (§4.6).
- *Evidence mirror B (owner 2026-07-16)* — evidence file numbers are demanded only on
  `rejected`; on other kinds they are recorded when voiced/confirmed, else empty.
- *Language* — unchanged (RU replies, Ukrainian understood, `text_uz` Latin-guarded).

**`1-verdict.md` → `1-observer.md` (rename + rewrite):** keeps verbatim-intent: the ladder depths,
executability drill (three step forms), evidence pointing from STATE deviations, cure-first
closing step, re-pronouncing, donor-try-after-reject block, the batched `#id` citation discipline
and the `REBUILD:` preamble semantics. Removes: button-hook references (`chosen_kind`), the
`SYNTHETIC_CONFIRM_PRESS` paragraph (dies with T15 — its drift-lock pin is removed in the same
change, per the hand-off's LOCKED note). Adds: the decision-rights matrix table (English enum
values, byte-matched to `DecisionKind`/`SpeakerRole` — pinned in `test_brain_contract.py`), the
relay duty (when something must reach the manager/lab; how to reference files by NUMBER; when to
call `read_case_file`), the proposal-dedup rule (check `recent relays:`/`open questions:` STATE
lines before proposing a repeat), and the amended-proposal duty (locked rule 5: a late material
message → raise an AMENDED proposal; when the late word is the chief doctor's but the conclusion
is the doctor's, the merged text goes to the DOCTOR for the confirming press).

**Shared rules** (`conductor.md`, `messaging.md`, `dialog-output.md`, `refusal-tone.md`) —
included as-is, unchanged. The lab brain gets a matching but smaller edit (§4.14).

### 4.2. Engine additions (`libs/flows/brain_dialog.py` + `libs/flows/observer_proposals.py`)

- **Keyboard variant.** New field `BrainTurnDeps.observer: bool = False`. When True, a
  non-confirm, non-silent reply gets `[✏️][◀]` (edit + cancel) instead of today's cancel-only —
  locked rule 3's unconfirmable low-confidence raise. Default False keeps every DM surface
  byte-identical (grill G5); both group runners pass `observer=True`. `✏️` press semantics: the
  toast is REMOVED (owner inventory, locked rule 11) — `CallbackAnswerMiddleware(pre=True)`
  auto-answers silently; a typed correction remains the edit (A4 keyboard retirement unchanged).
- **`on_reply_posted` seam.** Optional `BrainTurnDeps.on_reply_posted: Callable` invoked by
  `_turn_task_body` after a posted reply with `(body, is_confirm, facts_raw, msg_ids)`. The
  doctor/lab runners use it to (a) insert the fate row for decision/clarify raises (relay raises
  insert inside `propose_relay`), (b) stash `pending_proposal_id` in the topic FSM, (c) supersede
  the previous pending row of the same kind (§4.8). None (default) = today's behaviour.
- **Sent-stamp helper** (`observer_proposals.py::append_sent_stamp`): edits the proposal message
  via `GroupSender` — appends the `proposal_sent_stamp(recipient_name)` template line (§4.15) at
  the bottom and strips the keyboard. Edit failures are logged (WARNING) and tolerated: the DB
  fate row is the truth; the brain's dedup reads STATE, not the pixel (grill G9).
- **Supersede helper**: marks the old row `superseded` (+`superseded_by`), strips its keyboard
  (suppressed Telegram errors). Subject identity (hand-off edge 3): one pending proposal per
  `(topic, kind)` — a new raise of the same kind supersedes the previous pending one; different
  kinds may be pending simultaneously (a relay awaiting ✅ + a later verdict proposal coexist).
- **STATE lines** (`build_observer_state_lines` in `observer_proposals.py`, called from
  `apps/doctor/services/verdict_context.py::build_verdict_state` and the lab prompt composer):
  `pending proposal:` / `open questions:` / `recent relays:` composed from the proposals repo
  (pending rows + relay effects with `answered_at IS NULL` + last 5 confirmed relays).

### 4.3. `propose_relay` MCP tool (DOCTOR_OPERATOR)

Schema: `recipient` (`'manager'`|`'lab'`), `text` (the outgoing text in the recipient's language
— composition/translation is the brain's own work per `messaging.md`), `text_ru` (the RU mirror
shown in the doctor-topic preview when recipient='lab'; equals `text` for 'manager'),
`file_nos: int[]` (may be empty), `answer_to_open_question: bool` (+ the open question's proposal
row id from STATE when answering — locked rule 7's quote anchor).

Behaviour (NOT confirm-gated — it CREATES the confirm surface): resolve `file_nos` through the
case snapshot exactly like `record_response` invariant 6 (unknown number → refusal naming the
valid range); resolve the recipient NOW (manager = the girl's `assigned_to`; none → refusal
`no assigned manager — ask in words` so the brain raises a clarify instead, grill G7); insert the
fate row (kind=`relay_out`, confidence=`confident`, payload = text/text_ru/file_nos/recipient/
answer anchor); post the PROPOSAL message into the doctor topic via `GroupSender`: the preview
body (RU: recipient line + exact outgoing text + the UZ block when recipient='lab') with the
resolved files ATTACHED (locked rule 9 — a wrong guess is visible before ✅), keyboard
`[✅][✏️][◀]`; update the row's `proposal_msg_id`; stash `pending_proposal_id`. The tool answers
the brain `proposed: id=N` — the brain then replies `[[SILENT: proposal posted]]`.

On ✅ (pure code, §4.5 path b): re-send files by `file_id` + deliver the text per composition
rules (locked rule 8: text + 1 file = one captioned message; text + N files = one album with the
caption; caption > 1024 chars → text message then the album — the `_CAPTION_MAX` precedent);
when answering an open question, the delivery is a native Telegram REPLY (`reply_parameters`) to
the stored anchor message; then `doctor_message`/`lab_message` event (§4.10/§4.12), fate
`confirmed`, stamp, strip.

### 4.4. `read_case_file` MCP tool (DOCTOR_OPERATOR; parent §4.13 verbatim intent)

Schema: `file_no: int`, `prompt: str`. Resolves the number via the snapshot's `file_refs` →
`file_id` → `libs/files` row (`gs_uri`). Vision read: Gemini straight from `gs://` (Vertex
native); Claude fallback downloads GCS bytes (both existing `VisionReader` paths). Refusals name
the valid range (F-Z8a). Surface-gated to DOCTOR_OPERATOR only for now (the parent grants it to
lab/manager later — YAGNI until they need it). The brain rule (§4.1) frames it as the deep read
for the unforeseen; STATE deviations stay the 95% path.

### 4.5. Decision ✅ path — the rights matrix and commit-what-is-on-screen

**Decision-rights matrix (owner FINAL 2026-07-16, per person):** group 1 — chief doctor: verdict
✅ / repeat-entry ✅ / program-switch ✅; doctor: ✅ / ✅ / ✅; nurse: ❌ / ✅ / ❌. Group 2 — the
doctor only, for all three kinds; everyone else ❌. Enforced in BOTH layers: the brain (whose
words COUNT — a nurse voicing an approval is opinion; her repeat-entry ruling is a decision) and
the code press-gate + cited-author check.

**Code:** new `apps/doctor/services/decision_rights.py` — `DecisionKind` StrEnum (`verdict` ·
`repeat_entry` · `program_switch`) + `resolve_decision_actor(registry, repo, *, kind, tg_group_id,
group_db_id, telegram_id)` returning the same `VerdictActor` sum type. Group 2 is recognized by
the case's routed duty (`donor_verdict`) — there `ChiefDoctorActor` and `NurseActor` resolve to
None for every kind. `verdict_rights.resolve_verdict_actor` becomes the `kind=verdict` slice
(`repeat_flag` dies with it — the nurse's repeat right is now the `repeat_entry` matrix row, and
`_REPEAT_FLAG` in `mcp_tools.py` is deleted). Wrong-role press → self-dismissing toast
(`TopicGroupTemplates.no_access`, middleware.md §5) + fate row `wrong_role_presses` increment.

**Press flow (replaces the T15 machinery, locked rule 5):**
1. Handler resolves the pending proposal row (FSM `pending_proposal_id`, fallback: latest pending
   row for the topic). Row missing/not-pending → the pressed keyboard is stale (superseded race)
   → strip + log `observer_confirm_stale_row` (INFO), nothing commits.
2. Rights gate by the row's decision kind (matrix above). Refused → toast, counter, return.
3. Flash the brain-precomposed `[[TOAST:]]` (locked rule 6; code fallback `FlowPrompts.
   brain_doing`), strip nothing yet (strip-on-success, grill G7).
4. Spawn a supervised task via new `TopicTurnConductor.run_exclusive(key, coro_factory)` —
   AWAITS the topic lock (unlike `submit_exclusive`'s try-acquire): a turn in flight finishes
   first, then the press executes. A message landing in the same second neither blocks nor voids
   the press; the observer reads it next turn and raises an AMENDED proposal that supersedes
   (locked rule 5). Corpus proportionality: chief-doctor interjections during confirm = 0
   occurrences in 7 months — no further machinery.
5. Execute by kind: **relay** → pure code from the row payload (§4.3); **decision** → the f5
   `confirm_turn` shape: a `CONFIRMED` model turn with `ToolContext(confirmed=True,
   speakers=…)`; the tool (`record_response`/`record_decision`/`record_donor_answer`) enforces
   invariants + B1 cited-author; `outcome_ok` = the tool's committed signal; on success the f5
   commit chain runs unchanged (post+pin the conclusion, drafts cleanup, repaint, snapshot,
   case event) plus fate `confirmed`/`edited_confirmed` (+`edit_diff` when the committed payload
   differs from the FIRST proposal of that subject — computed from the superseded chain), stamp
   (decisions need no stamp — the pinned conclusion is the trace; keyboard strip only).
6. ◀ cancel → drafts deleted as today, fate `cancelled` (+actor).

**Deleted with T15:** `try_begin_exclusive`, `SYNTHETIC_CONFIRM_PRESS` (+ its brain paragraphs +
drift-lock pin), the doctor runner drop-guard, both `_confirm_stale` closures, both
`confirm_stale` templates, the `submit_exclusive` queue-size pre-checks in both confirm bodies.
`submit_exclusive` itself is replaced by `run_exclusive` at its two call sites and removed.

**`[[FACTS:]]` on decision proposals:** the confirm screen carries a machine line
`{kind: 'verdict'|'repeat_entry'|'program_switch', decision: …}` — code stashes it (existing
`confirm_facts`) and writes it into the fate row's `payload` at raise time, so the fate table
knows WHAT was proposed even if never confirmed.

### 4.6. `record_decision` MCP tool (DOCTOR_OPERATOR, confirm-gated)

Schema: `kind` (`'repeat_entry'`|`'program_switch'`), `authorized_by_message_id` (B1 citation),
per kind: repeat_entry → `answer` (`'yes'`|`'no'`|`'when'`), `when_date` (ISO, required iff
`answer='when'`), `note` (optional verbatim); program_switch → `program` (the existing program
enum), `motivation` (REQUIRED — policy B).

Rights: the cited author resolved via `resolve_decision_actor(kind=…)`. Writes through
`CandidateDoctorSink` extensions (the reverse port gains two methods; `apps/potential/adapters/
doctor_sink.py` implements):
- `repeat_entry` → NEW `EventType.REPEAT_ENTRY_DECISION`, payload `{answer, when_date, note,
  case_id, round_no, clinician_id, clinician_kind}`. Readers checklist (§4.11 K-1 rule),
  registered MINIMALLY this phase: advisor HISTORY renderer line + `_DOCTOR_EVENTS` scope;
  `detailed_rows`/`summary_tables` explicitly ignore it; folds no-op. The manager-CARD render of
  repeat entries is DEFERRED to f9 (its map row keeps repeat entries; hand-off edge 11 allows
  exactly this split — recorded so f9 does not duplicate the event).
- `program_switch` → the existing `EventType.PROGRAM_SWITCHED` with `decided_by='doctor'` and a
  NEW additive `motivation` payload key (safe per database.md §20; today the payload has none).
  `donor_switch_after_reject` and every existing reader keep working unchanged.
- The doctor-driven donor-try after a reject KEEPS its dedicated `record_donor_answer` tool and
  flow (f6) — the observer proposes it as before; NO double-ask of «why»: the brain rule (§4.1)
  reuses the rejected verdict's mandatory motivation; `record_decision(kind='program_switch')` is
  for switches OUTSIDE that flow (e.g. voiced without a prior reject in the same round).

### 4.7. Kind-dependent invariants (locked item 16 + owner Q3)

- `apps/doctor/mcp_tools.py::_check_substance`: `motivation` required iff `kind == rejected`;
  `evidence_file_nos` non-empty required iff `kind == rejected` (owner Q3: mirror B). Provided
  values are still validated (unknown file_no refusal unchanged). `reason_code` stays required on
  all kinds (closed dict, analytics key — unchanged).
- `libs/doctor_link/__init__.py::DoctorVerdictRecord.__post_init__`: same conditioning; the
  ids↔nos length match still enforced whenever non-empty.
- Consumers tolerate empty motivation/evidence on `approved`/`cure_first`: the f6 fold reason
  line and advisor HISTORY render no reason line when empty; `_build_supplement` is fed by the
  `rejected` verdict whose motivation stays mandatory — content preserved.
- Brain rules rewritten to the policy table (§4.1). Probe 10 (§4.16) is the behavioural gate.

### 4.8. The fate table (`observer_proposals`) — locked item 15, spec → schema

`db/migrations/conduit/007_observer_proposals.sql` (namespace `conduit` — ops data of both
surfaces, the `llm_usage`/`brain_dialogs` precedent; owner approved 2026-07-16):

```sql
CREATE TABLE IF NOT EXISTS call_bot.observer_proposals (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  contact_id    bigint,                -- no FK: analytics outlives the contact (llm_usage precedent)
  surface       text NOT NULL,         -- 'doctor_1st' | 'doctor_2nd' | 'lab'
  chat_id       bigint NOT NULL,
  thread_id     bigint,
  kind          text NOT NULL,         -- 'relay_out'|'verdict'|'repeat_entry'|'program_switch'|'clarify'
  confidence    text NOT NULL,         -- 'confident'|'unsure' (drove the confirm-button presence)
  summary       text NOT NULL,         -- human one-liner composed at propose time (HITL practice)
  payload       jsonb NOT NULL DEFAULT '{}',   -- outgoing text(s), file_nos, recipient, decision facts
  trigger_span  jsonb NOT NULL DEFAULT '{}',   -- observed message-id window (brain_fixture replay)
  brain_version text NOT NULL,         -- git sha of the brain rules at boot
  model         text NOT NULL,
  proposal_msg_id bigint,
  fate          text,                  -- NULL=pending | 'confirmed'|'edited_confirmed'|'cancelled'
                                       --   |'superseded'|'expired'
  fate_at       timestamptz,
  fate_actor_id bigint,
  fate_actor_role text,
  edit_diff     jsonb,
  superseded_by bigint REFERENCES call_bot.observer_proposals(id),
  wrong_role_presses int NOT NULL DEFAULT 0,
  effect_event_id bigint,              -- the produced candidate_events row (decisions)
  relay         jsonb,                 -- sent msg ids, recipient, sent_at, answered_at, answer msg id
  created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX … (contact_id, created_at DESC) / (fate) / (kind, fate) / (brain_version);
```

Repo (`libs/flows/observer_proposals.py`): `insert_raise` (returns id, called BEFORE posting so
`proposal_msg_id` back-fills after — insert failure logs ERROR to the topic and the proposal is
STILL posted, human first; documented residual: that raise's fate is unrecordable, grill G4),
`set_msg_id`, `set_fate`, `mark_superseded`, `record_relay_sent/answered`, `bump_wrong_role`,
`pending_for_topic`, `state_lines_for` (§4.2). `brain_version` computed once at APP scope (git
sha of `ai/` at boot; fallback `unknown`). Expiry: the doctor 12 h topic sweep and the lab 24 h
sweep mark the swept topic's pending rows `expired` (one repo call from each sweep).

Free derivatives stay QUERIES (documented in the system spec, not built): inbox = relays with
`relay->>'answered_at' IS NULL`; brain scorecard = fate counts per `brain_version`; misses =
decisions in `candidate_events` with no matching proposal; the three latencies from
`created_at`/`fate_at`/relay stamps.

### 4.9. Dead-code sweep — the exact list (locked item 11)

- Verdict-kind buttons: `apps/doctor/features/board/render.py::ensure_verdict_keyboard` states
  1–2 (four kind buttons + `pending_choice` confirm row) and `kind_for_choice`;
  `handlers.py::on_verdict_choose/on_verdict_back/on_verdict_confirm`; the kind/confirm labels in
  `board/templates.py`; the `kind_chosen` case-event write. `CaseRound.chosen_kind` FIELD stays
  (persisted snapshots carry it; database.md §19 read-both) — writers die. The anchor keyboard
  renders only the committed/none states; `verdict_tail`/`verdict_glyphs`/pin/heal survive.
- T15 machinery: `SYNTHETIC_CONFIRM_PRESS` + runner drop-guard + `_confirm_stale` closures (both
  surfaces) + `try_begin_exclusive` + the pre-toast pre-checks + the brain paragraphs + the
  dev-ai-brain drift-lock pin + the `topic-turns.md` spec row — all in the SAME change.
- Toast inventory (owner re-check 2026-07-16): doctor `edit_hint`
  (`apps/doctor/features/dialog/templates.py:17`, call site `handlers.py:167`) + doctor
  `confirm_stale`; lab `edit_hint` (`templates.py:14`, call sites `handlers.py:162` + `:225`) +
  lab `confirm_stale`. The `handlers.py:162` empty-body guard keeps its early return, minus the
  toast. What survives: brain-composed `[[TOAST:]]`, the rights-refusal toast, manager-card gate
  popups, `LabDialogTemplates.commit_failed`.
- Drift-lock repoints in the same tasks: `tests/apps/doctor/test_brain_contract.py`
  (SYNTHETIC pin out, matrix-enum pin in), `tests/libs/flows/test_topic_turns.py`
  (`try_begin_exclusive` cases → `run_exclusive`), every test greping the deleted templates.
  Plan rule: `grep -rn` each deleted symbol repo-wide and task every reference site.

### 4.10. Relay doctor→manager + the manager inbox (§4.9 / §4.11 / §4.15-7)

- On ✅ of a `recipient='manager'` relay: resolve `assigned_to` AGAIN at send time (hand-off edge
  5; changed manager → the current one wins; none → visible failure note appended to the
  proposal + ERROR log, buttons stay so a retry is possible after assignment). Deliver into the
  manager's bot DM: a named message (`observer_named_message` template: sender name + role) with
  files per composition rules. Write `EventType.DOCTOR_MESSAGE` (NEW enum member; §4.11 payload:
  `direction='doctor'`, `section='doctor'`, `case_id`, `doctor_id`, `text_ru`, `file_ids`,
  `topic_message_id` = the proposal msg id in the doctor topic — the answer-quote anchor,
  `group_key` = the proposal row id). One relay proposal = one `group_key` = ONE inbox item —
  this IS §4.9-3's «one reaction = one item», decided at raise time by the observer (two
  questions in one message → the brain raises two relay proposals). No extra brain markers
  needed; §4.15-7's assembly duty is satisfied structurally.
- Badges: `compute_unseen_lab_msgs` gains a sibling branch counting `DOCTOR_MESSAGE
  (direction='doctor', section='doctor')` vs `PARTNER_MESSAGES_SEEN(section='doctor')` (the fold
  is already section-parameterized). Render sites (§4.9-1): list row, submenu aggregate, the 🥼
  stage button, the tab total — each adds the doctor-section count.
- Inbox items (§4.9-2/4/5): tapping the badge-carrying 🥼 button renders the sub-card +
  one message per unread `group_key` cluster with the two blue item buttons — reply and
  mark-read (label pair per parent §4.9; verbatims in project memory, §4.15). Mark-read → delete the item message + write
  `PARTNER_MESSAGES_SEEN(section='doctor', up_to)` (per-item semantics: up_to = that item's max
  event id ONLY when it is the oldest unread; otherwise per-item seen ids — Plan picks the
  minimal correct mechanism, the LAB per-item retrofit follows the same choice). Reply →
  the existing manager reply dialog (his normalizer ✍️ flow) seeded with the question context;
  the confirmed answer is delivered into the doctor topic as a native REPLY to
  `topic_message_id` and recorded on the proposal row (`relay.answered_at`, answer msg id).
- The lab per-item retrofit (§4.9-5) rides the same item renderer with `section="analyses"`.

### 4.11. Relay manager→doctor (§4.17-A8 routing)

- Normalizer brain addition (`ai/surfaces/potential-normalizer/`): route by meaning and state —
  treatment/surrogacy themes → doctor 1, donor/follicles → doctor 2; one open case → obvious, no
  ask; genuinely ambiguous → one fixed clarify line; no case anywhere → explain (the §4.15-8/9
  boundary map wording) — eval-guarded addition, `dev-ai-brain` discipline.
- New producer tool `deliver_to_doctor(text_ru, doctor: 1|2)` (`apps/potential/
  mcp_producer_tools.py`, MANAGER_ANALYSES surface, confirm-gated like `deliver_to_topic`):
  resolves the girl's case for that duty (refusal when none — `she has not reached that doctor`),
  posts a named message into the girl's topic in the doctor group via `GroupSender` (the
  dialog's captured file rides along, code-supplied — the `deliver_to_topic` precedent), writes
  `DOCTOR_MESSAGE(direction='manager', …, topic_message_id=<posted id>)`.
- The doctor's answer path needs NO new machinery: the delivered question appears in STATE as an
  `open questions:` line (from `DOCTOR_MESSAGE(direction='manager')` rows without an answer
  anchor); the doctor answers in words; the observer raises a relay proposal with
  `answer_to_open_question` → on ✅ the answer lands in the manager DM and the pair is recorded.
  Bot-posted messages never re-enter the conductor (Telegram does not deliver a bot's own
  messages to it — hand-off edge 8 is structurally closed; documented in the spec).

### 4.12. Relay doctor↔lab

- doctor→lab: `propose_relay(recipient='lab', text=<UZ>, text_ru=<RU mirror>, file_nos=…)` — the
  proposal in the doctor topic previews BOTH halves (the doctor reads RU; what will be sent is
  the UZ text, Latin-guarded at the seam via `guard_uzbek_latin`). On ✅: deliver into the girl's
  LAB topic — files re-sent by `file_id`, the named UZ question as a native reply to the file
  (parent D2); `LAB_MESSAGE` event (existing shape, `direction='manager'`? NO — new
  `direction='doctor'` value, additive; the lab-side unseen fold ignores it, the girl's history
  shows it).
- lab→doctor: the lab operator writes in the girl's lab topic; the lab observer raises a
  proposal (§4.14) with recipient=doctor; on ✅ the RU translation lands in the doctor topic as a
  quote of the original outgoing proposal message when answering, else a named message.
- Recipient resolution doctor-side: the girl's case for the duty that ASKED (the open-question
  anchor); a girl with no case refuses at propose time.

### 4.13. Voice + captioned media in doctor topics (hand-off edge 6/7 + §4.17-A10)

- `on_doctor_dialog_media` (currently log-and-ignore) gains two live branches:
  - **voice / video_note** → fire-and-forget supervised task (>500 ms rule): download via Bot
    API, transcribe with Gemini (`libs/vision` gains `transcribe_audio` on the existing Vertex
    client; **spike evidence**: the №24 corpus session transcribed 8 real voice files via Gemini
    flash on this same Vertex account, 2026-07-11, $0.037 — `others/harvest` REPORT §9), then
    `conductor.submit` a `TopicLine` whose text is prefixed with the English interface token
    `[voice transcript]` (explained in the brain rules; code↔brain vocab stays English).
    Ordering caveat accepted: a transcript enqueues when ready, possibly after a later text line
    (voice is ~1% of doctor traffic, corpus-measured; documented). Transcription failure →
    `TopicLine` with `[voice transcript unavailable]` so the humans' thread is still observed
    honestly + ERROR log.
  - **photo/document/video WITH caption** → a `TopicLine` carrying the caption text + NEW
    additive fields `file_id`/`file_kind` (TopicLine schema evolution: adding with defaults is
    the safe direction, `topic-turns.md` constraint). The observer may propose relaying the file
    onward (its `file_no` is NOT in the case registry — doctors' own files are not case files,
    parent D3; the relay payload carries the raw `file_id`).
  - **bare files** stay log-and-ignore until f8 (`§4.17-D4` smart buttons — closes at its
    designed phase, no interim stub; `feedback_conveyor_no_interim_stubs`).
- Albums (edge 7): media-group items arrive as separate updates within milliseconds — the 3 s
  debounce lands them in ONE batch by construction; verified by a unit test in Plan.

### 4.14. Lab under the same comb (locked item 12)

- Silent slotting (files → vision → checklist card) untouched. The lab board's OPERATIONAL
  buttons (`LabCardAction.*` — visit facts) untouched, per the hand-off.
- The lab dialog adapter flips to observer semantics: `observer=True` deps (unsure raises get
  `[✏️][◀]`), `on_reply_posted` fate rows (surface `lab`), the pure-code confirm
  (`_commit_lab_verdict`) reshaped into the proposal template — the posted confirm body IS the
  proposal (recipient + exact outgoing text via `[[FACTS:]]` keys it already parses), ✅ keeps
  the existing commit + gains fate `confirmed` + the UZ sent-stamp; T15/`confirm_stale` and
  `edit_hint` calls removed (§4.9). Lab brain (`ai/surfaces/lab-operator` bundle): a small
  eval-guarded edit adding the silent-observer default for chatter + the raise framing —
  decisions per file pinned here, phrased at Execute (dev-ai-brain path 2).
- The girl-less General thread stays deliver-only (C26) — no observer raises there (f8).

### 4.15. Template registry — owner-approved display strings (referenced by SYMBOL only)

This doc is 100% English (owner directive 2026-07-16): the exact RU/UZ verbatims live in project
memory `project-conveyor2-f7-observer-verbatims` — Execute copies them from there into `_t(ru,
uz)` templates, never re-invents them.

| Symbol (new, in `libs/templates/` or feature templates) | Content (described) |
|---|---|
| `ObserverTemplates.proposal_sent_stamp(name)` | check-mark + "sent" wording + em-dash + recipient name; UZ mirror uses `Yuborildi`; appended at the BOTTOM of the proposal message by edit (owner Q4) |
| `MainCardTemplates.popup_flight_doctor2_rejected()` | red-circle + "the 2nd doctor rejected — the flight button is closed" wording, style of the sibling `popup_doctor_rejected` (owner Q5) |
| Manager inbox item buttons (reply / mark-read) | the parent §4.9 wording pair; template symbols created at Plan with `_t` pairs |

Named-message prefixes are code-composed from registry names, not templates.

### 4.16. Bugs №1 and №3 (carried from f6) + the real-dialog test

- **Bug №1 (HIGH):** add `verdict_event_id` to `PlanStep` (the fold's `_Working` already carries
  it); `enter_conveyor_treatment` uses `step.verdict_event_id` instead of the global-max derive
  (`verdict_treatment_flow.py:114`); the advisor STATE plan line numbers steps CONTINUOUSLY
  across both doctors (same deterministic order as `compute_verdict_plan`) and
  `_resolve_plan_stamp` maps the brain-passed number → `(verdict_event_id, order)`; re-point
  `test_conveyor_treatment.py:157-181`. Bundle the 5 verified-green f6 code-simplifier refactors
  (same files): `_dispatch_lock()` CM, `compute_verdict_plan` C901 split, `both_doctors_remaining`
  property, typed `_resolve_plan_stamp` events param, PEP8 blank line.
- **Bug №3 (LOW):** new `GateCause` literal `doctor2_rejected`; `_donor_flight` returns it on
  `d2_stage == "rejected"` (the current fall-through to `doctor2_pending` lies); popup per
  §4.15; register in `_FLIGHT_CAUSE_POPUPS`; `full_stop` semantics unchanged; re-point
  `test_conduit_gates.py::test_pure_donor_d2_reject_not_full_stop` + the UZ-branch test.
- **Real-dialog test** — the LAST Execute task (red→green), per the hand-off's 10-probe list
  verbatim (silence · premature-cut · verdict G1 (incl. terse id 709307) · verdict G2 ·
  repeat-entry (ids 706757/709311 + the nurse 2025-11-28 thread) · relay with file resolution ·
  rights · lab · race · justification-policy B). Bulk corpus replay OFFLINE via
  `others/acceptance/toolkit/brain_fixture.py` (cost-capped, `cost.py`); the LIVE subset on the
  LAB dev bot. Artifacts → `others/acceptance/conveyor-2/observer/`. Each probe asserts its fate
  row. The brain rewrite takes a baseline (before) snapshot on the OLD brains before any edit (dev-ai-brain).
- **Knowledge-sync (drafted here, finalized per stage):** system spec `docs/system/apps/doctor/
  verdict.md` update + new `docs/system/apps/doctor/observer.md` + `topic-turns.md` rows +
  `docs/system/apps/potential/events-catalog.md` (new event types) + manager skill
  (qa-assistant potential/doctor surfaces) + logging-events registries (new `observer_*`
  events: `observer_proposal_raised/confirmed/cancelled/superseded/expired`,
  `observer_confirm_refused_no_rights`, `voice_transcribed`, all INFO except failures).

## 5. Grill results (pre-mortem design-grill + red-team + inversion)

| # | Failure imagined (3 months later) | Mitigation (in this design) |
|---|---|---|
| G1 | Missed decisions: without kind buttons the brain misses terse one-word approvals (corpus id 709307) (fragility: judgment replaces a hard hook) | Kind classification rules re-anchored on words + the fixed clarify question; probes 2–4 gate the phase; fate-table «misses» query keeps it measurable in production; offline replay loop for rule fixes |
| G2 | Proposal spam / churn on chatter | Silence-by-default discipline + `[[SILENT:]]` audit trail + supersede-per-(topic,kind) + probe 1 (zero raises on ordinary threads) |
| G3 | Confirm-vs-turn interleaving after T15 removal (non-atomic check-then-act) | `run_exclusive` awaits the topic lock (no try-acquire skip); commit uses the ROW payload (deterministic, screen==row); a press racing a supersede is caught by the row-fate check (step 1) and logged, never half-commits |
| G4 | Fate rows drift from reality (insert fails, msg posted) | insert-before-post with back-fill; insert failure pages the error topic and the proposal still posts (human first); accepted residual documented |
| G5 | The keyboard variant leaks to DM surfaces | `observer=False` default + a drift-lock test asserting the producer DM keyboard shape unchanged |
| G6 | Brain↔code rights-matrix drift (stringly-typed contract) | One `DecisionKind`/`SpeakerRole` enum pair, brain text pinned byte-identical in `test_brain_contract.py` (extended, not weakened) |
| G7 | Relay executes into the void (manager unassigned/changed) | Resolve at propose time (refusal → clarify) AND re-resolve at ✅ (failure → visible note + ERROR + buttons survive for retry); strip-on-success everywhere |
| G8 | Voice transcription blocks or breaks the webhook path | fire-and-forget supervised task; failure degrades to an honest `[voice transcript unavailable]` line; capability proven by the №24 spike (2026-07-11) |
| G9 | Sent-stamp edit fails → double-asking returns | Dedup reads the STATE `recent relays:` line from the DB, never the pixel; edit failure logs WARNING only |
| G10 | Budget creep (observer on every batch) | Single-tier Sonnet (owner Q1); silent turns are short; `llm_usage` + fate latencies give the measurement; the CLAUDE.md budget check applies post-deploy |
| Inversion | Guaranteed failure would be: rewriting both brains from scratch (→ eval-guarded per-file edits + baseline snapshot); skipping drift-lock repoints (→ §4.9 same-change rule); touching manager card flows (→ locked out of scope) | — |
| Feasibility | No owner-side setup needed: no new cloud resources; Gemini/Vertex + GCS + Bot API already live; corpus + toolkit present (verified in Discover) | — |

## 6. Self-review

Performed 2026-07-16 (author, main context): duplication — the §4.10 inbox item renderer is
shared with the lab retrofit (one renderer, two sections); bottleneck — the per-topic lock
serializes confirm+turn by design (single-process architecture, locked); contradictions — checked
§4.5 vs locked rule 5 (commit-what-is-on-screen holds: the row payload IS the screen),
§4.6 vs f6 donor-try (no overlap: `record_donor_answer` keeps its flow); scope — 16 items with an
owner-acknowledged re-slice seam; ambiguity — per-item seen mechanics (§4.10) intentionally
delegated to Plan with the constraint stated; unproven assumptions — voice transcription (spike
2026-07-11), album batching (unit test tasked), bot-own-messages-not-delivered (Telegram Bot API
behaviour, verified in aiogram docs + no self-handler path exists). Fixed inline. English-only,
display strings confined to §4.15.

## 7. Out of scope

- f8: bare-file triage + smart buttons (§4.17-B/C) + girl-less shelf (§4.19); General threads
  stay deliver-only (C26).
- f9: program questions (§4.14), §4.18-B3/B4 + C, the repeat-entry manager-CARD render
  (event recorded here, §4.6), §4.15-6/8/9.
- The manager's potential-pipeline form-flows and cards UX (locked untouched).
- Conveyor-3 treatment execution. Deployment (big-bang; never merge to `main`).
