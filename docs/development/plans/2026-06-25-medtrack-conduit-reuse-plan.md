# Medtrack conduit — reuse & consistency plan (the build spine)

> **For agentic workers:** this is the cross-cutting ARCHITECTURE SPINE the owner asked for after the
> design phase ("study the current code → write what to build, extracting MAXIMALLY into `libs/`"). It is
> NOT a single TDD step-plan — the conduit is many phases (lab · doctor · treatment · manager wiring ·
> «Другое»). Each phase still runs its OWN Design→Plan→Execute→Post-work cycle and writes its own
> `docs/plans/YYYY-MM-DD-<phase>.md` with TDD steps + a skill audit trail. THIS file is the shared
> reference every phase-plan cites for: what is shared vs per-surface, the one MCP registry, the
> popup/toast policy, the auto-transition graph, and the MCP-vs-code split.

**Goal:** Build the medical conduit (lab + 1st/2nd doctor + treatment + manager wiring) on ONE reused
engine + ONE MCP registry, extracting every cross-surface concern into `libs/`, so adding a partner group
or surface is config + a brain file, not new machinery.

**Source of truth read for this plan (main context, no subagents):** the 8 brain files
(`docs/lab/system/normalizer/{lab-operator,doctor-operator}.md`,
`docs/libs/vision/document-reader.md`, `docs/libs/normalizer/{messaging,purchase-control}.md`,
`docs/potential/system/normalizer/{treatment,analyses,program-panels}.md`), the design doc
`docs/plans/2026-06-18-lab-system-unified-design.md` §3.11–3.16 · §4.7a · §13.1–13.2 · §13.7b · §13.8a,
the handoff `docs/plans/2026-06-24-medtrack-onboarding.md`, and the live code (engine, MCP, fold,
advisor_context, providers, setup scripts, tab row — paths cited inline below).

---

## 0b. Owner decisions (2026-06-25) — refine §2/§3/§4/§5 below

Locked with the owner while auditing the design (mirror of design `§0a`). Where the tables below conflict,
these win:

- **`send_to_doctor` = MCP tool** (the lab never sees it — external partner). Inside: deterministic code —
  which doctor (surrogate→1st · donor→2nd · both→1st-then-2nd) + gather all analyses + Uzbek→RU translation
  + create the doctor card. **WHO triggers it** depends on whether an external piece is needed (next bullet).
- **«Collected» is an AI judgment (MCP), not a bare counter.** Code shows the live N/M; the final 🟢
  «collected» is the LAB operator's approval (it verifies the set is genuinely complete/correct, recorded
  in the audit).
- **Send trigger:** (a) **all collected at our lab, nothing external (pure surrogate)** → **AUTO send**
  (code, triggered by the lab's approved «collected»; manager not bothered; an AI sub-call only translates
  Uzbek forms). (b) **an external piece is needed** (donor fluorography / manager-added extra analyses /
  other doctors' conclusions) → the **manager CONFIRMS** in the normalizer (he is in the loop adding it;
  donor → AI asks for the fluorography → confirm summary → send). **Auto path MUST have a failure net**
  (queue + retry + error-topic, reuse the lab-intake pattern) — else a girl sits at «collected» if
  Claude/Telegram is down.
- **History = ask the normalizer conversationally** (it holds the full HISTORY of the cycle). Potential
  sub-card = `[✍️ Написать] [◀ Назад]` only, both blue. **Open edge:** the `💬` unseen-message badge reset
  re-anchors to opening the section / the normalizer surfacing the message (nail at badge design).
- **Doctor verdict on the MANAGER card = free TEXT in the ▸** (approval / treatment / re-take / external
  doctors — anything, all at once), NOT a typed circle. The outcome type (approve / cure-first / reject /
  awaiting-more) is known under the hood → the DIF/flight gate + the global-stop-on-reject show via BUTTON
  STATE (red), not a circle. 🔵 BLUE = «at the doctor, awaiting» (stage). 🟣 PURPLE + the 🟢/🤒/🔴 verdict
  labels are dropped from the manager card. (The doctor-GROUP passport caption keeps a short verdict word —
  separate partner surface.)
- **Arrival = explicit lab buttons** `✅ Пришла` / `❌ Не пришла` (not auto). A result form before arrival →
  the lab operator replies "mark her arrived first"; a non-result file → "for the manager?".
- **УЗИ slotted by specific type** (5 distinct ultrasound slots), never a generic "ultrasound".
- **ONE uniform topic-deletion rule across ALL partner groups** (lab + doctor + future), in ONE `libs/`
  topic engine: a personal topic is deleted **24h after last activity**, but NOT while the round is open
  (lab still collecting / doctor verdict pending) and NOT while a manager question is unanswered; rebuilt
  1:1 from the DB by `file_id` on demand. Lab topic = per-send; doctor topic = per-girl (one per cycle,
  full history, newest round pinned, manager-name only on Q&A messages, not on analysis files). Goal: no
  topic build-up.
- **A new round = a fresh board card posted as a REPLY to the girl's previous card** (both boards
  `🧪 Анализы` and `🥼 Заключения`) → a visible per-girl round chain (chronology) on the board; `📂 Топик`
  opens the same girl/send topic.
- **BUILD-PHASE task (audit #4):** every new conduit state (🔵/🔴 on the 🧪 line, the 🥼 doctor stage, etc.)
  is added to the ONE `action_icon.py` registry, so the list AND the card render it identically
  (drift-locked against hardcoded icons). This is HOW «список == карточка» holds for new states.
- **BUILD-PHASE task (audit #5):** each conduit feature needs a MANAGER spec `docs/<project>/<feature>.md`
  (→ a QA skill via `setup_qa_assistant.sh`) + `SKILL_PROJECTS += lab/doctor` + events-catalog +
  logging-events — written as the FINAL task of its phase, so the QA assistant can explain the conduit to
  managers (the brains are OPERATOR/system specs, not the QA manager skills).

## 0c. Architecture notes & improvements (2026-06-25)

Cross-checked against established patterns (CQRS read-model, ports & adapters, multi-agent shared-core).
Concrete extraction principles for the build — keep these, they prevent duplication and drift:

1. **The fold is the ONE read-model (CQRS read side).** `fold_card_states` is a single projection of the
   `candidate_events` stream, computed **synchronously on read** — list, card, filter-counts, obzvon-gate
   and report ALL call it. This is the textbook "one event stream → one projection → many views" pattern,
   and STRONGER than typical CQRS: there is no separate read store, so there is **no staleness** — list
   and card recompute from the same events every render → they can never diverge. **Rule:** a new conduit
   event extends the `compute_*` functions ONLY; never add a parallel read path.
2. **A surface is DATA, defined once.** ONE `Surface` enum + `SurfaceConfig` registry is the single source
   that drives the engine (cwd/brain/tools/pool/memory), the MCP gate (which tools this surface sees), and
   the per-surface setup-script (brain bundle). Adding a partner group = one registry row + one brain file.
3. **`read_file` = the one shared vision adapter** (ports & adapters): every surface (manager passport /
   lab forms / doctor documents / receipts) calls the SAME tool → one document-reader brain, never a
   per-surface copy.
4. **Auto send-to-doctor failure net = REUSE the existing lab-intake queue/retry** (the
   `⏳ ждёт распознавания` + APScheduler auto-retry + throttled error-topic from §3.10) — do NOT build a new
   mechanism; the auto-send is the same "fire, queue on failure, retry, surface to error-topic" shape.
5. **`libs/lab_link` ports are the ONLY cross-project seam** (monorepo boundary, drift-locked): potential
   and lab/doctor never import each other; coupling is the `LabDispatcher` / `CandidateLabSink` Protocols
   (an analogous doctor-link port pair covers the doctor side).
6. **`lab/` and `doctor/` are SEPARATE projects** (distinct entities — each holds its OWN specifics; the
   owner can add lab-only or doctor-only logic to its project). `potential/` = the manager side. The COMMON
   machinery (topic engine, `TopicGroupGuard`, `read_file`, composer, surface registry, passport/caption
   renderer) lives in `libs/` and is reused by BOTH — so a partner group = a thin project (its own
   specifics) + a brain + a registry row, NEVER a copy of the other. No cross-project imports; all coupling
   via `libs/` ports.

## 0d. Per-phase acceptance test — MANDATORY (after post-work, fresh session)

A phase is NOT done at `/commit`. After post-work, in a CLEAN session, run an end-to-end acceptance test —
and the phase handoff MUST include this step:

1. **AI-driven run (the assistant).** Drive the phase's feature end-to-end over EVERY variant it implements,
   from TWO input sources: **(a) REAL** documents the owner provides (analyses forms, doctors' answers);
   **(b) SYNTHETIC** — the assistant creates/downloads sample receipts, finds sample analysis forms online,
   and crafts edge cases. For EACH run, SHOW: the model's conversation as the manager would see it + the
   resulting card (▸ text / line / buttons) + the events written + what reached the partner topic — so the
   owner sees exactly how it behaved vs the design.
2. **Fix-forward.** Any variant that deviates from the design → amend the design + fix the brain(s), re-run
   until correct.
3. **Manual run (the owner).** The owner repeats the same by hand on the live bot.
4. **Done only when BOTH pass.** The next phase builds on top and the chain is RE-tested cumulatively (e.g.
   «чек прислал / не прислал» must still work after the doctor phase lands).

Variants to cover (examples, per phase): came / no-show · collected / incomplete · surrogate / donor /
surrogate+donor · approve / cure-first / reject / awaiting-more · fluorography missing → present · re-take
loop · external conclusion · receipt sent / not sent / fake / overpay · Claude-down → queue+retry · foreign
name / stale / blurry / duplicate form.

**MED0 is libs/infra (no manager-facing behaviour)** → its acceptance test is TECHNICAL (topic
create/delete/rebuild-by-`file_id`, `read_file` returns facts, the guard blocks managers, the role
migration binds correctly), NOT document-driven. The document-driven variant testing starts at **LAB2**
(vision intake) and runs through every later phase.

## 0. What already exists (code study result — the reuse baseline)

The codebase is ~80% of the conduit's machinery already. Confirmed against code 2026-06-25:

| Building block | Where | State | Conduit use |
|---|---|---|---|
| Process-per-question Claude engine | `libs/services/claude_process_manager.py::ClaudeProcessManager` | Generic; config = `cwd` (brain bundle) + `tools` + `model` + `session_store` + MCP via `tool_context` | REUSE as-is + ONE pool change (§1) |
| Streaming runner + waiting anim + fire-and-forget | `libs/services/claude_runner.py` (`run_once`, `fire_and_forget_stream`, `leave_claude_surface`, `cancel_pending`) | Mature | REUSE as-is for every surface |
| MCP registry (role-gated) | `libs/mcp/registry.py` + `server.py` | `AssistantTool{name,description,input_schema,roles,run}` · `ToolContext{telegram_id,role,bot,container,signals}` · double-locked role gate · crash-guard choke point | EXTEND with a surface axis (§2) |
| Only live tool today | `potential/mcp_tools.py` (`report_potential`, `potential_counts`) | Self-registers at import; resolves services from `ctx.container` (APP, parent) | TEMPLATE for the 9 conduit tools (§2) |
| Event store + fold | `potential/services/track_state/fold.py::fold_card_states` + `compute_{analyses,doctor_1st,doctor_2nd,treatment,track_d,…}` | Per-stage boxes already model analyses / doctor-1 / doctor-2 / treatment / DIF+flight | EXTEND with conduit events (§4) |
| Effective-program downgrade | `track_state/effective_program.py` | 2nd-doctor reject already downgrades donor→surrogate via `ANALYSIS_DONOR_RESULT=="rejected"` | REUSE — matches doctor-operator reject consequence |
| Advisor context (HISTORY+STATE prompt) | `potential/services/advisor_context.py::AdvisorContextBuilder` | Per-event renderer registry; current-cycle bounded | EXTEND with role-scoped slices (§6) |
| Normalizer flow engine | `potential/flows/text_input_cli.py` (`start_cli_normalization`, `handle_confirm_callback`) + `libs/flows/text_input_llm.py` | ACTION-keyed; confirm→translate→save; session memory via Redis transcript+resume | REUSE for manager surfaces; partner surfaces reuse the SAME engine, different brain |
| Tab row | `libs/templates/main_keyboard.py::build_tab_row` | 1 row `[📞][💎][❓]`, coloured (success/primary/danger) | EXTEND to 3 rows + `💬N` badge (§3, §4.7a) |
| Roles | `libs/models/enums.py::ManagerRole` (owner/manager/trainee/accountant) | — | ADD `laboratory`; lab↔manager scoping migration |
| Forum-topic infra | NONE in prod (`message_thread_id` only READ) | New build | `libs/services/topic_service.py` + `libs/middleware/feature/topic_group_guard.py` (§3.12 design) |
| Setup script (brain bundle builder) | `scripts/setup_potential_normalizer.sh` | Copies specs → `potential-normalizer/{CLAUDE.md,.claude/rules/*}` + deny-all `settings.json`; idempotent, rebuilt each deploy | TEMPLATE for per-surface bundles (§1.3) |

**There is no `lab/` project yet.** It is a planned new top-level package (design §3.11).

---

## 1. Engine reuse map — `libs/` vs per-surface

### 1.1 Confirmed reusable AS-IS (zero or near-zero change)
- The engine (`ClaudeProcessManager`), the runner (`claude_runner`), the MCP server assembly
  (`build_assistant_server`), the banner/error classifier (`libs/templates/claude_banners.py`),
  `messaging.md` / `document-reader.md` / `purchase-control.md` shared brains, the fold + per-stage
  compute, `effective_program`, the colored-button + schedule-delete helpers, APScheduler sweep.

### 1.2 The ONE engine change — per-pool concurrency (CRITICAL)
`claude_process_manager.py` line 44–45 has a **module-global** `_QUERY_SEMAPHORE = asyncio.Semaphore(2)`
shared by EVERY `ClaudeProcessManager` instance. The design (handoff "separate lab Claude pool (=2)";
§3.10) requires the lab/doctor surfaces — which fire **bulk parallel `read-file` sessions** — to NOT
starve the manager-facing normalizer. **Fix:** lift the semaphore out of module scope into a small
injected value object:
```python
# libs/services/claude_pool.py
@dataclass(frozen=True, slots=True)
class ClaudePool:
    name: str
    _sem: asyncio.Semaphore           # one per pool, constructed in the provider
```
`ClaudeProcessManager.__init__` takes a `pool: ClaudePool` (default = the shared "default" pool to keep
QA/normalizer behaviour identical). `send()` does `async with self._pool._sem:`. Two pools provisioned in
DI: **`default` (=2)** for manager normalizer + treatment + QA; **`lab` (=2)** for lab-operator +
doctor-operator + every `read-file` spawn. This is the only structural edit to the engine; everything else
is config. (Skill: async-python-patterns — a bounded semaphore is the right primitive; keeping it a
per-instance dependency, not a global, is the testability + isolation win.)

### 1.3 Surface = DATA, not a subclass (the Strategy/Factory cleanup)
Today two EMPTY subclasses (`NormalizerProcessManager`, `TreatmentNormalizerProcessManager`) exist only as
distinct Dishka keys (and so `NormalizerKillMiddleware` can enumerate both). The conduit adds
lab-operator, doctor-operator, analyses-manager, document-reader, treatment surfaces. Rather than N empty
subclasses, model a surface as a frozen-dataclass registry entry (python-design-patterns: config-driven
Strategy, "surface = data"):
```python
# libs/services/normalizer_surface.py
class Surface(StrEnum):
    MANAGER_ANALYSES = "manager_analyses"
    TREATMENT        = "treatment"
    LAB_OPERATOR     = "lab_operator"
    DOCTOR_OPERATOR  = "doctor_operator"   # 1st & 2nd — SAME brain, role passed in STATE
    DOCUMENT_READER  = "document_reader"   # the read-file spawn target
    QA               = "qa"

@dataclass(frozen=True, slots=True)
class SurfaceConfig:
    surface: Surface
    bundle_dir: str          # cwd = the brain bundle this setup-script built
    output_language: str | None   # "uz" lab · "ru" doctor · None = OUTPUT-LANGUAGE per UI lang
    tools: str               # SDK built-in preset: "" none · "default" all · "WebSearch" etc.
    pool: ClaudePool         # default vs lab
    memory: bool             # session_store on? (read-file = memory-less one-shot)
```
A single provider builds one `ClaudeProcessManager` per `SurfaceConfig`. Keep the distinct DI keys ONLY
where a middleware must enumerate them (kill middleware) — but drive them from this registry so adding a
surface is one row + one setup-script call, not a new subclass + provider. **Per-surface brain bundle**:
one `setup_<surface>.sh` (clone of `setup_potential_normalizer.sh`) copies the 3 shared brains
(`messaging` · `document-reader` · `purchase-control`) + that surface's operator brain into its
`bundle_dir`, and writes a `settings.json` that ALLOWS the built-in tools the surface needs (lab/doctor:
`WebSearch` for price/marker checks; read-file is an MCP tool, not a built-in — see §2). The
`tools=""` deny-all stays for surfaces that need no built-ins.

### 1.4 read-file = a SHARED MCP tool that spawns the document-reader surface
"Reading files = a fresh isolated session per file" (handoff; §3.16). Implement as ONE MCP tool `read_file`
whose `run()` resolves a `DocumentReaderService` (APP scope) that, per file, calls
`ClaudeProcessManager.send(remember=False)` on the `DOCUMENT_READER` surface (its bundle =
`document-reader.md`, built-in vision on, lab pool), parses the structured text (defensive JSON), returns
facts. Memory-less, parallel from the lab pool, history-free. Reused by EVERY surface (lab бланки, manager
passport/receipts, doctor documents). This is the shared vision service — built once.

---

## 2. The ONE MCP registry — role + surface gated (deliverable #2)

ONE registry (`libs/mcp/registry.py`), ONE assembler (`build_assistant_server`), the existing double-lock
+ crash-guard kept. Extend the gate from a single human-role axis to **two axes**, because conduit tools
are gated by WHICH BRAIN is running (surface), not by the human's role:
- Add `surfaces: frozenset[Surface] = frozenset()` to `AssistantTool` (empty = not surface-gated).
- Keep `roles: frozenset[ManagerRole]` (the QA assistant path stays role-gated).
- Add `surface: Surface | None = None` to `ToolContext`.
- `build_assistant_server`: a tool is visible iff `(ctx.surface in tool.surfaces)` OR
  `(ctx.surface is None and ctx.role in tool.roles)`. Double-lock at call time on the SAME predicate.
This keeps `report_potential`/`potential_counts` (role-gated, surface=None) working unchanged and adds the
conduit tools (surface-gated). One registry, gated per surface — exactly the deliverable.

**The 9 conduit tools** (each its own file, self-registering at import like `potential/mcp_tools.py`; tools
resolve services from `ctx.container` = the APP parent container, never the closed REQUEST sub-container —
the MCP1 lesson):

| Tool | Visible to surface(s) | Writes / does | Judgment? |
|---|---|---|---|
| `read_file` | ALL conduit surfaces | spawn document-reader per file → facts (§1.4) | reads only |
| `deliver_to_topic` | lab · doctor · manager_analyses | post a cleaned message/answer into a topic (per `messaging.md`) | composing |
| `record_analysis` | lab_operator ONLY | slot a recognized form → snapshot + `analysis_submitted`-class event + deviations | slotting/matching |
| `record_response` | doctor_operator ONLY | the verdict: OUTCOME (proceed/cure-first/awaiting-more/reject) + buckets → `analysis_result` / `analysis_donor_result` | the verdict |
| `set_program_gate` | doctor_operator ONLY | verdict gate: cure-first → block DIF+flight; proceed → clear (§13.8a source 2) | none beyond outcome map |
| `send_to_lab` | manager_analyses ONLY | create lab board card + the send | completeness check |
| `send_to_doctor` | manager_analyses ONLY | forward COMPLETE analyses (+passport; donor +fluorography) to the program's doctor; which doctor = §13.1 chain | completeness + which-doctor |
| `set_switch_program` | manager_analyses ONLY | set/switch program; holds DONOR INVARIANT; donor-including → program DIF block (source 1) | none beyond invariant |
| `link_by_passport` | manager_analyses ONLY | after vision: anchor on DOB(+number); full match auto-links, partial → ask | identity match |

**Boundary discipline:** `libs/mcp` imports ONLY aiogram/dishka/libs.models (drift-locked). The conduit
tool FILES live with their owning project (lab tools in `lab/`, manager tools in `potential/`); they import
`libs.mcp.register_tool`. Shared tools (`read_file`, `deliver_to_topic`) live in `libs/` since 2+ projects
use them (monorepo rule: used by ≥2 projects → `libs/`).

---

## 3. Popup / toast policy — consistent across every surface (deliverable #3)

Single rule set, applied identically on manager card, lab group, doctor groups. Derived from the brains +
design §4.7a / §13.8a; "the refreshed card IS the confirmation" is the spine.

| Situation | Manager-visible reply | Why |
|---|---|---|
| Normalizer produced a note/verdict draft | confirm screen `[✅ confirm][✏️ edit][◀ cancel]` (`messaging.md`) | the human verifies before it leaves / commits |
| Recognized analysis form arrives (lab) | NO confirm — auto-slot + ONE per-file reply line (`🟢 принял: …`) | only thing that commits w/o confirm (§3.16); per-file reply IS feedback |
| Reschedule / cancel / done / verdict recorded | NO popup — the re-rendered card/passport caption is the confirmation | matches existing potential behaviour; avoids noise |
| Message sent to a partner (send-to-doctor / send-to-lab / deliver) | transient toast "отправлено врачу / в лабораторию" | the only "it left" signal (no card line change yet) |
| Tap on a BLOCKED ДИФ / flight button | disappearing toast with the MATCHING reason — TWO distinct reasons: «Донорская программа — ДИФ пока недоступен» (program block, source 1) vs «Сначала лечение — ДИФ и вылет недоступны» (cure-first, source 2) | hard gate is code; toast explains which block |
| Tap on already-active tab | `tab_already_active_popup()` (existing) | unchanged |
| Stale flow button (FSM expired) | session-expired notice (existing `_send_session_expired_notice`) | no dead screen (logging.md §5) |
| Claude error (any category) | banner via `classified.banner_or(<surface fallback>)` + error topic | existing choke point; never silent |
| Junk text in a bot-only topic | delete + self-deleting bilingual hint (`TopicGroupGuard`) | group-surface analogue of content filter |

No-pings invariant holds everywhere: the `💬N` badge is PULL-only (visible when the manager opens the bot),
never pushed (§4.7a). Colour names ALWAYS written in words (owner is red-green colourblind — §13.9).

---

## 4. Auto-transition graph — all CODE (deliverable #4)

Every status line + every transition below is the deterministic `candidate_events` fold (code); the AI
only WRITES the judgment event via MCP (§5). "Trigger" = the event that lands; "Code consequence" = what
the fold/post-write hook does with no AI; "AI" = which MCP call (if any) produced the trigger or is
invoked as a consequence.

| Trigger (event) | Code consequence (fold / hook) | AI involvement |
|---|---|---|
| Program chosen / switched (donor-including) | program DIF block ON (source 1); switch→surrogate clears it | `set_switch_program` MCP (manager) wrote it; block is a CODE consequence |
| Girl dispatched to lab | 🧪 stage active; lab board card + topic created | `send_to_lab` MCP (manager) |
| First accepted form (lab) | "came" → 🔵 awaiting result; per-file reply | `record_analysis` MCP (lab) — "came" is implicit in first slot, no separate step |
| All panel slots filled | 🟢 collected; analyses stage closes | CODE (snapshot completeness) — no AI |
| Collected (or fluorography added) = set complete | invoke the manager analyses normalizer → `send_to_doctor` | completeness check = CODE triggers it; combine + which-doctor = AI judgment |
| Sent to doctor | 🔵 (BLUE) 🥼 «ждём заключение» (§13.2) | `send_to_doctor` MCP (manager) |
| No-show (lab reports) | ❌ close the send (date from text/close day) | `record_analysis`/no-show path (lab) confirm |
| Verdict = proceed | 🟢 (GREEN) 🥼; gate CLEAR — surrogate: DIF+flight; donor: flight only (program DIF stays); surrogate+donor → sequence to 2nd doctor | `record_response` + `set_program_gate` (doctor); 2nd-doctor send = AI (manager) |
| Verdict = cure-first | 🟣 (PURPLE) 🥼; gate BLOCK DIF+flight; treatment 🤒 pre-fills (manager activates) | `record_response`+`set_program_gate` (doctor) |
| Verdict = awaiting-more | distinct «ждём/запросил досдать» state (NOT a verdict colour); gate UNTOUCHED; analyses bucket re-opens | `record_response` (doctor); analyses re-open = CODE routes |
| Verdict = reject (1st doctor) | 🔴 (RED) 🥼; GLOBAL STOP (`contact_rejected`); 🔄 Передать turns red | `record_response` (doctor) |
| Verdict = reject (2nd doctor) | effective program → surrogate (surrogate+donor); pure donor → NO auto (manager asks 1st doctor) | `record_response`=`analysis_donor_result` rejected; downgrade = CODE (`effective_program`, already built) |
| Treatment activated | 🟡 (YELLOW) 🤒 (end date on line) | manager `✍️` timing (no calendar) |
| Treatment done | re-take analyses → results back to doctor (after-treatment loop) | CODE routes the re-take to analyses surface; new verdict = AI |
| Partner Q&A message read | clear that section's `💬` bubble; all read → drop from tab `N` | CODE (Redis seen-set; reset on READ §4.7a) |

**New events to add** (`EventType` in `potential/models/enums.py` — values are persistent, migration
required): the lab events live in the new `lab/` namespace's own store BUT the manager-card-driving events
join `candidate_events`. Concretely add (names TBD at phase Design, verbatim from writers): a "came/arrived",
"analyses_collected", "sent_to_doctor", "awaiting_more", "program_gate_set", plus money/no-show flags. Several
already exist (`analysis_submitted`, `analysis_result`, `analysis_donor_result`, `contact_rejected`, `dif_*`,
`NO_SHOW` reason). Each new event needs: a `compute_*` fold update, an `advisor_context` renderer, and the
drift-locked logging-events registry entry.

---

## 5. MCP-vs-code split — the principle (deliverable #5)

> **AI writes EVENTS via MCP where judgment is needed; code owns the fold, the gates, and the auto-transitions.**

- **AI (MCP event):** the verdict outcome + buckets (`record_response`), slotting a form
  (`record_analysis`), the identity match (`link_by_passport`), the send + which-doctor
  (`send_to_doctor` / `send_to_lab`), the program set/switch (`set_switch_program`), composing/translating a
  partner message (`deliver_to_topic`), reading a document (`read_file`). These need reading, matching,
  medical phrasing, or completeness judgment.
- **CODE (deterministic):** the status lines (пришла / ждём / собрано / не пришла), the DIF+flight HARD
  GATE (never the AI — §13.8a: "a hard gate is never left to the AI"; the AI only flips block/clear *as a
  declared verdict consequence* via `set_program_gate`, and the gate itself is enforced in code), the
  completeness checks that TRIGGER the AI, every auto-transition in §4, role/surface gating, topic
  lifecycle, the badge seen-set, money reconcile arithmetic (purchase-control reasons over read facts).
- **The seam:** the AI's MCP write lands as a `candidate_events` row; the fold projects it to statuses + the
  card; a post-write hook fires the next code consequence (e.g. collected → invoke the send-to-doctor
  normalizer). No status line, gate, or transition is the AI's to assert directly.

---

## 6. History role-scoping (one source, role-sliced slices)

`AdvisorContextBuilder` (`advisor_context.py`) today returns the FULL HISTORY+STATE. The conduit needs
ROLE-SCOPED slices off the SAME source (`candidate_events`, current cycle — §3.16 #7):
- **manager** — everything (today's behaviour).
- **doctor** — medical history only: analyses values/deviations, prior verdicts/rounds, treatment, results
  returned, HIS Q&A (open/answered). NOT the manager's internal reasons/money.
- **lab** — ONLY its own part: its uploads + its Q&A. NEVER onward routing or any doctor decision (the lab
  is an EXTERNAL partner). Plus the girl's panel + passport name + today's date in STATE (so name-match +
  freshness run).
- **read-file** — NO history (one file, clean session).

Implement as a `scope` param + per-scope event-type allow-list reusing the existing `_EVENT_RENDERERS`
registry; the lab/doctor STATE blocks render only their permitted stages. HISTORY must also mark each Q&A
question open/answered (plumbing requirement §3.16 #2) and carry the asker's name in the general topic.

---

## 7. Build sequencing (how this spine feeds the backlog phases)

This spine is built FIRST as a `libs/` foundation, then each conduit phase rides it. Recommended order
(each its own Design→Plan→Execute→Post-work cycle; backlog rows in `.claude/rules/development-plan.md`):
1. **Foundation (new phase):** §1.2 per-pool concurrency + §1.3 surface registry + §1.4 read-file tool +
   §2 registry surface-axis + §6 history scoping + `libs/services/topic_service.py` +
   `TopicGroupGuard` + `ManagerRole.LABORATORY` migration. Pure `libs/`/infra; no behaviour ships.
2. **LAB1** (board) → **LAB2** (intake + lab-operator + read-file live) → **LAB3** (manager wiring 🧪).
3. **Doctor conduit (LAB4):** doctor groups + doctor-operator (1st/2nd) + `record_response` +
   `set_program_gate` + auto-transition §4 + badge §4.7a (3-row + `💬N`).
4. **Treatment + purchase-control:** wire `treatment.md` + `purchase-control.md` to the doctor's treatment
   bucket; ship WITH the conduit (NOT a stray deploy — see §8).
5. **«Другое» (LAB5):** re-take / outside consult — design still in progress (§13.10).

---

## 8. Reconcile-at-build + gotchas (do NOT skip)

- **DO NOT deploy `master`→`main` until the conduit is built.** `treatment.md` + the money trims in
  `analyses.md` are LIVE brain files already changed for the conduit; the running bot's wiring does not yet
  support that behaviour (handoff; §3.16 #8). They ship WITH the conduit.
- **Reconcile at Execute (not now):** `docs/potential/system/normalizer/actions.md` +
  `pipeline-knowledge.md` §6–7 describe the manager ENTERING the doctor verdict / reschedule / second-doctor
  reject. In the conduit the manager enters nothing — the doctor GROUP produces the verdict; partner-group
  events set the statuses. Trim/rewrite those rows in the phase that ships the doctor conduit.
- **Brains stay English-only (0 Cyrillic), drift-lockable.** The model matches RU/UZ at runtime;
  lab→uz, doctor→ru via `OUTPUT-LANGUAGE` / surface config. The RU/UZ strings live ONLY in the per-feature
  manager-spec "All strings" tables (CLAUDE.md ENGLISH-SKILLS rule), Uzbek VERBATIM from the rendering code.
- **DI container scope:** conduit tools resolve services from `ctx.container` = the APP parent
  (`dishka_container.parent_container or dishka_container`), NEVER the per-update REQUEST sub-container
  (closed before the fire-and-forget tool runs — the MCP1 bug).
- **Forum-topic creation is NEW in prod** (only read today). One-time manual group bootstrap (human creates
  private supergroup, enables Topics, promotes bot admin with `can_manage_topics`); NO MTProto anywhere.
- **Mock-server parity:** add `deleteForumTopic` + `hideGeneralForumTopic` (the rest of the forum methods
  exist) in the SAME phase that calls them (testing.md mock-parity rule).
- **Claude budget:** every surface burns the SEPARATE $200/mo Agent-SDK pool; the lab's bulk read-file
  spawns are the biggest new draw — check the Usage "Agent SDK" line after the LAB2 deploy.

---

## 9. Skill audit (this spine) + per-phase note

Read in main context for this architecture spine: **python-layered-architecture** (libs vs per-surface
placement, Protocol boundaries, monorepo direction — the core of §1/§2/§6); **python-design-patterns**
(surface-as-config Strategy, dict-of-tools registry, read-file Adapter, no God class — §1.3/§2).
Consulted from project rules already in context: **async-python-patterns** (the per-pool semaphore §1.2 —
bounded, per-instance, testable), **structured-logging** (new events + drift-locked registry §4),
**postgres-patterns** (new `EventType` values = migration §4), **telegram-features** (forum topics §3/§7).
**Each conduit PHASE re-runs the full skill checklist in its own Plan step and carries its own audit
trail** — this spine does not substitute for that (development-plan.md Plan rule).
