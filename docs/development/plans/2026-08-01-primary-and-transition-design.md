# primary-and-transition — design

> Date: 2026-08-01 · Status: DESIGN (owner rulings 2026-08-01 live acceptance + this session).
> Foundation: `docs/development/plans/2026-07-02-conduit-0-foundation-design.md` (brain-conductor,
> MCP-vs-code split, event store, one fold). Sibling seed consuming the same boundary:
> backlog row `lab-topic-dialog` block E (its Design cites the symbol built here).

## 1. Problem

Context. The conduit ships full-panel lab rounds and a doctor conveyor, but program authority
is fuzzy: the manager may set/switch the girl's program (surrogate / surrogate_donor / donor)
any time before her lab arrival (`set_switch_program` came-gate, fix-3 §4.14), every later send
re-collects a FULL panel, and nothing stops a re-entering girl from being dispatched into a
program a doctor has already refused her. Owner rulings (2026-08-01, live acceptance):
- ONE cycle has ONE set of PRIMARIES (the cycle's first panel — surrogate, donor, or their
  union); the owner named the vocabulary: the code calls it PRIMARY too.
- The manager owns the round — reschedule, cancel, and the program itself — until the FIRST
  ACCEPTED analysis of the round (owner's word this session: «от первого принятого»; this ONE
  definition also serves lab-topic-dialog block E). From that moment the round completes
  normally and the program changes ONLY by a doctor's authorization; the manager relays the
  girl's wish, the brain guides humanly.
- Transition/combination after primaries = ДОСДАЧА: the doctor orders only the panel DIFF; she
  may top up in ANY lab; credit across programs happens naturally (supersedes the dead
  manager-driven «зачёт при смене программы» idea). The partial-panel mechanics built here are
  Conveyor-4's bricks.
- Entry guard on primaries: refuse dispatch when a standing decision exists — donor age ·
  a prior surrogate refusal re-asked · CROSS-verdicts (donor-side doctor said «не подходит»
  even off a partial set → donor primaries blocked).

Decision drivers. (a) Mechanical enforceability — walls in TOOLS, the brain cannot bypass even
if it decides to (the age-gate pattern); (b) maximal reuse of shipped machinery (folds, gates,
`merge_snapshot_for_program`, verdict plans, doctor forward); (c) ONE boundary fact consumed by
both this phase and lab-topic-dialog block E; (d) no cross-project imports — everything crosses
via `libs/lab_link`; (e) refusals voiced BY the brain by principle, facts ride tool refusal
texts, never hardcoded phrases; (f) foundation §8: связь = запись в БД, one fold/read-model.

Success criteria. After this phase: a manager-surface program switch with ≥1 accepted analysis
in the cycle is tool-refused regardless of arguments; a doctor-authorized transition produces a
top-up send whose checklist arrives pre-ticked with everything already accepted; a collected
top-up round reaches the ORDERING doctor, not the plain program mapping; dispatch into a
standing-refused program is tool-refused; both phases read one named fold fact.

Out of scope — see §7.

## 2. Decision

Per-fork options (each has one dominant criterion → weighted matrix skipped, dev-design §7):

| Fork | Options | Chosen + why |
|---|---|---|
| D1 boundary fact home | (a) sink milestone event mirrored into `candidate_events` + fold field · (b) live `lab_link` read of the snapshot at gate time | **(a)** — foundation §8 (state = events + one fold); (b) puts a cross-boundary query inside a gate path and block E would need a second reader |
| D2 top-up mechanics | (A) carry-forward snapshot: new send starts as the previous round's final snapshot re-cut by `merge_snapshot_for_program` · (B) explicit subset-send with its own mini-panel | **(A)** — reuses shipped merge + checklist renders partial fills natively; credit-across-programs falls out with zero new arithmetic; (B) re-plumbs completeness/render/collected everywhere |
| D3 program wall | (i) trust the `decided_by` arg · (ii) manager-surface tool refuses ANY post-boundary switch; doctor-decided switches ride the shipped doctor-side `program_switched_by_doctor` · (iii) manager tool allowed when a doctor authorization event exists | **(ii)** — the wall must be brain-proof (i fails); (iii) duplicates the doctor path the conveyor already ships |
| D4 top-up routing | (α) keep program→duty mapping · (β) route by the send's ORDER context (plan step's doctor / transition's added side), fallback to program mapping | **(β)** — under (α) the first doctor receives a round he already ruled (grill G6) |

Reuse verdict: extend existing components — `apps.potential.adapters.lab_sink` (new milestone
method beside `lab_came`, same `_write_milestone` idempotency), `libs.lab_link` (one port method
+ one `create_send` param), `apps.potential.services.track_state.effective_program` (sibling
predicate `is_surrogate_rejected` beside `is_donor_rejected`), `apps.potential.mcp_producer_tools`
(`_program_gate` + `set_switch_program`/`send_to_lab` gate branches), `apps.lab.models.snapshot`
(`merge_snapshot_for_program` reused as the carry-forward constructor), `apps.lab.services.send_service`
(carry-forward branch in `create_send`, accepted-aware belt in `rebuild_send_program`),
`apps.potential.services.doctor_dispatch` (routing by order context; `_build_supplement` reused) —
plus build new (no catalog neighbour — the probe found none): the small pure fold
`apps.potential.services.track_state.primaries` (`compute_primaries`), the concept the owner
explicitly asked to NAME in code.

## New components/concepts

Probe: `uv run python -m tooling.dry.probe.reuse_probe "analysis accepted milestone event,
primaries started fold fact, surrogate rejected standing block, carry-forward panel snapshot
top-up send, doctor routing duty for top-up round, primary round vocabulary"` (2026-08-01):

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols == (7 of 985 raw — generic Protocol noise: SpeakerRole, ContactPhoneReader,
ContactReturnToQueueWriter, ManagerListReader, ManagerRoleReader, create_text_input_llm_router,
libs.core.timezone — none is a neighbour of these concepts)
== similar FEATURES == Track B spec `docs/system/apps/potential/track-b.md` (the spec this phase
must re-sync), normalizer history-scoping / lifecycle docs, redis-keys — reference docs, not
components.
== duplicate families in your area == 22 repo-wide families, all in call_bot/potential HANDLER
picker/flow files (archive_flow↔return_flow, coke/period pickers, confirm_flow↔other_text_flow)
— this design adds folds/services/gates, no third instance of any listed family.
```

Verdict per half: no similar symbol or family covers the new concepts → the fold `primaries.py`
is honestly new; every other change extends a named registry module (see Reuse verdict).

## 3. Changes — overview

Presented to the owner 2026-08-01 in chat (plain-RU numbered list) — approved «закрывай дизайн»;
the stuck-round escape explicitly deferred by the owner («это потом не сейчас»).

| № | What changes | Files (primary) |
|---|---|---|
| 1 | Boundary milestone: lab reports the round's first ACCEPTED analysis into `candidate_events` (`ANALYSIS_ACCEPTED`, idempotent per send, fired on every accept — self-healing) | `libs/lab_link/__init__.py`, `apps/potential/adapters/lab_sink.py`, `apps/lab/services/lab_intake_service.py`, `apps/potential/models/enums.py` |
| 2 | Primaries fold: `compute_primaries(events)` → cycle-scoped `PrimariesState` (started/on, accepted send ids) — the ONE symbol both phases read | `apps/potential/services/track_state/primaries.py` (new), `apps/potential/models/card_data.py` or fold wiring |
| 3 | Program wall: `set_switch_program` refuses ANY manager-surface switch once primaries started (came-gate replaced); `send_to_lab` refuses a program that differs from the persisted one once primaries started (closes the Review-[10] auto-switch backdoor) | `apps/potential/mcp_producer_tools.py`, `apps/potential/mcp_producer_messages.py` |
| 4 | Lab-side belt moves: `rebuild_send_program` allows the re-cut while ZERO analyses are accepted (even ARRIVED), refuses from the first accepted fill | `apps/lab/services/send_service.py` |
| 5 | Entry guard: standing surrogate refusal — `is_surrogate_rejected` (latest d1 verdict `rejected`, legacy `ANALYSIS_RESULT` included) blocks surrogate-family dispatch/ask in `_program_gate`; donor cross-verdict coverage verified + drift-locked (already blocks by construction) | `apps/potential/services/track_state/effective_program.py`, `apps/potential/mcp_producer_tools.py` |
| 6 | Top-up send: post-primaries `create_send` carries `carry_from_send_id` → snapshot born as `merge_snapshot_for_program(previous final snapshot, new program)` — checklist pre-ticked, lab collects the diff, ANY lab | `libs/lab_link/__init__.py`, `apps/lab/services/send_service.py`, `apps/potential/mcp_producer_tools.py` |
| 7 | Top-up routing: `dispatch_one` routes a collected round by its ORDER context — plan-step sends to the ordering doctor's duty, transition sends to the added side's duty (`duty_for_transition(prev, new)`), plain primaries by program mapping; package = full set + prior verdict (reuses `_build_supplement`) | `apps/potential/services/doctor_dispatch.py`, `apps/potential/mcp_producer_tools.py` (payload stamp) |
| 8 | PRIMARY vocabulary in code: the fold module/state named `primaries`; SENT_TO_LAB payload gains additive `round` context keys; no persisted renames | change 2 + 6 files |
| 9 | Brain rule deltas (principles only, no canned phrases): producer — primaries vocabulary, post-boundary program conduct (relay to doctor, never re-try the tool), entry-refusal voicing; doctor — transition authorization names the top-up | `ai/surfaces/` producer + doctor rule files (exact files at Execute) |
| 10 | Guards + spec sync: gate matrix tests, milestone idempotency, one-boundary drift-lock, routing tests, carry-forward merge tests; `docs/system/apps/potential/track-b.md` + lab send-lifecycle spec re-synced | `tests/…` mirrors, `docs/system/…` |

One phase (no split): 1–2 are the spine every other change consumes; 3–5 and 6–7 are two thin
arms over it. Plan may sequence 6–7 last.

## 4. Detail

### 4.1 Boundary milestone — `ANALYSIS_ACCEPTED` (change 1)
- `EventType.ANALYSIS_ACCEPTED = "analysis_accepted"` (append-only vocabulary, PM-1 naming).
- Port: `CandidateLabSink.analysis_accepted(*, contact_id, send_id, panel_item, accepted_on)`.
- Adapter `EventCandidateLabSink.analysis_accepted`: `_write_milestone` idempotency — keyed
  `(contact_id, event_type, payload->>'send_id')`, ONE row per send (the FIRST accept wins);
  payload `{send_id, panel_item, accepted_on}`; mirror fires (open card repaints, fix-3 §4.8).
- Producer: `LabIntakeService.record`, post-commit beside `_report_blood`: every verdict in
  `_ACCEPT_VERDICTS` calls the sink. At-least-once by construction: a lost first write is
  re-attempted by the NEXT accepted file of the same send (grill G1); a sink failure logs at
  ERROR (error topic, logging.md §5), never blocks the record transaction.
- No backfill: the conveyor is not deployed (big-bang pending); LAB rounds in flight at build
  time simply flip on their next accept (grill G10, accepted).

### 4.2 Primaries fold — `compute_primaries` (change 2)
- New pure fold `apps/potential/services/track_state/primaries.py`:
  `PrimariesState(started_on: date | None, first_send_id: int | None, accepted_send_ids: frozenset[int])`,
  `compute_primaries(events)`; `started` derived (`started_on is not None`).
- Cycle cut: the fold resets on `ADDED_TO_PIPELINE` (the `fresh_cycle` lifecycle precedent) —
  a girl re-entering потенциальные starts with a clean program authority (grill G3). Standing
  DOCTOR blocks (change 5) deliberately do NOT reset — they are contact-lifetime, lifted only
  by a newer doctor ruling.
- Consumers this phase: the change-3 gates. Named consumer next phases: lab-topic-dialog block E
  (reschedule/cancel gates — reads `accepted_send_ids` for the ACTIVE send), never a second
  counter (grill G7; drift-lock in change 10 pins the gate→fold edge).
- Legacy manual rounds (`ACTION_SCHEDULED(kind=analysis)`, no lab send) never produce the
  milestone → boundary never flips there; those rounds remain close_send-only as today (G9).

### 4.3 Program wall (change 3)
- `_run_set_switch_program`: the fix-3 §4.14 came-gate is REPLACED by the primaries-gate —
  `compute_primaries(card.events).started` → refuse, regardless of `decided_by` (the arg stays
  honest for the pre-boundary first-set path; the wall does not read it — grill: the brain must
  be unable to lie through an argument). Between arrival and the first accepted analysis the
  switch is now ALLOWED (the owner's «пришла, но сдача сорвалась» escape). Refusal text: new
  `ProducerMsg.SWITCH_AFTER_PRIMARIES` carrying the fact + sense-direction («решение о
  программе теперь у врача — передайте его словом»); the brain voices it by principle.
- `_run_send_to_lab`: new gate directly after `_program_gate` — when primaries started AND
  `program != card.contact.program_type`: refuse (`ProducerMsg.SEND_PROGRAM_LOCKED`). Without
  it the Review-[10] «dispatched program is authoritative» auto-persist is a program-switch
  backdoor. The legal top-up flow: the doctor's `program_switched_by_doctor` flips the column
  FIRST, then the manager dispatches under the (now-matching) new program.
- Doctor path untouched: `program_switched_by_doctor` (column + `PROGRAM_SWITCHED
  decided_by='doctor'` + motivation) stays ungated — the doctor's surface is never walled.
- `ask_doctor` / `deliver_to_doctor` / `ask_lab` / `deliver_to_topic`: untouched — post-boundary
  relay rides them.

### 4.4 Lab-side belt (change 4)
- `SendService.rebuild_send_program`: the `status is not ANNOUNCED → refuse` belt becomes
  «refuse when the snapshot has ≥1 filled slot; else allow for ANNOUNCED and ARRIVED». The
  potential-side gate (4.3) is the first wall; this stays the lab-side belt so a filled panel
  can never be re-cut mid-collection.
- Race window (grill G2): between the gate's card fetch and a concurrent accept commit, a switch
  can land whose rebuild then refuses → program column and panel diverge. Accepted as the same
  seconds-class race the came-gate had; made LOUD: the refusal branch logs
  `lab_rebuild_program_refused` at ERROR (error topic) when fills exist while the contact's
  persisted program differs from the send's — today's INFO stays for the benign statuses.

### 4.5 Entry guard — standing decisions (change 5)
- `effective_program.py` gains the symmetric reader: `latest_surrogate_verdict(events)` (walks
  `DOCTOR_VERDICT duty='surrogate_verdict'` kind + legacy `ANALYSIS_RESULT` verdict, latest
  wins) and `is_surrogate_rejected(events)`.
- `_program_gate`: for `_SURROGATE_PROGRAMS`, after the pre-entry check —
  `is_surrogate_rejected` → refuse `ProducerMsg.SURROGATE_REJECTED_FINAL`. Blocks `send_to_lab`,
  `set_switch_program`, `ask_doctor(program=surrogate*)` — the shipped f9 pre-entry precedent
  (a denied program is not formally re-asked). Pure-donor programs stay open (the donor-try
  path `donor_switch_after_reject` is untouched: a d1 reject blocks surrogate and
  surrogate_donor, never donor).
- Lift path (grill G4): free correspondence is NEVER gated — `deliver_to_doctor` carries the
  manager's words; the doctor supersedes from his own surface (a newer verdict, latest-wins,
  exactly like the donor mirror). No expiry, no manager-side override.
- Donor cross-verdict: `is_donor_rejected` already blocks donor programs after ANY
  `duty='donor_verdict'` rejection — including one pronounced off a partial/none panel (the
  F2-68 case-4 forward feeds d2 rejects too). Change = a drift-lock test asserting the gate
  refuses donor dispatch after a partial-evidence d2 reject, not new code.
- Donor age + pre-entry denials: shipped, untouched; covered by the same gate-matrix test.

### 4.6 Top-up send — carry-forward (change 6)
- Port: `LabDispatcher.create_send(..., carry_from_send_id: int | None = None)` (additive,
  default keeps every caller byte-identical).
- Caller (`_run_send_to_lab`): when `compute_primaries(card.events).started`, pass the newest
  send id in `accepted_send_ids` (the cycle's latest round that actually holds fills). The
  cycle logic stays potential-side where the events live; the lab side stays cycle-blind.
- Lab side (`SendService.create_send`): `carry_from_send_id is None` → `build_initial_snapshot`
  (today's path); else read that send's snapshot and build
  `merge_snapshot_for_program(prev_snapshot, program)` — surviving fills stay ticked (with
  their `form_date`, `lab_source`, files), new requirements join empty, dropped items vanish.
  The checklist card, completeness counter and `mark_collected` all follow with ZERO changes —
  they already render the snapshot. ANY lab: `lab_id` is free as today; carried fills keep the
  original `lab_source` per slot (shipped field).
- Freshness: accept-time freshness applies only to NEW files; carried fills are the doctor's
  credit judgment, their dates visible (grill G5). Re-doing a carried (stale) item is
  пересдача = Conveyor-4; its seam is a future `reset_slots(send_id, panel_items)` — named
  here, NOT built (YAGNI).
- `SENT_TO_LAB` payload (additive keys, database.md §20): `carry_from_send_id`, plus the
  change-7 routing stamp.

### 4.7 Top-up routing to the doctor (change 7)
- Stamp at dispatch: `_run_send_to_lab` writes `ordered_duty` into the SENT_TO_LAB payload —
  resolution order: (a) the send executes a verdict plan step (`plan_step` arg already resolves
  `verdict_event_id`) → that plan's doctor duty; (b) primaries started and the latest
  `PROGRAM_SWITCHED decided_by='doctor'` changed the program → `duty_for_transition(prev, new)`
  (pure function: added donor component → `donor_verdict`; added surrogate component →
  `surrogate_verdict`); (c) else absent.
- `DoctorDispatchService._dispatch_one_locked`: reads the send's SENT_TO_LAB payload; an
  `ordered_duty` overrides the program→duty mapping (`_already_sent` stays duty-scoped —
  unchanged). Package: `dispatch_case(duty=ordered_duty, supplement=_build_supplement(prior
  verdict))` — the F2-68 case-3 shape: the receiving doctor gets ALL of the cycle's submissions
  plus the prior conclusion verbatim, one reader for scout asks and decided transitions.
- The surrogate_donor auto-forward (`_FORWARD_PENDING_SQL` + `fire_forward`) is untouched — it
  serves the PRIMARIES round of a combined program; a transition top-up round closes with the
  ordering doctor's verdict and never re-triggers d1.

### 4.8 PRIMARY vocabulary in code (change 8)
- The owner's naming ruling («назовём их первичными — давай в коде так же») lands as: the fold
  module/state of 4.2 (`primaries.py`, `PrimariesState`, `compute_primaries`) and the additive
  SENT_TO_LAB payload keys of 4.6/4.7 (`carry_from_send_id`, `ordered_duty`). The cycle's first
  panel round is documented as the PRIMARIES round in specs/docstrings. No persisted value is
  renamed (`round_kind` "primary"/"secondary" on the doctor seam and `is_retake` keep their
  meaning and readers).

### 4.9 Brain rule deltas (change 9 — principles only, C33/C37 school)
- Producer brain: (a) vocabulary — «первичные» is the cycle's first panel; speak the manager's
  words, never system enums; (b) post-boundary program conduct — when the girl wants a
  different/added program after primaries started: never call `set_switch_program`, relay her
  wish to the responsible doctor (formal `ask_doctor` where the program is still askable, free
  `deliver_to_doctor` otherwise), tell the manager humanly whose decision it now is; (c) entry
  refusals — a `refused: …` tool answer is a fact to relay in the brain's own words by
  principle; never re-try the tool to push past a wall; (d) top-up dispatch — after the
  doctor's authorization the checklist arrives pre-ticked; name only what is left to collect.
- Doctor brain: when authorizing a transition, pronounce it as a decision (the shipped
  `program_switched_by_doctor` path) and NAME what to top up — the girl's filled panel is in
  his delivery, the target panel is the new program's checklist; his ordered items ride his
  verdict plan (shipped step machinery).
- Exact rule files named at Execute (producer + doctor operator rule dirs under `ai/surfaces/`);
  wording lands verbatim — authored in this Fable session's Design per agent-models.md.

### 4.10 Guards, tests, spec sync (change 10)
- Gate matrix (unit, `tests/apps/potential/`): set_switch_program {pre-boundary came ✓allowed /
  post-first-accept ✗refused / doctor-side path unaffected}; send_to_lab {program≠persisted
  post-boundary ✗ / matching ✓ / pre-boundary free}; entry guard {surrogate-rejected ✗ per
  surrogate-family program, donor-try ✓, lift-by-newer-verdict ✓, donor cross-verdict ✗,
  age + pre-entry regression rows}.
- Milestone: idempotency (two accepts → one row), self-heal (sink failure on first accept →
  second accept writes), mirror fire.
- One-boundary drift-lock: a source-grep test pinning that `_run_set_switch_program` (and, once
  lab-topic-dialog lands, its reschedule/cancel gates) read `compute_primaries` — no second
  accepted-counter (testing.md §27 source-grep style).
- Routing: duty resolution table for `ordered_duty` (plan-step / transition / absent) +
  `duty_for_transition` cases; carry-forward: merge keeps fills + collected fires on the union.
- Behavioural logging: every new refusal path logs through the existing
  `producer_tool_*_refused` choke point; milestone writes log `lab_sink_event_written` (both
  shipped patterns — no new logging surface).
- Spec sync (knowledge-sync gate): `docs/system/apps/potential/track-b.md` (program authority +
  gates), the lab send-lifecycle spec (carry-forward branch), producer/doctor brain docs —
  drafted with this design, finalized at Execute via harden-skill templates.

## 5. Grill results

| # | Risk (3-months-later failure) | Verdict |
|---|---|---|
| G1 | First-accept milestone lost to a transient sink failure → forbidden window stays open | Mitigated 4.1: fired on EVERY accept, idempotent — next accept self-heals; ERROR-paged |
| G2 | Switch press races a concurrent first accept → program column ≠ panel cut | Accepted (seconds window, same class as the old came race) + made loud: ERROR page on the divergent rebuild refusal (4.4) |
| G3 | Contact-lifetime accepted analyses lock a RE-ENTERED girl's program forever | Mitigated 4.2: fold resets on `ADDED_TO_PIPELINE`; standing doctor blocks deliberately survive |
| G4 | Standing surrogate block unliftable (dispatch AND ask both walled → dead end) | Mitigated 4.5: free correspondence never gated; doctor supersedes latest-wins from his surface |
| G5 | Carried fills go stale and quietly count as fresh credit | Accepted by owner design — the doctor IS the credit judge; dates visible; redo = К-4 `reset_slots` seam (4.6) |
| G6 | Collected top-up dispatches to the doctor who already ruled (program→duty mapping) | Mitigated 4.7: `ordered_duty` stamp overrides mapping |
| G7 | lab-topic-dialog builds its own accepted-counter → two boundary definitions drift | Mitigated 4.2/4.9: one named fold symbol + source-grep drift-lock; hand-off names it for the sibling phase |
| G8 | Girl abandons mid-panel post-boundary — no manager escape | DEFERRED by owner this session («это потом не сейчас») → lab-topic-dialog phase question; recorded in hand-off |
| G9 | Legacy manual rounds (no lab send) never flip the boundary | Accepted: those rounds are close_send-only already; documented 4.2 |
| G10 | LAB rounds in flight at build time have accepts but no milestone | Accepted: next accept writes it; prod is pre-deploy (big-bang) — no backfill |
| Inversion | Two definitions in code · trusting `decided_by` · once-only milestone · gated doctor surface | All four explicitly designed against (D1/D3, 4.1, 4.5) |
| Prereq feasibility | No owner-side or external setup required | ✓ nothing to provision |

## 6. Self-review

Author self-review passed (this session, main context): checked duplication (one boundary
symbol, one supplement builder, one merge constructor), contradiction sweep (came-gate wording
removed everywhere it is cited — 4.3/4.4 both state the replacement; decision-reversal grep at
Execute for `switch_after_came`), scope (single phase, 10 changes, two thin arms over one
spine), edge cases (G1–G10), unproven assumptions (none load-bearing left: port signatures,
doctor-side switch path, merge semantics, forward SQL all read in source this session).
Ambiguity fix applied: «round vs cycle» scoping stated explicitly in 4.2 (program authority =
cycle fact; block E reschedule = per-send fact from `accepted_send_ids`).

## 7. Out of scope

- Reschedule/cancel gates themselves (block E) — lab-topic-dialog phase; it consumes
  `compute_primaries`, never builds a twin.
- The stuck-round escape (girl vanishes mid-panel post-boundary) — owner-deferred; belongs to
  the lab-topic-dialog design.
- Пересдача of individual items + external consultant (Conveyor-4) — only the carry-forward
  bricks and the named `reset_slots` seam are laid here.
- Card renders of primaries state (no new manager-facing lines were asked for).
- Money flows (Conveyor-3), identity-layer, any deploy.

## 8. Plan-stage completions (2026-08-01, owner-reviewed)

The Plan session read the CALLERS of every change, not only the changed modules, and found
five places where a §4 change would have shipped incomplete. None of them re-opens a DECISION
(D1-D4 stand); each completes a named change. Recorded here so this doc never disagrees with
how the phase is actually built — the full reasoning + evidence lives in the plan's Clarify
log, the code in its tasks.

| # | What §4 alone would have shipped | Completion | Where |
|---|---|---|---|
| 1 | §4.4 widens `rebuild_send_program` to ARRIVED — but its ONLY caller, `mirror._rebuild_program`, selects `s.status = 'announced'`, so the widened belt is unreachable: DEAD CODE | the mirror query covers `('announced', 'arrived')`, source-grep locked | plan T6 · C1 |
| 2 | §4.4 promises "a filled panel can never be re-cut mid-collection" — a read-then-write check cannot promise that | the fills-check and the re-cut run inside ONE `apply_to_snapshot` (the shipped locked read-modify-write); the program column moves only on success | plan T6 · C2 |
| 3 | §4.7 attaches the prior verdict via `_build_supplement`, whose header is the hardcoded «Заключение 1-го врача» — a top-up ORDERED by the donor doctor would reach the 1st doctor carrying the 2nd's words under the 1st's signature | the header is derived from the verdict payload's own `duty`, so the attachment is correct in BOTH directions (owner 2026-08-01: «в две стороны всё верно») | plan T11 · C4 |
| 4 | §4.7's top-up inherits `is_retake=True` → `round_kind="secondary"`, which SUPPRESSES the questionnaire album (`delivery.py:326`) for a doctor who has never seen her. The owner's rule: the doctor always gets the full set, and the questionnaire is always in the panel | `round_kind` is duty-aware — "secondary" only when `is_retake` AND a prior `SENT_TO_DOCTOR` for that duty exists; the `_forward_locked` precedent (`round_kind="primary"` for a first-time receiver) | plan T11 · C6 |
| 5 | `reschedule_send` rebuilds its payload from program / lab / passport / `is_retake` / `supersedes_send_id` only — so a moved visit LOSES both the §4.7 `ordered_duty` stamp (the round returns to the plain program mapping → grill G6 reopens) and, pre-existing, the `verdict_event_id`/`plan_step` mark (the doctor's step reads "not started" forever) | all three keys are carried VERBATIM across the re-dispatch; the ordering doctor and his plan step survive a date change (owner 2026-08-01: «это чиним обязательно») | plan T10 · C10 |

Unchanged by these completions: `reschedule_send`'s GATES stay block E's deliverable (§7) —
the owner restated the rule this session («перенос и смена программы возможны, только пока не
принят ни один анализ»), and block E reads the very `compute_primaries` this phase builds. No
carry-forward of fills into a rescheduled send is built: before the boundary there is nothing
to carry, after it the action is closed.
