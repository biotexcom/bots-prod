# conveyor-2-questions (f9) — Execute plan

> Zero-context TDD plan for the f9 design
> (`docs/development/plans/2026-07-20-conveyor-2-questions-design.md` — the spec; its §0
> carries five LOCKED owner clarifications). Executor: `dev-execute` in the MAIN checkout
> on `master` (subagents forbidden for the work). 16 tasks; task 14 is the owner-directed
> lab-poller dedup (design §3 row 17).

## 1. Context briefing

**What f9 builds.** The manager asks the girl's doctor a question BEFORE any lab workup
(`ask_doctor` MCP tool); the first question BIRTHS her doctor case+topic (scene 1: ❓
title, pinned photo-or-text first-stage card, one board card) or rides an existing topic
(scene 2: plain named message). The doctor answers in words; the shipped observer raises a
decision proposal of the NEW kind `pre_entry` (or the shipped `repeat_entry`); the duty
doctor presses ✅ (f8a rights, delete-at-press) → a `PRE_ENTRY_DECISION` candidate event +
the answer lands in the manager's card inbox + ❓→🟢/🔴 repaints + the 12h sweep clock
restarts. Rulings feed the card gates (donor closed / DIF red / full stop with a 3-button
card). The manager may cancel an unanswered question (❓→🚫). One fold —
`compute_question_state` — is the ONLY question-state source.

**Stack.** Python 3.13, aiogram 3.x via `GroupSender`, asyncpg (append-only
`candidate_events`; `doctor_cases.pending_question` column + partial index ALREADY
shipped in `db/migrations/doctor/001_init.sql:11,20` — NO new migration), Dishka DI
(zero new providers — every dependency already provided), Claude-CLI brains under `ai/`.

**Read FIRST (executor):** `CLAUDE.md` · `.claude/rules/process.md` · the f9 design IN
FULL · `.claude/rules/{handlers,handlers-potential,error-handling,logging,templates,
timezone,database,testing,dependency-injection}.md` · `docs/system/apps/doctor/observer.md`.

**Global constraints (exact values):**
- Big-bang: NEVER merge to `main`; no interim stubs (`feedback_conveyor_no_interim_stubs`).
- Brains: English-only, ZERO Cyrillic in `ai/surfaces/doctor-operator/**` and every
  operator bundle (`test_operator_brains_are_pure_english`); interface tokens
  byte-identical (`tests/apps/doctor/test_brain_contract.py`). Invoke `dev-ai-brain`
  BEFORE editing any brain file (tasks 12–13).
- Single-tier Sonnet 5 observer — NO model changes (f10 owns the bake-off).
- Every trainee-facing string via `_t(ru, uz)` + a UZ-branch test (`templates.md` §11).
- All clocks via `libs/core/timezone.py`; manager-facing event dates =
  `ev.created_at.astimezone(TASHKENT).date()` (the advisor `_render_event` precedent).
- Tests: full `pytest tests/` is the ONE done/green command (`testing.md` §1);
  per-task narrowed runs are for the edit loop only. `-n auto`, test-PG on :5433.
- Commits: stage with EXPLICIT pathspecs; `git add` and `git commit` in SEPARATE Bash
  calls; never `git add` a directory (parallel-session sweep gotcha).
- Code lines ≤88 cols (ruff); mypy strict on the FULL changed set before any clean claim.
- callback_data ≤64 bytes (no new CallbackData classes are added by this plan).

**Skill audit trail (Plan session 2026-07-20):**
- READ `python-idioms` — every new line (guards, StrEnum, comprehensions, walrus).
- READ `error-handling-patterns` — degrade-vs-propagate split in the ruling cascade;
  narrow catches; log-or-raise.
- READ `structured-logging` — new paired events, contextvars, no PII rule override per
  project `logging.md` §2.
- READ `python-testing-strategies` — layer choice per task, AsyncMock at boundaries,
  factory fixtures.
- READ `python-layered-architecture` — placement of `question_state.py` (service fold),
  `question_line.py` (render), port extension in `libs/doctor_link` (Protocol with the
  consumer).
- READ `python-design-patterns` — enum+dict dispatch for glyphs, no new class where a
  function does; Protocol extension over inheritance.
- READ `telegram-features` — `editForumTopic`, pin, caption-edit limits, callback 64-byte
  budget, error matrix for the degrade sets.
- READ `postgres-patterns` — `$1` params for the two new adapter queries; no migration
  needed; append-only insert pattern.
- READ `test-quality` — `compute_question_state` is fold business logic → parametrized
  edge cases + supersede chronology tests.
- SKIP `async-python-patterns` — no new task lifecycle: every new async path is
  sequential awaits inside existing seams (press body already supervised by
  `run_exclusive`; the one fire-and-forget family, card renders, is untouched).
- SKIP `redis-patterns` — zero new Redis state: `pending_question` is a Postgres column;
  FSM stash usage unchanged.
- SKIP `fastapi-patterns` — no `api/` route touched.
- SKIP `python-performance` — no hot path: `compute_question_state` is O(events) like the
  11 sibling folds, computed per card fetch.
- SKIP `docker-patterns` / `docker-networking-images` — no deployment/compose change.
- `tighten-types` / `try-except` — Execute-time audit skills, run on written code.
- `context7` — N/A: no task names a new external library/SDK (see the ledger below).

**Out of scope:** the LAB surface entirely (except task 14's mechanical dedup); f10
relay-reliability + nightly polygon + bake-off; conveyor-3; deployment; the 12 baselined
rule-of-three families in potential handlers/renders.

## 2. Norms & safeguards

- **Naming:** folds `compute_*`; renders `build_*_line`; events snake_case verbs; log
  events follow `logging.md` §8 (registry update in task 15).
- **Closed string sets are StrEnum/Literal** — `QuestionStateKind` (StrEnum), GateCause
  members (Literal), `ObserverProposalKind.PRE_ENTRY` (StrEnum member). A bare `str` for
  a closed set is a DEFECT.
- **New data shapes:** frozen `@dataclass(slots=True)` in-process (`QuestionState`);
  Pydantic only at persisted boundaries (snapshot fields).
- **Invariants that must never break:**
  - `_classify_reply` UNKNOWN kind still falls back to VERDICT — the fix is the enum
    member + drift-lock, never a fallback change (design §5.1).
  - `write_confirmed_fate` stays the ONE CONFIRMED/EDITED_CONFIRMED writer.
  - Every pre-entry consequence consumer reads `compute_question_state` — a second
    derivation is a defect (design §5.3).
  - `deliver_to_doctor` behaviour UNCHANGED; `_program_gate` must NOT gain a donor
    check on the `reschedule_send` path (it is age-only — see its docstring).
  - Observer boundary signature unchanged (STATE labels untouched); FACTS vocabulary
    additive only.
  - `ensure_verdict_keyboard` stays THE topic-card keyboard derivation for ROUND anchors;
    the question first-stage card has NO keyboard by design (not a missed derivation).
- **Error split in the ruling cascade:** event writes PROPAGATE (they are the record);
  surface repaints DEGRADE via the `_DEGRADE_ERRORS` family at ERROR level (error topic);
  `pending_question` clear PROPAGATES (losing it holds the sweep forever).
- **Coverage twins in the SAME task:** scene1↔scene2 (t3), allow↔deny (t6/t7/t11),
  cancel↔answered (t8), question-born-then-dispatched (t4).

## 3. External-API verification ledger

No NEW external library, SDK, API, or config surface is introduced — every dependency is
in-repo or an already-exercised surface. Per-line proof:
- [x] aiogram via `GroupSender` — every method this plan calls is already wrapped and
  exercised in production code: `send_message(chat_id, *, message_thread_id, text,
  parse_mode=None, reply_markup=None, reply_parameters=None)`
  (`libs/telegram/group_sender.py:125`), `edit_message_text(...):236`,
  `edit_message_caption(...):260`, `edit_forum_topic` (used
  `board_service.py:724`), `pin_chat_message` (`board_service.py:326`),
  `send_photo`/`send_document` (`doctor_link.py:229-234`). No raw `bot.*` group calls.
- [x] Mock parity — no NEW Telegram method: `editForumTopic` is stateful in the mock
  (`tests/mock_server/README.md:17`, tracker `get_edit_forum_topic_requests`);
  sendMessage/pinChatMessage/editMessageCaption already served. Task 16 re-checks.
- [x] asyncpg — two new adapter queries use `$1` params on the existing Pool; the
  `jsonb` codec is registered (`libs/providers/infra.py::_init_connection`);
  `payload ? 'question'` / `payload->>'direction'` operators already used in
  `doctor_sink.py:200-204`.
- [x] Pydantic frozen models — `CaseHeader` type widening `str -> str | None` is
  read-both-safe: old persisted snapshots carry `str`, validation accepts both
  (`database.md` §19/§20 discipline).
- [x] No new pip dependency; no version bumps; no config/env keys.
- [x] Probe-in-consumer-shape: N/A — no dep surface is NEW to this repo (the dry-3
  griffe criterion does not trigger).

**REUSE-CATALOG ledger line:** catalog checked — cards read: `cards-libs-flows.md`,
`cards-libs.md`, `cards-lab.md`, `cards-libs-llm.md`; `docs/system/dry-registry.md`;
`docs/system/dry-symbols/{doctor,potential,libs,lab}.md` (targeted symbol sweep for
question/pre-entry precedents: none). Nearest components: `libs.flows.observer_proposals`
(extended — new kind is its documented extension point), `apps.lab.services.board_service`
`deliver` (analogue, NOT reused — doctor side has its own seam),
`libs.telegram.board_card` (composed for title/jump geometry). Why not reused further: the
design's probe report (design «New components/concepts», run 2026-07-20:
`SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows`,
duplicate families in probed areas: 0) found NO question-flow precedent — the new pieces
(`build_question_line`, `compute_question_state`, `ask_doctor`) are feature-local per the
glossary. This plan introduces no concept outside that probe's list, so no re-run is
required. Cross-project DRY: no 2nd project needs any new piece — everything stays
in-project behind clean seams (extraction-ready, not extracted — YAGNI).

**RED-fixture probe log (run live 2026-07-20, this session):**
- `_classify_reply(ReplyPosted(body="x", is_confirm=True, facts_raw='{"kind":
  "pre_entry", "answer": "no"}', msg_ids=(1,)))` → `(VERDICT, CONFIDENT)` — RED confirmed.
- `build_expected_line(snapshot=DoctorCaseSnapshot(), plan_remaining_ru=())` → `''` —
  RED confirmed (no question branch).
- `ask_doctor` / `cancel_doctor_question` NOT in `all_tools()` — RED confirmed.
- `get_args(GateCause.__value__)` has no `surrogate_pre_entry` / `pre_entry_stop` — RED.
- `ObserverProposalKind` has no `pre_entry`; `EventType` has no `pre_entry_decision` /
  `doctor_question_cancelled`; `DecisionKind` has no `pre_entry` — RED confirmed.
- New-module fixtures (`question_state.py`, `question_line.py`) are ImportError-exempt.

## 4. Clarify log (every ambiguity → its resolution; NOTHING open)

1. **Where the ruling cascade runs.** Steps 1–2 of design §4.6 (event + inbox answer)
   run POTENTIAL-side inside the sink adapter (it owns `candidate_events` and the
   question texts); steps 3–4 (repaints, `pending_question` clear + touch) run
   DOCTOR-side in `DoctorBoardService.commit_question_ruling_surface`, invoked from
   `_on_success` in `handlers.py` (under the topic lock, serving BOTH kinds — the design's
   «one shared commit-cascade helper on the doctor side»). Fate write keeps its existing
   position in `_on_success` (first) — order relative to the degrade-only repaints is not
   load-bearing; the event commit precedes everything.
2. **How the sink learns the proposal row id** (design §4.6-2: `group_key` = proposal row
   id). `ToolContext` gains an additive `proposal_id: int | None = None` (CODE-supplied,
   never a model arg — the `contact_id` contract); `_tool_context` (runner.py) gains the
   kwarg; `_run_doctor_confirm` passes `row.id`.
3. **How the ruling finds its question.** Deterministic code, never a model arg: the
   adapter resolves the girl's latest un-cancelled question event
   (`DOCTOR_MESSAGE` direction=manager with a `question` payload key). The
   one-open-question belt (task 5) guarantees at most one is open. No open question →
   `question_event_id=None`, inbox step skipped (ruling still recorded — tolerant).
4. **Question-stage state on the doctor side.** Three additive snapshot fields:
   `question_board_mid`, `question_card_mid` (repaint + rebuild targets, design §4.3) and
   `question_glyph: str | None` (❓/🟢/🔴/🚫 — the rebuild's title source; the doctor side
   cannot read candidate_events, so the glyph is stamped at each transition and cleared
   at dispatch).
5. **Header at dispatch of a question-born girl.** `open_case_surface` currently writes a
   header only when `snapshot.header is None`; a question-born case already has a
   passport-less header. Fix inside the design's «open_case_surface runs unchanged (same
   topic)» intent: REPLACE the header when `header.passport_file_id is None` (upgrade to
   the full CollectedSet header) and clear `question_glyph`.
6. **Scene detection** (design §4.3): scene 1 ⇔ the case snapshot has NO header
   (fresh `get_or_create`); scene 2 ⇔ header exists (live topic, or swept — healed via
   the existing `ensure_topic`).
7. **Inbox answer message ids.** No group/DM message exists for a ruling (delete-at-press)
   → the inbox event stores `topic_message_id=0`; `answers_topic_message_id` resolves
   from the question event (closes the `[m…]` open question); a later manager reply to
   that inbox item finds no anchor and the answered-bookkeeping no-ops (logged inside the
   existing `_close_answered_inbox_item` catch — accepted; a follow-up ask is a new
   scene-2 question anyway). `sender_name` = the RU clinician label («Врач» / «Главврач» /
   «Медсестра») — persisted display data like existing sender pseudonyms.
8. **Tool refusal strings for the new gates** (English brain signals, `ProducerMsg`):
   `SURROGATE_DENIED_PRE_ENTRY`, `DONOR_DENIED_PRE_ENTRY`, `QUESTION_ALREADY_OPEN`,
   `QUESTION_ALREADY_ANSWERED`, `REPEAT_FACTS_REQUIRED`, `PROGRAM_REQUIRED` — exact texts
   in tasks 5/8/9.
9. **Pre-entry full-stop popup routing.** New GateCause member `"pre_entry_stop"`
   (surrogate denied pre-entry AND donor closed by age or ruling, with NO real d1
   reject); `popup_for_cause` maps it to the owner-approved «🔴 Врач отказал до
   анализов — девушку можно только в архив»; the existing `rejected_stop` keeps its
   shipped popup. The gate-cause↔popup drift-lock forces the pairing.
10. **Flight gate on a surrogate pre-entry deny.** Design §4.7 names ONLY the 💉 DIF
    cause + 🧪 alive; the ✈️ flight cause is deliberately NOT extended (a pre-entry deny
    without full stop leaves flight painting to the existing chain). No flight change.
11. **List row placement.** The question line + expandable append to the row's state
    lines (the `_append_idle_plan_hint` pattern) while the question is OPEN only —
    closed rulings reach the list through the idle (💤) winner.
12. **`repeat_entry` answer mapping to the line color:** `yes`/`when` → allowed (🟢),
    `no` → denied (🔴) — mirrors the pre-entry `answer` vocabulary.
13. **Timezone registry.** The new question line/fold reads event dates in Tashkent —
    `timezone.md`'s own sync clause REQUIRES a table row; applied under the standing
    applied-sync exception and listed in the hand-off «⚠️ Owner — proposals» (task 15).
14. **Logging pairs.** New paired flows: `producer_tool_ask_doctor_started/completed`,
    `producer_tool_cancel_question_started/completed`,
    `doctor_question_born_started/completed` is NOT used — topic birth reuses the
    existing `doctor_topic_opened_started/completed` pair inside
    `open_question_surface`'s `bound_contextvars(flow_run_id=…)` block, plus single
    business events `doctor_question_born`, `pre_entry_decision_committed`,
    `doctor_question_cancelled`, `question_ruling_repaint_failed` (ERROR). The park-wide
    pairing guard is satisfied (started/completed both emitted where either is).

## 5. Task graph

Topological order (deps in brackets; `[P]` = independently executable once deps done):
1. T1 vocabulary foundations — enums, payload map, hooks, drift-locks
2. T2 question read-model (fold + wiring + HISTORY) [T1]
3. T3 doctor-side question birth (port + adapter + board) [T1]
4. T4 round-less case branches [T3]
5. T5 `ask_doctor` producer tool [T2, T3]
6. T6 `record_decision` kind=pre_entry + sink [T1, T2]
7. T7 ruling cascade surface + repeat-entry parity [T3, T6]
8. T8 `cancel_doctor_question` [T2, T3]
9. T9 gate feed (donor/surrogate closures, popups, program gate, STATE) [T2]
10. T10 full-stop 3-button keyboard + dispatch popup [T9]
11. T11 manager card/list/idle renders [T2]
12. T12 doctor brain + contract pins + belt grep [T1, T6] `[P with 13,14]`
13. T13 manager brain + responsibility map [T5] `[P with 12,14]`
14. T14 lab poller dedup (design row 17) — NO deps `[P]`
15. T15 knowledge-sync (specs, catalogs, registries, skill, applied-sync) [T1–T13]
16. T16 final verification gate (full suite, mypy/lint changed set, mock parity) [all]

Every task: failing test → run (expect FAIL) → minimal impl → run (expect PASS) →
commit with explicit pathspecs. Commit messages: `feat(f9-T<n>): <what>` /
`refactor(f9-T14): …`.

---

### Task 1 — Vocabulary foundations: `pre_entry` everywhere the code dispatches on it

**Files:**
- Modify: `libs/flows/observer_proposals.py` (enum member `:49-57`, payload map
  `:196-205`, `_DECISION_HOOK_KINDS` `:661-667`)
- Modify: `apps/doctor/services/decision_rights.py` (`DecisionKind` `:31-36`)
- Modify: `apps/doctor/features/dialog/handlers.py` (`_DECISION_KINDS` map `:79-83`)
- Modify: `apps/potential/models/enums.py` (`EventType` after `:67`)
- Test (new): `tests/apps/doctor/test_facts_kind_vocabulary_drift.py`
- Test (extend): `tests/libs/flows/test_observer_proposals_properties.py` (the module
  that already exercises `_classify_reply`)

**Interfaces (produces):**
- `ObserverProposalKind.PRE_ENTRY = "pre_entry"` (mapped to `DecisionPayload`, member of
  `_DECISION_HOOK_KINDS`, member of handlers' `_DECISION_KINDS` →
  `DecisionKind.PRE_ENTRY`).
- `DecisionKind.PRE_ENTRY = "pre_entry"` — NOTE: `resolve_voiced_actor` needs NO logic
  change (verified `decision_rights.py:69-83`: the `kind` arg is read ONLY by the nurse
  branch, so doctor+chief already pass for the new kind in group 1 and the nurse stays
  repeat-entry-only — the design §4.5 matrix holds by construction).
- `EventType.PRE_ENTRY_DECISION = "pre_entry_decision"`,
  `EventType.DOCTOR_QUESTION_CANCELLED = "doctor_question_cancelled"`.

**Steps:**
- [ ] 1. Failing test — classification (extends the RED probe):

```python
def test_facts_kind_pre_entry_classifies_as_pre_entry() -> None:
    posted = ReplyPosted(
        body="deny", is_confirm=True,
        facts_raw='{"kind": "pre_entry", "answer": "no"}', msg_ids=(5,),
    )
    kind, confidence = _classify_reply(posted)
    assert kind is ObserverProposalKind.PRE_ENTRY
    assert confidence is ProposalConfidence.CONFIDENT
```

- [ ] 2. Failing test — FACTS-vocabulary drift-lock (design §5.1; source-grep,
  testing.md §27), `tests/apps/doctor/test_facts_kind_vocabulary_drift.py`:

```python
"""f9 §4.5 drift-lock: every FACTS decision kind the doctor brain names must be
an ObserverProposalKind member — an unknown kind falls back to VERDICT and a
pre-entry deny would commit a REAL reject (grill §5.1)."""
import re
from pathlib import Path

from libs.flows.observer_proposals import ObserverProposalKind

_REPO = Path(__file__).resolve().parents[3]
_BUNDLE = _REPO / "ai" / "surfaces" / "doctor-operator"


def test_every_brain_facts_kind_is_an_enum_member() -> None:
    text = "\n".join(
        p.read_text(encoding="utf-8") for p in sorted(_BUNDLE.rglob("*.md"))
    )
    kinds = set(re.findall(r'"kind":\s*"([a-z_]+)"', text))
    assert kinds, "the brain names no FACTS kinds — the grep went stale"
    members = {m.value for m in ObserverProposalKind}
    assert kinds <= members, f"brain names unknown kinds: {kinds - members}"


def test_pre_entry_is_a_decision_hook_kind() -> None:
    from libs.flows.observer_proposals import _DECISION_HOOK_KINDS

    assert ObserverProposalKind.PRE_ENTRY in _DECISION_HOOK_KINDS
```

  (The first test is GREEN at birth — a lock pinning correct state, the
  `test_gate_cause_popup_drift.py` precedent; the second is RED until the member lands.)
- [ ] 3. Run both: `pytest tests/apps/doctor/test_facts_kind_vocabulary_drift.py
  tests/libs/flows/ -k "pre_entry" -v` → expect FAIL (`AttributeError: PRE_ENTRY`).
- [ ] 4. Implement: add `PRE_ENTRY = "pre_entry"` to `ObserverProposalKind` (after
  `PROGRAM_SWITCH`); add `ObserverProposalKind.PRE_ENTRY: DecisionPayload` to
  `_PAYLOAD_MODEL_BY_KIND`; add to `_DECISION_HOOK_KINDS`; add
  `PRE_ENTRY = "pre_entry"` to `DecisionKind`; add
  `ObserverProposalKind.PRE_ENTRY: DecisionKind.PRE_ENTRY` to handlers'
  `_DECISION_KINDS`; add the two `EventType` members with comments
  `# f9 §4.6: the pre-entry ruling` / `# f9 §4.9: manager withdrew the question`.
- [ ] 5. Run: same command → PASS. Also
  `pytest tests/libs/flows/ tests/apps/doctor/ -q` → no regressions.
- [ ] 6. Commit: `git add libs/flows/observer_proposals.py
  apps/doctor/services/decision_rights.py apps/doctor/features/dialog/handlers.py
  apps/potential/models/enums.py tests/apps/doctor/test_facts_kind_vocabulary_drift.py
  <classification test file>` then `git commit -m "feat(f9-T1): pre_entry decision
  vocabulary + FACTS drift-lock"`.

**AMENDED @Execute 2026-07-20 (plan defect — divergence rule §5).** The original DoD
said «NO brain file changed yet» AND «doctor suite green»; those two contradict each
other against the SHIPPED enum-driven pin
`test_brain_contract.py::test_decision_kind_vocabulary_pinned`, which asserts the brain
names `` `<value>` `` for EVERY `DecisionKind` member. Adding `DecisionKind.PRE_ENTRY`
therefore reds that test until the brain names the kind. Design §4.5 explicitly allows
(indeed prefers) the same commit: «the enum member MUST ship in the SAME commit as any
brain rule naming the kind». Resolution: **T1 also ships the doctor-brain «Pre-entry
questions» section** (the T12 rule content — `dev-ai-brain` invoked first). T12 keeps
the rest: the `record_decision` tool-description sync in `CLAUDE.md` (it names the
`condition`/`full_ru`/`full_uz` args that only exist once T6 lands the schema), the
belt grep, and the contract re-run.

**DoD:** the RED probe now yields `(PRE_ENTRY, CONFIDENT)`; the drift-lock is in the
suite; the doctor-brain rule naming the kind ships in this SAME commit (design §4.5
mitigation), the `CLAUDE.md` arg sync waits for T12/T6.
**Risk/rollback:** additive enums — revert the commit; no data written with the new
values until later tasks.

---

### Task 2 — Question read-model: `compute_question_state` + fold/card/row wiring + HISTORY

**Files:**
- Create: `apps/potential/services/track_state/question_state.py`
- Modify: `apps/potential/services/track_state/fold.py` (`FoldedStates` `:66-94`,
  `fold_card_states` `:193-231`, `build_candidate_row` `:233-270`)
- Modify: `apps/potential/models/card_data.py` (additive field)
- Modify: `apps/potential/models/list_page.py` (`CandidateRow` additive field `:39-75`)
- Modify: `apps/potential/services/advisor_context.py` (`_DOCTOR_EVENTS` `:46-54`,
  `_EVENT_RENDERERS` — extend `DOCTOR_MESSAGE` branch, add two renderers)
- Test (new): `tests/apps/potential/services/track_state/test_question_state.py`
- Test (extend): `tests/apps/potential/services/test_advisor_context.py`

**Interfaces (produces):**

```python
class QuestionStateKind(StrEnum):
    NONE = "none"
    OPEN = "open"
    ALLOWED = "allowed"
    DENIED = "denied"


@dataclass(frozen=True, slots=True)
class QuestionState:
    kind: QuestionStateKind = QuestionStateKind.NONE
    ask_date: date | None = None
    close_date: date | None = None
    ask_event_id: int = 0
    program: str | None = None       # LabLinkProgram value of the ASKED program
    question_ru: str = ""
    question_uz: str = ""
    answer_ru: str = ""
    answer_uz: str = ""
    clinician_kind: str | None = None  # ClinicianKind value
    surrogate_denied_pre_entry: bool = False
    donor_denied_pre_entry: bool = False


def compute_question_state(events: list[CandidateEvent]) -> QuestionState: ...
```

Consumed by: tasks 5 (belt), 8 (cancel belt), 9 (gates + STATE), 11 (renders).
Threaded as `PotentialCardData.question: QuestionState`
(`field(default_factory=QuestionState)`), `FoldedStates.question`,
`CandidateRow.question` — all additive with defaults so legacy constructors build.

**Fold semantics (the ONE source — design §4.11):**
- The LATEST `DOCTOR_MESSAGE` (direction=`manager`, payload has `question`) is the
  question anchor. It is OPEN until a later event references its id via
  `question_event_id`: `PRE_ENTRY_DECISION` (answer `no`→DENIED else ALLOWED),
  `REPEAT_ENTRY_DECISION` (`no`→DENIED, `yes`/`when`→ALLOWED), or
  `DOCTOR_QUESTION_CANCELLED` (→ NONE — the line disappears; HISTORY keeps the reason).
- A later ruling on the SAME question supersedes (latest wins by event id).
- `answer_ru/answer_uz` = the ruling's `full_ru/full_uz`; `question_ru/uz` = the
  question payload's `text_ru` / `text_uz`.
- Dates: `ev.created_at.astimezone(TASHKENT).date()`.
- Closure flags are CHRONOLOGICAL per program family, independent of the current
  question: for family surrogate ∈ {surrogate, surrogate_donor} and family donor ∈
  {donor, surrogate_donor}, walk events in order; a `PRE_ENTRY_DECISION` for a program
  in the family sets the family flag to `answer == "no"`; a later `DOCTOR_VERDICT` with
  `duty == "surrogate_verdict"` clears the surrogate flag, `duty == "donor_verdict"`
  clears the donor flag (a REAL verdict supersedes the provisional ruling — design §4.7).

**Steps:**
- [ ] 1. Failing tests (parametrized; factory helper `_ev(event_type, payload, id, ...)`
  mirroring the sibling fold tests in
  `tests/apps/potential/services/track_state/` — copy the local `CandidateEvent`
  construction pattern from `test_fold.py`/nearest module):

```python
def test_open_question() -> None:
    events = [_question_ev(id=10, text_ru="можно ли её?", program="surrogate")]
    q = compute_question_state(events)
    assert q.kind is QuestionStateKind.OPEN
    assert q.ask_event_id == 10
    assert q.program == "surrogate"


def test_pre_entry_deny_closes_and_flags_surrogate() -> None:
    events = [
        _question_ev(id=10, program="surrogate"),
        _pre_entry_ev(id=11, question_event_id=10, program="surrogate",
                      answer="no", full_ru="нельзя — гипертония"),
    ]
    q = compute_question_state(events)
    assert q.kind is QuestionStateKind.DENIED
    assert q.surrogate_denied_pre_entry is True
    assert q.donor_denied_pre_entry is False


def test_later_real_verdict_supersedes_the_flag() -> None:
    events = [
        _question_ev(id=10, program="surrogate"),
        _pre_entry_ev(id=11, question_event_id=10, program="surrogate", answer="no"),
        _doctor_verdict_ev(id=12, duty="surrogate_verdict", kind="approved"),
    ]
    assert compute_question_state(events).surrogate_denied_pre_entry is False


def test_cancel_removes_the_line() -> None:
    events = [
        _question_ev(id=10, program="donor"),
        _cancel_ev(id=11, question_event_id=10),
    ]
    assert compute_question_state(events).kind is QuestionStateKind.NONE


def test_repeat_entry_when_maps_to_allowed() -> None:
    events = [
        _question_ev(id=10, program="surrogate"),
        _repeat_ev(id=11, question_event_id=10, answer="when",
                   when_date="2026-03-01"),
    ]
    assert compute_question_state(events).kind is QuestionStateKind.ALLOWED
```

- [ ] 2. Run: `pytest tests/apps/potential/services/track_state/test_question_state.py
  -v` → FAIL (ImportError — new module, exempt-red).
- [ ] 3. Implement `question_state.py` (~90 lines): single pass over events; module
  docstring cites design §4.11 + the ONE-fold rule.
- [ ] 4. Wire: `FoldedStates.question: QuestionState =
  field(default_factory=QuestionState)`; compute in `fold_card_states`
  (`question=compute_question_state(events)`); thread into `PotentialCardData.question`
  (card_service `question=f.question`) and `CandidateRow.question` (fold
  `build_candidate_row`). Run the fold tests + `pytest tests/apps/potential -q`.
- [ ] 5. Failing test — HISTORY renderers (extend the advisor renderer module):

```python
def test_history_renders_question_and_ruling_and_cancel() -> None:
    assert "question to the doctor" in _render_body(_question_ev(id=10))
    body = _render_body(_pre_entry_ev(id=11, question_event_id=10,
                                      program="surrogate", answer="no",
                                      clinician_kind="doctor",
                                      motivation="гипертония"))
    assert body.startswith("pre-entry ruling (doctor): no")
    assert "гипертония" in body
    assert "question withdrawn" in _render_body(_cancel_ev(id=12,
                                                           question_event_id=10))
```

- [ ] 6. Implement renderers in `advisor_context.py`:
  - extend the `DOCTOR_MESSAGE` renderer: `if "question" in p and
    p.get("direction") == "manager": return f"question to the doctor:
    «{p.get('text_ru', '')}»"` (keep the existing branches);
  - `EventType.PRE_ENTRY_DECISION: lambda ev, p: ("pre-entry ruling
    ({kind}): {answer}" + optional " from {when_date}" + optional
    " — «{motivation}»" + optional " ({condition})")` — mirror the
    REPEAT_ENTRY_DECISION shape at `:207`;
  - `EventType.DOCTOR_QUESTION_CANCELLED: lambda ev, p:
    f"question withdrawn by the manager{_q(p)}"`;
  - add `EventType.PRE_ENTRY_DECISION` to `_DOCTOR_EVENTS` (design §4.6-1 readers
    checklist; `DOCTOR_MESSAGE` stays out — the doctor STATE reads questions through
    `CaseBrainFacts.open_questions_ru`, not HISTORY).
- [ ] 7. Run both test modules → PASS; run `pytest tests/apps/potential -q` → green.
- [ ] 8. Commit (explicit pathspecs, message
  `feat(f9-T2): compute_question_state fold + HISTORY renderers`).

**DoD:** the fold answers all five scenarios above; `PotentialCardData.question` exists
with a default so every existing constructor still builds (prove: full potential suite
green).
**Risk/rollback:** pure additive fold — revert commit.

---

### Task 3 — Doctor-side question birth: port `ask_question` + `open_question_surface`

**Files:**
- Modify: `libs/doctor_link/__init__.py` (`DoctorDispatcher` Protocol `:57-88`)
- Modify: `apps/doctor/adapters/doctor_link.py` (`BoardDoctorDispatcher`)
- Modify: `apps/doctor/services/board_service.py` (`DoctorBoardService`)
- Modify: `apps/doctor/models/snapshot.py` (`CaseHeader.passport_file_id`,
  3 additive snapshot fields)
- Modify: `apps/doctor/repositories/case_repo.py` (`set_pending_question`)
- Test: extend `tests/apps/doctor/services/test_board_service.py` (service) + the
  case-repo test module under `tests/apps/doctor/` (repo — real test-PG).

**Interfaces (produces):**

**AMENDED @Execute 2026-07-20 (divergence rule §5).** The 9-kwarg signature below
needs `# noqa: PLR0913`, and `tests/tooling/dry/test_size_ratchets.py::
test_noqa_counts_do_not_grow` is a SHRINK-ONLY ratchet — «fix the code instead of
suppressing». Resolution: the nine args become ONE frozen seam payload
`QuestionAsk` in `libs/doctor_link` (stdlib-only, the port's existing convention),
so `ask_question(self, ask: QuestionAsk) -> int`. Same fields, same behaviour, no
suppression; it also matches the f8 fix-pass direction (typed payloads over long
kwarg lists). T5 builds a `QuestionAsk` instead of passing nine kwargs.

```python
# libs/doctor_link — DoctorDispatcher gains (stdlib-only types):
async def ask_question(
    self,
    *,
    contact_id: int,
    program: LabLinkProgram,
    text_ru: str,
    sender_name: str,
    sender_id: int | None,
    girl_name: str,
    manager: str | None,
    passport_file_id: str | None,
    files: Sequence[tuple[str, str]] = (),  # (file_id, "photo"|"document")
) -> int:
    """f9 §4.3: deliver a doctor-bound question about the girl; scene 1 births
    her case+topic (❓), scene 2 posts into the existing topic. Returns the
    posted question message id. Raises DoctorNotConfiguredError on an unseeded
    registry."""

# case_repo:
async def set_pending_question(self, case_id: int, value: bool) -> None:
    # UPDATE call_bot.doctor_cases
    #    SET pending_question=$2, last_activity_at=now() WHERE id=$1

# board_service:
async def open_question_surface(
    self, *, case: DoctorCase, cfg: DoctorGroupConfig, program: LabLinkProgram,
    girl_name: str, manager: str | None, passport_file_id: str | None,
) -> int:  # thread_id
```

Snapshot (additive, read-both — database.md §20):

```python
class CaseHeader(BaseModel):
    passport_file_id: str | None      # was: str — question-born cases have none
    ...

class DoctorCaseSnapshot(BaseModel):
    ...
    question_board_mid: int | None = None
    question_card_mid: int | None = None
    question_glyph: str | None = None   # ❓ / 🟢 / 🔴 / 🚫; None = not question-stage
```

**Behaviour (design §4.3, items 6/7/12/14):**
- Adapter `ask_question`: duty is ALWAYS `"surrogate_verdict"` (item 5 — everything to
  doctor 1; routing is NOT an arg). Resolve holder+cfg (raise `DoctorNotConfiguredError`
  loud); `case = get_or_create(...)`; read snapshot.
  - `snapshot.header is None` → **scene 1**: `thread_id = await
    self._board.open_question_surface(...)`.
  - else → **scene 2**: `thread_id = case.topic_thread_id` or the existing heal
    `await self._board.ensure_topic(case.id, operator_id=0)`; board + title untouched.
  - Deliver files + the named message `f"{sender_name}:\n{text_ru}"` + their
    `delivered_refs` rows — EXTRACT the delivery half of `deliver_manager_message`
    (`doctor_link.py:227-268`) into a private
    `async def _deliver_named(self, cfg, case, thread_id, *, text_ru, sender_name,
    files, reply_to_message_id, sender_id) -> int` and call it from BOTH methods
    (byte-identical behaviour for the old path — the existing
    `deliver_manager_message` tests stay green untouched).
  - `await self._case_repo.set_pending_question(case.id, True)`.
  - `logger.info("doctor_question_born", case_id=…, contact_id=…, scene=1|2,
    message_id=…)`.
- `open_question_surface`:
  1. Build+persist `CaseHeader(passport_file_id=passport_file_id, program=program,
     girl_name=girl_name, passport_name=None, manager=manager, checklist=[])` (only when
     `snapshot.header is None`).
  2. `thread_id = ensure_personal_topic(group_id=cfg.tg_group_id,
     key=f"case:{case.id}", name=topic_title(passport_name=None, girl_name=girl_name,
     manager=manager, glyphs="❓"), icon_custom_emoji_id=
     PROGRAM_TOPIC_ICON.get(program))`.
  3. First-stage pinned card via new private
     `_post_question_card(case_id, cfg, thread_id, header, glyph) -> int`:
     caption `f"{glyph} {board_caption(program=header.program,
     girl_name=header.girl_name, dispatch_date=business_today())}"`; photo present →
     `post_card_photo(..., kb=InlineKeyboardMarkup(inline_keyboard=[]))` — NO buttons —
     else `self._sender.send_message(cfg.tg_group_id, message_thread_id=thread_id,
     text=caption, parse_mode="HTML")`; then `pin_chat_message`; append the id to
     `pinned_message_ids` (the post-sweep rebuild re-pins from that list — item 6).
     NOTE aiogram rejects an empty keyboard list? It does not (empty inline_keyboard is
     legal), but prefer `kb=None`-free path: `post_card_photo` requires `kb` — pass
     `InlineKeyboardMarkup(inline_keyboard=[])`; the mock server accepts it (verify in
     the task's integration test — if Telegram-mock validation rejects empty keyboards,
     post the photo via `self._sender.send_photo(..., caption=…, parse_mode="HTML")`
     directly instead; the assertion target is «no buttons on the first-stage card»).
  4. Board card EXACTLY ONCE at birth (item 7): same caption, keyboard = ONLY the 📂
     jump button —
     `InlineKeyboardMarkup(inline_keyboard=[[topic_jump_button(
     DoctorBoardTemplates.topic_btn(), jump_url=jump_link(cfg.tg_group_id, thread_id),
     callback_data=DoctorCardCb(act=DoctorCardAction.TOPIC,
     cid=case.id).pack())]])`; photo-or-text like step 3; posted to
     `GENERAL_THREAD_ID`. NO 📋 list toggle ever (item 7).
  5. `set_topic_thread(case.id, thread_id, created_by=0)`.
  6. Stamp snapshot: `question_board_mid`, `question_card_mid`,
     `question_glyph="❓"` via `apply_to_snapshot`.
  7. Wrap 2–6 in `bound_contextvars(flow_run_id=str(uuid4()))` with the existing
     `doctor_topic_opened_started` / `doctor_topic_opened_completed` pair (`force_ru()`
     first — every render entrypoint).

**Steps:**
- [ ] 1. Failing repo test: `set_pending_question(case_id, True)` flips the column AND
  bumps `last_activity_at`; `overdue_topics(cutoff)` then EXCLUDES the case even when
  idle past cutoff (item 16 — the hold goes live). Use the existing case-repo test
  fixtures (real test-PG).
- [ ] 2. Failing service test (mock `GroupSender`/`TopicService` per the existing
  board-service test pattern): scene 1 — `ask_question` on a fresh case creates the
  topic with a ❓ title + `PROGRAM_TOPIC_ICON[program]`, posts + pins a first-stage card
  with NO reply markup, posts EXACTLY ONE board card whose keyboard has only the 📂 jump
  button, delivers the named question message UNPINNED, sets `pending_question=True`,
  stamps `question_*` snapshot fields. Text-card twin: `passport_file_id=None` →
  `send_message` (no photo call). Scene-2 twin: header exists → NO topic create, NO
  board post, NO title edit; message delivered; `pending_question=True`.
- [ ] 3. Run → FAIL (`AttributeError: ask_question`).
- [ ] 4. Implement (snapshot fields first — run
  `pytest tests/apps/doctor -q` after the `CaseHeader` widening to prove read-both).
- [ ] 5. Run task tests → PASS; `pytest tests/apps/doctor tests/libs -q` → green.
- [ ] 6. Commit `feat(f9-T3): question birth — ask_question port + open_question_surface`.

**DoD:** both scenes proven by tests incl. the photo/text twin; a swept scene-2 topic
heals through the untouched `ensure_topic`; `deliver_manager_message` behaviour
byte-identical (its existing tests untouched and green).
**Risk/rollback:** `CaseHeader` widening is forward-compatible; revert = one commit; no
persisted snapshot gains the new fields until a question is asked.

---

### Task 4 — Round-less (question-born) case: STATE, ОЖИДАЕТСЯ, rebuild, dispatch re-title

**Files:**
- Modify: `apps/doctor/services/dialog_service.py` (`_first_turn_prompt` `:231-273`)
- Modify: `apps/doctor/services/expected_line.py` (`build_expected_line`)
- Modify: `apps/doctor/services/board_service.py` (`_rebuild_rounds` `:378`,
  `ensure_topic` title, `open_case_surface` `:185-261`)
- Tests: extend `tests/apps/doctor/services/test_dialog_service.py`,
  `tests/apps/doctor/services/test_board_service.py`, and the expected-line test module
  beside them.

**Behaviour:**
- `_first_turn_prompt`: when `latest is None` (rounds empty — the question-born case,
  grill §5.2) SKIP `collected_set` and `build_verdict_state` entirely:

```python
if latest is None:
    facts = await self._history.case_brain_facts(case.contact_id)
    header = snapshot.header
    program = header.program if header is not None else ""
    name = (header.passport_name or header.girl_name) if header else "—"
    state_block = "\n".join(
        line for line in (
            f"pre-entry question stage — no delivered set yet",
            facts.age_line_ru,
        ) if line
    )
    # observer lines append below exactly as today (open questions carry [m…])
```

  then fall through to the shared observer-lines + PLACE/HISTORY/STATE/INPUT assembly
  (refactor the tail of `_first_turn_prompt` so both branches share it — one return).
- `expected_line_for`: pass `open_question=bool(facts.open_questions_ru)` into
  `build_expected_line(snapshot=…, plan_remaining_ru=…, open_question=…)`; in
  `build_expected_line`, when there is no round and `open_question` is true return
  `"ОЖИДАЕТСЯ: решение врача по открытому вопросу"` (RU is correct here — runtime prompt
  content, not a brain rule file).
- `_rebuild_rounds`: first lines —

```python
if not snapshot.rounds:
    mid = await self._post_question_card(
        case_id, cfg, thread_id, header,
        glyph=snapshot.question_glyph or "❓",
    )
    await self._case_repo.apply_to_snapshot(
        case_id, lambda s: s.model_copy(update={"question_card_mid": mid})
    )
    return
```

- `ensure_topic`: when rounds are empty and `question_glyph` is set, pass
  `glyphs=snapshot.question_glyph` into the `topic_title(...)` used for
  `ensure_personal_topic` (a healed question topic is reborn under its true glyph, not
  🔵).
- `open_case_surface` (grill §5.6 + clarify 5):
  - header upgrade: replace `if snapshot.header is None:` with
    `if snapshot.header is None or snapshot.header.passport_file_id is None:` and in the
    same `apply_to_snapshot` update also `{"question_glyph": None}` (question stage
    ends at dispatch);
  - unconditional re-title after `ensure_personal_topic`:

```python
try:
    await self._sender.edit_forum_topic(
        cfg.tg_group_id, thread_id,
        name=topic_title(passport_name=cs.passport_name,
                         girl_name=girl_name, manager=manager),
    )
except TelegramBadRequest:
    pass  # not modified — the normal freshly-created-topic path
except _DEGRADE_ERRORS as exc:
    logger.error("doctor_topic_retitle_failed", case_id=case.id, error=str(exc))
```

  (`TelegramBadRequest` first — quiet idempotence; remaining degrade at ERROR per the
  existing `_repaint_decided` precedent.)

**Steps:**
- [ ] 1. Failing tests: (a) `_first_turn_prompt` on a rounds-empty snapshot returns a
  prompt containing `"pre-entry question stage"` AND never calls
  `collected.collected_set` (assert the mock was not awaited — the grill §5.2 crash
  guard); (b) `build_expected_line(snapshot=DoctorCaseSnapshot(),
  plan_remaining_ru=(), open_question=True)` ==
  `"ОЖИДАЕТСЯ: решение врача по открытому вопросу"` (RED probe extension);
  (c) `_rebuild_rounds` on a question-born snapshot (header set, no rounds) re-posts +
  re-pins ONE first-stage card and records the new `question_card_mid`; (d)
  question-born-then-dispatched twin: `open_case_surface` on a case whose header has
  `passport_file_id=None` REPLACES the header with the CollectedSet one, clears
  `question_glyph`, and calls `edit_forum_topic` with a 🔵 title.
- [ ] 2. Run → FAIL. 3. Implement. 4. Run → PASS + `pytest tests/apps/doctor -q` green.
- [ ] 5. Commit `feat(f9-T4): round-less case branches + dispatch re-title`.

**DoD:** all four scenarios green; the crash path (send 0) is structurally unreachable
(no `collected_set` call on the branch).
**Risk/rollback:** the re-title is degrade-only; revert = one commit.

---

### Task 5 — `ask_doctor` producer tool (manager side)

**Files:**
- Modify: `apps/potential/mcp_producer_tools.py` (new schema + runner + registration)
- Modify: `apps/potential/mcp_producer_messages.py` (new strings)
- Test (new): `tests/apps/potential/test_mcp_producer_ask_doctor.py` — mirror the
  structure of `tests/apps/potential/test_mcp_producer_tools.py` (the existing
  producer-tool module; keep the new file separate for size)

**Interfaces:**

```python
_ASK_DOCTOR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "text_ru": {"type": "string",
                    "description": "the question to the doctor, Russian"},
        "text_uz": {"type": "string",
                    "description": "the card mirror of the question, Uzbek"},
        "program": {"enum": _PROGRAMS,
                    "description": "which program the ask concerns — REQUIRED"},
        "kind": {"enum": ["pre_entry", "repeat_entry", "other"],
                 "description": "what gets recorded from the answer"},
        "repeat_source": {
            "enum": ["history", "manager"],
            "description": "repeat_entry only: completed program seen in "
                           "HISTORY, or the manager's word with nothing on "
                           "record"},
        "repeat_birth": {"type": "string",
                         "description": "repeat_entry only: when she gave "
                                        "birth, YYYY-MM"},
        "repeat_cesarean": {"type": "boolean",
                            "description": "repeat_entry only: was it a "
                                           "cesarean"},
    },
    "required": ["text_ru", "text_uz", "program", "kind"],
}
```

New `ProducerMsg` lines (English brain signals):

```python
QUESTION_ALREADY_OPEN = (
    "refused: a doctor question is already open for this girl — wait for "
    "the answer or cancel it first"
)
REPEAT_FACTS_REQUIRED = (
    "error: kind=repeat_entry needs repeat_source, repeat_birth (YYYY-MM) "
    "and repeat_cesarean"
)
SURROGATE_DENIED_PRE_ENTRY = (
    "the doctor closed the surrogate program pre-entry (before analyses)"
)
DONOR_DENIED_PRE_ENTRY = "the doctor denied her as a donor pre-entry"

@staticmethod
def question_sent(message_id: object) -> str:
    return f"question sent: message_id={message_id}"
```

**Runner `_run_ask_doctor` (order fixed — design §4.1):**
1. `_not_confirmed(ctx, "ask_doctor")`; 2. `_no_contact(ctx, "ask_doctor")`;
3. parse args: `text_ru`/`text_uz` non-empty (`_error` on missing), `program` in
   `_PROGRAMS`, `kind` in the 3-set; `kind == "repeat_entry"` → all three repeat facts
   present and `repeat_birth` matches `^\d{4}-\d{2}$` else
   `_error(ProducerMsg.REPEAT_FACTS_REQUIRED)` (§4.18-C1 re-homed);
4. open a request sub-container; `card = fetch_card(...)`;
5. belt ONE-OPEN-QUESTION: `if compute_question_state(card.events).kind is
   QuestionStateKind.OPEN: return _refuse(ctx, "ask_doctor", contact_id,
   ProducerMsg.QUESTION_ALREADY_OPEN)`;
6. belt AGE/PROGRAM: `row = passports.latest_for_contact(contact_id)`;
   `block = _program_gate(program, row.dob if row else None, card.contact.age,
   card.events)` → `_refuse` on a reason (donor >31 instant refusal, >40 stop,
   `DONOR_AGE_UNVERIFIABLE` for donor asks with no age — all EXISTING gate wording;
   task 9 extends the same gate with the pre-entry closures);
7. resolve manager pseudonym (the `deliver_to_doctor` pattern `:1078-1080`); files =
   `[(ctx.file_id, "photo" if ctx.file_kind == "photo" else "document")]` when
   `ctx.file_id` — CODE-supplied, never a model arg;
8. `posted = await dispatcher.ask_question(contact_id=…, program=…, text_ru=…,
   sender_name=name, sender_id=ctx.telegram_id, girl_name=card.contact.name or "",
   manager=name, passport_file_id=row.telegram_file_id if row else None,
   files=files)` — `DoctorNotConfiguredError` is NOT caught (registry mis-seed = bug →
   `mcp_tool_crashed` choke point);
9. `ctx.signals.deliver_committed = True`; `ctx.signals.delivered_message_id = posted`;
10. write the question event (the `deliver_to_doctor` payload shape + the additive
    `question` key — design §4.2):

```python
await events.append(
    contact_id=contact_id,
    event_type=EventType.DOCTOR_MESSAGE,
    payload={
        "direction": "manager",
        "section": "doctor",
        "text_ru": text_ru,
        "text_uz": text_uz,
        "sender_name": name,
        "file_ids": [ctx.file_id] if ctx.file_id else [],
        "topic_message_id": posted,
        "group_key": posted,
        "answers_topic_message_id": None,
        "dialog_id": ctx.signals.dialog_id,
        "question": {
            "kind": kind,
            "program": program,
            "repeat": (
                {"source": repeat_source, "birth": repeat_birth,
                 "cesarean": repeat_cesarean}
                if kind == "repeat_entry" else None
            ),
        },
    },
    created_by=ctx.telegram_id,
)
```

11. paired logs `producer_tool_ask_doctor_started` (top) /
    `producer_tool_ask_doctor_completed` (end, with `contact_id`, `program`, `kind`,
    `topic_message_id`); refusals ride the `_refuse` choke point
    (`producer_tool_ask_doctor_refused`).
12. return `_text(ProducerMsg.question_sent(posted))`.
Register the tool in `register()` with description: `"Ask the girl's DOCTOR a question
BEFORE any lab workup (repeat entry, pre-entry health, program asks). The girl must be
open in the dialog; her first question creates her doctor topic. Code verifies: one open
question, age gates, repeat facts. Use after the ✅ confirm."` — surface
`MANAGER_ANALYSES`.

**Steps:**
- [ ] 1. Failing tests (AsyncMock the container deps per the sibling producer-tool
  tests): (a) happy path calls `dispatcher.ask_question` and appends a DOCTOR_MESSAGE
  whose payload carries the `question` key with `kind`/`program`; (b) one-open-question
  refusal (card events contain an open question → refused, dispatcher NOT called);
  (c) repeat facts missing → `REPEAT_FACTS_REQUIRED`, no side effects; (d) donor ask on
  a 33-year-old → refused via the existing donor gate wording; (e) not-confirmed turn →
  `NOT_CONFIRMED`. Twins (b)+(a) = ask↔blocked pair.
- [ ] 2. Run → FAIL (tool absent). 3. Implement. 4. Run → PASS +
  `pytest tests/apps/potential -q` green.
- [ ] 5. Commit `feat(f9-T5): ask_doctor producer tool + belts`.

**DoD:** RED probe 3 flips (tool registered); refusals logged through the choke point;
`deliver_to_doctor` untouched.
**Risk/rollback:** tool registration is additive; revert = one commit.

---

### Task 6 — `record_decision(kind="pre_entry")` + sink adapter + signal plumbing

**Files:**
- Modify: `apps/doctor/mcp_tools_decision.py` (schema `:44-83`, `_run_record_decision`
  `:245-281`, new `_commit_pre_entry`, `_commit_repeat_entry` gains the group_key pass)
- Modify: `libs/doctor_link/__init__.py` (`CandidateDoctorSink` Protocol)
- Modify: `apps/potential/adapters/doctor_sink.py` (adapter methods)
- Modify: `libs/llm/mcp/registry.py` (`ToolSignals` + `ToolContext` additive fields)
- Modify: `apps/doctor/features/dialog/runner.py` (`_tool_context` gains
  `proposal_id` kwarg) + `apps/doctor/features/dialog/handlers.py` (pass `row.id`)
- Test: extend `tests/apps/doctor/test_mcp_tools_decision.py` (tool) +
  `tests/apps/potential/adapters/test_doctor_sink.py` (adapter, real test-PG).

**Interfaces:**

```python
# ToolSignals — additive:
decision_kind: str | None = None       # DecisionKind value set by record_decision
decision_answer: str | None = None     # "yes" | "no" | "when" (repaint glyph source)
question_event_id: int | None = None   # the answered question, code-resolved

# ToolContext — additive (CODE-supplied, never a model arg):
proposal_id: int | None = None

# CandidateDoctorSink — new method:
async def pre_entry_decision(  # noqa: PLR0913 — plan-pinned seam signature
    self, *, contact_id: int, case_id: int, program: str, answer: str,
    when_date: str | None, condition: str | None, motivation: str | None,
    note: str | None, full_ru: str, full_uz: str, clinician_id: int,
    clinician_kind: ClinicianKind, group_key: int | None, created_by: int,
    dialog_id: int | None,
) -> tuple[int, int | None]:
    """Returns (pre_entry event id, answered question event id or None)."""

# repeat_entry_decision — additive kwargs (defaults keep old callers valid):
    ..., full_ru: str = "", full_uz: str = "", group_key: int | None = None,
) -> int
```

Schema extension: `kind` enum gains `"pre_entry"`; new properties `condition` (string,
"pre_entry answer='yes' only: the voiced condition"), `full_ru` / `full_uz` ("the
question+answer pair for the manager card expandable — both languages"); `program`
description widens to "pre_entry: the asked program / program_switch: the target";
`answer` description widens to "repeat_entry / pre_entry: the ruling"; `motivation`
description widens to "program_switch: WHY — REQUIRED / pre_entry answer='no': the deny
reason — REQUIRED".

**`_commit_pre_entry(args, ctx, actor)` (mirror `_commit_repeat_entry` `:160-195`):**
- `program` in `_PROGRAMS` else refuse; `answer` in `("yes", "no")` else refuse
  (`"error: pre_entry answer must be yes or no"`); `when_date` if present must parse
  ISO (`date.fromisoformat`); `answer == "no"` and empty `motivation` →
  `_refuse("empty motivation", "refused: a pre-entry deny needs the doctor's reason —
  ask why, once", ctx)` (an ALLOW never demands motivation — C3a);
- call `sink.pre_entry_decision(...)` with `group_key=ctx.proposal_id`; unpack
  `(event_id, question_event_id)`; stamp
  `ctx.signals.question_event_id = question_event_id`; return `event_id`.
- `_run_record_decision`: accept the third kind; set `ctx.signals.decision_kind =
  kind.value` and `ctx.signals.decision_answer = str(args.get("answer") or "")` for
  BOTH `pre_entry` and `repeat_entry` commits (program_switch leaves them None).
- `_commit_repeat_entry`: pass `group_key=ctx.proposal_id`, `full_ru`/`full_uz` from
  args through to the sink.

**Adapter `EventCandidateDoctorSink`:**
- private `_open_question_event_id(contact_id) -> tuple[int | None, int | None]`
  (id, topic_message_id):

```python
row = await self._pool.fetchrow(
    """
    SELECT q.id, q.payload
    FROM call_bot.candidate_events q
    WHERE q.contact_id = $1 AND q.event_type = $2
      AND q.payload->>'direction' = 'manager' AND q.payload ? 'question'
      AND NOT EXISTS (
        SELECT 1 FROM call_bot.candidate_events c
        WHERE c.contact_id = $1 AND c.event_type = $3
          AND (c.payload->>'question_event_id')::bigint = q.id
      )
    ORDER BY q.id DESC LIMIT 1
    """,
    contact_id,
    EventType.DOCTOR_MESSAGE.value,
    EventType.DOCTOR_QUESTION_CANCELLED.value,
)
```

- `pre_entry_decision`: resolve the open question; INSERT the `PRE_ENTRY_DECISION`
  event (payload: `question_event_id, case_id, program, answer, when_date, condition,
  motivation, note, clinician_id, clinician_kind, dialog_id, full_ru, full_uz`)
  RETURNING id; then, when a question was resolved, write the inbox answer via the
  shared private `_write_question_answer(...)`:

```python
# module-level, beside the class (persisted display data — the sender label the
# inbox shows; RU like the existing persisted pseudonyms/names):
_CLINICIAN_RU = {"doctor": "Врач", "chief_doctor": "Главврач", "nurse": "Медсестра"}


async def _write_question_answer(
    self, *, contact_id: int, case_id: int, question_event_id: int,
    answer_ru: str, answer_uz: str, clinician_kind: str,
    group_key: int | None, dialog_id: int | None, created_by: int,
) -> None:
    await self.doctor_message(
        contact_id=contact_id, recipient="manager", case_id=case_id,
        # doctor_id is unknown at this seam (the ruling may be the chief's) —
        # 0 = not-a-doctor-row sentinel; clinician_* on the ruling event is
        # the attribution truth.
        doctor_id=0, text_ru=answer_ru, text_uz=answer_uz,
        sender_name=_CLINICIAN_RU.get(clinician_kind, "Врач"),
        file_ids=[], topic_message_id=0,
        group_key=group_key if group_key is not None else question_event_id,
        answers_event_id=question_event_id, dialog_id=dialog_id,
        created_by=created_by,
    )
```

  (`doctor_message` already resolves `answers_topic_message_id` and dedups on
  `(event_type, group_key)` — a press retry is idempotent, design §4.6-2; the inbox item
  + 💬 badge light with ZERO new inbox code — verified against
  `inbox_items.py::build_inbox_items` which needs only `sender_name`/`text_ru`/
  `group_key`/`answers_topic_message_id`.) `answer_ru/uz` = the ruling's
  `full_ru`/`full_uz`.
- `repeat_entry_decision`: additive `question_event_id` payload key (resolved the same
  way) + the same `_write_question_answer` call when a question is open; log
  `pre_entry_decision_committed` (INFO: contact_id, case_id, program, answer,
  question_event_id, event_id) in the pre-entry method.

**Steps:**
- [ ] 1. Failing sink tests (real test-PG, the existing sink test pattern):
  (a) `pre_entry_decision` on a girl with an open question inserts BOTH events — the
  ruling (payload carries `question_event_id`) and the inbox DOCTOR_MESSAGE
  (direction=doctor, `answers_topic_message_id` == the question's
  `topic_message_id`, `group_key` == the passed proposal id); (b) retry with the SAME
  `group_key` inserts NO second inbox row (`doctor_sink_message_duplicate_skipped`);
  (c) no open question → `(event_id, None)`, no inbox row; (d) a CANCELLED question
  does not resolve; (e) `repeat_entry_decision(group_key=…, full_ru=…)` writes the
  answer row too — allow↔deny twins on (a).
- [ ] 2. Failing tool test: `_run_record_decision` with `kind="pre_entry"`,
  `answer="no"`, no motivation → refusal text names the reason; with motivation → sink
  called, `signals.decision_kind == "pre_entry"`, `decision_committed` true.
- [ ] 3. Run → FAIL. 4. Implement (registry fields first — additive dataclass fields
  compile everywhere). 5. Run → PASS + `pytest tests/apps/doctor
  tests/apps/potential tests/libs -q` green.
- [ ] 6. Commit `feat(f9-T6): pre_entry decision — tool kind + sink + inbox answer`.

**DoD:** the five sink scenarios green; `ToolContext.proposal_id` flows
handlers→runner→tool (assert in the tool test via the passed context).
**Risk/rollback:** all payload keys additive (database.md §20); revert = one commit.

---

### Task 7 — Ruling commit cascade: repaints + `pending_question` clear + parity wiring

**Files:**
- Modify: `apps/doctor/services/board_service.py` (new
  `commit_question_ruling_surface`)
- Modify: `apps/doctor/features/dialog/handlers.py` (`_on_success` `:700-745`)
- Test: extend the board-service + handlers test modules.

**Interfaces:**

```python
async def commit_question_ruling_surface(
    self, *, case_id: int, allow: bool
) -> None:
    """f9 §4.6 steps 3-4 (on ✅, under the topic lock; the event is already
    committed): repaint the question surfaces ❓→🟢/🔴 (question-stage cases
    only), then clear pending_question + touch (the 12h sweep clock restarts
    from the answer — item 16). Repaints DEGRADE at ERROR; the clear
    PROPAGATES."""
```

**Behaviour:**
- `glyph = "🟢" if allow else "🔴"`; read case + snapshot.
- Question-stage only (`not snapshot.rounds` and a `question_card_mid` or
  `question_board_mid` present): recompute the caption
  `f"{glyph} {board_caption(...)}"` from the header;
  - topic card: header has photo → `self._sender.edit_message_caption(cfg.tg_group_id,
    snapshot.question_card_mid, caption, parse_mode="HTML")` else
    `edit_message_text(..., text=caption, parse_mode="HTML")`;
  - board card: same photo/text split on `question_board_mid`, keeping the 📂 keyboard
    (`reply_markup=` the same jump-button keyboard as at birth);
  - title: `edit_forum_topic(name=topic_title(..., glyphs=glyph))`;
  - each of the three wrapped in `except _DEGRADE_ERRORS` →
    `logger.error("question_ruling_repaint_failed", case_id=…, target="topic_card" |
    "board_card" | "title", error=…)` (error-topic rule);
  - stamp `question_glyph=glyph` via `apply_to_snapshot`.
- Scene-2 ruling (rounds non-empty): NO repaint (the title shows the girl's stage —
  item 14 / §4.9 mirror).
- ALWAYS: `await self._case_repo.set_pending_question(case_id, False)` (bumps
  `last_activity_at` — the touch) — NOT wrapped (a failure propagates to
  `confirm_turn`'s failure path → error topic; the fate is already written, the pending
  row… is resolved; a lost clear is repaired manually — documented trade-off, mirrors
  the verdict chain's step-5 propagation).
- `_on_success` wiring, after `_write_decision_fate` and before the verdict branch:

```python
if signals.decision_kind == DecisionKind.PRE_ENTRY.value or (
    signals.decision_kind == DecisionKind.REPEAT_ENTRY.value
    and signals.question_event_id is not None
):
    await board.commit_question_ruling_surface(
        case_id=case.id, allow=signals.decision_answer != "no",
    )
```

**Steps:**
- [ ] 1. Failing tests: (a) question-stage allow → both captions edited to a 🟢 prefix,
  title 🟢, `pending_question` False, `question_glyph == "🟢"`; deny twin → 🔴;
  (b) scene-2 (rounds present) → NO edit calls, pending cleared; (c) a repaint raising
  `TelegramBadRequest` degrades (logged, pending still cleared — assert via mock
  sender side_effect); (d) `_on_success` invokes the cascade for `pre_entry` and for
  `repeat_entry`-with-question, NOT for `program_switch` (mock board).
- [ ] 2. Run → FAIL. 3. Implement. 4. Run → PASS + doctor suite green.
- [ ] 5. Commit `feat(f9-T7): ruling cascade — repaints + pending_question clear`.

**DoD:** allow↔deny + scene twins green; sweep hold provably released (repo test from
T3 covers the predicate; here assert `set_pending_question(case_id, False)` called).
**Risk/rollback:** revert = one commit; surfaces degrade so a partial repaint never
undoes the recorded ruling.

---

### Task 8 — `cancel_doctor_question` (manager; unanswered only) + 🚫

**Files:**
- Modify: `apps/potential/mcp_producer_tools.py` (+schema, runner, registration)
- Modify: `apps/potential/mcp_producer_messages.py` (strings)
- Modify: `libs/doctor_link/__init__.py` (port method `cancel_question`)
- Modify: `apps/doctor/adapters/doctor_link.py` + `board_service.py` (🚫 flip via the
  same repaint helper as T7 — refactor the T7 repaint body into a private
  `_repaint_question_stage(case_id, glyph)` both callers share)
- Test: producer-tool + adapter test modules.

**Interfaces:**

```python
# ProducerMsg:
QUESTION_ALREADY_ANSWERED = (
    "refused: the doctor already answered — the ruling is recorded; nothing "
    "to cancel"
)
NO_QUESTION_TO_CANCEL = "refused: no open doctor question for this girl"
CANCEL_REASON_REQUIRED = (
    "error: cancelling needs the reason in both languages (full_ru + full_uz)"
)

@staticmethod
def question_cancelled() -> str: ...  # "question cancelled"

# DoctorDispatcher port:
async def cancel_question(
    self, *, contact_id: int, reason_ru: str, sender_name: str,
    sender_id: int | None,
) -> None:
    """f9 §4.9: deliver the withdrawal reason as a normal named message into
    the girl's doctor-1 topic (NOT pinned), flip ❓→🚫 on the question-stage
    surfaces, release the sweep hold. Raises DoctorCaseNotFoundError when she
    has no doctor-1 case."""
```

**Runner `_run_cancel_doctor_question`:** confirm-gated + `_no_contact`; `full_ru` /
`full_uz` non-empty else `CANCEL_REASON_REQUIRED`; fetch card;
`q = compute_question_state(card.events)`:
`ALLOWED`/`DENIED` → `_refuse(..., reply=ProducerMsg.QUESTION_ALREADY_ANSWERED)`;
`NONE` → `NO_QUESTION_TO_CANCEL`. Then (event FIRST — the record):

```python
await events.append(
    contact_id=contact_id,
    event_type=EventType.DOCTOR_QUESTION_CANCELLED,
    payload={"question_event_id": q.ask_event_id, "full_ru": full_ru,
             "full_uz": full_uz, "dialog_id": ctx.signals.dialog_id},
    created_by=ctx.telegram_id,
)
```

then the surface half, degrading (`except DoctorCaseNotFoundError` → refuse-shaped
text is WRONG here — the event is committed; instead
`logger.error("cancel_question_surface_failed", ...)` and still return success —
`# the record is the truth; the topic flip is cosmetic and repaired by re-ask`):
`await dispatcher.cancel_question(contact_id=…, reason_ru=full_ru,
sender_name=name, sender_id=ctx.telegram_id)`. Paired logs
`producer_tool_cancel_question_started/completed` + business
`doctor_question_cancelled` (contact_id, question_event_id).

**Adapter `cancel_question`:** resolve doctor-1 case (`DoctorCaseNotFoundError` when
none); deliver the named reason via `_deliver_named` (T3's shared helper — heals a
swept topic); read snapshot: question-stage (`not rounds` + mids) →
`_repaint_question_stage(case.id, "🚫")` (board caption + topic card caption + title —
NO text tails, glyph only; stamps `question_glyph="🚫"`); scene 2 → repaint NOTHING;
finally `set_pending_question(case.id, False)` (the topic now sweeps 12h after the
cancel).

**Steps:**
- [ ] 1. Failing tests: (a) open question → event written with the question's id, port
  called, success text; (b) answered twin → `QUESTION_ALREADY_ANSWERED`, NO event;
  (c) none → `NO_QUESTION_TO_CANCEL`; (d) adapter question-stage flip: captions +
  title get 🚫, `pending_question` False, reason message NOT pinned; (e) scene-2 twin:
  message delivered, zero caption/title edits.
- [ ] 2. Run → FAIL. 3. Implement. 4. Run → PASS + both suites green.
- [ ] 5. Commit `feat(f9-T8): cancel_doctor_question + 🚫 flip`.

**DoD:** cancel↔answered twins green; a re-ask after cancel is a fresh scene (T5's belt
sees kind NONE — covered by the T2 fold test).
**Risk/rollback:** revert = one commit.

---

### Task 9 — Gate feed: pre-entry closures reach buttons, popups, tools and STATE together

**Files:**
- Modify: `apps/potential/services/program_age_block.py` (`GateCause` `:101-110`,
  `compute_conduit_gates` `:196-237`, `conduit_gates_for_card` `:265-275`)
- Modify: `apps/potential/services/card_service.py` `:64-69`,
  `apps/potential/adapters/donor_try_sink.py` `:77-81` (donor OR-input)
- Modify: `apps/potential/mcp_producer_tools.py` (`_program_gate` `:362-375`,
  `_donor_rejected_blocked` `:322-327`)
- Modify: `apps/potential/features/potential_pipeline/templates/main_card.py`
  (2 popups + maps + `popup_for_cause` `:284-306`)
- Modify: `apps/potential/services/advisor_context.py` (`_blocks_part` `:345-375`)
- Tests: extend `test_gate_cause_popup_drift.py` expectations implicitly (it is
  member-driven), the conduit-gates test module, the producer-gate tests, the
  advisor-context tests + a UZ-branch test for the popups.

**Interfaces:**
- `GateCause` += `"surrogate_pre_entry"`, `"pre_entry_stop"`.
- `compute_conduit_gates(..., surrogate_denied_pre_entry: bool = False,
  donor_closed: bool = False)` — two new keyword flags (fold-derived; G7 — the function
  still never reads raw events). `donor_closed` = `age_block.donor_blocked` at the call
  site (age OR doctor incl. the pre-entry deny, which arrives through the OR-input
  below).
- `conduit_gates_for_card(card)` passes
  `surrogate_denied_pre_entry=card.question.surrogate_denied_pre_entry` and
  `donor_closed=card.age_block.donor_blocked if card.age_block else False`.

**Logic:**
- Donor OR-input (design §4.7 first bullet) at the three
  `compute_program_age_block(donor_rejected=…)` call sites:
  `donor_rejected=is_donor_rejected(events) or
  compute_question_state(events).donor_denied_pre_entry` — the 🥼🥼 button reddens with
  the SAME shipped popups and `donor_blocked_by == "doctor"` flows everywhere for free.
- In `compute_conduit_gates`:

```python
pre_entry_stop = (
    surrogate_denied_pre_entry and donor_closed and not full_stop
)
full_stop = full_stop or pre_entry_stop
```

  DIF: after the program-cause branch, when `dif_cause is None` and
  `surrogate_denied_pre_entry`: `dif_cause = "pre_entry_stop" if pre_entry_stop else
  "surrogate_pre_entry"`. The `_surrogate_chain(full_stop=True)` path must yield
  `"pre_entry_stop"` (not `"rejected_stop"`) when the stop came from pre-entry —
  thread a `stop_cause: GateCause | None` through, or simplest: compute the chains
  with `full_stop=d1-reject-stop only`, then override
  `dif_cause = flight_cause = "pre_entry_stop"` when `pre_entry_stop` — the flight
  turns red ONLY through the full stop (clarify 10), never from a bare surrogate deny.
- `_program_gate` gains (after the age gate, before the donor branch):

```python
q = compute_question_state(events)  # type: ignore[arg-type]
if program in ("surrogate", "surrogate_donor") and q.surrogate_denied_pre_entry:
    return ProducerMsg.SURROGATE_DENIED_PRE_ENTRY
if program in _DONOR_PROGRAMS and q.donor_denied_pre_entry:
    return ProducerMsg.DONOR_DENIED_PRE_ENTRY
```

  (`reschedule_send` stays age-only — it does not route through `_program_gate`;
  invariant preserved.)
- Popups (owner-approved verbatim, `_t` both languages + UZ-branch test):

```python
@staticmethod
def popup_dif_surrogate_pre_entry() -> str:
    return _t(
        ru="🔴 Врач отказал в программе сурмама — ДИФ закрыт",
        uz="🔴 Shifokor surmama dasturini rad etdi — DIF yopiq",
    )

@staticmethod
def popup_pre_entry_stop() -> str:
    return _t(
        ru="🔴 Врач отказал до анализов — девушку можно только в архив",
        uz="🔴 Shifokor tahlillargacha rad etdi — qizni faqat arxivga",
    )
```

  `_DIF_CAUSE_POPUPS["surrogate_pre_entry"] = popup_dif_surrogate_pre_entry`;
  `popup_for_cause` gains `if cause == "pre_entry_stop": return
  MainCardTemplates.popup_pre_entry_stop()` beside the `rejected_stop` special-case
  (shared across both gates) — the drift-lock's `covered` set follows automatically
  (`{"rejected_stop", "pre_entry_stop"} | dif | flight`— update the test's covered
  set accordingly, keeping `members == covered` exhaustive).
- `_blocks_part` additions (English STATE lines, refuse-early — design §4.7/§4.13):
  - donor cause text: when `b.donor_blocked_by == "doctor"` distinguish
    `"donor closed by the doctor pre-entry"` vs `"2nd doctor rejected"` via
    `card.question.donor_denied_pre_entry and not is_donor_rejected(card.events)`;
  - `if card.question.surrogate_denied_pre_entry and not b.donor_blocked:`
    append `"surrogate closed by the doctor pre-entry; donor available — the "
    "manager may ASK the doctor about donor (hint, never auto)"`;
  - `if card.question.kind is QuestionStateKind.OPEN:` append
    `"doctor question open — no second ask until it is answered or cancelled"`.

**Steps:**
- [ ] 1. Failing tests: (a) drift-lock goes RED the moment the two members land without
  popups → then GREEN with them (TDD inside the task: add members, run
  `pytest tests/apps/potential/features/potential_pipeline/templates/
  test_gate_cause_popup_drift.py -v` expect FAIL, add popups, expect PASS);
  (b) conduit-gates: surrogate pre-entry deny + donor open → `dif_cause ==
  "surrogate_pre_entry"`, `full_stop` False, flight unchanged; + donor closed by age →
  `full_stop` True with `dif_cause == "pre_entry_stop"`; a real d1 reject keeps
  `rejected_stop`; (c) `_program_gate` refuses surrogate/donor sends per the flags;
  (d) card_service age_block: donor pre-entry deny in events →
  `age_block.donor_blocked_by == "doctor"`; (e) `_blocks_part` renders the three new
  lines; (f) UZ branch of both popups via `_lang_var.set("uz")`.
- [ ] 2. Run → FAIL. 3. Implement. 4. Run → PASS + potential suite green.
- [ ] 5. Commit `feat(f9-T9): pre-entry gate feed — causes, popups, program gate, STATE`.

**DoD:** design §5.3 holds — grep proves the ONLY readers of the closure facts are
`compute_question_state` consumers (`grep -rn "denied_pre_entry" apps/ | grep -v
question_state.py` shows only pass-throughs).
**Risk/rollback:** revert = one commit; flags default False so untouched cards render
identically (prove: full suite green).

---

### Task 10 — Full-stop card: EXACTLY 3 live buttons (applied to the existing reject-stop)

**Files:**
- Modify: `apps/potential/features/potential_pipeline/render/main_card.py`
  (`build_main_card_keyboard` `:308-444`)
- Modify: `apps/potential/features/potential_pipeline/handlers/card.py`
  (`_blocking_popup` `:71-84`, the RETURN_TO_QUEUE guard `:427-434`)
- Tests: extend `tests/apps/potential/features/potential_pipeline/test_main_card_render.py`
  (keyboard) + the card-handler guard tests (`grep -n "_blocking_popup"
  tests/apps/potential/features/potential_pipeline/ -r` names the module).

**Behaviour (design §4.8, owner item 9):**
- In `build_main_card_keyboard`, AFTER the `IN_PROGRAM` and `AGE_STOP` branches
  (AGE_STOP keeps its shipped layout — owner names the reject-stop only):

```python
gates = conduit_gates_for_card(card)
if gates.full_stop:
    # Owner item 9: the stop card keeps EXACTLY three live buttons.
    return InlineKeyboardMarkup(
        inline_keyboard=[
            r for r in (
                _row(edit_btn),
                _row(_btn(MainCardTemplates.btn_archive(), CardAction.ARCHIVE)),
                _row(back_btn),
            ) if r
        ]
    )
```

  (`edit_btn` may be None without a webapp URL — `_row` drops it; ✏️ анкета = the
  webapp edit button, 🗑 Архив primary, ◀ к списку primary/blue.) Remove the now-dead
  `danger`-paint full-stop arms from `_action_btn_style` / `_compute_other_style` /
  `compute_track_b_btn_style` / `_archive_callback_buttons` ONLY if the full-stop early
  return makes them unreachable — verify with the keyboard tests; keep any arm still
  reachable (e.g. via list-side style reuse) intact.
- Stale-press guard by cause: in `_blocking_popup` replace the
  `_is_doctor_rejected(card)` arm with:

```python
gates = conduit_gates_for_card(card)
if gates.full_stop:
    return popup_for_cause(gates.dif_cause or "rejected_stop", gate="dif")
```

  (pre-entry stop → the owner's «до анализов» popup; d1 reject → the shipped one); the
  RETURN_TO_QUEUE guard block gets the same cause-routed popup.
- Compute `gates` ONCE at the top of `build_main_card_keyboard` and reuse for the
  DIF/flight styles below (the existing `:411` call moves up).

**Steps:**
- [ ] 1. Failing tests: (a) a pre-entry-stopped card's keyboard has exactly 3 buttons
  (✏️/🗑/◀ — assert texts) and NO track/DIF/flight/transfer/return buttons; (b) the
  d1-reject twin renders the SAME 3-button layout (owner: both stops identical);
  (c) AGE_STOP layout unchanged (pin the current button count); (d) a stale ANALYSES
  press on a pre-entry-stopped card pops «🔴 Врач отказал до анализов…», on a d1-reject
  card «🔴 Врач отказал — девушку можно только в архив».
- [ ] 2. Run → FAIL. 3. Implement. 4. Run → PASS + potential suite green (existing
  reject-keyboard tests will change — update them to the NEW owner layout in the same
  commit; that behaviour change is the owner's explicit change, cite design §4.8).
- [ ] 5. Commit `feat(f9-T10): full-stop 3-button card + cause-routed stop popup`.

**DoD:** both stop variants byte-identical keyboards; archive flow still reachable
(handler untouched).
**Risk/rollback:** pure render + popup routing; revert = one commit.

---

### Task 11 — Manager card / list / idle: the question line (owner-FIXED shapes)

**Files:**
- Create: `apps/potential/features/potential_pipeline/render/question_line.py`
- Modify: `apps/potential/features/potential_pipeline/templates/analysis_templates.py`
  (`ReceiveTemplates` + the Q/A composer)
- Modify: `apps/potential/features/potential_pipeline/render/track_line.py`
  (`build_all_track_lines` `:72-120`)
- Modify: `apps/potential/features/potential_pipeline/render/idle_line.py`
  (`build_idle_line` `:53`)
- Modify: `apps/potential/features/potential_pipeline/render/list_view.py`
  (`build_list_text` row loop `:118-160`)
- Tests (new): `tests/apps/potential/features/potential_pipeline/render/
  test_question_line.py`; extend
  `tests/apps/potential/features/potential_pipeline/render/test_idle_line.py` and the
  list-view test module beside it; UZ-branch template test in the new module.

**Interfaces:**

```python
# templates (bilingual, _t):
@staticmethod
def question_to_doctor() -> str:
    return _t(ru="вопрос врачу", uz="shifokorga savol")

def question_answer_full(
    *, question_ru: str, question_uz: str, answer_ru: str, answer_uz: str,
    clinician_kind: str | None,
) -> tuple[str, str]:
    """The ONE Q/A expandable composer (rule of three at birth: card, list,
    idle). Open question → («Вопрос: …», «Savol: …»); answered →
    «Вопрос: … / Ответ: … (врач)» with the clinician label; cross-lang
    fallback is format_full_text_block's job downstream."""

_CLINICIAN_LABEL = {
    "doctor": ("врач", "shifokor"),
    "chief_doctor": ("главврач", "bosh shifokor"),
    "nurse": ("медсестра", "hamshira"),
}

# render:
def build_question_line(q: QuestionState, today: date) -> TrackLine | None:
    """None when q.kind is NONE. Owner-fixed line (design §4.10):
    🔵/🟢/🔴 🥼 {дата} вопрос врачу — date = ask_date (open) / close_date."""
```

Line text: `f"{circle} {ActionIcon.DOCTOR_1ST.value} "
f"{format_day_month_short(d, today=today)} {ReceiveTemplates.question_to_doctor()}"`
with circle 🔵 OPEN / 🟢 ALLOWED / 🔴 DENIED; `full_ru/full_uz` from
`question_answer_full`. Wired: `build_all_track_lines` appends
`build_question_line(card.question, today)` after the doctor lines (coexists with one
dispatch line — §4.14-13); the card body's existing accordion loop renders the
expandable for free.

**Idle:** in `build_idle_line`, add a candidate when
`row.question.kind in (ALLOWED, DENIED)`:

```python
q = row.question
if q.kind in (QuestionStateKind.ALLOWED, QuestionStateKind.DENIED) \
        and q.close_date is not None:
    full_ru, full_uz = question_answer_full(
        question_ru=q.question_ru, question_uz=q.question_uz,
        answer_ru=q.answer_ru, answer_uz=q.answer_uz,
        clinician_kind=q.clinician_kind,
    )
    candidates.append(_IdleCandidate(
        q.close_date, q.ask_event_id,
        TrackStateKind.CLOSED_SUCCESS
        if q.kind is QuestionStateKind.ALLOWED
        else TrackStateKind.CLOSED_NEGATIVE,
        ActionIcon.DOCTOR_1ST.value, full_ru, full_uz,
    ))
```

  (the existing doctor-icon rule renders a deny 🔴, not ❌ — no new idle rules;
  design §4.10.)
**List:** in the `build_list_text` row loop, when `row.question.kind is
QuestionStateKind.OPEN` append `build_question_line(row.question, today).text` + its
`format_full_text_block(...)` to the row's state lines (the `_append_idle_plan_hint`
pattern — clarify 11; extract a tiny `_append_question_line(sl, row, today)` helper
used in both the idle and view arms). NEW-row edge: `ListTemplates.row(*, index, name,
view=None, state_lines=None, is_new=False, program_icon="")`
(`templates/list.py:109-117`) accepts BOTH `is_new` and `state_lines` — a NEW girl with
an open question renders `is_new` WITH the question state line; if the template's
`is_new` branch ignores `state_lines` (verify in the test), route her row through the
state-lines arm instead — the assertion target is «an open question is visible on the
list row regardless of priority group».

**Steps:**
- [ ] 1. Failing tests: (a) open → `🔵 🥼 20 июля вопрос врачу` (freeze today via the
  `frozen_now`/param `today=date(2026, 7, 20)` pattern; assert exact text) + expandable
  `Вопрос: …`; (b) allow twin → 🟢 + `/ Ответ: можно, с марта (главврач)` composed via
  `question_answer_full`; deny twin → 🔴 + reason; (c) NONE → no line; (d) idle winner:
  a denied ruling newer than every other close wins 💤 🔴 🥼; (e) list row shows the
  open-question line + expandable, closed shows none; (f) UZ branch
  (`_lang_var.set("uz")`) for `question_to_doctor` + composer labels.
- [ ] 2. Run → FAIL (ImportError — new module, exempt). 3. Implement (~40-line builder +
  ~30-line composer). 4. Run → PASS + potential suite green.
- [ ] 5. Commit `feat(f9-T11): question line — card, list, idle`.

**DoD:** exact owner shapes (design §4.10 block quoted) reproduced byte-for-byte in the
tests; disambiguation-by-expandable accepted (grill §5.7 — no extra markers).
**Risk/rollback:** render-only; revert = one commit.

---

### Task 12 — Doctor brain additions + contract pins + belt grep

**AMENDED @Execute 2026-07-20:** the `1-observer.md` «Pre-entry questions» section
SHIPPED IN T1 (see the T1 amendment — the enum-driven contract pin forced the same
commit). T12 = the `CLAUDE.md` `record_decision` tool-description sync (T6's new args)
+ the belt grep + the contract re-run.

**Files:**
- Modify (DONE in T1): `ai/surfaces/doctor-operator/.claude/rules/1-observer.md` (new
  section «Pre-entry questions», per design §4.12 — `dev-ai-brain` invoked BEFORE)
- Modify: `ai/surfaces/doctor-operator/CLAUDE.md` (record_decision tool description
  gains the `pre_entry` kind + `condition`/`full_ru`/`full_uz` args)
- Modify: `tests/apps/doctor/test_brain_contract.py` (additive pins)
- Test run: the T1 FACTS drift-lock now guards the whole edit.

**Content (English, additive — design §4.12 verbatim intent):**
- «Pre-entry questions» section: a manager's question about a girl with NO delivered set
  arrives as a named message; the STATE `open questions:` line carries it as `[m…]`; the
  room's ruling is a DECISION of kind `pre_entry` — propose with
  `[[FACTS: {"kind": "pre_entry", "answer": "yes"|"no", "program": …}]]`; on ✅ call
  `record_decision` with `kind="pre_entry"`, `program`, `answer`, `when_date` /
  `condition` when voiced, and `full_ru`/`full_uz` (the question+answer pair for the
  manager's card). An allow is PROVISIONAL — record as voiced, never demand a
  motivation; a deny closes the asked program — ask the WHY exactly once when his words
  lack it. A «можно» on a REPEAT ask MUST carry the month she may enter from — the ONLY
  follow-up (§4.18-C3a). Assembled motivation (§4.18-B3): assemble the basis from the
  participants' own words, each part attributed, one ✅. Attribution split (§4.18-B4):
  the chief may close ADMISSION; treatment steps come ONLY from the treating doctor's
  words; the confirm proposal replies to the decider's message; the duty doctor presses.
- Contract-test additive pins: `pre_entry` in the DecisionKind loop passes automatically
  (enum-driven); add explicit asserts that the brain names `condition`, `full_ru`,
  `full_uz` for `record_decision` (they join `_DECISION_SCHEMA["properties"]`, so the
  parametrized schema test enforces them — just re-run it; add no duplicate pins).
- Belt note (f8b lesson): `grep -rn "kind" others/acceptance/conveyor-2/observer/` on
  the LAB machine for kind-vocabulary assumptions; the belt is gitignored — record the
  grep result in the Execute checkpoint notes (expected: additive kind, no probe
  breaks; if a probe pins the kind list, fix it in the same phase).

**Steps:**
- [ ] 1. Invoke `dev-ai-brain`; write the section; run
  `pytest tests/apps/doctor/test_brain_contract.py
  tests/apps/doctor/test_facts_kind_vocabulary_drift.py -v` — the schema-driven arg
  pins FAIL before the brain edit (new schema props unnamed) and PASS after; the
  English-only test stays green (zero Cyrillic).
- [ ] 2. Commit `feat(f9-T12): doctor brain — pre-entry question discipline`.

**DoD:** contract suite green; FACTS drift-lock green; `git diff --stat` shows only
`ai/surfaces/doctor-operator/**` + the contract test.
**Risk/rollback:** brain text additive; eval-guarding rides the f10 polygon (design).

---

### Task 13 — Manager brain: ask flow + responsibility map

**Files:**
- Modify: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (new section
  «A pre-entry question to the doctor» — invoke `dev-ai-brain` BEFORE editing)
- Create: `ai/surfaces/potential-normalizer/.claude/rules/9-responsibility-map.md`
- Test: extend `tests/apps/potential/providers/test_normalizer_brain.py` (the existing
  normalizer-brain contract module — it already pins `deliver_to_doctor`): add
  source-grep pins asserting both tool names (`ask_doctor`, `cancel_doctor_question`)
  + the arg spellings (`text_ru`, `text_uz`, `program`, `kind`, `repeat_source`,
  `repeat_birth`, `repeat_cesarean`, `full_ru`, `full_uz`) appear in the producer
  rules text.

**Content (design §4.13, English):**
- WHEN: any doctor-bound question about a girl before/outside a workup; the girl must be
  open in потенциальные — about a girl not in the system → «сначала добавь её в
  потенциальные» (manual add exists), never a girl-less send (item 2).
- REQUIRED MINIMUM (item 3): exact surname+name — confirm the spelling against the card
  BEFORE sending (mismatch → fix the card first via ✏️, never a silent send); the
  program (text → card → history; none → ONE clarify «which program — surrogate, donor,
  or both?»); age from the card — missing → ask the exact age. Birth/cesarean details
  NOT required for pre-entry asks; a REPEAT ask needs exactly TWO facts: when she gave
  birth (month+year) + whether it was a cesarean (§4.18-C1). Photos of paper records
  ride along automatically. Refuse blocked asks EARLY in words from the
  `age/program blocks:` line (donor >31, >40 stop, surrogate/donor closed pre-entry,
  question already open).
- Repeat flag (§4.15-6): completed program in HISTORY → `repeat_source="history"`; the
  manager states it with nothing on record → `repeat_source="manager"`.
- After a «сурмаму нельзя» ruling the STATE line names the block; HINT the donor ask
  when the age gate is open — the manager decides, never auto (item 9).
- Cancel: only while unanswered; the reason is mandatory (`cancel_doctor_question`
  with `full_ru`/`full_uz`); answered → nothing to cancel, simply do not act on it.
- `9-responsibility-map.md` (§4.15-8/9, manager-only knowledge): per pipeline stage —
  what the CONVEYOR does automatically (dispatch on «собрано», result delivery, badges,
  ❓→🟢/🔴 repaints, sweep) · what the MANAGER does by hand (start treatment, re-take,
  ask the doctor, cancel a question) · what to ADVISE when she asks for an automatic
  thing manually: explain per this map, never invent a manual write; the OLD manual
  doctor actions in `actions.md` stay for transitional girls.

**Steps:**
- [ ] 1. Invoke `dev-ai-brain`; write both files; write/extend the pin test (RED before
  the brain text, GREEN after); run it + `pytest tests/apps/potential -q`.
- [ ] 2. Commit `feat(f9-T13): manager brain — ask flow + responsibility map`.

**DoD:** pin test green; both files English-only prose with the RU display strings only
inside quoted UI examples (the normalizer bundle has no zero-Cyrillic pin — RU examples
are the shared convention there).
**Risk/rollback:** additive brain text; revert = one commit.

---

### Task 14 — `[P]` Lab poller clone dedup (design §3 row 17 / §4.15 — owner-directed)

**Files:**
- Modify: `apps/lab/services/intake_queue_poller.py` (`_finish_repaint` `:149-187`,
  `_finish_retry` `:190-238`)
- Test: `tests/apps/lab/services/test_intake_poller.py` (+
  `tests/apps/lab/services/test_intake_regressions.py` if it exercises the tails).

**Interfaces:**

```python
async def _close_retry(
    repo: LabRepository,
    intake: LabIntakeService,
    cfg: LabConfig,
    row: QueueRow,
    *,
    resolved: bool,
    now: datetime,
    done_outcome: str,
    fail_outcome: str,
) -> None:
    """The shared done/dead-letter/bump tail of a poller pass (f9 row 17 —
    mechanical in-file dedup): resolved → mark_done + INFO(done_outcome);
    attempts cap → mark_dead + ERROR + the dead_letter_line notice; else
    bump_attempt(retry_seconds(row.category)) + INFO(fail_outcome)."""
```

Callers keep their OWN preludes and log `outcome` values (stable analytics keys,
logging.md §8): `_finish_repaint` → `set_queue_reply` prelude, then
`_close_retry(..., resolved=not outcome.final_check_error, done_outcome="repainted",
fail_outcome="final_check_failed")`; `_finish_retry` → `intake_file` prelude, then
`_close_retry(..., resolved=resolved, done_outcome="done", fail_outcome="bumped")`.
NOTE the current `bumped` log line also carries `attempts=row.attempts + 1`
(`:236-238`) while the repaint bump does not — keep byte-identical log fields by
emitting `attempts` on the bump arm ONLY when `fail_outcome == "bumped"`… NO: that is
behaviour-coupling. Correct mechanical dedup: include `attempts=row.attempts + 1` on
the bump INFO line for BOTH callers (an ADDITIVE log field on the repaint arm — allowed;
analytics keys unchanged) — note this one-field delta in the commit message.

**Steps:**
- [ ] 1. Run the existing poller tests FIRST (green baseline):
  `pytest tests/apps/lab -k "poller or intake_retry" -v`.
- [ ] 2. Refactor; behaviour otherwise byte-identical (same events, same levels, same
  notice posts).
- [ ] 3. Run the same tests → green; run
  `bash tooling/dry/check.sh` → the f9 clone (`166-187 ≈ 214-237`) is GONE; gate
  returns to `0 new`.
- [ ] 4. Commit `refactor(f9-T14): dedup intake poller finish tails (dry row 17)`.

**DoD:** dry gate `0 new`; poller suite green with zero test edits (or only
log-field-assert updates for the additive `attempts` field, named in the commit).
**Risk/rollback:** mechanical; revert = one commit.

---

### Task 15 — Knowledge-sync + enforcement (Draft @Design → finalize NOW)

Doc-skill invocations are ENUMERATED (a bare "sync the docs" is a placeholder):
- [ ] 1. Invoke `dev-system-spec` and write/update, in this order:
  - NEW `docs/system/apps/doctor/questions.md` — birth (two scenes), title lifecycle
    ❓→🟢/🔴/🚫→🔵, the cascade order, sweep hold, snapshot fields, ports;
  - `docs/system/apps/doctor/observer.md` — the `pre_entry` kind row in the fate-table
    vocabulary + the `_DECISION_HOOK_KINDS` mention;
  - the potential spec pages: `docs/system/apps/potential/main-card.md` (full-stop
    keyboard + question line), `track-b.md` (the 🥼 question line beside the doctor
    lines), `list.md` (open-question row line + idle winner),
    `producer-dialog.md` (the two new tools + belts);
  - `docs/system/apps/potential/events-catalog.md` — `DOCTOR_MESSAGE.question` key,
    `PRE_ENTRY_DECISION`, `DOCTOR_QUESTION_CANCELLED` (+ payload contracts);
  - logging registries (`docs/<project>/logging-events.md` homes —
    `grep -rln "producer_tool_deliver_doctor" docs/` finds the potential registry;
    the doctor registry is `docs/system/apps/doctor/logging-events.md`): add
    `producer_tool_ask_doctor_started/completed/_refused`,
    `producer_tool_cancel_question_started/completed`, `doctor_question_born`,
    `pre_entry_decision_committed`, `doctor_question_cancelled`,
    `question_ruling_repaint_failed`, `cancel_question_surface_failed`.
- [ ] 2. Invoke `dev-manager-skill` — extend the потенциальные manager skill
  (`ai/surfaces/qa-assistant/potential/skills/`) with the question flow from the
  manager's eyes: how to ask, the card line, where the answer arrives, what a deny
  closes, cancel. Bilingual per `feedback_skills_bilingual_ru_uz`.
- [ ] 3. `dev-ai-brain` was already invoked in T12/T13 (brains synced there — state
  that in the ledger, do not re-run).
- [ ] 4. Applied-sync (standing exception 2, listed in the hand-off «⚠️ Owner —
  proposals» as «applied-sync: …»): add ONE row to `.claude/rules/timezone.md`'s
  reference map — «Question line dates + question fold
  (`apps/potential/services/track_state/question_state.py` /
  `render/question_line.py`) | Asia/Tashkent |
  `ev.created_at.astimezone(TASHKENT).date()` | manager-facing chronology (the advisor
  §_render_event precedent)». NO other rule file is touched.
- [ ] 5. Commit `docs(f9-T15): knowledge sync — specs, catalogs, registries, skill`.

**DoD:** every new event name appears in a registry; the doc-review symbol check
(`smart_outline`-level: no doc cites a symbol that does not exist) passes on the edited
pages; timezone row present.

---

### Task 16 — Final verification gate

- [ ] 1. `pytest tests/` (full suite, `-n auto`) → green. Paste the tail (count + time)
  into the Execute checkpoint notes — evidence, not a claim.
- [ ] 2. mypy on the FULL changed set (f8c lesson — never per-task scope):
  `FIRST=$(git log --reverse --format=%H --grep='f9-T1' | head -1);
  git diff --name-only "$FIRST"^..HEAD -- '*.py' | xargs uv run mypy --strict`
  → 0 errors (or run the project's `/lint` which wraps ruff+mypy).
- [ ] 3. `/lint` clean on the changed files (≤88 cols, import order, ANN/S families).
- [ ] 4. Mock-parity re-check: `grep -rn "bot\.\|_sender\." apps/doctor/services/board_service.py
  apps/doctor/adapters/doctor_link.py | grep -v "^.*#"` — confirm no method outside the
  mock's served set was added (expected: none — the ledger's aiogram line).
- [ ] 5. Drift-locks all green by construction: gate-cause↔popup, FACTS-kind, brain
  contract, UZ branches, content-filter (no new `waiting_*` states added — N/A),
  cancel-StateFilter lock (no new flow files — N/A).
- [ ] 6. `bash tooling/dry/check.sh` → `0 new` (T14 evidence re-confirmed at HEAD).
- [ ] 7. Commit any residue, then hand off per `dev-execute`'s checkpoint rules.

**DoD:** the three commands' outputs recorded verbatim in the checkpoint notes.

---

## 6. Spec-coverage map (design row → task; no orphans either way)

| Design | Task(s) |
|---|---|
| §3-1 ask tool + belts (§4.1) | T5 (+T9 gates) |
| §3-2 question event + `pending_question` set (§4.2) | T5 (event) + T3 (set) |
| §3-3 question birth, ❓, first-stage card, board-once (§4.3) | T3 |
| §3-4 round-less STATE/ОЖИДАЕТСЯ/rebuild (§4.4) | T4 |
| §3-5 `pre_entry` kind + FACTS + tool + rights (§4.5) | T1 + T6 |
| §3-6 ruling cascade (§4.6) | T6 (steps 1–2) + T7 (steps 3–4; 5 = existing fate) |
| §3-7 repeat-entry parity + card render owed since f7 (§4.6/§4.10) | T6 + T7 + T11 |
| §3-8 gate feed (§4.7) | T9 |
| §3-9 full-stop 3-button card (§4.8) | T10 |
| §3-10 card/list/idle lines (§4.10) | T11 |
| §3-11 `compute_question_state` (§4.11) | T2 |
| §3-12 cancel (§4.9) | T8 |
| §3-13 sweep hold + clock-from-answer (item 16) | T3 (hold) + T7/T8 (release) |
| §3-14 doctor brain (§4.12) | T12 |
| §3-15 manager brain + map (§4.13) | T13 |
| §3-16 knowledge-sync + enforcement (§4.14) | T15 (+drift-locks in T1/T9/T12/T13) |
| §3-17 lab poller dedup (§4.15) | T14 |
| Grill §5.1 unknown-kind fallback | T1 (enum-first + drift-lock) + T12 (rule ships after) |
| Grill §5.2 round-less crash | T4 (branch + not-awaited assert) |
| Grill §5.3 one fold | T2 + T9 DoD grep |
| Grill §5.4 pending never cleared | T7/T8 release + T8 escape hatch |
| Grill §5.5 double-✅ belt | T5 belt re-check inside the tool (single-flight confirm
  is the shipped events-isolation; residual window documented = shipped trade-off) |
| Grill §5.6 re-title at dispatch | T4 |
| Grill §5.7 🟢 ambiguity | ACCEPTED by owner — T11 renders the expandable only |
| §0 clarifications 1–5 | T6/T7 (no button card — observer path), T5 (no girl-less),
  press = duty doctor (shipped f8a, untouched), T3 (photo-when-exists), T11 (fixed shapes) |

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §3 row + §0 clarification + §5 grill mitigation
  maps to a task (coverage table); terminology matches the design and the code
  (`compute_question_state`, `pre_entry`, `question_glyph`).
- [x] COMPLETENESS: PASS — coverage map has no orphan requirement and no orphan task;
  every branch/error path has a named test (scene twins, allow↔deny, cancel↔answered,
  degrade-vs-propagate); the clarify log ends with nothing open (14 entries, all
  resolved).
- [x] GRANULARITY: PASS — 16 tasks, each with its own failing-test → pass → commit
  cycle and an independently rejectable deliverable; no placeholder («TBD»/«handle
  errors» absent — grep of this doc clean).
- [x] DEPENDENCY: PASS — topological order in §5; `[P]` tasks (12, 13, 14) touch
  disjoint files after their stated deps; no migrations → no two-deploy split needed.
- [x] TESTABILITY: PASS — every task states the test module (pinned real paths), the
  run command and the expected FAIL/PASS; drift-locks pin the requirements
  (FACTS-kind, gate-cause↔popup, brain contract, UZ branches).
- [x] FRESH-EXECUTOR: PASS — exact paths with line anchors, full signatures, verbatim
  UI strings, exact refusal texts, commit messages; a zero-context engineer needs no
  question (the standing rule: Plan asked the owner nothing).
- [x] SAFETY: PASS — per-task risk/rollback lines; no irreversible action (no
  migration, no deploy, additive payload keys per database.md §20); brain edits
  additive and contract-pinned.
- [x] RELOCATIONS: N/A — this phase moves/renames NO file (grep of the task list:
  only Create/Modify; the T3 `_deliver_named` extraction stays inside its module).
- [x] OBSERVABILITY: PASS — every new path names its structured events (clarify 14):
  paired `producer_tool_ask_doctor_*` / `producer_tool_cancel_question_*`, business
  `doctor_question_born` / `pre_entry_decision_committed` /
  `doctor_question_cancelled`, ERROR `question_ruling_repaint_failed` /
  `cancel_question_surface_failed`; birth rides `bound_contextvars(flow_run_id=…)`;
  registries updated in T15.
- [x] ERROR-SURFACING: PASS — every prod-reachable failure reaches the error topic:
  repaints degrade at `logger.error` (TelegramErrorHandler), the pending-question
  clear propagates into `confirm_turn`'s paging path, cancel's surface half logs
  ERROR while the event stays the record; user-facing refusals are normal tool texts
  the brain relays (no silent bot failure).
- [x] GROUND-TRUTH: PASS — the §3 ledger covers every named dep with proof (no new
  external surface; aiogram methods pinned to `group_sender.py:125/236/260` +
  mock-served per `tests/mock_server/README.md:17`); internal facts carry file:line
  (`decision_rights.py:69-83` no-logic-change proof, `001_init.sql:11,20` column+index,
  `templates/list.py:109-117` row signature, `inbox_items.py` payload contract); no
  unverifiable-at-Plan deferral needed.
- [x] CROSS-REFS: PASS — final numbering T1–T16 written once (never renumbered);
  grep of `Task \d` / `T\d` / clarify ids against the graph and coverage map shows
  every pointer targeting its intended task; design § pointers match the design doc's
  actual sections.
- [x] RED-FIXTURES: PASS — six probes RUN live against HEAD this session and logged in
  §3 (`_classify_reply`→VERDICT, `build_expected_line`→'', tools unregistered,
  GateCause members absent, enums absent, DecisionKind absent); new-module fixtures
  are ImportError-exempt.
- [x] PATH-PIN: PASS — every cited source path was read this session; every cited test
  module verified by `ls`/grep (`test_observer_proposals_properties.py`,
  `test_mcp_tools_decision.py`, `test_doctor_sink.py`, `test_advisor_context.py`,
  `test_board_service.py`, `test_dialog_service.py`, `test_main_card_render.py`,
  `test_idle_line.py`, `test_intake_poller.py`, `test_normalizer_brain.py`,
  `events-catalog.md`, `main-card.md`/`track-b.md`/`list.md`/`producer-dialog.md`);
  created-by markers on the four new files (T1 test, T2 fold+test, T5 test, T11
  builder+test, T13 map).
- [x] BLAST-GREP: PASS — zero DI-graph change (no new provider, no constructor
  signature change → no container fixture enumeration needed); no migration → the
  fresh-DB count test untouched; the one scope-list change (the popup drift-lock's
  `covered` set) is cross-checked against this plan's own T9 spec (member + popup land
  together); no hardcoded kind-count pins exist in tests (grep clean).
- [x] REUSE-CATALOG: PASS — §3 ledger line names the four `cards-*.md` shards + registry
  + symbol shards read, the nearest components and the reuse verdict; the design's
  probe report covers all plan concepts, no re-run required.
