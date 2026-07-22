# dry-4 research brief — "constructor architecture" map (session 2)

**Status:** research brief, agreed with the owner 2026-07-10. NOT started. Launch ONLY on the
owner's explicit command. This file is self-contained: a fresh session with ZERO context must be
able to run the whole research from here alone.
**What this is:** the second half of a two-session research effort. Session 1 (DONE 2026-07-10)
verified the dry-3 proposal; its report was `docs/development/plans/2026-07-10-dry-3-research-session1.md`
— DELETED at dry-3-fix Post-work (2026-07-12); recover any deleted doc named in this brief via
`git log --diff-filter=D --oneline -- <path>` then `git show <sha>^:<path>`
(raw findings with URLs: `others/research/dry3-session1-raw.md`, gitignored). Session 2 = THIS brief.
**Revision 2026-07-13 (owner-approved, working session):** brief hardened by a 5-agent web
gap-scan (~70 findings with verified URLs, raw: `others/research/dry4-brief-gapscan-raw.md`,
gitignored) + synced to the post-dry-3 reality. Adds Block ENF, inverts D7, rewrites D9 with the
2025-26 literature wave, extends M2/M4, seeds deliverable-3 stop rules, adds two refuter
candidates, records the LANGUAGE POLICY. Session-2 searchers must CITE/EXTEND the gap-scan raw
file for its territories, not re-find them.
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
- **dry-3** — SHIPPED (Execute `fdf5d388`, Post-work `48ce8055`, phase closed `12a091d1`,
  2026-07-12): the symbol layer is LIVE — per-package symbol index (`docs/system/dry-symbols/`,
  6 shards, generated from same-commit docstrings), W4 new-symbol ratchet
  (`tooling/dry/symbols/`), 5-source reuse probe (`tooling/dry/probe/reuse_probe.py`: symbol
  index · module registry · live grep · glossary with RU→EN aliases · FEATURE floor via generated
  `docs/system/FEATURES.md`), jscpd pair→family aggregation (`tooling/dry/probe/clusters.py` —
  the machine rule-of-three), card-freshness back wall (`tooling/dry/cards_freshness.py`), probe
  hit/miss telemetry (`tooling/dry/probe/kpi.py`).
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
- `libs/templates/` — shared middleware templates in one place;
- the `tooling/dry/check.sh` chain — every dry check plugs in as a numbered step;
- `tests/mock_server/` — new Telegram methods register in `methods/` + `server.py::_route_method`.
Deliberate ANTI-example to keep in view: `libs/providers/` are listed MANUALLY in
`get_libs_providers()` — a conscious decision against convention (DI rule §6); the mechanism map
must be able to express "a manual list is the right mechanism here" too.
dry-4's question: how to find such merge opportunities DELIBERATELY (not by luck) and how to
build them RIGHT. Session 2 gathers the industry's answers.
⚠️ **Delta mandate (lesson = session-1 critic gap 5):** dry-1..3 are all LIVE now; every session-2
recommendation must be specified as a DELTA over the shipped machinery (the probe, `clusters.py`
families and FEATURES.md already cover parts of "find signals") — never as a greenfield build.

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
ALSO pre-covered (2026-07-13 gap-scan, 5 web agents, raw:
`others/research/dry4-brief-gapscan-raw.md`): seed findings with verified URLs for Block ENF,
the D7 inversion, D9's 2025-26 works, the new M2/M4 rows and the deliverable-3 stop rules.
Searchers verify / deepen / extend that raw file for those territories — they do not re-find it.

## 2. Research blocks (the full target list — miss nothing)

### Block M — mechanisms: the constructor toolbox
- **M1. Python plugin systems as reference implementations.** pluggy (pytest's hook system:
  hookspec/hookimpl, opt-in, firstresult, hookwrappers, spec VERSIONING), `importlib.metadata`
  entry points, Django app/admin registration, Flask extensions, aiogram's own router/middleware
  internals. For each: HOW registration works, how the contract is declared, how variants stay
  decoupled, what enforcement exists. These are decade-proven "constructors" — the best evidence
  of "who does it better". Method note (2026-07-13): aiogram is studied from its SOURCE in the
  local venv (read the router/middleware code directly), not from blog retellings — its plugin
  mechanics are under-documented on the web; the main session reads it, not a web agent.
- **M2. The variation-mechanism spectrum — ONE map "kind of difference → mechanism".** Rows to
  cover (at minimum): dict/frozenset registry + table-driven code; `Protocol` (structural typing)
  vs `ABC` (nominal); Strategy / policy objects; `@register` decorator registration;
  `__init_subclass__` auto-registration; metaclass registries; `functools.singledispatch`;
  config-dataclass factories (the repo's `libs/flows` style); middleware chains; event buses /
  hook systems; convention-over-configuration (folder = registration, the repo's `auto_discover` —
  incl. its documented hazard: import-time side effects (Instagram strict modules); registration
  belongs inside `setup()`, never at module top); micro-kernel / plugin architecture (POSA).
  PLUS the gap-scan rows (2026-07-13): schema-first regeneration (the sqlc / Kubernetes-CRD
  school — "the family lives in a DATA schema; variants are generated/interpreted, never
  registered as code"; CRDs beat code-plugins wherever variants differ by fields, not behavior;
  Factorio's staged mod API: data channel first, behavior channel narrower and power-tiered);
  facade-standard (OpenFeature — the platform is ONLY a stable call-site interface + a provider
  slot, zero shared skeleton); feature flags as TEMPORARY variation (a flag is a variant with an
  expiry; Uber Piranha flag-debt economics — permanent variants belong in code-time mechanisms);
  sans-io core (the shared skeleton holds pure decision logic, each variant owns its I/O — maps
  onto `libs/flows`); the folder itself as a typed interface (well-known filename + required
  attributes + fail-loud at boot: Wagtail / django-CMS / AppConfig; folder-shape validation as a
  lint category — ls-lint, `enforceExistence`). Columns: when it is the RIGHT mechanism / when it
  is overkill / named failure mode / typing story / enforcement story (→ Block ENF). This map is
  the future `dry`-skill page every Design consults.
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
  Gap-scan updates to fold in (2026-07-13): scaffold drift is a SOLVED problem (cruft/copier pin
  the template commit per instance and diff/update in CI — the classic anti-scaffold argument
  dies); split the generator answer into two lifecycles — scaffold-ONCE (copy and diverge freely)
  vs schema-first regenerate-FOREVER (sqlc style: the schema stays the source of truth, generated
  code is never hand-edited); and the codemod angle (Instagram LibCST: a repeated micro-layout
  stays cheap only if a convention change can be SWEPT across all instances mechanically — the
  AI coder is the in-house codemod engine).

### Block ENF — executable boundaries: the platform's rules as CI law (added 2026-07-13)
Gap-scan seeds exist for every item (raw file, Agent-1 section) — verify, deepen, fill gaps.
- **ENF1. Architectural fitness functions** (Ford/Parsons/Kua) as the umbrella framing: every
  meso-level rule dry-4 produces should ship as an executable test, not prose. Reference
  deployment: Kraken Technologies — a ~28k-module Python monolith with 40+ `import-linter`
  contracts on every PR; the `ignore_imports` list burned down from hundreds to ~15 as a
  ratcheted debt metric (EuroPython write-up; the tool's author works in that codebase).
- **ENF2. Python boundary tools in depth:** import-linter (`layers` with `containers` — one layer
  stack stamped across all `apps/*`; `protected` — a platform core only its facade may import;
  `exhaustive` — a new folder cannot dodge the contract; custom contracts over the grimp graph —
  the repo already runs grimp in `build_registry.py`); tach (per-edge `deprecated` = Parallel
  Change for imports; `tach report` = automatic consumer census); pytest-native arch tests
  (PyTestArch / pytest-archon — fits the repo's drift-lock culture). Key question: which
  contracts replace which PROSE rules of this repo ("cross-project imports FORBIDDEN" etc.).
- **ENF3. The packwerk school:** Shopify packwerk mechanics (per-folder manifest + violation
  baselines) AND its 3-year retrospective (→ stop rules, deliverable 3); Gusto typed packs
  (`app` vs `library` as enforced KINDS with allowed edges between kinds, + graph-driven
  selective CI as the boundaries' positive payoff); Stripe Sorbet packages (boundaries fused
  into the type checker; per-package strictness floors — the mypy-strict question: can a
  generated facade make mypy itself the boundary gate?).
- **ENF4. Visibility as a mechanism:** Bazel provider-declared visibility (the platform names who
  may consume it — enables a "visibility ratchet": private → named consumers → public); Pants
  two-sided rules with warn-vs-error severity (graded rollout); Nx two-dimensional tag matrix
  (scope × kind) as a node-taxonomy grammar that scales per tag-pair, not per package-pair.
Destiny: ENF findings feed deliverable 1 (the map's "enforcement story" column) and
deliverable 2 (gates/probes) — the enforcement side of every mechanism the map recommends.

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
- **D7. Platform contract change — INTERNAL seams are not external APIs (inverted 2026-07-13).**
  The original question ("which deprecation cycles?") imports external-API pain this repo does
  not have. Google's documented INTERNAL practice is the opposite: no versioning — whoever
  changes a seam atomically fixes ALL its callers in the same change (churn rule), and behavior
  is protected by tests, not by freezing (the "Beyoncé rule": if you liked it, you should have
  put a CI test on it — the repo's drift-locks ARE this; SWE-at-Google LSC chapter). A solo owner
  + AI coder has unlimited atomic-fix capability. The research question becomes: WHEN are
  deprecation ceremonies needed at all internally (honest cases: mid-flight prod state, truly
  external consumers, persisted data formats), what the minimum ceremony is elsewhere (per-seam
  stability labels — Node.js Stability Index; VS Code "Proposed API" tier: a new hook is
  `# UNSTABLE` until its second consumer lands), and how pluggy/Django/aiogram handle the cases
  that genuinely cannot be atomically fixed. Hyrum's Law here argues for SMALL, test-covered
  seams — not frozen ones.
- **D8. Economics & metrics — decide by data, not taste.** Change amplification, files-touched-
  per-feature before/after a merge, lead time to add a variant; documented cases where a metric
  triggered (or justified) an extraction. Feeds dry-4 gates as an objective trigger.
- **D9. The LLM-era angle (owner's setup is special: the CODER IS AN AI) — literature EXISTS now
  (rewritten 2026-07-13: session 1 found none; the gap-scan found a 2025-26 wave, raw Agent-4).**
  Anchor works to verify and build on: locality dominates agent success (>80% of solvable
  SWE-bench tasks are single-file edits — arXiv 2505.23419, 2602.16069) = the empirical argument
  FOR platform nodes ("add a variant = one file") AND the warning that platform EXTRACTION is the
  agent-hardest task class (extraction owner-supervised, plug-in usage agent-cheap);
  repo-structure uniformity is the agent's world model (semantics-preserving reshuffles crater
  success 66.8%→25.3% — RepoMirage, arXiv 2605.26177); missing evidence is fatal while noise is
  survivable, line-level recall is the bottleneck (SWE-Explore, arXiv 2606.07297) — registries
  pointing at exact files attack exactly that; context files help only when minimal and
  human-curated (LLM-generated AGENTS.md: −3% resolution, +20-23% cost — arXiv 2602.11988);
  mature agent-context infrastructure ≈ 24% of codebase size, tiered exactly like the repo's
  process.md → dev-* skills → dry cards (Codified Context, arXiv 2602.20478); reward hacking
  GROWS with model capability (Cursor 2026-06: 63% of audited benchmark "solutions" retrieved,
  not derived) → gates must co-evolve with the model (Verification Horizon, arXiv 2606.26300),
  use impossible-by-construction canaries (ImpossibleBench, arXiv 2510.20270 — the repo's
  dead-letter mutant locks are this pattern) and mutation-proofing (Meta's production LLM
  mutation testing); the DRY-economics answer is in: industry duplication +81% with refactoring
  in freefall (GitClear 2026) while "duplication is fine now" essays are generation-side only —
  DRY ratchets have MORE justification in the AI era, not less; and METR's perception gap (19%
  slower while feeling 20% faster) disqualifies felt productivity as evidence — outcome metrics
  only. Session-2 job: verify these, hunt for newer, and extract the design rules they imply for
  OUR gates and platform shapes.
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
- **Three echelons:** (1) ~10–13 SEARCHERS on **Sonnet 5 (`claude-sonnet-5`) — model pinned by
  the owner 2026-07-13** — breadth work: one per cluster
  (M1–M4, D1–D10 grouped sensibly, ADJ1–ADJ4), each returns 6–12 findings with WORKING source
  URLs via a structured-output schema `{findings: [{topic, claim, evidence, source_url,
  relevance}], off_list, summary}`; (2) 3–5 REFUTERS on **Opus, effort high** — pick the
  load-bearing claims AFTER search (candidates: "rule of three holds at feature scale", "scaffold
  beats platform below N consumers", "strict typing of heterogeneous registries is impossible",
  "ECS/SPL transfer to backend at all"; added 2026-07-13: "git co-change mining is valid AT ALL
  on a solo-AI-operator repo" — this history is phase-batched by ONE operator (Execute
  checkpoints, wide Post-work commits), so 'files change together' may be a PROCESS artifact,
  not architecture, and CodeScene's thresholds are calibrated on team histories — a refutation
  here invalidates deliverable 2's main signal, so test it FIRST; "internal seams need no
  deprecation ceremonies (churn rule) even with an AI coder — refute D7's inversion"; and
  "ecosystem plugin-API wisdom (pytest/Django/VS Code scale — thousands of foreign consumers)
  transfers to a ONE-consumer internal platform at all" — if refuted, large parts of M1/ADJ
  downgrade from rules to inspiration) and
  instruct them to REFUTE, not confirm; (3) 1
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

1. **The mechanism map** (Blocks M + ENF): "kind of difference → mechanism" table with when-right /
   when-overkill / failure-mode / typing / enforcement columns, organized by the three floors
   (§1.3). Destiny: a reference page of the `dry` skill consulted at every Design.
2. **The meso-level find-signals playbook**: how to detect a platform-node opportunity from data —
   git co-change, folder-clone aggregation, files-per-feature metric, checklist-smell — merged
   with session 1's C1/C2 findings, and specified as a DELTA over the SHIPPED dry-3 tooling
   (`clusters.py` families, the 5-source probe, FEATURES.md): what is genuinely missing is the
   FEATURE-floor aggregation and the co-change signal — whose validity on THIS repo a refuter
   must test first (§3). Destiny: dry-4 TOOLING (probes/gates).
3. **Timing & stop rules**: enter criteria (harvest, rule-of-three at feature scale, data-vs-
   behavior differences — from session 1 C3, extended by D2/D8), and STOP criteria (inner-platform
   effect, deep-modules test, bounded-context veto). The gap-scan seeded NAMED rules to verify and
   fold in (raw, Agents 2/3/5): Parnas's criterion (merge two features ONLY when they hide the
   SAME design decision — similar folder listings are not it); Shopify's packwerk retrospective
   (group by how code RUNS, never by name/domain rhyme; zero import violations ≠ independence —
   "done" = the node exercisable in isolation); Willison's rule of two (no hook without ≥2
   concrete consumers; a hook does not exist until a shipped variant uses it; dogfooding — the
   host's own features go through the same hooks, or the core cheats past its own platform); the
   ESLint config postmortem + Hadlow's Configuration Complexity Clock (when platform config needs
   resolution/merge semantics, collapse it back into code; the solo+AI tell: if only the AI edits
   the config anyway, the config layer bought nothing); the anti-extraction floor (Carmack's
   inline argument; grug's shape trigger — harvest only when a narrow-waist interface is VISIBLE,
   copies≥3 alone is not enough; tef's deletability test — a variant must be deletable in one
   commit touching only its own folder); TVP sizing (Team Topologies "thinnest viable platform":
   v1 = interface + one card, never a framework; NO documented "platform readiness checklist"
   exists in the industry — dry-4 gets to write it). Destiny: `dry` skill + Design gate wording.
4. **Unknown-unknowns section** (off-list + ADJ harvest) + unreliable-source list.

Then: write the **dry-4 seed doc** (`docs/development/plans/<date>-dry-4-design.md`, structured
like the deleted `2026-07-09-dry-3-design.md` (recover per §header note): 30-second RU summary, problem, the loop, what exists, open
forks for the owner, success criteria, non-goals) FROM the report — then STOP: owner discussion
comes before any Design phase.
**Pilot-first mandate for the seed (owner 2026-07-13):** every mechanism/gate/signal the seed
recommends lands FIRST on ONE platform node with telemetry (the probe-KPI pattern —
machine-printed counters), and is rolled out repo-wide only on OUR OWN measurements — industry
claims enter as hypotheses, never as defaults. Reason: nearly all M1/ADJ evidence comes from
many-consumer ecosystems; its transfer to a one-consumer internal platform is itself a refuter
target (§3).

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
- The owner speaks Russian; the conversation and decision forks are presented in Russian,
  numbered points, one question at a time.
- **LANGUAGE POLICY (owner 2026-07-11, binding for the whole dry mechanism):** every FILE
  artifact is English-only — the session-2 report, the dry-4 seed, `dry`-skill pages, tooling
  output. (The policy postdates this brief's first version; recorded here because its source —
  the dry-3 seed — is git-history-only and the executing session must not miss it.)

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

## Self-verify addendum — revision 2026-07-13

- **GROUND-TRUTH** — the revision's repo facts re-verified live this session: dry-3 artifacts
  exist (`tooling/dry/symbols|probe|features` listed; `docs/system/dry-symbols/` = 6 shards;
  `docs/system/FEATURES.md` header "features: 78"); phase-closure commits in `git log`
  (`fdf5d388`, `48ce8055`, `12a091d1`). Gap-scan claims carry WebFetch-verified URLs in the raw
  file and enter session 2 as SEEDS TO VERIFY, not asserted facts.
- **PATH-PIN** — new referenced path exists: `others/research/dry4-brief-gapscan-raw.md`
  (written 2026-07-13; gitignored like the session-1 raw).
- **CROSS-REFS** — backlog row updated in the same pass; §1.4 now names BOTH pre-covered corpora
  (session-1 raw + gap-scan raw); deliverables 1–3 reference the new Block ENF and stop-rule
  seeds consistently.
- **ERROR-SURFACING** — honest limits of the revision: gap-scan agents did not adversarially
  refute their own findings (that is session 2's echelon-2 job — two refuter candidates added
  for exactly the highest-stakes ones); vendor-marketing sources are flagged inline in the raw
  file.
