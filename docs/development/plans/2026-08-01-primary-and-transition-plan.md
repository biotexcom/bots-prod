# primary-and-transition — plan

> Date: 2026-08-01 · Stage: PLAN (Opus 5 + xhigh, matches `agent-models.md` "Plan / Execute").
> Design (READ IN FULL FIRST): `docs/development/plans/2026-08-01-primary-and-transition-design.md`
> Hand-off: `docs/development/handoff/primary-and-transition.md`
> Executor: `dev-execute` in a fresh session. Subagents are FORBIDDEN for the work
> (`process.md`); the ONE exception this plan would use is the zero-context wording reader —
> and this phase edits no `.claude/rules/*` file, so even that is not needed (see C7).

---

## 1. Context briefing

### What is being built
One cycle has ONE set of PRIMARIES. The manager owns the round — reschedule, cancel, and the
program itself — until the round's **first ACCEPTED analysis**. From that instant the program
changes only by a doctor's authorization, and any later transition/combination is a
doctor-ordered **top-up** of the panel DIFF (the lab collects only what is missing, in ANY lab).
Dispatch into a program a doctor has already refused is tool-refused.

### Architecture + stack (what the executor must hold)
- Modular monolith, layered via Dishka; aiogram 3 bot + FastAPI; asyncpg over Postgres; Redis
  for per-user state. Python 3.13, `mypy --strict`, ruff.
- `apps/potential` (Потенциальные — the manager's brain surface), `apps/lab` (the laboratory
  surface), `apps/doctor` (the doctor conveyor). **Cross-project imports are FORBIDDEN**; the
  two seams are `libs/lab_link` (potential↔lab) and `libs/doctor_link` (potential↔doctor).
  `libs/lab_link` imports stdlib/typing ONLY (drift-locked) — never add an app import to it.
- State is EVENTS: `call_bot.candidate_events` (append-only) folded by the pure functions in
  `apps/potential/services/track_state/*`. The lab keeps its own truth in
  `call_bot.lab_sends.snapshot` (jsonb, typed `LabSnapshot`) and reports milestones BACK
  through the reverse port `CandidateLabSink`.
- The producer brain (Claude CLI subprocess) conducts the manager dialog and calls MCP tools in
  `apps/potential/mcp_producer_tools.py`. **Every business wall lives in the TOOL, never in the
  brain** — the brain must be unable to talk its way past a gate.

### Read FIRST (in this order, in full)
1. The design (path above) — all of §4. §4.3 and §4.7 carry the two non-obvious mechanics.
2. `.claude/rules/`: `architecture.md`, `error-handling.md`, `logging.md`, `testing.md`,
   `database.md` (§20 jsonb evolution), `dependency-injection.md` (§15), `timezone.md`.
3. `apps/potential/mcp_producer_tools.py` — `_program_gate` (459) · `_run_send_to_lab` (525) ·
   `_run_set_switch_program` (895) · `_resolve_plan_stamp` (484) · `_run_reschedule_send`
   (1047).
4. `apps/potential/adapters/lab_sink.py` (whole file, 283 lines) and
   `apps/lab/services/lab_intake_service.py::record` (221-325) + `_report_blood` (327-353).
5. `apps/lab/models/snapshot.py` (whole file) + `apps/lab/services/send_service.py`
   (`create_send` 123, `rebuild_send_program` 430).
6. `apps/potential/services/doctor_dispatch.py` (whole file, 650 lines).
7. `apps/potential/services/track_state/effective_program.py` +
   `apps/potential/services/program_age_block.py::donor_switch_after_reject` (279-302) +
   `apps/potential/services/track_state/fresh_cycle.py` +
   `apps/potential/services/track_state/verdict_plan.py`.

### Global constraints (exact values)
- Panel sizes, measured at Plan time (`panel_items`, probe run 2026-08-01):
  surrogate **35** slots · donor **12** · surrogate_donor **37**. surrogate∩donor = **8**
  (`anketa`, `blood_group_rh`, `hep_b`, `hep_c`, `hiv`, `syphilis`, `us_breast`, `uzi_video`).
  `surrogate − surrogate_donor` = `{us_pelvis}`; `donor − surrogate_donor` = `{cbc}`;
  `surrogate_donor − surrogate` = `{amh, infection_smears, us_pelvis_afc}` (**3**);
  `surrogate_donor − donor` = **26**. These are the numbers the carry-forward DoDs assert.
- Accepted verdicts (the lab's own set): `_ACCEPT_VERDICTS = (FileVerdict.ACCEPTED,
  FileVerdict.ACCEPTED_STALE)` — `lab_intake_service.py:104`.
- Milestone idempotency key: `(contact_id, event_type, payload->>'send_id')` — ONE row per
  send (`lab_sink.py::_milestone_exists`).
- Duty vocabulary: `DoctorLinkDuty = Literal["surrogate_verdict", "donor_verdict"]`
  (`libs/doctor_link/__init__.py:21`). `RoundKindLiteral = Literal["primary", "secondary"]`
  (:25).
- MCP `input_schema` enums are ADVISORY — every gate refuses at RUNTIME
  (`mcp_producer_tools.py:541-544`). Never trust the schema.
- Test command (the ONE canonical): `pytest tests/` (~30 s, `-n auto`). Needs the test-PG
  container: `docker compose -f deployment/dev/compose.test.yaml up -d` (once).

### Out of scope (do NOT build)
- Reschedule/cancel GATES themselves (lab-topic-dialog block E — that phase consumes
  `compute_primaries`, never builds a twin).
- The stuck-round escape (girl vanishes mid-panel post-boundary) — owner-deferred.
- Пересдача of single items / `reset_slots` (Conveyor-4) — the seam is NAMED, not built.
- Card renders of primaries state; money flows; identity-layer; any deploy.
- Carry-forward on `reschedule_send` (see C9 — a REAL pre-existing hole, deliberately left).

### §2 skill audit trail (read / skip — one line each)

| Skill | Verdict |
|---|---|
| `python-idioms` | **READ in full** — every line of new code (guard clauses, `dict.get` defaults, frozen dataclasses, no `except Exception`). |
| `error-handling-patterns` | **READ in full** — the sink hook's narrow catch + "log OR raise" + the handler matrix for the new tool refusals. |
| `structured-logging` | **READ in full** — every new path emits structured events; the refusal choke point + the new ERROR page. |
| `python-testing-strategies` | **READ in full** — TDD per task; mock at the service boundary; `AsyncMock(spec=…)`; factory fixtures. |
| `python-layered-architecture` | **READ in full** — two NEW modules (`track_state/primaries.py`, `services/duty_routing.py`): pure functions, no I/O, Protocol boundaries kept at `libs/*_link`. |
| `python-design-patterns` | **READ in full** — the new state object is a frozen dataclass + pure fold (functions first, no class ceremony); no new abstraction beyond that. |
| `postgres-patterns` | **READ in full** — new `$1`-parameterised reads only (no interpolation), jsonb-additive payload keys, NO migration, NO new index (the two queries ride the shipped `(contact_id, created_at)` + `event_type` indexes, same as `_already_sent`). |
| `test-quality` | **READ in full** — the gate matrix + the fold are business logic; the plan parametrizes the matrix and pins the fold's cycle-reset invariant. |
| `dry` (SKILL + ALL 11 `cards-*.md` shards + `docs/system/dry-registry.md`) | **READ in full** — see the REUSE-CATALOG ledger in §3. |
| `async-python-patterns` | **SKIP** — proof: no new task, TaskGroup, cancellation or blocking call. The milestone rides the EXISTING awaited post-commit path (`lab_intake_service._report_blood` shape, `:327`); dispatch keeps its shipped `fire_dispatch` supervision. |
| `telegram-features` | **SKIP** — proof: no handler, keyboard, FSM state or webhook is added. The only Telegram effect is the shipped board/topic repaint inside `rebuild_send_program` (`_edit_board_card` / `_rename_topic`, already wired). |
| `mock-telegram-server` / `/mock-sync` | **SKIP** — proof: no NEW `bot.<method>` call and no new update type; mock parity (`testing.md`) is untouched. |
| `redis-patterns` | **SKIP** — proof: no Redis key is read or written by any change. |
| `fastapi-patterns` | **SKIP** — proof: no `libs/api` route and no webapp endpoint changes. |
| `python-performance` | **SKIP** — proof: the new fold is one O(n) pass over `card.events`, already in memory, alongside ~20 identical folds per card fetch; the two new SQL reads are single-row `fetchval`/`fetchrow` on indexed columns. |
| `docker-patterns` / `docker-networking-images` | **SKIP** — proof: no compose/Dockerfile/deployment change. |
| `context7` | **SKIP** — proof: the phase names NO library, SDK, external API or CLI. Every dependency it touches is repo-internal (see the §3 ledger). |
| `harden-skill` (`spec-template.md` · `brain-template.md`) | **READ at T13/T14** — the doc-sync task invokes them by name; do not sync from memory. |

---

## 2. Norms & Safeguards

**Naming (the `dry` glossary — a name is the next author's search key)**
- `compute_primaries` / `PrimariesState` — the owner's own vocabulary, in code (design §4.8).
- `duty_for_program` / `duty_for_transition` / `duty_for_plan_doctor` — the glossary's
  `<x>_for_<y>` value→value shape.
- `latest_surrogate_verdict` / `is_surrogate_rejected` — byte-mirror of the shipped
  `latest_donor_verdict` / `is_donor_rejected`.
- Payload keys: `carry_from_send_id`, `ordered_duty`, `panel_item`, `accepted_on`.

**Typing (must pass `mypy --strict` first time)**
- New value objects are `@dataclass(frozen=True, slots=True)`.
- Closed string sets are `Literal` / the shipped `StrEnum` — a bare `str` for a closed set is a
  DEFECT. `ordered_duty` is typed `DoctorLinkDuty` in code and stored as its string value in
  jsonb; `duty_for_transition` returns `DoctorLinkDuty | None`.
- Constant collections are `frozenset`; absence is `| None`, never a sentinel string.
- `PrimariesState.accepted_send_ids: frozenset[int]`.

**Errors**
- No new exception type. The sink hook catches EXACTLY
  `(asyncpg.PostgresError, asyncpg.InterfaceError, ConnectionError, TimeoutError)` +
  `logger.exception` (the `_report_blood` contract) — a BUG still propagates.
- Tool gates return a NORMAL text result (`refused: …`, `is_error` unset) through `_refuse` —
  never an exception, never `is_error`.
- No `except Exception` anywhere in this phase.

**Logging (`logging.md`)**
- Every new refusal rides the shipped choke point `_refuse` → `producer_tool_{tool}_refused`
  (manager_id + contact_id + reason). Do NOT add a second refusal log.
- The milestone write rides the shipped `lab_sink_event_written` (adapter `_append`).
- ONE new lab event name: `lab_analysis_accepted_reported` (INFO, `send_id` + `contact_id` +
  `panel_item`) and ONE new failure name: `lab_accepted_sink_failed` (ERROR via
  `logger.exception`). Neither ends in `_started`/`_completed`, so the repo-wide pairing guard
  (`tests/test_rule_guards_drift.py::test_flow_log_events_are_paired_started_completed`) stays
  green — **do not name them with a flow suffix**.
- `lab_rebuild_program_refused` keeps its name; the FILLED-slots arm raises it to ERROR (error
  topic) and carries `reason="filled_slots"`; the status arm stays INFO with `reason="status"`.

**Time**
- `accepted_on` is stamped with `business_today()` (Tashkent) at the lab, exactly like
  `came_on` (`send_service.py:238`) and `on_date` (`:268`). **No `.claude/rules/timezone.md`
  edit is due** — this is the same lab-milestone-stamp layer those two already occupy, and the
  rule's table rows are per LAYER, not per call site (see C7). Never `datetime.now()` /
  `date.today()` / an inline `ZoneInfo`.

**Invariants that must never break**
1. ONE boundary definition. `compute_primaries` is the ONLY reader of `ANALYSIS_ACCEPTED`; no
   second accepted-counter may be written anywhere (drift-locked in T12).
2. The wall never trusts a model argument. `_run_set_switch_program` refuses regardless of
   `decided_by`.
3. The doctor's own surface is NEVER gated (`program_switched_by_doctor`,
   `deliver_to_doctor`) — that is the lift path.
4. `libs/lab_link` stays stdlib/typing-only.
5. Payload keys are ADDITIVE only (`database.md` §20) — nothing is renamed or removed, no
   migration, no DDL.
6. Every port signature change is keyword-only WITH a default, so every existing caller stays
   byte-identical.

---

## 3. Reuse + ground truth

### REUSE-CATALOG ledger (MANDATORY)
`catalog checked: cards read — cards-doctor.md, cards-lab.md, cards-potential.md,
cards-libs.md, cards-libs-flows.md, cards-libs-flows-confirm.md, cards-libs-llm.md,
cards-libs-models.md, cards-libs-repositories.md, cards-libs-telegram.md,
cards-libs-vision.md, plus docs/system/dry-registry.md (all 170 rows + both ladder lists);
symbol shards grepped — docs/system/dry-symbols/{potential,lab,libs}.md for
"primar|accepted|carry|ordered_duty|duty_for|surrogate_rejected|latest_surrogate" → the only
hits are unrelated (`primary_phone`, `replace_primary_phone_on_conn`, `program_emoji`).
Nearest components: (a) the fold family `apps/potential/services/track_state/*` — the new
`primaries.py` is its sibling in shape (pure fold over events), and the family has no card;
(b) `effective_program.py`'s donor pair — MIRRORED, not copied (the surrogate twin lives in
the same module); (c) `apps.potential.common.action_payload` — NOT applicable (this phase
writes no ACTION_EXTENDED). Why not reused: no catalog card covers a cycle-scoped boundary
fact or program→duty routing. REUSED verbatim: `lab_sink._write_milestone` (idempotency),
`snapshot.merge_snapshot_for_program` (the carry-forward constructor),
`doctor_dispatch._build_supplement` (the top-up package), `lab_repo.apply_to_snapshot` (the
locked read-modify-write), `analysis.parse_iso_date` (payload date parsing). Probe: the
design's own reuse probe report (design §New components/concepts, run 2026-08-01) covers every
concept this plan introduces — the only component added at Plan is `duty_routing.py`, whose
concept ("doctor routing duty for top-up round") that probe already queried and found nothing
for.`

### External-API verification ledger (MANDATORY)
**NO external library, SDK, API, CLI or service is touched by this phase.** Every dependency is
repo-internal. The ledger is therefore filled N/A with proof, per line:
- [N/A] constructor / client + config knobs — no client is constructed.
- [N/A] the call (sync/async signature) — no external call is added.
- [N/A] errors module / retryable classes — the only errors caught are `asyncpg`'s, whose
  classes are already used verbatim at the copied call site (`lab_intake_service.py:346-351`).
- [N/A] native retry/backoff — `error-handling.md` §4 puts asyncpg in the "no `@stamina.retry`"
  category (the Pool reconnects); `_EXTERNAL_RETRY_REGISTRY` gains no row.
- [N/A] structured-output/schema limits — no model schema is called.
- [N/A] every named dep — the phase names none.
- [N/A] consumer-shaped probe for a NEW surface — none is new. (Internal facts were probed
  instead; see below.)

**Internal ground truth — every fact a task's correctness depends on, read at Plan time:**

| Fact | Proof |
|---|---|
| `_ACCEPT_VERDICTS = (ACCEPTED, ACCEPTED_STALE)` | `apps/lab/services/lab_intake_service.py:104` |
| the post-commit hook point sits after the blood hook | `lab_intake_service.py:319-325` |
| the filled slot for THIS file is found by `slot.filled and slot.file_id == inp.file_id` | `lab_intake_service.py:313-318` (the blood hook's own predicate) |
| milestone idempotency is keyed on `payload->>'send_id'` | `lab_sink.py:58-72` |
| the mirror fires only on a NON-duplicate write | `lab_sink.py:103-125` (`_write_milestone` returns before `_append` on a duplicate) |
| `EventType` has NO `ANALYSIS_ACCEPTED` today | probe 2026-08-01: `hasattr(EventType, "ANALYSIS_ACCEPTED") == False` |
| `apps/potential/services/track_state/primaries.py` does not exist | probe: `ModuleNotFoundError` |
| `apps/potential/services/duty_routing.py` does not exist | probe: `ImportError: cannot import name 'duty_routing'` |
| `effective_program` has neither `is_surrogate_rejected` nor `latest_surrogate_verdict` | probe: both `hasattr` → False |
| the came-gate lives in `_run_set_switch_program` | `mcp_producer_tools.py:935-946` |
| `send_to_lab` auto-persists a differing program (the Review-[10] backdoor) | `mcp_producer_tools.py:676-700`; behaviour pinned green today by `tests/apps/potential/test_mcp_producer_tools.py::test_send_to_lab_implicit_switch_writes_event` |
| `rebuild_send_program` refuses ANY non-ANNOUNCED send today | `send_service.py:444-448`; green today: `tests/apps/lab/services/test_send_service.py::test_rebuild_send_program_never_touches_a_send_she_came_to` |
| **the mirror only ever offers an `announced` send to the rebuild** | `apps/potential/services/mirror.py:186` (`WHERE s.contact_id = $1 AND s.status = 'announced'`) — **without widening this, design change 4 is dead code** (C1) |
| `_repaint_identity` already uses the widened set | `mirror.py:224` (`status IN ('announced', 'arrived')`) — the precedent |
| `merge_snapshot_for_program` keeps a surviving fill and drops a non-asked slot | `snapshot.py:114-126`; probe 2026-08-01: a filled `cbc_esr` (surrogate) vanishes on a re-cut to donor because the donor panel does not ask for it |
| `apply_to_snapshot` is a locked read-modify-write and `mutate` must be pure | `apps/lab/repositories/lab_repo.py:405-438` |
| `dispatch_case` accepts `duty=` + `supplement=` + `round_kind=` | `libs/doctor_link/__init__.py:96-107` |
| `_forward_locked` passes `round_kind="primary"` to a doctor seeing her for the first time | `doctor_dispatch.py:518` — the precedent T11 follows |
| the doctor-2 supplement header is hardcoded «1-го врача» | `doctor_dispatch.py:596` (C4) |
| `DOCTOR_VERDICT` payload carries `duty` | queried at `doctor_dispatch.py:610` |
| legacy `ANALYSIS_RESULT.payload["verdict"]` ∈ {ok, treatment_needed, rejected} | `analysis_service.py:112`, `compute_doctor_1st.py:36-48` |
| conveyor `DOCTOR_VERDICT.payload["kind"]` ∈ {approved, preliminary_approved, cure_first, rejected} | `compute_doctor_1st.py:119` |
| the "what is a surrogate rejection" rule ALREADY exists once | `program_age_block.py:286-295` inside `donor_switch_after_reject` (C3) |
| `_DUTY_TO_DOCTOR` maps duty→plan doctor | `verdict_plan.py:39-42` |
| `reschedule_send` re-creates the send WITHOUT the plan stamp | `mcp_producer_tools.py:1127-1140` (C10) |
| only ONE class implements `LabDispatcher` | grep: `apps/lab/adapters/lab_link.py:33`; call sites `mcp_producer_tools.py:616` + `:1111` |
| `_FORWARD_PENDING_SQL` is suppressed by ANY newer `duty=donor_verdict` dispatch | `doctor_dispatch.py:91-96` — so a donor-side top-up correctly satisfies the forward (T11 test) |
| doctor folds key on the duty, so a routed top-up lands on the right line | `compute_doctor_1st.py:182-186`, `compute_doctor_2nd.py:188-192` |

---

## 4. Clarify log — every ambiguity, resolved (nothing left open)

Per `feedback_plan_stage_no_questions` the Plan stage asks the owner NOTHING; each entry below
is resolved from the code + the design, with its evidence.

- **C1 · The mirror never offers an ARRIVED send to the rebuild.** Design change 4 widens
  `rebuild_send_program`'s belt to allow ANNOUNCED **and** ARRIVED while zero analyses are
  accepted — but the only caller (`mirror._rebuild_program`, `mirror.py:181-190`) selects
  `WHERE s.status = 'announced'`, so the widened belt would never be reached. **Resolution:**
  T6 widens the mirror query to `s.status IN ('announced', 'arrived')`, ordering by `s.id DESC`
  as today, mirroring the shipped `_repaint_identity` query (`mirror.py:224`). Locked by a
  source-grep test (testing.md §27).
- **C2 · The lab-side belt must be ATOMIC or its promise is false.** Design §4.4 says "a filled
  panel can never be re-cut mid-collection". A read-then-write check cannot promise that.
  **Resolution:** T6 performs the check AND the re-cut inside one `apply_to_snapshot` mutate
  (the shipped locked RMW the intake itself uses), then moves the program column only on
  success. Side effect accepted and recorded: a refused rebuild still bumps
  `lab_sends.last_activity_at` (the UPDATE runs either way) — cosmetic for the idle sweep.
- **C3 · "What is a surrogate rejection" would become a second home.**
  `program_age_block.donor_switch_after_reject` already spells the rule (conveyor
  `DOCTOR_VERDICT(duty=surrogate_verdict, kind=rejected)` OR legacy
  `ANALYSIS_RESULT(verdict=rejected)`). **Resolution:** T7 puts the per-event predicate
  `is_surrogate_reject_event(ev)` in `effective_program.py` beside the new pair and refactors
  `donor_switch_after_reject` to call it — one home for the business rule (dry: "a business
  rule is extracted however short"). The two AGGREGATIONS stay separate on purpose: the gate
  asks "is her LATEST ruling a reject" (a later approval lifts it); the donor-try lift asks
  "when was she last rejected" (ordering, never lifted by a later verdict).
- **C4 · The supplement header lies for a donor→surrogate transition.** `_build_supplement`
  hardcodes «🥼 Заключение 1-го врача» (`doctor_dispatch.py:596`), but a top-up ordered by the
  DONOR doctor carries HIS conclusion. **Resolution:** T11 derives the header from the verdict
  payload's own `duty` (`surrogate_verdict` → «1-го врача», `donor_verdict` → «2-го врача»);
  every existing caller passes a d1 payload, so today's text is byte-identical.
  `_latest_d1_verdict_payload` is generalized to `_latest_verdict_payload(contact_id, duty)`
  with the d1 call sites passing `"surrogate_verdict"`.
- **C5 · Which prior verdict rides a top-up?** The one from the OTHER side — the doctor who has
  already ruled. **Resolution:** T11 fetches `_latest_verdict_payload(contact_id, other_duty)`
  where `other_duty` is the opposite of the resolved `ordered_duty`; None → empty supplement
  (the shipped `question_package` behaviour).
- **C6 · `round_kind` for a top-up.** `is_retake` is True for every post-close send, so today's
  rule would hand the RECEIVING doctor a "secondary" round — which suppresses the anketa album
  (`delivery.py:326`) and chains replies to a round he never had. `_forward_locked` already
  solves the identical case by passing `round_kind="primary"` (`doctor_dispatch.py:518`).
  **Resolution:** T11 makes `_round_kind_for_send` DUTY-aware: `"secondary"` only when
  `is_retake` AND a prior `SENT_TO_DOCTOR` for that duty exists; else `"primary"`. Normal
  same-duty retakes keep today's outcome exactly.
- **C7 · No `.claude/rules/timezone.md` row is due.** The rule mandates a row for a new LAYER
  that reads/shows time. `accepted_on = business_today()` sits in the SAME layer as the shipped
  `came_on` (`send_service.py:238`) and `on_date` (`:268`) stamps, neither of which has its own
  row — the table's lab rows describe RENDER sites. Adding a row would open the rules door
  (wording-reader subagent + own commit + journal) for zero information. **Resolution:** no
  rule file is edited by this phase.
- **C8 · Does `PrimariesState` join `PotentialCardData`?** No. Card renders of primaries state
  are explicitly out of scope (design §7), and the shipped precedent for a producer belt is to
  re-fold `card.events` (`card_data.py:73-76` — «the producer belts re-fold `card.events`
  through the same `compute_question_state`»). A field nobody renders would be dead weight.
  **Resolution:** every consumer calls `compute_primaries(card.events)` directly.
- **C9 · `reschedule_send` still loses accepted fills.** A reschedule cancels the send and
  creates a fresh one with an EMPTY panel (`mcp_producer_tools.py:1109-1118`); it is gated on
  age + reason only (`_reschedule_preflight`, `:1015-1045`), so post-arrival it is allowed and
  the fills are lost. This is PRE-EXISTING and unchanged by this phase; the design puts
  reschedule gates in lab-topic-dialog block E. **Resolution:** NOT changed here; surfaced to
  the owner in the session report (🟡) and named for block E.
- **C10 · A rescheduled top-up would lose its routing.** The reschedule payload copies
  `program` / `is_retake` / `passport_id` / `supersedes_send_id` from the previous dispatch but
  NOT the stamp keys (`:1127-1140`), so a rescheduled top-up would fall back to the program
  mapping and re-hit grill G6. **Resolution:** T10 carries `ordered_duty` forward from the
  previous payload, VERBATIM. The `verdict_event_id`/`plan_step` stamp is a SEPARATE
  pre-existing loss (a rescheduled plan step renders "not started" forever) — the owner ruled
  2026-08-01 «это чиним обязательно», so T10 carries all three keys in one loop, with its own
  test. Nothing else about `reschedule_send` changes (its gates stay block E's — see C9).
- **C11 · What does "started" key on?** `first_send_id is not None`, NOT `started_on`. A
  malformed `accepted_on` must never leave the wall open; the date is best-effort for renders.
- **C12 · Same-program second round is also a top-up.** `carry_from_send_id` is passed whenever
  primaries started (design §4.6), including a same-program retake — she already gave those
  items, and the lab collects the diff. Intended; asserted in T9's DoD.
- **C13 · Which send does the carry read?** `PrimariesState.last_accepted_send_id` — the LAST
  send that produced an accept, in event order. `max(accepted_send_ids)` would rely on id
  monotonicity; an explicit field states the fact.
- **C14 · A new `EventType` member is safe for every reader.** `CandidateEventsRepository`
  coerces `EventType(raw_type)` and skips on `ValueError` (`candidate_events_repo.py:62-63`);
  `advisor_context._EVENT_RENDERERS` and `report/detailed_rows` are `dict.get` dispatches, so
  an unknown type is silently ignored. The milestone is deliberately NOT added to the advisor
  HISTORY renderers (noise: one line per round) — the brain learns the fact from the STATE line
  T8 adds.
- **C15 · How does the brain KNOW the boundary passed?** Design §4.9(b) requires the brain to
  relay instead of calling `set_switch_program` — which is only possible if the fact is in its
  context. The shipped mechanism for making a CODE gate visible is a line in the manager-scope
  STATE (`advisor_context`, the f9 §4.7 precedent). **Resolution:** T8 adds ONE STATE line.
  Without it the brain would learn the wall only by hitting it, contradicting the rule T13
  writes.
- **C16 · `send_id_int` is not reused for the fold.** It exists
  (`doctor_dispatch_fold.py:14`) but logs `doctor_event_payload_malformed`, a misleading
  analytics key for a lab milestone. Four trivial lines sit below the dry extraction floor.
  **Resolution:** `primaries.py` parses locally and logs `primaries_payload_malformed`.

---

## 5. Task graph

```
T1 milestone vocabulary + port + adapter (potential half)
 ├─► T2 lab producer: the accept hook                        [needs T1's port]
 └─► T3 compute_primaries fold                               [needs T1's EventType]
        ├─► T4 program wall: set_switch_program
        │     └─► T5 program lock: send_to_lab
        │           └─► T9 carry-forward top-up
        │                 └─► T10 ordered_duty stamp
        │                       └─► T11 dispatch routing
        ├─► T7 entry guard: standing surrogate refusal        [after T5 — same file]
        └─► T8 the brain's STATE line                         [after T3]
T6  lab belt + mirror widening                                [P] — no file overlap
T12 one-boundary drift-lock + decision-reversal sweep         [after T1..T11]
T13 brain rule deltas                                         [P] — after T4/T5/T7 land
T14 knowledge-sync: specs, catalogs, registries               [last]
```

`[P]` = truly independent. T6 touches only `apps/lab/services/send_service.py`,
`apps/potential/services/mirror.py` and their tests — no overlap with T4/T5/T7
(`mcp_producer_tools.py`). T13 touches only `ai/**`.

**Every task ends with its own commit.** Commits inside the dev cycle are pre-authorized —
never ask.

---

## 6. Tasks

### T1 — the boundary milestone: vocabulary, port, adapter

**Files**
- `apps/potential/models/enums.py` (edit — one member)
- `libs/lab_link/__init__.py` (edit — one Protocol method)
- `apps/potential/adapters/lab_sink.py` (edit — one method)
- `tests/apps/potential/adapters/test_lab_sink.py` (edit — 3 new tests)

**Interfaces**
```python
# apps/potential/models/enums.py — after ANALYSES_COLLECTED
    # primary-and-transition §4.1: the round's FIRST accepted analysis — the ONE
    # boundary fact both this phase's gates and lab-topic-dialog block E read
    # (through compute_primaries; never a live lab read).
    ANALYSIS_ACCEPTED = "analysis_accepted"

# libs/lab_link/__init__.py — inside CandidateLabSink, after lab_no_show
    async def analysis_accepted(
        self,
        *,
        contact_id: int,
        send_id: int,
        panel_item: str,
        accepted_on: date,
    ) -> None: ...

# apps/potential/adapters/lab_sink.py — after lab_no_show
    async def analysis_accepted(
        self,
        *,
        contact_id: int,
        send_id: int,
        panel_item: str,
        accepted_on: date,
    ) -> None:
        """primary-and-transition §4.1: the round's first accepted analysis.
        Fired on EVERY accept; `_write_milestone` keeps ONE row per send, so a
        first write lost to a transient failure self-heals on the next accepted
        file (grill G1). The mirror therefore fires exactly once per round."""
        await self._write_milestone(
            contact_id=contact_id,
            event_type=EventType.ANALYSIS_ACCEPTED,
            send_id=send_id,
            payload={
                "send_id": send_id,
                "panel_item": panel_item,
                "accepted_on": accepted_on.isoformat(),
            },
        )
```

**TDD steps**
1. Write the failing tests in `tests/apps/potential/adapters/test_lab_sink.py` (append; they
   use the file's shipped `_seed_contact` / `_events_of` helpers and the real test pool):
```python
async def test_analysis_accepted_writes_one_milestone_per_send(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # §4.1: the FIRST accept of a send is the boundary; every later accept of
    # the SAME send is a self-heal no-op.
    cid = await _seed_contact(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await sink.analysis_accepted(
        contact_id=cid, send_id=7, panel_item="cbc_esr", accepted_on=date(2026, 8, 1)
    )
    await sink.analysis_accepted(
        contact_id=cid, send_id=7, panel_item="hiv", accepted_on=date(2026, 8, 2)
    )

    evs = await _events_of(test_pool, cid, EventType.ANALYSIS_ACCEPTED)
    assert len(evs) == 1
    assert evs[0].payload == {
        "send_id": 7,
        "panel_item": "cbc_esr",
        "accepted_on": "2026-08-01",
    }


async def test_a_second_send_gets_its_own_milestone(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    cid = await _seed_contact(test_pool)
    sink = EventCandidateLabSink(test_pool)

    await sink.analysis_accepted(
        contact_id=cid, send_id=7, panel_item="hiv", accepted_on=date(2026, 8, 1)
    )
    await sink.analysis_accepted(
        contact_id=cid, send_id=8, panel_item="hiv", accepted_on=date(2026, 8, 3)
    )

    evs = await _events_of(test_pool, cid, EventType.ANALYSIS_ACCEPTED)
    assert [e.payload["send_id"] for e in evs] == [7, 8]


async def test_the_first_accept_repaints_the_open_card_once(
    test_pool: asyncpg.Pool, cleanup_pg: None
) -> None:
    # fix-3 §4.8: the sink is a candidate_events write path, so the manager's
    # open card repaints — and only on the non-duplicate write.
    cid = await _seed_contact(test_pool)
    mirror = MagicMock()
    sink = EventCandidateLabSink(test_pool, mirror=mirror)

    await sink.analysis_accepted(
        contact_id=cid, send_id=7, panel_item="hiv", accepted_on=date(2026, 8, 1)
    )
    await sink.analysis_accepted(
        contact_id=cid, send_id=7, panel_item="cbc_esr", accepted_on=date(2026, 8, 1)
    )

    assert mirror.fire.call_count == 1
```
   (add `from unittest.mock import MagicMock` to the test module's imports.)
2. Run: `pytest tests/apps/potential/adapters/test_lab_sink.py -q`
   → **expect FAIL**: `AttributeError: ANALYSIS_ACCEPTED` (proven absent by the Plan probe).
3. Implement the three edits above (enum member → port method → adapter method).
4. Run: `pytest tests/apps/potential/adapters/test_lab_sink.py -q` → **expect PASS** (all
   pre-existing tests in the file stay green).
5. Run `/lint` on the three touched files.
6. Commit:
   `git add apps/potential/models/enums.py libs/lab_link/__init__.py apps/potential/adapters/lab_sink.py tests/apps/potential/adapters/test_lab_sink.py && git commit -m "feat(primary-and-transition): T1 the lab reports the round's first accepted analysis"`

**Definition of Done** — two accepts on send 7 leave exactly ONE `candidate_events` row with
`payload = {"send_id": 7, "panel_item": "cbc_esr", "accepted_on": "2026-08-01"}`; send 8 gets
its own row; the mirror fired once. `libs/lab_link` still imports stdlib/typing only.

**Risk / rollback** — additive only; `git revert` of the single commit restores the previous
vocabulary (nothing has written the event yet).

---

### T2 — the lab producer: fire the milestone on every accepted file

**Files**
- `apps/lab/services/lab_intake_service.py` (edit — one hook + one call)
- `tests/apps/lab/services/test_lab_intake_service.py` (edit — 3 new tests)
- `docs/system/apps/lab/logging-events.md` + `tests/apps/lab/test_logging_events.py` (rows for
  the two new event names — shipped here so the promise carries its guard)

**Interfaces**
```python
# apps/lab/services/lab_intake_service.py — in record(), directly after the blood hook
        if verdict in _ACCEPT_VERDICTS:
            await self._report_accepted(send_id, new_snap, inp.file_id)

    async def _report_accepted(
        self, send_id: int, snap: LabSnapshot, file_id: str
    ) -> None:
        """primary-and-transition §4.1: report the accepted analysis to the
        girl's history AFTER the record transaction committed (the
        `_report_blood` contract). Fired on EVERY accepted file — the sink keeps
        one row per send, so a lost first write self-heals on the next accept
        (grill G1). An INFRA failure is logged loud and swallowed: the lab UI is
        never broken by the potential side; a BUG propagates."""
        if self._sink is None:
            return
        panel_item = next(
            (s.panel_item for s in snap.slots if s.filled and s.file_id == file_id),
            None,
        )
        if panel_item is None:
            return  # an accepted file that filled no slot has no boundary to report
        try:
            send = await self._repo.get(send_id)
            if send is None or send.contact_id is None:
                return  # pre-1c send — no linked girl to report to
            await self._sink.analysis_accepted(
                contact_id=send.contact_id,
                send_id=send_id,
                panel_item=panel_item,
                accepted_on=business_today(),
            )
            logger.info(
                "lab_analysis_accepted_reported",
                send_id=send_id,
                contact_id=send.contact_id,
                panel_item=panel_item,
            )
        except (
            asyncpg.PostgresError,
            asyncpg.InterfaceError,
            ConnectionError,
            TimeoutError,
        ):
            logger.exception("lab_accepted_sink_failed", send_id=send_id)
```

**TDD steps**
1. Write the failing tests (append to `tests/apps/lab/services/test_lab_intake_service.py`,
   reusing that module's shipped service factory + `SlottingInput` builders — read the file's
   existing accept-path test and copy its arrangement verbatim):
   - `test_an_accepted_file_reports_the_boundary_to_the_sink` — one accepted analysis →
     `sink.analysis_accepted` awaited once with `contact_id`, `send_id`, the filled
     `panel_item` and `accepted_on == business_today()` (use the module's existing clock
     pattern if it has one; otherwise assert `isinstance(..., date)` plus the other three
     kwargs exactly).
   - `test_a_rejected_file_reports_nothing` — a non-accept verdict →
     `sink.analysis_accepted.assert_not_awaited()`.
   - `test_a_sink_failure_never_breaks_the_intake` — `sink.analysis_accepted.side_effect =
     asyncpg.PostgresError("down")` → `record(...)` still returns its normal
     `{"verdict": …, "filled": …, "total": …}` dict and `capture_logs` contains
     `lab_accepted_sink_failed`.
2. Run: `pytest tests/apps/lab/services/test_lab_intake_service.py -q`
   → **expect FAIL** (`AssertionError: Expected 'analysis_accepted' to have been awaited` —
   the hook does not exist).
3. Implement the hook + call.
4. Add the doc rows: in `docs/system/apps/lab/logging-events.md` add
   `lab_analysis_accepted_reported` (INFO — the round's first accepted analysis reported to the
   girl's history; fields `send_id`, `contact_id`, `panel_item`) and `lab_accepted_sink_failed`
   (ERROR — the boundary milestone could not be written; the next accepted file retries).
   Add a parametrized test in `tests/apps/lab/test_logging_events.py` naming both events
   (copy the shape of `test_video_extract_and_orphan_sweep_events_documented`).
5. Run: `pytest tests/apps/lab/ -q` → **expect PASS**.
6. `/lint`; commit:
   `git add apps/lab/services/lab_intake_service.py tests/apps/lab/ docs/system/apps/lab/logging-events.md && git commit -m "feat(primary-and-transition): T2 every accepted analysis reports the boundary"`

**Definition of Done** — accepting `hiv` on send 7 for contact 42 awaits
`analysis_accepted(contact_id=42, send_id=7, panel_item="hiv", accepted_on=<today, Tashkent>)`;
a rejected file reports nothing; a `PostgresError` from the sink leaves `record()`'s return
value untouched and pages `lab_accepted_sink_failed` at ERROR.

**Risk / rollback** — the hook is post-commit and swallowing; worst case is a missing milestone
(the wall stays open for that round) — reverting the commit restores today's behaviour exactly.

---

### T3 — `compute_primaries`: the ONE boundary fold

**Files**
- `apps/potential/services/track_state/primaries.py` (**NEW**)
- `tests/apps/potential/services/track_state/test_primaries.py` (**NEW**)

**Interfaces**
```python
"""compute_primaries — the cycle's PRIMARIES boundary (primary-and-transition §4.2).

One cycle has ONE set of primaries: the first panel the girl gives. The moment
her round's FIRST analysis is ACCEPTED the program stops being the manager's to
change — this fold is the ONE place that fact is derived, and both this phase's
gates and lab-topic-dialog block E read it (never a second counter, never a live
lab read).

Cycle-scoped: the fold RESETS on `ADDED_TO_PIPELINE` (the `fresh_cycle`
lifecycle precedent) — a girl re-entering потенциальные starts with a clean
program authority. Standing DOCTOR blocks do NOT reset; they live in
`effective_program` and are lifted only by a newer doctor ruling.
"""

@dataclass(frozen=True, slots=True)
class PrimariesState:
    """The cycle's primaries picture. `started` is the boundary both phases read."""

    started_on: date | None = None
    first_send_id: int | None = None
    accepted_send_ids: frozenset[int] = frozenset()
    last_accepted_send_id: int | None = None

    @property
    def started(self) -> bool:
        """The boundary. Keyed on the FIRST accepted send, never on the date — a
        malformed `accepted_on` must not leave the program wall open (C11)."""
        return self.first_send_id is not None


def compute_primaries(events: Iterable[CandidateEvent]) -> PrimariesState: ...
```
Implementation shape (one pass, tolerant parse, no I/O):
```python
def compute_primaries(events: Iterable[CandidateEvent]) -> PrimariesState:
    started_on: date | None = None
    first_send_id: int | None = None
    last_send_id: int | None = None
    accepted: list[int] = []
    for ev in events:
        if ev.event_type is EventType.ADDED_TO_PIPELINE:
            started_on = first_send_id = last_send_id = None
            accepted = []
            continue
        if ev.event_type is not EventType.ANALYSIS_ACCEPTED:
            continue
        send_id = _send_id(ev)
        if send_id is None:
            continue
        if send_id not in accepted:
            accepted.append(send_id)
        last_send_id = send_id
        if first_send_id is None:
            first_send_id = send_id
            started_on = _day(ev.payload.get("accepted_on"))
    return PrimariesState(
        started_on=started_on,
        first_send_id=first_send_id,
        accepted_send_ids=frozenset(accepted),
        last_accepted_send_id=last_send_id,
    )
```
`_send_id(ev)` → `int(ev.payload["send_id"])`, logging `primaries_payload_malformed`
(WARNING, `event_id` + `contact_id`) and returning None on `KeyError`/`TypeError`/`ValueError`.
`_day(raw)` → `parse_iso_date(str(raw))` from `track_state.analysis`, returning None on
`ValueError`/`TypeError` (the same tolerant-payload discipline `compute_analyses` uses).

**TDD steps**
1. Write `tests/apps/potential/services/track_state/test_primaries.py` in full (read
   `tests/apps/potential/services/track_state/test_fresh_cycle.py` first and copy its
   event-builder idiom / the dir's `conftest.py` factory):
   - `test_no_accepts_means_the_boundary_is_open` — `[added_to_pipeline, sent_to_lab]` →
     `started is False`, `accepted_send_ids == frozenset()`, `last_accepted_send_id is None`.
   - `test_the_first_accept_closes_the_boundary` — one `analysis_accepted(send_id=7,
     accepted_on="2026-08-01")` → `started is True`, `first_send_id == 7`,
     `started_on == date(2026, 8, 1)`, `accepted_send_ids == {7}`.
   - `test_a_second_round_joins_the_cycle_without_moving_the_first` — accepts on 7 then 9 →
     `first_send_id == 7`, `last_accepted_send_id == 9`, `accepted_send_ids == {7, 9}`.
   - `test_a_new_cycle_reopens_the_boundary` — accept on 7, then `added_to_pipeline` →
     `started is False` and every field empty (grill G3).
   - `test_a_new_cycle_then_a_new_accept_starts_fresh` — accept 7, `added_to_pipeline`,
     accept 11 → `first_send_id == 11`.
   - `test_a_malformed_send_id_is_skipped_not_raised` — payload `{"send_id": "boom"}` →
     `started is False`, and `capture_logs` holds `primaries_payload_malformed`.
   - `test_a_malformed_date_still_closes_the_boundary` — payload
     `{"send_id": 7, "accepted_on": "not-a-date"}` → `started is True`, `started_on is None`
     (C11).
   - `test_duplicate_accepts_of_one_send_count_once` — two accepts of send 7 (a replay the
     sink would normally have deduped) → `accepted_send_ids == {7}`.
2. Run: `pytest tests/apps/potential/services/track_state/test_primaries.py -q`
   → **expect FAIL**: `ModuleNotFoundError: apps.potential.services.track_state.primaries`
   (proven at Plan).
3. Implement `primaries.py`.
4. Run the same command → **expect PASS** (8 tests).
5. `/lint`; commit:
   `git add apps/potential/services/track_state/primaries.py tests/apps/potential/services/track_state/test_primaries.py && git commit -m "feat(primary-and-transition): T3 compute_primaries — one cycle, one boundary"`

**Definition of Done** — the eight cases above pass; the module imports nothing but stdlib +
`apps.potential.models.*` + `track_state.analysis.parse_iso_date` (no I/O, no repo, no service).

**Risk / rollback** — pure function with no callers yet; revert is free.

---

### T4 — the program wall: `set_switch_program` refuses post-boundary

**Files**
- `apps/potential/mcp_producer_tools.py` (edit — replace the came-gate, lines 935-946)
- `apps/potential/mcp_producer_messages.py` (edit — add `SWITCH_AFTER_PRIMARIES`, **delete**
  `switch_after_came`)
- `tests/apps/potential/test_mcp_producer_tools.py` (edit — rewrite 3 tests, add 2)

**Interfaces**
```python
# apps/potential/mcp_producer_messages.py — replaces switch_after_came
    SWITCH_AFTER_PRIMARIES = (
        "refused: her first analysis of this cycle is already accepted — the "
        "program decision now belongs to her doctor. Relay her wish to him "
        "(ask_doctor where the program is still askable, otherwise "
        "deliver_to_doctor) and tell the manager whose decision it is now."
    )

# apps/potential/mcp_producer_tools.py — in _run_set_switch_program, replacing 935-946
        if compute_primaries(card.events).started:
            # primary-and-transition §4.3: the boundary is the round's FIRST
            # ACCEPTED analysis (it REPLACES the fix-3 §4.14 came-gate — between
            # arrival and the first accept a switch is allowed again, the owner's
            # «пришла, но сдача сорвалась» escape). The wall never reads
            # `decided_by`: a doctor-decided switch rides his own surface
            # (`program_switched_by_doctor`), so the brain cannot lie past it.
            return _refuse(
                ctx,
                "set_switch_program",
                contact_id,
                "primaries_started",
                reply=ProducerMsg.SWITCH_AFTER_PRIMARIES,
            )
```
Import `compute_primaries` from `apps.potential.services.track_state.primaries`.

**TDD steps**
1. Rewrite the three came-gate tests in `tests/apps/potential/test_mcp_producer_tools.py`
   (:513-568) and add two:
   - `test_switch_refused_after_the_first_accepted_analysis` (replaces
     `test_switch_refused_after_she_came_to_the_lab`): card ACTIVE, `program_type="donor"`,
     `card.events = [_accept_event(send_id=9)]` → the reply contains `refused` and
     `"belongs to her doctor"`; `mocks.setter.set_program_type.assert_not_awaited()`.
   - `test_switch_after_primaries_stages_nothing_on_a_compose_turn` (replaces
     `test_switch_after_came_stages_nothing_on_a_compose_turn`): same card,
     `_ctx(confirmed=False, staging=staging)` → refusal, `staging.items == []` (the gate sits
     ABOVE the stage point).
   - `test_switch_after_arrival_but_before_any_accept_still_goes_through` (replaces
     `test_switch_before_she_came_still_goes_through`): card ACTIVE with
     `card.analyses.came_on = date(2026, 7, 30)` and **no** accept event →
     `"program set: surrogate"` and `set_program_type` awaited once. **This is the owner's new
     escape and the single most important row of the matrix.**
   - `test_the_wall_ignores_a_doctor_decided_by_argument`: accept event present,
     `{"program": "donor", "decided_by": "doctor", "full_ru": …, "full_uz": …}` → still
     refused (the brain cannot lie through the arg).
   - `test_a_new_cycle_reopens_the_switch`: events
     `[accept(send_id=9), added_to_pipeline]` → the switch goes through (G3 end-to-end).
   Add a module-level helper beside `_card`:
```python
def _accept_event(send_id: int = 9, eid: int = 500) -> CandidateEvent:
    """The boundary milestone the primaries fold reads."""
    return CandidateEvent(
        id=eid,
        contact_id=101,
        event_type=EventType.ANALYSIS_ACCEPTED,
        payload={"send_id": send_id, "panel_item": "hiv", "accepted_on": "2026-08-01"},
        created_at=datetime(2026, 8, 1, tzinfo=UTC),
        created_by=0,
    )
```
2. Run: `pytest tests/apps/potential/test_mcp_producer_tools.py -q`
   → **expect FAIL** on the new rows (today the switch is allowed whenever `came_on is None`
   and refused whenever it is set — both directions proven green at Plan).
3. Implement: replace the came-gate block; add the message; delete
   `ProducerMsg.switch_after_came` (no other caller — grep proves it).
4. Run: `pytest tests/apps/potential/ -q` → **expect PASS**.
5. `/lint`; commit:
   `git add apps/potential/mcp_producer_tools.py apps/potential/mcp_producer_messages.py tests/apps/potential/test_mcp_producer_tools.py && git commit -m "feat(primary-and-transition): T4 the program wall stands at the first accepted analysis"`

**Definition of Done** — with ONE `analysis_accepted` event in her cycle, every
`set_switch_program` call is refused regardless of `decided_by`, nothing is staged and
`set_program_type` is never awaited; with an arrival but no accept the switch still commits;
`grep -rn "switch_after_came" apps/ tests/` returns nothing.

**Risk / rollback** — behaviour change on a live manager path; the refusal text is
brain-facing (the brain composes the manager's wording). Revert restores the came-gate.

---

### T5 — the program lock: `send_to_lab` may not switch the program past the boundary

**Files**
- `apps/potential/mcp_producer_tools.py` (edit — one gate in `_run_send_to_lab`)
- `apps/potential/mcp_producer_messages.py` (edit — add `SEND_PROGRAM_LOCKED`)
- `tests/apps/potential/test_mcp_producer_tools.py` (edit — 3 new tests)

**Interfaces**
```python
# apps/potential/mcp_producer_messages.py — under "-- send_to_lab"
    SEND_PROGRAM_LOCKED = (
        "refused: the program is locked for this cycle — her first analysis is "
        "already accepted, so a send must use her CURRENT program. Changing it "
        "is the doctor's decision: he switches the program himself, and only "
        "then does the top-up send go out."
    )

# apps/potential/mcp_producer_tools.py — in _run_send_to_lab, right after the
# `_program_gate` block (currently :597-599)
        primaries = compute_primaries(card.events)
        if _program_locked(program, primaries, card.contact.program_type):
            return _refuse(
                ctx, "send_to_lab", contact_id, ProducerMsg.SEND_PROGRAM_LOCKED
            )
```

**AMENDED at Execute (2026-08-01) — the §Self-verify BLAST-GREP (d) prediction was
WRONG.** It claimed T5 "adds ≤6 lines" to `_run_send_to_lab` without tripping a ratchet.
It does: the inline form above puts the function at **51 statements > the ruff PLR0915 cap
of 50**, and `test_noqa_counts_do_not_grow` counts noqa codes PER OCCURRENCE
(`tests/tooling/dry/test_size_ratchets.py:43`), so adding `PLR0915` to the function's
existing `# noqa: C901, PLR0912` would go RED. The plan's own rule stands — fix the code,
never suppress — so T5 ALSO extracts two small pure helpers from `_run_send_to_lab`,
zero behaviour change:
- `_program_locked(program, primaries, persisted) -> bool` — the belt above, as a named
  predicate beside `_program_gate`.
- `_stale_passport_note(row) -> str | None` — collapses the shipped `read_date` +
  `stale_note` pair (vision-speed §4.5) into one call.

This buys the headroom T10 also needs. T10 hit the SAME wall twice more and extracted for
the same reason, again with zero behaviour change:
- `_send_stamp(args, events, primaries, …)` — the transition branch's 6 statements become
  one call inside `_run_send_to_lab`.
- `_carried_stamp(prev)` — the reschedule carry loop (a `for` + an `if`) put
  `_run_reschedule_send` at **14 branches > the PLR0912 cap of 12**; as a dict
  comprehension in its own function it is one call at the site.

`_resolve_plan_stamp`'s return widens `dict[str, int]` → `dict[str, Any]`, since
`ordered_duty` is a string beside the two ints. Recorded rather than silently absorbed,
per `dev-execute` §5.

**TDD steps**
1. Add the failing tests:
   - `test_send_to_lab_refuses_a_program_switch_past_the_boundary` — card with
     `contact.program_type = "surrogate"`, `events=[_accept_event()]`, args
     `program="donor"` → `refused` in the text,
     `mocks.dispatcher.create_send.assert_not_awaited()`,
     `mocks.setter.set_program_type.assert_not_awaited()`.
   - `test_send_to_lab_accepts_the_matching_program_past_the_boundary` — same card, args
     `program="surrogate"` → `"sent: send_id=9"`.
   - `test_before_the_boundary_a_differing_program_still_dispatches` — no accept event,
     `program_type="surrogate"`, args `program="donor"` → dispatch happens AND the implicit
     `PROGRAM_SWITCHED` event is still written (today's Review-[10] behaviour, unchanged).
2. Run: `pytest tests/apps/potential/test_mcp_producer_tools.py -q` → **expect FAIL** on the
   first test (today the send dispatches and silently persists `donor` —
   `test_send_to_lab_implicit_switch_writes_event` proves it green).
3. Implement the gate + the message.
4. Run: `pytest tests/apps/potential/ -q` → **expect PASS**.
5. `/lint`; commit:
   `git add apps/potential/mcp_producer_tools.py apps/potential/mcp_producer_messages.py tests/apps/potential/test_mcp_producer_tools.py && git commit -m "feat(primary-and-transition): T5 a send can no longer switch the locked program"`

**Definition of Done** — post-boundary, `send_to_lab(program != persisted)` refuses before any
side effect; `send_to_lab(program == persisted)` dispatches; pre-boundary behaviour is
byte-identical to today (the implicit-switch test still passes).

**Risk / rollback** — a manager whose program column is stale is blocked until the doctor
switches. That IS the design. Revert restores the backdoor.

---

### T6 — the lab-side belt: fills, not status; and the mirror must reach an ARRIVED send `[P]`

**Files**
- `apps/lab/services/send_service.py` (edit — `rebuild_send_program`)
- `apps/potential/services/mirror.py` (edit — one SQL line + the docstring)
- `tests/apps/lab/services/test_send_service.py` (edit — rewrite 2, add 2)
- `tests/apps/potential/services/test_mirror.py` (edit — 1 source-grep test, 1 comment fix)

**Interfaces**
```python
# apps/lab/services/send_service.py
_REBUILDABLE = (LabSendStatus.ANNOUNCED, LabSendStatus.ARRIVED)

    async def rebuild_send_program(self, send_id: int, program: LabProgram) -> None:
        """primary-and-transition §4.4 (was fix-3 §4.14): her program changed and
        the send follows instead of being re-dispatched.

        The manager-side wall is the first belt (the switch is refused from her
        first ACCEPTED analysis); this is the lab-side one — a panel with ANY
        filled slot is never re-cut under the operator's hands. The check and the
        re-cut run inside ONE `apply_to_snapshot` transaction, so a fill landing
        mid-rebuild cannot be clobbered.
        """
        send = await self._repo.get(send_id)
        if send is None:
            logger.debug("lab_rebuild_program_gone", send_id=send_id)
            return
        if send.status not in _REBUILDABLE:
            logger.info(
                "lab_rebuild_program_refused",
                send_id=send_id,
                status=send.status,
                reason="status",
            )
            return
        if send.program is program:
            logger.debug("lab_rebuild_program_noop", send_id=send_id)
            return
        cfg = self._registry.get(send.lab_id)
        if cfg is None:
            logger.warning("lab_rebuild_program_lab_missing", send_id=send_id)
            return
        logger.info(
            "lab_rebuild_program_started",
            send_id=send_id,
            was=send.program,
            program=program,
        )
        refused: list[str] = []

        def mutate(snap: LabSnapshot) -> tuple[LabSnapshot, list[LabEventRow]]:
            if any(slot.filled for slot in snap.slots):
                refused.append("filled_slots")
                return snap, []
            return merge_snapshot_for_program(snap, program), []

        await self._repo.apply_to_snapshot(send_id, mutate)
        if refused:
            # LOUD (grill G2): the program column and the panel have diverged —
            # a switch raced a concurrent accept. ERROR pages the topic.
            logger.error(
                "lab_rebuild_program_refused",
                send_id=send_id,
                status=send.status,
                reason="filled_slots",
                was=send.program,
                program=program,
            )
            return
        await self._repo.set_program(send_id, program)
        fresh = await self._repo.get(send_id)
        if fresh is None:
            logger.warning("lab_rebuild_program_gone", send_id=send_id)
            return
        await self._edit_board_card(cfg.group_id, fresh)
        await self._rename_topic(fresh, cfg, icon=PROGRAM_TOPIC_ICON.get(program))
        logger.info("lab_rebuild_program_completed", send_id=send_id, program=program)
```
```python
# apps/potential/services/mirror.py — _rebuild_program's query (:182-189)
            SELECT s.id AS send_id, c.program_type
            FROM call_bot.lab_sends s
            JOIN call_bot.contacts c ON c.id = s.contact_id
            WHERE s.contact_id = $1 AND s.status IN ('announced', 'arrived')
            ORDER BY s.id DESC LIMIT 1
```
(the docstring's "a send she has not come to yet" becomes "a send whose panel is still empty";
`_repaint_identity` at :224 already uses this status set.)

**TDD steps**
1. Lab side:
   - **rewrite** `test_rebuild_send_program_never_touches_a_send_she_came_to` →
     `test_rebuild_send_program_refuses_a_panel_that_already_holds_a_fill`: status `arrived`,
     `repo.apply_to_snapshot.side_effect = lambda sid, mutate: mutate(_snapshot_with_one_fill())[0]`
     → `repo.set_program.assert_not_awaited()` and `capture_logs` holds a
     `lab_rebuild_program_refused` entry with `log_level == "error"` and
     `reason == "filled_slots"`.
   - **add** `test_rebuild_send_program_recuts_an_arrived_send_with_an_empty_panel`: status
     `arrived`, the mutate runs against `build_initial_snapshot(DONOR, …)` → `set_program`
     awaited once with `LabProgram.SURROGATE`, the snapshot returned by `mutate` carries the
     SURROGATE panel ids, the board card is edited and the topic icon flips.
   - **add** `test_rebuild_send_program_still_refuses_a_cancelled_send`: status `cancelled` →
     `apply_to_snapshot.assert_not_awaited()`, `set_program.assert_not_awaited()`, one INFO
     `lab_rebuild_program_refused` with `reason="status"`.
   - **rewrite** `test_rebuild_send_program_recuts_the_panel_card_and_topic` (ANNOUNCED) to the
     `apply_to_snapshot` shape (it currently asserts on `set_snapshot`).
2. Potential side, in `tests/apps/potential/services/test_mirror.py`:
```python
def test_the_rebuild_query_covers_announced_and_arrived_sends() -> None:
    # primary-and-transition §4.4 / C1: the belt now allows an ARRIVED send whose
    # panel is still empty — if this query stayed 'announced'-only the widened
    # belt would be unreachable. Source-grep (testing.md §27), not SQL execution.
    src = Path("apps/potential/services/mirror.py").read_text(encoding="utf-8")
    assert "s.status IN ('announced', 'arrived')" in src
```
   and fix the stale comment in `test_a_program_switch_without_an_announced_send_is_quiet`
   («the tool refuses the switch after arrival» → «the tool refuses the switch after the first
   accepted analysis; a finished send is nobody's to re-cut»).
3. Run: `pytest tests/apps/lab/services/test_send_service.py tests/apps/potential/services/test_mirror.py -q`
   → **expect FAIL** (today ARRIVED is refused outright — proven green at Plan — and the SQL
   grep finds nothing).
4. Implement both edits.
5. Run the same command → **expect PASS**, then `pytest tests/apps/lab/ -q`.
6. `/lint`; commit:
   `git add apps/lab/services/send_service.py apps/potential/services/mirror.py tests/apps/lab/services/test_send_service.py tests/apps/potential/services/test_mirror.py && git commit -m "feat(primary-and-transition): T6 the lab belt guards fills, not arrival"`

**Definition of Done** — an ARRIVED send with an empty panel re-cuts (panel, board card, topic
icon); the same send with one filled slot refuses and pages ERROR with `reason="filled_slots"`;
a CANCELLED send never reaches the snapshot at all; the mirror's query names both statuses.

**Risk / rollback** — the ERROR arm can page the error topic on a genuine race; that is the
design's deliberate loudness (G2). Revert restores the status-only belt.

---

### T7 — the entry guard: a standing surrogate refusal blocks the surrogate family

**Files**
- `apps/potential/services/track_state/effective_program.py` (edit — the surrogate twin + the
  shared per-event predicate)
- `apps/potential/services/program_age_block.py` (edit — `donor_switch_after_reject` calls the
  shared predicate)
- `apps/potential/mcp_producer_tools.py` (edit — one branch in `_program_gate`)
- `apps/potential/mcp_producer_messages.py` (edit — `SURROGATE_REJECTED_FINAL`)
- the effective-program test file (**LOCATE**:
  `ls tests/apps/potential/services/track_state/ | grep -i effective`; create it if absent)
- `tests/apps/potential/test_mcp_producer_tools.py`,
  `tests/apps/potential/test_mcp_producer_ask_doctor.py` (edits — the gate matrix)

**Interfaces**
```python
# apps/potential/services/track_state/effective_program.py
_REJECTED = "rejected"


def latest_surrogate_verdict(events: Iterable[CandidateEvent]) -> str | None:
    """The LATEST 🥼 ruling on the surrogate program — the conveyor verdict's
    `kind` or the legacy `ANALYSIS_RESULT.verdict`, latest wins. The mirror of
    `latest_donor_verdict`."""


def is_surrogate_rejected(events: Iterable[CandidateEvent]) -> bool:
    """True when her LATEST 🥼 ruling is a rejection — the standing block the
    entry gate reads (primary-and-transition §4.5). Contact-lifetime: it does NOT
    reset with a new cycle; only a newer doctor ruling lifts it."""
    return latest_surrogate_verdict(events) == _REJECTED


def is_surrogate_reject_event(ev: CandidateEvent) -> bool:
    """Is THIS single event a surrogate rejection? The one home of the rule
    (conveyor kind + legacy verdict); `program_age_block.donor_switch_after_reject`
    reads it for its ORDERING question, this module for the STANDING one."""
```
```python
# apps/potential/mcp_producer_tools.py — inside _program_gate, after the two
# pre-entry checks and BEFORE the _DONOR_PROGRAMS branch
    if program in _SURROGATE_PROGRAMS and is_surrogate_rejected(events):  # type: ignore[arg-type]
        # §4.5: a program the doctor has already closed is never formally
        # re-asked (the f9 pre-entry precedent). Free correspondence is NEVER
        # gated — `deliver_to_doctor` carries her wish, and the doctor lifts it
        # from his own surface with a newer verdict (latest-wins).
        return ProducerMsg.SURROGATE_REJECTED_FINAL

# apps/potential/mcp_producer_messages.py — beside DONOR_REJECTED_FINAL
    SURROGATE_REJECTED_FINAL = (
        "the 1st doctor rejected her for the surrogate program (medically "
        "final) — a new ruling from him is the only way back"
    )
```

**TDD steps**
1. Fold tests (mirror the shipped donor cases):
   - legacy `ANALYSIS_RESULT{verdict: rejected}` → `is_surrogate_rejected is True`;
   - conveyor `DOCTOR_VERDICT{duty: surrogate_verdict, kind: rejected}` → True;
   - a LATER `DOCTOR_VERDICT{duty: surrogate_verdict, kind: approved}` → False (latest wins —
     the lift path);
   - `DOCTOR_VERDICT{duty: donor_verdict, kind: rejected}` → False (wrong duty);
   - no verdicts → False.
2. Gate-matrix tests (parametrized where it reads cleanly):
   - `send_to_lab(program="surrogate")` and `("surrogate_donor")` with a rejecting event →
     refused, `create_send` not awaited;
   - `send_to_lab(program="donor")` with the SAME event → dispatches (the donor-try path is
     untouched);
   - `set_switch_program(program="surrogate")` with the event → refused;
   - `ask_doctor(program="surrogate")` with the event → refused (in
     `test_mcp_producer_ask_doctor.py`, which already has the harness);
   - the lift: `[reject, later approve]` → `send_to_lab(program="surrogate")` dispatches;
   - the donor cross-verdict drift-lock (design change 5 — "verified, not new code"):
     `DOCTOR_VERDICT{duty: donor_verdict, kind: rejected}` pronounced off a PARTIAL panel →
     `send_to_lab(program="donor")` refused with `DONOR_REJECTED_FINAL`;
   - regression rows kept green: donor age over limit, donor age unverifiable, both pre-entry
     denials.
3. Run: `pytest tests/apps/potential/ -q` → **expect FAIL** (`is_surrogate_rejected` does not
   exist — proven at Plan).
4. Implement: the fold twin + the shared predicate; refactor
   `program_age_block.donor_switch_after_reject`'s reject arm to
   `if is_surrogate_reject_event(ev): latest_reject_id = ev.id`; add the `_program_gate`
   branch + the message.
5. Run `pytest tests/apps/potential/ -q` → **expect PASS**. Then run
   `tests/apps/potential/services/test_conduit_gates.py` explicitly — it is the proof the
   `donor_switch_after_reject` refactor changed no behaviour.
6. Full suite here (this task has the widest blast radius): `pytest tests/` → green. If a
   scenario/E2E fixture that dispatches a surrogate send now refuses because its history holds
   a rejecting verdict, that is a TRUE positive: fix the FIXTURE (drop the verdict or switch
   the program), never the gate.
7. `/lint`; commit:
   `git add apps/potential/ tests/apps/potential/ && git commit -m "feat(primary-and-transition): T7 a doctor's standing refusal closes the door in code"`

**Definition of Done** — after a d1 rejection, `send_to_lab` / `set_switch_program` /
`ask_doctor` refuse for `surrogate` and `surrogate_donor` and pass for `donor`; a newer
approving verdict re-opens all three; `donor_switch_after_reject` behaves exactly as before
(`test_conduit_gates.py` green) and the "what is a surrogate rejection" literal set lives in
ONE module.

**Risk / rollback** — a shared gate: the widest blast radius of the phase. Step 6's full-suite
run is the belt. Revert restores the previous gate.

---

### T8 — the brain sees the boundary in its STATE

**Files**
- `apps/potential/services/advisor_context.py` (edit — one part in `_render_current_state`)
- `tests/apps/potential/services/test_advisor_context.py` (edit — 2 tests)

**Interfaces**
```python
# apps/potential/services/advisor_context.py — in _render_current_state, right
# after the `program:` part
    if compute_primaries(card.events).started:
        # primary-and-transition §4.9(b): the brain must be able to refuse the
        # switch in WORDS before it ever calls the tool (the f9 pre-entry
        # precedent — a code gate the brain cannot see is a gate it walks into).
        parts.append(
            "program authority: her doctor — the first analysis of this cycle "
            "is accepted; never call set_switch_program, relay her wish"
        )
```

**TDD steps**
1. Failing tests:
   - `test_the_state_names_the_doctor_as_program_authority_after_the_first_accept` — a card
     whose events hold one `analysis_accepted` → the built context contains
     `"program authority: her doctor"`.
   - `test_before_the_boundary_the_state_says_nothing_about_authority` — no accept → the
     substring is absent.
2. Run: `pytest tests/apps/potential/services/test_advisor_context.py -q` → **expect FAIL**.
3. Implement.
4. Run → **expect PASS**.
5. `/lint`; commit:
   `git add apps/potential/services/advisor_context.py tests/apps/potential/services/test_advisor_context.py && git commit -m "feat(primary-and-transition): T8 the brain reads whose decision the program is"`

**Definition of Done** — the MANAGER-scope STATE carries the authority line exactly when
`compute_primaries(...).started`; the DOCTOR/LAB scopes are untouched (they never call
`_render_current_state`).

**Risk / rollback** — one extra STATE line costs a few tokens per turn; revert is free.

---

### T9 — the top-up send: carry the previous round's snapshot forward

**Files**
- `libs/lab_link/__init__.py` (edit — one keyword-only param with a default)
- `apps/lab/adapters/lab_link.py` (edit — pass it through)
- `apps/lab/services/send_service.py` (edit — the carry branch in `create_send`)
- `apps/potential/mcp_producer_tools.py` (edit — the caller + the payload key)
- `tests/apps/lab/services/test_send_service.py`,
  `tests/apps/lab/adapters/test_lab_link_adapter.py`,
  `tests/apps/potential/test_mcp_producer_tools.py` (edits)

**Interfaces**
```python
# libs/lab_link/__init__.py — LabDispatcher.create_send gains, LAST:
        # primary-and-transition §4.6: a post-primaries top-up starts from the
        # previous round's final snapshot, re-cut for the new program — the lab
        # collects only what is missing, in ANY lab. None = today's empty panel.
        carry_from_send_id: int | None = None,

# apps/lab/services/send_service.py — create_send, replacing the snapshot seed
            if carry_from_send_id is None:
                snapshot = build_initial_snapshot(program, passport_name)
            else:
                previous = await self._repo.read_snapshot(carry_from_send_id)
                snapshot = merge_snapshot_for_program(previous, program).model_copy(
                    update={
                        "passport_name": passport_name,
                        "trail": [],
                        "collected": False,
                        "collected_by": None,
                        "collected_at": None,
                        "collected_reported": False,
                        "header_message_id": None,
                        "board_expanded": False,
                    }
                )
```
and, right after `send_id = await self._repo.create_send(...)`:
```python
            if carry_from_send_id is not None:
                logger.info(
                    "lab_send_carried_forward",
                    send_id=send_id,
                    carry_from_send_id=carry_from_send_id,
                    program=program,
                    filled=sum(1 for s in snapshot.slots if s.filled),
                    total=len(snapshot.slots),
                )
```
```python
# apps/potential/mcp_producer_tools.py — _run_send_to_lab, at the create_send call
            send_id = await dispatcher.create_send(
                ...,
                appointment_date=appointment,
                # §4.6: the cycle logic stays potential-side (the events live
                # here); the lab side stays cycle-blind.
                carry_from_send_id=primaries.last_accepted_send_id,
            )
```
and in the `SENT_TO_LAB` payload (additive, `database.md` §20):
```python
                    **(
                        {"carry_from_send_id": primaries.last_accepted_send_id}
                        if primaries.started
                        else {}
                    ),
```

**Why the reset block:** the carried snapshot must not inherit the previous round's collected
flags, header message id, board expand state or file trail — those belong to the round that
produced them. The SLOTS (with their `form_date`, `lab_source`, `file_id`, parameters) are
exactly what carries.

**TDD steps**
1. Lab-side tests (`tests/apps/lab/services/test_send_service.py`):
   - `test_a_carried_send_starts_from_the_previous_panel` — previous snapshot = a SURROGATE
     panel with ALL 35 slots filled; `create_send(program=SURROGATE_DONOR,
     carry_from_send_id=5)` → the snapshot handed to `set_snapshot` has **37** slots, **34**
     filled, and the empty ones are exactly `{"amh", "infection_smears", "us_pelvis_afc"}`.
   - `test_a_carried_send_drops_the_previous_rounds_collected_marks` — previous snapshot has
     `collected=True`, `collected_reported=True`, `header_message_id=99`, a non-empty `trail`
     → the new snapshot has `collected is False`, `collected_reported is False`,
     `header_message_id is None`, `trail == []`.
   - `test_a_send_without_a_carry_is_born_empty` — `carry_from_send_id=None` → 35 empty slots
     and `read_snapshot` is never awaited (today's path, byte-identical).
2. Adapter test (`tests/apps/lab/adapters/test_lab_link_adapter.py`): the port param reaches
   `SendService.create_send` unchanged.
3. Producer tests (`tests/apps/potential/test_mcp_producer_tools.py`):
   - `test_a_post_boundary_send_carries_the_last_accepted_round` — card CLOSED_SUCCESS, events
     `[accept(send_id=5)]`, `program_type="surrogate_donor"`, args
     `program="surrogate_donor"` → `create_send` awaited with `carry_from_send_id=5` and the
     `SENT_TO_LAB` payload carries `carry_from_send_id: 5`.
   - `test_a_first_round_carries_nothing` — no accepts → `carry_from_send_id is None` and the
     payload has NO `carry_from_send_id` key (additive-only discipline).
4. Run each file → **expect FAIL** (`create_send() got an unexpected keyword argument`).
5. Implement port → adapter → service → caller, in that order.
6. Run `pytest tests/apps/lab/ tests/apps/potential/ -q` → **expect PASS**.
7. `/lint`; commit:
   `git add libs/lab_link/__init__.py apps/lab/ apps/potential/mcp_producer_tools.py tests/ && git commit -m "feat(primary-and-transition): T9 a top-up round arrives pre-ticked with what she already gave"`

**Definition of Done** — a girl who finished the 35-item surrogate panel and transitions to
surrogate_donor gets a 37-slot checklist with 34 ticked and exactly `amh`,
`infection_smears`, `us_pelvis_afc` left to collect; a first round is unchanged; the carried
snapshot carries no collected/header/trail residue.

**Risk / rollback** — a missed reset field would make the lab re-report a collected round.
Test 1b is the belt. Revert restores empty-panel top-ups.

---

### T10 — stamp the ordering context on the send

**Files**
- `apps/potential/services/duty_routing.py` (**NEW**)
- `apps/potential/services/track_state/verdict_plan.py` (edit — publish `DUTY_TO_DOCTOR`)
- `apps/potential/services/track_state/effective_program.py` (edit — `ProgramSwitch` +
  `latest_doctor_program_switch`)
- `apps/potential/mcp_producer_tools.py` (edit — `_resolve_plan_stamp` + the transition branch
  + the reschedule carry)
- `tests/apps/potential/services/test_duty_routing.py` (**NEW**),
  `tests/apps/potential/test_mcp_producer_tools.py` (edit)

**Interfaces**
```python
"""duty_routing — which doctor OWNS a round (primary-and-transition §4.7).

Three pure answers, one home, so a fourth site can never spell the mapping a
fourth way: by the girl's program (the default conveyor route), by the plan step
a send executes, and by the program pair a doctor-authorized transition crossed.
"""

def duty_for_program(program: str) -> DoctorLinkDuty:
    """The conveyor's default route: a pure donor round is the 2nd doctor's,
    everything else the 1st's."""
    return "donor_verdict" if program == ProgramType.DONOR else "surrogate_verdict"


def duty_for_plan_doctor(doctor: PlanDoctor) -> DoctorLinkDuty:
    """The inverse of `verdict_plan.DUTY_TO_DOCTOR` — DERIVED from that ONE map,
    so the two can never drift."""


def duty_for_transition(prev: str | None, new: str) -> DoctorLinkDuty | None:
    """A doctor-authorized transition routes to the side it ADDED: a new donor
    component is the 2nd doctor's round, a new surrogate component the 1st's.
    None when nothing was added (no change, or a pure narrowing)."""
```
Truth table (the test's parametrization):

| prev | new | duty |
|---|---|---|
| `surrogate` | `surrogate_donor` | `donor_verdict` |
| `surrogate` | `donor` | `donor_verdict` |
| `donor` | `surrogate_donor` | `surrogate_verdict` |
| `donor` | `surrogate` | `surrogate_verdict` |
| `surrogate_donor` | `surrogate` | `None` (narrowing) |
| `surrogate_donor` | `donor` | `None` (narrowing) |
| `surrogate` | `surrogate` | `None` |
| `None` | `surrogate` | `None` (a first SET is not a transition) |

Implementation: components = `{"surrogate": {"s"}, "donor": {"d"}, "surrogate_donor": {"s","d"}}`;
`added = components(new) - components(prev)`; `"d" in added` → `donor_verdict`;
`"s" in added` → `surrogate_verdict`; else None. (No input adds both, so the order is
decidable; an unknown program string yields an empty set → None.)

```python
# apps/potential/mcp_producer_tools.py — _resolve_plan_stamp's return
    return {
        "verdict_event_id": target.verdict_event_id,
        "plan_step": target.order,
        "ordered_duty": duty_for_plan_doctor(target.doctor),
    }

# _run_send_to_lab — the transition branch, built next to the payload
        stamp = _resolve_plan_stamp(
            args, card.events, contact_id=contact_id, telegram_id=ctx.telegram_id
        )
        if "ordered_duty" not in stamp and primaries.started:
            switch = latest_doctor_program_switch(card.events)
            duty = (
                duty_for_transition(switch.prev_program, switch.program)
                if switch is not None
                else None
            )
            if duty is not None:
                stamp = {**stamp, "ordered_duty": duty}
```
```python
# apps/potential/services/track_state/effective_program.py
@dataclass(frozen=True, slots=True)
class ProgramSwitch:
    """A PROGRAM_SWITCHED the DOCTOR decided — the pair a transition crossed."""

    prev_program: str | None
    program: str


def latest_doctor_program_switch(
    events: Iterable[CandidateEvent],
) -> ProgramSwitch | None:
    """The newest doctor-decided program switch, or None. A payload without
    `program` is skipped with a WARNING (tolerant-payload discipline)."""
```
```python
# _run_reschedule_send — C10: a re-dispatch keeps BOTH the round's ordering
# context and its doctor-plan mark. The payload rebuild copies only program /
# lab / passport / is_retake / supersedes_send_id, so both were lost.
        for key in ("ordered_duty", "verdict_event_id", "plan_step"):
            if (carried := prev.get(key)) is not None:
                payload[key] = carried
```

**TDD steps**
1. `tests/apps/potential/services/test_duty_routing.py`: the 8-row table parametrized, plus
   `duty_for_program` for all three programs and `duty_for_plan_doctor` both ways.
2. Producer tests:
   - `test_a_plan_step_send_is_stamped_with_the_ordering_doctors_duty` — a card whose events
     hold `DOCTOR_VERDICT{duty: donor_verdict, kind: cure_first, plan: [an analyses step]}`,
     args `plan_step=1` → the `SENT_TO_LAB` payload carries `ordered_duty == "donor_verdict"`
     beside `verdict_event_id` + `plan_step`.
   - `test_a_transition_send_is_stamped_with_the_added_sides_duty` — events
     `[accept(send_id=5), program_switched{decided_by: doctor, prev_program: surrogate,
     program: surrogate_donor}]`, `program_type="surrogate_donor"`, args
     `program="surrogate_donor"` → payload carries `ordered_duty == "donor_verdict"`.
   - `test_a_plain_primaries_send_carries_no_ordered_duty` — no plan step, no accept → the key
     is absent.
   - `test_a_manager_decided_switch_never_stamps_a_duty` — the same events but
     `decided_by: "manager"` → the key is absent (only the doctor orders a transition).
   - `test_a_rescheduled_top_up_keeps_its_ordering_duty` — the previous `SENT_TO_LAB` payload
     holds `ordered_duty: "donor_verdict"` → the new one does too, VERBATIM (the copy never
     re-derives the duty, so the ordering doctor stays the ordering doctor).
   - `test_a_rescheduled_send_keeps_its_doctor_plan_mark` (owner 2026-08-01: «это чиним
     обязательно») — the previous payload holds `verdict_event_id: 5, plan_step: 1` → the new
     one carries both, so the doctor's step stops rendering "not started" after a reschedule.
     A previous payload WITHOUT the mark still yields a payload without it (no key invented).
3. Run → **expect FAIL** (`ModuleNotFoundError: apps.potential.services.duty_routing`, proven
   at Plan).
4. Implement: rename `_DUTY_TO_DOCTOR` → `DUTY_TO_DOCTOR` in `verdict_plan.py` (single file,
   two internal uses); write `duty_routing.py`; add `ProgramSwitch` +
   `latest_doctor_program_switch`; wire the three call sites.
5. Run `pytest tests/apps/potential/ -q` → **expect PASS**.
6. `/lint`; commit:
   `git add apps/potential/ tests/apps/potential/ && git commit -m "feat(primary-and-transition): T10 a send remembers which doctor ordered it"`

**Definition of Done** — the four stamp cases produce exactly the duties in the table; a
reschedule preserves BOTH the ordering duty and the doctor-plan mark, verbatim (the ordering
doctor of a moved visit is still the doctor who ordered it, and his plan step still reads
"started"); `grep -rn '"donor_verdict" if' apps/potential/` shows the mapping in ONE module.

**Risk / rollback** — payload keys are additive; an absent stamp falls back to today's routing.

---

### T11 — the collected top-up reaches the ORDERING doctor

**Files**
- `apps/potential/services/doctor_dispatch.py` (edit — routing, round_kind, supplement)
- the dispatch test file (**LOCATE**: `grep -rln "dispatch_one" tests/apps/potential/`)
  (edit — 6 tests)

**Interfaces**
```python
class _SendContext(NamedTuple):
    """What the SENT_TO_LAB payload says about the round being dispatched."""

    is_retake: bool
    ordered_duty: DoctorLinkDuty | None


    async def _send_context(self, contact_id: int, send_id: int) -> _SendContext:
        """One read of the send's dispatch payload — the retake flag (ф6 T9) and
        the primary-and-transition §4.7 ordering stamp. An unknown duty string is
        dropped with a WARNING (never routed blind)."""
        row = await self._pool.fetchrow(
            "SELECT (payload->>'is_retake')::bool AS is_retake, "
            "payload->>'ordered_duty' AS ordered_duty "
            "FROM call_bot.candidate_events "
            "WHERE contact_id=$1 AND event_type='sent_to_lab' "
            "AND payload->>'send_id'=$2 ORDER BY id DESC LIMIT 1",
            contact_id,
            str(send_id),
        )

    async def _duty_seen_before(self, contact_id: int, duty: str) -> bool:
        """Has she ever been dispatched to this duty? (`_already_sent` for THIS
        send has already answered False, so any hit is a PRIOR round.)"""

_OTHER_DUTY: dict[DoctorLinkDuty, DoctorLinkDuty] = {
    "surrogate_verdict": "donor_verdict",
    "donor_verdict": "surrogate_verdict",
}
```
`_dispatch_one_locked` changes:
```python
            ctxt = await self._send_context(contact_id, send_id)
            duty = ctxt.ordered_duty or duty_for_program(program)
            if await self._already_sent(contact_id, send_id, duty):
                ...  # unchanged
            # C6: "secondary" is about the RECEIVING doctor — a transition top-up
            # is his FIRST look at her, exactly like the d1→d2 forward
            # (`_forward_locked` passes "primary" for the same reason).
            round_kind: RoundKindLiteral = (
                "secondary"
                if ctxt.is_retake and await self._duty_seen_before(contact_id, duty)
                else "primary"
            )
            supplement = None
            if ctxt.ordered_duty is not None:
                prior = await self._latest_verdict_payload(
                    contact_id, _OTHER_DUTY[ctxt.ordered_duty]
                )
                supplement = (
                    await self._build_supplement(prior) if prior is not None else None
                )
            result = await self._dispatcher.dispatch_case(
                ...,
                duty=ctxt.ordered_duty,   # None = route by program (today)
                supplement=supplement,
                round_kind=round_kind,
            )
```
plus `_latest_d1_verdict_payload` → `_latest_verdict_payload(contact_id, duty)` (d1 call sites
pass `"surrogate_verdict"`), and `_build_supplement`'s header derived from the payload's own
duty (C4):
```python
        duty = str(verdict_payload.get("duty", "surrogate_verdict"))
        which = "2-го" if duty == "donor_verdict" else "1-го"
        lines = [
            f"<b>🥼 Заключение {which} врача ({_html.escape(name)}):</b>",
            ...
        ]
```

**TDD steps**
1. Locate the dispatch tests, then add:
   - `test_an_ordered_round_goes_to_the_ordering_doctor` — the send's `SENT_TO_LAB` payload
     carries `ordered_duty: "donor_verdict"` while her program is `surrogate` →
     `dispatch_case` called with `duty="donor_verdict"`, and the `SENT_TO_DOCTOR` row carries
     that duty.
   - `test_a_plain_round_still_routes_by_program` — no stamp, program `surrogate` →
     `dispatch_case` called with `duty=None` (today's behaviour, byte-identical).
   - `test_an_ordered_round_is_primary_for_the_receiving_doctor` — stamped, `is_retake=True`,
     no prior `sent_to_doctor` for that duty → `round_kind == "primary"`.
   - `test_a_same_doctor_retake_stays_secondary` — no stamp, `is_retake=True`, a prior
     `sent_to_doctor{duty: surrogate_verdict}` on file → `round_kind == "secondary"`.
   - `test_the_receiving_doctor_gets_the_other_doctors_conclusion` — stamped `donor_verdict`
     with a `DOCTOR_VERDICT{duty: surrogate_verdict, motivation: "…"}` on file → `supplement`
     contains «Заключение 1-го врача» + the motivation; the mirror case (stamped
     `surrogate_verdict` + a donor verdict on file) says «2-го врача».
   - `test_a_donor_side_top_up_does_not_double_post_through_the_forward_sweep` — after the
     stamped dispatch writes `sent_to_doctor{duty: donor_verdict}`, `_FORWARD_PENDING_SQL`
     returns no row for her.
2. Run → **expect FAIL** (`dispatch_case` is called with no `duty` today).
3. Implement.
4. Run `pytest tests/apps/potential/ -q` → **expect PASS**.
5. `/lint`; commit:
   `git add apps/potential/services/doctor_dispatch.py tests/apps/potential/ && git commit -m "feat(primary-and-transition): T11 a top-up round reaches the doctor who ordered it"`

**Definition of Done** — a collected round stamped `donor_verdict` posts into the 2nd doctor's
case with `round_kind="primary"` and the 1st doctor's conclusion attached; an unstamped round
routes and renders exactly as today; the forward sweep does not re-post her.

**Risk / rollback** — mis-routing sends a girl to the wrong doctor. The six tests plus the
unchanged duty-scoped `_already_sent` are the belt. Revert restores program-only routing.

---

### T12 — the one-boundary drift-lock + the decision-reversal sweep

**Files**
- `tests/apps/potential/drift_locks/test_one_boundary.py` (**NEW**)
- whatever the sweep finds (comments/docstrings only)

**Interfaces** — a source-grep drift-lock (testing.md §27), NOT introspection:
```python
"""Drift-lock: ONE boundary definition (primary-and-transition §4.2 / grill G7).

The cycle's program-authority boundary is `compute_primaries`. A second
accepted-analysis counter — in a gate, a render or the coming lab-topic-dialog
block E — would drift from it within one phase, which is exactly the failure
this lock exists to prevent.
"""

_GATE_SITES = (
    "apps/potential/mcp_producer_tools.py",
    "apps/potential/services/advisor_context.py",
)


def test_every_gate_reads_the_named_fold() -> None:
    for rel in _GATE_SITES:
        src = Path(rel).read_text(encoding="utf-8")
        assert "compute_primaries" in src, rel


def test_only_the_fold_reads_the_boundary_event() -> None:
    # ANALYSIS_ACCEPTED is written by the sink and read by compute_primaries —
    # nobody else may fold it into a private counter.
    offenders = [
        str(p)
        for p in iter_repo_files(suffix=".py", under="apps")
        if "ANALYSIS_ACCEPTED" in p.read_text(encoding="utf-8")
        and p.name not in ("enums.py", "primaries.py", "lab_sink.py")
    ]
    assert offenders == [], (
        "a second reader of the boundary event — read compute_primaries "
        "instead: " + ", ".join(offenders)
    )
```

**TDD steps**
1. Write the lock; run it → it must PASS immediately (T1-T11 already satisfy it). Prove it is
   NOT vacuous: temporarily add `ANALYSIS_ACCEPTED` to a third module, re-run (expect RED),
   remove it. Record the mutation proof in the commit message.
2. Run the decision-reversal sweep and fix every stale MEANING:
   `grep -rn "switch_after_came\|already came\|after she came\|§4.14" apps/ libs/ tests/ docs/ ai/`
   Known sites (from the Plan sweep):
   - `libs/lab_link/__init__.py:96-99` — "After she came the switch is refused on the manager
     side" → "from her first accepted analysis…".
   - `apps/lab/adapters/lab_link.py:65` — the adapter docstring's §4.14 reference.
   - `apps/lab/services/send_service.py::rebuild_send_program` — rewritten in T6; verify.
   - `apps/potential/services/mirror.py::_rebuild_program` — "a send she has not come to yet".
   - `tests/apps/potential/test_mcp_producer_tools.py:136` — the `_card` factory comment.
   - `tests/apps/potential/services/test_mirror.py` — fixed in T6; confirm.
   - `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md:130-135` — T13 owns it.
   - `docs/system/**` — T14 owns them.
   LEAVE untouched: `fix-2a §4.14` / other phases' §4.14 numbering
   (`test_card_parse_mode_boundary.py`, `test_header.py`, `test_f6_readers_checklist.py`,
   `test_question_state.py`, the `lab-access-mcp` backlog row). Judge by MEANING, not string.
3. `pytest tests/ -q` → green.
4. Commit:
   `git add tests/apps/potential/drift_locks/test_one_boundary.py apps/ libs/ tests/ && git commit -m "test(primary-and-transition): T12 one boundary, locked — and the came-gate wording retired"`

**Definition of Done** — the lock is green and proven non-vacuous; `grep -rn
"switch_after_came" .` returns nothing outside `git log`; no source or test comment still tells
a future reader that ARRIVAL closes the switch.

**Risk / rollback** — none (tests + comments).

---

### T13 — brain rule deltas (principles only) `[P]`

**Files**
- `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (edit)
- `ai/surfaces/doctor-operator/.claude/rules/1-observer.md` (edit)

**What changes — producer brain** (replace the "After she has come to the lab the switch is
closed…" paragraph at :130-135 and extend the switch section above it):
- **Vocabulary:** the cycle's first panel is «первичные» — speak the manager's words, never a
  system enum.
- **The boundary:** the program stays hers to change until the FIRST analysis of the round is
  accepted. From that moment the decision is the doctor's: never call `set_switch_program`,
  never re-try after a refusal; relay her wish — a formal `ask_doctor` where the program is
  still askable, free `deliver_to_doctor` otherwise — and tell the manager plainly whose
  decision it now is.
- **Between arrival and the first accepted analysis the switch is OPEN again** (the «пришла, но
  сдача сорвалась» case) — this REVERSES the old after-came rule; delete it, do not soften it.
- **Entry refusals:** a `refused: …` answer is a FACT to relay in your own words; never a
  canned phrase, never a retry to push past a wall.
- **Top-up dispatch:** after the doctor's authorization the checklist arrives pre-ticked — name
  only what is left to collect, never re-list what she already gave.

**What changes — doctor brain** (the authorization section):
- When you authorize a transition or a combination, pronounce it as a DECISION (the shipped
  program-switch path) and NAME what she must top up: her filled panel is in your delivery, the
  target panel is the new program's checklist. Your ordered items ride your verdict plan.

**Guards this text must survive** (check BEFORE writing, not after):
- `tests/libs/llm/test_brain_prose_duplication.py` — a sentence ≥12 words that is ≥0.90 similar
  to a sentence in ANOTHER surface bundle goes RED. The producer and doctor paragraphs describe
  DIFFERENT actors; keep them structurally different and never copy a sentence between them.
- `tests/libs/docs/test_manager_skills_english_only.py` + the brain English policy.
- `tests/libs/llm/engine/test_brain_corpus_integrity.py` — cite SECTION TITLES, never
  filenames; no fragment may be emptied.
- No line-count cap applies to `ai/**` (`test_skill_size_drift.py` covers only
  `.claude/skills`, `.claude/commands`, `.claude/rules`).

**TDD steps** — brain prose has no unit test; the gate is the corpus suite:
1. Write both edits.
2. Run `pytest tests/libs/llm/ tests/libs/docs/ tests/apps/potential/providers/test_normalizer_brain.py -q`
   → **expect PASS**. If the duplication guard fires, reword (never allowlist).
3. Re-read both paragraphs with fresh eyes against design §4.9: principles only — zero canned
   phrases, zero tool recipes beyond naming the tool.
4. Commit:
   `git add ai/ && git commit -m "feat(primary-and-transition): T13 both brains learn whose decision the program is"`

**Definition of Done** — the producer brain no longer teaches the after-came rule anywhere; it
teaches the accepted-analysis boundary, the relay conduct and the pre-ticked top-up; the doctor
brain names the top-up when he authorizes a transition; the whole brain-corpus suite is green.

**Risk / rollback** — brain wording lands verbatim in production prompts. Revert is one commit;
the polygon (Конвейер-5) is where wording is exercised live.

---

### T14 — knowledge-sync: specs, catalogs, registries (the phase's LAST task)

**Files**
- `docs/system/apps/potential/track-b.md` (§Program type + a new §Primaries section)
- `docs/system/apps/potential/events-catalog.md` (the `analysis_accepted` row + the
  `sent_to_lab` row's new keys + the `program_switched` row's came-gate sentence)
- `docs/system/apps/potential/lab-receive.md` (the milestone in the receive loop)
- `docs/system/libs/lab-link.md` (the port: `analysis_accepted` + `carry_from_send_id`)
- `docs/system/apps/potential/logging-events.md` (`primaries_payload_malformed`)
- `.claude/skills/dry/cards-potential.md` (+ `cards-lab.md` where the carry-forward changes the
  merge's role) and `docs/system/dry-registry.md` (regenerate)

**Steps**
1. **Read the templates in full and run their self-review gate** (`harden-skill`):
   - `.claude/skills/harden-skill/spec-template.md` → drives `track-b.md`, `lab-receive.md`,
     `lab-link.md`, `events-catalog.md`, both `logging-events.md` files.
   - `.claude/skills/harden-skill/brain-template.md` → a SECOND pass over the T13 brain text,
     now that the code is final.
   - `user-template.md` is **not** used: this phase adds no manager-facing screen or button
     (design §7 keeps card renders out of scope).
2. Write the doc deltas:
   - `track-b.md` — a new `## Primaries — the cycle's program authority` section: the boundary
     (first ACCEPTED analysis), what each tool does on either side of it, the doctor's lift
     path, the cycle reset on `ADDED_TO_PIPELINE`, and the named symbol
     `services/track_state/primaries.py::compute_primaries`. Update `## Program type` to point
     at it instead of the came-gate.
   - `events-catalog.md` — a row: `analysis_accepted` | `send_id`, `panel_item`, `accepted_on`
     | «written by the lab sink on the round's FIRST accepted analysis (idempotent per send);
     folded ONLY by `compute_primaries`». Extend the `sent_to_lab` row with
     `carry_from_send_id?` + `ordered_duty?`. Fix the `program_switched` row's parenthetical
     («REFUSED once she has come to the lab, fix-3 §4.14» → «REFUSED from the round's first
     accepted analysis»).
   - `lab-receive.md` — the milestone joins the seam list and the state table.
   - `lab-link.md` — both port deltas, in the code block and in the prose.
   - `logging-events.md` (potential) — `primaries_payload_malformed`.
3. dry cards: add a card for `apps.potential.services.track_state.primaries` (Use when /
   Extension points / NOT for — «never a second accepted-counter; block E READS this») and one
   for `apps.potential.services.duty_routing`; note in the lab zone that
   `merge_snapshot_for_program` is now ALSO the carry-forward constructor. Stamp each card's
   `**Card scope:** paths … · verified <short-sha>` line, and add each new key to its shard's
   `## Contents` list (drift-locked by `tests/tooling/dry/test_dry_skill.py`).
4. Regenerate the registry (confirm the exact entrypoint in `tooling/dry/README.md` first —
   it is a `uv run python -m tooling.dry.registry...` call).
5. Run `pytest tests/ -q` (the docs-structure and dry drift-locks live in there) → green.
6. Commit:
   `git add docs/ .claude/skills/dry/ && git commit -m "docs(primary-and-transition): T14 sync specs, event catalog, port doc and the dry cards"`

**Definition of Done** — a reader who opens `track-b.md` learns the boundary, the wall and the
top-up without opening code; `events-catalog.md` lists every payload key this phase writes;
`lab-link.md`'s port block matches `libs/lab_link/__init__.py` line for line; the new modules
have dry cards and the registry is regenerated.

**Risk / rollback** — docs only.

---

## 7. Spec-coverage map

| Design requirement | Task(s) |
|---|---|
| §4.1 change 1 — `ANALYSIS_ACCEPTED` vocabulary + port + adapter idempotency + mirror | T1 |
| §4.1 change 1 — producer hook on every accepted file, self-heal, ERROR page | T2 |
| §4.2 change 2 — `compute_primaries` / `PrimariesState`, cycle reset, G3/G9 | T3 |
| §4.3 change 3a — `set_switch_program` primaries-gate replaces the came-gate, ignores `decided_by` | T4 |
| §4.3 change 3b — `send_to_lab` program lock (the Review-[10] backdoor) | T5 |
| §4.4 change 4 — lab belt on fills (ANNOUNCED + ARRIVED), LOUD divergence | T6 |
| §4.4 — the mirror must reach an ARRIVED send (C1) | T6 |
| §4.5 change 5 — `latest_surrogate_verdict` / `is_surrogate_rejected`, `_program_gate` branch, lift path, donor cross-verdict drift-lock | T7 |
| §4.9(b) — the brain can refuse in words before it calls the tool (C15) | T8 |
| §4.6 change 6 — carry-forward snapshot, ANY lab, pre-ticked checklist | T9 |
| §4.7 change 7 — `ordered_duty` stamp (plan step / transition / absent), `duty_for_transition` | T10 |
| §4.7 change 7 — dispatch routing override, package = full set + prior verdict, forward untouched | T11 |
| §4.8 change 8 — PRIMARY vocabulary in code (fold names + additive payload keys) | T3, T9, T10 |
| §4.9 change 9 — brain rule deltas, producer + doctor | T13 |
| §4.10 change 10 — gate matrix, milestone idempotency, one-boundary drift-lock, routing tests, carry-forward tests | T1, T2, T4, T5, T6, T7, T9, T10, T11, T12 |
| §4.10 change 10 — behavioural logging through the shipped choke points | T2 (new names + docs), T4/T5/T7 (`_refuse`) |
| §4.10 change 10 — spec sync (track-b, lab send-lifecycle, brain docs) | T14 |
| Grill G1 (lost first write) | T1 (idempotency), T2 (fire on every accept) |
| Grill G2 (switch races an accept) | T6 (atomic belt + ERROR page) |
| Grill G4 (unliftable block) | T7 (lift test) |
| Grill G6 (top-up hits the doctor who already ruled) | T10, T11 |
| Grill G7 (two boundary definitions) | T12 |

No orphan requirement; no orphan task (every task maps to at least one row).

---

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design decision D1-D4 and every change 1-10 has a task in the
  §7 map; the vocabulary (`primaries`, `ordered_duty`, `carry_from_send_id`,
  `is_surrogate_rejected`) matches the design and the existing code's shapes
  (`is_donor_rejected`, `is_retake`).
- [x] COMPLETENESS: PASS — the coverage map has no orphans; each new branch has a test row
  (gate matrix: 12 rows across T4/T5/T7; fold: 8 rows in T3; routing: 8 in T10 + 6 in T11);
  the Clarify log C1-C16 closes every ambiguity found and leaves nothing open.
- [x] GRANULARITY: PASS — 14 tasks, each independently testable and reviewer-rejectable, each
  with its own commit; the largest (T11) touches one source file plus its test.
- [x] DEPENDENCY: PASS — the §5 graph is topological (T1→T2/T3→walls→arms→locks→docs); the two
  `[P]` tasks (T6, T13) share no file with their siblings; no migration exists, so no
  two-deploy split is owed.
- [x] TESTABILITY: PASS — every task names its test file, its run command and its expected
  output (with the exact failure text where known).
- [x] FRESH-EXECUTOR: PASS — every symbol, file, line number and interface is spelled out; the
  test-harness shapes (`_card`, `_ctx`, `_Mocks`, `_seed_contact`, the `apply_to_snapshot`
  side_effect) are named at their existing locations; the two files the executor must LOCATE
  carry their exact locate command rather than a guessed path.
- [x] SAFETY: PASS — every task carries a risk/rollback line; all changes are single-commit
  revertible; the phase contains no irreversible action (no migration, no data job, no deploy).
- [N/A] RELOCATIONS: N/A — the phase moves and renames no file. The only rename is a private
  module-level constant (`_DUTY_TO_DOCTOR` → `DUTY_TO_DOCTOR`, T10) whose only uses are in its
  own file (`grep -n "_DUTY_TO_DOCTOR" apps/ tests/` → `verdict_plan.py` only).
- [x] OBSERVABILITY: PASS — the milestone write logs `lab_sink_event_written` (shipped) plus
  `lab_analysis_accepted_reported` (new, INFO, `send_id`/`contact_id`/`panel_item`); every
  refusal rides `producer_tool_*_refused` with its reason; the carry-forward logs
  `lab_send_carried_forward` with filled/total; the divergent rebuild pages
  `lab_rebuild_program_refused` at ERROR with `reason`; the fold warns
  `primaries_payload_malformed`. All INFO+, so a run is reconstructable on prod and dev.
- [x] ERROR-SURFACING: PASS — the sink hook's failure is `logger.exception`
  (`lab_accepted_sink_failed` → error topic); the rebuild divergence is `logger.error`; the
  tool refusals reach the manager through the brain's composed sentence (no silent path); no
  new catch swallows without logging; no bilingual fallback is owed (the refusal text is a
  brain signal, and the brain always answers the manager).
- [x] GROUND-TRUTH: PASS — the External-API ledger is filled N/A with proof (the phase names no
  external dependency); the internal ground-truth table in §3 carries a file:line or a
  runnable-probe result for all 25 load-bearing facts, including the probes actually run at
  Plan (absent symbols; panel sizes and diffs; merge-drops-a-non-asked-slot; the two suites
  that prove today's opposite behaviour).
- [x] CROSS-REFS: PASS — after the final numbering, every `T<N>` reference in §5/§6/§7/§8 was
  re-read against its target (T1-T14 all exist); the §7 map cites only existing task numbers;
  every Clarify id is cited from the task that resolves it (C1/C2→T6, C3→T7, C4/C5/C6→T11,
  C7→§2 Norms, C8→T3+T8, C9→§1 Out of scope, C10→T10, C11→T3, C12/C13→T9, C14→T1, C15→T8,
  C16→T3); every design § and grill G reference points at a real section of the design.
- [x] RED-FIXTURES: PASS — proven by RUNNING at Plan: (a)
  `pytest tests/apps/potential/test_mcp_producer_tools.py -k "came or implicit_switch"` → 4
  passed, i.e. today the switch is ALLOWED before arrival and a send silently persists a
  differing program → T4's and T5's fixtures are red; (b)
  `pytest tests/apps/lab/services/test_send_service.py -k rebuild` → 3 passed, i.e. today an
  ARRIVED send is refused outright → T6's fixture is red; (c) probes proved
  `EventType.ANALYSIS_ACCEPTED`, `track_state.primaries`, `services.duty_routing`,
  `is_surrogate_rejected` and `latest_surrogate_verdict` ABSENT → T1/T3/T7/T10's first runs are
  ImportError/AttributeError red (the new-module exemption, recorded rather than assumed);
  (d) grep proved `mirror.py` selects `status = 'announced'` only → T6's source-grep test is
  red.
- [x] PATH-PIN: PASS — every existing path cited was verified at Plan (`ls`/`grep`/`wc`):
  `apps/potential/{mcp_producer_tools,mcp_producer_messages}.py`,
  `apps/potential/models/{enums,card_data}.py`, `apps/potential/adapters/lab_sink.py`,
  `apps/potential/services/{advisor_context,doctor_dispatch,mirror,program_age_block}.py`,
  `apps/potential/services/track_state/{effective_program,verdict_plan,fresh_cycle,analysis,compute_analyses,compute_doctor_1st,compute_doctor_2nd,doctor_dispatch_fold}.py`,
  `apps/lab/services/{send_service,lab_intake_service}.py`, `apps/lab/models/snapshot.py`,
  `apps/lab/repositories/lab_repo.py`, `apps/lab/adapters/lab_link.py`,
  `libs/{lab_link,doctor_link}/__init__.py`, `tests/apps/potential/test_mcp_producer_tools.py`,
  `tests/apps/potential/adapters/test_lab_sink.py`,
  `tests/apps/potential/services/test_mirror.py`,
  `tests/apps/lab/services/{test_send_service,test_lab_intake_service}.py`,
  `tests/apps/lab/adapters/test_lab_link_adapter.py`, `tests/apps/lab/test_logging_events.py`,
  `docs/system/apps/potential/{track-b,events-catalog,lab-receive,logging-events}.md`,
  `docs/system/apps/lab/logging-events.md`, `docs/system/libs/lab-link.md`,
  `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`,
  `ai/surfaces/doctor-operator/.claude/rules/1-observer.md`. Created-by-task paths are marked
  **NEW**: `apps/potential/services/track_state/primaries.py` (T3),
  `apps/potential/services/duty_routing.py` (T10),
  `tests/apps/potential/services/track_state/test_primaries.py` (T3),
  `tests/apps/potential/services/test_duty_routing.py` (T10),
  `tests/apps/potential/drift_locks/test_one_boundary.py` (T12). Two paths are deliberately
  left for the executor to LOCATE with the exact command given in the task (T7's
  effective-program test file, T11's dispatch test file) rather than guessed here.
- [x] BLAST-GREP: PASS — (a) DI: no provider, container graph or `container.get` changes (the
  new modules are pure functions; both ports gain DEFAULTED keyword params, and grep shows ONE
  implementation of each, so `make_async_container` sites and container test fixtures are
  untouched); (b) hardcoded counts: NO migration is added, so
  `tests/libs/test_migrate_fresh_db.py`'s `applied == N` is untouched; (c) no ban-/scope-list
  gains a member, so no plan-bans-what-it-mandates contradiction is possible; (d) ratchets:
  `test_noqa_counts_do_not_grow` — the phase adds NO `# noqa` (the two long functions it edits
  already carry theirs; T5/T9/T10 add ≤6 lines each to `_run_send_to_lab`, and T11 keeps
  `_dispatch_one_locked` flat by extracting `_send_context`/`_duty_seen_before`),
  `test_no_container_get_in_business_code` — nothing is added, and no handler changes so the
  handlers.md 5-dep cap is untouched; (e) boundary guards, per touched package:
  `tests/apps/lab/test_no_direct_group_io.py` (T6 sends nothing new — it reuses
  `_edit_board_card`/`_rename_topic`, already on `GroupSender`), the lab/doctor port
  import-narrowness locks (T1/T9 add only stdlib-typed members to `libs/lab_link`),
  `tests/apps/potential/drift_locks/*` + `test_drift_locks_s14.py` (no enum is ITERATED by a
  brain contract; the new `EventType` member is additive and `test_f6_readers_checklist.py` is
  phase-scoped), `tests/apps/lab/models/test_snapshot_merge_property.py` (T9 CALLS
  `merge_snapshot_for_program` without changing it — the property test stays a contract),
  `tests/test_rule_guards_drift.py::test_flow_log_events_are_paired_started_completed` (the two
  new event names deliberately avoid the flow suffixes),
  `tests/libs/llm/test_brain_prose_duplication.py` (named in T13 as a PRE-write constraint),
  `tests/apps/lab/test_logging_events.py` + `tests/apps/potential/test_logging_events.py` (T2
  ships its doc rows and the naming test in the same commit).
- [x] REUSE-CATALOG: PASS — the §3 ledger names all 11 `cards-*.md` shards read in full plus
  `docs/system/dry-registry.md`, the symbol-shard grep queries and their (empty) hits, the
  nearest components and why they are extended rather than duplicated, and the five components
  reused verbatim.

---

## Test scope

`pytest tests/` — the one canonical command (`testing.md` §1). Requires the always-on test
Postgres: `docker compose -f deployment/dev/compose.test.yaml up -d` (once, then it stays up).
Per-task runs may narrow to the touched directory for the edit-run loop, but **every "green"
claim in the hand-off runs the full suite**, and T7 and T14 each run it explicitly.
