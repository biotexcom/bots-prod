# conveyor-2-plans-gates (ф6) — implementation plan

> Date: 2026-07-15 · Status: READY FOR EXECUTE.
> Executor: `dev-execute` (fresh session, main context, subagents forbidden).
> Design (the phase spec): `docs/development/plans/2026-07-15-conveyor-2-plans-gates-design.md`.
> Parent design: `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md`
> (§4.1, §4.3, §4.4, §4.5-4, §4.6-9, §4.7, §4.8, §4.11, §4.12, §4.15, §4.16, §4.22-1/1a).
> Shipped substrate (never reopen): `docs/system/apps/doctor/verdict.md` ·
> `docs/system/apps/doctor/core.md` · `docs/system/libs/flows/topic-turns.md`.

**Goal:** make the doctor conduit VISIBLE to the manager — live plan hints on card+list,
computed ДИФ/Вылет gates with owner-approved toasts, the doctor-1 reject donor branch, rounds 2+
with SECONDARY cards, plan-step linkage, the ОЖИДАЕТСЯ line, and the CALENDAR strip that turns
ф1 probe 7 green.

**Architecture:** everything computes from `candidate_events` folds (zero new event types, zero
migrations — additive JSONB payload keys only). New pure fold `verdict_plan` + new pure
`ConduitGates` beside `ProgramAgeBlock`; deterministic forward-to-doctor-2 code hooked on the
verdict sink; the ф5а conductor gains `try_begin_exclusive` for the honest stale-✅.

**Tech stack:** existing only — Python 3.13, aiogram 3.29.1 (Bot API 10.1), asyncpg, redis-py,
structlog, Dishka. No new packages.

## Context briefing — read FIRST (in this order)

1. The design doc (all of it — §4.1–§4.16 are the per-task specs; §5 grill = known traps).
2. Parent §4.3-C/D/E/H (render formats, verbatim RU), §4.4-1/2 (two-doctor merge + rare chain),
   §4.16-A/D (arming + toast texts VERBATIM), §4.1-6..9 (reject branch), §4.8-2..7 (rounds),
   §4.12 (plan-step linkage), §4.22-1/1a (ОЖИДАЕТСЯ + calendar strip).
3. `.claude/rules/`: `handlers.md` + `handlers-potential.md`, `middleware.md` §5,
   `error-handling.md` §3–5, `logging.md`, `templates.md` §11/13, `timezone.md`,
   `dependency-injection.md` §6/§15, `testing.md` (incl. Mock parity).
4. Source anchors (verified 2026-07-15, master `5a9cb10c` + this session):
   `apps/potential/services/track_state/{fold,compute_doctor_1st,compute_doctor_2nd,compute_analyses,effective_program}.py`
   · `apps/potential/services/program_age_block.py` ·
   `apps/potential/features/potential_pipeline/render/{track_b_doctor_1st_line,track_b_doctor_2nd_line,formatting,idle_line,main_card,list_view}.py`
   · `apps/potential/features/potential_pipeline/handlers/card.py` ·
   `apps/potential/features/potential_pipeline/handlers/track_b/{submenu_handler,verdict_treatment_flow,producer_dialog}.py`
   · `apps/potential/services/{doctor_dispatch,advisor_context,analysis_service}.py` ·
   `apps/potential/adapters/doctor_sink.py` · `apps/potential/mcp_producer_tools.py` ·
   `apps/potential/flows/text_input_cli.py` · `apps/doctor/adapters/doctor_link.py` ·
   `apps/doctor/services/{board_service,delivery,verdict_context,dialog_service}.py` ·
   `apps/doctor/features/board/render.py` · `apps/doctor/features/dialog/{handlers,runner}.py` ·
   `apps/doctor/mcp_tools.py` · `apps/doctor/repositories/case_repo.py` ·
   `apps/lab/adapters/collected_set.py` · `apps/lab/features/board/panels.py` ·
   `apps/lab/features/dialog/{handlers,runner}.py` · `libs/flows/{topic_turns,brain_dialog}.py` ·
   `libs/telegram/group_sender.py` · `libs/doctor_link/__init__.py` · `libs/lab_link/__init__.py`.

### Global constraints (exact values)

- **≤16 tasks** (this plan has exactly 16 — the owner's re-slice hatch is NOT triggered).
- **Zero new `candidate_events` event types; zero DB migrations.** Only additive JSONB payload
  keys (`verdict_event_id`, `plan_step`, `duty`-scoped dispatch marks already exist as keys).
  Fresh-DB migration count stays 39 (`tests/libs/test_migrate_fresh_db.py` — untouched).
- **Ordinal file numbers stay frozen** (append-only `file_no`, `next_file_no` — never re-bind).
- **Any new buffer is Redis-backed** — ф6 adds NO new buffer (the synthetic ✅ line rides the
  EXISTING Redis topic queue).
- **Deliveries-map single seam** — every doctor-topic post keeps going through
  `DoctorBoardService.post_to_topic` / `card_ops` (drift-locked
  `tests/apps/doctor/test_topic_post_seam_drift.py`). Do NOT pre-build the ф7 map.
- **Gates read FOLDED states only** (`Doctor1stState`/`Doctor2ndState`) — never raw events
  (§5-G7). The one events-derived input (`program_switched_to_donor_after_reject`) is computed by
  ONE helper and passed in.
- **Brain INSTRUCTION text English-only**; UI strings bilingual `_t(ru, uz)`; owner toast texts
  VERBATIM from parent §4.16-D.
- **No merge to `main`; no deploy** (big-bang). Commits pathspec-only — a parallel session has
  uncommitted `tooling/dry/*` + `docs/development/plans/2026-07-10-dry-4-research-brief.md`
  changes; `git add -A` is FORBIDDEN.
- **Trainee-facing UI response ≤500 ms** — all new render work stays in the existing pure-fold
  render path; the forward runs as supervised fire-and-forget (never blocks the ✅ handler).
- Line length ≤88 cols in every snippet below (ruff).

### Skill audit trail (§2 of dev-plan)

- READ `python-idioms` — guard clauses, EAFP, frozen dataclasses, comprehensions govern every
  snippet below.
- READ `error-handling-patterns` — the forward's retry/escalation + narrow catches + log-or-raise
  discipline (T8); degrade sets for Telegram surface work (T9/T10).
- READ `structured-logging` — every task names its `*_started/*_completed` events; bind
  `flow_run_id` (T8 forward, T13 seatbelt).
- READ `python-testing-strategies` — AAA, factory fixtures, mock-at-boundary; per-task TDD below.
- READ `telegram-features` (+ `references/messages.md`) — `ReplyParameters(message_id,
  allow_sending_without_reply=True)` replaces the deprecated `reply_to_message_id` (T9); pin
  limits; error matrix for degrade sets.
- READ `python-layered-architecture` — new modules placed with their consumers
  (`verdict_plan` in `track_state/`, gates beside `program_age_block`, composers per-app,
  strip in `apps/potential/common/`); ports in `libs/doctor_link` extended, never cross-imports.
- READ `python-design-patterns` — start with functions (all new folds/composers are pure
  functions); Protocol for the new port method; no speculative classes.
- READ `async-python-patterns` — supervised f&f (strong-ref set + done-callback) for the forward
  (T8), mirroring `fire_dispatch`; no bare `create_task`.
- READ `postgres-patterns` — the forward-sweep SQL uses `$1` params, reuses existing indexes
  (`event_type` + per-girl composite; same C6 no-new-index rule as `_PENDING_SQL`).
- READ `redis-patterns` — the synthetic line rides the existing `TopicTurnQueue.push` (RPUSH +
  TTL refresh); no new keys, no KEYS.
- READ `python-performance` — the new fold is one O(n) event walk per row, same shape as the 10
  existing folds; hint rendering is string joins (no O(n²)).
- READ `mock-telegram-server` — MockTelegramBot/ChatState/Tracker assertions for handler tests;
  the `reply_parameters` mock-parity gap is closed in T9.
- READ `test-quality` — the gates matrix (T4) and the plan fold (T1) get parametrized
  matrix/property-style coverage; thin handlers don't.
- SKIP `fastapi-patterns` — proof: no file under `*/api/` or `webapp/` is touched by any task.
- SKIP `docker-patterns` / `docker-networking-images` — proof: no deployment/compose change.
- SKIP `ios-telegram-style` / `telegram-webapp` / `vanilla-js-modern` / `webapp-*` /
  `js-performance` / `mobile-form-ux` — proof: no webapp file touched.
- `tighten-types` / `try-except` — Execute-time audit skills (run on written code, per
  `dev-execute`), not plan inputs.
- `dry` — read in full (SKILL.md + cards-lab.md + cards-libs.md); see catalog check below.

### External-API verification ledger (§3 of dev-plan)

- **aiogram 3.29.1 (api 10.1)** — verified against the INSTALLED package (runnable probe,
  2026-07-15: `import aiogram; aiogram.__version__ == "3.29.1"`, `__api_version__ == "10.1"`):
  - [x] `Bot.send_photo` / `Bot.send_media_group` / `Bot.send_message` all accept
    `reply_parameters` (inspect.signature probe — True/True/True).
  - [x] `ReplyParameters(message_id=…, allow_sending_without_reply=True)` — context7
    (`/aiogram/aiogram`): `reply_to_message_id`/`allow_sending_without_reply` kwargs are
    DEPRECATED fields; `ReplyParameters` is the current API (Bot API 7.0+).
  - [x] `Bot.pin_chat_message(chat_id, message_id, disable_notification=…)` — signature probed.
  - [x] Errors/retry: unchanged surface — all sends ride the existing `GroupSender` queue
    (RetryAfter absorbed there; `_DEGRADE_ERRORS` transient-complete set reused, verified at
    `apps/doctor/services/board_service.py:87`).
  - [x] No structured-output/schema concerns (no new LLM SDK surface; MCP tool schemas are the
    in-repo advisory registry, `libs/llm/mcp/registry.py`).
- **redis-py / asyncpg / structlog / Dishka** — no NEW surface: every call the plan adds is an
  already-exercised repo pattern (`RPUSH/LTRIM/LLEN` via `TopicTurnQueue`, `$1` fetch/execute via
  Pool, `@provide(scope=Scope.APP)`); cited per task at its file:line anchors.
- **No new library, no unverifiable-at-Plan deferrals.**

### Reuse-catalog check (§3 of dev-plan)

catalog checked: cards read `SKILL.md`, `cards-lab.md`, `cards-libs.md`; registry
`docs/system/dry-registry.md`; symbol shards `docs/system/dry-symbols/doctor.md` (full) +
targeted scans of `potential.md`, `libs.md`, `lab.md`. Nearest components:
`libs.flows.topic_turns` (EXTENDED — `try_begin_exclusive`, card update ships with T15),
`libs.telegram.group_sender` (EXTENDED — `reply_parameters` on `send_photo`),
`libs.llm.capture.recorder`/`model` (REUSED — `DialogMeta.context` carries `expected`),
`apps.lab.features.board.card_ops`-twin `apps/doctor/features/board/card_ops.py` (REUSED),
`compute_program_age_block` (gates co-located, NOT widened — design §2-1). Built new (probe
report in design §New components/concepts + re-run 2026-07-15 with the Plan's own slices —
`uv run python -m tooling.dry.probe.reuse_probe "effective program donor rejected downgrade…"`,
similar-symbols: only generic hits, duplicate families in area: 0): `verdict_plan` fold ·
`ConduitGates` · `record_donor_answer` tool · ОЖИДАЕТСЯ composers · `calendar_strip` + weekday
seatbelt. Naming follows the glossary (`build_*`/`compute_*`/`*_for_*`/`ensure_*`).

## Norms & Safeguards

- **Types:** every new value shape is a frozen dataclass (`slots=True`); closed string sets are
  `Literal`/`StrEnum` (`GateCause`, `PlanStep.step`, `PlanStep.doctor`); absence is `| None`;
  interfaces are `Protocol`. `mypy --strict`-clean via `/lint`.
- **Errors:** narrow catches only; Telegram degrade sets are transient-complete
  (`_DEGRADE_ERRORS` pattern); the forward NEVER raises into the ✅ handler (supervised f&f);
  every prod-reachable error path emits `logger.error`/`logger.exception` (error topic). No
  silent bot failure: gate refusals are toasts, seatbelt refusals are brain-facing directives.
- **Logging:** new INFO events (registered in T16): `doctor_forward_started` ·
  `doctor_forward_completed` · `doctor_forward_skipped_duplicate` · `doctor_forward_stuck`
  (ERROR) · `doctor_tool_donor_answer_started/committed/refused` · `facts_weekday_refused` ·
  `synthetic_confirm_line_enqueued` · `treatment_conveyor_entered` ·
  `analysis_conveyor_treatment_recorded` — all with `contact_id`/`case_id`/`flow_run_id`.
  Existing `action_blocked_popup` gains a `cause` field.
- **Security:** all SQL `$1`-parameterized; no new secrets; MCP tool re-validates every arg
  (advisory schema — the `record_response` pattern).
- **Bilingual:** every new manager-facing string via `_t(ru, uz)` + a UZ-branch test
  (`_lang_var.set("uz")`); doctor-group strings hard-RU via `force_ru()` as today.
- **Invariants that must not break:** never two blue dispatch lines (§4.4-4); `file_no`
  append-only; peek-then-commit (a human line is never lost); the verdict event is the commit
  point (`ToolSignals.verdict_committed` set strictly after the sink insert); deploy-day render
  parity except the accepted `treatment_needed` repaint.

## Clarify log (every ambiguity → resolution; NOTHING left open)

1. **«Сдаёт:» label source (T3).** No slot labels exist manager-side; the SENT_TO_LAB event's
   brain-composed `full_ru`/`full_uz` (already folded into `AnalysesState.full_ru/full_uz`,
   `compute_analyses.py:146`) IS what she is submitting — matches parent §4.3-E's example text.
   Empty `full_ru` → the bold line is omitted (steps still render).
2. **Conveyor d2 reject must join `latest_donor_verdict` (T4).** Proven RED 2026-07-15:
   `is_donor_rejected([DOCTOR_VERDICT duty=donor_verdict kind=rejected]) == False` and
   `compute_effective_program("surrogate_donor", …) == "surrogate_donor"` — without the fix the
   §4.1-8 downgrade («she stays an approved surrogate») and the Вылет matrix never resolve for
   conveyor girls. `latest_donor_verdict` returns the conveyor kind verbatim
   (`approved`/`cure_first`/`rejected`); `is_donor_rejected` keys on `== "rejected"` (only
   caller: `card_service.py:68`). On the donor-try branch a d2 reject downgrades effective
   program AND re-arms `full_stop` — the stop dominates, the downgrade is cosmetic (recorded).
3. **Forward hook site (T8):** `EventCandidateDoctorSink.doctor_verdict`
   (`apps/potential/adapters/doctor_sink.py:31`) — the ONE potential-side point where every
   committed verdict passes; after the INSERT it fires the forward as supervised f&f (the
   `fire_dispatch` pattern, `doctor_dispatch.py:87`). The forward itself lives on
   `DoctorDispatchService` (same service the sweep drives).
4. **How the dispatcher learns `round_kind` (T9):** `DoctorDispatchService` reads the girl's
   newest SENT_TO_LAB payload for the send (`is_retake`, written at creation —
   `mcp_producer_tools.py:457`) and passes `round_kind` through the widened
   `DoctorDispatcher.dispatch_case(…, round_kind=…)` port. Doctor side threads it to
   `open_case_surface` / `compose_delivery` / `record_round`. A reschedule keeps `is_retake`
   (`mcp_producer_tools.py:819`) so the kind survives reschedules.
5. **Weekday-seatbelt hook (T13):** `producer_dialog.on_confirm`, BEFORE `confirm_turn`
   (producer_dialog.py:519): parse the stashed `confirm_facts` (written at brain_dialog.py:605),
   compare against the FSM-stored `last_input_text` (new key, written in `on_dialog_input`); on
   mismatch → do NOT run the confirmed turn; feed a code-composed brain-facing directive via the
   existing `feed_input` (brain_dialog.py:387) so the brain re-asks; log
   `facts_weekday_refused`. Cost: one extra confirm turn (accepted, §5-G6).
6. **ОЖИДАЕТСЯ storage (T14):** ride `DialogMeta.context` (written at dialog open by
   `BrainDialogsRepo.find_or_create` — `libs/llm/capture/repo.py:37`); no new recorder API.
   Composers are per-app pure functions; the format contract is the one line
   `ОЖИДАЕТСЯ: a · b · c` (convention only — below the extraction floor).
7. **Synthetic press line (T15):** module constant
   `SYNTHETIC_CONFIRM_PRESS = "[нажал ✅ на предыдущем экране подтверждения]"` in
   `libs/flows/topic_turns.py` (both surfaces import it; the doctor runner's drop-guard and the
   brain rules key on the exact text). `message_id` = the pressed confirm screen's message id;
   `from_id` = the presser. Drop-guard is DOCTOR-only (`has_verdict_committed` on the latest
   round); the lab has no verdict concept — its synthetic line always survives.
8. **`try_begin_exclusive` shape (T15):** async (the queue-empty check is a Redis LLEN):
   `async def try_begin_exclusive(key) -> bool` — True = lock free AND queue empty; the caller
   then calls `submit_exclusive` (which still try-acquires — the microsecond TOCTOU window
   between the two is the accepted §5-G4 residual; both stale exits enqueue the synthetic line).
   `submit_exclusive` itself is unchanged (no caller churn).
9. **Conveyor treatment entry (T12):** `on_treatment_stage` gains a branch (treatment in
   `_ENTRY_KINDS` AND `card.verdict_plan.remaining()` holds a pending 🤒 step) → a new
   `enter_conveyor_treatment` in `verdict_treatment_flow.py` seeds the SAME
   `VerdictTreatmentSG` states with `conveyor_mode=True` + the code-resolved
   `{verdict_event_id, plan_step}` of the FIRST unstarted 🤒 step; `stage2_calendar_step`
   branches on `conveyor_mode` → `record_conveyor_treatment` (ONLY
   `ACTION_SCHEDULED(kind=treatment)`, no legacy pair, no `scheduled_event_id` requirement).
   Content-filter rules are already registered for these states (same StatesGroup) — no new
   registration.
10. **Donor-try port (T7):** `libs/doctor_link` gains `DonorTrySink` (Protocol) with
    `record_donor_try_yes(...)`; the potential-side adapter writes PROGRAM_SWITCHED
    (`decided_by="doctor"` — the same payload shape `set_switch_program` writes,
    `mcp_producer_tools.py:689-701`) + sets the column via `AnalysisService.set_program_type`'s
    underlying writer path, then fires the forward. «no» writes nothing.
11. **Rebuild extension (T10):** the shipped `ensure_topic` posts ONE anchor + all `file_refs`
    (verified `board_service.py:265-319`) — NOT per-round cards. Extend per design §4.8-7:
    per-round card (with that round's committed tail) → its files → its verdict message
    (re-pinned); needs `DoctorCaseRepository.verdicts_committed(case_id)` (list variant of
    `latest_verdict_committed`, case_repo.py:235).
12. **In-flight ДИФ manage-exemption stays at consumers** (fix-3 §4.5D): the pure gate reports
    the cause; `dif_program_popup`'s `dif_phase == "rescheduled"` bypass and the keyboard's
    `dif_active`-success paint keep their existing checks (card.py:91, main_card.py:407-417).
13. **Motivation on the card (T2):** conveyor rejects render the verdict `motivation` — the fold
    copies it into `full_ru` (d1) / `donor_full_ru` (d2) in `_apply_doctor_verdict`; `full_uz`
    stays empty (cross-lang fallback in `format_full_text_block` shows RU — the doctor wrote RU).
14. **Probe 7 evidence (T13):** RED is already recorded by ф1 (design §4.12 + parent §4.22-1a:
    red on BOTH brains, twice, live stand). Execute re-runs it live before (expect RED) and
    after (must be GREEN) — the run requires the dev bot up (`ENV=test uvicorn …`) and the
    sweep stand (`others/acceptance/conveyor-2/sweep/`).

## Task graph (dependencies)

```
T1 verdict_plan fold ──┬─▶ T2 card render ──▶ T3 list render
                       ├─▶ T6 advisor STATE lines
                       └─▶ T12 conveyor treatment entry
T4 gates (+effective_program fix) ──▶ T5 toasts/paint/popups ──▶ T6
T7 donor-try tool ──▶ T8 forward (T8 also feeds T7's «yes»)   [T7⇄T8: build T8 first]
T8 forward ──▶ T9 rounds 2+ ──▶ T10 rebuild extension
T11 send_to_lab plan_step  [P — independent after T1]
T13 calendar strip + seatbelt  [P — independent]
T14 ОЖИДАЕТСЯ composers  [P — independent]
T15 stale-✅ variant А  [P — independent]
T16 readers-checklist tests + knowledge sync + full suite (LAST)
```

Execution order: T1 → T2 → T3 → T4 → T5 → T6 → T8 → T7 → T9 → T10 → T11 → T12 → T13 → T14 →
T15 → T16. `[P]`-marked tasks are dependency-free but run in this order anyway (one session).
Every task: run its own test file(s) red→green, then commit (pathspec). Any task adding a public
symbol / provider / conductor registration also runs
`pytest tests/tooling/dry tests/test_conductor_wiring_drift.py` (hand-off gotcha — these fire
only on full runs).

---

### Task 1 — `verdict_plan` fold: the ONE source for every plan hint

**Files:**
- Create: `apps/potential/services/track_state/verdict_plan.py`
- Modify: `apps/potential/services/track_state/fold.py` (FoldedStates + fold_card_states),
  `apps/potential/models/list_page.py` (CandidateRow), `apps/potential/models/card_data.py`
  (PotentialCardData), `apps/potential/services/card_service.py` (pass-through)
- Verified-no-edit: `apps/potential/services/filter_counts_service.py:79` — the SECOND
  `CandidateRow(` construction site takes the new field's DEFAULT (filter counts need no plan);
  blast-grep found exactly these two sites
- Test: `tests/apps/potential/services/track_state/test_verdict_plan.py`

**Interfaces — produces:**

```python
type PlanStepKind = Literal["treatment", "analyses"]   # 🤒 / 🧪
type PlanDoctor = Literal["doctor_1st", "doctor_2nd"]

@dataclass(frozen=True, slots=True)
class PlanStep:
    order: int
    step: PlanStepKind
    text_ru: str
    text_uz: str
    closing: bool
    doctor: PlanDoctor
    started: bool
    done: bool

@dataclass(frozen=True, slots=True)
class VerdictPlanState:
    steps: tuple[PlanStep, ...] = ()
    def remaining(
        self, doctor: PlanDoctor | None = None
    ) -> tuple[PlanStep, ...]: ...   # not started and not done

def compute_verdict_plan(events: Iterable[CandidateEvent]) -> VerdictPlanState
```

`FoldedStates`, `CandidateRow`, `PotentialCardData` each gain
`verdict_plan: VerdictPlanState` (default `VerdictPlanState()`).

**Fold mechanics (design §4.1, parent §4.12):**
- Source: the LATEST `DOCTOR_VERDICT` per `payload["duty"]`
  (`surrogate_verdict`→`doctor_1st`, `donor_verdict`→`doctor_2nd`); a later verdict REPLACES
  that doctor's whole plan (latest-wins); kinds outside
  `("approved", "cure_first", "rejected")` are skipped (mirror `_apply_doctor_verdict`).
  Legacy events (`ANALYSIS_RESULT`…) produce NO plan.
- **started** — a LATER event whose payload has
  `int(p.get("verdict_event_id", 0)) == <that verdict's event id>` and
  `int(p.get("plan_step", 0)) == order`. Two writers exist after this phase: `SENT_TO_LAB`
  (T11) and `ACTION_SCHEDULED(kind="treatment")` (T12). Parse tolerantly
  (`try/except (TypeError, ValueError)` → ignore the mark).
- **done** — 🧪: the launching SENT_TO_LAB's `send_id` later gets `ANALYSES_COLLECTED` with the
  same `send_id` (mirror `_send_id_matches`, compute_analyses.py:81). 🤒: the launching
  `ACTION_SCHEDULED` chains (via `EventChain` from `track_state/analysis.py`, extended by
  `ACTION_EXTENDED` on `previous_event_id`) to a later `ACTION_COMPLETED` or
  `ACTION_CANCELLED` accepted by the chain.
- Unmarked launches change nothing (parent §4.12 fallback — accepted G1).
- STATE lists remaining steps with their ORIGINAL `order` numbers — never re-number.

**TDD steps:**
- [ ] 1. Write the failing tests (factory helper `_ev(id, type, payload)` building
  `CandidateEvent` rows with `datetime(2026, 7, 15, tzinfo=UTC)`):

```python
def test_latest_verdict_wins_per_duty() -> None:
    events = [
        _ev(1, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "cure_first",
            "plan": [_step(1, "treatment", closing=False),
                     _step(2, "analyses", closing=True)]}),
        _ev(2, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "approved",
            "plan": [_step(1, "analyses", closing=False)]}),
    ]
    state = compute_verdict_plan(events)
    assert [s.order for s in state.steps] == [1]
    assert state.steps[0].doctor == "doctor_1st"

def test_sent_to_lab_stamp_starts_then_collected_finishes() -> None:
    events = [
        _ev(1, "doctor_verdict", {"duty": "surrogate_verdict", "kind": "cure_first",
            "plan": [_step(1, "treatment", closing=False),
                     _step(2, "analyses", closing=True)]}),
        _ev(2, "sent_to_lab", {"send_id": 7, "verdict_event_id": 1, "plan_step": 2,
            "appointment_date": "2026-07-18"}),
    ]
    state = compute_verdict_plan(events)
    assert state.steps[1].started and not state.steps[1].done
    assert [s.order for s in state.remaining()] == [1]
    done = compute_verdict_plan(
        [*events, _ev(3, "analyses_collected",
                      {"send_id": 7, "collected_on": "2026-07-20"})])
    assert done.steps[1].done
```

  Plus (same file, full code at Execute following the two above): treatment-stamp
  started/done via chain (`ACTION_SCHEDULED{kind:"treatment",verdict_event_id,plan_step}` →
  `ACTION_EXTENDED` → `ACTION_COMPLETED`); a mark citing a SUPERSEDED verdict id is ignored;
  legacy events produce empty state; malformed `plan_step: "x"` ignored; both doctors
  attributed; `remaining(doctor="doctor_1st")` filter; parametrized kind-skip for unknown kind.
- [ ] 2. `pytest tests/apps/potential/services/track_state/test_verdict_plan.py -v` → FAIL
  (`ModuleNotFoundError: … verdict_plan` — new-module exemption).
- [ ] 3. Implement the module (pure; `logger.debug` marks per accepted stamp); wire
  `FoldedStates.verdict_plan` + `fold_card_states` (+1 line), `build_candidate_row`
  (`verdict_plan=f.verdict_plan` — note fold.py:194's «do NOT collapse» comment: add the field
  to the FIRST CandidateRow construction), `PotentialCardData.verdict_plan` +
  `card_service.py:88` block.
- [ ] 4. Run the test file → PASS; then `pytest tests/apps/potential/services/track_state/ -q`
  (neighbour folds untouched) → PASS.
- [ ] 5. Commit: `git add apps/potential/services/track_state/verdict_plan.py
  apps/potential/services/track_state/fold.py apps/potential/models/list_page.py
  apps/potential/models/card_data.py apps/potential/services/card_service.py
  tests/apps/potential/services/track_state/test_verdict_plan.py`
  → `feat(ф6 T1): verdict_plan fold — the one source for plan hints`

**DoD:** `compute_verdict_plan` returns attributed, latest-wins, started/done-aware steps for
the two worked examples above; every `CandidateRow`/`PotentialCardData` carries it.
**Risk/rollback:** pure additive fold + defaulted fields — revert the commit; no data touched.

---

### Task 2 — card render: verdict lines carry the live plan / the reject reason

**Files:**
- Create: `apps/potential/features/potential_pipeline/render/verdict_plan_hint.py`
- Modify: `apps/potential/services/track_state/compute_doctor_1st.py` (+
  `compute_doctor_2nd.py`) — copy `motivation` on conveyor rejects; BOTH callers of the line
  builders (blast-grep-enumerated): `render/track_line.py:104-105` AND
  `render/flow_screen.py:125,131`; `render/track_b_doctor_1st_line.py`,
  `render/track_b_doctor_2nd_line.py`
- Test: `tests/apps/potential/features/potential_pipeline/render/test_verdict_plan_hint.py`
  (new), extend
  `tests/apps/potential/features/potential_pipeline/render/test_track_b_doctor_1st_line.py` +
  `tests/apps/potential/features/potential_pipeline/render/test_doctor_blue_line_conveyor.py`

**Interfaces — produces:**

```python
# verdict_plan_hint.py (pure; returns (full_ru, full_uz) ready for
# format_full_text_block; HTML labels — callers render with parse_mode=HTML)
def plan_hint_texts(
    steps: tuple[PlanStep, ...], *, attributed: bool
) -> tuple[str, str]
```

Rendering rules (parent §4.3-C/D + §4.4-2, verbatim formats): one line per step; an icon
(`🧪`/`🤒`) opens each CONSECUTIVE same-type group, following steps of the group start without
the icon; `attributed=True` prefixes each doctor's first line in a group with
`**1-й врач:** ` / `**2-й врач:** ` (UZ: `**1-shifokor:** ` / `**2-shifokor:** `).
Empty steps → `("", "")`.

> **Execute amendment (2026-07-15, T2):** `full_ru`/`full_uz` are MARKDOWN fields —
> the accordion renders them through `format_full_text_block` → `md_to_telegram_html`,
> which ESCAPES raw HTML and converts only the `**bold**`/`*italic*`/`code` subset
> (proven by probe: `<b>…</b>` → `&lt;b&gt;`; `**…**` → `<b>…</b>`). The design/parent
> `<b>1-й врач:</b>` is the RENDERED form; the producer emits Markdown `**1-й врач:**`,
> which `md_to_telegram_html` turns into `<b>…</b>` in the blockquote. Same for the
> §4.3-E retake bold line `**Сдаёт: …**` (T3).

Doctor-line changes (design §4.2):
- `build_doctor_1st_lines(state, treatment, today, plan)` — CLOSED_SUCCESS **conveyor** close
  (`state.verdict in ("approved", "cure_first")`) gains
  `full_ru/full_uz = plan_hint_texts(plan.remaining("doctor_1st"), attributed=False)`;
  empty remaining → line stays bare (no accordion). Legacy closes
  (`verdict in ("ok", "treatment_needed")`) render EXACTLY as today.
- CLOSED_NEGATIVE conveyor: expandable = `🔴 {state.full_ru}` (fold change below); legacy keeps
  today's `full_ru` behaviour unchanged.
- `build_doctor_2nd_lines(state, today, plan, *, both_remaining)` — when BOTH doctors have
  remaining steps, its CLOSED_SUCCESS expandable = `plan_hint_texts(plan.remaining(),
  attributed=True)`; else its own steps unattributed. d2 conveyor reject expandable =
  `🔴 {donor_full_ru}`.
- Fold change: `_apply_doctor_verdict` in BOTH folds copies
  `full_ru=str(p.get("motivation",""))` (d1) / `donor_full_ru=…` (d2) on `rejected` ONLY.
- The legacy hide-rule (`track_b_doctor_1st_line.py:62-67`) keeps keying on
  `verdict == "treatment_needed"` — add the pinning test: a conveyor `cure_first` line NEVER
  hides under an active treatment.

**TDD steps:**
- [ ] 1. Failing tests: `plan_hint_texts` grouped-icon + attribution cases (assert exact
  strings, e.g. `"🤒 **1-й врач:** препараты железа, курс 1 месяц.\n**2-й врач:** "
  "антибиотик 10 дней.\n🧪 **2-й врач:** пересдать мазок после лечения."` — Markdown per the
  Execute amendment above; plus a render-through-`format_full_text_block` case asserting the
  `<b>…</b>` rendered form);
  doctor-line tests: conveyor CLOSED_SUCCESS with remaining → accordion text; empty remaining →
  `full_ru == ""`; conveyor reject → `full_ru == "🔴 низкий АМГ"`; legacy `ok` close unchanged;
  cure_first never hides.
- [ ] 2. Run them → FAIL (`ImportError: plan_hint_texts` / assertion on missing accordions).
- [ ] 3. Implement helper + fold motivation copy + line-builder params; update
  `build_all_track_lines` call sites (grep `build_doctor_1st_lines(` — enumerated at Execute,
  expect `render/track_line.py` + tests).
- [ ] 4. Run the render test dir → PASS.
- [ ] 5. Commit (pathspec) → `feat(ф6 T2): card verdict lines — live plan + reject reason`

**DoD:** a conveyor cure-first girl's card shows `🟢 🥼 {дата}` with the remaining-plan
accordion; a reject shows `🔴 …` + reason; legacy cards byte-identical (parity test).
**Risk/rollback:** render-only + one fold field copy; revert commit.

---

### Task 3 — list render: the plan hint is always live

**Files:**
- Modify: `render/formatting.py` (`format_candidate_view`),
  `render/list_view.py` (idle arms append the hint), `render/idle_line.py` (no change unless a
  helper is cleaner — keep the hint OUT of `build_idle_line`, it has no plan access)
- Test: create `tests/apps/potential/features/potential_pipeline/render/test_plan_hint_list.py`
  (existing suites `test_formatting_s59.py` / `test_list_view_s24.py` stay green — parity)

**Changes (design §4.3):**
- `format_candidate_view`: after the main-line-detail expandable, append
  `ListExpandable(icon="", full_ru=hint_ru, full_uz=hint_uz)` where
  `(hint_ru, hint_uz) = plan_hint_texts(row.verdict_plan.remaining(),
  attributed=<both doctors have remaining>)` — skipped when empty.
- Partial re-take main line (`row.analyses.kind is ACTIVE and row.analyses.is_retake`): the
  hint expandable's FIRST line is `<b>Сдаёт: {row.analyses.full_ru}.</b>` (UZ mirror from
  `full_uz`; omitted when `full_ru` empty — Clarify 1), then the remaining steps.
- The existing demoted-treatment expandable stays; `remaining()` already excludes started
  steps, so no live line is ever duplicated.
- Idle rows (`list_view.py:115-123` + the pathological arm `:129-137`): after `idle_full`,
  append the same hint text (one more entry in `sl`) when non-empty — compute via
  `plan_hint_texts(row.verdict_plan.remaining(), …)` wrapped in `format_full_text_block`.

**TDD steps:**
- [ ] 1. Failing tests: active-B row gains the hint expandable; retake row's first hint line is
  the bold «Сдаёт: …»; idle row (💤 with a closed verdict) carries the hint; a row with all
  steps started → no hint entry.
- [ ] 2. Run → FAIL (expandables count / missing bold line).
- [ ] 3. Implement.
- [ ] 4. Run render tests → PASS.
- [ ] 5. Commit → `feat(ф6 T3): list plan hint under every main line`

**DoD:** the §4.3-E examples reproduce (hint under 🟡🧪 / 💤 / retake with bold «Сдаёт»).
**Risk/rollback:** render-only; revert commit.

---

### Task 4 — `ConduitGates` + the conveyor-aware effective program

**Files:**
- Modify: `apps/potential/services/track_state/effective_program.py`,
  `apps/potential/services/program_age_block.py` (append the gates block)
- Test: `tests/apps/potential/services/test_conduit_gates.py` (new),
  extend `tests/apps/potential/services/test_effective_program.py`

**Interfaces — produces (design §4.4 verbatim):**

```python
type GateCause = Literal[
    "donor_program", "surrogate_donor_program", "verdict_pending",
    "cure_first", "rejected_stop", "doctor2_pending", "both_doctors",
]

@dataclass(frozen=True, slots=True)
class ConduitGates:
    dif_cause: GateCause | None
    flight_cause: GateCause | None
    full_stop: bool

def compute_conduit_gates(
    *,
    age_block: ProgramAgeBlock | None,
    effective_program: str | None,
    doctor_1st: Doctor1stState,
    doctor_2nd: Doctor2ndState,
    program_switched_to_donor_after_reject: bool,
) -> ConduitGates

def donor_switch_after_reject(events: Iterable[CandidateEvent]) -> bool
def conduit_gates_for_card(card: PotentialCardData) -> ConduitGates
```

Rules — implement the design §4.4-1..4 text EXACTLY (arming variant А; ДИФ cause chain; Вылет
by effective program incl. the §4.4-1 rare chain `d2 cure_first AND d1 approved with
d1.closed_event_id > d2.closed_event_id`; `full_stop` = latest d1 verdict rejected
(`doctor_1st.kind is CLOSED_NEGATIVE`, legacy or conveyor) AND NOT (donor try running/succeeded
⇔ `program_switched_to_donor_after_reject` AND `doctor_2nd.verdict != "rejected"`)).
`donor_switch_after_reject`: True iff a `PROGRAM_SWITCHED{program:"donor",
decided_by:"doctor"}` event exists with id GREATER than the id of the latest d1-rejecting event
(`DOCTOR_VERDICT duty=surrogate_verdict kind=rejected` or legacy
`ANALYSIS_RESULT verdict=rejected`). Legacy-verdict mapping (parent §4.16-A): `ok`→open ·
`treatment_needed`→`cure_first` cause · `rejected`→stop.

`effective_program.py`: `latest_donor_verdict` gains the conveyor branch —
`DOCTOR_VERDICT` with `payload.get("duty") == "donor_verdict"` sets the verdict to
`payload.get("kind")` (verbatim). Nothing else changes.

**TDD steps:**
- [ ] 1. Failing tests. Effective-program fixture (PROVEN RED against live code 2026-07-15 —
  runnable probe returned `is_donor_rejected=False`, `effective_program="surrogate_donor"`):

```python
def test_conveyor_d2_reject_downgrades_effective_program() -> None:
    ev = _ev(1, "doctor_verdict", {"duty": "donor_verdict", "kind": "rejected"})
    assert is_donor_rejected([ev]) is True
    assert compute_effective_program("surrogate_donor", [ev]) == "surrogate"
```

  Gates: a parametrized matrix test over (program × d1 state × d2 state) covering every §4.3-G
  row + arming (no doctor history → both causes None) + `verdict_pending` (awaiting) +
  `cure_first` (conveyor and legacy `treatment_needed`) + `doctor2_pending` + `both_doctors` +
  the rare chain + full_stop with/without the donor switch + d2-reject-on-branch re-arms stop +
  pure-donor d2 reject NOT full_stop. `test_gate_never_reads_raw_events`: `compute_conduit_gates`
  signature accepts folded states only (a source-grep-style assertion that the function body
  contains no `candidate_events`/`EventType` reference is enough:
  `"EventType" not in inspect.getsource(compute_conduit_gates)`).
- [ ] 2. Run → FAIL (`ImportError: ConduitGates` + the RED effective-program assert).
- [ ] 3. Implement.
- [ ] 4. Run both test files + `pytest tests/apps/potential/services -q` → PASS.
- [ ] 5. Commit → `feat(ф6 T4): ConduitGates + conveyor-aware donor verdict fold`

**DoD:** the full §4.3-G matrix passes parametrized; deploy-day arming holds (no doctor history
→ open); `full_stop` follows §4.1-6.
**Risk/rollback:** pure functions; the ONLY behavioural change to existing code is
`latest_donor_verdict` (guarded by its own tests); revert commit.

---

### Task 5 — gate consumers: keyboard paint, popups, toast texts

**Files:**
- Modify: `templates/main_card.py`, `render/main_card.py`, `handlers/card.py`
- Test: extend
  `tests/apps/potential/features/potential_pipeline/render/test_main_card_dif_program.py` +
  `tests/apps/potential/features/potential_pipeline/render/test_main_card_archive_color.py` +
  `tests/apps/potential/features/potential_pipeline/handlers/test_card_exclusivity_popups.py`;
  create
  `tests/apps/potential/features/potential_pipeline/templates/test_main_card_gate_popups_bilingual.py`
  (UZ branch)

**Changes (design §4.4-5, §4.5; texts = parent §4.16-D VERBATIM):**
- `MainCardTemplates`: REPLACE `popup_dif_blocked_surrogate_donor` RU with
  `⚠️ При «сурмама и донор» ДИФ не назначаем — его сделают позже в клинике`; REPLACE
  `popup_doctor_rejected` RU with `🔴 Врач отказал — девушку можно только в архив` (UZ mirrors
  composed at build, faithful translations of the new RU). ADD six cause popups (RU verbatim
  from the §4.16-D table): cure-first ДИФ (`⚠️ Врач назначил лечение — ДИФ откроется после его
  «подходит»`), cure-first Вылет, d2-pending Вылет (`⚠️ Вылет откроется после заключения
  2-го врача`), both-doctors Вылет (`⚠️ Вылет откроется, когда решат оба врача`),
  verdict-pending ДИФ (`⚠️ Ждём заключение врача — ДИФ пока закрыт`), verdict-pending Вылет.
  Kept as-is: `popup_dif_blocked_donor`, `popup_age_stop`.
- ADD a pure selector beside the templates:
  `popup_for_cause(cause: GateCause, *, gate: Literal["dif", "flight"]) -> str`.
- `render/main_card.py`: `_is_doctor_rejected` is REPLACED by
  `conduit_gates_for_card(card).full_stop` at its consumers (`_action_btn_style`,
  `_compute_other_style`, `compute_track_b_btn_style` caller, `_archive_callback_buttons`) —
  compute the gates ONCE in `build_main_card_keyboard` and thread them. ДИФ paint: red when
  `gates.dif_cause is not None` (keeping the in-flight `dif_active` success exemption,
  main_card.py:407-417). Вылет paint: red when `gates.flight_cause is not None` (same
  `is_active` success exemption for `flight_phase == "rescheduled"`).
  KEEP `_is_doctor_rejected` itself (one release) delegating to the gates helper, or inline —
  executor's call; every import site updated (grep `_is_doctor_rejected` — card.py imports it).
- `handlers/card.py`: `_blocking_popup` replaces its `_is_doctor_rejected` arm with
  `gates.full_stop → popup_doctor_rejected()`; `dif_program_popup` extends: after the program
  causes, a verdict-derived `gates.dif_cause` → `popup_for_cause(cause, gate="dif")`. The
  FLIGHT branch (card.py:220) gains its FIRST gate check: `gates.flight_cause is not None` →
  `callback_answer.text = popup_for_cause(...)` + `logger.info("action_blocked_popup", …,
  cause=cause)` + return, BEFORE the picker. RETURN_TO_QUEUE keeps its stop check via
  `full_stop`.
- All popups stay TOASTS (middleware.md §5 — never `show_alert=True` on these paths).

**TDD steps:**
- [ ] 1. Failing tests: keyboard paint — a `verdict_pending` girl's ДИФ+Вылет buttons are
  `danger`; a cure-first girl same; approved opens; handler tests (MockTelegramBot or direct
  `_blocking_popup`/`dif_program_popup` calls with built cards) assert the exact §4.16-D texts;
  UZ-branch test for every new template; the flight click on a pending girl pops and never
  enters the picker.
- [ ] 2. Run → FAIL.
- [ ] 3. Implement.
- [ ] 4. Run render+handlers+templates tests → PASS.
- [ ] 5. Commit → `feat(ф6 T5): gate paint + cause toasts (owner texts verbatim)`

**DoD:** every §4.16-D row is reachable in a test with its verbatim RU string; `full_stop`
renders the 40+-style red set with 🗑 as the exit.
**Risk/rollback:** UI-only; deploy-day parity pinned by the arming tests (T4); revert commit.

---

### Task 6 — advisor STATE: gates line + the numbered plan + HISTORY verify

**Files:**
- Modify: `apps/potential/services/advisor_context.py`
- Test: extend `tests/apps/potential/services/test_advisor_context.py` +
  `tests/apps/potential/services/test_advisor_context_doctor_verdict.py`

**Changes (design §4.10-a/b, parent §4.15-3):**
- `_blocks_part` gains the gates line (MANAGER scope only), appended to the existing parts:
  `f"dif: {'blocked (' + cause + ')' if gates.dif_cause else 'open'} · "
  f"flight: {'blocked (' + cause + ')' if gates.flight_cause else 'open'}"` — English labels
  (the brain translates; STATE blocks are English — advisor_context.py header), causes as the
  `GateCause` literal values. Emit only when at least one gate is blocked (keep STATE lean).
- New `_doctor_plan_part(card)`: `"doctor plan: step 1 🤒 {text_ru} (started) · step 2 🧪
  {text_ru}"` from `card.verdict_plan.steps` (remaining + started shown; done omitted; numbers
  are the original `order`). Joined into `_render_current_state` after the doctor lines.
- Verify (test-only) the `PROGRAM_SWITCHED` renderer already reads `decided_by`
  (advisor_context.py:257-261 — it does) with a `decided_by="doctor"` event.

**TDD steps:**
- [ ] 1. Failing tests: a cure-first girl's STATE contains `dif: blocked (cure_first)` and
  `doctor plan: step 1 🤒`; a no-history girl's STATE contains neither line; HISTORY renders
  `program switched: … (decided by doctor)`.
- [ ] 2. Run → FAIL. 3. Implement. 4. Run → PASS.
- [ ] 5. Commit → `feat(ф6 T6): advisor STATE gates + numbered doctor plan`

**DoD:** brain STATE carries both code-composed lines; refuse-early data present before any tool.
**Risk/rollback:** STATE-text only; revert commit.

---

### Task 8 — the chain forward: donor slice to doctor 2 (build BEFORE T7)

**Files:**
- Modify: `libs/lab_link/__init__.py` (`CollectedSetReader.donor_slice`),
  `apps/lab/adapters/collected_set.py`, `libs/doctor_link/__init__.py`
  (dispatch_case gains `duty` + `supplement` + `round_kind` params — round_kind used by T9),
  `apps/doctor/adapters/doctor_link.py`, `apps/doctor/services/delivery.py`
  (supplement message), `apps/potential/services/doctor_dispatch.py` (duty-scoped
  `_already_sent`, `forward_donor_slice`, forward sweep), `apps/potential/adapters/doctor_sink.py`
  (fire the forward), `apps/potential/providers/doctor_sink.py` (inject the service)
- Test: `tests/apps/potential/services/test_doctor_forward.py` (new), extend
  `tests/apps/potential/services/test_doctor_dispatch.py`,
  `tests/apps/lab/adapters/test_collected_set.py`,
  `tests/apps/doctor/services/test_delivery_composer.py`,
  `tests/apps/potential/adapters/test_doctor_sink.py` (constructor gains the service —
  blast-grep: the ONLY constructions are the provider + this test file, lines 85/139)

**Interfaces — produces:**

```python
# libs/lab_link
class CollectedSetReader(Protocol):
    async def collected_set(self, send_id: int) -> CollectedSet: ...
    async def donor_slice(self, send_id: int) -> CollectedSet: ...

# libs/doctor_link — the widened port (T9 passes round_kind="secondary")
async def dispatch_case(
    self, *, contact_id: int, program: LabLinkProgram, send_id: int,
    girl_name: str, manager: str | None,
    duty: DoctorLinkDuty | None = None,      # None = route by program (today)
    supplement: str | None = None,           # doctor-2 «Заключение 1-го врача»
    round_kind: RoundKindLiteral = "primary",
) -> DispatchResult
type RoundKindLiteral = Literal["primary", "secondary"]

# apps/potential/services/doctor_dispatch.py
async def DoctorDispatchService.forward_donor_slice(
    self, *, contact_id: int, verdict_payload: dict[str, Any]
) -> bool
def fire_forward(service, *, contact_id, verdict_payload) -> None  # supervised f&f
```

**Mechanics (design §4.7, GRILL-2):**
- `donor_slice(send_id)`: `collected_set(send_id)` filtered to slots whose `slot_id` is in the
  donor panel — `frozenset(i.id for i in panel_items(LabProgram.DONOR))` (lab-side, beside the
  C2 rule; includes `anketa` — §4.5-4). Lives in `SnapshotCollectedSetReader`.
- Supplement (built potential-side in `forward_donor_slice`, doctor words VERBATIM):
  `<b>🥼 Заключение 1-го врача ({clinician_name}):</b>\n{motivation}` + newline-joined
  `plan[].text_ru` lines when present (§4.6-9 — never treatment-STATUS words; the texts ARE the
  doctor's). Reject branch (T7): motivation only. Clinician name: `doctor_partners.full_name`
  by `verdict_payload["doctor_id"]` (one `$1` SELECT). Delivery: the adapter appends ONE
  `DeliveryMessage(items=(), caption=supplement)` after `compose_delivery(...)` when
  `supplement` is not None — `compose_delivery(cs, *, supplement)` implements it (the C13 hole
  closes; `delivery.py:180`).
- **Duty-scoped idempotency:** `_already_sent(contact_id, send_id, duty)` — the SQL gains
  `AND s.payload->>'duty' = $3` (doctor_dispatch.py:252; PROVEN send_id-only today). ALL
  callers pass the routed duty (`dispatch_one` computes it as `_duty_for_program` does —
  move that mapping potential-side? NO: `dispatch_one` learns the duty only from
  `DispatchResult`. Resolution: `_already_sent` for the PRIMARY path filters
  `duty != 'donor_verdict'` is wrong for pure donor. Implement instead:
  `dispatch_one` keeps its pre-check on `(send_id, expected_duty)` where
  `expected_duty = "donor_verdict" if program == "donor" else "surrogate_verdict"` — computed
  from the girl's effective program it already resolves; the FORWARD checks
  `(send_id, "donor_verdict")`. The `_PENDING_SQL` sweep for primaries gains the same duty
  awareness: its NOT EXISTS subquery adds
  `AND s.payload->>'duty' <> 'donor_verdict'` is ALSO wrong for pure-donor girls — instead the
  subquery stays send-scoped but the OUTER retry calls `dispatch_one`, whose own duty-scoped
  pre-check now skips correctly; the ONLY needed `_PENDING_SQL` change is NONE (a pure-donor
  send's mark has duty=donor_verdict and still matches its send_id). Verify both properties in
  tests: (a) a d1 mark does not suppress the forward; (b) a d2-forward mark does not make the
  primary sweep re-send, and vice versa.)
- **Trigger:** `EventCandidateDoctorSink.doctor_verdict` — after the INSERT, when
  `record.duty == "surrogate_verdict" and record.program == "surrogate_donor" and record.kind
  is not DoctorVerdictKind.REJECTED` → `fire_forward(...)` (strong-ref set + done-callback
  logging `doctor_forward_failed` at ERROR — copy the `fire_dispatch` pattern,
  doctor_dispatch.py:87-98). The sink gains the service via its provider
  (`DoctorSinkProvider` — APP scope, add `service: DoctorDispatchService` param).
- `forward_donor_slice` body (serialized by the same `_DISPATCH_LOCKS` key
  `(contact_id, send_id)`): resolve `send_id` = the girl's newest
  `sent_to_doctor(duty='surrogate_verdict')` payload `send_id` (one `$1` SELECT ORDER BY id
  DESC LIMIT 1); duty-scoped `_already_sent(…, "donor_verdict")` → skip
  (`doctor_forward_skipped_duplicate`); read `donor_slice(send_id)`; build supplement;
  `dispatch_case(duty="donor_verdict", supplement=…, round_kind="primary", …)`; INSERT the
  `sent_to_doctor` event with `duty="donor_verdict"`, same `send_id`, `round_kind="primary"` —
  the d2 fold branch (`compute_doctor_2nd.py:177`) then paints `🔵 🥼🥼` for free.
  `dispatch_case` with `duty=` skips `_duty_for_program` and routes to
  `registry.primary_for(that duty)`.
- **Forward sweep (the §4.1-5 guarantee):** new `_FORWARD_PENDING_SQL` on
  `DoctorDispatchService.run_sweep_once` (same method, second loop): girls whose latest
  `doctor_verdict(duty='surrogate_verdict', kind in ('approved','cure_first'),
  program='surrogate_donor')` OR (`kind='rejected'` AND a later
  `program_switched{decided_by:'doctor', program:'donor'}`) has NO newer
  `sent_to_doctor(duty='donor_verdict')` → `forward_donor_slice`; older than
  `_IN_FLIGHT_WINDOW`; stuck > `_STALE_AFTER` → `doctor_forward_stuck` ERROR. `$1` params,
  existing indexes (event_type + contact composite — C6).
- **Supersede rule (§5-R1):** fires once per (case round, first non-reject verdict); a later
  supersede to rejected does NOT recall d2 — pinned by a test (the duty-scoped mark already
  guarantees it).

**TDD steps:**
- [ ] 1. Failing tests (service-level, mock `DoctorDispatcher` + real test DB per
  `tests/…/test_doctor_dispatch*` conventions): duty-scoped skip (a d1 `sent_to_doctor` row
  does NOT suppress the forward — RED today by construction: `_already_sent` has no duty,
  proven by the 2026-07-15 probe `"duty" in source == False`); forward writes the d2 event
  with the same send_id; reject does not forward; pure `donor`/`surrogate` never forward;
  supplement text exact; sweep picks up a missing forward; donor_slice returns only donor-panel
  slots + анкета; compose_delivery appends the supplement message last.
- [ ] 2. Run → FAIL. 3. Implement. 4. Run the touched test files + full
  `pytest tests/apps/potential/services tests/apps/doctor tests/apps/lab -q` → PASS.
- [ ] 5. Commit → `feat(ф6 T8): donor-slice forward to doctor 2 + duty-scoped marks`

**DoD:** committing a non-reject d1 verdict on a `surrogate_donor` girl produces a d2 board
card + topic + donor-slice files + the supplement message + a `sent_to_doctor(duty=
donor_verdict)` event — with zero manager taps; the card shows red/green 🥼 + blue 🥼🥼.
**Risk/rollback:** additive port params (defaulted); duty-scoping verified both ways by tests;
revert commit. The at-least-once residue stays by design.

---

### Task 7 — donor-try tool `record_donor_answer` + brain rule

**Files:**
- Create: `apps/doctor/mcp_tools_donor.py`, `apps/potential/adapters/donor_try_sink.py`,
  `apps/potential/providers/donor_try_sink.py`
- Modify: `libs/doctor_link/__init__.py` (`DonorTrySink` Protocol),
  `apps/doctor/providers/operator.py` or the tool-registration site — mirror how
  `apps/doctor/mcp_tools.py` self-registers on import (find its import site:
  `grep -rn "import mcp_tools" apps/doctor`) and import the new module beside it;
  `ai/surfaces/doctor-operator/.claude/rules/1-verdict.md` («After a reject» rewrite)
- Test: `tests/apps/doctor/test_mcp_tools_donor.py` (new; mirror
  `tests/apps/doctor/test_mcp_tools.py` fixtures),
  `tests/apps/potential/adapters/test_donor_try_sink.py` (new)

**Interfaces — produces:**

```python
# libs/doctor_link
class DonorTrySink(Protocol):
    async def record_donor_try_yes(
        self, *, contact_id: int, case_id: int, dialog_id: int | None,
        rejection_supplement: str, created_by: int,
    ) -> None: ...
```

**Tool (design §4.6):** name `record_donor_answer`, surface-gated
`frozenset({Surface.DOCTOR_OPERATOR})`, own file (size gates). Schema:
`answer: enum["yes","no"]` + `authorized_by_message_id: integer` (required both). Run body,
in order (each refusal a brain-facing directive naming the missing thing, logging
`doctor_tool_donor_answer_refused`):
1. `_check_seam` twin: `ctx.confirmed` + `ctx.case_id` (copy from mcp_tools.py:234-249).
2. B1 cited-author: resolve via `ctx.speakers` + `resolve_verdict_actor` in the case's group
   (copy the `_rights` shape, mcp_tools.py:205-231) — duty holder or главврач only.
3. Preconditions (code, each with its own refusal text): the girl's latest
   `doctor_verdict(duty='surrogate_verdict')` kind is `rejected` (read via a small
   potential-side reader on the sink port — add `latest_d1_kind(contact_id)` to `DonorTrySink`
   OR pass through `CaseHistoryReader.case_brain_facts` which already carries
   `donor_age_gate_open`; implement: extend `DonorTrySink` with
   `donor_try_preconditions(contact_id) -> DonorTryPreconditions` frozen dataclass
   `(latest_d1_rejected: bool, donor_age_gate_open: bool, effective_program: str | None)` —
   ONE round-trip, code-checked here);
   effective program ∈ {"surrogate", "surrogate_donor"}; donor age gate OPEN.
4. `answer == "no"` → write NOTHING; log `doctor_tool_donor_answer_committed answer=no`;
   return `_text("recorded: no — full stop stands")`.
5. `answer == "yes"` → `sink.record_donor_try_yes(...)` with
   `rejection_supplement = "<b>🥼 Заключение 1-го врача ({name}):</b>\n{rejection motivation}"`
   (the adapter builds the name; the tool passes ids only).
**Adapter (`EventDonorTrySink`):** APP-scope, pool-only: (1) UPDATE program column to `donor`
via the same writer `AnalysisService.set_program_type` uses
(`ContactPotentialRepository.set_program_type`, `contact_potential_repo.py:108` — call the repo
directly, the service is REQUEST-scoped); (2) INSERT `PROGRAM_SWITCHED`
`{program:"donor", prev_program, decided_by:"doctor", dialog_id, full_ru:"", full_uz:""}`
(the exact payload shape of mcp_producer_tools.py:689-701); (3)
`fire_forward(service, contact_id=…, verdict_payload=<latest d1 reject payload>)` — the T8
forward with the rejection supplement.
**Brain:** rewrite `1-verdict.md` «After a reject» (lines 82-86): the tool now exists — ask the
§4.1-6 question when STATE says the gate is open; collect the answer; confirm screen
(`[[CONFIRM]]` + `[[TOAST:]]`); on ✅ call `record_donor_answer` with the answer + the citing
`#id`; age gate closed → answer yourself, never ask (unchanged). English instruction text;
additive — via `dev-ai-brain`; belt re-run rides T16.

**TDD steps:**
- [ ] 1. Failing tests: tool refuses without ✅ / without citation / when latest d1 is not a
  reject / when the age gate is closed / for a pure-donor girl; «no» writes zero events; «yes»
  writes PROGRAM_SWITCHED(decided_by=doctor) + triggers the forward (mock the service; assert
  `fire_forward` called with the rejection supplement).
- [ ] 2. Run → FAIL (`ModuleNotFoundError` — new modules, exempt). 3. Implement.
- [ ] 4. Run + `pytest tests/tooling/dry tests/test_conductor_wiring_drift.py` (new provider +
  public symbols) → PASS.
- [ ] 5. Commit → `feat(ф6 T7): record_donor_answer tool + donor-try branch`

**DoD:** the §4.1-6 intermediate render reproduces end-to-end in a service-level test: after
«yes» the card folds to red 🥼 (reason expandable) + blue 🥼🥼, `full_stop` lifted (T4 rules).
**Risk/rollback:** new tool + adapter, additive; revert commit.

---

### Task 9 — rounds 2+: SECONDARY kind, imprint card, reply chain, pins

**Files:**
- Modify: `apps/potential/services/doctor_dispatch.py` (round_kind from `is_retake`),
  `apps/doctor/adapters/doctor_link.py`, `apps/doctor/services/board_service.py`
  (`open_case_surface`/`_post_board_card`/`_post_anchor` reply+tail+kind, `record_round(kind)`),
  `apps/doctor/services/delivery.py` (`compose_delivery(…, round_kind)` — no анкета on
  secondary), `apps/doctor/features/board/card_ops.py` (`post_card_photo` threads
  `reply_parameters` — blast-grep: the one caller of `sender.send_photo` on this surface),
  `libs/telegram/group_sender.py` (`send_photo` gains `reply_parameters`),
  `tests/mock_server/methods/media.py` + `messages.py` (capture `reply_parameters` on
  sendPhoto/sendMessage into the stored message as `reply_to_message`), plus a mock-feature
  test under `tests/mock_server/tests/`
- Test: extend `tests/apps/doctor/services/test_board_service.py`,
  `tests/apps/doctor/services/test_delivery_composer.py`,
  `tests/apps/potential/services/test_doctor_dispatch.py`,
  `tests/apps/doctor/adapters/test_dispatch_case.py` (port widened — its mocks/asserts),
  `tests/apps/potential/adapters/test_lab_sink.py` (dispatch mock sees the new kwarg)

**Mechanics (design §4.9):**
- `DoctorDispatchService.dispatch_one`: read `is_retake` from the newest SENT_TO_LAB payload
  for this send (`SELECT payload FROM call_bot.candidate_events WHERE contact_id=$1 AND
  event_type='sent_to_lab' AND payload->>'send_id'=$2 ORDER BY id DESC LIMIT 1`);
  `round_kind = "secondary" if is_retake else "primary"`; write it into the `sent_to_doctor`
  payload (replacing the hardcoded `"primary"`, doctor_dispatch.py:204) and pass to
  `dispatch_case(round_kind=…)`.
- Adapter threads `round_kind` → `open_case_surface(…, round_kind)`,
  `compose_delivery(cs, supplement=…, round_kind=…)`, `record_round(…, kind=…)`
  (record_round currently hardcodes `RoundKind.PRIMARY`, board_service.py:762).
- `open_case_surface` secondary behaviour: caption tail = previous verdict —
  `cv = await self._case_repo.latest_verdict_committed(case.id)`; when
  `round_kind == "secondary" and cv is not None`, both captions get `f"{caption} {cv.tail}"`.
  Reply chain: `prev = latest_round(snapshot)`; board card replies to
  `prev.board_card_message_id`, topic anchor replies to `prev.topic_card_message_id` — via
  `ReplyParameters(message_id=…, allow_sending_without_reply=True)` (works for EVERY round ≥2,
  primary re-submissions included — §4.8-3 chains both kinds; a bare first round has no prev →
  no reply). `_post_anchor` keyboard already resets per round
  (`rnd=None, committed=False` → the four kind buttons return — verified render.py:248-267).
  Pins already work (`_post_anchor` pins; `record_round` appends `topic_mid` to
  `pinned_message_ids`, board_service.py:772).
- `compose_delivery(…, round_kind="secondary")`: skip the анкета pack (design §4.9; the
  checklist/`📋` is naturally the subset — `cs.slots` holds only filled slots).
- `GroupSender.send_photo` gains `reply_parameters: ReplyParameters | None = None`
  (PROVEN absent 2026-07-15) — pass through to `bot.send_photo`. `send_message` already has it.
- **Mock parity (testing.md MANDATORY):** the mock's `handle_send_photo` + send_message store
  `reply_parameters.message_id` as `reply_to_message` on the StoredMessage; add a mock-feature
  test; run `/mock-sync` (T16 records the result).

**TDD steps:**
- [ ] 1. Failing tests: `dispatch_one` on a retake send writes
  `round_kind == "secondary"`; secondary `open_case_surface` posts captions ending with the
  stored tail and replies to the previous round's ids (mock GroupSender records
  `reply_parameters`); `compose_delivery(round_kind="secondary")` has no анкета message;
  `record_round(kind="secondary")` persists `CaseRound.kind == RoundKind.SECONDARY`; the four
  kind buttons present on the new topic card.
- [ ] 2. Run → FAIL (`TypeError: unexpected keyword argument 'round_kind'` — proven absent).
- [ ] 3. Implement. 4. Run + mock-feature test → PASS.
- [ ] 5. Commit → `feat(ф6 T9): secondary rounds — imprint, reply chain, subset delivery`

**DoD:** the §4.8-2 card picture reproduces: `🤰 … · 15 июля · 🤒🧪 Лечение`, reply arrow to
round 1, kind buttons back, `📋` = subset, no анкета resend.
**Risk/rollback:** `round_kind` defaults keep every existing caller primary; revert commit.

---

### Task 10 — topic rebuild: re-post ALL rounds' cards + verdicts, re-pin

**Files:**
- Modify: `apps/doctor/repositories/case_repo.py` (`verdicts_committed(case_id) ->
  list[CommittedVerdict]` — the list variant of `latest_verdict_committed`, ordered by round),
  `apps/doctor/services/board_service.py::ensure_topic` (+ `_heal_verdict` untouched)
- Test: extend `tests/apps/doctor/services/test_board_service.py` (rebuild cases)

**Mechanics (design §4.9 rebuild; parent §4.8-7):** in `ensure_topic`'s rebuild arm
(board_service.py:296-314), replace the single-anchor + flat-file walk with a per-round walk:
for each `rnd` in `snapshot.rounds`: post that round's card via `_post_anchor` with
`rnd=rnd`, `committed=has_verdict_committed(case_id, rnd.no)` and (secondary) the PREVIOUS
round's committed tail appended to the caption (same rule as T9; the LATEST round's card is the
one live keyboard — earlier rounds pass `committed=True` so kind buttons never resurrect);
then its `file_refs` via `_resend_file`; then, if a `CommittedVerdict` exists for `rnd.no`
(from `verdicts_committed`), post its `text` + pin it (degrade set `_DEGRADE_ERRORS` on the
pin, `doctor_verdict_pin_failed`). Keep `_heal_verdict` as the final belt (it no-ops when the
walk already recorded `verdict_message_id`; note: update the latest round's
`verdict_message_id` on the snapshot exactly as `_heal_verdict._record` does, for the latest
round only — earlier rounds' ids stay historical). Reply-chain the re-posted cards to each
other in walk order.

**TDD steps:**
- [ ] 1. Failing test: a 2-round decided case rebuild posts 2 cards + files + 2 verdict
  messages + pins (assert via the recorded sender calls), earlier card has `committed=True`
  keyboard.
- [ ] 2. Run → FAIL. 3. Implement. 4. Run board-service tests → PASS.
- [ ] 5. Commit → `feat(ф6 T10): full-history topic rebuild (all rounds, verdicts, pins)`

**DoD:** the §4.8-7 recreate wording holds: full history up to deletion, re-pinned.
**Risk/rollback:** rebuild-path only (rare); the old single-anchor path is a strict subset —
revert commit.

---

### Task 11 — 🧪 plan-step launch: `send_to_lab(plan_step)` + brain duty

**Files:**
- Modify: `apps/potential/mcp_producer_tools.py` (`_run_send_to_lab` + its schema),
  `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md` (step-mark duty + gates-line
  reading — additive, English)
- Test: extend `tests/apps/potential/test_mcp_producer_tools.py`

**Mechanics (design §4.10-🧪, F-Z8a):** schema gains optional
`plan_step: {"type": "integer", "description": "the doctor-plan step NUMBER from your STATE
list this send executes — pass it when launching from the plan; never an id"}` (PROVEN absent).
In `_run_send_to_lab`, after the seatbelts: when `plan_step` parses to a positive int, resolve
the girl's latest `DOCTOR_VERDICT` event id IN CODE (max event id over `card.events` with
`event_type == EventType.DOCTOR_VERDICT` — the card is already fetched at line 377) and add
`"verdict_event_id": vid, "plan_step": n` to the SENT_TO_LAB payload (additive keys). No
verdict on file → ignore the arg with `logger.info("producer_tool_plan_step_ignored", …)` —
never refuse (the send itself is valid). Brain: `8-producer.md` gains one rule block — when
the manager launches a re-take/analysis from the doctor's plan, pass `plan_step` = the number
from YOUR STATE list; and READ the `dif/flight` gates line to refuse blocked asks early
(pointer to the existing refuse-early pattern). Wording at Execute via `dev-ai-brain`.

**TDD steps:**
- [ ] 1. Failing test: `send_to_lab` with `plan_step=2` writes payload
  `verdict_event_id == <latest verdict id>` and `plan_step == 2`; without a verdict on file the
  keys are absent; the T1 fold then reports the step started (integration assert reusing
  `compute_verdict_plan`).
- [ ] 2. Run → FAIL. 3. Implement. 4. Run → PASS.
- [ ] 5. Commit → `feat(ф6 T11): send_to_lab plan_step stamp (code-resolved id)`

**DoD:** a brain-passed number becomes a code-stamped `{verdict_event_id, plan_step}`; the hint
drops the step.
**Risk/rollback:** optional arg, additive payload; revert commit.

---

### Task 12 — 🤒 conveyor treatment entry (GRILL-9 — unblocks the cure-first loop)

**Files:**
- Modify: `apps/potential/features/potential_pipeline/handlers/track_b/submenu_handler.py`
  (`on_treatment_stage` conveyor branch),
  `…/track_b/verdict_treatment_flow.py` (`enter_conveyor_treatment` + `stage2_calendar_step`
  branch), `apps/potential/services/analysis_service.py` +
  `apps/potential/services/protocols.py` (`record_conveyor_treatment` on
  `AnalysisVerdictRecorder`)
- Test: create
  `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_conveyor_treatment.py`
  + extend `tests/apps/potential/services/test_analysis_service.py`

**Mechanics (design §4.10-🤒):**
- `on_treatment_stage` (submenu_handler.py:279-290): BEFORE the `popup_treatment_not_active`
  arm — `if card.treatment.kind in _ENTRY_KINDS and (step := _first_pending_treatment_step(
  card.verdict_plan)) is not None:` → `await enter_conveyor_treatment(cb, state, contact_id,
  card=card, step=step)`; log `treatment_conveyor_entered`. Helper
  `_first_pending_treatment_step(plan)` = first `remaining()` step with
  `step == "treatment"`, else None. The «не активно» popup remains for girls with no pending
  🤒 step (PROVEN: today the popup is unconditional for `_ENTRY_KINDS`).
- `enter_conveyor_treatment` (in verdict_treatment_flow.py): resolve the verdict event id IN
  CODE — the latest `DOCTOR_VERDICT` id in `card.events` (F-Z8a; no brain in this UI path);
  seed FSM exactly as the generic entry does (text_input_llm.py:180-193 —
  `contact_id`, `entry_msg_id=cb.message.message_id`, state
  `VerdictTreatmentSG.waiting_input`) plus `conveyor_mode=True`,
  `conveyor_verdict_event_id=vid`, `conveyor_plan_step=step.order`; edit the message to the
  same prompt the generic entry shows (`ActionPrompts.treatment_describe_text()` + cancel
  keyboard — reuse the flow's `screen_builder`/prompt plumbing, copy the `_on_entry` body
  shape).
- `stage2_calendar_step` (verdict_treatment_flow.py:265-288): read `conveyor_mode` from FSM
  FIRST; when set → skip the `card.doctor_1st.scheduled_event_id` requirement and call
  `recorder.record_conveyor_treatment(contact_id=…, telegram_id=…,
  verdict_event_id=…, plan_step=…, original_lang=…, normalized_by_llm=…,
  treatment_end_date=…, full_ru=…, full_uz=…)`; legacy path untouched.
- `AnalysisService.record_conveyor_treatment`: ONE
  `ACTION_SCHEDULED{kind:"treatment", full_ru, full_uz, end_date, original_lang,
  normalized_by_llm, verdict_event_id, plan_step}` append (NO `ANALYSIS_RESULT` pair — the
  legacy pair at analysis_service.py:136-165 is the thing GRILL-9 forbids reusing); log
  `analysis_conveyor_treatment_recorded`. `compute_treatment` activates on
  `ACTION_SCHEDULED(kind=treatment)` regardless of extra keys (verify with a test).

**TDD steps:**
- [ ] 1. Failing tests: service — `record_conveyor_treatment` writes exactly one event with the
  stamps and `compute_treatment` goes ACTIVE + `compute_verdict_plan` marks the step started;
  handler — a cure-first girl's 🤒 click enters the flow (state set) instead of the popup; a
  no-plan girl still gets the popup; stage2 in conveyor mode records without
  `scheduled_event_id`.
- [ ] 2. Run → FAIL. 3. Implement. 4. Run + the cancel-handler drift-lock
  (`test_cancel_handlers_have_state_filter.py`) → PASS.
- [ ] 5. Commit → `feat(ф6 T12): conveyor treatment entry — cure-first loop unblocked`

**DoD:** the §4.3-F walkthrough step 1 works for a conveyor girl: 🤒 → type prescription →
date → `🟡 🤒` live line, hint holds only 🧪.
**Risk/rollback:** legacy SAVE untouched (branch guarded by the FSM flag); revert commit.

---

### Task 13 — CALENDAR strip + FACTS-weekday seatbelt (probe 7 → GREEN)

**Files:**
- Create: `apps/potential/common/calendar_strip.py`
- Modify: `…/track_b/producer_dialog.py` (`_first_turn_prompt` + `on_dialog_input` stores
  `last_input_text` + `on_confirm` seatbelt), `apps/potential/flows/text_input_cli.py`
  (`_build_normalizer_prompt` first-input branch), `.claude/rules/timezone.md` (registry row —
  applied-sync, standing exception 2), `ai/surfaces/potential-normalizer/.claude/rules/`
  date rule (the ф1-rewritten block in `8-producer.md:24-37` becomes a strip LOOKUP rule),
  `docs/system/apps/potential/normalizer/potential-normalizer-lifecycle.md` (spec row —
  or in T16 with the rest of the sync; executor's call, one place only)
- Test: `tests/apps/potential/common/test_calendar_strip.py` (new; `tests/apps/potential/common/`
  is created by this task if absent — add `__init__.py`) + a seatbelt handler test beside the
  existing producer-dialog tests (`grep -rl "on_confirm" tests/apps/potential | head` to pick
  the module; if none exists, create
  `tests/apps/potential/features/potential_pipeline/handlers/track_b/test_weekday_seatbelt.py`)

**Interfaces — produces:**

```python
# apps/potential/common/calendar_strip.py (pure; clock = business_today())
def calendar_strip(today: date | None = None) -> str
def weekday_mismatch(input_text: str, iso_date: str) -> str | None
    # None = no RU weekday word in input OR it matches the date's weekday;
    # else a short EN directive naming the clash (brain-facing)
```

Strip format — EXACT (design §4.12, two weeks, RU abbreviations; `\n` + 10 spaces of alignment
as in the parent example):

```
TODAY: 2026-07-13 (понедельник)
CALENDAR: эта неделя — пн 13 · вт 14 · ср 15 · чт 16 · пт 17 · сб 18 · вс 19
          следующая — пн 20 · вт 21 · ср 22 · чт 23 · пт 24 · сб 25 · вс 26
```

Weekday word list beside the composer: full RU names + common inflections + abbreviations
(`понедельник|пн`, `вторник|вт`, `сред(а|у)|ср`, `четверг|чт`, `пятниц(а|у|е)|пт`,
`суббот(а|у|е)|сб`, `воскресень(е|я)|вс`) — regex, case-insensitive, word-boundary.

**Wiring:**
- `producer_dialog._first_turn_prompt` (line 190-202): replace the bare
  `f"TODAY: {business_today().isoformat()}\n"` with `f"{calendar_strip()}\n"`.
- `text_input_cli._build_normalizer_prompt` (line 65-87): the FIRST-input branch
  (`not last_normalized`) inserts `calendar_strip()` as its own line before `INPUT:`; the
  corrections branch stays lean.
- Seatbelt (Clarify 5): `on_dialog_input` stores `last_input_text=msg.text` via
  `state.update_data`; `on_confirm` (producer_dialog.py:353), right after reading `data` and
  BEFORE the toast: parse `data["confirm_facts"]` (JSON, `appointment_date` key — absent/broken
  → skip the belt); `directive = weekday_mismatch(str(data.get("last_input_text") or ""),
  iso_date)`; on a directive → `logger.info("facts_weekday_refused", …)`, answer the press with
  `FlowPrompts.brain_doing()` toast, strip the keyboard, and `await feed_input(deps,
  prompt=f"SEATBELT: {directive}", tool_context=<non-confirmed tool_context>,
  log_extra=log_extra)`; return WITHOUT running `confirm_turn` (the brain re-asks; one extra
  confirm turn on false positives — accepted G6).
- Brain date rule: the counting instructions (8-producer.md:26-37) become «read the date off
  the CALENDAR strip — a named weekday is a LOOKUP, never arithmetic; verify the weekday you
  print is the row you read» (English; via `dev-ai-brain`; the ф1 belt/probe re-run rides this
  task's acceptance).
- `timezone.md` gains the registry row (Calendar strip composer | Asia/Tashkent |
  `business_today()` via `apps/potential/common/calendar_strip.py` | brain STATE date lookup) —
  applied-sync, listed in the hand-off's owner block.

**TDD steps:**
- [ ] 1. Failing tests: `calendar_strip(date(2026, 7, 13))` returns the exact 3-line string
  above; a mid-week today starts the strip on ITS week's Monday; `weekday_mismatch("отправь её
  в эту пятницу", "2026-07-18")` names the clash (18-е — суббота); matching Friday → None; no
  weekday word → None; «не в пятницу, а в субботу» against a Saturday date → a directive (the
  known false positive, pinned as accepted).
- [ ] 2. Run → FAIL (new module). 3. Implement + wire. 4. Run + producer handler tests → PASS.
- [ ] 5. **Live acceptance (Execute, evidence in the hand-off):** stand up the dev bot, run ф1
  probe 7 (`others/acceptance/conveyor-2/sweep/`, probes.py:505) — record RED before the brain
  rule edit (design-recorded) and GREEN after; probe asserts `[[FACTS]]` date AND the printed
  weekday.
- [ ] 6. Commit → `feat(ф6 T13): calendar strip + weekday seatbelt (probe 7 green)`

**DoD:** probe 7 GREEN on the live stand; seatbelt refuses a mismatched commit
deterministically.
**Risk/rollback:** prompt-only + one guarded handler branch; revert commit.

---

### Task 14 — ОЖИДАЕТСЯ line: doctor STATE + lab prompt + capture context

**Files:**
- Create: `apps/doctor/services/expected_line.py`, `apps/lab/services/expected_line.py`
- Modify: `libs/doctor_link/__init__.py` (`CaseBrainFacts.plan_remaining_ru`, defaulted),
  `apps/potential/adapters/doctor_history.py` (fill it from `compute_verdict_plan`),
  `apps/doctor/services/verdict_context.py` (append to `build_verdict_state`),
  `apps/doctor/services/dialog_service.py` (new
  `expected_line_for(topic: TopicCase) -> str` — snapshot + facts → the composed line, so the
  runner can store it), `apps/doctor/features/dialog/runner.py` (`_deps` context gains
  `expected`; composed on the first turn, stashed in FSM `expected_line`),
  `apps/lab/features/dialog/runner.py` (first-turn prompt + `_deps` context)
- Test: `tests/apps/doctor/services/test_expected_line.py`,
  `tests/apps/lab/services/test_expected_line.py` (new)

**Interfaces — produces:**

```python
# apps/doctor/services/expected_line.py (pure)
def build_expected_line(
    *, snapshot: DoctorCaseSnapshot, plan_remaining_ru: tuple[str, ...],
) -> str   # "ОЖИДАЕТСЯ: раунд 1 (primary) · выбран тип — ждём подтверждения…"

# apps/lab/services/expected_line.py (pure)
def build_expected_line(
    *, empty_slot_labels: tuple[str, ...], last_file_age_s: int | None,
) -> str   # "ОЖИДАЕТСЯ: пусто ещё 3 слота: … · последний файл 1 мин назад —
           #  похоже, идёт пачка"
```

Contents (design §4.11, from what exists NOW): doctor — round no/kind (from `latest_round`),
`chosen_kind` set → «выбран тип — ждём подтверждения основания», remaining plan-step texts,
«ждём вердикт» when none. The plan texts cross the boundary through the EXISTING
`CaseHistoryReader` port: `CaseBrainFacts` (libs/doctor_link/__init__.py:137) gains
`plan_remaining_ru: tuple[str, ...] = ()` (additive, defaulted), filled by
`AdvisorCaseHistoryReader.case_brain_facts` (apps/potential/adapters/doctor_history.py) from
`compute_verdict_plan(events).remaining()` — `f"{'🤒' if s.step == 'treatment' else '🧪'} "
f"{s.text_ru}"` per step; `dialog_service._first_turn_prompt` already holds `facts` and passes
them through; lab — empty slots
(«пусто ещё N слотов: …» from the send snapshot's unfilled labels) · «последний файл N мин
назад — похоже, идёт пачка» when the last `analysis_slotted` is < 10 min old (threshold
constant `_BATCH_HEURISTIC_S = 600`). One line, ` · `-joined, `ОЖИДАЕТСЯ: ` prefix; empty
parts → the line is omitted entirely (return `""`).
Wiring: doctor — `build_verdict_state` appends the line (before `сегодня …`);
`runner._deps(…)` context dict gains `"expected": <the composed line>` (composed once on the
first turn — pass it into `_deps` from the runner where `first_turn` is known; later turns pass
the same stored FSM value or "" — store in FSM `expected_line` on first turn). Lab — the
runner composes it where `place` is built (runner.py:180-197; the send snapshot is at hand),
joins `_first_turn_prompt` output as its own line, and adds to `capture context` (runner.py:135).
Staleness: first-turn-only like all of STATE (accepted G8).

**TDD steps:**
- [ ] 1. Failing tests: exact strings for (round 2 secondary + chosen kind) and (2 empty slots
  + fresh file) cases; empty inputs → `""`.
- [ ] 2. Run → FAIL (new modules). 3. Implement + wire. 4. Run doctor+lab test dirs → PASS.
- [ ] 5. Commit → `feat(ф6 T14): ОЖИДАЕТСЯ composers (doctor STATE + lab prompt + capture)`

**DoD:** first-turn doctor STATE and lab prompt carry the line; `brain_dialogs.context`
contains `expected` for new dialogs (assert via the recorder meta in a runner test).
**Risk/rollback:** prompt-only additive; revert commit.

---

### Task 15 — stale-✅ honesty (variant А, owner 2026-07-15)

**Files:**
- Modify: `libs/flows/topic_turns.py` (`try_begin_exclusive` + `SYNTHETIC_CONFIRM_PRESS`),
  `apps/doctor/features/dialog/handlers.py` (`_run_doctor_confirm`),
  `apps/lab/features/dialog/handlers.py` (`on_lab_confirm`),
  `apps/doctor/features/dialog/runner.py` (drop-guard),
  `apps/doctor/features/dialog/templates.py` + `apps/lab/features/dialog/templates.py`
  (honest toast), `.claude/skills/dry/cards-libs.md` (`libs.flows.topic_turns` card — same
  commit, standing exception 3), brains: `ai/surfaces/doctor-operator/.claude/rules/1-verdict.md`
  + the lab brain's dialog rules (one additive line each)
- Test: extend `tests/libs/flows/test_topic_turns.py`,
  `tests/apps/doctor/features/dialog/test_confirm_commit.py` +
  `tests/apps/doctor/features/dialog/test_runner.py` +
  `tests/apps/lab/features/dialog/test_lab_dialog.py`

**Interfaces — produces:**

```python
# libs/flows/topic_turns.py
SYNTHETIC_CONFIRM_PRESS = "[нажал ✅ на предыдущем экране подтверждения]"

class TopicTurnConductor:
    async def try_begin_exclusive(self, key: TopicKey) -> bool:
        """True = the topic lock is free AND its queue is empty — a ✅ press
        may run clean; False = stale (buffered lines or a turn in flight)."""
```

**Handler flow (both surfaces; design §4.13 — pre-check FIRST, before ANY toast):**
1. (doctor only) the D5 rights gate stays first (handlers.py:233-243).
2. `clean = await conductor.try_begin_exclusive(key)`.
3. `clean` → exactly today's behaviour: flash the brain toast (`_flash_toast` /
   the lab's flow), `submit_exclusive(key, _confirm_body)` (its internal `queue.size` check
   stays as the belt for the TOCTOU window — both stale exits below then fire).
4. NOT clean (or `submit_exclusive` returned False): honest toast — doctor RU verbatim
   `Пришли новые сообщения — покажу обновлённое подтверждение` (hard-RU surface), lab the same
   text via `_t(ru=…, uz=<mirror>)`; strip the pressed keyboard
   (`edit_message_reply_markup(None)`, suppress `TelegramBadRequest`); ENQUEUE the synthetic
   line `TopicLine(message_id=cb.message.message_id, from_id=cb.from_user.id,
   text=SYNTHETIC_CONFIRM_PRESS, surface=…, ts=now_tashkent().isoformat())` via
   `conductor.submit(key, line)`; log `topic_confirm_skipped_stale` +
   `synthetic_confirm_line_enqueued`.
5. Doctor runner drop-guard (runner.py batch loop): before composing, filter out lines with
   `text == SYNTHETIC_CONFIRM_PRESS` when
   `await case_repo.has_verdict_committed(case.id, latest_round(snapshot).no)` — log
   `synthetic_confirm_line_dropped` (INFO); a DROPPED-only batch returns
   `TurnOutcome.DROPPED` (no human line is lost — the line is code-made). Lab: no guard.
6. Brains: one additive English rule line each — «a bracketed
   `[нажал ✅ …]` INPUT line means that person already agreed on the previous confirm; fold the
   newer lines in and RE-PRESENT the confirm first». Belt rides T16.

**TDD steps:**
- [ ] 1. Failing tests: `try_begin_exclusive` False when the lock is held / queue non-empty,
  True otherwise (PROVEN absent today — `hasattr == False`); doctor handler stale press →
  keyboard stripped + synthetic line in the queue + no model turn; clean press → behaviour
  identical to today's test expectations; runner drops the synthetic line post-commit and
  keeps it pre-commit; lab stale press mirrors.
- [ ] 2. Run → FAIL. 3. Implement (+ dry card update in the SAME commit). 4. Run
  `pytest tests/libs/flows tests/apps/doctor/features tests/apps/lab/features -q` +
  `pytest tests/tooling/dry tests/test_conductor_wiring_drift.py` → PASS.
- [ ] 5. Commit → `feat(ф6 T15): honest stale-✅ — try_begin_exclusive + press-as-input`

**DoD:** a stale ✅ gets the honest toast, its intent survives as a batch context line, and a
post-commit ghost re-confirm is impossible; the microsecond optimistic-toast window is the
accepted §5-G4 residual.
**Risk/rollback:** `submit_exclusive` unchanged (composition preserved); revert commit.

---

### Task 16 — readers-checklist verification, knowledge sync, full gate (LAST)

**Files:**
- Create: `tests/apps/potential/services/test_f6_readers_checklist.py`
- Modify (docs): `docs/system/apps/potential/track-b.md` (plan hints, rounds, conveyor
  treatment entry), `docs/system/apps/potential/track-d.md` (ConduitGates + toasts),
  `docs/system/apps/doctor/verdict.md` (donor tool, stale-✅ variant А, motivation on card),
  `docs/system/apps/doctor/core.md` (forward, duty-scoped marks, secondary rounds, rebuild,
  supplement no longer None), `docs/system/libs/flows/topic-turns.md` (`try_begin_exclusive` +
  synthetic line), `docs/system/apps/potential/normalizer/potential-normalizer-lifecycle.md`
  (strip + seatbelt, unless already done in T13 — one place only),
  `docs/system/apps/potential/logging-events.md` + `docs/system/apps/doctor/logging-events.md`
  (new events from Norms; verified paths — `docs/potential/logging-events.md` does NOT exist),
  QA manager skills
  `ai/surfaces/qa-assistant/potential/skills/potential-track-b-conveyor/SKILL.md` +
  `ai/surfaces/qa-assistant/potential/skills/potential-track-d/SKILL.md`
  (gates wording + plan hints; UZ strings verbatim from code)
- Test: full suite

**Steps:**
- [ ] 1. Readers-checklist tests (design §4.14; write first, they should PASS — these pin
  tolerance, they are NOT expected red): every `candidate_events` consumer survives the new
  payload keys — feed events carrying `verdict_event_id`/`plan_step`/duty-scoped marks through
  `fold_card_states`, `AdvisorContextBuilder.build_advisor_context` (all three scopes), and
  `apps/potential/services/report/detailed_rows.py` + `summary_tables.py` entry points; assert
  no raise and unchanged outputs vs the same events without the keys. If any reader crashes —
  that is a REAL finding: fix it in this task.
- [ ] 2. Knowledge sync — invoke the doc skills explicitly (NEVER from memory):
  `dev-system-spec` for each spec file listed above; `dev-manager-skill` for the two QA skills
  (bilingual, UZ from code — `feedback_skills_bilingual_ru_uz`); `dev-ai-brain` for the brain
  edits shipped in T7/T11/T13/T15 (verify the pack: byte-exact marker sync + the §4.23-D belt —
  re-run the belt probes over the edited brains on the live stand, record results).
- [ ] 3. `/mock-sync` (T9 added mock surface) — record its output.
- [ ] 4. Full canonical gate: `pytest tests/` (expect ~6750+, all green; the count grows with
  this phase's new tests) + `/lint` (ruff + mypy clean).
- [ ] 5. Commit → `docs(ф6 T16): knowledge sync + readers-checklist verification`

**DoD:** every spec/skill/registry names the shipped behaviour; full suite + lint green;
zero new event types proven by the checklist tests.
**Risk/rollback:** docs + tests only.

---

## Spec-coverage map (design § → task)

| Design section | Task(s) |
|---|---|
| §4.1 remaining-plan fold | T1 |
| §4.2 card render (plan/reject expandables, hide-rule parity) | T2 |
| §4.3 list render (hint, retake bold, idle) | T3 |
| §4.4 ConduitGates (+ §4.4-4 full_stop, arming, rare chain) | T4 (consumers T5/T6) |
| §4.5 toast texts + selection | T5 |
| §4.6 donor-try tool + brain | T7 |
| §4.7 forward + duty-scoped marks + sweep (GRILL-2) | T8 |
| §4.8 doctor-2 outcomes render | T2/T3/T4 (no new mechanics — pinned by their tests) |
| §4.9 rounds 2+ (secondary, reply chain, pins, rebuild) | T9, T10 |
| §4.10 plan-step linkage (STATE list, 🧪, 🤒/GRILL-9, brain duty) | T6, T11, T12 |
| §4.11 ОЖИДАЕТСЯ | T14 |
| §4.12 calendar strip + seatbelt + probe 7 | T13 |
| §4.13 stale-✅ variant А | T15 |
| §4.14 readers checklist | T16 |
| §4.15 knowledge sync | T16 |
| §4.16 logging | Norms table + per-task events; registries in T16 |
| Design §2 option calls 1–7 | T4 · T9 · T11/T12 · T7 · T14 · T13 · T15 (in that order) |
| Grill G1/G4/G6/G8 accepted residuals | recorded in the hand-off's NOT-DONE (no task — accepted) |

No orphan requirement; no orphan task.

## Out of scope (from design §7 — the executor must NOT touch)

ф7+ (`doctor_message`, 💬 badges, inbox, media routing, `read_case_file`, deliveries map,
messaging standard) · ф8/ф9 (triage, shelf, program questions incl. the §4.1-7 pure-donor
surrogacy ask, repeat entries) · Конвейер-3 treatment execution (pre-filled UX, purchase
control) · deployment/`main` merges · the ф5-owed live doctor-flow acceptance (owner-run).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §4.x/§2 decision maps to a task (see the coverage
  table); signatures cross-checked across tasks (`plan_hint_texts` T2↔T3,
  `conduit_gates_for_card` T4↔T5/T6, `compute_verdict_plan` T1↔T11/T12/T14,
  `fire_forward` T7↔T8, `try_begin_exclusive` T15, `plan_remaining_ru` T14 both blocks);
  terminology matches the design + code (fold/gates/strip/expected names per the dry glossary).
- [x] COMPLETENESS: PASS — the spec-coverage map has no orphan design section and no orphan
  task; every branch/error path has a home (forward stuck → ERROR sweep; sink failure → f&f
  done-callback ERROR; seatbelt false positive → accepted G6 with a pinned test; drop-guard
  logging); Clarify log closes all 14 ambiguities, none left open, zero owner questions.
- [x] GRANULARITY: PASS — 16 tasks (== the ≤16 owner cap, no re-slice), each with its own
  red→green cycle, test files, commit, and rejectable deliverable; no mega-task (T8 is the
  largest and still one seam: the forward + its idempotency + its sweep).
- [x] DEPENDENCY: PASS — the graph is topologically valid (T8 explicitly built before T7 and
  stated in both places); `[P]` tasks (T11, T13, T14, T15) touch disjoint files; no migrations
  → no two-deploy split needed.
- [x] TESTABILITY: PASS — every task names exact test files, a run command, and the expected
  FAIL/PASS; core failing fixtures are written out in full for T1/T4; the rest specify exact
  asserted strings/payload keys.
- [x] FRESH-EXECUTOR: PASS — read-first list, file:line anchors for every hook point
  (sink :31, `_already_sent` :252, `on_confirm` :353, submenu :279-290, stage2 :265-288,
  `_first_turn_prompt` :190-202, rebuild :296-314, record_round :762), verbatim owner texts
  inlined, no "locate later" placeholders (placeholder grep clean).
- [x] SAFETY: PASS — per-task risk/rollback (all additive/defaulted; revert-commit rollback);
  no irreversible action; no deploy; pathspec-only commits mandated (parallel session's dirty
  files named in Global constraints).
- [x] RELOCATIONS: N/A — the phase moves/renames NO file (repo-wide: only creates + in-place
  edits).
- [x] OBSERVABILITY: PASS — Norms names every new event with ids
  (`doctor_forward_*`, `doctor_tool_donor_answer_*`, `facts_weekday_refused`,
  `synthetic_confirm_line_*`, `treatment_conveyor_entered`,
  `analysis_conveyor_treatment_recorded`, `producer_tool_plan_step_ignored`, `cause` on
  `action_blocked_popup`), INFO on prod, flow_run_id bound (forward mirrors
  `bound_contextvars` in `_dispatch_one_locked`); registries synced in T16.
- [x] ERROR-SURFACING: PASS — forward failures ride the f&f done-callback →
  `doctor_forward_failed` ERROR → error topic; stuck > 1 h → `doctor_forward_stuck` ERROR;
  pin/repaint degrades log ERROR (existing `_DEGRADE_ERRORS` pattern); gate refusals and the
  honest stale toast are user-visible (no dead silence anywhere).
- [x] GROUND-TRUTH: PASS — External-API ledger filled (aiogram 3.29.1 probed installed +
  context7 for `ReplyParameters`; no other new surface); internal facts read at Plan time with
  file:line (e.g. `is_retake` write mcp_producer_tools.py:457, FACTS stash brain_dialog.py:605,
  `RoundKind.SECONDARY` exists enums.py:40, `merge_context` repo.py:72, `feed_input`
  brain_dialog.py:387, `ContactPotentialRepository.set_program_type`
  contact_potential_repo.py:108); no unverifiable-at-Plan deferrals.
- [x] CROSS-REFS: PASS — after final numbering, grepped every `Clarify N` (2 refs, both
  resolve), task refs (T7⇄T8 ordering stated identically in the graph and both task headers),
  §-refs point at the design/parent; no stale pointer.
- [x] RED-FIXTURES: PASS — proven by RUNNING probes against live code 2026-07-15:
  `is_donor_rejected(conveyor d2 reject) == False` · `effective_program == "surrogate_donor"`
  (T4 fixture red) · `send_photo` reply_parameters absent (T9) · `try_begin_exclusive` absent
  (T15) · `dispatch_case` round_kind absent (T9) · `_already_sent` duty-less (T8) ·
  send_to_lab `plan_step` absent (T11); new-module fixtures (T1/T7/T13/T14) are
  ImportError-exempt; probe 7 RED recorded by ф1 (re-run live at T13).
- [x] PATH-PIN: PASS — scripted sweep over all 117 cited paths: every path exists or is in the
  21 explicitly-created set; the only non-file citations are brace-group shorthands in the
  read-first list (each member verified read this session) and one deliberate negative
  (`docs/potential/logging-events.md` does NOT exist — noted so the executor uses the real
  registry paths).
- [x] BLAST-GREP: PASS — enumerated construction/caller sites for every signature change:
  `CandidateRow(` ×2 (fold.py:194 + filter_counts_service.py:79 — default absorbs),
  `PotentialCardData(` ×1, `dispatch_case` impl+callers+3 test files, line-builder callers ×2
  files (track_line.py + flow_screen.py — the missed one was ADDED to T2),
  `compose_delivery` ×1 caller, `_is_doctor_rejected` ×8 sites (T5 lists all),
  `EventCandidateDoctorSink(` provider + test file; hardcoded counts: none invalidated (0
  migrations, fresh-DB count 39 untouched); ban-/scope-lists: `test_card_no_fsm_read` `_SCOPE`
  unaffected (no new FSM contact_id read in dispatchers), cancel-handler drift-lock run in T12.
- [x] REUSE-CATALOG: PASS — the §3 catalog line names the shards read
  (`SKILL.md`, `cards-lab.md`, `cards-libs.md`, registry, doctor symbols full + targeted
  potential/libs/lab scans), the nearest components and the extend-vs-build verdicts; probe
  re-run on the Plan's own slices 2026-07-15 (families in area: 0).
