# conveyor-2-fix-5 — plan «manager card & four cases»

**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` — §4.0 standards ·
§4.5 fix-5 detail (TWO Execute tracks) · §4.6 reconciliation · §4.7 riders R1–R3.
**Ledger:** `others/acceptance/conveyor-2/conveyor-2-fix.md` — F2-24 · F2-33 · F2-37 · F2-39 ·
F2-41 · F2-42 · F2-43 · F2-44 · F2-59(manager) · F2-65 · F2-67(route) · F2-68(cases 1/3/4 +
question accordion).
**Hand-off:** `docs/development/handoff/conveyor-2-fix-5.md`.
**Executor:** `dev-execute`, main context, zero prior knowledge. Subagents FORBIDDEN.

---

## 0. Context briefing

### 0.1 What this phase is

The manager-side card machine and the F2-68 four-cases wiring. **CODE ONLY** — no `ai/**` edit
lands here (all brain repair is fix-6, design §4.5b). Two Execute tracks, independent commits:

- **Track A — card machine** (T2–T9): doors never remove buttons · age pinned at process
  entry · the DM dialog button standard · cancel while thinking · accordion parity · bold
  labels · the blue-state list audit.
- **Track B — four cases** (T10–T16): the question model (two histories) · one action line in
  the list · the lab question · case-1 package · case-3 role separation · case-4 queen sweep ·
  the verdict-label opener.

T1 is the design-mandated preparatory refactor and runs FIRST; T17 closes with the
knowledge sync.

### 0.2 Architecture the executor must hold in mind

Two render worlds exist for one girl and **they are separate code paths today** — that split
is the root of three findings (F2-24, F2-41, F2-68 line law):

| Surface | Composition root | Per-stage builders |
|---|---|---|
| CARD (main card + track-B submenu) | `render/track_line.py::build_all_track_lines` | `render/track_b_{analyses,doctor_1st,doctor_2nd,treatment}_line.py` — conveyor-aware, rich accordions |
| LIST (rows) | `render/formatting.py::format_candidate_view` → `render/track_b_stage_view.py::build_b_winner_line` | `render/track_b_stage_view.py::build_*_active_line` — a SECOND, simpler set |

Both emit `TrackLine(sort_date, text, full_ru, full_uz)` (`render/track_line.py:18`). The list
picks ONE winner per girl through `services/track_state/priority.py::group_for_track`; when the
winner builder returns `None`, `build_list_text` falls back to `render/idle_line.py::build_idle_line`
→ the 💤 row. State comes from pure folds in `services/track_state/` over `candidate_events`.

Buttons: `render/main_card.py::build_main_card_keyboard` has three arms — `IN_PROGRAM`,
`AGE_STOP` (full grid, red per `AGE_STOP_BLOCKED_ACTIONS`), and `gates.full_stop` (the f9 §4.8
three-button collapse this phase DELETES). Presses are gated by
`handlers/card.py::_blocking_popup`. The gate itself is
`services/program_age_block.py::compute_conduit_gates`.

### 0.3 Read FIRST (executor, before task 1)

1. Design §4.5 + §4.6 in full — §4.6 rows decide every conflict; do not re-derive them.
2. `.claude/rules/handlers.md` + `.claude/rules/handlers-potential.md` (§30–40 — the
   potential-pipeline handler contract; §34 `StateFilter` on every CANCEL is load-bearing for T5).
3. `.claude/rules/middleware.md` §5 (denied callback → self-dismissing toast, never a modal
   alert — the whole F2-65 toast machine rides this) and §11.
4. `.claude/rules/templates.md` §11 (`_t(ru, uz)` mandatory + UZ-branch test) and §13.
5. `.claude/rules/logging.md` §4 + §10 (behavioural capture is middleware-level; handlers emit
   BUSINESS events only) and `.claude/rules/error-handling.md` §2 (the handler matrix).
6. `.claude/rules/testing.md` §1 (`pytest tests/` is the ONE command) and §27 (drift-locks are
   source-greps, never aiogram introspection).

### 0.4 Global constraints (exact values)

- Callback-answer toast payload: **200 characters** — Telegram's `answerCallbackQuery.text`
  limit. Every reason substitution clips to it (design §4.5).
- `callback_data` ≤ **64 UTF-8 bytes** (`handlers.md` §15; mock validator enforces it).
- Age thresholds: `SURROGATE_AGE_MAX_INCLUSIVE = 40`, `DONOR_AGE_MAX_INCLUSIVE = 31`
  (`apps/potential/common/constants.py`).
- Every user-facing string goes through `_t(ru, uz)`; every templates file owes a UZ-branch
  test via `_lang_var.set("uz")`.
- Card render is `parse_mode="HTML"`; accordion bodies carry Markdown-subset text converted at
  the embedding boundary (`render/full_text_block.py::format_full_text_block`).
- Business dates are `business_today()` / `TASHKENT` only (`.claude/rules/timezone.md` §4).

### 0.5 Out of scope (do NOT touch)

Any `ai/**` brain file (fix-6 + Conveyor-5 polygon) · the «досдача» / re-take MECHANICS
(Conveyors 3–4 — fix-5 ships only the states F2-68 names) · F2-17 Sonnet→Opus builder switch ·
migrating potential-pipeline cards onto `libs.telegram.board_card` (explicit non-reuse verdict,
see §0.7) · the pre-existing repo-wide ruff/format debt · any deploy or merge to `main`.

### 0.6 Skill audit trail (§2 of `dev-plan`)

| Skill | Read / skip | Why |
|---|---|---|
| `python-idioms` | READ in full | Every line of this phase is edited Python — guard clauses (T2 keyboard arms), `dict.get` vs truthiness (T3 pinned-age `is not None`, since age 0 is falsy), frozen defaults. |
| `error-handling-patterns` | READ in full | T5/T6 add handler paths; the handler matrix (UserError → reply+return, never catch bugs) governs every new `except`. |
| `structured-logging` | READ in full | Every new path owes `*_started`/`*_completed` pairs at INFO (drift-locked, `logging.md` §13); handlers log BUSINESS events only — raw capture is middleware-level. |
| `python-testing-strategies` | READ in full | TDD shape for every task. **Discrepancy found — the PROJECT rule wins:** the global skill says `asyncio_mode = "strict"` + `@pytest.mark.asyncio` on every test and describes a Supabase stack; this repo is `asyncio_mode = "auto"` + asyncpg (`.claude/rules/testing.md` §1). Executor follows `testing.md`. Recorded in §9 for the owner. |
| `telegram-features` | READ in full | Toast semantics (`answerCallbackQuery` `show_alert=False`, 200-char text), inline-keyboard rebuilds, `callback_data` budget — T2/T5/T6 all ride them. |
| `test-quality` | READ in full | T9/T10 are complex business logic (line-winner + two-histories folds) — its mutation lens shapes the belt fixtures; its own «when NOT» excludes the thin handler tasks. |
| `python-design-patterns` | READ in full | T1 extraction + T9's ONE shared line builder are the phase's two abstraction decisions (rule of three, no speculative abstraction). |
| `python-layered-architecture` | READ in full | T10/T12 add fold modules + a service seam — placement (fold in `services/track_state/`, render in `render/`, no Telegram type below the handler) is decided by it. |
| `async-python-patterns` | READ in full | T5 cancels an in-flight brain turn; T14/T15 touch the supervised fire-and-forget forward tasks + the refcounted dispatch lock. |
| `postgres-patterns` | READ in full | T15 rewrites `_FORWARD_PENDING_SQL`; T7/T10/T12 write new `candidate_events` payload keys (JSONB additive rule, `database.md` §20). |
| `redis-patterns` | READ (targeted: FSM/session sections) | T5/T6 read and write `RedisPotentialSession` UI state + FSM data; no new Redis structure is introduced. |
| `fastapi-patterns` | SKIP | No `api/` route is touched — `grep -rn "APIRouter" apps/potential/` returns only `apps/potential/api/` files this phase never edits. |
| `docker-patterns` / `docker-networking-images` | SKIP | No deployment, compose or container file in the phase's file map. |
| `python-performance` | SKIP | No hot path: renders are per-card / per-page (≤20 rows), folds already run per render. T9 adds no loop over events. |
| `mock-telegram-server` | READ in full | Every handler test in this phase drives `MockTelegramBot`; T2/T5/T6 assert on toasts and keyboards through it. |
| `dry` (+ all `cards-*.md`) | READ in full | The REUSE-CATALOG gate — see §0.7. |
| `tighten-types` / `try-except` | Not read here | EXECUTE-time audit skills by `dev-plan` §2 — `dev-execute` runs them over written code. |

### 0.7 REUSE-CATALOG ledger (§3 of `dev-plan`)

**Catalog checked:** cards read — `cards-libs-flows.md`, `cards-libs-telegram.md`,
`cards-libs.md`, `cards-doctor.md`, `cards-lab.md`, `cards-libs-llm.md`; plus
`docs/system/dry-registry.md`. Probe: the design's own run
(`others/acceptance/conveyor-2/reuse-probe-2026-07-24.txt`, design § New components) already
covers every concept this Plan introduces — «accordion full text parity card list», «single
blue confirm button group dialog», «program age pinned at process entry», «list blue waiting
state shared rule» — so no re-run is owed.

| Concept this phase needs | Nearest catalog component | Verdict |
|---|---|---|
| ONE stage-line builder for card+list (T9) | `render/track_line.py::build_all_track_lines` (card) and `render/track_b_stage_view.py` (list) | **REUSE the card builders, DELETE the list twins** — this is a de-duplication, not a new component. The N+1 instance the dry ladder warns about is exactly the list copy. |
| Accordion substitution source (T8) | `render/full_text_block.py::format_full_text_block` + `render/track_line.py::compose_accordion_body` | **REUSE** — parity is achieved by making the list read the card's `TrackLine.full_*`, not by a new helper. |
| Bold `«label:»` composition (T8) | `libs.telegram.speech::compose_relayed_speech` (icon + **bold name** + words) | **NOT reused** — that is RELAYED HUMAN SPEECH into a group (its card's own «NOT for» line names card/list renders of stored speech as the fix-5 sweep). The manager-card label is a template-level `**Label:**` prefix; it stays in `templates/`. |
| Forum-card geometry (any card work) | `libs.telegram.board_card` | **NOT reused** — recorded verdict in its card: «Potential-pipeline cards are the 3rd surface but were NOT migrated (different model — revisit if a 4th appears)». fix-5 does not make a 4th. |
| DM confirm keyboard (T6) | `libs.flows.text_input_llm` ✅/✏️/◀ + `libs.flows.group_confirm` | **EDIT the DM one in place.** `cards-libs-flows.md::libs.flows.group_confirm` says «DM surfaces keep it, F2-37 is a later phase» — **this is that phase**, so the card is restamped in T17. Groups are untouched. |
| Question→answer persistence (T10/T12) | `services/track_state/question_state.py::compute_question_state` | **EXTEND the existing fold** — it is already the declared ONE source («a second derivation … is a defect», module docstring). No new fold module for doctor questions; the lab question joins it (T12). |
| Per-topic forward of a collected set (T14) | `apps/lab/adapters/collected_set.py::collected_set` | **REUSE `collected_set`, RETIRE `donor_slice`** — the design retires the filter with the donor-try node. |

### 0.8 External-API verification ledger (§3 of `dev-plan`)

This phase adds **no new library, SDK or external service**. Every external surface it touches
is aiogram, already in use, and each line below is proven against the installed package /
current docs — never memory.

| Dep | Surface used | Proof |
|---|---|---|
| aiogram `CallbackQuery.answer` | `text` (≤200 chars), `show_alert=False` | Installed signature: `.venv/lib/python3.13/site-packages/aiogram/types/callback_query.py` — `answer(text: str | None = None, show_alert: bool | None = None, url=…, cache_time=…)`. The 200-char cap is Telegram's `answerCallbackQuery` limit; the repo already clips to it — precedent `templates/analysis_templates.py` popups. Executor re-greps before T2: `grep -n "def answer" .venv/lib/python3.13/site-packages/aiogram/types/callback_query.py`. |
| aiogram `InlineKeyboardMarkup` / `styled_button` | keyboard rebuild per render | Already the repo's only button path (`libs/telegram/colored_button.py::styled_button`, `ButtonStyle` Literal). No new API. |
| aiogram `StatesGroup` / `StateFilter` | T5's `BrainDialogSG.normalizing` CANCEL handler | `libs/flows/brain_dialog.py:91-95` defines the group; `handlers-potential.md` §34 pins the `StateFilter` requirement; drift-lock `tests/apps/potential/features/potential_pipeline/handlers/test_cancel_handlers_have_state_filter.py` source-greps it. |
| asyncpg (T15 SQL) | parameterized `$1`, JSONB `payload->>` | Existing query shape in `services/doctor_dispatch.py:80-97`; T15 edits the WHERE clause only — no new asyncpg surface. |
| **Deferred-verification flags** | none | Every fact above is verifiable at Plan time; nothing is left for an Execute «verify hook». |

---

## 1. Norms & safeguards (apply to EVERY task)

1. **Types are named here, not invented at Execute.** Every new closed string set is a
   `StrEnum` (never a bare `str`); every constant collection a `frozenset`; every new data
   shape a frozen dataclass with `slots=True`; every absence `| None`, never a sentinel
   string. `mypy --strict` must pass first time.
2. **One rule, many consumers.** A new derivation that already exists in a fold is a DEFECT.
   Doors read `compute_conduit_gates`; questions read `compute_question_state`; ages read
   `compute_program_age_block`. Never re-walk raw events in a renderer.
3. **Bilingual or it does not ship.** Every user-visible string is `_t(ru, uz)` in a
   `templates/` module; the task's test asserts the UZ branch under `_lang_var.set("uz")`.
4. **Toasts, never alerts.** Every blocked-button reply is `callback.answer(text,
   show_alert=False)` — `middleware.md` §5, owner decision 2026-07-05.
5. **Paint derives from the guard set.** A button is red because its action is in the blocked
   set the press guard reads — never painted by a parallel condition (fix-4 §4.6 pattern,
   `callbacks.py:150`). New doors extend the set; the paint follows.
6. **Logging.** Every new decision path emits INFO with `manager_id` + `contact_id` +
   `flow_run_id` where one exists; `*_started`/`*_completed` events come in PAIRS (park-wide
   drift-lock `tests/test_rule_guards_drift.py::test_flow_log_events_are_paired_started_completed`).
   Handlers never raw-log button presses (middleware owns that).
7. **Events are append-only and additive.** New payload keys are safe; no key is renamed or
   removed (`database.md` §20). Readers keep a fallback for pre-fix-5 payloads.
8. **No silent failure.** Any prod-reachable error path emits `logger.exception` (→ error
   topic) AND leaves the manager a bilingual reply — never dead silence
   (`error-handling.md` §3, `logging.md` §5).
9. **Format only what you changed.** `ruff format` on whole directories reformats inherited
   debt (hand-off gotcha) — run it per touched file.
10. **Commit per task**, message `conveyor-2-fix-5: <task> — <what>`; every commit green on
    `pytest tests/`.

---

## 2. Clarify log — every ambiguity found at Plan and its resolution

Nothing is left open. Each row cites the evidence that closed it.

| # | Ambiguity | Resolution |
|---|---|---|
| C1 | Which blue states are ACTUALLY broken in the list (design says doctor-1/2 proven, analyses confirmed-by-reading, treatment «still suspected»)? | **doctor_1st, doctor_2nd, analyses diverge; treatment does NOT.** Proven at Plan: doctor-1 by live probe (§3 RED evidence) — card `🔵 🥼 21 июл. ждём заключение 6 дн.`, list `format_candidate_view → None → 💤`. Analyses: card `_active_line` has the `came_on` branch (`track_b_analyses_line.py:26-39`), the list twin requires `appointment_date` and has no `came_on` arm (`track_b_stage_view.py:49-63`). Treatment: BOTH require `treatment_end_date` (`track_b_treatment_line.py:23` vs `track_b_stage_view.py:99`) — identical, no divergence. T9 fixes all three by deletion of the twins, which also makes treatment structurally immune. |
| C2 | Does «`_both_doctors_flight` retires» kill the whole both-doctors flight gate, or only its rare chain? | **Only the rare chain.** F2-67 «УПРОЩЕНИЕ» names exactly «кодовая цепочка "врач-2 назначил → врач-1 даёт добро" (rare chain §4.4-1) — ОТМЕНЯЕТСЯ», and F2-68 case-4 п.6 keeps «вылет — когда у ОБОИХ финальные 🟢». So `_both_doctors_flight` KEEPS its `d1_approved and d2_approved` requirement and LOSES the `rare_chain` branch (`program_age_block.py:200-206`). T15. |
| C3 | Where does a question land inside a HOST line's accordion (design: «drops into that line's accordion»)? | At the host builder's accordion composition point, through the existing `compose_accordion_body(summary, hints)` (`track_line.py:39`) — extended to a 3-slot compose (summary, hints, question block). The host line's colour and date are untouched (design §4.5 Track B). T10. |
| C4 | Two questions at once — one to the doctor, one to the lab? | The fold anchors on the LATEST question **per performer** after T10/T12 (today it is a single global anchor, `question_state.py:111`). Card shows one line per performer (design: «ONE line per performer, always»); the list shows exactly one ladder winner. T10 changes the anchor from «latest question» to «latest OPEN question per performer», keeping the single-anchor read for closed ones. |
| C5 | Does the day counter appear on the ask day? | **No** — «no counter on the ask day» (design §4.5 Track B), mirroring `waiting_conclusion()` vs `waiting_conclusion_days(n)` (`track_line.py:31-36`). Same shape, same templates module. |
| C6 | F2-37 says «✏️ removed» — does that include GROUP surfaces? | **No.** Groups already retired ✏️ at fix-2 (F2-53 §8, `cards-libs-flows.md::group_confirm`). F2-37 is DM-only, ledger line 842: «Всё — про личку менеджера». T6 touches the DM flow only. |
| C7 | Is the memory `feedback_passport_lab_standard_buttons` update a fix-5 task? | **No task.** Design §4.6 row: memory ALREADY updated 2026-07-22. Verified live: the memory file's title reads «✏️ УДАЛЕНА (F2-37 2026-07-22)». |
| C8 | The bare-🧪 topic-title collision (`preliminary_approved` vs treatment-less `cure_first`) | **ACCEPTED by the owner 2026-07-27, never re-raise** (hand-off, commit `fd7dc3a9`). No task. |
| C9 | Does the full-stop keyboard equal the AGE_STOP keyboard? | **Same SHAPE, different reasons.** F2-65 §1: «В ПОЛНОМ стопе живыми остаются только ТРИ кнопки … Всё остальное — красное с тостами, но ВИДИМОЕ» — which is precisely the shipped AGE_STOP layout (`main_card.py:325-387`). T2 converges the `gates.full_stop` arm onto that layout and routes the toast text by CAUSE. |
| C10 | What happens to the three button-style helpers whose full-stop arms f9 §4.8 deleted as unreachable? | They become reachable again the moment T2 stops collapsing the keyboard, so T2 RESTORES a red arm in `_action_btn_style`, `_compute_other_style` and `compute_track_b_btn_style` — driven by the blocked-action set (norm 5), not by a re-derived `full_stop` read. Comments naming «f9 §4.8 … GONE» are rewritten in the same edit. |

---

## 3. RED evidence gathered at Plan (the §6 RED-FIXTURES gate)

Every «currently broken» claim below was RUN against live `master` at Plan time. Probe script:
`others/../scratchpad/probe_f2_24.py` (throwaway, not committed — reproduce with the snippet in
T9 step 1).

```
priority_group     = 4                                    # PriorityGroup.DOCTOR_1ST
CARD  line         = ['🔵 🥼 21 июл. ждём заключение 6 дн.']
LIST  view         = None                                 # format_candidate_view
LIST  idle fallback= ('💤', '')                            # what the manager actually sees
```

Row shape: `Doctor1stState(kind=ACTIVE, awaiting_conclusion=True, sent_on=2026-07-21,
send_id=10)`, `today=2026-07-27`, every other track empty — i.e. the exact conveyor shape of
the three live girls in ledger F2-24.

**Second RED fact (no probe needed, structural):** the drift-lock
`tests/apps/potential/features/potential_pipeline/render/test_list_line_matches_priority_group.py`
claims to pin «list + card read the SAME per-stage winner … a non-idle row always renders a
line» — and it is GREEN today while the defect above is live, because its fixtures carry
`scheduled_date` (the pre-conveyor data shape). This is a **false-green belt**, exactly the gap
ledger F2-24 item (б) demands be closed. T9 extends it with conveyor-shaped rows; that
extension must be RED before the T9 fix.

---

## 4. Task graph

```
T1  preparatory extraction (confirm-flow families)        ← FIRST, both tracks build on it
│
├── TRACK A — card machine (own commits, order matters only where shown)
│   T2  door machine: buttons never removed, red + toast   ← needs T1 (touches flow files)
│   T3  age pinned at process entry                        ← needs T2 (shares the gate reads)
│   T4  [P] lab no-show keeps analysis buttons green
│   T5  [P] ◀ during «мозг думает» = real cancel · ◀ never removed
│   T6  [P] DM dialog: ✏️ gone, ◀ eternal, buttons on the LAST reply only, ❓ gone
│   T7  [P] store ALL reschedule reasons + `important` flag
│   T8  accordion parity (ONE source) + bold «label:» sweep ← needs T7 (reads the flag)
│   T9  the shared line law: LIST line IS CARD line + blue audit ← needs T8
│
└── TRACK B — four cases (own commits)
    T10 question model: two histories, host-line accordion, day counter ← needs T9
    T11 ONE action line in the list (the open question joins the ladder) ← needs T10
    T12 [P] NEW «вопрос лаборатории»                        ← needs T10
    T13 [P] case-1: the ask package carries her analyses when they exist
    T14 case-3: role separation — the donor-try node retires
    T15 case-4: queen sweep after ANY verdict · rare chain retires ← needs T14
    T16 [P] F2-59 manager side: bold verdict-label opener + 🤒 above 🧪

T17 knowledge sync (specs · dry cards · case-bank duties)  ← LAST, needs every task
```

`[P]` = truly independent of its siblings (different files, no shared symbol edited).
T4/T5/T6/T7 may run in any order among themselves; T12/T13/T16 likewise.

---

## 5. TRACK A — card machine

### T1 — preparatory extraction: the confirm-flow duplicate family

**Why now:** design § New components — the reuse probe found a confirm-flow family of 8 in
`handlers/track_a..d/`, and «fix-5 edits these exact files → extraction moment lands IN fix-5's
Plan». The dry ladder's rule of three is met many times over; T5/T6/T7 each add an instance.

**Files**
- READ first: `handlers/track_a/coke_extend_flow.py` · `coke_stop_flow.py` ·
  `period_cancel_flow.py` · `period_reschedule_flow.py` · `handlers/track_b/doctor_reschedule_flow.py` ·
  `treatment_prolong_flow.py` · `verdict_treatment_flow.py` · `handlers/track_c/other_reschedule_picker.py`
  (all under `apps/potential/features/potential_pipeline/`).
- NEW: `apps/potential/features/potential_pipeline/handlers/confirm_flow.py`.
- EDIT: the eight files above, to call it.

**Interfaces (produced)** — AMENDED at Execute 2026-07-27 (see the amendment note below)

```python
# handlers/confirm_flow.py — the three duplicated handler BODIES, written once.
SubCardRender = Callable[[Bot, int, PotentialCardData, int], None]

async def cancel_stage1_to_subcard(
    cb: CallbackQuery, state: FSMContext, card_fetcher: CardFetcher, bot: Bot,
    *, render: SubCardRender,
) -> None: ...

async def cancel_stage2_to_subcard(
    cb: CallbackQuery, state: FSMContext, card_fetcher: CardFetcher, bot: Bot,
    *, render: SubCardRender,
) -> None: ...

async def confirm_stage1_to_calendar(
    cb: CallbackQuery, state: FSMContext, bot: Bot, card_fetcher: CardFetcher,
    process_manager: ClaudeProcessManager,
    *, next_state: State, track_context: TrackContext, title_text: str,
    stash_ru_key: str, stash_uz_key: str,
    extra_stash: Mapping[str, object] | None = None,
) -> None: ...
```

Every flow file KEEPS its own `@router.callback_query(...)` decorators, its `@inject`
signature and its registration order — only the handler BODY becomes a delegation. The three
flows whose sub-card renderer takes a `state=` argument (coke · period · other) add a
three-line module-level adapter of the `SubCardRender` shape.

**Amendment note (Execute 2026-07-27) — why the sketched interface was replaced.** Reading all
eight files showed `ConfirmFlowSpec` + `create_confirm_flow_router(spec)` cannot be built as
written:
1. **Dishka annotations are static per function.** Each flow's stage-2 save injects a DIFFERENT
   service (`CokeStopper`, `PeriodCanceller`, `PeriodReschedule`, `OtherRescheduler`,
   `TreatmentProlonger`, `DoctorRescheduler`, `AnalysisVerdictRecorder`). A single registering
   factory could reach them only through `container.get()` in business code, which
   `.claude/rules/dependency-injection.md` §5 forbids. The save therefore stays in the module
   whose annotation declares it.
2. **The measured duplication is three handler BODIES, not the whole router.** The step-1 reuse
   probe reports families of 8 / 7 / 6 — stage-1 CANCEL, stage-1 CONFIRM→calendar, stage-2
   CANCEL. `stage1_input` and `stage2_calendar_step` are in NO family: they carry per-flow logic
   (the `existing_text` merge, the conveyor branch, the `prev is None` race arms, per-flow
   post-save logging). Extracting them would be the speculative abstraction the `dry` ladder
   forbids.

Net effect on the phase: unchanged. The duplication T5/T6/T7 would multiply is exactly what is
removed, and `coke_extend_flow.py` (one-stage, entry guard) still joins via the stage-1 helper.

**TDD steps**

1. `uv run python -m tooling.dry.probe.reuse_probe "confirm flow cancel save render sub card"` —
   record the family in the task's commit message.
2. **Prove the extraction is behaviour-neutral before touching anything else.**
   `/prove-pure-move` is NOT the instrument here and cannot return `IDENTICAL`: it compares a
   line MULTISET, and a de-duplication legitimately removes seven copies of a line — the exact
   inverse of the copy case its own «when NOT to use» §iv describes. The proof for a de-dup is:
   (a) the full suite green with **zero test edits**;
   (b) a SET-level comparison (`sort -u` over significant lines, baseline vs now) showing every
   disappearing line still exists in the shared helper and every new line is delegation plumbing;
   (c) a per-flow difference table in the commit message naming what each flow keeps and why.
   A confirm flow whose behaviour changes is NOT part of this task — it moves to the task that
   needs the change (T5/T6/T7).
3. Existing tests are the guard: `pytest tests/apps/potential/features/potential_pipeline/handlers/ -q`
   must be green BEFORE and AFTER with **zero test edits**. A test that needs editing means the
   move was not pure — revert and narrow.
4. `pytest tests/apps/potential/features/potential_pipeline/handlers/test_cancel_handlers_have_state_filter.py -q`
   — the §34 drift-lock source-greps every flow file; the extracted router must keep the
   `StateFilter(...)` adjacent to `FlowStepCb.filter(F.step == FlowStepAction.CANCEL)` in a
   shape the grep still matches. If the grep no longer matches the extracted form, the
   drift-lock's regex is updated IN THIS TASK and its docstring says why.

**Definition of Done**
- The three duplicate families are gone: each of the eight flow files delegates its stage-1
  CANCEL — and, where it has them, its stage-1 CONFIRM→calendar and stage-2 CANCEL — to
  `handlers/confirm_flow.py`; no flow keeps a private copy.
- The step-2 proof holds in all three parts (a)+(b)+(c).
- `pytest tests/` green with zero test-file edits except the §34 drift-lock regex (if needed).
- `tooling/dry/check.sh` shows the jscpd duplicate-pair count DROP; record before/after numbers
  in the commit message.

**Risk / rollback:** highest-blast-radius task of the phase (8 live flows). Rollback is
`git revert` of its single commit — nothing else depends on the extraction's INTERNALS, only on
the flows continuing to work. If step 2 cannot prove purity, STOP: ship fix-5 without T1 and
record it as a `### dry` backlog row; the other tasks do not require it (they only get uglier).

---

### T2 — F2-65: buttons are never removed; a closed door is RED with a human toast

**Requirement (ledger F2-65 §1, design §4.5 Track A):** the card always looks normal — the full
button set is in place. A CLOSED action is a RED button whose press does nothing but show a
self-dismissing toast with a human reason. In a FULL STOP exactly three buttons stay live
(✏️ Изменить / 🗑 В архив / ◀ К списку); everything else is red **but visible**. The f9 §4.8
three-button collapse is ANNULLED.

**Files**
- `apps/potential/features/potential_pipeline/render/main_card.py` — delete the `gates.full_stop`
  collapse arm (lines 389-402), converge onto the AGE_STOP layout, restore the red arms
  (C10).
- `apps/potential/features/potential_pipeline/callbacks.py` — the blocked-action set(s).
- `apps/potential/features/potential_pipeline/handlers/card.py` — `_blocking_popup` routes the
  toast by cause.
- `apps/potential/features/potential_pipeline/templates/main_card.py` — the new toast texts.
- `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py` — the doctor-2 /
  treatment stage buttons inside the medicine menu follow the same law.

**Interfaces (produced)**

```python
# callbacks.py — one set per DOOR, so paint and guard can never disagree (norm 5).
STOP_BLOCKED_ACTIONS: frozenset[CardAction]      # full stop: everything except the live three
DIF_ONLY_BLOCKED_ACTIONS: frozenset[CardAction]  # surrogate refused, donor still open → ДИФ only

# templates/main_card.py — verbatim from design §4.5 (owner-authored 2026-07-26)
class MainCardTemplates:
    @staticmethod
    def popup_door_doctor_refused(reason: str) -> str: ...
    @staticmethod
    def popup_door_age_surrogate() -> str: ...
    @staticmethod
    def popup_door_full_stop() -> str: ...
```

**Verbatim toast texts (R1 — copy-pasteable, do NOT re-author)**

```python
@staticmethod
def popup_door_doctor_refused(reason: str) -> str:
    """F2-65: a door closed by a doctor's ruling — his own words, clipped to the
    200-char callback-answer transport limit."""
    return _t(
        ru=f"⚠️ Врач отказал: {reason}",
        uz=f"⚠️ Shifokor rad etdi: {reason}",
    )[:POPUP_MAX_LEN]

@staticmethod
def popup_door_age_surrogate() -> str:
    return _t(
        ru="⚠️ Девушка старше 40, не может быть сурмамой",
        uz="⚠️ Qiz 40 yoshdan katta, surmama bo'la olmaydi",
    )

@staticmethod
def popup_door_full_stop() -> str:
    return _t(
        ru="⚠️ Работа с девушкой завершена — действие недоступно",
        uz="⚠️ Qiz bilan ish yakunlangan — amal mavjud emas",
    )
```

The donor-age and donor-refusal pairs are **already shipped and stay unchanged** —
`popup_donor_age_limit` / `popup_donor_rejected_2nd` in
`templates/analysis_templates.py` (design §4.5). `POPUP_MAX_LEN = 200` is a new module
constant in `apps/potential/common/constants.py`.

**TDD steps**

1. RED — the keyboard shape. New test file
   `tests/apps/potential/features/potential_pipeline/render/test_full_stop_keyboard.py`:

```python
"""F2-65 §1: a FULL-STOP card keeps every button — closed ones RED, three live.

Replaces the f9 §4.8 three-button collapse (owner ANNULLED it 2026-07-23:
«что за бред… я так изначально хотел [красные с тостом]»).
"""

from __future__ import annotations

import pytest

from apps.potential.features.potential_pipeline.callbacks import (
    STOP_BLOCKED_ACTIONS,
    CardAction,
    PotCard,
)
from apps.potential.features.potential_pipeline.render.main_card import (
    build_main_card_keyboard,
)

_LIVE_IN_STOP = frozenset(
    {CardAction.ARCHIVE, CardAction.BACK_TO_LIST}  # ✏️ Изменить is a web_app button
)


def _actions_by_style(kb) -> tuple[set[CardAction], set[CardAction]]:
    danger: set[CardAction] = set()
    normal: set[CardAction] = set()
    for row in kb.inline_keyboard:
        for btn in row:
            if btn.callback_data is None:  # the ✏️ WebApp button
                continue
            action = PotCard.unpack(btn.callback_data).action
            (danger if btn.style == "danger" else normal).add(action)
    return danger, normal


def test_full_stop_card_keeps_the_whole_button_grid(stopped_card) -> None:
    kb = build_main_card_keyboard(stopped_card, webapp_url="https://x")
    danger, normal = _actions_by_style(kb)
    present = danger | normal
    # the collapse is gone: the dispatch-shaped buttons are all still THERE
    assert CardAction.PERIOD_MENU in present
    assert CardAction.ANALYSES_MENU in present
    assert CardAction.DIF in present
    assert CardAction.FLIGHT in present
    assert CardAction.OTHER in present


def test_full_stop_paints_every_blocked_action_red(stopped_card) -> None:
    kb = build_main_card_keyboard(stopped_card, webapp_url="https://x")
    danger, normal = _actions_by_style(kb)
    present = danger | normal
    assert danger == STOP_BLOCKED_ACTIONS & present
    assert normal & STOP_BLOCKED_ACTIONS == set()


def test_full_stop_keeps_archive_and_back_live(stopped_card) -> None:
    kb = build_main_card_keyboard(stopped_card, webapp_url="https://x")
    _, normal = _actions_by_style(kb)
    assert _LIVE_IN_STOP <= normal
```

   Run: `pytest tests/apps/potential/features/potential_pipeline/render/test_full_stop_keyboard.py -q`
   → **expect FAIL** (`ImportError: STOP_BLOCKED_ACTIONS`, then the collapse assertion).
   The `stopped_card` fixture builds a `PotentialCardData` whose `conduit_gates_for_card(...)`
   `.full_stop` is True — copy the arrangement from
   `tests/apps/potential/features/potential_pipeline/render/test_conduit_gate_paint.py`
   (a `CLOSED_NEGATIVE` `Doctor1stState` with no donor try).

2. GREEN — minimal implementation: add `STOP_BLOCKED_ACTIONS` to `callbacks.py`; in
   `build_main_card_keyboard` replace the collapse arm with the AGE_STOP-shaped grid whose
   `_stop_style(action)` reads `STOP_BLOCKED_ACTIONS`. Re-run → PASS.

3. RED — the press guard. Extend
   `tests/apps/potential/features/potential_pipeline/handlers/test_age_stop_guard_behaviour.py`
   with a parametrized full-stop twin: every action in `STOP_BLOCKED_ACTIONS` pops a toast,
   enters NO flow, and the toast text is `popup_door_full_stop()`. Assert
   `show_alert is False` (norm 4).

4. GREEN — `_blocking_popup` (`handlers/card.py:77`) routes by cause:
   `pre_entry_stop` → the shipped «до анализов» text · a doctor reject → the doctor's own
   words via `popup_door_doctor_refused(reason)` · age → `popup_door_age_surrogate()`.
   The reason string is the folded verdict motivation (`Doctor1stState.full_ru` — already
   the doctor's words; it is a card-level read, NOT a new event walk).

5. RED/GREEN — UZ branch: `tests/apps/potential/features/potential_pipeline/templates/test_main_card_templates_uz.py`
   gains one case per new popup under `_lang_var.set("uz")` (`templates.md` §11).

6. Delete the now-false comments in `main_card.py:217`, `:231`, `:257`, `:284` («f9 §4.8 … GONE
   … unreachable») and re-instate the red arm each describes, driven by the blocked set.

7. Full suite: `pytest tests/` → green.

**Definition of Done**
- A full-stop card renders the SAME grid as a normal card, with every action in
  `STOP_BLOCKED_ACTIONS` red and ✏️/🗑/◀ live. Concrete example: a girl whose doctor-1 verdict
  is `rejected` with motivation «Гидросальпинкс» shows a red `[🧪🥼💊]`, and pressing it pops
  `⚠️ Врач отказал: Гидросальпинкс` as a self-dismissing toast.
- `AGE_STOP` behaviour byte-unchanged (its own tests still green, untouched).
- Every blocked press writes an INFO `card_door_blocked` event with `manager_id`,
  `contact_id`, `action`, `cause`.

**Risk / rollback:** a wrong blocked-set membership makes a LIVE action red (manager blocked
from legitimate work). Mitigated by norm 5 — the set-equality assertion in step 1 fails the
moment paint and guard disagree. Rollback: revert the commit; the collapse arm returns.

---

### T3 — F2-65 §7: the age is PINNED at process entry

**Requirement:** today `age_from_dob(dob, today=business_today())` recomputes daily
(`program_age_block.py:71`), so a girl who entered at 31 would close on her birthday
mid-process. Owner: «если пошла анализы сдавать и был 31 — ничего не делаем». The age for
program blocks is FIXED at the moment she enters the process (the ACTIVE cycle's send-to-lab);
re-entry re-pins; a birthday mid-process closes nothing. Daily recompute stays ONLY for girls
who have not started. **Belt (owner 2026-07-27, «паспорт закрывает»):** a passport surfacing
mid-process that reveals an over-limit age → full stop immediately. The pin shields birthdays,
never a discovered truth.

**Files**
- NEW: `apps/potential/services/track_state/age_pin.py`.
- `apps/potential/services/program_age_block.py` — accept the pin.
- `apps/potential/models/card_data.py` — carry it on the card (read once per render).

**Interfaces (produced)**

```python
@dataclass(frozen=True, slots=True)
class AgePin:
    """The age frozen at the ACTIVE cycle's entry, or nothing when she has not entered."""
    age: int | None = None
    pinned_on: date | None = None       # the anchor event's business date
    anchor_event_id: int = 0

def compute_age_pin(events: list[CandidateEvent], *, dob: date | None) -> AgePin: ...
```

Anchor = the LATEST `SENT_TO_LAB`-class event of the ACTIVE cycle (the same cycle boundary
`services/track_state/fresh_cycle.py` already computes — reuse it, do NOT re-derive).
`compute_program_age_block` gains one keyword-only parameter `pin: AgePin | None = None`;
when `pin.age is not None` it uses that age for the thresholds instead of `age_from_dob(...)`,
EXCEPT when a PASSPORT age is present and exceeds the limit — the belt.

**TDD steps**

1. RED — `tests/apps/potential/services/track_state/test_age_pin.py`:

```python
"""F2-65 §7: the program age is pinned at process entry (owner 2026-07-23)."""

from __future__ import annotations

from datetime import UTC, date, datetime

from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.program_age_block import compute_program_age_block
from apps.potential.services.track_state.age_pin import compute_age_pin

_DOB = date(1995, 7, 25)          # turns 31 on 2026-07-25


def _sent_to_lab(ev_id: int, when: datetime) -> CandidateEvent:
    return CandidateEvent(
        id=ev_id, contact_id=1, event_type=EventType.SENT_TO_LAB,
        payload={"send_id": 10}, created_at=when, created_by=None,
    )


def test_pin_freezes_the_age_of_the_entry_day() -> None:
    events = [_sent_to_lab(1, datetime(2026, 7, 20, tzinfo=UTC))]
    pin = compute_age_pin(events, dob=_DOB)
    assert pin.age == 30                      # she was 30 on 20 July
    assert pin.pinned_on == date(2026, 7, 20)


def test_birthday_mid_process_does_not_close_the_donor_door() -> None:
    events = [_sent_to_lab(1, datetime(2026, 7, 20, tzinfo=UTC))]
    pin = compute_age_pin(events, dob=_DOB)
    block = compute_program_age_block(
        dob=_DOB, anketa_age=None, effective_program="donor",
        donor_rejected=False, today=date(2026, 7, 27), pin=pin,   # she is 31 today
    )
    assert block.donor_blocked_by is None     # the pin shields the birthday

def test_no_pin_before_entry_keeps_the_daily_recompute() -> None:
    pin = compute_age_pin([], dob=_DOB)
    assert pin.age is None
    block = compute_program_age_block(
        dob=_DOB, anketa_age=None, effective_program="donor",
        donor_rejected=False, today=date(2026, 7, 27), pin=pin,
    )
    assert block.donor_blocked_by is None     # 31 is still within DONOR_AGE_MAX_INCLUSIVE


def test_passport_over_limit_mid_process_stops_despite_the_pin() -> None:
    """The belt (owner 2026-07-27): a pin shields birthdays, never a discovered truth."""
    events = [_sent_to_lab(1, datetime(2026, 7, 20, tzinfo=UTC))]
    pin = compute_age_pin(events, dob=date(1980, 1, 1))    # passport says 46
    block = compute_program_age_block(
        dob=date(1980, 1, 1), anketa_age=29, effective_program="surrogate",
        donor_rejected=False, today=date(2026, 7, 27), pin=pin,
    )
    assert block.full_stop is True
```

   Run → **expect FAIL** (`ModuleNotFoundError: age_pin`).

2. GREEN — write `age_pin.py` + the `pin` parameter. Re-run → PASS.

3. RED — re-entry re-pins: a second `SENT_TO_LAB` in a NEW cycle moves `anchor_event_id` and
   the pinned age. Add the case; implement by taking the latest anchor within the active cycle.

4. Wire every consumer: `grep -rn "compute_program_age_block(" --include=*.py apps/ libs/` —
   EVERY call site passes the pin (card render, the MCP tool gates, the advisor STATE). The
   card computes it ONCE in `card_data` and passes it down (norm 2).

5. `pytest tests/` → green. `pytest tests/apps/potential/services/ -q` in particular:
   `test_program_age_block*` must stay green — the pin defaults to `None`, so every existing
   caller keeps today's behaviour until it opts in.

**Definition of Done**
- A girl with `dob=1995-07-25` who entered the process on 2026-07-20 keeps the donor door OPEN
  on 2026-07-27 (age 31 today, 30 at entry); the same girl with NO entry event has her age
  recomputed daily as before.
- A mid-process passport showing 46 full-stops immediately.
- `grep -rn "age_from_dob(" apps/potential/` shows no business call site outside
  `program_age_block.py` and `age_pin.py`.

**Risk / rollback:** a wrong anchor pins the wrong age and silently opens a door that must be
shut. Mitigated: the belt test above, plus the anchor reuses the SHIPPED cycle boundary rather
than a new one. Rollback: revert; `pin=None` is already the safe default everywhere.

---

### T4 — F2-43: the lab's «не пришла» keeps BOTH analysis buttons green

**Requirement:** `LAB_NO_SHOW` sets `compute_analyses → CLOSED_NEGATIVE`, which turns
`[🧪🥼💊]` (main card) and `[🧪 Анализы]` (medicine menu) blue. The manager still OWES a
reason, so the action is NOT closed: both buttons stay GREEN until he closes it with a reason
(or cancels). This matches the shipped C9 «🔴 until a conscious close» — now the buttons
reflect it too.

**Files**
- `apps/potential/features/potential_pipeline/render/main_card.py::compute_track_b_btn_style`
- `apps/potential/features/potential_pipeline/render/sub_track_b_menu.py::_stage_btn_style`
- Read-only: `apps/potential/services/track_state/compute_analyses.py` (the state that carries
  `closed_reason_code == ReasonCode.LAB_NO_SHOW.value`).

**Interfaces (produced)**

```python
# main_card.py — the ONE predicate both button sites read (norm 2)
def analyses_owes_reason(analyses: AnalysesState) -> bool:
    """F2-43: the lab's bare-fact auto-close is NOT the end of the action —
    the manager still owes the no-show reason, so the buttons stay green."""
```

**TDD steps**

1. RED — extend `tests/apps/potential/features/potential_pipeline/render/test_button_styles.py`:

```python
def test_lab_no_show_keeps_track_b_button_green() -> None:
    card = _card(analyses=AnalysesState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_reason_code=ReasonCode.LAB_NO_SHOW.value,
        closed_at=date(2026, 7, 22),
    ))
    style = compute_track_b_btn_style(
        card=card, track_c=card.track_c, anketa_incomplete=False
    )
    assert style == "success"


def test_manager_reasoned_close_turns_track_b_button_blue() -> None:
    card = _card(analyses=AnalysesState(
        kind=TrackBStageKind.CLOSED_NEGATIVE,
        closed_reason_code=ReasonCode.MANAGER_CANCELLED.value,
        closed_at=date(2026, 7, 22),
    ))
    style = compute_track_b_btn_style(
        card=card, track_c=card.track_c, anketa_incomplete=False
    )
    assert style == "primary"
```

   Run → **expect FAIL** (today both return `"primary"`).
   *Executor note:* confirm the exact member name of the manager-close reason code with
   `grep -n "class ReasonCode" -A 25 apps/potential/models/enums.py` before writing the second
   test — use the real member, not the placeholder above.

2. GREEN — add `analyses_owes_reason` and read it in both style helpers.

3. RED/GREEN — the same for `sub_track_b_menu._stage_btn_style` (`[🧪 Анализы]` inside the
   medicine menu), in `tests/.../render/test_sub_track_b_menu.py`.

4. `pytest tests/` → green.

**Definition of Done**
- A girl closed by the lab as `lab_no_show` shows GREEN `[🧪🥼💊]` and GREEN `[🧪 Анализы]`;
  after the manager's reasoned close both go blue and the list row shows ❌ with the reason in
  the accordion (unchanged C9 behaviour).

**Risk / rollback:** low. A wrong predicate leaves a genuinely finished action green. Guarded by
the second test above. Rollback: revert the commit.

---

### T5 — F2-39 + F2-44: ◀ during «мозг думает» is a REAL cancel, and never disappears

**Requirement (two ledger rows, one mechanism):**
- F2-39: pressing ◀ while the brain is thinking kills the thinking (already works —
  `NormalizerKillMiddleware`) but **no cancel handler claims the click**: `BrainDialogSG.normalizing`
  has none, every cancel handler being state-filtered (§34), so the click falls through to the
  catch-all `handlers/stale_flow_button.py` and the manager is told «⚠️ Сессия истекла, начни
  заново» — a LIE. Fix: a cancel handler for `normalizing` → thinking aborted → action closed →
  back to the PREVIOUS screen (cancel navigation unchanged — owner clarification 2026-07-22:
  only a POSITIVE close returns to the main card). «Сессия истекла» stays ONLY for genuinely
  dead buttons (restart, Redis 7-day TTL, `/start` mid-dialog).
- F2-44: the ◀ Назад button on the girl card is NEVER removed — including while the brain
  thinks. Today all buttons are stripped during thinking and the manager is locked in.
- Untouched: the guard on TEXT during thinking (F2-37 §4).

**Files**
- `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py` — register
  the `normalizing` cancel handler.
- `libs/flows/brain_dialog.py` — the thinking-state keyboard keeps the cancel button.
- Read-only: `handlers/stale_flow_button.py` (must stop seeing these clicks).

**TDD steps**

1. RED — `tests/apps/potential/features/potential_pipeline/handlers/test_cancel_while_thinking.py`:

```python
"""F2-39: ◀ during «мозг думает» is a real cancel, never «Сессия истекла».

Live defect (log 2026-07-22 11:23): the kill middleware killed the process
correctly, but NO cancel handler claimed the click — it fell through to
`stale_flow_button` and lied to the manager.
"""

from __future__ import annotations

import pytest

from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb

pytestmark = [pytest.mark.asyncio(loop_scope="session"), pytest.mark.timeout(30)]


async def test_cancel_in_normalizing_state_is_claimed_not_stale(e2e_bot) -> None:
    tid = await e2e_bot.open_girl_card_in_brain_dialog()      # harness helper
    await e2e_bot.set_state(tid, BrainDialogSG.normalizing)

    await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CANCEL).pack())

    conversation = e2e_bot.get_conversation(tid)
    assert MainCardTemplates.popup_session_expired() not in conversation
    assert await e2e_bot.get_state(tid) is None               # the action is closed


async def test_cancel_in_normalizing_returns_to_the_previous_screen(e2e_bot) -> None:
    tid = await e2e_bot.open_girl_card_in_brain_dialog()
    await e2e_bot.set_state(tid, BrainDialogSG.normalizing)

    await e2e_bot.click_button(FlowStepCb(step=FlowStepAction.CANCEL).pack())

    # cancel navigation is UNCHANGED (owner 2026-07-22): the source sub-card,
    # never the main card — only a positive close goes to the main card.
    e2e_bot.assert_message_contains(tid, "🧪")
```

   Run → **expect FAIL** on the first assertion (the stale-flow notice IS sent today).
   *Executor note:* `open_girl_card_in_brain_dialog` / `set_state` / `get_state` may not exist
   on the harness — check `tests/mock_server/e2e_harness.py` first and add the thin helpers
   there if missing (that is part of this task, not a separate one).

2. GREEN — register in `producer_dialog.py`:

```python
@router.callback_query(
    FlowStepCb.filter(F.step == FlowStepAction.CANCEL),
    StateFilter(BrainDialogSG.normalizing),          # §34 — MANDATORY, drift-locked
)
@inject
async def on_cancel_while_thinking(...) -> None: ...
```

   The body: the kill already happened in the middleware; close the action, `state.set_state(None)`
   (NOT `state.clear()` — §33 preserves FSM data for the re-render), re-render the source
   sub-card, log `brain_dialog_cancelled_while_thinking` at INFO with `manager_id` +
   `contact_id`.

3. Drift-lock: `pytest tests/apps/potential/features/potential_pipeline/handlers/test_cancel_handlers_have_state_filter.py -q`
   — the new handler must be picked up by its source-grep. If the file enumerates flows in a
   `_SCOPE` tuple, add `producer_dialog.py` to it in this task.

4. RED — F2-44 half: a card render while `BrainDialogSG.normalizing` still carries the ◀ button.
   Assert on the rendered keyboard, not on internals.

5. GREEN — keep the cancel button in the thinking-state keyboard
   (`brain_dialog.py:261 _cancel_keyboard` is already the right shape; the defect is the
   *stripping* path — find it with
   `grep -n "reply_markup=None" libs/flows/brain_dialog.py apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py`).

6. `pytest tests/` → green; `tests/.../handlers/test_normalizing_busy_state.py` and
   `test_stale_flow_button.py` must both stay green (the catch-all keeps its include-order
   drift-lock; it simply stops seeing these clicks).

**Definition of Done**
- Pressing ◀ while «⚡ Почти готово…» is on screen closes the action and returns to the source
  sub-card; the manager never sees «Сессия истекла» for a live dialog.
- The ◀ button is present in EVERY girl-card state, thinking included.
- «Сессия истекла» still fires for a genuinely dead button (its existing test proves it).

**Risk / rollback:** a mis-scoped `StateFilter` can hijack another flow's CANCEL — the exact
failure §34 exists to prevent (`AssertionError: state.expected is not None`). Guarded by the
drift-lock in step 3 plus the full handler suite. Rollback: revert.

---

### T6 — F2-37: the DM dialog button standard (✏️ gone · ◀ eternal · last reply only · ❓ gone)

**Requirement (ledger F2-37, DM only — see C6):**
1. ✏️ Исправить is REMOVED entirely — the manager just writes; his text IS the correction.
2. ◀ Отмена is on EVERY live brain message (question and confirmation alike). Final sets:
   confirmation → ✅ Подтвердить + ◀ Отмена; question → ◀ Отмена only.
3. Buttons live only on the LAST reply — when the manager writes, the previous brain message
   loses its buttons. Two live button sets never coexist.
4. The «brain is thinking» text guard is NOT touched.
5. The ❓ icon on questions is removed — a question looks like an ordinary human message.

**Files**
- `libs/flows/brain_dialog.py` — `_edit_btn` (line 251) and `_banner_keyboard` (line 299) lose
  the edit button; the reply keyboard drops ❓.
- `libs/flows/text_input_llm.py` — the DM `FlowStepAction.EDIT` step and its handler.
- `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py` — strip the
  previous message's keyboard on each new manager line.
- Read-only guard: `tests/apps/potential/features/potential_pipeline/handlers/test_on_edit_brain_dialog.py`
  (its subject is being deleted — the test is REWRITTEN here, not silently dropped).

**TDD steps**

1. **Inventory first** (this is the anti-reward-hacking step): list every current EDIT
   affordance so none is missed —
   `grep -rn "FlowStepAction.EDIT\|edit_label\|_edit_btn" --include=*.py apps/ libs/ tests/`.
   Record the hit list in the commit message.
2. RED — `tests/libs/flows/test_dm_button_standard.py`:

```python
"""F2-37 (owner 2026-07-22): the DM brain-dialog button standard.

Supersedes the ✅/✏️/◀ standard — memory `feedback_passport_lab_standard_buttons`
was updated the same day (design §4.6 row).
"""

from __future__ import annotations

from libs.flows.brain_dialog import build_confirm_keyboard, build_question_keyboard
from libs.flows.text_input_llm import FlowStepAction, FlowStepCb


def _steps(kb) -> list[FlowStepAction]:
    return [
        FlowStepCb.unpack(b.callback_data).step
        for row in kb.inline_keyboard
        for b in row
    ]


def test_confirmation_offers_confirm_and_cancel_only() -> None:
    assert _steps(build_confirm_keyboard()) == [
        FlowStepAction.CONFIRM,
        FlowStepAction.CANCEL,
    ]


def test_question_offers_cancel_only() -> None:
    assert _steps(build_question_keyboard()) == [FlowStepAction.CANCEL]


def test_no_keyboard_anywhere_offers_edit() -> None:
    for kb in (build_confirm_keyboard(), build_question_keyboard()):
        assert FlowStepAction.EDIT not in _steps(kb)
```

   Run → **expect FAIL** (the edit button is present today).
   *Executor note:* the two builder names above are the TARGET public shape; today the code has
   `_confirm_keyboard` / `_reply_keyboard` (`brain_dialog.py:254,265`). Renaming them to a
   public form is part of this task — it is what lets the test import them.

3. GREEN — remove the edit button from both keyboards; keep `FlowStepAction.EDIT` in the enum
   ONLY if a group surface still uses it (`grep` from step 1 decides — if nothing uses it, the
   member goes too, and its handler with it).
4. RED — «buttons only on the last reply»: an E2E case in
   `tests/apps/potential/.../test_producer_dialog_e2e.py` — manager writes twice; assert the
   FIRST brain message ends with `reply_markup is None` while the second carries the set.
5. GREEN — strip the previous keyboard when a new manager line is accepted. Reuse the existing
   best-effort strip shape from `stale_flow_button.py:57-65` (suppress
   `TelegramBadRequest`/`TelegramNotFound`/`TelegramForbiddenError`) — a strip failure must
   never block the brain hand-off (fix-1 rule).
6. RED/GREEN — ❓ removal: assert the question message body starts with no ❓ glyph.
7. REWRITE `test_on_edit_brain_dialog.py` into `test_write_instead_of_edit.py`: the same
   scenario now proves that plain TEXT after a confirmation is accepted as the correction. **Do
   not delete the file without a replacement** — a deleted behaviour needs an inverted guard
   (anti-reward-hacking, `dev-post-work` step 0).
8. `pytest tests/` → green.

**Definition of Done**
- No DM keyboard anywhere offers ✏️; every live brain message offers ◀; a confirmation also
  offers ✅.
- After the manager writes, the previous brain message has no keyboard.
- A question renders with no ❓ prefix.
- Groups are untouched: `git diff --stat` shows no change under `libs/flows/group_confirm.py`.

**Risk / rollback:** removing an enum member breaks unpacking of a cached keyboard in a live
dev stand (a manager pressing ✏️ on an old screen). Mitigation: the catch-all
`stale_flow_button` router already answers unknown `fls:` clicks with the session-expired
notice — which is CORRECT for a genuinely dead button. Rollback: revert.

---

### T7 — F2-33: store ALL reschedule reasons; «important» becomes its own flag

**Requirement:** today one field drives both persistence and display — empty means «not
recorded AND not shown», so unimportant reasons are LOST (live: event 3 `full_ru=""`). The
manager's words are stored ALWAYS (the archive/corpus must not lose formulations); importance
becomes a separate `important: bool` in the payload; the accordion renders only important ones.

**Files**
- The reschedule/cancel writers under `handlers/track_a/` + `handlers/track_b/` (T1's extracted
  confirm flow is the single write path by then).
- `apps/potential/services/track_state/period.py` + `compute_analyses.py` +
  `compute_doctor_1st.py` — the folds that read `full_ru`/`full_uz`.
- Renderers that gate on `extension_count > 0` (`track_b_doctor_1st_line.py:73`,
  `track_b_stage_view.py:53`).

**Interfaces (produced)**

```python
# payload contract (additive, database.md §20)
{"full_ru": str, "full_uz": str, "important": bool}
```

Readers keep the pre-fix-5 fallback: a payload with NO `important` key is treated as
`important=bool(full_ru)` — exactly today's behaviour, so old events render unchanged.

**TDD steps**

1. RED — `tests/apps/potential/services/track_state/test_reason_importance.py`: a fold over an
   event carrying `{"full_ru": "перенос на пятницу", "important": False}` exposes the text on
   the state AND `important is False`; the renderer shows NO accordion for it; an
   `important: True` event DOES render. Include one legacy event with no `important` key and
   assert the fallback.
2. GREEN — add the flag to the writer and the folds; the renderers gate on `important`, not on
   emptiness or `extension_count`.
3. `pytest tests/` → green; the existing reschedule tests must stay green through the fallback.

**Definition of Done**
- Two consecutive reschedules — one important, one not — both leave full text in
  `candidate_events`; only the important one appears in the accordion; the pre-fix-5 events in
  the dev DB render exactly as before.

**Risk / rollback:** a fold that reads `important` without the fallback would blank every legacy
accordion. Guarded by the legacy case in step 1. Rollback: revert (payload keys are additive —
nothing to migrate back).

---

### T8 — F2-41 + F2-42: accordion parity from ONE source, and bold `«Метка:»` everywhere

**Requirement:**
- F2-41: for the SAME state line, the accordion text in the LIST equals the accordion on the
  CARD. Always, all states, one rule — no case list. Live divergence: lab «не пришла» — the
  card substitutes «Лаборатория: девушка не пришла» (`track_b_analyses_line.py:103`), the list
  takes the state's empty `full_*` as-is → no accordion at all.
- F2-42: a source label WITH its colon is BOLD, the text after it regular — everywhere the
  «label: text» shape occurs («Лаборатория:», «Причина:», «Врач:»), both languages.

**Files**
- `apps/potential/features/potential_pipeline/templates/analysis_templates.py` — the label
  templates.
- Every `templates/` module with a «label: text» string (find them, do not guess — step 1).
- `render/formatting.py` + `render/idle_line.py` — they must consume the card builders'
  `full_*` (T9 makes this structural; T8 pins the invariant with a drift test).

**TDD steps**

1. Inventory: `grep -rnE '"[А-ЯЁA-Z][^"]*:\s' apps/potential/features/potential_pipeline/templates/`
   — every «label:» string. Record the list; each one gets `**` around label+colon in BOTH
   language branches.
2. RED — the parity drift-lock (the guard F2-41 explicitly asks for),
   `tests/apps/potential/features/potential_pipeline/render/test_accordion_parity_drift.py`:

```python
"""F2-41 drift-lock: for every state line, LIST accordion == CARD accordion.

Owner 2026-07-22: «правило одно для всех всегда». Not a case list — an
invariant, so this walks a matrix of states instead of naming scenarios.
"""

from __future__ import annotations

import pytest

from apps.potential.features.potential_pipeline.render.formatting import (
    format_candidate_view,
)
from apps.potential.features.potential_pipeline.render.track_line import (
    build_all_track_lines,
)

# every (state, kind) combination the folds can produce for track B
_MATRIX = _build_state_matrix()          # defined in the test module, see note


@pytest.mark.parametrize("card, row", _MATRIX, ids=lambda c: getattr(c, "id", ""))
def test_list_accordion_equals_card_accordion(card, row) -> None:
    today = _TODAY
    card_lines = {tl.text: (tl.full_ru, tl.full_uz) for tl in build_all_track_lines(card, today)}
    view = format_candidate_view(row, today)
    if view is None:
        pytest.skip("idle rows are covered by the idle-line tests")
    main_full = next(
        ((e.full_ru, e.full_uz) for e in view.expandables if e.icon == ""), ("", "")
    )
    assert main_full == card_lines[view.main_line]
```

   `_build_state_matrix()` yields one `(PotentialCardData, CandidateRow)` pair per track-B
   state combination — build it from the same folded states so the two surfaces genuinely see
   identical data. Run → **expect FAIL** on the lab-no-show row (card substitutes the fact, list
   shows nothing) and on every row whose list accordion is gated by `extension_count`.

3. GREEN — this is where T9's convergence pays: once the list reads the card builders, parity
   is structural. In T8 the minimal fix is to route both surfaces through the same substitution;
   the drift-lock then keeps them together forever.
4. RED/GREEN — bold labels: extend
   `tests/apps/potential/features/potential_pipeline/templates/test_receive_templates.py` with
   `assert ReceiveTemplates.lab_no_show_fact().startswith("**Лаборатория:**")` and its UZ twin
   `**Laboratoriya:**`.
5. `pytest tests/` → green.

**Definition of Done**
- The parity drift-lock passes over the whole state matrix.
- «не пришла» renders `**Лаборатория:** девушка не пришла` in BOTH the card and the list
  accordion, and `**Laboratoriya:** qiz kelmadi` under `uz`.
- No «label:» string anywhere in `templates/` is left unbolded (step 1's list is exhausted).

**Risk / rollback:** the `**bold**` markers must survive the HTML boundary — they are converted
by `md_to_telegram_html` at the embedding boundary (`templates.md` §13; precedent
`track_b_analyses_line.py:60` already ships `**Отклонения:**`). If a surface renders raw `**`,
that surface is missing the converter — fix the surface, do not un-bold the template.
Rollback: revert.

---

### T9 — F2-24: the LIST row line IS the CARD line (one builder, one law)

**Requirement (owner verbatim 2026-07-26):** «список должен показывать точно так же, как и
карточка — единообразно: как жёлтый показывается, так же должен показываться синий; неважно,
лаборатория или врач — синие единственные, где ждут не менеджера». Mechanically: ONE shared
builder renders a girl's stage line for both surfaces; list-only copies are FORBIDDEN. Plus:
🔵 = waiting on someone who is not the manager → the girl is ACTIVE in the list with «ожидает
<кого>», never 💤. Plus the belt: list cases on CONVEYOR-shaped data (`scheduled_date=None`).

**RED proof (already run, §3):** card `🔵 🥼 21 июл. ждём заключение 6 дн.` vs list `💤`.

**Files**
- DELETE the list twins: `apps/potential/features/potential_pipeline/render/track_b_stage_view.py`
  (`build_analyses_active_line`, `build_doctor_1st_active_line`, `build_doctor_2nd_active_line`,
  `build_treatment_active_line` — keep `build_b_winner_line` as the SELECTOR only).
- `render/formatting.py` — `format_candidate_view` consumes the card builders.
- `render/track_b_stage_view.py` — `build_b_winner_line` delegates per group to
  `build_analyses_lines` / `build_doctor_1st_lines` / `build_doctor_2nd_lines` /
  `build_treatment_lines` and takes the ACTIVE line of the returned list.
- Extend the false-green drift-lock:
  `tests/apps/potential/features/potential_pipeline/render/test_list_line_matches_priority_group.py`.

**Interfaces (produced)**

```python
def build_b_winner_line(row: CandidateRow, today: date) -> TrackLine | None:
    """The girl's ONE track-B line — the SAME line the card renders (F2-24).

    Selection stays `group_for_track`; the LINE now comes from the card
    builders, so a list-only rendering rule cannot exist any more.
    """
```

The card builders take folded states (`Doctor1stState`, `AnalysesState`, …) which
`CandidateRow` already carries — no new data has to be fetched for the list. The doctor
builders additionally need `treatment` (visibility rule) and `VerdictPlanState`; `CandidateRow`
carries both (`row.treatment`, `row.verdict_plan`) — verify with
`grep -n "verdict_plan\|treatment" apps/potential/models/list_page.py` before writing.

**TDD steps**

1. RED — reproduce the live defect as a test first. New file
   `tests/apps/potential/features/potential_pipeline/render/test_blue_states_on_conveyor_data.py`:

```python
"""F2-24: every 🔵 «waiting on someone who is not the manager» state renders in
the LIST exactly as it renders on the CARD — on CONVEYOR data (no scheduled_date).

Live defect 2026-07-21 (three girls): `format_candidate_view` returned None for a
girl awaiting a doctor's conclusion, so the list drew 💤 «nothing is happening
here» over the exact girls who were waiting on a doctor.
"""

from __future__ import annotations

from datetime import date

import pytest

from apps.potential.features.potential_pipeline.render.formatting import (
    format_candidate_view,
)
from apps.potential.features.potential_pipeline.render.track_b_analyses_line import (
    build_analyses_lines,
)
from apps.potential.features.potential_pipeline.render.track_b_doctor_1st_line import (
    build_doctor_1st_lines,
)

TODAY = date(2026, 7, 27)


def test_doctor_1st_awaiting_conclusion_is_not_idle_in_the_list() -> None:
    row = _conveyor_row_doctor_1st(sent_on=date(2026, 7, 21))
    view = format_candidate_view(row, TODAY)
    assert view is not None, "a girl waiting on a doctor must never fall to 💤"
    card_line = build_doctor_1st_lines(row.doctor_1st, row.treatment, TODAY)[0]
    assert view.main_line == card_line.text
    assert view.main_line.startswith("🔵 🥼")
    assert "ждём заключение" in view.main_line


def test_analyses_came_and_waiting_is_not_an_overdue_appointment() -> None:
    """The girl CAME to the lab; the card says «ждём результат N дн.» while the
    list keyed on `appointment_date` and drew an overdue ⚠️."""
    row = _conveyor_row_analyses(came_on=date(2026, 7, 24), appointment_date=None)
    view = format_candidate_view(row, TODAY)
    assert view is not None
    card_line = build_analyses_lines(row.analyses, TODAY)[0]
    assert view.main_line == card_line.text
    assert "⚠️" not in view.main_line


@pytest.mark.parametrize("group", ["doctor_1st", "doctor_2nd", "analyses", "treatment"])
def test_every_active_b_stage_renders_the_same_line_on_both_surfaces(group) -> None:
    row, card = _pair_for(group)                 # identical folded states
    view = format_candidate_view(row, TODAY)
    card_lines = [tl.text for tl in _card_lines_for(group, card)]
    assert view is not None
    assert view.main_line in card_lines
```

   Run → **expect FAIL**: first test asserts `view is not None` and today it IS None (proven in
   §3); the analyses test fails on the `came_on` shape; the parametrized one fails for three of
   four groups.

2. RED — close the false-green belt: in
   `test_list_line_matches_priority_group.py`, add conveyor-shaped fixtures
   (`scheduled_date=None`, `awaiting_conclusion=True`, `sent_on=<date>`; and for analyses
   `appointment_date=None`, `came_on=<date>`) to the existing parametrization. Run → it goes
   RED, which is the proof it was a false green.

3. GREEN — rewrite `build_b_winner_line` to delegate to the card builders and pick the line
   whose state is ACTIVE; delete the four list-only builders. Re-run both files → PASS.

4. **Blast-grep before deleting** — every importer of the removed symbols:
   `grep -rn "build_analyses_active_line\|build_doctor_1st_active_line\|build_doctor_2nd_active_line\|build_treatment_active_line" --include=*.py .`
   Known call sites at Plan time: `render/formatting.py:15-18` (the treatment demotion arm at
   `formatting.py:170` uses `build_treatment_active_line` — it must switch to
   `build_treatment_lines(...)[0]`) and `tests/.../render/test_track_b_stage_view.py` (rewritten
   in this task, not deleted). Any hit the executor finds beyond these is added as a step.

5. Regression watch — these existing files pin list behaviour and MUST stay green (or be
   updated with a stated reason in the commit message):
   `test_candidate_view_s47.py` · `test_candidate_view_s54.py` · `test_list_unify_regression.py` ·
   `test_list_view_empty_fallback.py` · `test_formatting_s18.py` · `test_formatting_s59.py` ·
   `test_plan_hint_list.py`. Any assertion that must change is a behaviour INVERSION — it needs
   an inverted replacement guard, never a silent deletion.

6. `pytest tests/` → green.

**Definition of Done**
- The §3 probe re-run prints `LIST view.main_line == '🔵 🥼 21 июл. ждём заключение 6 дн.'`
  — byte-identical to the card.
- `render/track_b_stage_view.py` contains a SELECTOR and no line-building rules.
- A girl who came to the lab and is waiting for results shows `🔵 🧪 24 июл. ждём результат
  3 дн.` in the list, not an overdue ⚠️.
- `grep -c "def build_.*_active_line" apps/potential/features/potential_pipeline/render/track_b_stage_view.py`
  → `0`.

**Risk / rollback:** this is the phase's deepest render change — every list row goes through it.
Mitigations: the card builders are already the PROVEN-correct ones (they ship the conveyor
branches); the drift-lock in step 2 pins card==list forever; the regression list in step 5 is
enumerated rather than discovered. Rollback: revert the commit — the deleted twins come back
with it.

---

## 6. TRACK B — the four cases (F2-68)

### T10 — the question model: two histories, host-line accordion, growing day counter

**Requirement (design §4.5 Track B, owner 2026-07-27 FINAL).** The 💬 counter / unread
mechanism is REMOVED. A question is an accordion citizen first:

1. **Not its own action** when the asked performer already has an ACTIVE line for the girl — it
   drops into THAT line's accordion; the answer lands there too, as «Вопрос: … / Ответ: …» with
   **no role tag anywhere** `question_answer_full` renders (supersedes f9's «(врач)» tail). The
   host line's colour is untouched (a 🟡 waiting-for-girl lab line stays 🟡).
2. **Its own line** only when the asked performer has no active business with the girl (a scout
   ask to the donor doctor while doctor-1 reviews → on the CARD a 🥼🥼 question line beside the
   🥼 wait line — different performers).
3. **ONE line per performer, always** — the CARD model. The LIST still renders exactly one
   ladder winner (T11).
4. **История А — asked WHILE the action was open:** the question keeps the action OPEN; a
   landed verdict does NOT close it while the answer is owed.
   (1) ask → wait line unchanged, question in its accordion;
   (2) verdict lands, question unanswered → the line becomes `🔵 … вопрос врачу N дн.` (ask
   date; counter = days since the ask) and its accordion shows the VERDICT IN FULL (bold label
   + prescriptions) with the open question below — the manager never loses the verdict;
   (3) answer arrives → the action closes WHOLE: the normal verdict line (colour and date of the
   verdict) whose accordion is the verdict on top and «Вопрос: / Ответ:» below.
   Mirror for the lab (result collected + question unanswered → the blue question line with the
   result readable in the accordion).
5. **История Б — asked AFTER the action closed:** a NEW action that REWRITES the line whole —
   the universal law: any entity's line shows only its CURRENT state; the displaced verdict
   leaves the surface into `candidate_events` history. Open → `🔵 … вопрос врачу N дн.`;
   answered → 🟢 «можно» / 🔴 «нельзя» (shipped `_CIRCLE_BY_KIND`), accordion «Вопрос: /
   Ответ:»; as the newest closed state it holds the line until something newer lands; a girl
   with nothing open falls to 💤 whose winner may be this ruling (f9 §4.10 unchanged).
6. The line text is **«вопрос врачу» in EVERY state**, open and closed (supersedes F2-68
   case-1's «ждём вердикт» tail — design §4.6 row).
7. The day counter lives on a question LINE only — a question inside an accordion has no
   counter; the host line counts its own days. **No counter on the ask day** (C5).
8. Every question/answer is a `candidate_events` row; accordions show the current slice, brains
   read the full history.

**Files**
- `apps/potential/services/track_state/question_state.py` — the fold (per-performer anchor,
  the А/Б discriminator, the host-line binding).
- `apps/potential/features/potential_pipeline/render/question_line.py` — the counter + text.
- `apps/potential/features/potential_pipeline/render/track_b_doctor_1st_line.py` /
  `track_b_doctor_2nd_line.py` / `track_b_analyses_line.py` — the host-accordion injection.
- `apps/potential/features/potential_pipeline/render/track_line.py::compose_accordion_body` —
  3-slot compose.
- `apps/potential/features/potential_pipeline/templates/analysis_templates.py` —
  `question_answer_full` loses the clinician tail; `question_to_doctor()` text.
- `apps/potential/mcp_producer_tools.py:1333-1338` — Belt 1 re-scoped (see step 5).
- REMOVE the 💬 unread mechanism: `render/list_view.py::_with_unseen_badge` (line 101),
  `render/main_card.py::_track_b_label` unseen suffix (line 56), `render/sub_track_b_menu.py`
  lines 101-112, `render/inbox_items.py`.

**Interfaces (produced)**

```python
class QuestionHistory(StrEnum):
    """Which of the owner's two histories this question is living (2026-07-27)."""
    DURING_OPEN_ACTION = "during_open_action"   # История А — keeps the action open
    AFTER_CLOSE = "after_close"                 # История Б — a new action, rewrites the line

class QuestionPerformer(StrEnum):
    DOCTOR_1ST = "doctor_1st"
    DOCTOR_2ND = "doctor_2nd"
    LAB = "lab"                                  # T12

@dataclass(frozen=True, slots=True)
class QuestionState:
    kind: QuestionStateKind = QuestionStateKind.NONE
    performer: QuestionPerformer | None = None
    history: QuestionHistory | None = None
    host_active: bool = False          # True → render inside the host line's accordion
    ask_date: date | None = None
    close_date: date | None = None
    # …every shipped field kept, additive only
```

`compute_question_state(events)` keeps its name and its «ONE source» docstring; it returns the
LATEST question **per performer** (`questions_by_performer: Mapping[QuestionPerformer,
QuestionState]`) plus the shipped single-question accessors so no consumer breaks in one step.

**TDD steps**

1. RED — `tests/apps/potential/services/track_state/test_question_two_histories.py`, one test
   per numbered stage of История А and История Б:

```python
"""F2-68 + owner 2026-07-27: the two question histories.

«вопрос во время действия держит его открытым; вопрос после закрытия — новое
действие, которое перезаписывает».
"""

def test_question_during_open_action_keeps_it_open() -> None:
    events = [_sent_to_doctor(1), _question(2, performer="doctor_1st")]
    q = compute_question_state(events).for_performer(QuestionPerformer.DOCTOR_1ST)
    assert q.history is QuestionHistory.DURING_OPEN_ACTION
    assert q.host_active is True          # rides the wait line's accordion


def test_verdict_with_an_owed_answer_turns_the_line_blue_and_keeps_the_verdict() -> None:
    events = [_sent_to_doctor(1), _question(2, performer="doctor_1st"), _verdict(3, "approved")]
    q = compute_question_state(events).for_performer(QuestionPerformer.DOCTOR_1ST)
    assert q.kind is QuestionStateKind.OPEN
    assert q.host_active is False         # it OWNS the line now
    line = build_question_line(q, TODAY)
    assert line.text == "🔵 🥼 21 июл. вопрос врачу 6 дн."
    assert "Подходит" in line.full_ru     # the verdict stays readable


def test_answer_after_the_verdict_closes_the_action_whole() -> None:
    events = [..., _answer(4)]
    q = ...
    assert q.kind is QuestionStateKind.ALLOWED
    # the line is the VERDICT line again — colour and date of the verdict
    assert build_question_line(q, TODAY) is None
    card_line = build_doctor_1st_lines(...)[0]
    assert card_line.text.startswith("🟢 🥼")
    assert card_line.full_ru.index("Подходит") < card_line.full_ru.index("Вопрос:")


def test_question_after_close_is_a_new_action_that_rewrites_the_line() -> None:
    events = [_sent_to_doctor(1), _verdict(2, "approved"), _question(3, performer="doctor_1st")]
    q = compute_question_state(events).for_performer(QuestionPerformer.DOCTOR_1ST)
    assert q.history is QuestionHistory.AFTER_CLOSE
    assert build_question_line(q, TODAY).text == "🔵 🥼 21 июл. вопрос врачу 6 дн."


def test_no_counter_on_the_ask_day() -> None:
    q = _open_question(ask_date=TODAY)
    assert build_question_line(q, TODAY).text.endswith("вопрос врачу")
```

   Run → **expect FAIL** (`AttributeError: history`).

2. GREEN — extend the fold; keep every shipped field (additive) so `idle_line.py:211-234` and
   the gates keep working untouched in this step.

3. RED/GREEN — the host-accordion injection: a question during an OPEN doctor action renders
   inside `build_doctor_1st_lines(...)[0].full_ru` under the wait line, and the wait line's TEXT
   is byte-unchanged. Same for a 🟡 lab line — assert the host line's colour did not move.

4. RED/GREEN — `question_answer_full` drops the clinician tail: assert «(врач)» appears nowhere
   in its output for any `clinician_kind`. This is a deliberate behaviour inversion of f9 —
   the old test asserting the tail is REWRITTEN to assert its absence, with the supersession
   named in the docstring.

5. Belt re-scope: `mcp_producer_tools.py:1333` refuses a second question per GIRL
   (`QUESTION_ALREADY_OPEN`). It becomes one open question **per performer**, otherwise a scout
   ask to the donor doctor while doctor-1 reviews is impossible — which case-3 requires.
   Test: two open questions to DIFFERENT performers are allowed; a second to the SAME performer
   is still refused.

6. Remove the 💬 machinery (the file list above). Each removal needs its inverted guard: the
   list/card render tests that assert a 💬 badge become tests asserting NO badge is ever
   rendered. `grep -rn "unseen_lab_msgs\|unseen_doctor_msgs\|💬" --include=*.py apps/ tests/`
   must come back empty for the RENDER layer (the counts may survive in the fold if a brain
   reads them — check before deleting the model fields).

7. `pytest tests/` → green.

**Definition of Done**
- All five numbered stages of the two histories are pinned by tests with exact expected line
  strings.
- A doctor's question during his own review never produces a second line; a scout ask to the
  OTHER doctor does.
- No 💬 counter or unread badge is rendered anywhere.

**Risk / rollback:** the fold is read by the gates (`conduit_gates_for_card` reads
`question.surrogate_denied_pre_entry`), the idle line, the list, and the MCP tool gates — a
regression here reaches every surface. Mitigation: strictly additive fields, shipped accessors
kept, and the phase's own drift-locks. Rollback: revert; the shipped single-anchor fold returns.

---

### T11 — the list renders EXACTLY ONE action line per girl

**Requirement (owner verbatim 2026-07-26):** «всегда без исключений одно действие в списке».
The f9 rule «an open question is ALWAYS visible on the row» (clarify 11 —
`_append_question_line` riding BESIDE the winner in every `list_view` arm) is **REVOKED**. The
open question becomes a REGULAR action competing in the ladder: it ranks at the ASKED doctor's
rung, within-rung by date, the senior rung wins («если второй врач по иерархии старше — значит
он»). A question that loses the ladder lives on the CARD only.

**Files**
- `apps/potential/features/potential_pipeline/render/list_view.py` — delete
  `_append_question_line` (line 85) and its four call sites (lines 155, 167, 183, 194); the
  `PriorityGroup.NEW` special-case arm (lines 146-160) collapses back to the plain 🆕 row.
- `apps/potential/services/track_state/priority.py` — the question joins `group_for_track` /
  `list_visible_tracks` at its performer's rung.
- `apps/potential/features/potential_pipeline/render/formatting.py` — the winner may now be a
  question line.

**TDD steps**

1. RED — `tests/apps/potential/features/potential_pipeline/render/test_one_action_line.py`:

```python
"""Owner 2026-07-26: «всегда без исключений одно действие в списке».

Revokes f9 clarify 11 (the open question rode BESIDE the winner). The question
is now a regular ladder competitor.
"""

def test_row_never_shows_two_state_lines(row_with_open_question_and_active_doctor) -> None:
    text = build_list_text(_page(row_with_open_question_and_active_doctor))
    state_lines = [l for l in text.splitlines() if l.lstrip().startswith(("🔵", "🟡", "🟢", "🔴", "❌", "💤", "🟠"))]
    assert len(state_lines) == 1


def test_senior_rung_wins_the_ladder(row_q_to_doctor_2nd_while_doctor_1st_active) -> None:
    text = build_list_text(_page(row_q_to_doctor_2nd_while_doctor_1st_active))
    assert "🥼🥼" in text          # the senior rung took the row


def test_losing_question_still_shows_on_the_card(row_q_to_doctor_2nd_while_doctor_1st_active) -> None:
    card_lines = [tl.text for tl in build_all_track_lines(_card_of(row), TODAY)]
    assert any("вопрос врачу" in t for t in card_lines)
```

   Run → **expect FAIL** on the first test (two lines today).

2. GREEN — delete `_append_question_line` + call sites; give the question its ladder rung.
3. Regression: `tests/.../render/test_question_line_list.py` asserts today's beside-the-winner
   behaviour — it is REWRITTEN to the ladder rule (behaviour inversion, stated in its docstring).
4. `pytest tests/` → green.

**Definition of Done**
- Every list row renders exactly one state line, in every priority group including 🆕 and 💤.
- A question to the senior doctor outranks an active junior-doctor line; the loser is visible on
  the card.

**Risk / rollback:** hiding a question the manager needs. Accepted by the owner explicitly
(«одно действие … неважно»), and the card keeps it. Rollback: revert.

---

### T12 — NEW FEATURE: «вопрос лаборатории» (a formal question→answer with the lab)

**Requirement (design §4.5 Track B):** a formal lab question mirroring the doctor one.
- Girl-bound ask rides the ACTIVE 🧪 line's accordion.
- No active lab line → its OWN line `🔵 🧪 … вопрос лаборатории N дн.`, ranking at the 🧪
  ANALYSES rung (owner-confirmed: a lab question is the same KIND of action as analyses).
- Answered → 🟢 with the answer in the accordion.
- A NON-girl question goes to the lab's GENERAL topic and never touches cards.

**Files**
- `apps/potential/services/track_state/question_state.py` — `QuestionPerformer.LAB` (T10 laid
  the enum).
- `apps/potential/mcp_producer_tools.py` — a new `ask_lab` tool beside `ask_doctor`
  (registration mirrors line 1845).
- `apps/potential/features/potential_pipeline/render/question_line.py` — the 🧪 icon + text.
- `apps/potential/features/potential_pipeline/templates/analysis_templates.py` —
  `question_to_lab()`.
- The lab delivery seam: `libs/lab_link/__init__.py:92 deliver(...)` (existing) — the
  girl-bound ask rides the girl's lab topic; the non-girl ask rides the General thread (the
  seam f8c already ships).

**Interfaces (produced)**

```python
@staticmethod
def question_to_lab() -> str:
    return _t(ru="вопрос лаборатории", uz="laboratoriyaga savol")
```

Event: `EventType.LAB_MESSAGE` (already exists, `models/enums.py:49`) with the SAME payload
shape the doctor question uses — `{"direction": "manager", "section": "analyses",
"text_ru", "text_uz", "question": {"kind", "performer": "lab"}}` — so ONE fold reads both
(norm 2). No new EventType member, no migration.

**TDD steps**

1. RED — `tests/apps/potential/services/track_state/test_lab_question.py`: the four states
   (rides an active 🧪 line · own line when none · answered 🟢 · non-girl never touches the
   card). Expected own-line text: `🔵 🧪 24 июл. вопрос лаборатории 3 дн.`
2. GREEN — extend the fold + the render; add the `ask_lab` tool.
3. RED/GREEN — ladder rung: a lone lab question sorts at `PriorityGroup.ANALYSES`.
4. RED/GREEN — UZ branch for `question_to_lab`.
5. Mock parity (`testing.md` «Mock parity»): the tool posts through the SHIPPED lab deliver
   seam, so no new Telegram API method is used — verify with
   `grep -n "bot\." apps/potential/mcp_producer_tools.py` that the new tool adds none. If it
   does, the mock gains the route + a mock-feature test + `/mock-sync` IN THIS TASK.
6. `pytest tests/` → green.

**Definition of Done**
- A girl-bound lab question with an active 🧪 line adds no new line and appears in that line's
  accordion; with no active lab line it renders its own blue line with a growing counter;
  answered it goes 🟢 with the answer in the accordion.
- A non-girl question reaches the lab General topic and no card changes.

**Risk / rollback:** a new manager-facing tool the brain may call wrongly — but the brain is NOT
taught until fix-6, so in the dev window it simply goes unused. That is the design's stated,
accepted dev-window fact (§4.5b). Rollback: revert.

---

### T13 — case-1: the ask package carries her analyses when they exist

**Requirement (F2-68 case-1 + owner 2026-07-26 «запиши: если предварительные анализы были»):**
when the girl HAS submitted analyses by ask time, ANY doctor-bound question about her — a scout
«можно ей …?» included, transition decided or not — carries them ALL beside the pinned card +
passport: the cycle's submissions by dates + the prior doctor's conclusion verbatim when one
exists. I.e. the same package as case-3. No analyses on hand → card + passport only (the
original case-1 shape). The doctor-side view is IDENTICAL for a scout ask and a decided
transition — the difference is manager-side only (the program changes only on a confirmed
switch).

**Today:** `_run_ask_doctor` (`apps/potential/mcp_producer_tools.py:1307`) builds
`QuestionAsk(... passport_file_id=…, files=[the manager's own attachment])` — card + passport
only. This is the gap.

**Files**
- `apps/potential/mcp_producer_tools.py::_run_ask_doctor`
- `apps/potential/services/doctor_dispatch.py` — the package assembly reused by case-3 (T14).
- `libs/doctor_link/` — `QuestionAsk` gains the collected-set + prior-verdict fields.

**TDD steps**

1. RED — `tests/apps/potential/test_ask_doctor_package.py`:
   - a girl with NO collected analyses → the posted package is card + passport only (byte-equal
     to today — pin it first so the change is provably scoped);
   - a girl WITH a collected set → every submission of the ACTIVE cycle rides along, ordered by
     date, plus the prior doctor's conclusion VERBATIM when one exists;
   - a scout ask and a decided transition produce the IDENTICAL doctor-side package.
2. GREEN — read the collected set through the existing reader (`collected_set`, T14 retires
   only `donor_slice`) and pass it into `ask_question`.
3. `pytest tests/` → green.

**Definition of Done**
- The three cases above are pinned; the no-analyses path is byte-identical to today.

**Risk / rollback:** a bigger package into the doctor's topic — posting is already idempotent
per fix-1 item 2, so a retry cannot duplicate it. Rollback: revert.

---

### T14 — case-3: role separation is absolute — the ф6 donor-try node RETIRES

**Requirement (F2-68 case-3, owner 2026-07-26 EXPLICIT, design §4.6 last row):** a donor
question NEVER reaches the surrogate doctor, nor vice versa — not even as a yes/no gate. The ф6
donor-try node retires: the engine tool `record_donor_answer`, the sink `EventDonorTrySink` and
its provider (the doctor-1 brain's donor-try dialog text is fix-6, NOT here). Transition/queen
forwards carry ALL of the cycle's submissions + the prior verdict verbatim — the `donor_slice`
filter retires with the node. F2-65 §3's «спросить врача-1 „может быть донором?"» branch is
SUPERSEDED: that ask now runs as a case-3 transition to the DONOR doctor; the door machine reads
recorded verdicts only.

Also case-3 mechanics: the prior doctor's line is NEVER touched; the program shows as TEXT on
the card and as an ICON in the list (🤰/👶/👑 — shipped, `list_view.py:69`); the new doctor's
topic gets card (pinned) → prior history above → this cycle's submissions by date → the prior
doctor's conclusion in HIS words → the manager's question last.

**Files (the complete retirement blast list — grepped at Plan time)**
- DELETE: `apps/doctor/mcp_tools_donor.py` (the `record_donor_answer` tool) ·
  `apps/potential/adapters/donor_try_sink.py` · `apps/potential/providers/donor_try_sink.py`
- EDIT: `libs/doctor_link/__init__.py:397` — drop the `DonorTrySink` Protocol and
  `DonorTryPreconditions` · `libs/lab_link/__init__.py:205` — drop `donor_slice` from the
  Protocol · `apps/lab/adapters/collected_set.py:44` — drop the implementation ·
  `apps/potential/services/doctor_dispatch.py` — `forward_donor_slice` becomes the full-set
  forward.
- TESTS to retire/rewrite: `tests/apps/doctor/test_mcp_tools_donor.py` ·
  `tests/apps/potential/adapters/test_donor_try_sink.py` ·
  `tests/apps/potential/services/test_doctor_forward.py` (lines 70-128, 215, 237) ·
  `tests/apps/lab/adapters/test_collected_set.py:180`.
- DI: the provider is auto-discovered (`apps/*/providers/` — DI §6), so deleting the file
  deletes the registration. **Blast-grep the container tests anyway** (`dev-plan` §6 BLAST-GREP,
  proven failure C3b): `grep -rn "make_async_container\|get_all_providers" tests/ | head` and
  run every hit.

**TDD steps**

1. RED — the retirement guard,
   `tests/apps/potential/services/test_role_separation.py`:

```python
"""F2-68 case-3 (owner 2026-07-26): role separation is absolute.

A donor question never reaches the surrogate doctor, nor vice versa. The ф6
donor-try node (record_donor_answer + EventDonorTrySink + donor_slice) retires.
"""

import importlib
import pytest


@pytest.mark.parametrize(
    "dotted",
    [
        "apps.doctor.mcp_tools_donor",
        "apps.potential.adapters.donor_try_sink",
        "apps.potential.providers.donor_try_sink",
    ],
)
def test_donor_try_node_is_gone(dotted: str) -> None:
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(dotted)


def test_no_tool_named_record_donor_answer() -> None:
    # the registry is shared by every MCP surface — `libs/llm/mcp/registry.py:192`
    from libs.llm.mcp.registry import all_tools
    assert not [t for t in all_tools() if t.name == "record_donor_answer"]


def test_forward_carries_the_whole_collected_set() -> None:
    """`donor_slice` retired — the new doctor sees ALL of the cycle's
    submissions plus the prior verdict verbatim."""
    ...
```

   Run → **expect FAIL** (the modules import fine today).

2. GREEN — delete the three modules, drop the Protocol members, rewrite `forward_donor_slice`
   into `forward_to_doctor(...)` over `collected_set`.
3. Rewrite the four test files above: each retired assertion gets an INVERTED replacement (the
   node is gone / the full set is forwarded), never a silent deletion.
4. Run the container/DI hits from the blast-grep.
5. RED/GREEN — the case-3 topic composition order (card → prior history → this cycle's
   submissions by date → prior conclusion verbatim → the question last), asserted on the mock
   server's recorded call order.
6. RED/GREEN — the prior doctor's line is untouched after a transition (assert the doctor-1
   `TrackLine` is byte-identical before and after).
7. **VERIFY-and-close the F2-67 residue** («rejected cases never re-approved; the brain never
   switches programs or dispatches cards itself — enforced by tool gating, proposals only»).
   This is a CODE claim the design lists under fix-5 but does not prove. Read
   `apps/potential/mcp_producer_tools.py` + `apps/doctor/` tool registrations and answer with
   evidence: is a re-approval of a rejected case refused by a tool gate today? Is
   `record_decision kind=program_switch` reachable by the DOCTOR brain? If both are already
   gated → record the file:line proof in the commit message and add a drift-lock test pinning
   the gate. If either is NOT gated → the gate is written HERE (it is code, and this is the
   role-separation task). Do not leave it unverified.
8. `pytest tests/` → green.

**Definition of Done**
- The three modules are gone; no tool named `record_donor_answer` exists; `donor_slice` appears
  nowhere (`grep -rn "donor_slice" --include=*.py .` → empty).
- A transition forward carries every submission of the cycle plus the prior verdict verbatim.
- The prior doctor's card line is byte-unchanged by the transition.

**Risk / rollback:** the dev stand's doctor-1 brain still NAMES the deleted tool until fix-6 —
this is the design's explicitly stated, accepted dev-window fact (§4.5b: «between fix-5 and
fix-6 the dev stand runs new code with old brain texts … acceptable, dev-only»). Do NOT patch it
here. Rollback: revert.

---

### T15 — case-4: the queen sweep fires after ANY verdict; the rare chain retires

**Requirement (F2-68 case-4):** for a `surrogate_donor` girl the card goes to doctor-1, and
after **ANY** of her verdicts the card automatically goes to doctor-2 — including
`preliminary_approved` AND `rejected` («отказал первый — второму карточка ВСЁ РАВНО едет
автоматом: его программа — его решение»). Per-doctor treatments never merge. The rare chain
`_both_doctors_flight` §4.4-1 retires (C2 — the CHAIN only, not the gate).

**Today:** `_FORWARD_PENDING_SQL` (`apps/potential/services/doctor_dispatch.py:80-97`) filters
`dv.payload->>'kind' IN ('approved', 'cure_first', 'preliminary_approved')` — a REJECT never
forwards. (`preliminary_approved` was added early by owner order, `ca9d84aa`.)

**Files**
- `apps/potential/services/doctor_dispatch.py` — the SQL kind filter.
- `apps/potential/services/program_age_block.py:200-206` — the `rare_chain` branch.

**TDD steps**

1. RED — `tests/apps/potential/services/test_queen_forward_any_verdict.py`, a real-PG test
   (the SQL is the subject, so mock nothing):

```python
"""F2-68 case-4: after ANY doctor-1 verdict the queen's card goes to doctor-2.

«отказал первый — второму карточка ВСЁ РАВНО едет автоматом» — his program is
his decision. Supersedes the kind-filtered sweep (`ca9d84aa` widened it to
preliminary_approved; fix-5 removes the filter).
"""

@pytest.mark.parametrize("kind", ["approved", "cure_first", "preliminary_approved", "rejected"])
async def test_any_surrogate_verdict_makes_the_queen_forward_pending(
    test_pool, kind: str
) -> None:
    await _seed_queen_with_d1_verdict(test_pool, kind=kind)
    pending = await _forward_pending(test_pool, before=_LATER)
    assert [r["contact_id"] for r in pending] == [1]
```

   Run → **expect FAIL** for `kind="rejected"` only (three of four already pass — that asymmetry
   IS the defect).

2. GREEN — drop the `AND dv.payload->>'kind' IN (...)` line. Keep every other clause
   (`duty='surrogate_verdict'`, `program='surrogate_donor'`, the NOT EXISTS on a newer
   `sent_to_doctor` with `duty='donor_verdict'`, the `HAVING max(created_at) < $1` grace).
3. RED/GREEN — the rare chain: a `d1 approved` after a `d2 cure_first` no longer opens the
   flight; only BOTH-approved does. Rewrite the existing rare-chain test into its inverse with
   the F2-67 «УПРОЩЕНИЕ» citation in the docstring.
4. **Index check** (`postgres-patterns` + the C6 no-new-index rule): removing a filter WIDENS
   the scan. Verify the plan still rides the existing `event_type` + `(contact_id, created_at)`
   indexes — run `EXPLAIN` on the new SQL against the test DB and paste the plan into the
   commit message. If a new index is genuinely needed, that is a migration + a
   `tests/libs/test_migrate_fresh_db.py` count bump — enumerate it as a step then, not now.
5. `pytest tests/` → green.

**Definition of Done**
- All four verdict kinds put the queen in the forward-pending set; the sweep dispatches her card
  to doctor-2 exactly once (the shipped idempotency guard proves the «once»).
- The rare chain is gone; `grep -n "rare_chain" apps/potential/services/program_age_block.py`
  → empty.

**Risk / rollback:** forwarding after a REJECT is new behaviour that posts into a doctor group.
It is idempotent per fix-1 item 2 and gated by the same `NOT EXISTS` clause. Rollback: revert
(the SQL returns to the kind filter).

---

### T16 — F2-59 manager side: the verdict accordion opens with a BOLD label; 🤒 above 🧪

**Requirement (owner 2026-07-27, two format rulings, «записывай»):**
1. The doctor-verdict accordion OPENS with a **bold verdict label on its own line**, naming the
   outcome in full — «Подходит» · «Подходит и лечение» · «Подходит и досдача» · «Предварительно
   подходит» · «Сначала лечение» · «Не подходит» — with the doctor's words and prescriptions
   below in regular font, each plan paragraph keeping its icon (🤒/🧪). Identical on card and
   list (F2-41 parity). **The RENDER bolds the label — code**, since fix phases 1–5 are
   code-only (the brain-writes-bold branch is off the table).
2. Plan-paragraph ORDER is confirmed as the code renders TODAY: 🤒 treatment ABOVE 🧪 analyses —
   this SUPERSEDES F2-68 case-2's «всё вместе: анализы выше лечения» (design §4.6 row).
   → **ruling 2 is a NO-OP in code**; the task's only duty for it is the drift-lock in step 3
   plus the doc sync in T17.

**Files**
- `apps/potential/features/potential_pipeline/render/track_line.py::compose_accordion_body`
- `apps/potential/features/potential_pipeline/render/verdict_plan_hint.py`
- `apps/potential/features/potential_pipeline/templates/analysis_templates.py` — the six labels.

**Interfaces (produced)**

```python
class VerdictLabel(StrEnum):
    """The six outcomes the accordion names in full (owner 2026-07-27)."""
    APPROVED = "approved"
    APPROVED_TREATMENT = "approved_treatment"
    APPROVED_RETAKE = "approved_retake"
    PRELIMINARY = "preliminary_approved"
    CURE_FIRST = "cure_first"
    REJECTED = "rejected"

def verdict_label_line(label: VerdictLabel) -> str:
    """`**Подходит**` — bold, own line, bilingual."""
```

Mapping from the folded verdict + plan to a label is a pure function
(`verdict_label_for(state, plan) -> VerdictLabel`) so card and list cannot disagree.

**TDD steps**

1. RED — `tests/apps/potential/features/potential_pipeline/render/test_verdict_label_opener.py`:
   one case per label, asserting the accordion's FIRST line is `**<label>**` and the doctor's
   words follow below; plus a parity case asserting card and list produce the same body.
   Include `assert_never` exhaustiveness over `VerdictLabel` so a new outcome cannot be
   forgotten.
2. GREEN — compose the label at the top of `compose_accordion_body`.
3. Drift-lock for ruling 2: a test asserting the 🤒 paragraph precedes the 🧪 paragraph, whose
   docstring records that F2-68 case-2's opposite sentence was superseded live on 2026-07-27
   («да пусть так и будет — лечение выше анализов»). This is what stops a future reader
   «fixing» the order back.
4. RED/GREEN — UZ branch for all six labels.
5. `pytest tests/` → green.

**Definition of Done**
- «Подходит и лечение» renders as `**Подходит и лечение**` on its own line, then the doctor's
  words, then `🤒 Азитромицин 500 мг…` — identically in the card and the list accordion.
- The 🤒-above-🧪 order is drift-locked with its supersession recorded.

**Risk / rollback:** the bold marker must survive the HTML boundary (same note as T8).
Rollback: revert.

---

## 7. T17 — knowledge sync (MANDATORY, LAST)

The phase changes feature BEHAVIOUR, so the knowledge-sync gate (`process.md`) applies. This
task is NOT «sync the docs» — it enumerates the template invocations (the fix-3 `3bce22c0`
lesson: a bare sync step made the executor sync from memory).

| Artefact | Template to Read IN FULL + run its self-review gate | What changed |
|---|---|---|
| `docs/system/apps/potential/list.md` · `main-card.md` · `track-b.md` · `card-modes.md` · `producer-dialog.md` · `events-catalog.md` | `.claude/skills/harden-skill/spec-template.md` | The line law (T9), one action line (T11), the two histories (T10), the lab question (T12), the door machine (T2), the age pin (T3), the new payload keys (T7/T10/T12). |
| `docs/system/apps/doctor/questions.md` · `verdict.md` · `core.md` | same template | Case-1 package (T13), case-3 role separation (T14), case-4 sweep (T15), the verdict-label opener (T16). |
| `docs/system/apps/potential/logging-events.md` · `docs/system/apps/doctor/logging-events.md` | same template | Every new event name this phase emits (`card_door_blocked`, `brain_dialog_cancelled_while_thinking`, the `ask_lab` pair) — `logging.md` §8 keeps the registry authoritative. |
| `ai/surfaces/qa-assistant/potential/skills/*` — manager-behaviour skills | `harden-skill/user-template.md` | The DM button standard (T6), «write instead of ✏️», ◀ during thinking (T5). |
| `ai/**` brains | **NOT touched** — brain-template is fix-6's job | — |
| `.claude/skills/dry/cards-libs-flows.md` | dry skill | `libs.flows.group_confirm`'s «DM surfaces keep ✅/✏️/◀ — F2-37 is a later phase» is now FALSE — restamp (T6 shipped it). |
| `.claude/skills/dry/cards-libs-telegram.md` | dry skill | `libs.telegram.speech`'s «card / list / inbox renders of stored speech (`inbox_items` — fix-5 sweep)» — the sweep happened in T10; restamp. |
| `docs/development/conveyor-5-brain-case-bank.md` | — | The phase's **case-bank duties** (design §4.5): the producer transition-gate dialogs (verify the existing entry is contract-complete) + the question-accordion voice + the lab-question ask/answer voices (T12). Recorded as CONTRACT text for fix-6 to apply — no brain file is edited. |

**Steps**
1. Read each template in full before touching its target; run its self-review gate.
2. Re-grep every citation the synced specs carry (the fix-4 post-work lesson: 133 citations,
   1 stale). A citation naming a symbol this phase deleted (`build_*_active_line`,
   `record_donor_answer`, `donor_slice`, `_append_question_line`) is a MUST-fix.
3. Restamp the two dry cards with the phase's final commit sha (restamp LAST — the fix-4 lesson
   is that a card restamped mid-phase goes stale again).
4. `tooling/dry/check.sh` green.

**Definition of Done:** every row above is done or explicitly marked N/A with its reason; no
spec citation points at a symbol this phase removed.

---

## 8. Spec-coverage map — requirement → task

No orphan requirement, no orphan task.

| Requirement (ledger / design) | Task(s) |
|---|---|
| F2-65 §1 buttons never removed · red + toast · full stop keeps 3 live | T2 |
| F2-65 §2–§4 door paths (surrogate / donor / age) read RECORDED verdicts only | T2 (paint+guard), T14 (the doctor-1 donor gate is superseded by the case-3 transition) |
| F2-65 §5 each doctor owns HIS treatment · §6 queen unchanged | T15 (rare chain retires; the gate itself is unchanged) |
| F2-65 §7 age pinned at process entry (+ the passport belt) | T3 |
| F2-65 §0 no duplicate circle inside the accordion | T16 (the label opener replaces the old circle-led body) |
| F2-37 DM buttons: ✏️ gone · ◀ eternal · last reply only · ❓ gone | T6 (memory already updated — C7, no task) |
| F2-39 ◀ during «мозг думает» = real cancel | T5 |
| F2-44 ◀ never removed from the girl card | T5 |
| F2-43 lab no-show keeps both analysis buttons green | T4 |
| F2-33 store ALL reschedule reasons + `important` flag | T7 |
| F2-41 accordion parity card ↔ list (+ its drift test) | T8 (pinned), T9 (made structural) |
| F2-42 bold `«Метка:»` everywhere, both languages | T8 |
| F2-24 the shared 🔵 rule + the blue-state audit on conveyor data | T9 |
| Universal line law — a row shows ONLY the current state | T9, T10 (История Б) |
| F2-68 question accordion: two histories · host line · counter · «вопрос врачу» | T10 |
| «всегда без исключений одно действие в списке» | T11 |
| NEW «вопрос лаборатории» | T12 |
| F2-68 case-1 — the ask package carries her analyses when they exist | T13 |
| F2-68 case-3 — role separation absolute; donor-try node retires | T14 |
| F2-67 route + residue (no re-approval, brain never dispatches) | T14 step 7 (verify-and-close), T15 |
| F2-68 case-4 — queen forwards after ANY verdict; per-doctor treatments never merge | T15 |
| F2-59 manager side — bold verdict label; 🤒 above 🧪 (supersedes case-2) | T16 |
| Design § New components — the confirm-flow extraction moment | T1 |
| `process.md` knowledge-sync gate + case-bank duties (design §4.5) | T17 |
| F2-68 case-2 topic glyphs / in-topic order / verdict not pinned | **NOT fix-5** — shipped at fix-4 (design §3 table). No task. |

---

## 9. Suggested skill / rule improvements (for the OWNER — proposed, never applied)

1. **`python-testing-strategies` (global skill) contradicts this repo.** It prescribes
   `asyncio_mode = "strict"` with `@pytest.mark.asyncio` on every async test, and its examples
   are Supabase-based. This repo is `asyncio_mode = "auto"` + asyncpg
   (`.claude/rules/testing.md` §1). A fresh executor reading the skill first would add useless
   markers and look for a Supabase client. The skill is SHARED across projects, so it is not
   ours to edit — the proposal is a one-line «this repo overrides: see `.claude/rules/testing.md`»
   pointer, owner's call where it lives.
2. **`dev-plan` §5 asks for a «Clarify log … must end with NOTHING open», and §4 says to ask the
   owner one question at a time.** In a phase this size the two pull against each other: the
   honest resolution for several rows was «prove it from the code», which is what §2's
   verify-don't-recall demands. Worth stating explicitly in the skill that a clarify row closed
   by EVIDENCE is preferred over an owner question — it would have saved a round trip here.

---

## 10. Test scope

`pytest tests/` — the ONE canonical command (`testing.md` §1; ~30 s wall, `-n auto`).
Narrowing to a subdirectory is fine inside a tight edit-run loop; every «green» claim in a task's
DoD runs the FULL suite. DB tests need the always-on container:
`docker compose -f deployment/dev/compose.test.yaml up -d` (once — `dev-setup.md`).

---

## Self-verify (gate — Plan) — §11

- [x] CONSISTENCY: PASS — every design §4.5 decision has a task (§8 map, both directions);
  terminology matches the code (`TrackLine`, `QuestionState`, `ConduitGates`, `PriorityGroup`)
  and the ledger's own vocabulary («История А/Б», «вопрос врачу», «полный стоп»).
- [x] COMPLETENESS: PASS — §8 has no orphan requirement and no orphan task; every branch named
  by the two histories, the four F2-68 cases and the door machine has a task + a test; the
  clarify log (§2) ends with ten CLOSED rows and nothing open.
- [x] GRANULARITY: PASS — 17 tasks, each independently testable and reviewer-rejectable, each
  with its own commit; the two XL items the design warned about (§5 grill 6) are split into
  T2/T3 and T10/T11/T12 respectively. No placeholder text: every «TBD»-shaped spot is either a
  named executor sub-step (T4 step 1, T5 step 1, T6 step 2, T9 step 4) or an explicit
  verify-and-close step (T14 step 7).
- [x] DEPENDENCY: PASS — the §4 graph is topological: T1 first (both tracks edit the flows it
  extracts), T3 after T2 (shared gate reads), T8 after T7 (reads `important`), T9 after T8,
  T10 after T9 (the question line joins the converged builders), T11/T12 after T10, T15 after
  T14 (both touch the forward), T17 last. `[P]` marks only siblings with disjoint file sets.
  No migration in this phase → no two-deploy split needed.
- [x] TESTABILITY: PASS — every task states its test file, its run command and the expected
  outcome; the load-bearing guards (T2 keyboard, T3 age pin, T5 cancel, T6 button standard,
  T8 parity drift-lock, T9 conveyor blue states, T10 two histories, T11 one line, T14
  retirement, T15 any-verdict) are written verbatim and copy-pasteable per rider R1.
- [x] FRESH-EXECUTOR: PASS — §0.2 gives the architecture, §0.3 the read-first list, §0.4 the
  exact limits; each task names exact paths with line numbers. Where a symbol name in a test is
  a TARGET rather than today's name (T6 `build_confirm_keyboard`, T9 `_pair_for`), the task says
  so in an executor note instead of letting him discover it red.
- [x] SAFETY: PASS — every task carries risk + rollback; all rollbacks are `git revert` of a
  single commit. T1 carries an explicit STOP condition (purity unprovable → ship without it).
  No irreversible action: no migration, no deploy, no data rewrite; payload changes are additive
  with legacy fallbacks (T7, T10).
- [N/A] RELOCATIONS: N/A — no file is moved or renamed. Three modules are DELETED (T14); their
  repo-wide grep list is enumerated in the task, including the four test files and the DI
  container hits.
- [x] OBSERVABILITY: PASS — T2 emits `card_door_blocked` (manager_id · contact_id · action ·
  cause), T5 `brain_dialog_cancelled_while_thinking`, T12 the `ask_lab` started/completed PAIR;
  norm 6 binds every new path to the pairing drift-lock, and T17 syncs both
  `logging-events.md` registries.
- [x] ERROR-SURFACING: PASS — no new outbound-I/O path is introduced (T12 rides the shipped lab
  deliver seam; T13/T14 ride the shipped dispatch). The one new failure surface, T6's
  keyboard-strip, is deliberately best-effort with a suppressed narrow catch, mirroring
  `stale_flow_button.py:57-65`, because a strip failure must never block the brain hand-off —
  and the manager still gets his reply, so there is no silent-failure hole.
- [x] GROUND-TRUTH: PASS — §0.8 ledger filled for every dep this phase touches (aiogram
  `CallbackQuery.answer`, keyboards, `StateFilter`, asyncpg), each proven against the installed
  package or a repo file:line, none deferred. Every internal fact a task depends on carries its
  citation: `main_card.py:389-402` (the collapse arm), `callbacks.py:150`
  (`AGE_STOP_BLOCKED_ACTIONS`), `program_age_block.py:71` (the daily recompute), `:200-206`
  (rare chain), `doctor_dispatch.py:80-97` (the kind filter), `question_state.py:111` (the
  single anchor), `track_b_stage_view.py:49-93` (the list twins), `list_view.py:85,155,167,183,194`
  (`_append_question_line` + call sites), `mcp_producer_tools.py:1307,1333,1845` (`ask_doctor`,
  Belt 1, registration), `brain_dialog.py:91-95,251,254,261,265,299` (states + keyboards),
  `stale_flow_button.py:57-65` (the strip shape), `libs/llm/mcp/registry.py:192` (`all_tools`),
  `collected_set.py:44` (`donor_slice`), `libs/lab_link/__init__.py:205` +
  `libs/doctor_link/__init__.py:397` (the two Protocols).
- [x] CROSS-REFS: PASS — after the FINAL numbering, every internal pointer was re-grepped:
  T1–T17 all exist and are referenced only where they exist; §0.2/§0.7/§0.8, §2 (C1–C10), §3,
  §4, §8, §9 all resolve; the skill-audit row's «Recorded in §9» resolves to the section that
  exists. Design/ledger pointers (§4.5, §4.5b, §4.6, §4.7, F2-xx) were checked against the
  design's own headings.
- [x] RED-FIXTURES: PASS — the headline claim was RUN against live `master` at Plan time and is
  quoted verbatim in §3 (card `🔵 🥼 21 июл. ждём заключение 6 дн.` vs list `None → 💤`), which
  makes T9's first fixture provably red. The false-green belt
  (`test_list_line_matches_priority_group.py` green while the defect is live) is identified with
  its cause (fixtures carry `scheduled_date`) and T9 step 2 turns it red before the fix.
  T15's fixture is red for exactly one of four parameters (`rejected`) — stated in the task so
  the executor does not read a partial pass as failure. New-module fixtures (T3 `age_pin`,
  T14's `ModuleNotFoundError` guards) are the trivially-red class `dev-plan` exempts.
- [x] PATH-PIN: PASS — every path cited was verified to exist at Plan time (`ls`/`grep` sweep:
  the 14 checked paths + the render/handler/service files read in full + the six
  `docs/system/apps/potential/` and three `docs/system/apps/doctor/` spec files named in T17).
  Files the phase CREATES are marked «NEW» in their task (T1 `confirm_flow.py`, T3
  `age_pin.py`, and each new test module). One citation was corrected during this gate:
  `all_tools` lives in `libs/llm/mcp/registry.py:192`, not in `apps/doctor/mcp_tools.py`.
- [x] BLAST-GREP: PASS — (a) T14 enumerates the full deletion blast list (3 modules, 2
  Protocols, 1 impl, 4 test files) and orders a container/DI grep before deleting, per the
  proven C3b failure; (b) T9 step 4 enumerates every importer of the four deleted list builders,
  naming the non-obvious one (`formatting.py:170`'s treatment-demotion arm); (c) T15 step 4
  checks the index story of a WIDENED query and defers a migration explicitly rather than
  silently; (d) ratchets: no task adds a `# noqa` (T9 REMOVES code from a file that carries
  `C901, PLR0912`; if a helper still exceeds the cap the plan's answer is extraction, never a
  suppression) and no task adds a `container.get(` in business code (T12's tool resolves inside
  `ctx.container()`, the shipped composition-root pattern); (e) boundary guards: the four guard
  tests that pin the behaviour these tasks change are named in the tasks that change them —
  `test_cancel_handlers_have_state_filter.py` (T1, T5), `test_list_line_matches_priority_group.py`
  (T9), `test_question_line_list.py` (T11), `test_age_stop*.py` (T2, must stay green untouched).
- [x] REUSE-CATALOG: PASS — §0.7 names the cards read (all six `cards-*.md` + the registry), the
  nearest component per new concept, and the verdict for each: two REUSE (card builders,
  `format_full_text_block`), two EXTEND (`compute_question_state`, `collected_set`), three
  explicit NON-reuse with the reason (`libs.telegram.speech`, `libs.telegram.board_card`, the
  group confirm keyboard). The design's own probe report covers every concept, so no re-run is
  owed; two cards are restamped in T17 because this phase falsifies their «NOT for» lines.

---

**Plan status:** COMPLETE. `NEXT: Execute` — the hand-off carries the entry point.
