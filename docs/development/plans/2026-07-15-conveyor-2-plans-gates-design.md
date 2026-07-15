# conveyor-2-plans-gates (ф6) — design

> Date: 2026-07-15 · Status: DRAFT — awaiting owner approval.
> Parent SPEC: `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` (§4.23-A row ф6).
> This doc CARVES the ф6 slices out of the parent (as ф5а did): §4.3-C..H · §4.4-1/2/3 ·
> §4.16-A/D · §4.12 (+§4.15-3/4) · §4.8-2..7 · §4.1-6..8 · §4.11 gate mapping + legacy reads ·
> §4.22-1 ОЖИДАЕТСЯ · §4.22-1a CALENDAR strip. Where this doc and the parent disagree, the
> PARENT's owner-approved decision wins unless a deviation is marked `GRILL-…` (each was forced
> by a verified code fact and is listed in §5).
> Shipped substrate (build ON it, never reopen): `docs/system/apps/doctor/verdict.md` ·
> `docs/system/apps/doctor/core.md` · `docs/system/libs/flows/topic-turns.md`.

## 1. Problem

ф5/ф5а made the doctor TALK: verdicts are recorded with motivation + evidence, batched over the
per-topic conductor. But the manager still sees almost nothing: the 🥼 line closes bare (empty
expandable), plans are invisible, ДИФ/Вылет ignore verdicts, a reject reddens the whole card with
no donor branch, rounds 2+ don't exist, and the brains still resolve dates off a broken internal
calendar (ф1 probe 7 is RED). ф6 is the phase where the manager finally SEES the doctor conduit
and the deterministic gates arm.

**Decision drivers** (inherited from parent §1): passivity (no pings); determinism where a
mistake is irreversible (gates, dispatch — code, never brain); one source of truth (fold over
`candidate_events`, no stored gate/round state); deploy-day render parity except the one accepted
deviation (§4.16-A repaint); reuse of Конвейер-1/ф4/ф5а machinery.

**Success criteria:**
(a) a verdict's remaining plan renders live on card AND list, shrinking as steps start/finish;
(b) ДИФ/Вылет follow the §4.3-G matrix computed from verdict kind + program — never stored;
(c) a doctor-1 reject branches per §4.1-6 (donor try / full stop) with zero manager taps on the
forward path; (d) round 2+ lands in the same topic as a SECONDARY card with the previous-verdict
imprint and a reply chain; (e) **ф1 probe 7 goes GREEN** (`others/acceptance/conveyor-2/sweep/`,
re-run before and after); (f) zero new `candidate_events` event types — only additive payload
keys (parent §4.10 extension principle).

**Out of scope:** see §7.

## 2. Decision

**Reuse verdict: extend existing components** — `apps.potential.services.program_age_block`
(the gate home, parent §4.16-A), the `track_state` fold family, `apps.lab.features.board.card_ops`
/ `apps.lab.services.board_service` twins on the doctor side, `libs.flows.topic_turns` (+ a small
try-acquire API addition), `libs.llm.capture.recorder` (`merge_context` for ОЖИДАЕТСЯ),
`libs.telegram.group_sender`, `libs.core.uzbek_latin` (plan `text_uz` already guarded at the
tool seam). Built NEW (narrow, no catalog neighbour — reuse_probe §«New components/concepts»):
the remaining-plan fold, the `ConduitGates` computation, the donor-try MCP tool, the ОЖИДАЕТСЯ
composers, the CALENDAR strip + weekday seatbelt. No new packages, no new frameworks.

Option calls settled here (2-option / one-dominant-criterion — no weighted matrix, per
`dev-design` §7):
1. **Gate shape** — a NEW frozen `ConduitGates` beside `ProgramAgeBlock` in the same module,
   NOT new fields on `ProgramAgeBlock`: the age block's inputs are contact-level (dob/anketa/
   program), the gate needs both doctor folds; widening `compute_program_age_block`'s signature
   would ripple through its 13+ existing consumers for no gain. Same home = the parent's
   «one rule — many consumers» placement holds.
2. **SECONDARY detection** — the send's own CREATION-TIME retake flag, NOT a dispatch-time
   panel comparison (GRILL-3: panels evolve — ф3 itself added the «Анкета» slot; comparing a
   year-old send against today's panel misclassifies a full re-submission as SECONDARY).
   `send_to_lab` already computes `is_retake`; it is persisted into the send and rides to the
   dispatcher (§4.9).
3. **plan_step channel** — tool arg on `send_to_lab` (🧪, brain-passed from its STATE list); for
   🤒 the ф6 treatment launch is a UI flow with NO brain in the loop (verified at source — the
   flow is `text_input_cli`-based, it has no `[[FACTS]]` marker), so CODE stamps the first
   unstarted 🤒 step; the explicit brain-passed number arrives with Конвейер-3's pre-filled
   flow. Either way the WRITER stamps `{verdict_event_id, plan_step}` after code-resolving the
   latest `DOCTOR_VERDICT` event (F-Z8a: a model never carries ids).
4. **Donor-try «нет» records NO new event** — the reject verdict already stops the card; the
   answer lives in the topic + ф2 dialog capture. «Да» reuses `PROGRAM_SWITCHED`
   (`decided_by="doctor"`) — an existing type. Keeps success criterion (f).
5. **ОЖИДАЕТСЯ composers are per-app** (doctor `services/`, lab `services/`), NOT a `libs/`
   module: the inputs are disjoint per surface; a shared composer would need per-consumer
   branching — the Sandi-Metz wrong-abstraction tripwire. Only the line format convention is
   shared (a one-line contract, below the extraction floor).
6. **CALENDAR strip lives in `apps/potential/common/calendar_strip.py`** — both consumers
   (producer prompt, normalizer prompt) are in `apps/potential`; PLACE rule 1 (2nd consumer in
   one project → common/). Promotion to `libs/` waits for a 2nd project (rule 2).
7. **Stale-✅ = variant А** (owner decision 2026-07-15, this session): honest toast via
   pre-check + try-acquire, and the skipped press becomes a batch context line (§4.13).

## 3. Changes — overview

Present to the owner BEFORE §4 detail (done 2026-07-15, «proceed» received).

| № | Change | Files (primary) |
|---|---|---|
| 1 | Remaining-plan fold (one source for every hint) | `apps/potential/services/track_state/verdict_plan.py` (new) |
| 2 | Card render: verdict lines + live plan / reject reason expandables | `render/track_b_doctor_1st_line.py`, `track_b_doctor_2nd_line.py` |
| 3 | List render: always-live plan hint under any main line | `render/formatting.py`, `render/idle_line.py` |
| 4 | `ConduitGates` — the computed ДИФ/Вылет rule (matrix + arming + legacy) | `services/program_age_block.py` |
| 5 | Toast texts: 2 replacements + 7 new causes, selected off `ConduitGates` | `templates/main_card.py`, `handlers/card.py`, `render/main_card.py` |
| 6 | Full-stop refinement (donor-try lifts the stop; d2-reject re-arms) | `program_age_block.py` consumers via `ConduitGates.full_stop` |
| 7 | Donor-try MCP tool `record_donor_answer` + brain rule update | `apps/doctor/mcp_tools_donor.py` (new), `ai/surfaces/doctor-operator/.claude/rules/1-verdict.md` |
| 8 | Non-reject chain forward (donor slice → doctor 2, verbatim supplement) | `apps/potential/services/doctor_dispatch.py`, `apps/doctor/adapters/doctor_link.py`, `apps/lab/adapters/collected_set.py`, `apps/doctor/services/delivery.py` |
| 9 | Rounds 2+: SECONDARY kind, imprint card, reply chain, pins, rebuild | `doctor_dispatch.py`, `apps/doctor/services/board_service.py`, `features/board/render.py` |
| 10 | Plan-step linkage: STATE numbered lists + `plan_step` stamps + the CONVEYOR treatment entry (unblocks the cure-first loop) | `mcp_producer_tools.py`, `handlers/track_b/{submenu_handler,verdict_treatment_flow}.py`, `services/analysis_service.py`, `services/advisor_context.py` |
| 11 | ОЖИДАЕТСЯ line: doctor STATE + lab prompt + capture `context.expected` | `apps/doctor/services/verdict_context.py`, `apps/lab/features/dialog/runner.py` (+ new per-app composers) |
| 12 | CALENDAR strip + FACTS-weekday seatbelt; **probe 7 red → green** | `apps/potential/common/calendar_strip.py` (new), `producer_dialog.py`, `text_input_cli.py` |
| 13 | Stale-✅ honesty (variant А): try-acquire + honest toast + press-as-input | `libs/flows/topic_turns.py`, `apps/doctor/features/dialog/handlers.py`, `apps/lab/features/dialog/handlers.py` |
| 14 | Readers-checklist verification (zero new event types — prove it) | tests only |
| 15 | Knowledge sync: system specs · QA skills · logging registries · `timezone.md` row · dry cards | `docs/system/**`, `.claude/skills/dry/cards-*.md` |
| 16 | Eval/acceptance: probe 7 re-run; brain-rule edits belt-guarded | `others/acceptance/conveyor-2/sweep/` |

## 4. Detail

### 4.1. Remaining-plan fold — `track_state/verdict_plan.py` (new, pure)

One pure function reads the girl's current-cycle events (the SAME slice the other folds get from
`fold.py` — never its own slicing) and returns the live plan picture:

```python
@dataclass(frozen=True, slots=True)
class PlanStep:
    order: int
    step: Literal["treatment", "analyses"]   # 🤒 / 🧪 (§4.3-C icons)
    text_ru: str
    text_uz: str
    closing: bool
    doctor: Literal["doctor_1st", "doctor_2nd"]   # attribution (§4.4-2 bold labels)
    started: bool     # a launch event carries {verdict_event_id, plan_step} == (this verdict, this order)
    done: bool        # the linked flow closed (treatment 🟢 / re-take «собрано»)

@dataclass(frozen=True, slots=True)
class VerdictPlanState:
    steps: tuple[PlanStep, ...]           # BOTH doctors' latest plans, doctor-attributed
    # helpers: remaining(doctor=None) -> tuple[PlanStep, ...]  (not started, not done)
```

- Source: the LATEST `DOCTOR_VERDICT` per duty (latest-wins — a supersede replaces that doctor's
  whole plan, §4.16-B5). Legacy events produce NO plan (conveyor payloads only).
- **started**: any later event whose payload carries `verdict_event_id == <that verdict's event id>`
  and `plan_step == order`. Writers stamp it (§4.10 detail). **done**: the launched flow's close —
  for a 🤒 step, `TreatmentState` closing after the launch; for a 🧪 step, the linked send's
  `ANALYSES_COLLECTED`. Two same-type pending steps disambiguate by the explicit number (§4.12-2).
- **Unmarked launches break nothing** (parent §4.12 fallback, owner-accepted): the step stays in
  the hint until the next verdict replaces the plan. Recorded residual, see §5-G1.
- Renders read `remaining()`; STATE reads the full numbered list (started/done shown as marks is
  NOT needed — STATE lists remaining steps with their ORIGINAL numbers, so `plan_step: N` always
  means the verdict's own `order`, never a re-numbered position (invisible-invariant guard).

### 4.2. Card render — verdict lines carry the live plan / the reject reason (§4.3-D/H, §4.1-10)

`build_doctor_1st_lines` / `build_doctor_2nd_lines`, CLOSED branches:
- `CLOSED_SUCCESS` (conveyor `approved`/`cure_first` — `state.closed_event_id` points at a
  `DOCTOR_VERDICT`): the line gains `full_ru/full_uz` = motivation first line? — NO (owner render
  §4.1-10: the expandable is the REMAINING PLAN only; an empty remaining plan on a bare approve →
  expandable is the verdict motivation is NOT shown; the line stays bare as in ф5). Content:
  each remaining step of THIS doctor as `{icon} {text}` lines; CONSECUTIVE same-type steps merge
  under one icon (§4.3-C). When BOTH doctors have remaining steps, the ATTRIBUTED merge renders
  in the 🥼🥼 line's expandable per §4.4-2 (bold `<b>1-й врач:</b>` / `<b>2-й врач:</b>` labels,
  same-type steps share one icon group); the 🥼 line then shows only doctor-1's own steps.
- `CLOSED_NEGATIVE`: expandable = `🔴 {motivation}` (§4.3-H form, red circle inside), from the
  verdict event's `motivation` (`full_ru`/`full_uz` canonical keys; doctor-2 reject keeps the
  «На донора не подходит: …» wording the brain recorded).
- Legacy closes (`ANALYSIS_RESULT`/`ANALYSIS_DONOR_RESULT`) render EXACTLY as today — the new
  expandables key on `DOCTOR_VERDICT`-born states only (deploy-day parity, §1-e).
- HTML-escape at the embedding boundary; `format_full_text_block` as everywhere (templates.md §13).
- The legacy hide-rule (doctor line hides under active treatment for `treatment_needed`) keeps
  keying on the LEGACY verdict value only — a conveyor `cure_first` line NEVER hides (shipped ф5
  behaviour, verdict.md).

### 4.3. List render — the plan hint is always live (§4.3-E)

`format_candidate_view`: today `expandables` = main-line detail + demoted-treatment only. New:
- append the remaining plan (both doctors, attributed when both) AFTER the main-line detail —
  under EVERY main-line state (🟡🧪, 🟡🤒, 💊/🌙, 🔵🥼, 💤 idle — `build_idle_line` path gains the
  same hint via `format_candidate_state_lines`), steps with icons, done/started steps absent.
- partial re-take main line (`is_retake` send active): first expandable line
  `<b>Сдаёт: {re-take slot labels}.</b>` (bold = the key thing), then untouched remaining steps
  with icons, then active-treatment line as today (§4.3-E second example).
- The existing treatment-demotion expandable stays; the plan hint NEVER duplicates a step that is
  represented by a live line (that is exactly `remaining()` — started steps left the hint).

### 4.4. `ConduitGates` — the ONE computed gate (§4.3-G, §4.4-1, §4.16-A, §4.11 mapping)

New in `apps/potential/services/program_age_block.py` (the parent-fixed home):

```python
type GateCause = Literal[
    "donor_program",          # ДИФ: pure donor — always red
    "surrogate_donor_program",# ДИФ: сурмама+донор — always red (existing behaviour, kept)
    "verdict_pending",        # blue 🔵 dispatched, no verdict yet (conveyor girls only)
    "cure_first",             # latest verdict = лечение — red until his «подходит»
    "rejected_stop",          # global stop (see full_stop below)
    "doctor2_pending",        # Вылет, pure donor: red until doctor-2 «подходит»
    "both_doctors",           # Вылет, сурмама+донор: red until BOTH resolve positively (§4.4-1)
]

@dataclass(frozen=True, slots=True)
class ConduitGates:
    dif_cause: GateCause | None       # None = open
    flight_cause: GateCause | None
    full_stop: bool                   # §4.1-6 «Нет»/no-switch/branch-reject stop

def compute_conduit_gates(*, age_block, effective_program, doctor_1st, doctor_2nd,
                          program_switched_to_donor_after_reject: bool) -> ConduitGates: ...
```

Rules (all read FOLDED states — `Doctor1stState`/`Doctor2ndState` already merge legacy + conveyor
branches; the gate NEVER re-reads raw events — §5-G7):
1. **Arming (variant А, §4.16-A):** verdict/pending causes arm ONLY when the state shows doctor
   history in the current cycle: `awaiting_conclusion` (dispatched) or a close whose `verdict` is
   set (legacy `ok`/`treatment_needed`/`rejected` or conveyor kinds). A girl with no doctor
   history keeps today's behaviour exactly (deploy day: nobody reddens except the accepted
   `treatment_needed` repaint).
2. **ДИФ:** `donor_program`/`surrogate_donor_program` first (existing `dif_blocked_by_program`,
   verdict-independent); else `rejected_stop`; else `cure_first` (latest d1 verdict
   `cure_first`/legacy `treatment_needed`); else `verdict_pending` (d1 `awaiting_conclusion`);
   else open. An in-flight DIF (`dif_phase == "rescheduled"`) keeps its manage-exemption (the
   fix-3 §4.5D pattern, unchanged).
3. **Вылет by program:** pure surrogate — mirror of ДИФ minus the program causes. Pure donor —
   `rejected_stop` / `cure_first`(d2) / `verdict_pending`(d2) / `doctor2_pending` until d2
   `approved`. Сурмама+донор — `both_doctors` until d1 approved AND (d2 approved OR (d2
   `cure_first` AND a LATER d1 `approved` — the §4.4-1 rare chain: the post-treatment re-check
   goes to doctor 1 and HIS «добро» opens the flight; «later» = the d1 close date/event id after
   d2's)).
4. **`full_stop`** (§4.1-6, replaces `_is_doctor_rejected` as the stop truth): latest d1 verdict
   rejected (legacy or conveyor) AND NOT the donor try running/succeeded. Donor try
   running/succeeded ⇔ `program_switched_to_donor_after_reject` (a `PROGRAM_SWITCHED` to `donor`
   with `decided_by="doctor"` AFTER the rejecting verdict — one boolean the card fold computes)
   AND latest d2 verdict is not `rejected`. A d2 reject on the branch → stop returns. A PURE
   donor d2 reject is NOT a full stop (donor closes; §4.1-7 — the surrogacy ask is ф9).
   `_is_doctor_rejected` and its call sites (button paint, `_blocking_popup`, archive/return
   guards) switch to `ConduitGates.full_stop`; the stop render stays the existing 40+-style
   red-buttons state (§4.3-H: `🔄 Передать` red, exit 🗑 В архив).
5. **Consumers** (one rule — many consumers): `build_main_card_keyboard` paint (ДИФ + Вылет now
   both painted by cause), `card.py` click popups (Вылет gains its first gate popup),
   `advisor_context._blocks_part` STATE line (`диф: закрыт (…) · вылет: закрыт (…)` — §4.15-3),
   and §4.2's renders where the stop shapes archive buttons. Wording stays per-consumer (§4.5).

### 4.5. Toast texts (§4.16-D — owner-approved verbatim, bilingual `_t` at build)

`MainCardTemplates`: REPLACE `popup_dif_blocked_surrogate_donor` →
`⚠️ При «сурмама и донор» ДИФ не назначаем — его сделают позже в клинике`; REPLACE
`popup_doctor_rejected` → `🔴 Врач отказал — девушку можно только в архив`. ADD the cause-keyed
popups: cure-first ДИФ / cure-first Вылет / d2-pending Вылет / both-doctors Вылет /
verdict-pending ДИФ / verdict-pending Вылет (texts = the §4.16-D table rows verbatim). Kept
as-is: donor ДИФ, age stop. Selection = a pure `popup_for_cause(gate_cause)` mapping beside the
templates; UZ mirrors at build time.

### 4.6. Donor-try tool — `record_donor_answer` (§4.1-6)

New MCP tool, surface-gated `DOCTOR_OPERATOR`, registered like `record_response` (APP-container
resolution; own file to keep `mcp_tools.py` within size gates):
- **Schema:** `answer: "yes" | "no"` + `authorized_by_message_id` (B1 — the cited line where
  doctor-1/главврач said it; nurse never). Confirm-gated (`ToolContext.confirmed`) like every
  writing tool; the brain shows a confirm screen first (existing `[[CONFIRM]]` discipline).
- **Rights:** `resolve_verdict_actor` in the case's group — duty holder or `verdict_override`;
  refusal directives mirror `record_response`'s.
- **Preconditions (code):** the case's latest verdict is a `rejected` on `surrogate_verdict`
  duty; the donor age gate is OPEN (re-checked in code — the brain already refuses to ask when
  STATE says closed, §4.1-6); effective program is `surrogate`/`surrogate_donor`.
- **«yes»:** (1) switch the program column to `donor` through the SAME service path
  `set_switch_program` uses, writing `PROGRAM_SWITCHED {decided_by:"doctor", from, to, dialog_id}`
  (existing event type — readers unchanged); (2) fire the donor-slice forward (§4.7) to doctor 2
  with the supplement = doctor-1's EXACT rejection reason (§4.6-9 donor-try form). Card then
  renders the §4.1-6 intermediate picture by fold alone (red 🥼 + blue 🥼🥼; stop lifted per
  §4.4-4).
- **«no»:** records nothing new — the reject verdict already arms `full_stop`; the answer stays
  in the topic + ф2 capture. (Decision §2-4.)
- **Brain:** `1-verdict.md` «After a reject» rewritten — the tool now exists; the brain asks the
  §4.1-6 question, collects the answer, confirm, calls the tool; age-gate-closed → answers itself,
  no ask (unchanged). Additive rules edit → `dev-ai-brain` + belt (§4.16).

### 4.7. The chain forward — donor slice to doctor 2 (§4.1-6, §4.5-4, §4.6-9)

Deterministic CODE on the verdict commit (no brain in the chain):
- **Trigger:** a committed d1 verdict on a `surrogate_donor` girl with kind `approved`/`cure_first`
  → forward immediately (the two verdicts may run in parallel with treatment, §4.1-6); kind
  `rejected` → forward ONLY via `record_donor_answer("yes")` (§4.6). Pure `donor` and pure
  `surrogate` never forward.
- **What ships:** the DONOR SLICE of the already-collected set — lab-side filter of
  `collected_set(send_id)` to the `_DONOR` panel slots + анкета pages (§4.5-4; the slice rule
  lives in `apps/lab/adapters/collected_set.py` beside the C2 rule). Delivery via the existing
  `compose_delivery(cs, supplement=…)` — the ф4 `supplement=None` (C13) hole closes:
  `<b>🥼 Заключение 1-го врача ({name}):</b> {his verdict + prescriptions VERBATIM}` — built from
  the verdict event's motivation+plan texts; treatment-STATUS words never composed (the text IS
  verbatim doctor words, §4.6-9); on the donor-try branch the supplement is his exact rejection
  reason instead.
- **Commit mark + idempotency (GRILL-2 — a real catch):** the forward writes `sent_to_doctor`
  with `duty="donor_verdict"` and the SAME `send_id`. `_already_sent` becomes **duty-scoped**
  (`payload->>'duty'`), else the d1 dispatch's mark suppresses the forward forever. The sweep
  gains a second pending shape: d1 verdict non-reject on a `surrogate_donor` girl (or a recorded
  donor-try «yes») with no NEWER `sent_to_doctor(duty=donor_verdict)` → retry + the 1 h
  `doctor_dispatch_stuck` escalation (§4.1-5 «the dispatch must always leave» now covers the
  forward). The existing `_PENDING_SQL` (collected-without-dispatch) is untouched — the forward
  sweep is a separate query on the same principle.
- **Supersede rule (grill):** the forward fires once per (case round, first non-reject verdict);
  a later supersede to `rejected` does NOT recall doctor 2 — gates recompute off the latest d1
  verdict anyway (stop wins); d2's already-open case simply lives on. Recorded, accepted (§5-R1).

### 4.8. Doctor-2 outcomes render (§4.1-7/8)

No new mechanics: d2's verdicts arrive via the same `record_response` (duty discriminator) and
fold through `compute_doctor_2nd`. ф6 adds only §4.2/§4.3/§4.4 treatment of them: reject →
donor-only close (red 🥼🥼 + reason expandable; approved surrogate life continues, d1's green
line above by date), `cure_first` → plan hints + gates per matrix. The §4.1-7 «manager asks
doctor 1 about surrogacy for a pure-donor reject» flow is ф9 (§4.14 case Б) — NOT here.

### 4.9. Rounds 2+ (§4.8-2/3/4/7, §4.12-1/3)

- **Kind:** `DispatchResult`/`sent_to_doctor.round_kind` = `secondary` iff the send was created
  as a re-take (`is_retake` at `send_to_lab` time, persisted on the send row / SENT_TO_LAB
  payload and read back by the dispatcher — Decision §2-2). Everything else stays `primary`
  (incl. a full re-submission after expiry — clean-slate card per §4.8-2).
- **Secondary card:** caption gains the PREVIOUS verdict tail (`· 🤒🧪 Лечение` — from the
  case's latest `verdict_committed`/snapshot via the shipped `verdict_tail`); the four kind
  buttons RETURN (state 1 — `ensure_verdict_keyboard` already renders per-round: the new round
  has `chosen_kind=None`, `committed=False`); `📋 Список` = ONLY the re-taken slots (the send's
  own checklist — it IS the subset); files + translations arrive as normal §4.6 messages; NO
  анкета pack on secondary (`compose_delivery` gains a `round_kind` switch — the анкета already
  sits above in the topic, §4.6-5a).
- **Reply chain (§4.8-3):** every new round card (board AND topic) is sent as a reply to the
  previous round's card (`allow_sending_without_reply=true` — the parent verified no age limit);
  ids come from `snapshot.rounds[-1]` (board id never swept; topic id = the re-posted instance
  after a rebuild — the snapshot holds current ids by contract).
- **Pins (§4.8-4):** the new round's topic card is pinned (joins `pinned_message_ids`); old pins
  never removed; board never pins. Rebuild (§4.8-7) re-posts ALL rounds' cards + files 1:1 and
  re-pins from `pinned_message_ids` — ф4's `ensure_topic` already walks all rounds; ф6 verifies
  + extends it to re-post per-round CARDS with their tails (Plan task: confirm the shipped
  rebuild's card handling, extend where bare).
- **round_no:** stays the dispatcher's `len(rounds)+1` recorded per case (shipped ф4);
  `sent_to_doctor.round_no` remains the fold's display source. (Parent §4.12-1 «computed» is
  satisfied — the count derives from the same event chain; no second truth is introduced.)
- **The loop (§4.12-3):** re-take «собрано» fires the SAME `analyses_collected → fire_dispatch`
  path — zero new trigger code; the new verdict's plan REPLACES the old in every hint (fold
  latest-wins).

### 4.10. Plan-step linkage (§4.12-2, §4.15-3/4)

- **STATE (code-composed, `advisor_context.py`):** (a) the gates line (§4.4-5); (b) the doctor
  plan as a numbered list — `план врача: шаг 1 🤒 антибиотик (начат) · шаг 2 🧪 мазок` — numbers
  are the verdict's own `order` values; (c) the existing lines untouched.
- **🧪 launch:** `send_to_lab` gains optional `plan_step: int`; the tool resolves the latest
  `DOCTOR_VERDICT` event of the girl in code and stamps `{"verdict_event_id": …, "plan_step": N}`
  into the SENT_TO_LAB payload (additive keys; readers ignore).
- **🤒 launch — the CONVEYOR treatment entry (GRILL-9, verified at source):** today a fresh
  treatment can ONLY be born from the LEGACY doctor-verdict flow —
  `verdict_treatment_flow` SAVE aborts when `card.doctor_1st.scheduled_event_id is None`
  (conveyor states never set it) and writes a legacy `ANALYSIS_RESULT(treatment_needed)` pair;
  the 🤒 submenu button for a non-active treatment pops «не активно»
  (`submenu_handler::on_treatment_stage`, `_ENTRY_KINDS` branch). Without a fix the §4.3-F
  cure-first loop physically dead-ends at step 1. ф6: `on_treatment_stage` gains a conveyor
  branch — treatment non-active AND the remaining plan holds a pending 🤒 step → enter the SAME
  text+date flow in conveyor mode; its SAVE writes ONLY `ACTION_SCHEDULED(kind=treatment)`
  (a new `AnalysisService` method — NO legacy `ANALYSIS_RESULT` pair, no chain requirement)
  stamped with `{verdict_event_id, plan_step}` of the FIRST unstarted 🤒 step (code-resolved;
  no brain in this UI path — Decision §2-3). Pre-filled prescription UX stays Конвейер-3;
  here the manager types the prescription as in any treatment edit.
- **Brain edits (additive, belt-guarded):** the producer/treatment rules gain the step-mark duty
  (`8-producer.md` / `7-treatment.md`: «launching from the doctor's plan, pass `plan_step` — the
  number from YOUR STATE list; never an id») + the refuse-early gates line reading. Wording at
  Execute via `dev-ai-brain`.

### 4.11. ОЖИДАЕТСЯ (§4.22-1)

- **Doctor:** `build_expected_line(case, snapshot, cs)` in `apps/doctor/services/` — from what
  exists NOW: round no/kind · `chosen_kind` («выбран тип — ждём подтверждения основания») ·
  remaining plan steps · «ждём вердикт» when none. Appended to `build_verdict_state` output.
- **Lab:** `build_expected_line(...)` in `apps/lab/services/` — empty panel slots («пусто ещё N
  слотов: …») · time since the last file (the owner's «похоже, идёт пачка» heuristic, code-only
  wording thresholds) . Joins the lab topic dialog's first-turn prompt (`runner.py`).
- Format contract (shared by convention only): one line, `ОЖИДАЕТСЯ: a · b · c`.
- **Stored:** the composed line rides into `brain_dialogs.context.expected` via
  `DialogRecorder`/repo `merge_context` at dialog open on both surfaces (the ф2 field waiting for
  ф6). Open questions/typed statuses join in ф7 — the composer grows additively.
- Staleness: first-turn-only, like all of STATE (K-6 family — live-acceptance watch item, §5-G8).

### 4.12. CALENDAR strip + FACTS-weekday seatbelt (§4.22-1a) — probe 7 goes green

- **Composer:** `apps/potential/common/calendar_strip.py` — pure
  `calendar_strip(today: date) -> str`, EXACTLY the parent's format (two weeks, RU weekday
  abbreviations):
  `TODAY: 2026-07-13 (понедельник)\nCALENDAR: эта неделя — пн 13 · вт 14 · … \n следующая — пн 20 · …`.
  Clock = `business_today()` only (timezone.md §4; a `timezone.md` table row is added —
  applied-sync, listed for the owner).
- **Wiring:** `producer_dialog._first_turn_prompt` replaces its bare `TODAY:` line with the
  strip; `text_input_cli._build_normalizer_prompt` gains the strip on the FIRST-input branch
  (corrections branch stays lean — the session memory holds it).
- **Seatbelt (code, the existing FACTS choke point):** when the manager's INPUT of the
  date-carrying turn contains a RU weekday word (word list beside the strip composer, incl.
  inflections) and the committed `[[FACTS]].appointment_date` falls on a DIFFERENT weekday →
  refuse the commit with a brain-facing directive to re-ask (the same shape as `_facts_match`'s
  refusal path). Known false-positive class («не в пятницу, а в субботу») costs one extra
  confirm turn — accepted (§5-G6).
- **Acceptance:** probe 7 re-run on the live stand — RED before (recorded), GREEN after; the
  probe already asserts the FACTS date AND the printed weekday. The ф1-rewritten brain date rule
  is UPDATED to read the strip (lookup, not arithmetic) — same task as the strip, one belt run.

### 4.13. Stale-✅ honesty — variant А (owner 2026-07-15)

- **Conductor:** `submit_exclusive` splits into `try_begin_exclusive(key) -> ExclusiveToken | None`
  (sync try-acquire + queue-empty check) and the run; the shipped `submit_exclusive` remains as
  the composition (no caller churn beyond the two dialog handlers). Spec + dry card updated.
- **Handlers (doctor + lab ✅ paths):** pre-check FIRST → clean: flash the brain-composed toast
  and run exactly as today; stale: honest toast
  «Пришли новые сообщения — покажу обновлённое подтверждение» (RU verbatim; bilingual `_t` with
  UZ mirror for the lab surface), strip the keyboard, and ENQUEUE a synthetic context line into
  the topic queue: a `TopicLine` from the presser, code-composed text
  `[нажал ✅ на предыдущем экране подтверждения]`.
- **Runner guard (grill):** the batch runner DROPS the synthetic line when the round's verdict
  is already committed (prevents a post-commit ghost re-confirm, §5-G4).
- **Brain:** one additive rule line — a bracketed press line means «he already agreed; once the
  new lines are folded in, re-present the confirm first» (belt-guarded).
- The microsecond check→acquire TOCTOU window remains and is accepted: the synthetic-line path
  also covers it (both stale exits enqueue the line); only the toast can be optimistic in that
  window, narrowed from a whole model turn to microseconds (§5-G4 residual).
- `topic_confirm_skipped_stale` stays as the log event on both stale exits.

### 4.14. Readers checklist — verification only (§4.11)

ф6 introduces ZERO new `candidate_events` types. Verification tasks: (1) additive payload keys
(`verdict_event_id`/`plan_step` on SENT_TO_LAB + ACTION_SCHEDULED; duty-scoped dispatch marks)
crash no reader — `grep` every `candidate_events` consumer per the parent checklist (folds ·
`advisor_context` · `detailed_rows`/`summary_tables` · unseen fold); (2) `PROGRAM_SWITCHED
decided_by="doctor"` renders correctly in HISTORY (the renderer already exists — verify wording).

### 4.15. Knowledge sync (process gate)

- System specs: `track-b.md` (plan hints, rounds), `track-d.md` (ConduitGates), `doctor/verdict.md`
  (donor tool, stale-✅), `doctor/core.md` (forward, secondary rounds, duty-scoped marks),
  `topic-turns.md` (try_begin_exclusive), normalizer lifecycle spec (strip + seatbelt).
- QA manager skills: potential-track-b / track-d (gates wording, plan hints) — bilingual, UZ from
  code (`feedback_skills_bilingual_ru_uz`).
- Registries: `docs/<proj>/logging-events.md` for new events (`doctor_donor_answer_recorded`,
  `dispatch_forward_*`, `facts_weekday_refused`, honest-toast events — final names at Plan);
  `timezone.md` row (strip); dry cards (`libs.flows.topic_turns` update + a card for
  `verdict_plan`/`calendar_strip` if they earn one at Post-work).
- Brain edits ride `dev-ai-brain` + the §4.23-D belt (probes re-run over the edited pack).

### 4.16. Logging (rules `logging.md`)

Every new path emits `*_started`/`*_completed` at INFO with `contact_id`/`case_id`/`flow_run_id`:
the forward (`doctor_forward_started/completed/skipped_duplicate/stuck`), the donor tool
(`doctor_tool_donor_answer_*`), gate popups (existing `action_blocked_popup` + `cause` field),
seatbelt refusals (`facts_weekday_refused`, INFO — a refusal is a normal brain-facing directive),
stale-✅ (`topic_confirm_skipped_stale` + `synthetic_confirm_line_enqueued`). Errors that strand a
girl (forward stuck > 1 h) → ERROR (error topic), per the ф4 precedent.

## 5. Grill results (pre-mortem design-grill mode + red-team + inversion; 2026-07-15)

Pre-mortem («3 months later it failed — why?», 8 causes):
- **G1 — unmarked launches make hints lie.** The brain forgets `plan_step` → a started step stays
  in the hint beside its live line. ACCEPTED (parent §4.12 fallback) + a belt probe for the
  step-mark duty; the next verdict self-heals.
- **G2/G7 — deploy-day gate surprises.** Legacy stops must not un-arm: the gate reads FOLDED
  states (the folds already merge legacy branches) and the same event slice as every fold —
  MITIGATED by design constraint §4.4 («never re-reads raw events»). The `treatment_needed`
  repaint (~6 girls at last prod count) is the owner-accepted deviation, re-counted at deploy.
- **G3 — SECONDARY misclassification on panel evolution.** MITIGATED: kind keys on the send's
  creation-time retake flag, never a dispatch-time panel diff (Decision §2-2).
- **G4 — ghost re-confirm after commit.** The synthetic press line could resurrect a confirm for
  an already-recorded verdict. MITIGATED: runner drops it when the round is committed (§4.13).
  Residual: a microsecond optimistic-toast window — accepted (was a whole model turn).
- **G5 — strip wording drifts from the brain rule/probe.** MITIGATED: format fixed verbatim in
  §4.12; rule + strip + probe re-run in one task.
- **G6 — seatbelt false positives** («не в пятницу, а в субботу») — cost is one extra confirm
  turn; ACCEPTED, logged (`facts_weekday_refused`) so live acceptance can measure the rate.
- **G8 — ОЖИДАЕТСЯ staleness inside a long dialog** — first-turn-only like all STATE; ACCEPTED,
  K-6 live-acceptance watch item.
- **GRILL-2 (found while red-teaming the forward) — dispatch idempotency key too coarse.**
  `_already_sent` on `send_id` alone would suppress the d2 forward (the d1 mark exists for the
  same send). FIXED IN DESIGN: duty-scoped marks + a forward-specific sweep shape (§4.7).
- **GRILL-9 (found verifying §4.10 at source) — the cure-first loop dead-ends at treatment.**
  The only fresh-treatment writer requires the LEGACY doctor chain
  (`scheduled_event_id`) and the 🤒 submenu pops «не активно» for a non-active treatment — a
  conveyor cure-first girl could never start her plan. FIXED IN DESIGN: the conveyor treatment
  entry + a legacy-pair-free SAVE (§4.10). This also corrects an earlier draft claim — the
  treatment flow has NO `[[FACTS]]` channel; the stamp is code-side.

Red-team: supersede-after-forward does not recall d2 (accepted, §4.7 — gates recompute anyway);
empty plan on bare approve → no accordion (render guard); plan fold is pure and cheap at list
scale; two same-type pending steps disambiguated by original `order` numbers (STATE never
re-numbers).

Inversion — the guaranteed-failure moves are absent: no stored gate/round/stop state (all
computed); no brain-carried ids (numbers + code stamps); no second dispatch truth (one event,
duty-scoped); no pings.

Prerequisite feasibility: no new owner-side setup — groups/registry live on LAB, probe 7 stand
exists, colored buttons + reply-chain + pins all verified in the parent's spikes. The live
doctor-flow acceptance (owed since ф5) remains an OWNER-run activity after ф6 lands the
manager-facing half.

## 6. Self-review

Passed 2026-07-15 (author, main context): contradictions — §4.4 gate rules cross-checked against
the §4.3-G matrix + §4.4-1 rare chain + §4.16-A arming (consistent); duplication — renders all
read §4.1's fold, popups all read §4.4's causes (single sources); ambiguity — the two grill
deviations are marked GRILL-* with their forcing facts (GRILL-2 duty-scoped marks · GRILL-3
creation-time retake flag · GRILL-9 conveyor treatment entry); scope — 16 changes ≈ the map's 15–17
budget, first-split candidate acknowledged (Plan re-slices via the owner if >16 tasks);
completeness — every ф6 slice section mapped to a §4 change (§4.3-C..H → 4.1–4.3; §4.4-1/2/3 →
4.4/4.2; §4.16-A/D → 4.4/4.5; §4.12+§4.15-3/4 → 4.10; §4.8-2..7 → 4.9; §4.1-6..8 → 4.6–4.8;
§4.11 → 4.4/4.14; §4.22-1 → 4.11; §4.22-1a → 4.12; the ф5а residual UX → 4.13); unproven
assumptions — promoted to §5 (G1/G4/G6/G8 accepted-with-watch, rest mitigated). English-only;
verbatim RU UI strings per the parent's header rule.

## 7. Out of scope

- ф7+: `doctor_message` storage, 💬 badges, the §4.9 inbox, media routing in topics,
  `read_case_file` + `file_no` delivery, messaging standard (§4.17).
- ф8/ф9: triage, girl-less shelf, program questions (§4.14 — incl. the §4.1-7 surrogacy ask for
  a rejected pure donor), repeat entries, multi-party assembled decisions (§4.18-B3/B4/C).
- Treatment EXECUTION (purchase control, pre-filled prescriptions UX) — Конвейер-3; ф6 only
  links launched flows to plan steps.
- Deployment — big-bang, owner-run; no merge to `main`.
- The ф5-owed LIVE ACCEPTANCE of the doctor flow — owner-run, unblocked (not performed) by ф6.

## New components/concepts

Reuse probe run 2026-07-15 —
`uv run python -m tooling.dry.probe.reuse_probe "verdict plan steps live hint expandable render,
dif flight gate computed from verdict kind and program, red button toast cause, plan step linkage
launch flow stamp, secondary round card previous verdict imprint reply chain, doctor reject donor
branch forward doctor 2, full stop render archive only, calendar strip weekday resolution state
prompt, ozhidaetsya expected line composer, facts weekday seatbelt cross-check" --area
apps/potential --area apps/doctor --area libs`.

Report: similar symbols — only generic hits (`Settings`, model enums; top real neighbours are the
mechanisms this design extends); similar FEATURES — `docs/system/apps/potential/track-b.md` +
`track-d.md` (the fold/render families changes 1–6 extend) + the logging-events registries;
**duplicate families in area: 0** (repo total 34 — pre-existing, none touched; the new renders
must not join the listed potential-render families — re-probe at Plan per standing rule).

**Reuse verdict: extend existing components** — `apps.potential.services.program_age_block`
(gates home), the `track_state` fold family, `libs.flows.topic_turns` (+`try_begin_exclusive`),
`libs.llm.capture.recorder` (`merge_context`), `apps.lab.features.board.card_ops` /
`board_service` doctor twins, `compose_delivery(supplement=…)`. Build new (no catalog neighbour —
probe above): `verdict_plan` fold · `ConduitGates` · `record_donor_answer` · ОЖИДАЕТСЯ composers ·
`calendar_strip` + weekday seatbelt.
