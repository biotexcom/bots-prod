# dry-4 research brief — "constructor architecture" map (session 2)

**Status:** research brief, agreed with the owner 2026-07-10. NOT started. Launch ONLY on the
owner's explicit command. This file is self-contained: a fresh session with ZERO context must be
able to run the whole research from here alone.
**What this is:** the second half of a two-session research effort. Session 1 (DONE 2026-07-10)
verified the dry-3 proposal; its report was `docs/development/plans/2026-07-10-dry-3-research-session1.md`
— DELETED at dry-3-fix Post-work (2026-07-12); recover any deleted doc named in this brief via
`git log --diff-filter=D --oneline -- <path>` then `git show <sha>^:<path>`
(raw findings with URLs: `others/research/dry3-session1-raw.md`, gitignored). Session 2 = THIS brief.
**Output of session 2:** a cited research report that becomes the SEED for a future **dry-4**
phase (write the seed doc AFTER the research, like `2026-07-09-dry-3-design.md` — deleted, see
§header recovery note — was written for dry-3), plus reference pages for the `dry` skill. Backlog row: «dry-4-research (сессия 2)» in
`docs/development/backlog.md` §infra.

## 1. Context a fresh session needs (read this, then the pointed files)

### 1.1 The repo and the dry mechanism
This is a Python 3.13 modular-monolith monorepo (Telegram bots; `apps/call_bot/`, `apps/potential/`,
shared `libs/`), solo owner (Ruslan) + one AI coder (Claude Code). The repo ships a reuse
mechanism called **dry**, built in steps:
- **dry-1** — machinery: auto-generated module-level registry (`docs/system/dry-registry.md`,
  import graph + consumer counts, regenerated each Post-work by `tooling/dry/registry/build_registry.py`),
  jscpd duplicate radar + size ratchets (`tooling/dry/check.sh`), curated per-component cards in
  the `dry` skill (`.claude/skills/dry/` — Claude may edit it autonomously, an owner-granted exception).
- **dry-2** — discipline gates: every Design/Plan must carry a `Reuse verdict:` line; four `dev-*`
  stage gates + `require-selfverify.sh` hook; gate-locks are mutation-proven.
- **dry-3** — (researched, pre-Design) symbol-level layer: docstring-at-symbol in the same commit
  (hybrid write-side), generated symbol index, grep-first reuse probe, jscpd clusters surfaced at
  design time. All verdicts in the session-1 report.
- **dry-4** — (THIS research feeds it) the ARCHITECTURE floor: detect and guide reuse at the level
  of whole features/folders — "platform nodes" that other features plug into.

### 1.2 The ladder of scales (why dry-4 exists)
Duplication lives at three floors: (1) symbols (functions, dicts) — dry-3's territory;
(2) components (modules with extension points) — dry cards; (3) **architectural nodes** — a whole
feature becomes a PLATFORM others register into, with its own folder conventions and lifecycle.
The third floor is where several files/folders get rewritten and a CONVENTION is born ("all X live
here and plug in like this"). The repo already grew ~5 such nodes ORGANICALLY:
- `auto_discover()` — features register by folder structure + `setup() -> Router`, zero edits in main.py;
- `libs/flows` — three flow factories (`create_text_input_llm_router`, `create_date_picker_router`,
  `create_preconfirm_router`); a feature contributes only config;
- `ClaudeProcessManager` (`libs/llm/engine/`) — base class, one subclass + one Dishka provider per
  LLM surface, zero edits elsewhere (Template Method + registry);
- Dishka providers — a new provider file in `apps/*/providers/` auto-registers;
- `libs/templates/` — shared middleware templates in one place.
dry-4's question: how to find such merge opportunities DELIBERATELY (not by luck) and how to
build them RIGHT. Session 2 gathers the industry's answers.

### 1.3 The three-level frame (organizing axis for the report)
- **Macro** (whole repo): modular monolith, layered via Dishka, in-process, cross-project imports
  forbidden — LOCKED by the owner (`CLAUDE.md` «Stack LOCKED»). Research must NOT relitigate it;
  take only "how monorepo conventions hold boundaries".
- **Meso** (inside an app): feature folders, platform nodes, registration conventions — THE ARENA
  of this research.
- **Micro** (inside a component): patterns, dicts, Protocols — dry-3's floor; covered only where a
  mechanism spans meso+micro.
Upper floors constrain lower ones; decisions have different rhythms (macro: once, by sign-off;
meso: when a platform node is born; micro: daily). The final report must be organized by these
three floors.

### 1.4 What session 1 ALREADY covered — do NOT redo
Session 1 researched (see its report §5 + raw file, clusters C1/C2/C3):
- **change coupling / co-change git mining** (CodeScene, Tornhill "Your Code as a Crime Scene",
  code-maat, ICSM-1998 logical coupling, proximity refactoring, ModularityCheck);
- **structural/folder-level clones + shotgun surgery** (High-Level Clones literature, CC/CM/FANOUT
  metrics, JDeodorant, jscpd pairs-only limitation, "Combinatorial Explosion" smell = the named
  version of our "a documented manual checklist for adding a variant = the API of a missing platform");
- **harvest timing** (Fowler Harvested Framework / PlatformBuilding, rule of three, Sandi Metz
  "The Wrong Abstraction", AHA/WET, Parameterize Function limits, true vs accidental duplication).
Session 2 REUSES those findings (cite the session-1 report) and researches everything below.

## 2. Research blocks (the full target list — miss nothing)

### Block M — mechanisms: the constructor toolbox
- **M1. Python plugin systems as reference implementations.** pluggy (pytest's hook system:
  hookspec/hookimpl, opt-in, firstresult, hookwrappers, spec VERSIONING), `importlib.metadata`
  entry points, Django app/admin registration, Flask extensions, aiogram's own router/middleware
  internals. For each: HOW registration works, how the contract is declared, how variants stay
  decoupled, what enforcement exists. These are decade-proven "constructors" — the best evidence
  of "who does it better".
- **M2. The variation-mechanism spectrum — ONE map "kind of difference → mechanism".** Rows to
  cover (at minimum): dict/frozenset registry + table-driven code; `Protocol` (structural typing)
  vs `ABC` (nominal); Strategy / policy objects; `@register` decorator registration;
  `__init_subclass__` auto-registration; metaclass registries; `functools.singledispatch`;
  config-dataclass factories (the repo's `libs/flows` style); middleware chains; event buses /
  hook systems; convention-over-configuration (folder = registration, the repo's `auto_discover`);
  micro-kernel / plugin architecture (POSA). Columns: when it is the RIGHT mechanism / when it is
  overkill / named failure mode / typing story. This map is the future `dry`-skill page every
  Design consults.
- **M3. GoF-in-Python honest filter (NOT a textbook recap).** Which classic patterns DEGENERATE in
  Python (Singleton → module, Decorator → language feature, Strategy → plain function, Iterator →
  generators) and which stay LOAD-BEARING for constructor architecture (Strategy, Template Method —
  the repo's `ClaudeProcessManager` is one, Factory, Chain of Responsibility → middleware,
  Observer → events, Facade → platform entry point, Builder → config assembly). Sources: Brandon
  Rhodes' python-patterns, "Fluent Python", peps/discussions — with URLs, not memory.
- **M4. Scaffold vs platform vs generator — three answers to repetition.** (a) PLATFORM: merge
  into shared machinery, variants register; (b) SCAFFOLD: copy a template and diverge freely
  (cookiecutter/copier); (c) GENERATOR: "add a feature = run a generator" (Nx generators,
  `nx generate`, Angular schematics, Rails `rails generate`). Documented criteria for choosing
  between them; what happens when the wrong one is picked (scaffold drift vs platform coupling).

### Block DIM — ten dimensions a merge decision must consider
- **D1. Deep modules / cognitive load** (John Ousterhout, "A Philosophy of Software Design"):
  deep vs shallow modules, "complexity = dependencies + obscurity" — the QUALITY yardstick for a
  platform API ("was the merge GOOD"), plus the cognitive-load essay literature (e.g.
  github.com/zakirullin/cognitive-load).
- **D2. When NOT to merge — domain boundaries.** DDD bounded contexts; accidental vs essential
  similarity ("false cognates": two features that LOOK alike but belong to different domains and
  will diverge); connascence as coupling-strength vocabulary. Session-1 C3 has the line-level
  version ("will these change for the same reason?"); D2 needs the FEATURE-level version.
- **D3. Safe merge mechanics — how to merge LIVE features without breaking prod.** Strangler Fig,
  Parallel Change (expand–contract), Branch by Abstraction (Fowler / Microsoft / AWS catalogs).
  The repo has `/prove-pure-move` for PURE moves; D3 covers the NON-pure ones.
- **D4. Typed registries under mypy strict.** How to keep a heterogeneous registry / plugin API
  strictly typed: `Protocol` + generics, `ParamSpec`/`Concatenate`, `TypeVar` bounds, typed
  hookspecs, `Registry[K, V]` patterns; where typing genuinely breaks down (`dict[str, Any]`
  cliff) and documented workarounds. Directly practical: this repo is mypy-strict.
- **D5. Platform contract tests.** The platform ships a CONTRACT test suite parametrized over the
  registry — every registered variant must pass it (pytest parametrized-over-entry-points
  patterns, "contract testing" for plugins, abstract test-case classes). The repo's drift-lock
  tests are the embryo of this.
- **D6. The data layer of merges.** Merging features also merges their storage: shared event store
  (the repo has `candidate_events`, append-only JSONB payloads), polymorphic payload evolution,
  single-table-inheritance vs table-per-variant, schema versioning of a shared node.
- **D7. Platform contract versioning.** When the platform's API must change, all registered
  variants are coupled to it: deprecation cycles, pluggy hookspec versioning, aiogram/Django major
  version migration practices — "what happens to the 10 registered toast templates when the toast
  platform needs a new interface".
- **D8. Economics & metrics — decide by data, not taste.** Change amplification, files-touched-
  per-feature before/after a merge, lead time to add a variant; documented cases where a metric
  triggered (or justified) an extraction. Feeds dry-4 gates as an objective trigger.
- **D9. The LLM-era angle (owner's setup is special: the CODER IS AN AI).** AI-friendly codebase
  conventions (what conventions agents reproduce reliably); platform as CONTEXT COMPRESSION
  (adding a variant = read one card + one folder, not half the repo — tokens = money here); does
  DRY's cost-benefit change when copy-paste is free but drift-fixing is not; guardrails/ratchets
  vs agent behavior. NOTE: session 1's completeness critic flagged that ALL classic evidence rests
  on human psychology (fatigue, gate-gaming) — an LLM operator may behave differently; hunt for
  any emerging literature (agent adherence to repo rules, agents gaming reward gates).
- **D10. Golden path / paved road** (Spotify, Netflix platform-engineering literature) — the ONLY
  organizational-literature item kept (the rest is about human teams and does not apply to a solo
  owner + AI); take it as a DOCUMENTATION FORM for platforms ("the paved way to add an X"), plus
  the "golden cage" counter-debate (when paved paths become rigid).

### Block ADJ — adjacent disciplines (unknown-unknowns seeds; each solved "families of similar
things from shared parts" DIFFERENTLY)
- **ADJ1. Software Product Lines (SPL) / variability management** — a 30-year engineering
  discipline about building FAMILIES of similar products from a shared platform: feature models,
  variability points, the "150% model". Literally the owner's question about merging similar
  features, with decades of literature (SEI product-line practice, FeatureIDE).
- **ADJ2. ECS (entity-component-system) from game development** — radical constructor
  architecture: no inheritance at all, everything is composed from components in registries;
  systems iterate over component sets. What transfers to backend feature design and what doesn't.
- **ADJ3. Baldwin & Clark, "Design Rules" — the economics of modularity.** An extension point has
  OPTION VALUE — i.e. when a registration point pays off even BEFORE the second consumer arrives.
  The theoretical counterweight to YAGNI worth understanding precisely.
- **ADJ4. Design systems (UI world)** — how designers solved variant registration: design tokens,
  component variants, slots. A parallel universe that hit the same catalog-rot and
  platform-bypass problems (session 1's D1 found a design-system postmortem — "Shadow CSS").
- **ADJ5. Free sweep** — Rails convention-over-configuration culture, Unix philosophy
  (composition via pipes/text), and ANYTHING else the searchers meet that fits "constructor
  architecture" — explicitly invited via the off-list mechanism (§3).

## 3. Method — how to run it (proven by session 1; reuse the architecture)

- **Orchestration: the Workflow tool, NOT the `deep-research` skill** (owner 2026-07-10: it
  crashes — «дип серч не используй упадет»). Session 1's exact script (a working template for
  schemas, phases, prompts) is referenced in the session-1 report header (workflow run
  `wf_10566faf-5f3`); if the script file is gone, rebuild from this section — it is fully
  described here.
- **Three echelons:** (1) ~10–13 SEARCHERS on **Sonnet** — breadth work: one per cluster
  (M1–M4, D1–D10 grouped sensibly, ADJ1–ADJ4), each returns 6–12 findings with WORKING source
  URLs via a structured-output schema `{findings: [{topic, claim, evidence, source_url,
  relevance}], off_list, summary}`; (2) 3–5 REFUTERS on **Opus, effort high** — pick the
  load-bearing claims AFTER search (candidates: "rule of three holds at feature scale", "scaffold
  beats platform below N consumers", "strict typing of heterogeneous registries is impossible",
  "ECS/SPL transfer to backend at all") and instruct them to REFUTE, not confirm; (3) 1
  COMPLETENESS CRITIC on Opus over the full draft: "which dimension is missing?" + flag
  unreliable sources.
- **Synthesis in MAIN context** (not a subagent) — verdicts are what everything hangs on.
- **Every searcher prompt carries:** the repo context (§1.1–1.2 of this brief, condensed), its
  cluster questions, the evidence bar ("documented practice with URLs, primary sources over
  listicles, no opinions-as-facts"), and the MANDATORY off-list tail: "report anything notable
  that does NOT fit the questions".
- **Source hygiene** (session 1 found 7 unreliable sources): vendor blogs attacking competitors,
  content aggregators, and uncited practitioner numbers get flagged, not trusted. Verify
  load-bearing claims by direct fetch.
- **Cost expectation:** session 1 = 17 agents, ~1.5M subagent tokens, ~8 minutes. Session 2 is
  similar or slightly larger. Runs on the Max subscription (the interactive session), NOT the
  bot's $200/mo Agent-SDK pool.

## 4. Output — exactly four deliverables

1. **The mechanism map** (Block M): "kind of difference → mechanism" table with when-right /
   when-overkill / failure-mode / typing columns, organized by the three floors (§1.3). Destiny:
   a reference page of the `dry` skill consulted at every Design.
2. **The meso-level find-signals playbook**: how to detect a platform-node opportunity from data —
   git co-change, folder-clone aggregation, files-per-feature metric, checklist-smell — merged
   with session 1's C1/C2 findings. Destiny: dry-4 TOOLING (probes/gates).
3. **Timing & stop rules**: enter criteria (harvest, rule-of-three at feature scale, data-vs-
   behavior differences — from session 1 C3, extended by D2/D8), and STOP criteria (inner-platform
   effect, deep-modules test, bounded-context veto). Destiny: `dry` skill + Design gate wording.
4. **Unknown-unknowns section** (off-list + ADJ harvest) + unreliable-source list.

Then: write the **dry-4 seed doc** (`docs/development/plans/<date>-dry-4-design.md`, structured
like the deleted `2026-07-09-dry-3-design.md` (recover per §header note): 30-second RU summary, problem, the loop, what exists, open
forks for the owner, success criteria, non-goals) FROM the report — then STOP: owner discussion
comes before any Design phase.

## 5. Hard rules for the executing session

- Read FIRST: this brief in full → the session-1 report `2026-07-10-dry-3-research-session1.md`
  (especially §5 off-list gold and §3 critic gaps) → the dry-3 seed `2026-07-09-dry-3-design.md`
  (the sibling seed's shape) — BOTH deleted at dry-3-fix Post-work, recover per the §header
  note — → `.claude/rules/process.md` (session protocol).
- This is RESEARCH, not a dev-cycle stage: no Design, no code, no rule/skill edits (the `dry`
  skill exception does NOT cover adding the map page before the owner approves the report).
- Do not redo session-1 clusters (§1.4) — cite them.
- Macro architecture is LOCKED (§1.3) — do not research alternatives to the modular monolith.
- Everything ships as: report file in `docs/development/plans/` + raw findings in
  `others/research/` (gitignored) + backlog row update + memory note. Commit only on the owner's
  word.
- The owner speaks Russian; the report may be English (like this brief) but the conversation and
  decision forks are presented in Russian, numbered points, one question at a time.

## Self-verify (gate — Plan hook; genre = research brief, gates mapped honestly)

- **GROUND-TRUTH** — repo facts in §1 cross-checked against the rules files: the three flow
  factories match `.claude/rules/handlers.md` §36; `auto_discover`/provider auto-registration
  match `handlers.md` §6 + `dependency-injection.md` §6; the dry-1/2/3 ladder matches the
  session-1 report header and `.claude/skills/dry/`. External claims in §2 are RESEARCH TARGETS
  (to be verified by the session-2 agents with URLs), not asserted facts.
- **CROSS-REFS** — backlog row dry-4-research (§infra) ↔ this brief ↔ session-1 report ↔
  seed `2026-07-09-dry-3-design.md` (both now git-history-only, see §header note): all links
  mutually consistent (grep-verified 2026-07-10);
  §1.4's no-redo list mirrors the session-1 report's actual clusters C1/C2/C3.
- **PATH-PIN** — every referenced path exists (`ls` 2026-07-10; session-1 report + seed since
  deleted at dry-3-fix Post-work 2026-07-12 — git-history-only, see §header note): raw
  `others/research/dry3-session1-raw.md` · `tooling/dry/check.sh` ·
  `tooling/dry/registry/build_registry.py` · `.claude/skills/dry/SKILL.md` ·
  `docs/system/dry-registry.md` · `libs/llm/engine/claude_process_manager.py` · `libs/flows/`.
  The session-1 workflow script lives OUTSIDE the repo — referenced by run id with an explicit
  in-brief fallback ("rebuild from §3").
- **BLAST-GREP** — the brief changes no code; blast radius = docs: repo grep for
  `dry-4-research-brief` finds only backlog.md — intentional; no dangling references.
- **REUSE-CATALOG** — Reuse verdict: session 2 EXTENDS the dry mechanism (its output = a `dry`
  skill page + dry-4 tooling fed into existing gates); the orchestration REUSES session 1's
  proven three-echelon Workflow architecture instead of a new harness; no parallel catalog or
  mechanism is proposed.
- **OBSERVABILITY** — the executing session must leave the same provenance session 1 did:
  workflow run id + journal + agent/usage counts recorded in the report header (§3/§5 mandate
  it), so the research is reproducible and auditable.
- **ERROR-SURFACING** — §3 mandates the unreliable-source flagging and the completeness-critic
  pass; §4 deliverable 4 REQUIRES a thin-evidence/unknowns section — failures of the research
  surface in the report, never silently dropped. Launch-blocking rule (§5: owner command only)
  fails loud by construction.
- **RED-FIXTURES** — genre substitute for red tests: §3 mandates 3–5 adversarial refuters
  instructed to REFUTE load-bearing claims before synthesis (the mechanism that turned all 4
  session-1 claims into bounded "mixed" verdicts); no code, hence no classic failing-test
  fixtures. Honest open item: the ~15-agent split is a starting shape — the executing session
  may rebalance clusters while keeping the three echelons.
