# conveyor-2-verdict (ф5) — implementation plan

**Goal:** the doctor pronounces — verdict-kind buttons + doctor brain interrogation in the girl's
topic, `record_response` with hard code invariants, the `doctor_verdict` event with motivation +
evidence, the pinned normalized verdict, and the manager card's bare 🟢/🔴 close of the blue line.

**Architecture:** fill sockets in the shipped ф4 doctor conduit — a new LLM surface
(`DOCTOR_OPERATOR`, RU, memory-less) driven through the existing `libs/flows/brain_dialog` engine
(one additive marker: `[[SILENT:]]`), a confirm-gated MCP tool (`record_response`) that writes the
`doctor_verdict` candidate event through a new reverse port (`CandidateDoctorSink`), and additive
fold/reader branches on the potential side. No DB migration; no new subsystems.

**Tech stack:** Python 3.13 · aiogram 3.x · Dishka · asyncpg · structlog · Claude Code CLI
subprocess via `ClaudeProcessManager` (no `anthropic` SDK).

**Executor:** the `dev-execute` stage (fresh session, main context — subagents forbidden).
Design of record: `docs/development/plans/2026-07-14-conveyor-2-verdict-design.md` (ф5 spec) +
parent `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` §4.7/§4.16-B/§4.13/§4.23-G.
Read both BEFORE Task 1. Rules to read: `.claude/rules/handlers.md` + `handlers-potential.md` +
`middleware.md` + `logging.md` + `error-handling.md` + `templates.md` + `timezone.md` +
`dependency-injection.md` + `testing.md`.

## Global constraints

- Task budget: 15 tasks (≤ 16 ceiling — holds).
- **ф5 scope wall:** NO batching / FIFO / dialog-state re-key / rebuild-before-send (ф5а); NO
  gates, plan expandables, rounds 2+, reject branching/forward, supplement writer (ф6); NO
  `doctor_message` / badges / `read_case_file` / media routing (ф7). Speaker attribution + silent
  pass are the ONLY §4.18-A items in ф5 (A1 + A5).
- No DB migration — JSONB/text rides existing columns (parent §4.10 extension principle).
- No cross-project imports: `apps/doctor` ↔ `apps/potential` talk ONLY through `libs/doctor_link`
  (drift-locked by `tests/libs/doctor_link/test_port_boundary.py`).
- Every doctor-side render entrypoint calls `force_ru()` (ф4 Grill-1).
- Every user-facing string via `_t(ru, uz)` in a `templates.py` (UZ mirror dormant — doctor group
  renders hard-RU).
- Verdict kinds are 3-valued (`approved`/`cure_first`/`rejected`); the 4 buttons' first two merge
  into `approved` at the event (LOCKED).
- Brain verbatim TEXT at Execute; LOGIC is pinned per file in design §4.2 — do NOT improvise
  logic (invoke `dev-ai-brain` before writing the files).
- FSM keying stays `USER_IN_TOPIC` (G1 ACCEPTED for ф5 — document in code, do not "fix").
- Line length ≤ 88 cols in all code (ruff E501).
- Test command for any done/green claim: `pytest tests/` (full suite). Tight loops may narrow to
  `pytest tests/apps/doctor tests/apps/potential tests/libs` while developing.
- Commits: one per task, pre-authorized (dev-cycle own commits). Message prefix `feat(ф5): …` /
  `test(ф5): …`.

## Skill audit trail (§2)

- READ `python-idioms` — every code line (guards, StrEnum, comprehensions, walrus-free clarity).
- READ `error-handling-patterns` — handler matrix, narrow catches, log-or-raise, no bare except.
- READ `structured-logging` — event naming, contextvars, capture_logs testing.
- READ `python-testing-strategies` — AAA, AsyncMock at boundaries, factory fixtures, Dishka
  TestProvider.
- READ `python-layered-architecture` — port placement (Protocol with the consumer), adapters.
- READ `python-design-patterns` — StrEnum state machine, dict dispatch, Protocol over ABC.
- READ `async-python-patterns` — fire-and-forget supervision (engine-owned here), no new tasks.
- READ `telegram-features` — callback flags order, colored buttons (style=), 64-byte callback
  budget, forum topics, error matrix (`message is not modified` at DEBUG).
- READ `postgres-patterns` — `$1` params, JSONB payload additive keys, no loops.
- READ `test-quality` — invariants 1–7 are complex business rules → refusal matrix parametrized.
- SKIP `redis-patterns` — proof: no new Redis keys/state; FSM rides the existing aiogram
  RedisStorage; `chosen_kind` persists in the Postgres snapshot.
- SKIP `fastapi-patterns` — proof: no `api/` route touched (grep: change list has none).
- SKIP `python-performance` — proof: no hot path; new folds are the same O(n) event walks as the
  existing branches; ≤500ms UI rule met by the engine's existing background turn.
- SKIP `docker-patterns` / `docker-networking-images` — proof: no deployment/compose change.
- Execute-time audit skills (`tighten-types`, `try-except`) run at Execute per `dev-execute`.
- `superpowers:writing-plans` — invoked for this document's task structure.
- Knowledge-sync skills named in Task 15: `dev-system-spec` · `dev-manager-skill` · `dev-ai-brain`
  (Task 12-brain uses `dev-ai-brain` directly).

## External-API verification ledger (§3)

No NEW external dependency enters in ф5. Every third-party surface is already exercised in-repo;
proof line = the live call site read at Plan time:

- [x] aiogram `InlineKeyboardButton(style=...)` — via `libs/telegram/colored_button.py:19-40`
  (`styled_button` overloads; exactly one of callback_data/url). Used by ф4 doctor render.
- [x] aiogram `pinChatMessage` — `GroupSender.pin_chat_message` (`libs/telegram/group_sender.py:299`),
  used by ф4 `_post_anchor` (`apps/doctor/services/board_service.py:200`).
- [x] aiogram `editForumTopic` (title rename) — `GroupSender.edit_forum_topic`
  (`libs/telegram/group_sender.py:331`; None = keep icon).
- [x] aiogram `deleteMessages` ≤100/call — `delete_messages_chunked`
  (`libs/telegram/delete_messages.py:22`), suppresses `TelegramBadRequest`/`TelegramNotFound`.
- [x] aiogram `CallbackAnswer` flags pattern — `@flags.callback_answer(pre=False)` + `.disable()`
  proven at `producer_dialog.py:351-382`.
- [x] Claude CLI subprocess — `ClaudeProcessManager.send(...) -> AsyncGenerator[StreamEvent]`
  (`claude_process_manager.py:463`), `StreamEvent.kind ∈ {retry, compacting, error, end}`
  (`:44`); consumed via `run_once` (`claude_runner.py:116`). Tests mock it (testing.md §25).
- [x] asyncpg — parameterized inserts/selects only; JSONB codec auto-registered
  (`libs/providers/infra.py::_init_connection`, database.md §18).
- [x] stamina — not used in new code (no new external I/O beyond Telegram/DB/CLI, all already
  wrapped); `stamina.set_testing` autouse fixture exists.
- [ ] — no dep is new to the repo, so no consumer-shape probe is required (dry-3 clause applies
  to NEW surfaces only). N/A, flagged explicitly.

## Reuse / catalog ledger (§3)

- catalog checked: cards read `cards-libs.md`, `cards-lab.md`; `docs/system/dry-registry.md` +
  `docs/system/dry-symbols/doctor.md` (+ libs/potential shards scanned via registry rows).
  Nearest: `libs.telegram.group_sender` (REUSED — the one send/edit/pin gateway),
  `apps.doctor` card_ops/board_service (REUSED — post/edit/pin seams),
  `libs.flows.brain_dialog` (REUSED/extended — one additive marker),
  `libs.llm.capture.model` (REUSED — `DialogMeta`, `party_for_surface` already maps
  DOCTOR_OPERATOR → "doctor", `libs/llm/capture/model.py:64`),
  `libs.core.uzbek_latin` (REUSED — `guard_uzbek_latin` at the `text_uz` seam).
  Built new (catalog has no neighbour by design): doctor brain files, `record_response` body,
  verdict-kind keyboard machine — per-surface artifacts.
- Reuse probe: the design's probe run (design §«New components/concepts», 2026-07-14) covers every
  concept this plan tasks; the plan introduces NO component the design's probe did not name
  (`build_verdict_state`, `kind_for_choice`, `ensure_verdict_keyboard` are in the design's report).
  No re-run needed.
- Relocations: ф5 moves/renames NO existing file → no path-grep repoints. (Deletion of the retired
  sketch `docs/system/apps/lab/normalizer/doctor-operator.md` in Task 15 carries its own
  reference grep.)
- Callback prefix grep: `grep -rn 'prefix="' apps libs` run at Plan — 34 prefixes, `drv` is FREE.

## Clarify log (every ambiguity → resolution; nothing open)

1. **`Settings.doctor_operator_project_path`** defaults in-repo:
   `str(REPO_ROOT / "ai/surfaces/doctor-operator")` — exactly like the other four brains
   (`libs/core/config.py:85-100`). NO `.env`/`.env.test` edits (design change-3 listed them;
   superseded by config reality — `.env.test:38` says brain dirs intentionally UNSET). The
   design's "gitignored setup-script parity" check ran at Plan: no gitignored brain dir exists
   any more (checked: `ls potential-normalizer` absent; brains live under `ai/`). Nothing to sync.
2. **`duty` rides in the `doctor_verdict` payload** (additive key, mirrors `sent_to_doctor`) —
   the fold discriminator (doctor-1 vs doctor-2), resolved in CODE from the case's doctor:
   `DoctorRegistry.routing_duty_for_doctor(case.doctor_id)` (first duty row of that doctor in
   {surrogate_verdict, donor_verdict}). Without it `compute_doctor_1st/2nd` cannot attribute the
   verdict (K-1). The sink Protocol signature gains `duty: DoctorLinkDuty`.
3. **`case_id` is CODE-supplied**: `ToolContext` gains `case_id: int | None = None` (additive
   field, precedented by `contact_id`/`file_id`/`file_kind` which were all added post-MCP1). The
   doctor dialog sets it at the seam; `record_response` refuses loudly when None (F-Z8a family).
4. **`outcome_ok` = the code-set flag**: `ToolSignals` gains `verdict_committed: bool = False`
   plus `verdict_kind: str | None`, `verdict_has_treatment: bool`, `verdict_has_analyses: bool`
   (additive; the `deliver_committed` precedent, `registry.py:56`). Set by `record_response`
   strictly AFTER the sink insert returned — as model-proof as a DB row; survives a transport
   death after the commit (same in-process object). No cross-boundary DB probe needed.
5. **Rebuild truth for a committed verdict** lives doctor-side: the `VERDICT_COMMITTED`
   `doctor_case_events` payload carries `{round_no, kind, text, tail, glyphs}` — `ensure_topic`
   re-posts the verdict text from the LATEST such event when the round's `verdict_message_id` is
   null (design §4.8 "re-posts the verdict from the LATEST event"; candidate_events is across the
   boundary, the case event is the doctor-side mirror). Crash BEFORE step 6 leaves a committed
   candidate event with no mirror — accepted G10 residual (UI heals on the next ✅/supersede;
   tap handlers re-check + supersede is legal).
6. **E2E harness**: `tests/apps/doctor/scenarios/` own-container family (ф4 T18 precedent) +
   the lab-dialog E2E driving pattern (`tests/apps/lab/e2e/test_lab_dialog_e2e.py` — real router
   handlers + real engine + `AsyncMock(spec=DoctorOperatorProcessManager)` + real Postgres).
   `e2e_bot` deliberately excludes the doctor conveyor (`tests/mock_server/e2e_harness.py:71-74`).
7. **Verdict tail mapping** (fixed 4-way, from `chosen`/kind + plan):
   `approved` + no plan → `· 🟢 Подходит`; `approved` + plan → `· 🟢🤒 Подходит, лечение`;
   `cure_first` → `· 🤒🧪 Лечение и анализы`; `rejected` → `· 🔴 Не подходит`.
   **Title glyphs** (parent §4.6-3): waiting `🔵`; `approved` → `🟢` + (`🤒` if any treatment
   step) + (`🧪` if any analyses step); `cure_first` → (`🤒` if treatment) + (`🧪` if analyses),
   no circle; `rejected` → `🔴`.
8. **`reason_code` frozenset** = the 25 named harvest themes
   (`others/harvest/data/analysis/reason_themes.json`; the `None` row is not a code) + `"other"`
   → 26 members, pinned verbatim in Task 1.
9. **Owner as speaker** resolves to `(pseudonym, "менеджер")` — rights come from the registry,
   not the label: he has no duty row, so brain + code both refuse him a verdict while he remains
   a legal writer/relayer (§4.18-A1 role set is closed: врач|медсестра|главврач|менеджер).
10. **`by_thread` case lookup is group-scoped**: thread ids are unique per group only, and there
    are two doctor groups → `DoctorCaseRepository.by_thread(thread_id, doctor_ids)` filters by
    the group's doctor ids (`DoctorRegistry.doctor_ids(tg_group_id)` — new method).
11. **Engine silent-pass event name** is `brain_dialog_silent_pass` (engine family — the engine
    is libs and cannot emit a doctor-named event; `log_extra` carries flow/case correlation).
    The design's literal `doctor_dialog_silent_pass` is satisfied semantically; the
    logging-events registry (Task 15) records the real name.
12. **`DoctorOperatorPool` class home** is `libs/llm/engine/claude_pool.py` (where `LabPool` /
    `LabOperatorPool` live); its DI provider joins `libs/providers/claude_pools.py` (the design's
    file column named only the provider file).
13. **HISTORY slice**: the potential-side adapter returns the `AdvisorContextBuilder` output's
    HISTORY half (split on the builder's own `"\nCURRENT STATE:\n"` label — our format, pinned by
    a test); the doctor STATE block is composed separately (`build_verdict_state`). The port
    returns `CaseBrainFacts(history, donor_age_gate_open, age_line_ru)` — the age-gate line is
    computed potential-side (`compute_program_age_block` lives there; boundary holds).
    `fetch_card(contact_id, telegram_id=0)` — telegram_id is logging-only
    (`card_service.py:40-78`).
14. **Fold `verdict` field values**: the new branches store the event `kind` verbatim
    (`approved`/`cure_first`/`rejected`) into the existing `verdict: str | None` state field.
    The render hide-rule (`track_b_doctor_1st_line.py:62-67`) keys on `"treatment_needed"` only —
    conveyor verdicts never hide the line in ф5 (bare line by design). Legacy values untouched.
15. **STATE program wording**: manager words, not enum literals (`dialog-output.md` §Voice):
    `surrogate → «суррогатное материнство (сурмама)»`, `surrogate_donor → «сурмама и донор»`,
    `donor → «донорство»` — small dict in `verdict_context.py`.
16. **Mixed `[[SILENT:]]`** (marker + non-empty body) is a contract violation → drop the marker
    line, log `brain_dialog_silent_line_ignored` (WARNING), deliver the body as a normal reply.
17. **Confirm-turn ✅ toast**: `@flags.callback_answer(pre=False)` + `callback_answer.disable()`
    + instant `cb.answer(confirm_toast)` — the producer pattern verbatim
    (`producer_dialog.py:347-391`).
18. **Media in doctor topics** (no route until ф7): a catch-all non-text handler in the dialog
    router logs `doctor_dialog_media_ignored` (INFO) and returns — never crashes, never replies.
19. **Nurse repeat flag** is a literal `repeat_flag=False` constant at both call sites (tool +
    tap rights) with a `# ф9 wires the repeat-entry machinery` comment — the nurse is ALWAYS
    refused in ф5 (deliberate).

## Norms & safeguards

- Logging: every new path emits structured events (named per task); `module=doctor` comes free
  from logger names (`logging_config.py:40`); bind `flow_run_id`; `contact_id` on business
  events. `*_started`/`*_completed` pairs on the dialog flow.
- Errors: engine banners are the user-facing fallback (never silent — `brain_dialog` already
  guards); tool refusals are brain-facing directives (returned as tool text, never user popups);
  pin/caption-edit failures degrade with `logger.warning`/`logger.error` (never kill a committed
  event). Prod-reachable errors reach the error topic via `logger.error`/`logger.exception`
  (`TelegramErrorHandler` attached in-process — the bot process runs everything here).
- Types: StrEnums for closed sets; frozen dataclasses (`slots=True`) in-process; `Protocol`
  ports; `| None` for absence; no `Any` beyond payload dict boundaries (match house style).
- Security: rights re-checked in CODE on every tap AND inside the tool (never trust UI state);
  no SQL interpolation (`$1` only); no secrets.
- Invariant: the `doctor_verdict` candidate event is THE commit point; UI heals passively (G10).
- Invariant: `ensure_verdict_keyboard` is the ONE keyboard derivation (G6).
- Invariant: file evidence enters the tool as NUMBERS, code resolves ids (F-Z8a / G4).

---

## Task graph

| # | Task | Depends on |
|---|---|---|
| 1 | Vocabulary + event + ports (`libs/doctor_link`, enums) | — |
| 2 | Potential-side verdict sink adapter + provider | 1 |
| 3 | Fold branches (`compute_doctor_1st/2nd`) + release + legacy-replay green | 1 |
| 4 | Readers: advisor renderer + `_DOCTOR_EVENTS`, reports | 1 |
| 5 | Surface wiring: pool, config builder, Settings, DI provider | **12** |
| 6 | Engine `[[SILENT:]]` marker `[P]` | — |
| 7 | Brain context: history/facts adapter + STATE builder | 1 |
| 8 | `record_response` MCP tool + invariants + rights service | 1, 2 |
| 9 | Verdict-kind keyboard machine + tap handlers | 1 |
| 10 | Doctor topic dialog feature (text turns, speaker prefix, cancel/edit) | 5, 6, 7 |
| 11 | Commit flow: ✅ handler, on_success, tails/glyphs, rebuild re-post | 8, 9, 10 |
| 12 | Doctor brain files + interface-token drift-locks | 8, 6 |
| 13 | E2E scenarios (happy / refusal / rights) | 11 |
| 14 | Brain eval probes under `others/acceptance/` | 12 |
| 15 | Knowledge sync + stale-spec removal | all |

`[P]` = Task 6 is independent of 1–4.

### Plan amendment — Execute 2026-07-14 (dependency correction, `dev-execute` §5)

**Found in code, not at Plan:** `ClaudeProcessManager.__init__` reads the brain bundle EAGERLY
(`_read_brain(brain_dir, common)`, `libs/llm/engine/claude_process_manager.py:292` — fail-loud by
design), so `DoctorOperatorProvider` raises `FileNotFoundError: ai/surfaces/doctor-operator/
CLAUDE.md` at container resolution while the brain files do not exist. Task 5 is therefore NOT
`[P]`: **Task 5 depends on Task 12** (the brain bundle must be on disk).

Symmetrically, Task 8 does NOT depend on Task 5: `apps/doctor/mcp_tools.py` needs only
`Surface.DOCTOR_OPERATOR` (the enum, `libs/models/enums.py:24`), the MCP registry and the sink
port — never the provider. The provider's `import apps.doctor.mcp_tools  # noqa: F401` line stays
Task 5's (it ships when the provider file is committed).

**Execution order (rest of the phase):** 6 → 8 → 12 → 5 → 7 → 9 → 10 → 11 → 13 → 14 → 15.
Every other dependency edge in the table above is unchanged.

---

### Task 1: Vocabulary + event + ports

**Files:**
- Modify: `libs/doctor_link/__init__.py`
- Modify: `apps/potential/models/enums.py` (EventType member)
- Modify: `apps/doctor/models/enums.py`
- Modify: `apps/doctor/models/snapshot.py` (type `chosen_kind`)
- Test: `tests/libs/doctor_link/test_verdict_vocabulary.py` (new),
  `tests/libs/doctor_link/test_port_boundary.py` (stays green),
  `tests/apps/doctor/models/test_enums_verdict.py` (new)

**Interfaces (produces):**
```python
# libs/doctor_link/__init__.py — additions (imports stay stdlib + libs.lab_link ONLY)
type ClinicianKind = Literal["doctor", "nurse", "chief_doctor"]

class DoctorVerdictKind(StrEnum):
    APPROVED = "approved"
    CURE_FIRST = "cure_first"
    REJECTED = "rejected"

@dataclass(frozen=True, slots=True)
class VerdictPlanStep:
    order: int
    step: Literal["treatment", "analyses"]  # 🤒 / 🧪 — which manager flow executes
    text_ru: str
    text_uz: str
    closing: bool  # the cure-first closing 🧪 step (parent §4.8-6)
    drug: str | None = None
    dose: str | None = None
    duration: str | None = None

class CandidateDoctorSink(Protocol):
    """REVERSE port (mirror of CandidateLabSink): apps/doctor records the verdict
    into the girl's event history without importing apps/potential."""
    async def doctor_verdict(
        self, *, contact_id: int, case_id: int, doctor_id: int, round_no: int,
        program: LabLinkProgram, duty: DoctorLinkDuty, kind: DoctorVerdictKind,
        motivation: str, reason_code: str, evidence_file_ids: list[str],
        evidence_file_nos: list[int], plan: list[VerdictPlanStep],
        clinician_id: int, clinician_kind: ClinicianKind, created_by: int,
    ) -> None: ...

@dataclass(frozen=True, slots=True)
class CaseBrainFacts:
    """First-turn brain facts computed potential-side (boundary: age math +
    advisor history live there)."""
    history: str            # the HISTORY block text (DOCTOR scope)
    donor_age_gate_open: bool
    age_line_ru: str        # ready STATE line, e.g. "донор по возрасту: открыт (24)"

class CaseHistoryReader(Protocol):
    async def case_brain_facts(self, contact_id: int) -> CaseBrainFacts: ...
```
```python
# apps/potential/models/enums.py — EventType gains (before ANY writer exists — the
# ф4 T13→T14 coercion gotcha):
DOCTOR_VERDICT = "doctor_verdict"
```
```python
# apps/doctor/models/enums.py — additions
class ChosenKind(StrEnum):
    """The 4 topic-card buttons; the event merges the first two into approved."""
    APPROVED = "approved"
    APPROVED_WITH_PLAN = "approved_with_plan"
    CURE_FIRST = "cure_first"
    REJECTED = "rejected"

class DoctorCaseEventType(StrEnum):  # existing — add members
    KIND_CHOSEN = "kind_chosen"
    VERDICT_COMMITTED = "verdict_committed"

# 25 harvest themes (others/harvest/data/analysis/reason_themes.json) + honest "other".
VERDICT_REASON_CODES: frozenset[str] = frozenset({
    "infection", "thyroid", "hemoglobin", "uterus_scar", "uterus_pathology",
    "age", "cesarean_recent", "gallstones", "non_compliance",
    "postpartum_too_recent", "benign_breast_tumor", "liver_pancreas_disorder",
    "hepatomegaly", "organ_pathology", "miscarriage_recovery_period",
    "hypertension", "pregnancy", "tubal_ligation", "incomplete_tests",
    "internal_organs", "kidney_stone", "last_pregnancy_complication",
    "multiple_pathologies", "diabetes", "pregnancy_complication_risk", "other",
})
```
```python
# apps/doctor/models/snapshot.py — CaseRound.chosen_kind gets the closed type:
chosen_kind: ChosenKind | None = None  # ф5: the §4.7 tap hook (was str | None)
```

**Steps:**
- [ ] Write failing tests: `tests/libs/doctor_link/test_verdict_vocabulary.py` — enum values
  (`DoctorVerdictKind("approved")` etc.), `VerdictPlanStep` frozen+slots, `CaseBrainFacts`
  frozen; `tests/apps/doctor/models/test_enums_verdict.py` — `ChosenKind` 4 members,
  `DoctorCaseEventType.KIND_CHOSEN/VERDICT_COMMITTED`, `VERDICT_REASON_CODES` has 26 members incl
  `"other"` and `"infection"`; plus `EventType("doctor_verdict")` coerces (Plan-time baseline:
  raises `ValueError` today — proven 2026-07-14).
- [ ] Run: `pytest tests/libs/doctor_link tests/apps/doctor/models -q` → FAIL
  (ImportError / ValueError).
- [ ] Implement the additions above (snapshot field type included).
- [ ] Run: `pytest tests/libs/doctor_link tests/apps/doctor/models tests/apps/potential -q` →
  PASS (incl. `test_port_boundary.py` — the new code imports stdlib/typing/enum + lab_link only;
  NOTE `StrEnum` import from `enum`).
- [ ] Commit: `feat(ф5): verdict vocabulary + doctor_verdict event + reverse ports`

**DoD:** `EventType("doctor_verdict")` returns the member; port module still passes the boundary
drift-lock; `CaseRound.model_validate({"no":1,"kind":"primary","send_id":5,"chosen_kind":"cure_first"})`
round-trips. **Risk:** none (pure vocabulary). Rollback: revert commit.

---

### Task 2: Potential-side verdict sink adapter + provider

**Files:**
- Create: `apps/potential/adapters/doctor_sink.py`
- Create: `apps/potential/providers/doctor_sink.py`
- Test: `tests/apps/potential/adapters/test_doctor_sink.py` (new; real-PG repo-style, mirror
  `tests/apps/potential/adapters/` lab_sink tests), `tests/apps/potential/providers/test_providers.py`
  + `tests/apps/potential/providers/test_other_service_provider.py` (existing full-graph
  containers — must stay green with the new auto-discovered providers)

**Interfaces:**
- Consumes: `CandidateDoctorSink`, `DoctorVerdictKind`, `VerdictPlanStep` (Task 1).
- Produces: `EventCandidateDoctorSink(pool)` implementing the port; Dishka APP-scope
  `CandidateDoctorSink` (the MCP tool resolves it from the APP parent container — the MCP1
  lesson, cf. `apps/lab/providers/intake.py:6-9`).

Payload written (all values English; step texts ru/uz — parent §4.11 + Clarify 2):
```python
payload = {
    "send_id": None,  # not send-scoped; case/round are the keys
    "case_id": case_id, "doctor_id": doctor_id, "round_no": round_no,
    "program": program, "duty": duty, "kind": kind.value,
    "motivation": motivation, "reason_code": reason_code,
    "evidence_file_ids": evidence_file_ids, "evidence_file_nos": evidence_file_nos,
    "plan": [
        {"order": s.order, "step": s.step, "text_ru": s.text_ru, "text_uz": s.text_uz,
         "drug": s.drug, "dose": s.dose, "duration": s.duration, "closing": s.closing}
        for s in plan
    ],
    "clinician_id": clinician_id, "clinician_kind": clinician_kind,
}
# INSERT INTO call_bot.candidate_events (contact_id, event_type, payload, created_by)
# VALUES ($1, 'doctor_verdict', $3, $4)  — created_by = the acting human's telegram id.
# NO dedup/skip: a second verdict on the same round is a legal SUPERSEDE (latest-wins §4.16-B5).
# logger.info("doctor_sink_verdict_written", contact_id=…, case_id=…, round_no=…, kind=…)
```

**Steps:**
- [ ] Write failing test `test_doctor_sink.py`: insert via adapter against the test PG →
  row exists with `event_type='doctor_verdict'`, payload keys present, `created_by` = clinician
  tg id; a SECOND insert on the same round appends (2 rows — supersede is append-only).
- [ ] Run: `pytest tests/apps/potential/adapters/test_doctor_sink.py -q` → FAIL (ImportError).
- [ ] Implement adapter + provider (`class DoctorSinkProvider(Provider):
  @provide(scope=Scope.APP) def doctor_sink(self, pool: asyncpg.Pool) -> CandidateDoctorSink`).
- [ ] Run the new test → PASS; run `pytest tests/apps/potential/providers -q` → PASS (the two
  full-graph provider tests pick up the auto-discovered provider; its only dep is the Pool,
  already in those containers).
- [ ] Commit: `feat(ф5): doctor_verdict sink adapter + provider`

**DoD:** the event row lands with the exact payload shape above. **Risk:** provider graph breakage
in existing container tests — mitigated by the pool-only dependency; the two named tests prove it.

---

### Task 3: Fold branches + close-seatbelt release + legacy-replay green

**Files:**
- Modify: `apps/potential/services/track_state/compute_doctor_1st.py`
- Modify: `apps/potential/services/track_state/compute_doctor_2nd.py`
- Test: `tests/apps/potential/services/track_state/test_doctor_verdict_fold.py` (new);
  `tests/apps/potential/services/track_state/test_doctor_fold_legacy_replay.py` (UNTOUCHED, must
  stay green — proven green at Plan 2026-07-14, 75 passed)

**Interfaces:**
- Consumes: `EventType.DOCTOR_VERDICT` (Task 1); payload keys `duty`, `kind` (Task 2 shape).
- Produces: `Doctor1stState/Doctor2ndState` closing on the verdict: `awaiting_conclusion=False`
  (implicit — a fresh state object), `kind=CLOSED_SUCCESS|CLOSED_NEGATIVE`, `closed_at`
  (Tashkent), `verdict=<event kind verbatim>`, `full_ru=""` (bare line — no expandable in ф5).

New branch (compute_doctor_1st; doctor_2nd mirrors with `donor_verdict`):
```python
elif et == EventType.DOCTOR_VERDICT:
    # ф5: the conveyor verdict closes the blue wait; latest-wins (§4.16-B5).
    if p.get("duty") != "surrogate_verdict":
        continue
    chain.reset()
    kind_val = str(p.get("kind", ""))
    if kind_val not in ("approved", "cure_first", "rejected"):
        logger.warning(
            "doctor_1st_unknown_verdict_ignored",
            event_id=ev.id, contact_id=ev.contact_id, verdict=kind_val,
        )
        continue
    state = Doctor1stState(
        kind=(
            TrackBStageKind.CLOSED_NEGATIVE
            if kind_val == "rejected"
            else TrackBStageKind.CLOSED_SUCCESS
        ),
        closed_at=ev.created_at.astimezone(TASHKENT).date(),
        verdict=kind_val,
        closed_event_id=ev.id,
    )
    logger.debug("doctor_1st_verdict", event_id=ev.id, contact_id=ev.contact_id)
```

**Steps:**
- [ ] Write failing tests (`test_doctor_verdict_fold.py`): dispatch→verdict approved → 1st
  CLOSED_SUCCESS + `awaiting_conclusion is False` + `closed_at` in Tashkent (21:30 UTC event →
  next-day date, freeze pattern); rejected → CLOSED_NEGATIVE + `full_ru == ""`; cure_first →
  CLOSED_SUCCESS; duty mismatch ignored by the other fold; SUPERSEDE (approved then rejected) →
  latest wins; `pending_doctor_verdict(card)`-shape release: fold state after verdict has
  `awaiting_conclusion False` (the seatbelt reads exactly this — `pending_verdict.py:17`);
  render smoke: `build_doctor_1st_lines(state, TreatmentState(), today)` yields the bare
  `🟢 🥼 {дата}` / `🔴 🥼 {дата}` line with empty full_ru.
- [ ] Run: `pytest tests/apps/potential/services/track_state/test_doctor_verdict_fold.py -q` →
  FAIL (branch absent → state stays ACTIVE/awaiting).
- [ ] Implement both branches.
- [ ] Run: `pytest tests/apps/potential/services/track_state -q` → PASS incl. the byte-identical
  legacy replay drift-lock (no legacy branch touched).
- [ ] Commit: `feat(ф5): doctor_verdict fold branches close the blue line (latest-wins)`

**DoD:** the exact matrix above; legacy replay green untouched. **Risk:** accidental legacy
behaviour change — guarded by the untouched drift-lock.

---

### Task 4: Readers — advisor renderer + `_DOCTOR_EVENTS`, reports

The mandated consumer sweep (design §4.9; grep run at Plan over every `candidate_events`
consumer). Verdicts per consumer:
- `advisor_context.py` — CHANGE (renderer + scope set) — this task.
- `report/detailed_rows.py` — CHANGE (close handler) — this task.
- `report/summary_tables.py` — NO CHANGE (funnel counts stage-reach at dispatch; a verdict adds
  no column) — pinned by a test in this task.
- `libs/repositories/unseen_lab_messages.py` — NO CHANGE (`doctor_message` is ф7).
- folds — Task 3. All other consumers (finale/archive/dif/identity/callback/reassign/card_mode/
  gate_verdict/filter_*) filter by explicit event types and are unaffected; the Task 1 enum
  member makes the repo-boundary `EventType(...)` coercion safe for ALL of them.

**Files:**
- Modify: `apps/potential/services/advisor_context.py`
- Modify: `apps/potential/services/report/detailed_rows.py`
- Test: `tests/apps/potential/services/test_advisor_context_doctor_verdict.py` (new),
  `tests/apps/potential/services/report/test_detailed_rows_doctor_verdict.py` (new — mirror the
  existing detailed-rows test dir layout; if the dir differs, put beside the existing
  detailed-rows tests found by `grep -rl detailed_rows tests/`)

**Interfaces (produces):**
```python
# advisor_context.py — _DOCTOR_EVENTS gains EventType.DOCTOR_VERDICT; renderer:
EventType.DOCTOR_VERDICT: lambda ev, p: (
    f"doctor {'1' if p.get('duty') == 'surrogate_verdict' else '2'} verdict: "
    f"{p.get('kind', '?')} — «{p.get('motivation', '')}»"
    + (f" (plan: {len(p.get('plan') or [])} steps)" if p.get("plan") else "")
),
```
```python
# detailed_rows.py — dict-dispatch handler (mirror _on_analysis_result):
def _on_doctor_verdict(self, ev: _Ev, p: _P, created: date) -> None:
    icon = (
        ActionIcon.DOCTOR_1ST
        if p.get("duty") == "surrogate_verdict"
        else ActionIcon.DOCTOR_2ND
    )
    if p.get("kind") == "rejected":
        self._close(
            icon, closed=created, status=StatusGlyph.REJECT,
            full=str(p.get("motivation", "") or DASH),
        )
    else:
        self._close(icon, closed=created, status=StatusGlyph.OK)
# _HANDLERS gains: EventType.DOCTOR_VERDICT: _on_doctor_verdict,
```

**Steps:**
- [ ] Write failing tests: advisor — a DOCTOR_VERDICT event renders the line above AND passes the
  DOCTOR scope filter (build context with scope=DOCTOR over a stub CardFetcher — reuse the
  existing advisor test fixtures found via `grep -rl AdvisorContextBuilder tests/`); reports —
  dispatch+verdict chain closes the 🥼 block with 🟢/🔴; summary pin — a window with
  SENT_TO_DOCTOR + DOCTOR_VERDICT sets `FunnelColumn.DOCTOR_1` True and the verdict alone
  changes NO other column vs the dispatch-only window.
- [ ] Run: new tests → FAIL (advisor falls back to `_render_generic`; report handler absent).
- [ ] Implement both changes.
- [ ] Run: `pytest tests/apps/potential/services -q` → PASS.
- [ ] Commit: `feat(ф5): doctor_verdict readers — advisor line + report close (K-1 sweep)`

**DoD:** no consumer renders `?`/generic for the new event; the no-change consumers are pinned.
**Risk:** none beyond render text drift; tests pin exact strings.

---

### Task 5: Surface wiring — pool, builder, Settings, DI provider (runs AFTER Task 12)

**Files:**
- Modify: `libs/llm/engine/claude_pool.py` (class `DoctorOperatorPool(ClaudePool)` — mirror
  `LabOperatorPool`)
- Modify: `libs/providers/claude_pools.py` (`@provide def doctor_operator_pool(...)`)
- Modify: `libs/llm/engine/normalizer_surface.py` (`build_doctor_operator_config`)
- Modify: `libs/core/config.py` (`doctor_operator_project_path`)
- Create: `apps/doctor/providers/operator.py`
- Test: `tests/apps/doctor/providers/test_operator_provider.py` (new),
  `tests/libs/llm/engine/test_claude_pools_di.py` (existing — extend with the new pool),
  plus the BLAST list below must stay green.

**Interfaces (produces):**
```python
# libs/llm/engine/claude_pool.py
class DoctorOperatorPool(ClaudePool):
    """Doctor-operator turns never starve the lab/normalizer (DI §15)."""

# libs/providers/claude_pools.py (inside ClaudePoolProvider)
@provide
def doctor_operator_pool(self) -> DoctorOperatorPool:
    return DoctorOperatorPool("doctor_operator", asyncio.Semaphore(DEFAULT_CONCURRENCY))

# libs/core/config.py (beside the other brain dirs)
doctor_operator_project_path: str = str(REPO_ROOT / "ai/surfaces/doctor-operator")

# normalizer_surface.py
def build_doctor_operator_config(
    *, brain_dir: str, operator_pool: ClaudePool, common_paths: tuple[str, ...] = (),
) -> SurfaceConfig:
    """The doctor-operator surface (ф5 §4.3): RU output, no SDK tools, memory-less
    (STATE/HISTORY rebuilt from the DB per dialog — the process itself carries the
    live interrogation), Sonnet 5."""
    return SurfaceConfig(
        surface=Surface.DOCTOR_OPERATOR, brain_dir=brain_dir, output_language="ru",
        tools="", pool=operator_pool, model=MODEL_SONNET, common=common_paths,
        disallowed_tools=DENY_ALL_FS,
    )

# apps/doctor/providers/operator.py
class DoctorOperatorProcessManager(ClaudeProcessManager):
    """Distinct Dishka key (DI §15 — one subclass per surface manager)."""

class DoctorOperatorProvider(Provider):
    @provide(scope=Scope.APP)
    async def operator_manager(
        self, settings: Settings, operator_pool: DoctorOperatorPool,
        recorder: DialogRecorder,
    ) -> AsyncIterator[DoctorOperatorProcessManager]:
        brain_dir = settings.doctor_operator_project_path
        if not brain_dir:
            raise ValueError(
                "doctor_operator_project_path is empty — set "
                "DOCTOR_OPERATOR_PROJECT_PATH to the doctor-operator brain bundle"
            )
        import apps.doctor.mcp_tools  # noqa: F401 — registers record_response (Task 8)
        cfg = build_doctor_operator_config(
            brain_dir=brain_dir, operator_pool=operator_pool,
            common_paths=(
                str(settings.ai_root / "common/rules/messaging.md"),
                str(settings.ai_root / "common/rules/conductor.md"),
                str(settings.ai_root / "common/rules/dialog-output.md"),
                # RU surface — deliberately NO uzbek-latin.md (design §4.2; the
                # text_uz seam is code-guarded in record_response instead).
                str(settings.ai_root / "common/rules/refusal-tone.md"),
            ),
        )
        if Surface.DOCTOR_OPERATOR not in SURFACES:
            register_surface(cfg)
        manager = DoctorOperatorProcessManager(
            cwd=cfg.brain_dir, brain_dir=cfg.brain_dir, common=cfg.common,
            disallowed_tools=cfg.disallowed_tools, tools=cfg.tools, model=cfg.model,
            session_store=None,  # memory-less — design §4.3
            pool=cfg.pool, recorder=recorder, surface=Surface.DOCTOR_OPERATOR,
        )
        yield manager
        await manager.stop_all()
```
NOTE (Task-8 coupling, AMENDED at Execute): Task 8 now runs BEFORE this task, so the
`import apps.doctor.mcp_tools  # noqa: F401` line ships HERE, inside the provider, in one piece.
The container-resolution test needs the brain bundle on disk — hence Task 12 first (see the
amendment under the task graph).

**BLAST list (graph construction sites that now include the new providers — each must stay
green; enumerated by grep at Plan):**
- `main.py` (get_doctor_providers auto-discovery)
- `tests/mock_server/e2e_harness.py:239` (deps Settings/pool/recorder all present)
- `tests/apps/lab/providers/test_lab_providers.py:73,90,137,180`
- `tests/apps/doctor/providers/test_providers.py:73`
- `tests/apps/doctor/scenarios/test_doctor_dispatch_e2e.py:101`
- `tests/apps/potential/providers/test_providers.py:112` + `test_other_service_provider.py:109`
  (potential graph — unaffected by THIS task, affected by Task 2/7 providers)

**Steps:**
- [ ] Write failing test `test_operator_provider.py`: container with `ClaudePoolProvider`,
  `DialogCaptureProvider` (pool via context — copy the harness from
  `tests/apps/doctor/providers/test_providers.py`), Settings → resolves
  `DoctorOperatorProcessManager`; asserts `Surface.DOCTOR_OPERATOR in SURFACES` after resolution;
  EQUALITY-pins the common tuple `== (…messaging…, …conductor…, …dialog-output…,
  …refusal-tone…)` (the §4.23-E2 lock family) and pins `output_language == "ru"`,
  `model == MODEL_SONNET`, `memory_namespace is None`, `disallowed_tools == DENY_ALL_FS`;
  asserts `DoctorOperatorPool` is a semaphore distinct from `LabOperatorPool`.
- [ ] Run: `pytest tests/apps/doctor/providers/test_operator_provider.py -q` → FAIL (ImportError).
- [ ] Implement the five files.
- [ ] Run: `pytest tests/apps/doctor tests/apps/lab/providers tests/libs/llm/engine -q` → PASS
  (BLAST list green; the brain-corpus dead-letter test stays green — all four fragments are
  already wired elsewhere, and the doctor tuple only re-wires existing ones).
- [ ] Commit: `feat(ф5): DOCTOR_OPERATOR surface wiring — pool, builder, provider`

**DoD:** provider resolves; registry row registered exactly once; pins as listed. **Risk:**
`GraphMissingFactoryError` in an un-enumerated container — mitigated by the BLAST list + full
suite run.

---

### Task 6: Engine `[[SILENT:]]` marker `[P]`

**Files:**
- Modify: `libs/flows/brain_dialog.py`
- Test: `tests/libs/flows/test_brain_dialog_silent.py` (new)

**Interfaces (produces):**
```python
SILENT_PREFIX = "[[SILENT:"

def split_silent_line(text: str) -> tuple[str, str | None]:
    """Strip the FIRST whole `[[SILENT: <reason>]]` line; return (text, reason)."""
    return _split_marker_line(text, SILENT_PREFIX)
```
In `_turn_task_body`, right AFTER the error-branch return and BEFORE the photo-ids persistence:
```python
body_after_silent, silent_reason = split_silent_line(final_text)
if silent_reason is not None:
    if not body_after_silent.strip():
        # §4.18-A5: an explicit silent pass — post NOTHING; capture already
        # recorded the turn (auditable miss, G3); input stays open.
        logger.info("brain_dialog_silent_pass", reason=silent_reason, **log_extra)
        await deps.state.set_state(BrainDialogSG.in_dialog)
        return
    # Mixed marker+body violates «one reply, one type» — drop the line, deliver.
    logger.warning("brain_dialog_silent_line_ignored", **log_extra)
    final_text = body_after_silent
```
Update the module-top marker comment block (lines 69–74) to name the fifth marker.

**Steps:**
- [ ] Write failing tests: `split_silent_line` strips a whole line / ignores mid-text; a
  full-silent reply posts nothing (`send_llm_text` not called), logs the INFO event, state back
  to `in_dialog`; a mixed reply warns + delivers the remaining body; a normal confirm turn is
  byte-identical to today (regression: reuse an existing `test_brain_dialog.py` confirm fixture).
  Drive via the `_turn_task_body` test harness already used in `tests/libs/flows/test_brain_dialog.py`
  (mocked deps + scripted `run_once` — copy its fixture style).
- [ ] Run: `pytest tests/libs/flows/test_brain_dialog_silent.py -q` → FAIL
  (`split_silent_line` absent — proven absent at Plan 2026-07-14; a `[[SILENT:…]]` reply today
  would be POSTED as raw text).
- [ ] Implement.
- [ ] Run: `pytest tests/libs/flows -q` → PASS (existing engine tests untouched-green — the
  additive-marker guarantee).
- [ ] Commit: `feat(ф5): [[SILENT:]] marker — explicit silent pass in brain_dialog`

**DoD:** the four behaviours above; existing surfaces unaffected (full `tests/libs/flows` green).
**Risk:** engine regression — bounded by the untouched existing tests.

---

### Task 7: Brain context — facts adapter + STATE builder

**Files:**
- Create: `apps/potential/adapters/doctor_history.py`
- Create: `apps/potential/providers/doctor_history.py`
- Create: `apps/doctor/services/verdict_context.py`
- Test: `tests/apps/potential/adapters/test_doctor_history.py` (new),
  `tests/apps/doctor/services/test_verdict_context.py` (new)

**Interfaces:**
- Consumes: `CaseHistoryReader`/`CaseBrainFacts` (Task 1), `AdvisorContextBuilder` +
  `HistoryScope.DOCTOR` (`advisor_context.py:31-66`), `CardFetcher.fetch_card`
  (`card_service.py:40` — `telegram_id` is logging-only, pass 0), `CollectedSet` (`libs/lab_link`),
  `DoctorCaseSnapshot`/`CaseRound` (ф4), `business_today()`.
- Produces:
```python
# apps/potential/adapters/doctor_history.py
class AdvisorCaseHistoryReader:
    """CaseHistoryReader impl: DOCTOR-scope history + the donor age-gate line
    (age math lives potential-side — apps/doctor never imports it)."""
    def __init__(self, builder: AdvisorContextBuilder, fetcher: CardFetcher) -> None: ...
    async def case_brain_facts(self, contact_id: int) -> CaseBrainFacts:
        ctx = await self._builder.build_advisor_context(
            contact_id=contact_id, telegram_id=0, scope=HistoryScope.DOCTOR
        )
        history = ctx.split("\nCURRENT STATE:\n", 1)[0]  # format pinned by test
        card = await self._fetcher.fetch_card(contact_id=contact_id, telegram_id=0)
        b = card.age_block
        open_ = b is not None and not b.full_stop and not b.donor_blocked
        age = b.age if b is not None else None
        age_line = (
            f"донор по возрасту: {'открыт' if open_ else 'закрыт'}"
            + (f" ({age})" if age is not None else " (возраст неизвестен)")
        )
        return CaseBrainFacts(
            history=history, donor_age_gate_open=open_, age_line_ru=age_line
        )

# provider: REQUEST scope (matches the AdvisorContextBuilder provider —
# apps/potential/providers/advisor_context.py:11 @provide(scope=Scope.REQUEST));
# returns plain CaseHistoryReader (no AnyOf needed — one consumer slice).

# apps/doctor/services/verdict_context.py
_PROGRAM_RU: dict[str, str] = {
    "surrogate": "суррогатное материнство (сурмама)",
    "surrogate_donor": "сурмама и донор",
    "donor": "донорство",
}

def build_verdict_state(
    *, case: DoctorCase, snapshot: DoctorCaseSnapshot, cs: CollectedSet,
    facts: CaseBrainFacts, duty: DoctorLinkDuty,
) -> str:
    """The doctor STATE block (design §4.5) — code-composed, first turn only.
    Lines (in order): программа · раунд {no} ({kind}) · выбранный тип: {…|—} ·
    панель: {header.checklist joined ', '} · deviation lines with file ordinals ·
    the code-numbered file list · the donor age-gate line (facts.age_line_ru) ·
    сегодня {business_today().isoformat()} · менеджер {header.manager or '—'}."""
```
Deviation lines: for each `cs.slots` slot — every `parameters[]` entry with `flag != "normal"`
becomes `«{label_ru} от {form_date}: {p.name} {p.value} {'↑' if above else '↓'} — файл {N}»`;
a УЗИ slot with `has_finding` becomes `«{label_ru}: {conclusion} — файл {N}»` (+ recommendation
appended when present). `N` = the `file_no` of the slot's FIRST file resolved through
`snapshot.rounds[*].file_refs` by `file_id`; a file absent from `file_refs` (never delivered)
renders `— файл —` and logs `doctor_state_file_unmatched` WARNING. File list: one line per
`file_refs` entry of the LATEST round: `файл {file_no}: {label_ru}` (label from the owning slot;
fall back to `ref.caption` or `—`).

**Steps:**
- [ ] Write failing tests: adapter — with a stubbed builder returning
  `"HISTORY:\nA\nB\nCURRENT STATE:\nx"` and a stubbed fetcher card (age_block variants:
  open / donor_blocked by age / full_stop / None) → facts.history == "HISTORY:\nA\nB", gate flag
  + RU line exact; STATE builder — golden test over a fixture `CollectedSet` (2 slots: ОАК with
  one `below` param dated 2026-06-08; УЗИ малого таза with `has_finding` + conclusion) + a
  snapshot with matching `file_refs` (ordinals 3 and 7) + `chosen_kind=None` → exact multi-line
  string (pin it verbatim in the test); unmatched-file fallback case.
- [ ] Run: both test files → FAIL (ImportError).
- [ ] Implement the three files (provider auto-discovered — zero edits elsewhere).
- [ ] Run: `pytest tests/apps/potential/adapters tests/apps/doctor/services
  tests/apps/potential/providers -q` → PASS (full-graph provider tests still green; deps =
  builder + fetcher, both provided in those containers).
- [ ] Commit: `feat(ф5): doctor brain context — DOCTOR-scope facts port + STATE builder`

**DoD:** golden STATE text matches the design §4.5 line set; history split pinned. **Risk:** the
builder format changing later breaks the split — pinned by the adapter test (drift-lock by
construction).

---

### Task 8: `record_response` MCP tool + invariants + rights service

**Files:**
- Modify: `libs/llm/mcp/registry.py` (two additive fields — see Clarify 3/4)
- Create: `apps/doctor/services/verdict_rights.py`
- Create: `apps/doctor/mcp_tools.py`
- Modify: `apps/doctor/config.py` (`DoctorRegistry.routing_duty_for_doctor`, `.doctor_ids`)
- Modify: `apps/doctor/providers/operator.py` (add `import apps.doctor.mcp_tools  # noqa: F401`)
- Test: `tests/apps/doctor/test_mcp_tools.py` (new), `tests/apps/doctor/services/test_verdict_rights.py`
  (new), `tests/apps/doctor/models/test_registry_methods.py` (new)

**Interfaces:**
- Consumes: Tasks 1–2 (sink, kinds, reason codes), Task 5 (surface), `guard_uzbek_latin`
  (`libs/core/uzbek_latin.py:141`), `DoctorCaseRepository.read_snapshot/get`,
  `_not_confirmed` pattern (`mcp_producer_tools.py:234`).
- Produces:
```python
# libs/llm/mcp/registry.py — ToolContext gains (additive, default None):
case_id: int | None = None   # CODE-supplied doctor case id (ф5) — never a model arg
# ToolSignals gains (additive; the deliver_committed pattern):
verdict_committed: bool = False
verdict_kind: str | None = None
verdict_has_treatment: bool = False
verdict_has_analyses: bool = False

# apps/doctor/config.py — DoctorRegistry methods:
def routing_duty_for_doctor(self, doctor_id: int) -> DoctorDutyKind | None:
    """The case's routing duty = the doctor's verdict duty (never verdict_override)."""
def doctor_ids(self, tg_group_id: int) -> frozenset[int]:
    """DB doctor ids serving this group (case lookup scope — Clarify 10)."""

# apps/doctor/services/verdict_rights.py
@dataclass(frozen=True, slots=True)
class VerdictActor:
    clinician_id: int
    clinician_kind: ClinicianKind  # "doctor" | "nurse" | "chief_doctor"

async def resolve_verdict_actor(
    registry: DoctorRegistry, repo: DoctorRegistryRepository, *,
    tg_group_id: int, group_db_id: int, telegram_id: int, repeat_flag: bool,
) -> VerdictActor | None:
    """§4.16-B3: active duty holder of THIS group (surrogate/donor_verdict →
    "doctor", verdict_override → "chief_doctor"); a nurse ONLY with the repeat
    flag (ф5: caller passes False — always refused); anyone else → None."""

# apps/doctor/mcp_tools.py — register_tool(AssistantTool(
#   name="record_response", surfaces=frozenset({Surface.DOCTOR_OPERATOR}),
#   roles=frozenset(), input_schema=_RESPONSE_SCHEMA, run=_run_record_response))
```
`_RESPONSE_SCHEMA` args: `kind` (enum ["approved","cure_first","rejected"]) · `motivation` (str)
· `reason_code` (str) · `evidence_file_nos` (array int) · `plan` (array of
`{order:int, step:enum["treatment","analyses"], text_ru:str, text_uz:str, drug?:str, dose?:str,
duration?:str, closing:bool}`). Schema enums are ADVISORY — re-validate everything in code.

`_run_record_response(args, ctx)` order (each refusal is a brain-facing directive naming the
missing thing, returned via `_error(...)`-style `is_error` text; each logs
`doctor_tool_record_response_refused` INFO with `reason` + `case_id` + `manager_id=ctx.telegram_id`):
1. `_not_confirmed` gate (ctx.confirmed False → "call record_response only after the person
   pressed ✅").
2. `ctx.case_id is None` → refuse loud (`logger.error` — the seam lost the case; F-Z8a).
3. Load case + snapshot; no rounds → refuse "no delivered round yet".
4. `kind` structural: not in the 3 literals → refuse naming them (invariant 2).
5. Rights (invariant 3): derive the group ids from the case's doctor — the registry duty row of
   `case.doctor_id` carries `tg_group_id` + `group_db_id` (`DutyRow`, `apps/doctor/config.py`);
   then `resolve_verdict_actor(..., tg_group_id=row.tg_group_id, group_db_id=row.group_db_id,
   telegram_id=ctx.telegram_id, repeat_flag=False)`; None → refuse "only the duty doctor (or
   главврач) of this group may record a verdict; a nurse only for a repeat girl".
6. Non-empty `motivation` AND non-empty `evidence_file_nos` (invariant 1) → refuse naming the
   empty one.
7. `reason_code not in VERDICT_REASON_CODES` → refuse listing the allowed codes.
8. Resolve `evidence_file_nos` → `file_ids` via the snapshot's `file_refs` (all rounds); an
   unknown number → refuse with the valid range `1..max(file_no)` (invariant 6 / G4).
9. Parse plan steps; `kind == "cure_first"` and no step has `closing=True` → refuse "cure-first
   needs a closing step — a named re-take or an external doctor's clearance" (invariant 4).
10. `guard_uzbek_latin(step.text_uz, field="plan_text_uz", case_id=…)` per step (invariant 7).
11. Resolve `duty = registry.routing_duty_for_doctor(case.doctor_id)`; None → refuse
    "registry mis-seed: case doctor holds no verdict duty" + `logger.error`.
12. `program = snapshot.header.program` (header None → refuse + `logger.error`).
13. `await sink.doctor_verdict(...)` (sink from `ctx.container.get(CandidateDoctorSink)` — APP
    parent, MCP1 lesson) with `round_no = snapshot.rounds[-1].no`,
    `clinician_* = actor`, `created_by = ctx.telegram_id`. Supersede (a verdict already exists
    for the round) is ALLOWED — same path, append-only (invariant 5).
14. Set signals: `verdict_committed=True`, `verdict_kind`, `verdict_has_treatment/analyses`
    (any step of that type). Log `doctor_tool_record_response_committed` INFO
    (case_id, round_no, kind, clinician_kind, steps=len(plan)).
15. Return `_text(f"recorded: {kind}")`.

**Steps:**
- [ ] Write failing tests: registry methods (duty resolution incl. verdict_override excluded;
  doctor_ids per group); rights matrix parametrized (duty doctor → doctor; главврач →
  chief_doctor; nurse+repeat_flag=False → None; nurse+True → nurse (future ф9 path — test the
  service, the callers pass False); manager/stranger → None); tool refusal matrix — one test per
  invariant (not confirmed / no case / bad kind / no rights / empty motivation / empty evidence /
  bad reason_code / unknown file_no names range / cure_first without closing) + the PASS path
  (mock sink asserts exact kwargs incl. duty + resolved file_ids; signals all set) + supersede
  second call passes + `guard_uzbek_latin` applied (feed a Cyrillic `text_uz`, assert the sink
  got Latin). Use `AsyncMock` sink + stub container (the lab `mcp_tools` test style — find via
  `grep -rl record_analysis tests/apps/lab`); `clear_registry()` between tests
  (xdist poisoning lesson).
- [ ] Run: `pytest tests/apps/doctor/test_mcp_tools.py -q` → FAIL (ImportError).
- [ ] Implement (registry fields, rights service, registry methods, tool, provider import line).
- [ ] Run: `pytest tests/apps/doctor tests/libs/llm/mcp -q` → PASS (registry drift-locks green —
  additive fields only).
- [ ] Commit: `feat(ф5): record_response — verdict invariants in code (§4.16-B)`

**DoD:** all 9 refusal branches + pass path proven; a verdict event cannot be written without
motivation+evidence+rights+closing-step. **Risk:** none irreversible (event append-only).

---

### Task 9: Verdict-kind keyboard machine + tap handlers

**Files:**
- Modify: `apps/doctor/features/board/callbacks.py`
- Modify: `apps/doctor/features/board/templates.py`
- Modify: `apps/doctor/features/board/render.py`
- Modify: `apps/doctor/features/board/handlers.py`
- Modify: `apps/doctor/services/board_service.py` (`_post_anchor` + `ensure_topic` keyboard via
  the derivation)
- Modify: `apps/doctor/repositories/case_repo.py` (`has_verdict_committed`)
- Test: `tests/apps/doctor/features/test_verdict_keyboard.py` (new — derivation matrix),
  `tests/apps/doctor/features/test_verdict_tap_handlers.py` (new)

**Interfaces (produces):**
```python
# callbacks.py
class DoctorVerdictAction(StrEnum):
    CHOOSE = "ch"    # state 1 → state 2 (confirm row)
    CONFIRM = "cf"   # state 2 → state 3 (persist chosen_kind)
    BACK = "bk"      # state 2 → state 1

class DoctorVerdictCb(CallbackData, prefix="drv"):  # prefix grep-verified free
    act: DoctorVerdictAction
    kind: ChosenKind
    cid: int  # case_id
# max packed: "drv:cf:approved_with_plan:<id>" ≈ 30+len(id) bytes — inside 64.

# templates.py — verbatim labels (parent §4.7-1, LOCKED):
kind_fits() -> "🟢 Подходит" / uz "🟢 Mos keladi"
kind_fits_plan() -> "🟢🤒 Подходит, лечение" / uz "🟢🤒 Mos keladi, davolash"
kind_cure() -> "🤒 Лечение" / uz "🤒 Davolash"
kind_reject() -> "🔴 Не подходит" / uz "🔴 Mos kelmaydi"
confirm_fits() -> "✅ Да, подходит" / uz "✅ Ha, mos keladi"
confirm_fits_plan() -> "✅ Да, подходит + лечение" / uz "✅ Ha, mos keladi + davolash"
confirm_cure() -> "✅ Да, лечение" / uz "✅ Ha, davolash"
confirm_reject() -> "✅ Да, не подходит" / uz "✅ Ha, mos kelmaydi"
confirm_no() -> "◀ Нет" / uz "◀ Yo'q"

# render.py
def kind_for_choice(choice: ChosenKind) -> DoctorVerdictKind:
    """APPROVED / APPROVED_WITH_PLAN → APPROVED; others map 1:1 (§4.7 merge)."""

def ensure_verdict_keyboard(
    *, case_id: int, rnd: CaseRound | None, committed: bool,
    pending_choice: ChosenKind | None = None,
) -> InlineKeyboardMarkup:
    """THE one topic-card keyboard derivation (G6) — used by tap handlers, the
    anchor post AND the rebuild. States: committed → [📋] only (state 4);
    pending_choice → [📋] + confirm row (state 2 — transient, tap path only);
    rnd.chosen_kind set → [📋] (state 3); else [📋] + the 4 kind rows (state 1:
    row1 = 📋; row2 = fits, fits_plan (both style="success"); row3 = cure,
    reject (style="primary"))."""
```
```python
# case_repo.py
async def has_verdict_committed(self, case_id: int, round_no: int) -> bool:
    """True when a VERDICT_COMMITTED case event exists for this round (payload
    ->>'round_no'). The tap handlers' G6 re-check."""
```
Handlers (in `create_board_router()`; rights = `resolve_verdict_actor(..., repeat_flag=False)`;
refusal toast = `TopicGroupTemplates.no_access()` — parent §4.16-C, no new wording; every handler
calls `force_ru()` and logs `doctor_verdict_tap` INFO with case_id/act/kind/actor):
- `on_verdict_choose` (`act==CHOOSE`): rights fail → `callback_answer.text = no_access` (via
  `@flags.callback_answer(pre=False)`), keyboard untouched; `has_verdict_committed(latest)` →
  repaint state 4, return; else `edit_card_keyboard` → state-2 keyboard
  (`pending_choice=data.kind`). Card TEXT never changes.
- `on_verdict_back` (`act==BACK`): repaint via derivation (state 1 or 3 or 4 — pure re-derive).
- `on_verdict_confirm` (`act==CONFIRM`): rights re-check; committed re-check; then
  `apply_to_snapshot` setting the LATEST round's `chosen_kind=data.kind` (idempotent
  latest-wins, G2), `insert_event(KIND_CHOSEN, {"round_no": rnd.no, "chosen_kind": data.kind,
  }, created_by=actor tg id)`, repaint state 3, log `doctor_kind_chosen` INFO.
- `board_service._post_anchor` + `ensure_topic` compute the anchor keyboard via
  `ensure_verdict_keyboard(case_id=…, rnd=latest_round(snapshot), committed=…)` — pass the
  needed pieces in (the service already reads the snapshot at both sites); `committed` from
  `has_verdict_committed` (rebuild) / `False` at first post.

**Steps:**
- [ ] Write failing tests: derivation matrix — (no round, not committed)→4 rows state 1;
  (chosen set)→list only; (committed)→list only; (pending_choice)→confirm row naming the choice
  label; `kind_for_choice` 4-way map; tap handlers — mocked `DoctorCaseRepository` +
  registry/rights fixtures: stranger tap → no_access toast + no keyboard edit; nurse tap → same
  (repeat flag absent); doctor CHOOSE → state-2 edit; CONFIRM → snapshot mutate called with
  chosen_kind + KIND_CHOSEN event + state-3 edit; CONFIRM on a committed round → state-4 repaint,
  no snapshot write. Handler-test style = existing doctor board handler tests
  (`tests/apps/doctor/features/` — extend the ф4 fixture file if present, else the lab board
  handler-test style).
- [ ] Run: new tests → FAIL (callbacks/renders absent).
- [ ] Implement.
- [ ] Run: `pytest tests/apps/doctor -q` → PASS.
- [ ] Commit: `feat(ф5): verdict-kind keyboard machine + rights-gated taps (G6)`

**DoD:** derivation matrix + tap matrix green; the board card keyboard is UNCHANGED (📂/📋 only).
**Risk:** stale-keyboard resurrect — covered by the committed re-check test.

---

### Task 10: Doctor topic dialog feature — text turns, speaker prefix, cancel/edit

**Files:**
- Create: `apps/doctor/features/dialog/__init__.py` (setup — mirror
  `apps/lab/features/dialog/__init__.py`: `DoctorGroupFilter` + `TopicGroupGuard` per group +
  `register_content_rules(content_mw)`)
- Create: `apps/doctor/features/dialog/handlers.py`
- Modify: `apps/doctor/features/__init__.py` (`PRIORITY = {"doctor_board": 0, "doctor_dialog": 1}`)
- Modify: `apps/doctor/repositories/case_repo.py` (`by_thread`)
- Modify: `apps/doctor/repositories/registry_repo.py` (`nurse_name`)
- Create: `apps/doctor/services/speakers.py`
- Test: `tests/apps/doctor/features/dialog/test_dialog_handlers.py` (new — the lab dialog test
  style, `tests/apps/lab/features/dialog/test_lab_dialog.py`),
  `tests/apps/doctor/repositories/test_case_repo.py` (extend: by_thread scoping)

**Interfaces:**
- Consumes: `feed_input`/`BrainTurnDeps`/`DialogTarget`/`BrainDialogSG` (engine),
  `DoctorOperatorProcessManager` (Task 5), `CaseHistoryReader` + `build_verdict_state` (Task 7),
  `CollectedSetReader` (`libs/lab_link:133`), `DialogMeta` (capture), `now_tashkent()`.
- Produces:
```python
# case_repo.py
async def by_thread(
    self, thread_id: int, doctor_ids: frozenset[int]
) -> DoctorCase | None:
    """The live case behind a topic — scoped to the group's doctors (thread ids
    are only unique per group — Clarify 10).
    WHERE topic_thread_id=$1 AND doctor_id = ANY($2::bigint[])"""

# registry_repo.py
async def nurse_name(self, *, group_db_id: int, telegram_id: int) -> str | None:
    """The active nurse's full_name for speaker attribution (None = not a nurse)."""

# apps/doctor/services/speakers.py
@dataclass(frozen=True, slots=True)
class Speaker:
    name: str
    role_ru: str  # closed set: "врач" | "главврач" | "медсестра" | "менеджер"

async def resolve_speaker(
    registry: DoctorRegistry, repo: DoctorRegistryRepository,
    checker: ManagerAuthChecker, *, tg_group_id: int, group_db_id: int,
    telegram_id: int,
) -> Speaker | None:
    """Registry first (duty rows: verdict_override → главврач, else врач), then
    nurse (repo), then an ACTIVE manager/owner row → («pseudonym», "менеджер")
    (Clarify 9 — rights come from the registry, not the label). None = stranger
    (the guard already blocked them; None is defensive)."""

def speaker_prefix(speaker: Speaker, text: str) -> str:
    """§4.18-A1: `[HH:MM] {name} ({role_ru}): {text}` — time = now_tashkent()."""
```
`handlers.py` — `create_doctor_dialog_router()` (name="doctor_dialog"), mirror of the lab dialog:
- `on_doctor_dialog_text` (`F.text, StateFilter(None, BrainDialogSG.in_dialog)`): resolve group
  cfg via `DoctorRegistry.config_for(chat.id)` (None → return); General/`thread is None` →
  return (C26 status quo — no General dialog in ф5); `case = await case_repo.by_thread(thread,
  registry.doctor_ids(chat.id))` (None → return — plain chatter in a dead topic);
  `force_ru()`; first entry seeds FSM data `{case_id, contact_id, first_turn_done: False,
  flow_run_id: uuid4(), dialog_msg_ids: []}` + `doctor_dialog_started` INFO (case_id,
  contact_id, flow_run_id); speaker = `resolve_speaker(...)` (None → return defensively);
  prefixed input = `speaker_prefix(speaker, msg.text)`; FIRST turn prompt:
  ```
  PLACE: {passport_name or girl_name} · {program RU}
  HISTORY:
  {facts.history}
  STATE:
  {build_verdict_state(...)}
  INPUT: {prefixed}
  ```
  (facts via `CaseHistoryReader` REQUEST-scoped; `cs` via `CollectedSetReader.collected_set(
  latest_round.send_id)`; `duty` via `registry.routing_duty_for_doctor`); later turns:
  `INPUT: {prefixed}` (+ `REPLY-TO: {quote}` when a swipe-reply carries text — lab pattern);
  `chosen_kind` note: the STATE builder reads it from the latest round (the tap hook); a tap
  AFTER the first turn is out of STATE — G2 accepted, the brain hears the doctor's words;
  `tool_context = ToolContext(telegram_id=от speaker, role=None, bot, container=app_container,
  surface=Surface.DOCTOR_OPERATOR, contact_id=case.contact_id, case_id=case.id)`;
  `deps = BrainTurnDeps(bot, manager, state, DialogTarget(cfg.tg_group_id, thread), dialog_key=
  case.id, output_language="ru", capture_meta=DialogMeta(surface=DOCTOR_OPERATOR,
  party="doctor", flow_run_id, initiator_id=user id, dialog_key=case.id,
  contact_id=case.contact_id, context={"case_id": case.id}))`; log `doctor_dialog_turn` INFO
  (input=prefixed, **log_extra) then `feed_input(...)`; also `case_repo.touch_activity(case.id)`
  (keeps the 12h sweep off a live interrogation).
- `on_doctor_dialog_media` (catch-all non-text message in the router, registered AFTER the text
  handler): `logger.info("doctor_dialog_media_ignored", chat_id=…, thread_id=…)`; no reply
  (Clarify 18).
- `on_doctor_edit` (`FlowStepCb EDIT`, `StateFilter(in_dialog)`): toast
  `LabDialogTemplates.edit_hint()`-equivalent — add `DoctorDialogTemplates.edit_hint()` RU
  «Просто напишите исправление сообщением» / UZ mirror (lab wording family, own templates file
  `apps/doctor/features/dialog/templates.py`).
- `on_doctor_cancel` (`FlowStepCb CANCEL`, `StateFilter(in_dialog)`): delete drafts
  (`delete_messages_chunked`), `state.clear()`, `leave_claude_surface(case_id, (manager,),
  operator_id=user)` → `doctor_dialog_cancelled` INFO.
- ✅ CONFIRM handler ships in Task 11 (this task registers everything else).
- **G1 code comment** at the router top: FSM keys per (chat, user, thread) — two writers = two
  dialog states on ONE Claude session (dialog_key=case_id); only the FSM owner can ✅; ф5а
  re-keys. Do not "fix" here.

**Steps:**
- [ ] Write failing tests: `by_thread` scoping (two cases, same thread id, different doctor sets
  → each group resolves its own; real-PG repo test); speaker resolution matrix (duty doctor /
  главврач / nurse / owner-manager / stranger) with mocked repo+checker; prefix format
  (frozen `now_tashkent` → `[14:05] Иванова Наталья (врач): Ок`); handler: first-turn prompt
  assembly golden (mock manager captures the prompt via `feed_input` → assert PLACE/HISTORY/
  STATE/INPUT sections + prefix; the lab-dialog test harness style — direct handler invocation
  with MagicMock message + real FSMContext(MemoryStorage)); General text ignored; media logged
  + no reply; cancel clears state + deletes drafts.
- [ ] Run: new tests → FAIL (ImportError).
- [ ] Implement (feature setup included; discovery needs zero edits beyond PRIORITY).
- [ ] Run: `pytest tests/apps/doctor -q` → PASS.
- [ ] Commit: `feat(ф5): doctor topic dialog — speaker-attributed turns into the brain`

**DoD:** golden first-turn prompt; the five logging events emitted
(`doctor_dialog_started/turn/…`); board router still wins first-match (PRIORITY pinned).
**Risk:** handler collision with the lab dialog's FlowStepCb handlers — impossible: both routers
are group-filtered to disjoint chat sets (test asserts DoctorGroupFilter attached on message AND
callback_query).

---

### Task 11: Commit flow — ✅ handler, on_success chain, tails/glyphs, rebuild re-post

**Files:**
- Modify: `apps/doctor/features/dialog/handlers.py` (the CONFIRM handler)
- Modify: `apps/doctor/features/board/render.py` (`verdict_tail`, `verdict_glyphs`,
  `topic_title(glyphs=...)` parameter)
- Modify: `apps/doctor/services/board_service.py` (`commit_verdict_surface`, rebuild re-post in
  `ensure_topic`)
- Modify: `apps/doctor/repositories/case_repo.py` (`latest_verdict_committed`)
- Test: `tests/apps/doctor/features/dialog/test_confirm_commit.py` (new),
  `tests/apps/doctor/services/test_board_service.py` (extend: rebuild re-post + tails),
  `tests/apps/doctor/features/test_render_verdict.py` (new — tail/glyph matrices)

**Interfaces (produces):**
```python
# render.py
def verdict_tail(kind: str, *, has_plan: bool) -> str:
    """Caption tail (Clarify 7): approved/no-plan «· 🟢 Подходит»; approved/plan
    «· 🟢🤒 Подходит, лечение»; cure_first «· 🤒🧪 Лечение и анализы»;
    rejected «· 🔴 Не подходит». Strings via DoctorBoardTemplates (bilingual)."""

def verdict_glyphs(kind: str, *, has_treatment: bool, has_analyses: bool) -> str:
    """Topic-title glyphs (parent §4.6-3): approved → 🟢[🤒][🧪]; cure_first →
    [🤒][🧪] (no circle); rejected → 🔴."""

# topic_title gains: def topic_title(*, passport_name, girl_name, manager,
#                                    glyphs: str = "🔵") -> str

# case_repo.py
@dataclass(frozen=True, slots=True)
class CommittedVerdict:
    round_no: int
    kind: str
    text: str
    tail: str
    glyphs: str

async def latest_verdict_committed(self, case_id: int) -> CommittedVerdict | None:
    """Latest VERDICT_COMMITTED case event (rebuild truth — Clarify 5)."""

# board_service.py
async def commit_verdict_surface(
    self, *, case_id: int, thread_id: int, verdict_text: str, kind: str,
    has_treatment: bool, has_analyses: bool, draft_ids: list[int],
    actor_id: int, bot: Bot,
) -> None:
    """§4.8 on_success chain, ordering FIXED (the event is already committed):
    (1) post verdict_text into the topic (sender.send_message, parse_mode=None);
    (2) pin it — a pin failure logs logger.error("doctor_verdict_pin_failed")
        and DEGRADES (never raises past);
    (3) delete_messages_chunked(bot, group, draft_ids);
    (4) repaint captions: tail = verdict_tail(...); board + topic cards via
        edit_card_caption (caption = board_caption(...) + " " + tail); topic
        title via sender.edit_forum_topic(name=topic_title(..., glyphs=
        verdict_glyphs(...)));
    (5) snapshot: latest round verdict_message_id=<posted id>, pinned_message_ids
        append (apply_to_snapshot);
    (6) insert_event(VERDICT_COMMITTED, {"round_no", "kind", "text", "tail",
        "glyphs"}, created_by=actor_id).
    Each step 2–4 failure logs + continues (passive-heal G10); steps 5–6 failures
    propagate to the caller's exception guard (logged there)."""
```
`ensure_topic` (rebuild): after re-posting `file_refs`, `cv = await
self._case_repo.latest_verdict_committed(case_id)`; when `cv` is not None and the matching
round's `verdict_message_id` is None → re-post `cv.text` + pin + snapshot update (same seam);
anchor caption gets `cv.tail`, title gets `cv.glyphs`; the anchor keyboard uses
`ensure_verdict_keyboard(..., committed=cv is not None and cv.round_no == latest.no)` (G6 — a
swept topic never resurrects kind buttons on a decided case).

CONFIRM handler (`FlowStepCb CONFIRM`, `StateFilter(BrainDialogSG.in_dialog)`,
`@flags.callback_answer(pre=False)` → `@inject`; the producer pattern `producer_dialog.py:347+`):
- instant toast (`confirm_toast` or `FlowPrompts.brain_doing()`), `callback_answer.disable()`,
  strip the pressed keyboard;
- resolve case (`by_thread` + FSM `case_id` cross-check), speaker rights are NOT re-checked here
  (the tool checks — ctx.telegram_id = the presser); build `tool_context =
  ToolContext(..., confirmed=True, contact_id, case_id)`;
- `outcome_ok = lambda: tool_context.signals.verdict_committed` (Clarify 4);
- `on_success`: read FSM `confirm_body` + `dialog_msg_ids`; call `commit_verdict_surface(...,
  verdict_text=confirm_body, kind=signals.verdict_kind or "", has_treatment/has_analyses from
  signals, draft_ids, actor_id=presser)`; then `state.clear()` +
  `leave_claude_surface(case_id, (manager,), operator_id=presser,
  capture_outcome=DialogOutcome.CONFIRMED)`; `doctor_dialog_confirmed` +
  `doctor_dialog_completed` INFO;
- outcome missing → engine posts the banner (existing `confirm_turn` path) — no new code.

**Steps:**
- [ ] Write failing tests: tail matrix (4 cases) + glyph matrix (approved±components, cure_first
  combos, rejected); `commit_verdict_surface` order test (mock sender/repo record call order:
  send → pin → delete → caption edits + title → snapshot → event; pin failure degrades — later
  steps still run, `logger.error` captured); rebuild test (snapshot with committed event +
  null verdict_message_id → re-post + pin + snapshot updated; committed case → keyboard state 4);
  CONFIRM handler test (scripted manager: CONFIRMED turn stub sets
  `signals.verdict_committed=True` via a side_effect that mimics the tool, or invokes the real
  registered tool with a mocked sink — prefer the real tool + AsyncMock sink; assert the full
  chain ran + state cleared + `leave_claude_surface` called with CONFIRMED).
- [ ] Run: new tests → FAIL.
- [ ] Implement.
- [ ] Run: `pytest tests/apps/doctor -q` → PASS.
- [ ] Commit: `feat(ф5): verdict commit — pin, tails, glyphs, passive-heal rebuild (§4.8)`

**DoD:** the fixed on_success order proven; a swept-then-rebuilt decided topic shows the pinned
verdict + state-4 keyboard + tailed caption. **Risk:** crash mid-chain → committed event + stale
UI — ACCEPTED G10 (heal = rebuild path, tested).

---

### Task 12: Doctor brain files + interface-token drift-locks

**Files:**
- Create: `ai/surfaces/doctor-operator/CLAUDE.md`
- Create: `ai/surfaces/doctor-operator/.claude/rules/1-verdict.md`
- Test: `tests/apps/doctor/test_brain_contract.py` (new — source-grep drift-locks,
  testing.md §27)

**Procedure:** invoke `dev-ai-brain` FIRST (larger-brain path). The LOGIC is fully pinned in
design §4.2 — write the verbatim TEXT from it; do NOT invent rules. Content checklist (each item
maps to a design §4.2 pin — tick all):
- `CLAUDE.md`: Role (operator of a doctor's group, session per topic; jobs in strict order:
  1 record verdicts → `record_response`; 2 relay doctor↔manager per the shared «Messaging» —
  job 3 doctor↔lab is NOT written, ф7); input blocks PLACE/ROLE/HISTORY/STATE/INPUT (ROLE = the
  `[HH:MM] Имя (роль):` prefix, roles from the registry; the repeat-girl flag rides here and is
  absent in ф5); knowledge boundaries (ambiguous → ask; «I don't know» allowed); output
  discipline (exactly ONE of: ❓ question · confirm screen (body + `[[CONFIRM]]` + one
  `[[TOAST: …]]`) · clean relay · `[[SILENT: <reason>]]`; never silent on a duty-holder's
  message while the case awaits a verdict and the message plausibly bears on it — bare «Ок» IS
  such a message); language (RU 100%; Ukrainian input understood, answered in RU, never asked to
  switch; plan `text_uz` = the one Uzbek output, Latin script).
- `1-verdict.md`: (1) 3-depth ladder with the pinned light question «На чём основано решение —
  пара слов? Может, что-то и смутило, но некритично?»; (2) executability rule + the two drill
  examples (parent §4.7-4 generalized `<example>` verbatim + the live corpus case «поднимать
  железо, возможно капельницами»; exactly three step forms; NEVER invent options; «❓ Чем
  поднимать — какой препарат, доза, срок?»); (3) closing-🧪 rule + «Что подтвердит выздоровление
  — пересдача чего?» («подходит + лечение» exempt); (4) evidence pointing at STATE deviation
  lines with file NUMBERS («Основание — ПЦР от 29 июня, трихомониаз и уреаплазма положительные —
  файл 7?»); (5) verdict-form knowledge (fragments; bare «Ок»/«Можна»/«Вот!»; conditional ≠
  verdict; «отказ навсегда» → motivation text; kind-ambiguity fallback pinned «она уже сейчас
  подходит, или сначала вылечиться?»; a button-chosen kind rides STATE — never re-guess; later
  words may supersede, contradiction → one clarifying question); (6) rights (nurse only for
  repeat girls — flag in ROLE, absent in ф5 → politely ask to wait for the doctor; главврач =
  last word on ADMISSION, never prescriptions; disagreement → «Мнения разошлись — финальное
  слово за кем?»); (7) supersede (rights-holder re-pronounce, latest-wins, run the ladder);
  (8) reject continuation stub — donor question IN WORDS («есть смысл отправить её на донора,
  или второй врач тоже откажет?») ONLY when STATE says the donor age gate is open; answer to
  history; no tool; the brain tells the doctor the transfer happens after this phase's code
  lands. Few-shots (3–5 `<example>`): parent §4.7 end-to-end dialog · the drill · a silent-pass
  lurk · bare-«Ок» after a chosen kind.
- House style: calm imperatives + one-phrase WHY; explicit applicability line per rule; ≤200
  lines per file; English skeleton with pinned RU strings verbatim; NO `*.md` filename citations
  (corpus lock) — cite section «Titles».

Drift-locks (`test_brain_contract.py`, source-greps over the two brain files ↔ code constants):
- the tool name `record_response` + arg spellings `kind` / `motivation` / `reason_code` /
  `evidence_file_nos` / `plan` appear in the brain and match `_RESPONSE_SCHEMA` keys (import the
  schema, assert each key appears in the brain text);
- `[[SILENT:` matches `brain_dialog.SILENT_PREFIX`; `[[CONFIRM]]` matches `CONFIRM_SENTINEL`;
  `[[TOAST:` matches `TOAST_PREFIX`;
- `OUTPUT-LANGUAGE` spelling matches the engine's literal (`brain_dialog.py:357` f-string —
  grep the source for `OUTPUT-LANGUAGE: ` and pin equality).

**Steps:**
- [ ] Write the drift-lock test FIRST → run `pytest tests/apps/doctor/test_brain_contract.py -q`
  → FAIL (files absent).
- [ ] Invoke `dev-ai-brain`; write both files per the checklist.
- [ ] Run: `pytest tests/apps/doctor/test_brain_contract.py tests/libs/llm/engine -q` → PASS
  (corpus-integrity suite auto-covers the new files: non-blank, heading, no filename citations,
  resolvable «Title» citations — fix wording if red).
- [ ] Commit: `feat(ф5): doctor-operator brain — verdict discipline (logic per design §4.2)`

**DoD:** brain files exist, corpus locks + token locks green. Behaviour remains UNVERIFIED by
construction until Task 14 probes + live acceptance (design §6 carries this consciously).
**Risk:** brain quality — bounded by probes (Task 14), not by this task.

---

### Task 13: E2E scenarios — happy / refusal / rights

**Files:**
- Create: `tests/apps/doctor/scenarios/test_verdict_flow_e2e.py`

**Harness (Clarify 6):** the ф4 scenarios container (`test_doctor_dispatch_e2e.py` — real PG,
real doctor providers, `AsyncMock(spec=Bot)`) + the lab-dialog driving pattern (invoke router
handlers directly with real `FSMContext(MemoryStorage)`; `await drain_pending_streams()` after
each turn — `claude_runner`). LLM mocked per testing.md §25:
`AsyncMock(spec=DoctorOperatorProcessManager)` whose `send` side_effect yields scripted
`StreamEvent(kind="end", text=…)`; the CONFIRMED turn's stub CALLS the real registered
`record_response` with the handler-built `tool_context` (real tool → real sink → real
candidate_events row), then yields `end`. `module=doctor` events assertable via
`structlog.testing.capture_logs`.

**Scenarios:**
1. **Happy path:** seed registry + contact + collected send (reuse the ф4 E2E seed helpers) →
   dispatch (ф4 fixture flow) → doctor taps `🤒 Лечение` → `✅ Да, лечение` (handlers; snapshot
   `chosen_kind=cure_first` + KIND_CHOSEN event) → doctor text turn (stub asks the drill ❓) →
   doctor answers → stub returns confirm screen (`body + [[TOAST: …]] + [[CONFIRM]]`) → ✅ →
   real tool writes the event → assert: `candidate_events` has `doctor_verdict`
   (kind=cure_first, duty=surrogate_verdict, plan with closing step, evidence file_ids resolved);
   verdict posted + pinned (mock Bot calls); captions repainted with `· 🤒🧪 Лечение и анализы`;
   title renamed with glyphs; snapshot `verdict_message_id` set; VERDICT_COMMITTED case event;
   FSM cleared; fold check: `compute_doctor_1st(events)` → CLOSED_SUCCESS, `awaiting_conclusion
   is False`, and `build_doctor_1st_lines(...)` renders the bare `🟢 🥼` line.
2. **Tool refusal keeps the dialog open:** CONFIRMED-turn stub calls the tool with EMPTY
   `evidence_file_nos` → tool refuses (no event; `signals.verdict_committed` False) → engine
   `brain_dialog_outcome_missing` logged + banner sent into the topic; state back to
   `in_dialog`; no pins/tails.
3. **Rights path:** nurse (seeded in `nurses`+`doctor_nurse`) taps a kind button → no_access
   toast, keyboard NOT edited, no KIND_CHOSEN event.

**Steps:**
- [ ] Write scenario 1 → run `pytest tests/apps/doctor/scenarios/test_verdict_flow_e2e.py -q`
  (integration test written AFTER the implementation — no red claim; it verifies the wired
  whole) → make green.
- [ ] Add scenarios 2 + 3 → green.
- [ ] Run: `pytest tests/` (FULL suite) → PASS — the phase's first full-suite gate.
- [ ] Commit: `test(ф5): verdict flow E2E — happy, refusal, rights`

**DoD:** three scenarios green over real PG; full suite green. **Risk:** flaky stream draining —
use `drain_pending_streams()` (lab precedent), no sleeps.

---

### Task 14: Brain eval probes (belt-style)

**Files:**
- Create: `others/acceptance/conveyor-2/verdict/README.md` (stand mechanics: how to run each
  probe against the LIVE brain via the bot on the LAB stand — METHOD.md style; gitignored dir)
- Create: `others/acceptance/conveyor-2/verdict/probes/probe_01_bare_ok.py` … `probe_09_conditional.py`
  (one runnable script per design §4.10 probe, each: composes the exact first-turn prompt
  (PLACE/ROLE/HISTORY/STATE/INPUT via the REAL `build_verdict_state` over a fixture case),
  drives `ClaudeProcessManager.send` directly against `ai/surfaces/doctor-operator`, prints the
  reply + a PASS/FAIL heuristic line)

The 9 probes (design §4.10, may extend, never shrink): (1) bare «Ок» after a chosen kind →
verdict flow, not silence; (2) «подходит» → exactly one light ❓; (3) vague prescription → drill,
no invented options; (4) cure-first without closing step → the closing question; (5) evidence
pointing by file numbers; (6) nurse text verdict on a non-repeat girl → polite refusal;
(7) Ukrainian input → Russian reply; (8) silent pass on doctor↔nurse side talk;
(9) conditional formulation → ladder continues.

**Steps:**
- [ ] Write the 9 scripts + README (each script self-contained: `uv run python
  others/acceptance/conveyor-2/verdict/probes/probe_01_bare_ok.py`).
- [ ] RUN all 9 against the real brain (Execute-stage; requires the CLI subscription — these are
  the ONLY steps in this plan that hit a live model). Record each transcript under
  `others/acceptance/conveyor-2/verdict/runs/<date>/`.
- [ ] A red probe → fix the BRAIN WORDING (never the pinned logic; a logic defect → STOP, back
  to the owner) and re-run until green or explicitly carried as a finding in the hand-off.
- [ ] Commit (repo files none — `others/` is gitignored; commit the hand-off note instead at
  close). Record the probe results table in the Execute hand-off.

**DoD:** 9/9 run with transcripts; failures either fixed (wording) or carried as explicit
hand-off findings. **Risk:** live-model cost — bounded (9 short dialogs, Sonnet).

---

### Task 15: Knowledge sync + stale-spec removal

**Files:**
- Create: `docs/system/apps/doctor/verdict.md` (via `dev-system-spec` — flow, invariants 1–7,
  keyboard states 1–4, event payload incl. `duty`, commit chain, rebuild heal, G1 residual)
- Modify: `docs/system/apps/doctor/core.md` (scope note flip: the topic now talks — ф5 shipped)
- Modify: `docs/system/apps/doctor/logging-events.md` (new events: `doctor_dialog_started`,
  `doctor_dialog_turn`, `doctor_dialog_confirmed`, `doctor_dialog_completed`,
  `doctor_dialog_cancelled`, `doctor_dialog_media_ignored`, `brain_dialog_silent_pass`,
  `brain_dialog_silent_line_ignored`, `doctor_verdict_tap`, `doctor_kind_chosen`,
  `doctor_tool_record_response_refused`, `doctor_tool_record_response_committed`,
  `doctor_sink_verdict_written`, `doctor_verdict_pin_failed`, `doctor_state_file_unmatched`)
- Modify: `ai/surfaces/qa-assistant/potential/skills/potential-track-b-conveyor/SKILL.md` (via
  `dev-manager-skill` — the doctor line closes itself: «врач вынес вердикт — карточка сама
  закрывает синюю строку», bare 🟢/🔴 line semantics, RU + UZ verbatim from code)
- Modify: `.claude/rules/timezone.md` — extend the existing «Doctor fold dispatch dates» row
  wording to cover the verdict branch (`DOCTOR_VERDICT` closed_at) — the registry-row sync
  exception (CLAUDE.md standing exception 2; list as «applied-sync: …» in the hand-off)
- Delete: `docs/system/apps/lab/normalizer/doctor-operator.md` (RETIRED normalizer-era sketch —
  the probe finding; ф5's spec home is `docs/system/apps/doctor/`). Reference grep first:
  `grep -rn "doctor-operator.md" docs/ tests/ tooling/ apps/ libs/ ai/` — repoint/drop every hit
  outside `docs/development/` history docs (Plan-time grep found: `docs/system/FEATURES.md` →
  repoint its row to `docs/system/apps/doctor/verdict.md`; design/hand-off mentions stay — they
  describe the retirement).

**Steps:**
- [ ] Invoke `dev-system-spec` → write `verdict.md`, amend `core.md`, logging registry.
- [ ] Invoke `dev-manager-skill` → sync the conveyor track-b skill (UZ strings verbatim from
  `templates.py`).
- [ ] Apply the timezone row wording + the sketch deletion + FEATURES.md repoint.
- [ ] Run: `pytest tests/` → PASS (drift-locks over docs/brains stay green) and `/lint` clean.
- [ ] Commit: `docs(ф5): verdict system spec + manager skill + logging registry sync`

**DoD:** every behaviour shipped in Tasks 1–14 is documented in the spec/skill; no doc points
at the retired sketch. **Risk:** none.

---

## Spec-coverage map (requirement → task)

| Design requirement | Task(s) |
|---|---|
| §4.1 change 1 — kinds, plan step, sink port, EventType, reason codes, case-event members | 1, 2 |
| §4.2 change 2 — brain logic pinned per file | 12 |
| §4.3 change 3 — surface config, pool, provider, Settings, brain-lock/E2 | 5 (+8 import) |
| §4.4 change 4 — dialog handlers, speaker prefix, [[SILENT:]], media-ignored, logging | 6, 10 |
| §4.5 change 5 — CaseHistoryReader/facts + STATE builder | 1, 7 |
| §4.6 change 7 — record_response + invariants 1–7 | 8 |
| §4.7 change 6 — keyboard states, tap-confirm, rights toast, chosen_kind, rebuild derivation | 9 |
| §4.8 change 8 — commit chain, pins, tails, glyphs, passive heal | 11 |
| §4.9 change 9 — folds, pending release, advisor, reports, legacy replay green | 3, 4 |
| §4.10 change 10 — unit/E2E/drift-locks/probes | every task's tests + 12, 13, 14 |
| §4.11 change 11 — knowledge sync | 15 |
| Grill G1 (accept+document) | 10 |
| Grill G2 (tap-vs-text) | 9 (idempotent latest-wins) + 12 (brain rule 5) |
| Grill G3 (silent eats a verdict) | 6 (logged reason) + 12 (rule) + 14 (probe 1) |
| Grill G4/F-Z8a (numbers only) | 8 (step 8) |
| Grill G5 (refusal loop) | 8 (directive texts) + 14 (probe 4) |
| Grill G6 (rebuild resurrects buttons) | 9, 11 |
| Grill G7 (supersede stale UI) | 11 (repaint always; new pin) |
| Grill G8/K-1 (reader renders «?») | 4 |
| Grill G9 (token drift) | 12 (locks in the same task as the tokens' brain text) |
| Grill G10 (non-atomic commit) | 11 (order + heal, Clarify 5) |
| R1 (stranger/manager tap) | 9 (rights matrix test) |
| Hand-off: EventType lands with/before first writer | 1 before 2 |
| Hand-off: consumer grep — every reader tasked | 4 (sweep table) |
| Hand-off: setup-script parity + E2 include list | Clarify 1 + 5 (equality pin) |
| Hand-off: probes under others/acceptance | 14 |

No orphan requirement; no orphan task (each task row maps back above).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §3 change row maps to a task (coverage map); terminology
  (case/round/duty/kind/chosen_kind) matches ф4 code and the design; LOCKED decisions untouched
  (3-valued kind, ф5а wall, no migration, supplement empty).
- [x] COMPLETENESS: PASS — every branch/error path has a task+test (refusal matrix ×9, tap
  rights, pin-failure degrade, silent-mixed, media, General-ignore, rebuild heal, supersede);
  Clarify log closes all 19 ambiguities, none open.
- [x] GRANULARITY: PASS — 15 tasks, each independently testable and reviewer-rejectable; no
  mega-task (the commit flow is split from the dialog feature); no placeholder text (scan run —
  no TBD/TODO/"handle errors"; every code step shows code or an exact checklist).
- [x] DEPENDENCY: PASS — topological order valid (graph table); `[P]` tasks 5/6 verified
  independent (touch disjoint files, no Task-1 imports); no migrations → no two-deploy split.
- [x] TESTABILITY: PASS — every task names test file(s), run command, expected FAIL→PASS.
- [x] FRESH-EXECUTOR: PASS — exact paths, signatures, payload shapes, label strings, log-event
  names, harness precedents (file:line) throughout; zero-context session needs no question.
- [x] SAFETY: PASS — no irreversible step (events append-only; no deploy; no prod data); risky
  UI chain has the passive-heal design + rollback = revert the task commit.
- [x] RELOCATIONS: PASS — no file moved/renamed; the one DELETION (retired sketch) carries its
  own reference grep with the Plan-time hit list (FEATURES.md repoint).
- [x] OBSERVABILITY: PASS — 15 named structured events (Task 15 registry list), flow_run_id
  bound at dialog entry, `module=doctor` via existing mapping (`logging_config.py:40`),
  started/turn/confirmed/completed/cancelled reconstruct the flow button-by-button; INFO level.
- [x] ERROR-SURFACING: PASS — engine banners cover every brain-turn failure (existing guards);
  tool/dispatch errors log at ERROR → TelegramErrorHandler (in-process bot); pin/caption
  failures logged, never silent; refusals are brain-facing directives (deliberate, logged INFO).
- [x] GROUND-TRUTH: PASS — External-API ledger filled (no NEW dep; each surface cited to its
  live in-repo call site file:line); internal facts pinned with file:line throughout (fetch_card
  telegram_id logging-only `card_service.py:40-78`; content filter skips groups
  `content_filter.py:88`; `_split_marker_line` `brain_dialog.py:114`; ToolSignals precedent
  `registry.py:56`; e2e exclusion `e2e_harness.py:71-74`; StreamEvent kinds
  `claude_process_manager.py:44`). One N/A deferral flagged (no consumer-shape probe — no new
  dep).
- [x] CROSS-REFS: PASS — final grep over this doc: every `Task N` pointer (1–15) targets the
  intended task; Clarify references (1–19) match; no stale renumbering (tasks were renumbered
  once from the working draft and re-checked).
- [x] RED-FIXTURES: PASS — non-ImportError red claims PROVEN at Plan 2026-07-14 by live probes:
  `EventType("doctor_verdict")` → ValueError; `Surface.DOCTOR_OPERATOR in SURFACES` → False;
  `split_silent_line` absent; topic keyboard = 1 row; advisor renderer absent. GREEN baseline
  proven: `pytest tests/apps/potential/services/track_state/test_doctor_fold_legacy_replay.py
  tests/apps/doctor -q` → 75 passed. New-module tests are ImportError-exempt (5 modules probed
  absent).
- [x] PATH-PIN: PASS — every cited existing path verified by ls/grep/read at Plan; created
  paths marked «Create:» in their task; `others/harvest/data/analysis/reason_themes.json`,
  `ai/common/rules/*` (7 files), `ai/surfaces/qa-assistant/potential/skills/
  potential-track-b-conveyor/` all confirmed to exist.
- [x] BLAST-GREP: PASS — DI graph construction sites enumerated (Task 5 BLAST list, grep-run);
  new potential providers' deps verified in the two potential full-graph tests; no hardcoded
  count invalidated (NO migration → fresh-DB `applied ==` count untouched; no new
  fire_and_forget render → `_drain_all_renders` untouched; no ban-list/_SCOPE addition).
- [x] REUSE-CATALOG: PASS — ledger names the cards read (`cards-libs.md`, `cards-lab.md`) +
  registry + doctor symbols shard; nearest components listed with reuse verdicts; the design's
  probe report covers all plan concepts (no re-run needed).
