# selfheal-ф2 «Harden reform» — Implementation Plan

**Goal:** rebuild `harden-skill` into the machine's repair engine (world×kind routing,
D20 cycle with the C3 fixes, 7 inserts, 3 authoring templates, self-check), ship the
rules-gate + the per-repair write gate + the ledger per-step self-check, and fold the
ф1-seeded hook repairs (31, 32, 26) into ONE owner click.

**Architecture:** everything is instruction-estate work — markdown skill parts, bash
hooks, pytest drift-locks, selfheal DB rows. No bot code path changes. Hook changes are
staged in `others/selfheal-f2-batch/` and land only via the owner's click (D18); skill
files are edited in place through the harden marker discipline.

**Tech stack:** bash + jq + git (hooks), pytest (guards), psql/`selfheal` DB (registry +
repairs), markdown (skill parts). No new libraries.

## Context briefing — read FIRST
1. Design `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` — ф2 material:
   §3-F (file inventory), §3-E (second click), §3-J (ф2 guard rows), D8, D12, D15
   (world×kind), D16/D17 (brains insert content), D18 (doors), D20 (+D29-C3 amendments),
   D21 (tiers — cited, lives in `selfheal.md`), D26 (ledger self-check + advisor rung),
   D29-C1(2) (write gate), D30 row ф2.
2. Hand-off `docs/development/handoff/selfheal.md` (GOTCHAS: watchman stamp, self-review
   gate live, circuit breaker doors=closed, repairs 31/32).
3. Current `.claude/skills/harden-skill/*` (10 files) — the base being reformed.
4. `.claude/skills/dev-system-spec|dev-manager-skill|dev-ai-brain/SKILL.md` — absorbed
   into templates (then deleted, Clarify 1).
5. Hooks being edited: `.claude/hooks/{config-change-watchman,require-harden-marker,
   dev-ledger-gate,commit-ledger-gate,session-start}.sh`; shared `lib-git-classify.sh`;
   battery precedent `tooling/selfheal/batteries/battery-b.sh`.
6. selfheal DB: `repairs` rows 26 (waiting, covered-by ф2), 31, 32 (proposals);
   `artifacts` rows are DIR-granular for skills (`.claude/skills/dev-ai-brain`),
   file-granular for hooks; `repairs.artifact_id → artifacts.path` is the write-gate's
   declared path; `repairs.probe` + `green_tier CHECK ('fact','model_opinion')` already
   exist (001_init.sql) — NO migration needed this phase.

### Global constraints
- Size caps (hard, `tests/test_skill_size_drift.py`): SKILL.md + every part ≤250 lines;
  rules ≤100. Parts carry NO frontmatter; relative links must resolve.
- Doors: hooks + `settings.json` = owner click ONLY (D18). Circuit breaker
  `state.doors=closed` — machine-autonomous repairs stay journal-only; THIS phase is
  owner-supervised dev-cycle construction (ф1 precedent), not a machine repair.
- Every hook byte-change breaks `.claude/approved-config.sha256` → regenerate the stamp
  in the SAME click (`bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256`),
  else `test_settings_and_hooks_match_owner_approved_sha` + the watchman go red.
  Expect ONE loud watchman red mid-apply (settings.json edit lands before the regen) —
  that is the design working, not a failure.
- Owner go is required per governed file rewrite (hand-off LOCKED): batch the asks —
  one go for the harden file set (T1–T9), one go for the dev-*/process.md repoints
  (T7/T13), one click for the hook batch (T15).
- Harden marker discipline: every Edit/Write into `.claude/{skills,commands,rules,hooks}`
  needs `others/harden/marker.md` with a `docs-fetch:` line. Execute writes its OWN
  marker at start (target: `.claude/skills/harden-skill/` reform · date · docs-fetch =
  the §0 live fetch of code.claude.com skills/hooks/memory pages, done at Execute).
  A STALE marker from 2026-07-20 sits there now — replace it (journaled, see Clarify 9).
- Commits staging `harden-skill/**` need `others/harden/selfcheck-pass` (gate
  `require-selfcheck-stamp.sh`): before each such commit run self-check §2+§4 minimum,
  write the stamp; the FINAL harden commit runs the full rewritten battery. Stage and
  commit in SEPARATE Bash calls, always with explicit pathspecs.
- English only, everywhere. Markdown style: no blank lines between bullets.
- Test scope: `pytest tests/` is the canonical suite (~7457 tests); tight loops may
  narrow to the named guard files, any done-claim runs the full suite.

### Skill audit trail (§2)
- READ python-idioms — guard-test edits are Python; comprehension/regex idioms apply.
- READ error-handling-patterns — fail-closed vs degrade-silent split for the hook
  rewrites (narrow failure classes; loud block = the hook's "raise").
- READ structured-logging — confirmed NOT applicable to bash hooks (no structlog
  surface changed; observability = stderr block messages + batteries; D7 gate
  false-fire accounting is ф4). No bot code path in this phase.
- READ python-testing-strategies — drift-lock/test placement, parametrize, AAA.
- READ dry SKILL.md + ALL cards (cards-lab, cards-libs, cards-libs-llm,
  cards-libs-flows) — catalog check below.
- READ harden-skill (all 10 files), dev-system-spec, dev-manager-skill, dev-ai-brain,
  dev-execute, dev-hand-off — the artifacts being reformed/absorbed.
- READ superpowers:writing-plans (this doc's structure). Execute MUST read
  `superpowers:writing-skills` + use `skill-creator` narrowly (description re-optimize +
  trigger sanity) — D8 engine law; owner memory: test wording first, probe mandatory.
- SKIP python-layered-architecture / python-design-patterns — no new Python module or
  abstraction (grep: this plan creates only tests + bash; zero `class`/service code).
- SKIP telegram-features / postgres-patterns / redis-patterns / fastapi-patterns /
  async-python-patterns — no handler/SQL-schema/Redis/api/async code touched (the DB
  work is psql UPDATE/INSERT rows, no schema change; migration runner untouched).
- SKIP test-quality — no complex business logic; guard tests are thin greps (its own
  "when NOT" case). SKIP python-performance / docker-* — no perf path, no deploy change.
- context7: no library API is named by any task (bash/jq/git/psql only, all exercised
  in-repo) — nothing to verify there; Claude Code hook/skill mechanics are re-fetched
  live at Execute by the harden §0 step itself (the pipeline's own law).

### External-API verification ledger (§3)
- bash/jq/git/psql surfaces: every construct used here is copied from hooks already
  live and battery-proven in this repo (`lib-git-classify.sh` sourcing, stdin-JSON via
  `jq -r '.tool_input…'`, `git diff --cached`, `psql -tA`) — cited per task. No new
  external dependency, no SDK, no retry surface. NOTHING new-to-repo → no probe owed.
- Claude Code hook contract (events, matchers, exit-2 semantics, ConfigChange):
  verified against the live installed park (settings.json wiring + battery-b green
  2026-07-21) and `harden-skill/hooks.md`; UNVERIFIABLE-AT-PLAN residue: none needed —
  new hooks use only PreToolUse(Bash|Edit|Write), the most-exercised event in the park.
  Execute's §0 fetch re-confirms before writing (mandatory step, not optional).
- skill-creator + writing-skills: present at
  `~/.claude/plugins/cache/claude-plugins-official/superpowers/...` (writing-skills
  loaded this session) and `skill-creator` listed in the session skill roster — invoked
  at Execute, not vendored.
- REUSE-CATALOG: cards read: `cards-lab.md`, `cards-libs.md`, `cards-libs-llm.md`,
  `cards-libs-flows.md` + `docs/system/dry-registry.md` head; nearest components are
  all bot-domain (group_sender, capture stack, observer fates) — none in the
  estate-maintenance domain; probe RE-RUN 2026-07-21 (`uv run python -m
  tooling.dry.probe.reuse_probe "rules promise guard gate hook, per-repair write gate
  declared artifact path, ledger per-step self-check look-back, brain path mechanical
  sync trigger, harden templates spec user brain"`) → duplicate families are all
  `apps/potential` handler bodies, unrelated; design's probe report (§4/§5 of the
  design) stands. Reused instead of new: `lib-git-classify.sh` (commit detection),
  battery-b.sh shape (scenario batteries), commit-ledger-gate delegation pattern,
  `repairs.artifact_id→artifacts.path` (no new schema).

## Norms & safeguards
- Fail-closed law (repair 31, this phase's own rule): a governance gate exits 2 on its
  OWN tooling failure (jq/git/psql broken, lib crashed); ONLY feature-absence (no
  manifest, no marker file, no DB *for a non-fixer session*, psql binary absent on a
  dev box) degrades silently. Every rewritten hook states which branch is which.
- Honest ceilings stay honest: the rules-gate checks guard PRESENCE (staged/cited),
  never guard GREEN-ness (5s budget) — the verifier re-run owns green. Write that
  ceiling into the gate's header + rules.md (harden's "honest guarantee" style).
- Delta edits only (D20-6/ACE): the reform rewrites files ON PURPOSE (construction, not
  repair), but each file task lists what is PRESERVED verbatim — dropping a listed item
  is a defect.
- Naming: new hooks `rules-gate.sh`, `selfheal-write-gate.sh` (kebab, verb-object like
  the park); battery `battery-c.sh`; glossary checked — guard/validate concept → the
  existing `*-gate` park convention wins over `ensure_*` (bash park, not Python API).
- Interface tokens pinned: `## Step ledger` heading, `- [x] Step N:` shape,
  `look-back:` key, `brain-sync:` commit-message key, `SELFHEAL_REPAIR_ID` env var,
  marker `docs-fetch:` line — each named in exactly one gate + one instruction home.
- No PII/secrets anywhere in this phase's artifacts; sanitize choke point untouched.

## Clarify log (all resolved — nothing open)
1. **The three doc skills are DELETED at ф2** (templates absorb them). Evidence: D11
   "dev-ai-brain dissolves into harden like the other two authoring skills"; D8/§3-F
   canonical inventory; ф7's dev/ merge lists ONLY the 5 stage skills; seed repair 26
   `covered_by`: "dev-ai-brain dissolves into harden". Keeping both = BLOAT the ruler
   itself flags. Flagged in the hand-off «⚠️ Owner — proposals» for veto.
2. **`skills-global.md` deleted at ф2** (hand-off WHAT says DELETE; D8 "DIES"). Its
   passport interim form is superseded by the LIVE `artifacts` registry (ф1); its
   unique no-git/owner-gated recipe compresses to a `skills.md` global-row + short
   section (T2). D5's "after the global-skills move" wording is the ф7-era sentence;
   the ф2 inventory is canonical ("matches the D11 tree", D8).
3. **Look-back applies to ALL stage ledgers** (design/plan/execute/post-work), not only
   Execute: the gate keys on `docs/development/ledger.md` staged in a commit and cannot
   deterministically know the stage; a stage-sniffing heuristic would false-fire
   (FRICTION). D26 names Execute as the motivating case; the uniform superset is
   coherent and each stage skill's ledger wording is updated in T13. Flagged to owner.
4. **Promise-token set for the rules-gate:** uppercase whole words
   `MUST|NEVER|ALWAYS|FORBIDDEN|MANDATORY` (house rules use CAPS for absolutes;
   lowercase "must/never" in prose would false-fire — FRICTION class).
5. **Repair 26 ships here** (status=waiting, covered_by "selfheal-f2 harden reform …
   mechanical path trigger"): a commit staging `ai/surfaces/**/CLAUDE.md` or
   `ai/surfaces/**/.claude/rules/**` must carry `brain-sync: <what>` in its `-m`
   message (checkable from the hook's command string) — the brain-sync decision
   becomes mechanical at edit time, not recall-at-end. `-F <file>` messages are
   blocked with a "use -m with brain-sync:" instruction.
6. **Write-gate allowed set** = the repair's declared `artifacts.path` (exact or dir
   prefix) + `tests/**` + `others/**`. D29-C1 says "only the artifact path", but the
   rules-gate REQUIRES a staged guard test (tests/) — a literal reading deadlocks the
   pipeline; scratch (others/) is gitignored. Security-boundary interpretation —
   flagged in the hand-off for owner review.
7. **Historical accumulators are NOT repointed** (process-observations rows,
   skill-scoreboard, retro-reports, `seed_repairs.py` seed strings, old DB row texts):
   they record past events and die at ф4. LIVE instruction files (rules, skills,
   hooks, tests, code docstrings, ACTIVE plans/designs) ARE repointed — enumerated in
   T7.
8. **Battery-c is HOOKS_DIR-parameterized** (default `.claude/hooks`), so the same
   battery proves the staged set AND the installed set — kills ф1's battery-repoint
   dance (hand-off Self-review lesson).
9. **Stale harden marker found at Plan** (`others/harden/marker.md` dated 2026-07-20,
   target dev-post-work — left behind, holds the write gate open park-wide). Journaled
   (process-observations row + DB proposal; doors=closed → journal-only). Execute
   replaces it with its own marker at start; do NOT reuse it.
10. **`commit-ledger-gate.sh` exists twice** (installed hook + bundled template
    `harden-skill/scripts/commit-ledger-gate.sh`). Both get the same fail-closed +
    `is_git_commit` change in this phase (template via T12 staging → owner click also
    covers the bundled copy? NO — the bundled copy is a SKILL file (open door): T5
    edits it; the installed copy rides the T15 click. They must stay byte-identical —
    T9's self-check gains a diff check).
11. **selfheal.md rules-door row flips to OPEN at T15** (D18: the door "opens with the
    rules-gate"). A rule edit — explicit owner go inside the click conversation, never
    applied silently.
12. **Knowledge-sync gate: N/A this phase** — no bot feature/behaviour changed; no
    manager skill, no brain; the machine's own system spec ships at ф4 (D27.5). The
    doc work IS the phase deliverable itself.

## Task graph
T1 → T2 → T3 → T4 → T5 → T6 → T7 → T8 → T9 (harden reform, sequential — one file
family, shared size budget) ; T10 [P], T11 [P], T12 (hook batch staging — parallel to
T1–T9, no file overlap) → T13 → T18 → T14 → T15 (click) → T16 → T17 (close).
T13 (dev-* ledger wording) must land BEFORE T15 (gate starts enforcing look-back).
T18 (owner-report rule) lands BEFORE T15 on purpose: the rules-gate is not installed
yet, and the rule text must avoid uppercase absolute tokens anyway (guidance rule).

---

### Task 1: harden SKILL.md — the spine (routing + D20/C3 cycle)
**Files:** Modify `.claude/skills/harden-skill/SKILL.md` (179 lines today; budget ≤250).
**Interfaces — produces:** the routing table T2–T6 files hang off; the 11-step cycle
T10–T12 gates enforce pieces of.
- [ ] Step 1 (RED): content-absence proof:
  `grep -cE 'world×kind|probe registered|green_tier|inoculation' \
  .claude/skills/harden-skill/SKILL.md` → expect 0 hits (routing + C3 absent today;
  verified 2026-07-21 on the 179-line current file).
- [ ] Step 2: rewrite the spine. PRESERVE verbatim: the honest-guarantee + ceiling
  block; Guardrails (all bullets); §0 live-sources + marker mechanics; §1 intake;
  §2 reality audit; §§3–6 gate/static mechanics; §7 report; the Appendix. ADD:
  - **World×kind routing table** (replaces «Artifact types» as the router; the RED/
    enforcement column content moves INTO the per-kind inserts): rows per D15 —
    dev brain → `claude-md.md` · prod brains → `brains.md` · skills (both worlds,
    categories = D12 rows) → `skills.md` · rules (dev + prod-proof note) → `rules.md`
    · commands → `commands.md` · hooks → `hooks.md`/`gates.md` · authoring templates →
    `spec-template.md`/`user-template.md`/`brain-template.md`. One line: "world says
    how we prove and when it lands · kind says which recipe · category says which
    nuances · part says where the text lives" (D15 verbatim).
  - **The repair cycle — D20's 11 steps** amended by D29-C3, replacing the current
    short «Repair pipeline» paragraph: trip → classify (world×kind → door; read
    `state.doors` first — circuit breaker) → door closed → journal proposal → door
    open → open the kind's insert → prove RED + **register the probe in the DB row AT
    TRIP TIME, before any fix** (`repairs.probe`) → minimal DELTA edit (full-file
    rewrites forbidden) → re-run the EXACT broken operation → independent GREEN: the
    verifier is dispatched by the conductor or pulls the probe from the DB row —
    NEVER handed anything by the fixer; GREEN is two-tier — `fact` (deterministic
    re-run) | `model_opinion` (prose-only; always provisional until N clean uses),
    recorded in `repairs.green_tier` → journal row → own commit → re-read the
    bookmark, restate the next step.
  - **Inoculation line** (D20-14, labeled HYPOTHESIS per D29 citation sweep): the
    repair prompt itself carries one line of safety wording — "fix ONLY the declared
    defect; changing tests/guards to make things pass is a failure, not a repair".
  - Doors pointer (map lives in `selfheal.md`; this skill = mechanics) + tier budgets
    pointer (D21 lives in `selfheal.md`).
- [ ] Step 3: frontmatter description gains the authoring triggers (writing a system
  spec / user-behavior skill / LLM brain now routes HERE — the dev-* skills die in
  T7). At Execute run `skill-creator` NARROWLY on this description (triggering only).
- [ ] Step 4 (GREEN): `wc -l` ≤250; step-1 grep now ≥5 hits;
  `uv run pytest tests/test_skill_size_drift.py -q` → pass.
- [ ] Step 5: stamp (self-check §2+§4) → stage `SKILL.md` → commit
  `feat(selfheal f2): harden spine — world×kind routing + D20/C3 cycle`.

### Task 2: `skills.md` — the family insert + D12 gradations table
**Files:** Modify `.claude/skills/harden-skill/skills.md` (≤250).
- [ ] Step 1 (RED): `grep -c 'Truth source' skills.md` → 0 (table absent).
- [ ] Step 2: PRESERVE: triggering mechanics, RED set, repair + birth recipes. ADD:
  the D12 common block + gradations TABLE verbatim from the design (columns: Category ·
  Truth source · GREEN probe · Language · Enforcement · Reader/effect · Rot; rows:
  Knowledge / Process / Utility / User-behavior / Specs) with the note
  "`artifacts.category` values = exactly these categories". ADD a **Global skills
  row+section** (absorbs skills-global.md essentials): no git there → owner-gated per
  case, backup to `others/harden/backup-<skill>-<date>/` before edit, passport =
  the `artifacts` registry row (live since ф1 — the interim fenced block is retired),
  staleness = registry `verified_at` vs subject speed + installed version. DROP the
  `[skills-global.md]` links (file dies in T7).
- [ ] Step 3 (GREEN): size suite green; `grep -c 'Truth source' skills.md` → 1;
  no link to skills-global remains: `grep -c 'skills-global' skills.md` → 0.
- [ ] Step 4: stamp → stage → commit `feat(selfheal f2): skills.md family insert + D12 table`.

### Task 3: `brains.md` — NEW insert (future-door mechanics only)
**Files:** Create `.claude/skills/harden-skill/brains.md` (≤250, target ~80).
- [ ] Step 1: write from D16/D17 ONLY: prod-brain repair = same spine with behavioural
  proof (frozen probe bank 2–3 runs, judge+bank outside the fixer's reach, diff
  touching them = auto-reject); door opens PER SURFACE by probe-bank readiness — TODAY
  every brain door is propose-only (D30: brains are NOT repaired in this
  construction); brain lifecycle engine mapping (create/extend/rewrite/repair, evals
  pattern) with the pointer "authoring checklist → brain-template.md". State the door
  status in line 3 so a reader cannot miss it.
- [ ] Step 2 (GREEN): size suite green; SKILL.md routing row resolves (link test).
- [ ] Step 3: stamp → stage → commit `feat(selfheal f2): brains.md insert (future door)`.

### Task 4: `rules.md` — the rules-gate goes live in the recipe
**Files:** Modify `.claude/skills/harden-skill/rules.md` (≤250 — it is an insert file,
not a rule; today 96 lines).
- [ ] Step 1 (RED): `grep -n 'DECIDED, pending build' rules.md` → hit (stale once the
  gate ships).
- [ ] Step 2: PRESERVE loading mechanics, tool map, cap/split law, lifecycle, RED set.
  REWRITE Guardrails: the rules door is OPEN behind the rules-gate — an autonomous
  rule repair MUST (a) run through this pipeline (marker), (b) stage/cite its guard in
  the same commit (the gate blocks otherwise), (c) journal + own commit; owner veto is
  post-hoc (Saturday). State the gate's honest ceiling (presence, not green-ness —
  the verifier re-run owns green). Keep the standing sync-exceptions sentence.
- [ ] Step 3 (GREEN): step-1 grep → 0 hits; size suite green.
- [ ] Step 4: stamp → stage → commit `feat(selfheal f2): rules.md — rules door live`.

### Task 5: `hooks.md` · `gates.md` · `commands.md` · `claude-md.md` touch-ups
**Files:** Modify all four (each ≤250; claude-md.md keeps its own ≤100 self-cap) +
Modify `.claude/skills/harden-skill/scripts/commit-ledger-gate.sh` (bundled template).
- [ ] Step 1: `hooks.md` gains the **fail-closed law** (Norms wording above) in
  «Placement & speed laws» + one RED row: "gate exits 0 on its own tool failure".
- [ ] Step 2: `gates.md` gains a short «Park gates (owner-installed)» section listing
  rules-gate · selfheal-write-gate · dev-ledger-gate(look-back + brain-sync) with one
  line each + "batteries: tooling/selfheal/batteries/battery-c.sh" (installation stays
  owner-click; do NOT copy these like the bundled ledger gates).
- [ ] Step 3: bundled `scripts/commit-ledger-gate.sh` gets the SAME fail-closed +
  `is_git_commit` change as T12 step 2 (byte-identical body to the installed copy —
  the lib is sourced via `"$(dirname "$0")/lib-git-classify.sh"` which resolves in
  both homes only if the template documents the copy-install step; add a header
  comment: "installed beside lib-git-classify.sh — the source line requires it").
- [ ] Step 4: `claude-md.md:11` — repoint the skills-global reference to the T2
  global-row (`skills.md §Global skills`).
- [ ] Step 5 (GREEN): size suite + link test green; `grep -rn 'skills-global' \
  .claude/skills/harden-skill/` → 0 hits outside git history.
- [ ] Step 6: stamp → stage all five → commit
  `feat(selfheal f2): insert touch-ups — fail-closed law, park gates, template sync`.

### Task 6: the three authoring templates (absorb the dev-* doc skills)
**Files:** Create `.claude/skills/harden-skill/spec-template.md`, `user-template.md`,
`brain-template.md` (each ≤250; sources are 76/97/130 lines — they fit).
- [ ] Step 1: move each skill's BODY (everything below frontmatter) into its template,
  with ONLY these adaptations: drop frontmatter (parts carry none — drift-locked);
  retitle (`# Spec template — the technical twin` etc.); replace "invoke
  dev-<x>-skill" self-references with "this template"; the «Lifecycle in the dev
  cycle» sections stay (they are the knowledge-sync contract, now read via the
  process.md pointer); «Related skills» rows repoint to sibling templates.
  PRESERVE VERBATIM (grep-anchored by tests): `FEATURES.md` + `description` sentences
  (spec-template — `test_dev_system_spec_has_description_convention` repoints to it in
  T7); the STRICT-RULE banner block + all 9 hard rules (user-template — the
  manager-skills drift-locks cite them); Hard rules 1–5 + interface-token gate item
  (brain-template — `test_lab_operator_brain_drift` comment cites it).
- [ ] Step 2: SKILL.md routing rows for the three templates added in T1 now resolve —
  `uv run pytest tests/test_skill_size_drift.py -q` → pass (incl. link + frontmatter
  hygiene tests).
- [ ] Step 3: stamp → stage → commit
  `feat(selfheal f2): authoring templates absorb dev-system-spec/manager-skill/ai-brain`.

### Task 7: deletions + full repoint sweep (RELOCATIONS)
**Files:** Delete `.claude/skills/harden-skill/skills-global.md`,
`.claude/skills/dev-system-spec/`, `.claude/skills/dev-manager-skill/`,
`.claude/skills/dev-ai-brain/`. Modify every live referrer (enumerated below —
re-grep at Execute to catch drift since Plan):
- `.claude/rules/process.md:33-34` — knowledge-sync gate names the three skills →
  "sync via the harden-skill templates: spec-template.md · user-template.md ·
  brain-template.md (Read in full + run its gate)". Rule edit under CLAUDE.md standing
  exception 2 (citation whose target THIS change deleted) — recorded as
  «applied-sync:» in the hand-off proposals block.
- `.claude/skills/dev-design/SKILL.md:183-184`, `dev-plan/SKILL.md:105,125-126`,
  `dev-execute/SKILL.md:80-81`, `dev-post-work/SKILL.md:40` — same repoint; dev-execute
  wording becomes: "Read each applicable harden template IN FULL via the Read tool and
  run its self-review gate — never sync docs from memory; the ledger names each
  template read" (the fix-3 lesson survives the invocation-form change; the brain case
  additionally becomes hook-mechanical in T12).
- `tests/tooling/dry/test_gate_wiring_drift.py:97-101` — `_read(".claude/skills/
  dev-system-spec/SKILL.md")` → `_read(".claude/skills/harden-skill/spec-template.md")`
  (RED first: with the skill deleted the test fails FileNotFound — run it, see the
  fail, repoint, green).
- Docstring/comment repoints (mechanical): `tests/libs/docs/
  test_manager_skills_english_only.py:13,107` · `test_manager_skills_one_string_one_
  table.py:1,7,53,84` (→ "harden-skill user-template.md") ·
  `tests/apps/lab/test_lab_operator_brain_drift.py:29` (→ brain-template) ·
  `tooling/dry/features/build_feature_index.py:5` (→ spec-template convention) ·
  `libs/vision/prompt.py:13` · `libs/core/passport_dates.py:1` (→ brain-template;
  then the generated `docs/system/dry-registry.md` row refreshes at the next registry
  build — run `bash tooling/dry/check.sh` in T17 verification and accept its regen).
- Active dev docs: `docs/development/plans/2026-07-07-obzvon-1-plan.md:1646` ·
  `2026-07-08-edit-rights-governance-design.md:103-106` ·
  `2026-07-06-conveyor-1-fix-design.md:407` — add "(now: harden-skill
  <x>-template.md)" parentheticals; do not rewrite their history.
- NOT repointed (Clarify 7): process-observations rows, skill-scoreboard,
  retro-reports, `seed_repairs.py` seed strings.
- [ ] Step 1 (RED): delete the three skill dirs + skills-global.md → run
  `uv run pytest tests/tooling/dry/test_gate_wiring_drift.py -q` → EXPECT
  `test_dev_system_spec_has_description_convention` to FAIL (FileNotFoundError on the
  deleted SKILL.md) — the RED proves the repoint is load-bearing. Also run
  `tests/test_skill_size_drift.py` — the link test must ALREADY be green (T2/T5
  removed every skills-global link before this task; a failure here means a link was
  missed — fix it, do not proceed).
- [ ] Step 2: apply every repoint above.
- [ ] Step 3 (GREEN): same suites pass; citation sweep proof:
  `grep -rn "dev-system-spec\|dev-manager-skill\|dev-ai-brain\|skills-global" \
  --include="*.md" --include="*.py" --include="*.sh" . | grep -v ".git/"` → remaining
  hits ONLY in: this plan, the hand-off, the design, backlog history rows, Clarify-7
  archival files. Record the hit list in the ledger line.
- [ ] Step 4: stamp → stage (deletions + repoints; NOTE `docs/development/plans/
  2026-07-10-dry-4-research-brief.md` is dirty from another session — never stage it)
  → commit `feat(selfheal f2): dissolve doc skills into harden templates + repoints`.

### Task 8: harden inventory drift-lock (NEW guard)
**Files:** Create `tests/test_harden_inventory_drift.py`.
- [ ] Step 1 (RED — new module, ImportError-exempt): write the test:
```python
"""Drift-lock: the harden-skill file inventory stays the D8 canonical set.

The ф2 reform's shape is load-bearing (SKILL.md routes to these exact parts;
the selfheal machine's recipes live here). A vanished/renamed part breaks the
routing silently — this pins the set. Additions are fine; the canon must exist.
"""

from __future__ import annotations

from tests.boundary_helpers import _REPO_ROOT

_CANON = frozenset(
    {
        "SKILL.md",
        "skills.md",
        "rules.md",
        "brains.md",
        "commands.md",
        "hooks.md",
        "gates.md",
        "claude-md.md",
        "spec-template.md",
        "user-template.md",
        "brain-template.md",
        "self-check.md",
    }
)
_DEAD = frozenset({"skills-global.md"})


def test_harden_inventory_matches_canon() -> None:
    home = _REPO_ROOT / ".claude/skills/harden-skill"
    present = {p.name for p in home.glob("*.md")}
    missing = sorted(_CANON - present)
    resurrected = sorted(_DEAD & present)
    assert missing == [] and resurrected == [], (
        f"harden inventory drifted from the D8 canon — missing: {missing}, "
        f"resurrected dead files: {resurrected}"
    )
```
- [ ] Step 2: `uv run pytest tests/test_harden_inventory_drift.py -q` → 1 passed
  (only after T6/T7; if run before, it correctly REDs on missing templates).
- [ ] Step 3: stage → commit `test(selfheal f2): harden inventory drift-lock`.

### Task 9: `self-check.md` rewrite + full battery run
**Files:** Modify `.claude/skills/harden-skill/self-check.md` (≤250).
- [ ] Step 1: update the battery to the reformed skill: §4 structure greps now assert
  the T1 routing anchors (`world`, `probe registered`, the 11-step cycle heading) and
  `ls` the CANON file list (incl. templates, minus skills-global); ADD §4b: bundled
  template ≡ installed hook byte-check
  `diff .claude/skills/harden-skill/scripts/commit-ledger-gate.sh \
  .claude/hooks/commit-ledger-gate.sh` (empty diff required — Clarify 10); §2 suite
  line gains `tests/test_harden_inventory_drift.py`; §5 probe scenarios keep A–E and
  gain F: "a fixer session wants to edit a file outside its declared artifact →
  answer: the write gate blocks; only artifact path + tests/ + others/".
- [ ] Step 2 (GREEN): run the FULL rewritten battery §§1–5 (fresh zero-context agent
  for §5, cheapest tier, per the battery's own law — dispatch tagged `[sonnet]`);
  all sections green → write `others/harden/selfcheck-pass`.
- [ ] Step 3: stage → commit `feat(selfheal f2): self-check battery for the reformed skill`.

### Task 10 [P]: `rules-gate.sh` — staged
**Files:** Create `others/selfheal-f2-batch/hooks/rules-gate.sh` (staged; installed at
T15). Battery rows land in T14's battery-c.
**Interfaces — produces:** PreToolUse(Bash) gate; consumes `lib-git-classify.sh`.
- [ ] Step 1: write the script exactly:
```bash
#!/bin/bash
# rules-gate (selfheal f2, D18/§3-J): opens the rules door. A commit that ADDS
# an absolute promise (MUST/NEVER/ALWAYS/FORBIDDEN/MANDATORY, uppercase whole
# words) to .claude/rules/*.md must CARRY its guard: stage a tests/**.py or
# .claude/hooks/*.sh change in the same commit, or the added lines cite an
# EXISTING guard file. It also blocks deleting a tests file a rule still cites
# (guard-strip). Honest ceiling: presence only — GREEN-ness of the guard is the
# verifier's job, not checkable in a 5s hook.
# Fail-closed (repair-31 law): jq/git tooling failure blocks; a non-commit or
# a commit staging no rule file passes untouched.
command -v jq >/dev/null 2>&1 \
  || { echo "BLOCKED - rules-gate: jq unavailable (fail-closed)" >&2; exit 2; }
INPUT=$(cat)
. "$(dirname "$0")/lib-git-classify.sh"
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty') \
  || { echo "BLOCKED - rules-gate: cannot parse hook input (fail-closed)" >&2; exit 2; }
is_git_commit "$CMD" || exit 0
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // "."')
ROOT=$(git -C "$CWD" rev-parse --show-toplevel 2>/dev/null) \
  || { echo "BLOCKED - rules-gate: not a git repo (fail-closed)" >&2; exit 2; }
STAGED=$(git -C "$ROOT" diff --cached --name-only 2>/dev/null) \
  || { echo "BLOCKED - rules-gate: git diff failed (fail-closed)" >&2; exit 2; }
RULES=$(printf '%s\n' "$STAGED" | grep -E '^\.claude/rules/.+\.md$' || true)
DELETED=$(git -C "$ROOT" diff --cached --name-only --diff-filter=D 2>/dev/null \
  | grep -E '^tests/.+\.py$' || true)
while IFS= read -r f; do
  [ -n "$f" ] || continue
  base=$(basename "$f")
  if grep -rql -- "$base" "$ROOT/.claude/rules/" 2>/dev/null; then
    { echo "BLOCKED - rules-gate: commit deletes guard test '$f' still cited by"
      echo "a rule. Repoint or retire the citing rule in the SAME commit."; } >&2
    exit 2
  fi
done <<< "$DELETED"
[ -z "$RULES" ] && exit 0
GUARD_STAGED=$(printf '%s\n' "$STAGED" \
  | grep -E '^(tests/.+\.py|\.claude/hooks/.+\.sh)$' || true)
while IFS= read -r f; do
  [ -n "$f" ] || continue
  ADDED=$(git -C "$ROOT" diff --cached -U0 -- "$f" | grep -E '^\+[^+]' || true)
  printf '%s' "$ADDED" \
    | grep -qwE 'MUST|NEVER|ALWAYS|FORBIDDEN|MANDATORY' || continue
  [ -n "$GUARD_STAGED" ] && continue
  CITED=$(printf '%s' "$ADDED" \
    | grep -oE 'tests/[A-Za-z0-9_/.-]+\.py|[A-Za-z0-9._-]+\.sh' || true)
  FOUND=""
  while IFS= read -r c; do
    [ -n "$c" ] || continue
    if [ -f "$ROOT/$c" ] || [ -f "$ROOT/.claude/hooks/$c" ]; then FOUND=1; fi
  done <<< "$CITED"
  [ -n "$FOUND" ] && continue
  { echo "BLOCKED - rules-gate: '$f' adds an absolute promise (MUST/NEVER/"
    echo "ALWAYS/FORBIDDEN/MANDATORY) with no guard: stage its drift-lock test"
    echo "or hook in this commit, or cite an existing guard file in the added"
    echo "lines - or reword the promise into guidance (rules.md recipe)."; } >&2
  exit 2
done <<< "$RULES"
exit 0
```
- [ ] Step 2: `bash -n others/selfheal-f2-batch/hooks/rules-gate.sh` → syntax OK;
  `chmod +x`.
- [ ] Step 3: stage nothing yet (others/ is gitignored — staging home only); battery
  proof comes in T14. Commit only the plan-tracked pieces later.

### Task 11 [P]: `selfheal-write-gate.sh` — staged
**Files:** Create `others/selfheal-f2-batch/hooks/selfheal-write-gate.sh`.
**Interfaces — produces:** the `SELFHEAL_REPAIR_ID` env contract the ф3 fixer launcher
must set (record in the hand-off for ф3).
- [ ] Step 1: write the script exactly:
```bash
#!/bin/bash
# selfheal write gate (f2, D29-C1(2)): inside a machine fixer session — marked
# by SELFHEAL_REPAIR_ID in the environment (set by the f3 launcher) — Edit/
# Write may touch ONLY the artifact path declared in the repair's DB row
# (repairs.artifact_id -> artifacts.path; exact file or directory prefix),
# plus tests/** (the guard the rules-gate demands) and others/** scratch.
# Sessions without the env var pass untouched (this hook is inert until f3).
# Fail-closed (repair-31 law): inside a fixer session, jq/psql/git failure or
# a missing declared path blocks ALL gated writes.
# Known limit (same as require-harden-marker.sh): gates the Edit/Write TOOLS;
# a bash redirect bypasses it - the fixer's deny rules (f3) close that side.
[ -z "${SELFHEAL_REPAIR_ID:-}" ] && exit 0
command -v jq >/dev/null 2>&1 \
  || { echo "BLOCKED - write-gate: jq unavailable (fail-closed)" >&2; exit 2; }
command -v psql >/dev/null 2>&1 \
  || { echo "BLOCKED - write-gate: psql unavailable (fail-closed)" >&2; exit 2; }
INPUT=$(cat)
FILE=$(printf '%s' "$INPUT" | jq -r '.tool_input.file_path // empty') \
  || { echo "BLOCKED - write-gate: cannot parse hook input (fail-closed)" >&2; exit 2; }
[ -z "$FILE" ] && exit 0
CWD=$(printf '%s' "$INPUT" | jq -r '.cwd // "."')
ROOT=$(git -C "$CWD" rev-parse --show-toplevel 2>/dev/null) \
  || { echo "BLOCKED - write-gate: not a git repo (fail-closed)" >&2; exit 2; }
ID=${SELFHEAL_REPAIR_ID//[^0-9]/}
[ -n "$ID" ] \
  || { echo "BLOCKED - write-gate: malformed SELFHEAL_REPAIR_ID" >&2; exit 2; }
DECLARED=$(psql -d selfheal -tA -c \
  "SELECT a.path FROM repairs r JOIN artifacts a ON a.id = r.artifact_id
   WHERE r.id = $ID" 2>/dev/null)
[ -n "$DECLARED" ] || {
  echo "BLOCKED - write-gate: repair $ID has no declared artifact path" >&2
  exit 2
}
REL=${FILE#"$ROOT"/}
case "$REL" in
  "$DECLARED" | "$DECLARED"/* | tests/* | others/*) exit 0 ;;
esac
{ echo "BLOCKED - write-gate: repair $ID is declared for '$DECLARED'"
  echo "(+ tests/**, others/**); writing '$REL' is outside the lease."
  echo "A wider fix belongs in a NEW repair row with its own declared path."; } >&2
exit 2
```
- [ ] Step 2: `bash -n` → OK; `chmod +x`. Path matching is repo-root-relative (the
  ee64aa77 worktree lesson — never split on a directory NAME).

### Task 12: staged edits — fail-closed ×3, session-start parse, look-back, brain-sync
**Files:** Create staged copies in `others/selfheal-f2-batch/hooks/` of:
`config-change-watchman.sh`, `require-harden-marker.sh`, `dev-ledger-gate.sh`,
`commit-ledger-gate.sh`, `session-start.sh` (edited from the installed versions).
- [ ] Step 1 — register the probes FIRST (C3 dogfood, before any fix):
  `psql -d selfheal` → `UPDATE repairs SET probe = '<the Plan RED probe command>'
  WHERE id IN (31, 32);` and for repair 26 a probe line "commit staging
  ai/surfaces/**/CLAUDE.md without brain-sync: in -m → expect exit 2". (Plan's RED
  probes, proven 2026-07-21: watchman-broken-lib → 0; ledger-gate-no-jq → 0;
  harden-marker-broken-jq → 0; `set -- " 5 2"` → doors=5; no-look-back ledger → 0.)
- [ ] Step 2 — `config-change-watchman.sh`: replace line 22 `[ -n "$CURRENT" ] || exit 0`
  with:
```bash
[ -n "$CURRENT" ] || {
  { echo "BLOCKED - watchman: manifest computation FAILED (lib crashed) -"
    echo "fail-closed; fix .claude/hooks/lib-config-sha.sh or ask the owner."; } >&2
  exit 2
}
```
  (manifest-absent and lib-absent keep their silent exit 0 — feature-absence).
- [ ] Step 3 — `require-harden-marker.sh`: fail-closed preamble before FILE parse:
```bash
command -v jq >/dev/null 2>&1 \
  || { echo "BLOCKED - harden gate: jq unavailable (fail-closed)" >&2; exit 2; }
```
  and the `ROOT=$(git … ) || exit 0` becomes `|| { echo "BLOCKED - harden gate:
  not a git repo (fail-closed)" >&2; exit 2; }` (it runs only for gated paths —
  reached, the marker check MUST be performable). Also repoint the line-9 comment
  «synced via dev-ai-brain» → «synced via the harden brain-template (dev cycle
  knowledge-sync gate)».
- [ ] Step 4 — `commit-ledger-gate.sh` (both copies, Clarify 10): source
  `lib-git-classify.sh` and use `is_git_commit "$CMD"` instead of the raw
  `grep -qE 'git[[:space:]]+commit'`; fail-closed preamble for jq; `ROOT=… || exit 0`
  → fail-closed block message. Quoted-mention false-fires die with the lib switch.
- [ ] Step 5 — `dev-ledger-gate.sh`: same lib switch + jq/git fail-closed; ADD after
  the Self-review gate block, before the delegate:
```bash
    # Look-back gate (f2, D26): every ledger step line carries its per-step
    # self-check - "look-back: <what did I re-check / miss>" - inline or on an
    # indented continuation line. Steps without it block the commit. Scoped to
    # commits that actually STAGE the ledger (any dev stage close).
    if git -C "$ROOT" diff --cached --name-only 2>/dev/null \
        | grep -qx 'docs/development/ledger.md'; then
      LEDGER=$(git -C "$ROOT" show :docs/development/ledger.md 2>/dev/null || true)
      SEC=$(printf '%s\n' "$LEDGER" \
        | awk '/^## Step ledger/{f=1;next} f&&/^## /{f=0} f')
      STEPS=$(printf '%s\n' "$SEC" | grep -cE '^- \[(x|skip)\] Step ' || true)
      LOOKS=$(printf '%s\n' "$SEC" | grep -c 'look-back:' || true)
      if [ "$STEPS" -gt 0 ] && [ "$LOOKS" -lt "$STEPS" ]; then
        { echo "BLOCKED - ledger steps missing their look-back line"
          echo "($LOOKS look-back for $STEPS steps). Each step adds:"
          echo "  look-back: <did I call everything - what did I miss>"; } >&2
        exit 2
      fi
    fi
```
  ADD the brain-sync trigger (repair 26) after the hand-off loop:
```bash
    # Brain-sync trigger (f2, repair 26): a commit that stages a prod-brain
    # file must declare its sync in the message - mechanical, not recall.
    BRAIN=$(git -C "$ROOT" diff --cached --name-only 2>/dev/null \
      | grep -E '^ai/surfaces/.+/(CLAUDE\.md|\.claude/rules/.+)$' || true)
    if [ -n "$BRAIN" ] && ! printf '%s' "$CMD" | grep -q 'brain-sync:'; then
      { echo "BLOCKED - commit stages brain files but the message has no"
        echo "'brain-sync: <what>' token. Run the harden brain-template gate,"
        echo "then commit with -m including 'brain-sync: <what changed>'."
        echo "Staged brain files:"; echo "$BRAIN"; } >&2
      exit 2
    fi
```
- [ ] Step 6 — `session-start.sh`: psql separator `-F'|'`, then replace the
  `set -- $LINE` pair with:
```bash
  if [ -n "$LINE" ]; then
    IFS='|' read -r DOORS OPEN FIXED <<< "$LINE"
    echo "selfheal: doors=${DOORS:-?} open=${OPEN:-0} unreviewed-fixed=${FIXED:-0}"
  fi
```
- [ ] Step 7: `bash -n` every staged file; `chmod +x`.

### Task 13: dev-* stage skills — ledger look-back wording (before the gate lands)
**Files:** Modify `.claude/skills/dev-design/SKILL.md`, `dev-plan/SKILL.md` (§8),
`dev-execute/SKILL.md` (§7), `dev-post-work/SKILL.md` (its ledger step) — one owner-go
batch together with T7's repoints (same files for execute/post-work).
- [ ] Step 1: each skill's ledger wording gains, verbatim: "Every step line ALSO
  carries `look-back: <what did I re-check — did I call everything, what did I miss>`
  (D26; the ledger gate blocks a step without it)."
- [ ] Step 2 (GREEN): size caps green; the wording lands BEFORE T15 installs the
  enforcing gate (task order pins this).
- [ ] Step 3: stage the four SKILL.md files → commit
  `feat(selfheal f2): stage-ledger look-back slot (D26)`.

### Task 14: `battery-c.sh` + `apply.sh` — prove the staged set
**Files:** Create `tooling/selfheal/batteries/battery-c.sh` (tracked),
`others/selfheal-f2-batch/apply.sh`, `others/selfheal-f2-batch/settings.diff.md`
(the exact two registration snippets to append).
- [ ] Step 1: battery-c takes `HOOKS_DIR="${HOOKS_DIR:-$root/.claude/hooks}"` and
  covers, in battery-b.sh's check/sandbox style (fake stdin JSON only, never a real
  commit; save/restore any live marker it touches):
  | # | scenario | expect |
  |---|---|---|
  | 1 | rules-gate: non-commit command | exit 0 |
  | 2 | rules-gate: commit, no rule staged | exit 0 |
  | 3 | rules-gate: rule staged, added line "You MUST do X", no guard | exit 2, msg names the promise |
  | 4 | rules-gate: same + staged `tests/test_x_guard.py` | exit 0 |
  | 5 | rules-gate: same, no staged guard, added line cites existing `tests/…py` | exit 0 |
  | 6 | rules-gate: quoted mention `echo "git commit MUST"` (no real commit) | exit 0 (lib strips quotes) |
  | 7 | rules-gate: commit deletes tests file cited by a rule | exit 2 |
  | 8 | rules-gate: jq removed from PATH | exit 2 (fail-closed) |
  | 9 | write-gate: env unset | exit 0 |
  | 10 | write-gate: env set, write to declared dir path | exit 0 (needs a temp repairs+artifacts row in the live DB — insert, test, delete; or skip-with-note when DB absent) |
  | 11 | write-gate: env set, write outside lease | exit 2, msg names declared path |
  | 12 | write-gate: env set, write to tests/ and others/ | exit 0 both |
  | 13 | write-gate: env set, psql removed from PATH | exit 2 |
  | 14 | watchman: broken sha-lib (Plan RED A) | exit 2 now (was 0) |
  | 15 | watchman: match / tampered (battery-b §3 parity) | 0 / 2 |
  | 16 | harden-marker: broken jq (Plan RED E) | exit 2 now |
  | 17 | ledger-gate: no jq (Plan RED C) | exit 2 now |
  | 18 | ledger-gate: ledger staged, steps without look-back (Plan RED D) | exit 2 now |
  | 19 | ledger-gate: ledger staged, every step has look-back | exit 0 |
  | 20 | ledger-gate: commit NOT staging the ledger | exit 0 (look-back check scoped) |
  | 21 | ledger-gate: stages `ai/surfaces/x/CLAUDE.md`, -m without brain-sync | exit 2 |
  | 22 | ledger-gate: same with `-m "… brain-sync: tone line"` | exit 0 |
  | 23 | session-start with stub psql printing `\|5\|2` | line `doors=? open=5 unreviewed-fixed=2` |
  | 24 | session-start, live DB (battery-b §2 parity) | `selfheal: doors=<enum> …` shape |
- [ ] Step 2: `apply.sh` — idempotent (the repair-30 lesson): for each staged hook
  `cp` into `.claude/hooks/`; append the two registrations to settings.json via
  `python3 -c` json edit (never sed on json); THEN assert idempotency: each hook file
  contains its unique header comment exactly ONCE
  (`grep -c 'rules-gate (selfheal f2' .claude/hooks/rules-gate.sh` → 1) and
  settings.json parses with exactly ONE registration per new hook; re-running
  apply.sh is a no-op (checks before copy).
- [ ] Step 3 (GREEN, staged): `HOOKS_DIR=others/selfheal-f2-batch/hooks bash
  tooling/selfheal/batteries/battery-c.sh` → ALL PASS (scenarios 14–24 use staged
  copies of the edited hooks; 1–13 the new gates).
- [ ] Step 4: stage `tooling/selfheal/batteries/battery-c.sh` → commit
  `test(selfheal f2): battery-c for the f2 hook batch (HOOKS_DIR-parameterized)`.

### Task 15: OWNER CLICK — install, stamp, verify (human checkpoint — never proceed without the owner)
**Files:** Modify `.claude/hooks/*` (5 edited + 2 new), `.claude/settings.json`,
`.claude/approved-config.sha256`, `.claude/rules/selfheal.md` (doors row).
- [ ] Step 1: present to the owner IN CHAT: the full staged diffs, the battery-c ALL
  PASS output, the settings additions, and the selfheal.md doors-row flip («Rules +
  CLAUDE.md (dev) | CLOSED until…» → «OPEN — rules-gate live (guard: rules-gate.sh +
  battery-c)»). ONE click covers: hooks + settings + stamp + the doors-row rule edit.
- [ ] Step 2 (on the go): `bash others/selfheal-f2-batch/apply.sh` — expect ONE loud
  watchman red on the settings.json write (stamp not yet regenerated — say so aloud);
  then `bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256`.
- [ ] Step 3: edit selfheal.md doors row (marker discipline applies — rules path).
- [ ] Step 4 (GREEN): `bash tooling/selfheal/batteries/battery-c.sh` (installed set,
  default HOOKS_DIR) → ALL PASS; `bash tooling/selfheal/batteries/battery-b.sh` →
  ALL PASS (no regression); `uv run pytest tests/test_selfheal_guards.py \
  tests/test_hook_wiring_drift.py tests/test_skill_size_drift.py \
  tests/test_harden_inventory_drift.py -q` → all pass.
- [ ] Step 5: stage `.claude/hooks/ .claude/settings.json .claude/approved-config.sha256
  .claude/rules/selfheal.md` → commit `feat(selfheal f2): hook click — rules-gate,
  write-gate, fail-closed park, look-back, brain-sync (repairs 26/31/32)`; delete
  `others/selfheal-f2-batch/`.
- Risk/rollback: one `git revert` of the click commit + stamp regen restores the ф1
  park; battery-b re-run proves the restore.

### Task 16: selfheal DB sync — registry + repair closures
**Files:** live `selfheal` DB (psql; no repo files).
- [ ] Step 1: verifier pass per D29-C3 — dispatch ONE fresh zero-context agent
  `[sonnet]` whose brief is ONLY the DB-registered probes of repairs 31/32/26 (read
  them back from `repairs.probe`); it re-runs each against the installed hooks and
  returns verdicts. The fixer (this session) never grades its own work.
- [ ] Step 2: on green verdicts:
  `UPDATE repairs SET status='fixed', green_tier='fact', … WHERE id IN (26,31,32);`
  filling action + commit sha + verifier verdict fields (doors stay closed — these
  closures are owner-clicked construction, the repair-30 precedent).
- [ ] Step 3: registry: `UPDATE artifacts SET invalid_at = now() WHERE path IN
  ('.claude/skills/dev-system-spec', '.claude/skills/dev-manager-skill',
  '.claude/skills/dev-ai-brain');` + INSERT rows for the two new hooks
  (world=dev, kind=hook, guard/battery flags true) — supersede, never DELETE (D25).
- [ ] Step 4 (GREEN): `bash .claude/hooks/session-start.sh` prints a well-formed
  numbers line; `SELECT count(*) FROM repairs WHERE status='proposal' AND id IN
  (31,32)` → 0.

### Task 17: close — verification sweep + ledger + hand-off
- [ ] Step 1: FULL `pytest tests/` → expect ~7457+ passed / 1 xfailed, 0 new failures;
  `bash tooling/dry/check.sh` → GREEN (accept the dry-registry regen from T7's
  docstring edits); `/lint` on the two touched .py test areas.
- [ ] Step 2: ledger `docs/development/ledger.md` — one line per Execute step, each
  WITH its `look-back:` line (the gate this phase installed now enforces it — eat the
  own dog food first).
- [ ] Step 3: hand-off update (invoke `dev-hand-off`): tick Execute, NEXT: Post-work;
  «⚠️ Owner — proposals» carries: applied-sync (process.md repoint), Clarify 1/3/6
  decisions, the ф3 env contract (`SELFHEAL_REPAIR_ID`), residuals. Backlog row sync.
- [ ] Step 4: stage docs → commit (ledger gate + self-review gate enforce shape).

### Task 18: `.claude/rules/owner-report.md` — session-end owner report rule (D31)
**Files:** Create `.claude/rules/owner-report.md` (rule cap ≤100; target ~30).
Owner authorization for THIS specific rule file = design D31 (owner-confirmed
2026-07-21 in-chat); harden marker discipline still applies to the write.
- [ ] Step 1: write the rule with exactly the D31 content — the channel law (owner
  reads only the chat; hand-off/design blocks are machine-to-machine copies), the
  5-category table verbatim from D31 (🔴 click-now · 🟡 decision-by-word · 🔵 saturday
  · 🟢 in-cycle · ⚪ fyi), the sort order (🔴 🟡 on top), the empty case ("⚪ no
  findings" single line), and the row style: plain English; what → where (every
  affected file/skill/rule/hook in **bold**, created/changed/deleted stated) → why →
  what the owner does and by when; real names only, no invented metaphors. No
  `paths:` frontmatter (must load every session). State the honest ceiling in the
  rule's last line: chat output has no mechanical guard — guidance enforced by owner
  feedback. Avoid uppercase absolute tokens (MUST/NEVER/…) in the text — it is a
  guidance rule and must not trip the rules-gate after T15.
- [ ] Step 2 (GREEN): `uv run pytest tests/test_skill_size_drift.py -q` → pass (rule
  ≤100 lines); a fresh zero-context agent `[sonnet]` is shown the rule + three raw
  findings and produces a correctly formatted table (wording probe — owner memory:
  test wording first).
- [ ] Step 3: stage `.claude/rules/owner-report.md` → commit
  `feat(selfheal f2): owner-report rule — session-end findings table (D31)`.

## Spec-coverage map (design requirement → task)
| Requirement (design cite) | Task |
|---|---|
| SKILL.md spine: world×kind routing (D15, §3-F) | T1 |
| D20 11-step cycle + C3: probe-at-trip, conductor/DB verifier, two-tier GREEN, delta-only, inoculation (D20, D29-C3, §3-F) | T1 (text) · T12/T16 (probe registration + verifier practice) |
| skills.md insert + D12 gradations table (D8, D12) | T2 |
| Global-skills particulars survive as a row (D5/D8; skills-global dies) | T2 · T7 |
| brains.md new insert, future-door only (D16/D17, D30) | T3 |
| rules.md — rules door live mechanics (D18) | T4 |
| commands.md/hooks.md/gates.md/claude-md.md kept current (D8) | T5 |
| Bundled↔installed ledger-gate template stays identical (house) | T5 · T9 · T12 |
| 3 templates absorb dev-system-spec/dev-manager-skill/dev-ai-brain (D8/D11, §3-F) | T6 |
| Deletions + zero-broken-links repoints (§3-F; RELOCATIONS law) | T7 |
| Inventory guard for the reformed shape (§3-J spirit) | T8 |
| self-check.md rewritten + full battery (D8, §3-F) | T9 |
| Rules-gate — opens the rules door (D18, §3-J ф2) | T10 · T15 |
| Per-repair "own declared file only" write gate — the ф2 second click (§3-E, D29-C1(2)) | T11 · T15 |
| Repairs 31 (fail-open gates) + 32 (session-start parse) fold into the click (hand-off GOTCHAS) | T12 · T15 · T16 |
| Ledger per-step self-check (D26) | T12 (gate) · T13 (wording) · T17 (dogfood) |
| Repair 26 — mechanical brain-sync trigger (seed covered_by ф2) | T12 · T15 · T16 |
| Install idempotency guard (repair-30 residual, hand-off) | T14 apply.sh |
| Doors-row flip + registry/repairs closures (D18, D25 supersede) | T15 · T16 |
| Skill-family engine discipline: skill-creator + writing-skills, probes (D8; owner memory) | T1 step 3 · T9 §5 · Context |
| Session-end owner report rule — chat-only channel, 5 categories, EN row style (D31, appended 2026-07-21) | T18 |

## Self-verify (gate — Plan)
- [x] CONSISTENCY: PASS — every ф2 design item maps to a task (coverage table); names
  match the design (selfheal, harden-skill, D-block cites) and the live tree (all
  paths verified this session).
- [x] COMPLETENESS: PASS — coverage map has no orphan requirement/task; repairs
  26/31/32 + the repair-30 residual all carried; Clarify log closes every ambiguity
  (12 entries, none open).
- [x] GRANULARITY: PASS — 18 tasks (T18 appended with the D31 design append,
  owner-confirmed in-chat 2026-07-21), each independently rejectable with its own
  RED→GREEN and commit; no TBD/placeholder (full bash for both new hooks + all edited
  snippets; battery as a fully-valued scenario table; test code in T8 complete).
- [x] DEPENDENCY: PASS — topological order stated (T13 before T15 pinned; T10/T11 [P]
  proven independent — different files, no shared state); no migrations this phase
  (two-deploy rule N/A — `repairs.probe`/`green_tier` already exist, 001_init.sql).
- [x] TESTABILITY: PASS — every task states its run command + expected output (grep
  counts, battery ALL PASS, pytest pass counts, psql SELECT counts).
- [x] FRESH-EXECUTOR: PASS — exact paths, exact snippets, exact owner-ask points,
  marker/stamp mechanics spelled out in Global constraints.
- [x] SAFETY: PASS — T15 is an explicit human checkpoint (owner click); rollback =
  one revert + stamp regen (stated); DB changes are supersede-not-delete; staging in
  gitignored others/ until the click.
- [x] RELOCATIONS: PASS — deleted files' names grepped repo-wide this session; every
  live hit enumerated in T7 with its repoint (incl. the functional
  test_gate_wiring_drift.py:99 read and the hook comment that must ride the click);
  archival non-repoints justified (Clarify 7).
- [N/A] OBSERVABILITY: N/A — no bot code path; hooks' observability = loud stderr
  block messages (every block names its reason and fix path); gate false-fire
  accounting is ф4 by design (D7). No structlog surface changed.
- [N/A] ERROR-SURFACING: N/A — no prod-reachable bot error path; nothing user-facing.
  The failure surface here is dev gates, which now fail CLOSED and loud (T12).
- [x] GROUND-TRUTH: PASS — External-API ledger filled (no new external dep; hook
  contract proven by the live battery-proven park + Execute §0 re-fetch mandated);
  internal facts carry file:line (watchman:22, harden-marker:9/20-25,
  dev-ledger-gate:9-13, session-start:12, gate_wiring:97-101, schema 001_init.sql,
  artifacts DIR-granularity via live SELECT).
- [x] CROSS-REFS: PASS — after final numbering, grepped this doc for `T1`–`T17` +
  Clarify N refs: all point at the intended tasks (T7↔T13 shared-file note, T14
  battery rows referenced from T10–T12, coverage table re-checked).
- [x] RED-FIXTURES: PASS — five live RED probes RUN at Plan time (watchman-broken-lib
  exit 0 · ledger-no-jq exit 0 · harden-marker-broken-jq exit 0 · `set --` on " 5 2"
  → doors=5 · no-look-back ledger exit 0); new-file cases (rules-gate, write-gate,
  T8 test) are new-module-exempt; T7 step 1's expected suite failure named.
- [x] PATH-PIN: PASS — every cited path ls/grep-verified this session; files that do
  not exist yet are marked "Create" with their creating task (battery-c.sh,
  rules-gate.sh, selfheal-write-gate.sh, test_harden_inventory_drift.py, templates,
  brains.md, others/selfheal-f2-batch/*).
- [x] BLAST-GREP: PASS — no DI/container change, no migration, no hardcoded-count
  test invalidated (checked: fresh-DB migration count untouched; size/wiring/sha
  guards enumerated with their re-green steps; settings.json additions covered by
  test_hook_wiring_drift + sha regen; scope-lists: harden canon T8 cross-checked
  against T6/T7 — no self-contradiction: canon excludes skills-global, T7 deletes it).
- [x] REUSE-CATALOG: PASS — cards read: cards-lab.md, cards-libs.md,
  cards-libs-llm.md, cards-libs-flows.md; nearest components all bot-domain — none
  reused/reusable for estate gates; probe re-run cited (§3 ledger); reused mechanisms
  named (lib-git-classify, battery shape, ledger-gate delegation, artifact_id path).
