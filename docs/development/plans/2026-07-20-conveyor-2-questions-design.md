# conveyor-2-questions (f9) — design

> Phase f9 of the conveyor-2 doctor conduit. Parent: `2026-07-09-conveyor-2-doctor-design.md`
> §4.23-A row ф9 (§4.14 · §4.18-B3/B4+C · §4.15-6/8/9). The owner's f9 questions protocol
> (16 items, night review 2026-07-16/17) lives verbatim in
> `memory/project_conveyor2_f9_questions.md` and SUPERSEDES the parent design where they
> conflict; the five Design clarifications below (owner, chat 2026-07-20) close the conflicts.
> This design survives until f9's Post-work; the PARENT design is deleted at f9's Post-work
> (its last phase).

## 0. Owner clarifications (2026-07-20, this Design session — LOCKED)

1. **No button question-card.** The §4.14 card with `[✅ Можно] [❌ Нельзя]` is NOT built.
   Every ruling rides the shipped observer path: the doctor answers in WORDS → the observer
   raises a decision proposal → the DUTY DOCTOR presses ✅ (f8a rights, delete-at-press).
2. **No girl-less General ask.** §4.18-C's «repeat ask in General + girl-less shelf» is dead
   as a PATH (protocol item 2: the girl MUST exist in потенциальные — ONE path only). The
   §4.18-C CONTENT rules survive re-homed into the girl-topic flow (two mandatory facts,
   photos ride along, «можно» carries the month, «нельзя» carries the reason).
3. **Duty doctor presses**, whoever voiced the decision (f8a stands; §4.18-B4's
   «decider presses» is superseded). B4's addressing survives: the proposal replies to the
   decider's message; treatment steps come ONLY from the treating doctor's words.
4. **First-stage card carries the passport photo when one exists in the system**; text card
   otherwise. Same header either way, no buttons, pinned.
5. **Manager-card line shapes are owner-FIXED** (§4.10): one template open, one closed;
   everything else in the expandable; the line also shows in the LIST row and feeds the
   IDLE (💤) winner. Protocol is complete — no further items beyond the 16.

## 1. Problem

**Context.** The manager can only reach a doctor about a girl who already has a doctor case
(post-analyses). Real work needs doctor-bound questions BEFORE any lab workup: repeat-entry
asks, pre-entry health asks, program questions after a reject — the corpus counts ~35
pre-screening asks in one year, and the doctor herself complains managers do not pre-ask
(protocol item 10). Today `deliver_to_doctor` raises `DoctorCaseNotFoundError` without a
case (`apps/doctor/adapters/doctor_link.py`), and rulings have no recorded home or gate
effect.

**Decision drivers.**
- Reuse the shipped f7/f8 machinery verbatim (observer proposals, presser gate,
  delete-at-press, topic service, pins, sweeps, board cards, inbox) — protocol item 11.
- The TWO-SCENES standard (item 12): any question kind = the same two pictures.
- The girl MUST exist in потенциальные (item 2) — a ruling needs a card to land on.
- Code-side belts run BEFORE the doctor is bothered (item 4): age gates, one-open-question.
- Models never do date/age arithmetic; rights live in code (F-Z8a family).
- Big-bang: no merge to `main`, no interim stubs; bilingual UI via `_t(ru, uz)`.

**Success criteria.**
- All four known ask kinds (item 13) flow through scene 1 / scene 2 with zero special
  pictures; unforeseen doctor-bound kinds still flow (item 1).
- The ruling lands as a journal event on the girl's card; HISTORY shows the full decision
  chain with no extra wiring; the manager sees the answer in his card inbox.
- The consequence matrix paints the card exactly per item 9 (donor closed / DIF red +
  analyses alive / full stop with the 3-button card).
- An unanswered question holds the topic; the 12h sweep clock counts from the answer
  (item 16); no reminder pings.
- Full `pytest tests/` green; brain changes eval-guarded; every new trainee-facing string
  has its UZ branch + test.

**Out of scope.** Conveyor-3 treatment execution; f10 relay-reliability + nightly polygon +
model bake-off; deployment; the pre-existing duplicate families in potential handlers
(baselined, extracted by the phases that touch those files).

## 2. Decision

**Chosen approach (per the four forks, each with one dominant option — no matrix):**

1. **The question is stored by REUSE**: the manager's question is the same
   `EventType.DOCTOR_MESSAGE` (direction=manager) row that `deliver_to_doctor` already
   writes, extended with an additive `question` payload key; the observer sees it through
   the existing STATE `open questions: [m<event_id>]` line
   (`apps/potential/adapters/doctor_history.py::_open_questions`). A parallel «question»
   event type would duplicate open/close plumbing for nothing.
2. **The ruling is a NEW decision kind `pre_entry`** beside the shipped `repeat_entry` /
   `program_switch` / `verdict`: its own candidate event (`PRE_ENTRY_DECISION`) feeding the
   gates. Rejected alternative — recording it as a `DOCTOR_VERDICT` with a flag — is unsafe:
   a pre-entry allow is PROVISIONAL and must not open flight gates; a pre-entry deny of one
   program must not full-stop the card the way a real reject does. Repeat-entry rulings ride
   the SHIPPED `record_decision(kind=repeat_entry)` → `REPEAT_ENTRY_DECISION` (f7).
3. **Topic birth extends `DoctorBoardService`** (`open_question_surface` beside
   `open_case_surface`) — cards/topics/pins/rebuild already live there; a separate
   QuestionService would duplicate cfg resolution and snapshot handling.
4. **The manager gets a NEW MCP tool `ask_doctor`** (producer surface): a question has its
   own mandatory data (program, exact name spelling, age, repeat facts) and its own belts;
   `deliver_to_doctor` keeps serving plain messages/replies into an EXISTING case.

**Reuse verdict:** extend `libs.flows.observer_proposals` (new `ObserverProposalKind.PRE_ENTRY`
member + payload vocabulary — the card's own extension point: «new fate/kind = new enum
member») and `apps.doctor.services.board_service` (question-birth surface beside the shipped
anchor path); compose `libs.telegram.board_card` (title/glyph/jump geometry) +
`libs.topics` (`ensure_personal_topic`, pins, sweep) + `libs.telegram.group_sender` +
`libs.flows.delivered_refs` + `libs.telegram.dm_files`/inbox seams (answer delivery) +
`apps.potential` fold/render families (`TrackLine` + `format_full_text_block`); build new
(no catalog neighbour — feature-local business logic): the `question_line` builder + the
Q/A expandable composer in `apps/potential/.../render/` and the `compute_question_state`
fold in `services/track_state/`.

**Placement (no new package):** all new modules land inside existing packages —
`apps/potential/mcp_producer_tools.py` (or a sibling `mcp_producer_ask.py` if the 1550-line
file would breach the size cap), `apps/potential/services/track_state/question_state.py`,
`apps/potential/features/potential_pipeline/render/question_line.py`,
`apps/doctor/services/board_service.py`, `apps/doctor/mcp_tools_decision.py`,
`libs/flows/observer_proposals.py`. Zero new Dishka providers (all deps already provided).

## New components/concepts

Probe run (dry-3 gate): `uv run python -m tooling.dry.probe.reuse_probe "question topic birth
photo-less case first stage; ask doctor question tool; pre-entry decision event; question open
glyph title; board question card; pending question sweep hold; question cancel; gate cause
surrogate closed pre-entry; full stop card keyboard; blue question line manager card; program
gate refuse surrogate; repeat entry flag" --area apps/doctor --area apps/potential --area libs`

Report: `SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows` —
similar symbols: nothing conceptually adjacent (top hits `ManagerRole`, `Surface`,
`libs.telegram.colored_button`, `edit_keyboard`, `libs.flows.text_input_llm` — generic
neighbours only, 1336 raw); similar features: system-spec pages (general-board, logging
registries) — no question-flow precedent; **duplicate families in the probed areas: 0**
(repo total 35, all pre-existing/baselined). Conclusion: no existing component covers the
question flow; the reuse targets are the catalog cards listed in the Reuse verdict, and the
genuinely new pieces are feature-local (builder + fold + tool), named per the glossary
(`build_question_line`, `compute_question_state`, `ask_doctor`).

Full `tooling/dry/check.sh` run (this session): 86 known clone pairs, 12 pre-existing
rule-of-three candidates (track_a/track_d pickers + sub_* renders — OUT of f9 scope, owner
2026-07-20: recorded, not fixed now), **1 NEW clone outside f9**:
`apps/lab/services/intake_queue_poller.py:166-187 ≈ 214-237` (`_finish_repaint` vs
`_finish_retry` done/dead/bump tails — the 2026-07-20 fix-pass follow-up). Owner decision
(revised 2026-07-20, this session): FIX inside f9 as a mechanical dedup task — §3 row 17.

## 3. Changes — overview

| № | What changes | Files (primary) |
|---|---|---|
| 1 | `ask_doctor` MCP tool — girl-bound pre-entry ask with code belts | `apps/potential/mcp_producer_tools.py` (+`mcp_producer_messages.py`) |
| 2 | Question event = `DOCTOR_MESSAGE` + additive `question` payload; `pending_question` set | `apps/potential/adapters/doctor_sink.py` · `apps/doctor/repositories/case_repo.py` |
| 3 | Question birth on the doctor side: case+topic w/o dispatch, ❓ title, first-stage pinned card (photo-or-text), board card ONCE, named question message | `apps/doctor/adapters/doctor_link.py` · `apps/doctor/services/board_service.py` · `apps/doctor/features/board/render.py` · `apps/doctor/models/snapshot.py` |
| 4 | Round-less (question-born) case: first-turn STATE/ОЖИДАЕТСЯ branch + rebuild path | `apps/doctor/services/dialog_service.py` · `board_service.py` |
| 5 | Observer decision kind `pre_entry`: enum + FACTS vocabulary + `record_decision` extension + rights row | `libs/flows/observer_proposals.py` · `apps/doctor/mcp_tools_decision.py` · `apps/doctor/services/decision_rights.py` |
| 6 | Ruling commit cascade: `PRE_ENTRY_DECISION` event · ❓→🟢/🔴 repaints · `pending_question` clear + touch · answer into the manager inbox (closes `[m…]`) | `apps/potential/adapters/doctor_sink.py` · `apps/doctor/services/board_service.py` · `apps/potential/models/enums.py` |
| 7 | Repeat-entry parity: shipped `REPEAT_ENTRY_DECISION` rides the same cascade when it answers a question; its card render (owed since f7) | `apps/doctor/mcp_tools_decision.py` · potential render |
| 8 | Gate feed: pre-entry denies → donor-closed (existing) / surrogate-closed (new `GateCause` + DIF red + `_program_gate` refusal + brain STATE line) / full stop | `apps/potential/services/program_age_block.py` · `mcp_producer_tools.py` · `templates/main_card.py` |
| 9 | Full-stop card keyboard → EXACTLY 3 live buttons (✏️ анкета · 🗑 Архив · ◀ к списку); applied to the existing reject-stop too | `apps/potential/features/potential_pipeline/render/main_card.py` |
| 10 | Manager card/list/idle: `build_question_line` + Q/A expandable composer + idle candidate + list row | `render/question_line.py` (new) · `track_line.py` · `idle_line.py` · `track_b_stage_view.py` · `templates/analysis_templates.py` |
| 11 | `compute_question_state` fold — the ONE question-state source (card, list, idle, belts, gates) | `apps/potential/services/track_state/question_state.py` (new) · `card_data.py` |
| 12 | Question cancel (manager, only while unanswered): `cancel_doctor_question` tool + cascade | `mcp_producer_tools.py` · `doctor_sink.py` · `board_service.py` |
| 13 | Sweep (item 16): `pending_question` hold goes live; 12h clock from the answer | `apps/doctor/repositories/case_repo.py` (predicate exists) · commit cascade touch |
| 14 | Doctor brain additions (pre-entry discipline · §4.18-B3 assembled motivation · B4 attribution · repeat month rule) | `ai/surfaces/doctor-operator/.claude/rules/1-observer.md` |
| 15 | Manager brain additions (ask flow · §4.15-6 repeat flag · §4.15-8 responsibility map file · §4.15-9 explain-never-forbid) | `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` + new `9-responsibility-map.md` |
| 16 | Knowledge-sync + enforcement: events catalog, logging registries, system specs, manager skill, drift-locks, UZ-branch tests | `docs/system/**` · `ai/surfaces/qa-assistant/potential/**` · tests |
| 17 | Lab poller clone dedup (owner-directed, mechanical): extract the shared done/dead-letter/bump tail of `_finish_repaint`/`_finish_retry` into ONE in-file helper | `apps/lab/services/intake_queue_poller.py` |

## 4. Detail

### 4.1. `ask_doctor` — the manager-side ask tool

Producer surface (`Surface.MANAGER_ANALYSES`), confirm-gated (`_not_confirmed` +
`_no_contact` like every write tool). Args: `text_ru` (the question), `text_uz` (the card
mirror; the brain supplies both — canonical `full_ru`/`full_uz` discipline),
`program` (`LabLinkProgram` enum), `kind` (`pre_entry` | `repeat_entry` | `other`),
`repeat_source` (`history` | `manager`, only with kind=repeat_entry — §4.15-6),
`repeat_birth` (month+year string) + `repeat_cesarean` (bool) — both REQUIRED with
kind=repeat_entry (§4.18-C1 re-homed; the tool refuses without them). Photos: the dialog's
captured files ride along CODE-supplied (`ctx.file_id` — the `deliver_to_doctor` pattern),
never model args.

Code belts, in order (each a `_refuse` with a `ProducerMsg` string):
1. girl in context (`_no_contact`) — the «add her to потенциальные first» wording is the
   BRAIN's early refusal (item 2), the tool belt is the backstop;
2. ONE open question per girl — `compute_question_state(card.events).open` →
   «вопрос уже задан» (§4.14-10);
3. age belts — `_program_gate(program, dob, age, events)` REUSED verbatim: donor asked and
   she is >31 → instant refusal, no doctor round-trip (item 4); >40 → stop; age unknown →
   the brain asks for the exact age BEFORE the confirm (item 3), the tool refuses on
   `DONOR_AGE_UNVERIFIABLE` for donor asks;
4. routing is NOT an arg: EVERYTHING goes to doctor 1 (`duty="surrogate_verdict"`, item 5).

On ✅: call the doctor-side seam (§4.3) → write the question event (§4.2) → set
`pending_question=true`. The spelling-confirm («exact surname+name against the card», item 3)
is a BRAIN duty on the confirm screen (the card name is in its STATE) — a mismatch means
«fix the card first» (webapp edit), never a silent send.

`deliver_to_doctor` is UNCHANGED (plain messages/replies into an existing case).

### 4.2. The question event + open-question fold

Reuse `EventType.DOCTOR_MESSAGE` (direction=`manager`, section=`doctor`) — written through
the existing `doctor_sink.doctor_message` shape from the potential side, with an ADDITIVE
payload key (database.md §20):

```
question: { kind: "pre_entry"|"repeat_entry"|"other", program: "<LabLinkProgram>",
            repeat: {source: "history"|"manager", birth: "YYYY-MM", cesarean: bool} | null }
```

Existing machinery picks it up for free: `_open_questions` (doctor_history.py) already
renders any unanswered manager `DOCTOR_MESSAGE` as `[m<event_id>] <text_ru>` into the doctor
STATE; the answer closes it via `answers_topic_message_id` (§4.6). The manager-brain HISTORY
gains a `question to the doctor: «…»` renderer branch (the LAB_MESSAGE direction pattern).

### 4.3. Question birth — doctor side (scene 1 / scene 2)

New seam `BoardDoctorDispatcher.ask_question(contact_id, program, kind, text_ru,
sender_name, sender_id, files) -> int` (message id), reusing `deliver_manager_message`'s
body for the delivery half:

- **Scene 2** (case + live topic exist): deliver the named message
  `{sender_name}:\n{text_ru}` (+files) exactly as today; board + title untouched (item 12).
  A swept topic self-heals via the existing `ensure_topic` (item 13 repeat case).
- **Scene 1** (no case for doctor 1): `case_repo.get_or_create` →
  `DoctorBoardService.open_question_surface(case, cfg, program, girl_name, manager,
  passport_file_id|None)`:
  1. `ensure_personal_topic` — icon `PROGRAM_TOPIC_ICON[asked program]`, title
     `topic_title(..., glyphs="❓")` (item 6);
  2. first-stage card: `passport_file_id` present → `post_card_photo`, else
     `GroupSender.send_message` (text card); caption = `board_caption`-shaped
     `❓ {program_emoji} {girl} · {date}` (the ❓ prefix — item 7/14); NO keyboard; PIN it;
     persist the pin in `DoctorCaseSnapshot.pinned_message_ids` (item 6 — the post-sweep
     rebuild re-posts and re-pins from that list);
  3. board card, posted EXACTLY ONCE at birth (item 7): same caption, keyboard = ONLY the
     `📂 Топик` jump button (`topic_jump_button`; the `📋 Список` toggle NEVER appears on
     pre-entry cards — no files to list);
  4. the question itself: a PLAIN UNPINNED named message (+ files per-kind, `delivered_refs`
     rows — the `deliver_manager_message` discipline).
- **Snapshot changes (additive, read-both):** `CaseHeader.passport_file_id` becomes
  `str | None` (a question-born case may have no passport); new optional
  `question_board_mid: int | None` + `question_card_mid: int | None` on the snapshot (the
  ❓→🟢/🔴 repaint + rebuild targets). `_post_anchor` gains the text-card arm.
- **Follow-up questions** (scene 2 on a question-born topic): message only (item 7 —
  the reply-chain stays reserved for REAL rounds).
- **Nothing invented on card headers** — no extra text lines (item 9, owner explicit).

### 4.4. Round-less case — first-turn STATE + rebuild

`dialog_service._first_turn_prompt` and `expected_line_for` assume a delivered round
(`collected_set(latest.send_id)`); a question-born case has `rounds == []`. New branch:
no rounds → skip the CollectedSet/verdict-state block and compose the question STATE
instead: the asked program, `facts.age_line_ru` (donor gate line — feeds item 9's hint),
plus the standard observer lines (`open questions:` carries the `[m…]` question). ОЖИДАЕТСЯ
for a question topic = «the doctor's ruling on the open question».

Rebuild after a sweep (`ensure_topic` → `_rebuild_rounds` walks rounds — empty for a
question-born case): when rounds are empty AND the header exists, re-post + re-pin the
first-stage card (photo-or-text) so the healed topic is never bodyless. If she LATER enters
real workup, `open_case_surface` runs unchanged (same topic, round 1 cards reply to
nothing / optionally to the question board card — NOT chained, kept simple) and re-titles
the topic to the workup glyph: add an `edit_forum_topic(name=…, 🔵)` step to
`open_case_surface` (idempotent «not modified» is quiet) — today nothing re-titles at
dispatch because dispatch always CREATED the topic; question-born topics break that
assumption (grill §5.6).

### 4.5. The `pre_entry` decision kind — observer + tool + rights

- `ObserverProposalKind.PRE_ENTRY = "pre_entry"` (new member; text column, no migration) +
  `_PAYLOAD_MODEL_BY_KIND[PRE_ENTRY] = DecisionPayload` + `_DECISION_HOOK_KINDS` gains it
  (duty-doctor presser stamped at raise — clarification 3).
- `_classify_reply` picks it up automatically from `[[FACTS: {"kind": "pre_entry", …}]]` —
  BUT the enum member MUST ship in the SAME commit as any brain rule naming the kind: an
  unknown kind falls back to VERDICT and a pre-entry deny would then commit a REAL reject →
  full stop (grill §5.1). Drift-lock: a test pins the brain-rules FACTS `kind` vocabulary
  to the `ObserverProposalKind` members (source-grep, testing.md §27).
- `record_decision` gains `kind="pre_entry"` with args: `program` (required),
  `answer` (`yes` | `no`), `when_date` (ISO, optional with yes — «можно с марта»),
  `condition` (str, optional with yes — «можно с условием»), `motivation` (REQUIRED with
  no — the deny reason; never demanded on yes, C3a re-homed), `note` (verbatim, optional),
  `authorized_by_message_id` (B1 — unchanged), plus `full_ru`/`full_uz` (the Q+A pair for
  the card expandable, brain-composed).
- Answer vocabulary (item 8): yes / no / yes+month / yes+condition. An allow is PROVISIONAL
  — it only opens the road; the real verdict still comes after analyses.
- Rights: `DecisionKind.PRE_ENTRY` in `decision_rights` — `resolve_voiced_actor` allows
  doctor + chief in group 1 (all questions live there, item 5); the NURSE decides
  `repeat_entry` ONLY (matrix unchanged). Press: duty doctor, both kinds (f8a, unchanged).
- Counter-questions from the doctor are a normal round: the open-questions machinery +
  relay path already handle them (item 8) — no new mechanism.

### 4.6. Ruling commit cascade (on ✅, under the topic lock)

Order (the verdict-commit precedent — event first, surface degrades):
1. `CandidateDoctorSink.pre_entry_decision(...)` → NEW `EventType.PRE_ENTRY_DECISION =
   "pre_entry_decision"` payload `{question_event_id, case_id, program, answer, when_date,
   condition, motivation, note, clinician_id, clinician_kind, dialog_id, full_ru, full_uz}`
   (append-only; a later ruling on a re-ask legally supersedes — latest-wins, the
   doctor_verdict family). Readers checklist (§4.11 rule): advisor HISTORY renderer
   (`pre-entry ruling ({clinician}): {answer}…` + DOCTOR scope allow-list) · question fold
   (§4.11) · gates (§4.8) · idle (§4.10).
2. The manager's inbox answer: reuse `doctor_sink.doctor_message` (direction=`doctor`,
   `answers_event_id=question_event_id` → resolves `answers_topic_message_id`, group_key =
   the proposal row id — the existing `(event_type, group_key)` dedup makes a press retry
   idempotent). This CLOSES the `[m…]` open question and lights the girl's 💬 badge + inbox
   item — zero new inbox code.
3. Surface repaints (degrade-never-fail, `_DEGRADE_ERRORS` family): board question card
   caption ❓ → 🟢/🔴 (the caption-tail repaint mechanism, `edit_card_caption` — text-card
   variant via `edit_message_text`); topic title ❓ → 🟢 (allow) / 🔴 (deny) via
   `edit_forum_topic` (item 14 — the title's first char is the STAGE).
4. `pending_question=false` + `touch_activity` (the 12h sweep clock now counts from the
   answer — item 16).
5. Fate write — the shared `write_confirmed_fate` (unchanged); delete-at-press already
   removed the screen.

Repeat-entry rulings (`record_decision(kind=repeat_entry)`) get steps 2–4 too when the case
has an open question (the shipped f7 tool only wrote the event) — one shared commit-cascade
helper on the doctor side serves both kinds.

### 4.7. Consequence matrix — gate feed (item 9)

New fold input: `compute_question_state` (§4.11) exposes the girl's pre-entry closures per
program — `surrogate_denied_pre_entry: bool`, `donor_denied_pre_entry: bool` (each true when
the LATEST `PRE_ENTRY_DECISION` for that program family is a deny; a later allow or a later
REAL d1/d2 verdict for the same program supersedes by event order — chronology, no flags).

- **«донора нельзя» (pre-entry, doctor 1):** feeds the EXISTING donor-closed machinery —
  `compute_program_age_block(donor_rejected=…)` gains the pre-entry deny as an OR-input at
  its call sites (`donor_blocked_by="doctor"`), so the 🥼🥼 submenu button reddens with the
  SAME shipped popups («⚠️ Врач отказал — не может быть донором» / «⚠️ Девушка старше 31…»)
  and the B10 send gate (`_donor_rejected_blocked` path) refuses donor programs. The
  surrogate flow is untouched.
- **«сурмаму нельзя» (pre-entry), donor age gate open (≤31):**
  - new `GateCause` literal `"surrogate_pre_entry"`; `compute_conduit_gates` puts it on
    `dif_cause` (DIF is a surrogate-only step) — the 💉 button goes red; the 🧪 analyses
    stay ALIVE (donor workup possible);
  - `_program_gate` refuses `surrogate`/`surrogate_donor` sends («врач закрыл сурмаму до
    анализов» reason) — the same mechanism that refuses donor programs after a d2 reject;
  - the analyses-dialog brain gets ONE STATE line inside `age/program blocks:`:
    `surrogate closed by the doctor pre-entry; donor available` — it refuses in words
    early (the existing refuse-EARLY pattern) and HINTS: «сурмама закрыта, по возрасту
    донор возможен — спросить врача про донора?» — the manager decides, NEVER auto-asked
    (no-auto-chaining rule); the follow-up ask rides the same topic (scene 2);
  - popup for the red 💉 (owner-APPROVED 2026-07-20): RU «🔴 Врач отказал в программе
    сурмама — ДИФ закрыт» / UZ «🔴 Shifokor surmama dasturini rad etdi — DIF yopiq».
    Gate-cause↔popup exhaustiveness is drift-locked
    (`test_gate_cause_popup_drift.py`) — the new cause cannot ship without its popup.
- **BOTH programs closed (rulings, age, or any mix — incl. the doctor closing both):**
  FULL STOP, the same family as the shipped reject-stop: `ConduitGates.full_stop` gains the
  pre-entry both-closed condition (surrogate denied pre-entry AND donor closed by age or
  ruling). Popup variant for the pre-entry cause (owner-APPROVED 2026-07-20): RU «🔴 Врач
  отказал до анализов — девушку можно только в архив» / UZ «🔴 Shifokor tahlillargacha rad
  etdi — qizni faqat arxivga». Existing post-verdict stop keeps its shipped popup.

### 4.8. Full-stop card — the 3-button keyboard (owner change, item 9)

The full-stop card keeps EXACTLY THREE live buttons — `✏️` анкета (webapp edit),
`🗑 Архив`, `◀ к списку` (blue) — everything else REMOVED (today all buttons stay, painted
red). Applied to the EXISTING reject-stop too so both stops look identical:
`build_main_card_keyboard` gets a full-stop branch (keyed on `conduit_gates_for_card(card)
.full_stop`, replacing the paint-everything-red path of `_is_doctor_rejected`). `AGE_STOP`
(passport >40) keeps its own shipped layout — the owner change names the reject-stop only.
Handlers for removed buttons stay registered (stale-keyboard presses on cached cards get
the existing mode-guard popups).

### 4.9. Question cancel (manager; ONLY while unanswered) — §4.14-11 re-derived

New confirm-gated tool `cancel_doctor_question` (mandatory reason `full_ru`/`full_uz`).
Cascade: NEW `EventType.DOCTOR_QUESTION_CANCELLED = "doctor_question_cancelled"`
`{question_event_id, full_ru, full_uz}` → `pending_question=false` + touch (the topic now
sweeps 12h after the cancel) → the reason lands in the doctor topic as a normal named
manager message (item's «reason = a normal named manager message»; NOT pinned — pins are
milestones only, owner pin rule) → the ❓ glyph flips to 🚫 on BOTH the board question card
caption and the topic title — NO text tail (owner-APPROVED 2026-07-20 after a web check of
icon conventions: 🚫 = universal «no / not in effect», unused in our glyph vocabulary; ❌
rejected — already means lab no-show; ↩️/🗑 rejected — already mean return/archive). The
scene-1 title vocabulary is thus: ❓ open → 🟢 allowed / 🔴 denied / 🚫 withdrawn before an
answer → 🔵 on entering real workup (then the standard glyphs). Scene-2 cancels repaint
NOTHING (the title shows the girl's stage). The swept topic self-heals; a re-ask later =
scene 1 again. Manager card:
the question line disappears (fold sees the cancel); the reason stays in HISTORY.
Doctor already answered → nothing to cancel: the tool refuses («ответ уже дан — решение
записано»); the manager simply does not act on the answer (§4.14-11 tail).

### 4.10. Manager card · list · idle (owner-FIXED shapes, 2026-07-20)

One template open, one closed; only the color and the date change; the question AND the
answer live in the expandable; no kind tails, no quotes in the line:

```
🔵 🥼 20 июля вопрос врачу
▸ Вопрос: <full question text>

🟢 🥼 21 июля вопрос врачу          ← allow (incl. with-month / with-condition)
▸ Вопрос: … / Ответ: можно, с марта (главврач)

🔴 🥼 21 июля вопрос врачу          ← deny
▸ Вопрос: … / Ответ: нельзя — <reason> (врач)
```

- **Card:** `build_question_line(question_state, today) -> TrackLine` — a sibling of
  `track_b_doctor_1st_line.py` (~40 lines): same `TrackLine`, same
  `format_day_month_short`, the expandable via the same `format_full_text_block`; wired
  into `build_all_track_lines`. Wording pair `question_to_doctor()` joins
  `ReceiveTemplates` (`_t(ru="вопрос врачу", uz="shifokorga savol")`) + the Q/A expandable
  composer `question_answer_full(q_ru, q_uz, a_ru, a_uz, clinician)` — ONE function, three
  consumers from birth (card, list, idle — rule of three at birth).
- **List:** the girl's row carries the same line + expandable while open (the list already
  renders expandables) — plugged beside `build_b_winner_line`.
- **Idle (💤):** the ruling joins `build_idle_line`'s `_IdleCandidate` set —
  `(close_date=answer date, event_id, kind=CLOSED_SUCCESS on allow / CLOSED_NEGATIVE on
  deny, domain_icon=🥼, full=Q/A expandable)`; the existing doctor-icon rule renders a deny
  🔴 (not ❌) — no new idle rules.
- The blue line is the §4.14-13 family: passive, no pings; it coexists with one dispatch
  line (question ≠ dispatch, §4.14-10) — e.g. `🔵 🥼🥼 14 июля ждём заключение (6 дн.)`
  above `🔵 🥼 20 июля вопрос врачу`.

### 4.11. `compute_question_state` — the ONE fold

`apps/potential/services/track_state/question_state.py`: walks `card.events`
(`DOCTOR_MESSAGE` with a `question` key · `PRE_ENTRY_DECISION` · `REPEAT_ENTRY_DECISION`
answering a question · `DOCTOR_QUESTION_CANCELLED`) → frozen `QuestionState(kind:
open|allowed|denied|none, ask_date, close_date, ask_event_id, program, question_ru/uz,
answer_ru/uz, clinician_kind, surrogate_denied_pre_entry, donor_denied_pre_entry)`.
Consumers: card/list/idle renders (§4.10), the `ask_doctor` one-open-question belt (§4.1),
the gates (§4.7), the manager-brain STATE line (§4.7), HISTORY needs nothing (renders raw
events). Wired into `PotentialCardData` beside the other folds (computed in the card
service, list row fold for the list path).

### 4.12. Doctor brain additions (`1-observer.md`) — draft rules (eval-guarded)

New section «Pre-entry questions» (English, additive):
- A manager's question about a girl with NO delivered set arrives as a named message; the
  STATE `open questions:` line carries it as `[m…]`. The room's ruling on it is a DECISION
  of kind `pre_entry`: propose with `[[FACTS: {"kind": "pre_entry", "answer": "yes"|"no",
  "program": …}]]`; on ✅ call `record_decision` with `kind="pre_entry"`, `program`,
  `answer`, and `when_date` / `condition` when voiced.
- An allow is PROVISIONAL («на этот момент по анамнезу подходит») — record as voiced,
  never demand a motivation for an allow. A deny is irreversible for the asked program —
  ask the WHY exactly once when his words lack it (the `rejected` discipline).
- A REPEAT-entry ruling keeps `kind="repeat_entry"` (unchanged tool path); a «можно» on a
  repeat ask MUST carry the month from which she may enter — that is the ONLY follow-up
  (§4.18-C3a; never «на чём основано?» for a repeat allow).
- Assembled motivation (§4.18-B3): when the decision emerged from a discussion, ASSEMBLE
  the basis from the participants' own words, each part attributed («программа 2024 прошла
  гладко (врач); карта без осложнений (медсестра)») and show it on the confirm — one ✅,
  no retyping. New facts landing mid-confirm → the amended-proposal rule (exists).
- Attribution split (§4.18-B4): the chief may close ADMISSION; treatment steps come ONLY
  from the treating doctor's words, verbatim; an executability question is replied to the
  TREATING doctor. The confirm proposal replies to the decider's message; the duty doctor
  presses (exists — «Whose words vs whose finger»).
Existing sections already cover: rights matrix (nurse=repeat only), counter-questions,
supersede, silent pass. Contract additions are ADDITIVE — `test_brain_contract.py` pins
extend, never mutate (English-only, zero Cyrillic in rules — examples keep the shared
convention).

### 4.13. Manager brain additions (`8-producer.md` + new `9-responsibility-map.md`)

`8-producer.md`, new section «A pre-entry question to the doctor»:
- WHEN: any doctor-bound question about a girl before/outside a workup — repeat entry,
  health pre-ask, program ask after a reject. The girl must be open in потенциальные;
  about a girl not in the system → «сначала добавь её в потенциальные» (manual add
  exists), never a girl-less send (item 2).
- REQUIRED MINIMUM (item 3): exact surname+name — confirm the spelling against the card
  BEFORE sending (mismatch → fix the card first via ✏️); the program (from the text →
  the card → history; none → ONE clarify «какая программа — сурмама, донор или обе?»,
  item 15); age from the card — missing → ask the exact age. Birth/caesarean details are
  NOT required for pre-entry asks; for a REPEAT ask exactly TWO facts are mandatory:
  когда родила (месяц и год) + было ли кесарево (§4.18-C1). Photos of paper records ride
  along. Refuse blocked asks EARLY in words (the `age/program blocks:` line — donor >31,
  >40 stop, open question already exists).
- Repeat flag (§4.15-6): completed program in HISTORY → `repeat_source="history"`; the
  manager states she was in the program with nothing on record → `repeat_source="manager"`.
- After a «сурмаму нельзя» ruling the STATE line names the block; HINT the donor ask when
  the age gate is open — the manager decides, never auto (item 9).
`9-responsibility-map.md` (§4.15-8, manager-only knowledge): per pipeline stage — what the
CONVEYOR does automatically (dispatch on «собрано», result delivery, badges, ❓→🟢/🔴
repaints) · what the MANAGER does by hand (start treatment, re-take, ask the doctor,
cancel a question) · what to ADVISE when she asks for an automatic thing manually
(§4.15-9: explain per the map, never invent a manual write; the OLD manual doctor actions
in `actions.md` stay for transitional girls).

### 4.14. Knowledge-sync + enforcement (Draft @Design, finalize @Execute)

- **Specs:** `docs/system/apps/doctor/questions.md` (new page: birth, scenes, cascade,
  sweep) + rows in `doctor/observer.md` (new kind) + `potential` spec pages (card line,
  gates, full-stop keyboard) + events catalog (`DOCTOR_MESSAGE.question` key ·
  `PRE_ENTRY_DECISION` · `DOCTOR_QUESTION_CANCELLED`) + logging registries.
- **Manager skill:** `ai/surfaces/qa-assistant/potential/skills/` — the question flow from
  the manager's eyes (ask, line, answer, gates).
- **Logging (new events, paired):** `producer_tool_ask_doctor_started/completed` (+
  `_refused`), `doctor_question_born` (scene 1), `pre_entry_decision_committed`,
  `doctor_question_cancelled`, repaint failures at ERROR (error-topic rule).
- **Drift-locks/tests:** FACTS-kind ↔ `ObserverProposalKind` vocabulary pin (§4.5);
  gate-cause↔popup exhaustiveness (exists — new cause forces its popup); UZ-branch tests
  for every new template pair; coverage twins (confirm↔cancel, scene1↔scene2,
  allow↔deny) in the SAME tasks; mock-parity check (no new Telegram methods expected —
  `editForumTopic`/`sendMessage`/`pinChatMessage` already served).
- **Belt note:** the observer boundary keeps its signature (no STATE-label change); the
  new kind is additive — still grep `others/acceptance/conveyor-2/observer/` probes for
  kind-vocabulary assumptions in the same phase (f8b lesson).

### 4.15. Lab poller clone dedup (row 17 — owner-directed, mechanical)

Extract the shared tail of `_finish_repaint` / `_finish_retry`
(`apps/lab/services/intake_queue_poller.py:166-187` ≈ `:214-237`) into ONE in-file helper —
`_close_retry(repo, intake, cfg, row, *, resolved: bool, now, outcome_log: str)`: done →
`mark_done` + INFO; attempts cap → `mark_dead` + ERROR + the `dead_letter_line` notice;
else `bump_attempt(retry_seconds(row.category))` + INFO. The two callers keep their OWN
log `outcome` values (`repainted`/`final_check_failed` vs `done`/`bumped` — stable
analytics keys, logging.md §8) and their own preludes (`set_queue_reply` / `intake_file`).
In-file extraction (PLACE stays local: one file, one project — rule-of-two MAY-extract,
owner said extract); behaviour byte-identical, existing poller tests stay green, the dry
gate returns to `0 new`. NOT a `libs/` move — single consumer file.

## 5. Grill results (design pre-mortem — «3 months later it failed»)

1. **Unknown FACTS kind falls back to VERDICT → a pre-entry deny full-stops the card.**
   `_classify_reply` maps an unknown kind to `VERDICT`; if the brain rule ships before the
   enum member (or a typo lives in the rule), a pre-entry deny would be committed as a REAL
   reject. MITIGATE: enum + rule in one commit; the FACTS-vocabulary drift-lock (§4.5);
   an eval probe asserting the classification.
2. **Round-less case crashes the first turn.** `_first_turn_prompt` calls
   `collected_set(latest.send_id if latest else 0)` — send 0 on a question-born case.
   MITIGATE: the explicit no-rounds branch (§4.4) + a unit test on a rounds-empty snapshot.
3. **Gate feed splits across consumers.** Pre-entry denies must reach buttons, popups,
   `_program_gate`, brain STATE and full-stop TOGETHER; feeding them separately lets one
   consumer lag (red button but tool allows). MITIGATE: ONE fold (`compute_question_state`)
   is the only source; `conduit_gates_for_card` + `_program_gate` + STATE all read it;
   the popup drift-lock forces the pairing.
4. **`pending_question` never cleared → topic unsweepable + «вопрос уже задан» forever**
   (the observer records the doctor's words as a relay/clarify instead of a decision).
   MITIGATE: cancel is the manager's escape hatch (§4.9); the ruling cascade clears it in
   the same commit path for BOTH decision kinds; eval probes for the pre-entry
   classification; the hanging topic is visible by design (item 16 — its own reminder).
5. **Check-then-act on the one-open-question belt.** Two rapid ✅ presses could write two
   question events. MITIGATE: the confirm turn is single-flight per dialog (events
   isolation + confirm-gate), and the belt re-checks inside the tool; residual at-least-once
   window equals the shipped dispatch trade-off (documented, accepted).
6. **Question-born topic never re-titles at dispatch.** Today dispatch always CREATES the
   topic with 🔵; an existing ❓/🟢 topic would keep the stale glyph through a real workup.
   MITIGATE: `open_case_surface` re-titles unconditionally (§4.4) — idempotent for the
   normal path.
7. **Idle/HISTORY confusion between a pre-entry 🟢 and a real verdict 🟢.** The closed
   question line uses the SAME 🥼 icon and could read as «doctor approved after analyses».
   ACCEPTED by the owner: one template, the expandable carries «Вопрос/Ответ» — the
   disambiguation is the expandable text itself (owner-fixed 2026-07-20).
8. **Inversion check:** building any bespoke button/keyboard path (avoided — clar. 1),
   letting the brain compute ages/dates (avoided — belts + code-composed lines), girl-less
   writes (avoided — clar. 2), a second board card per follow-up question (avoided —
   board-card-once). Prerequisites: none external — everything in-repo; no new config.

Recorded findings: the NEW jscpd clone in `apps/lab/services/intake_queue_poller.py` —
pulled INTO f9 scope by the owner (§3 row 17 / §4.15).

## 6. Self-review

Passed 2026-07-20 (author, main context): sections 0–5 cross-checked against the 16-item
protocol + the five session clarifications — no contradictions found; every §3 row has its
§4 detail; all three owner-review wordings are APPROVED in-session (§4.7 DIF popup «🔴 Врач
отказал в программе сурмама — ДИФ закрыт», §4.7 full-stop popup, §4.9 🚫 cancel glyph — no
text tails); scope check — 17 rows (row 17 is a mechanical ~15-line dedup) is within the
~13–15 task estimate of §4.23-A (rows 7/13 are small); no unproven external assumptions
(no new APIs, no migrations beyond additive event types; `pending_question` column +
partial index shipped in ф4 and verified in `db/migrations/doctor/001_init.sql`).

## 7. Out of scope

- The LAB surface entirely (owner-confirmed 2026-07-20) — EXCEPT the mechanical §4.15
  dedup: general lab questions keep the General «Анализы» thread (no topic birth), lab
  topic titles/glyphs unchanged.
- f10: relay-reliability (probes 06/15/16a), the nightly polygon, the model bake-off.
- Conveyor-3 treatment execution; manager potential-pipeline UX beyond the listed renders.
- The 12 baselined rule-of-three families in potential handlers/renders.
- Deployment — big-bang, never merge to `main`.
