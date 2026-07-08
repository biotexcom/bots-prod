# tooling-dry — design

**Seed (READ FIRST):** `docs/development/plans/2026-07-08-dry-tooling-design.md` — the owner-agreed,
refuter-audited concept. EVERY decision marked **LOCKED** there is owner-confirmed and is NOT
re-litigated here. This design resolves the concept's §8 tails with evidence (spikes under
`others/spike-dry/`, run 2026-07-08) and turns the concept into buildable changes.

## 1. Problem

Concept §1 in full. One-line restatement: knowledge "we now write this ONLY via helper X" dies at
`/clear`; missed duplicates stay unmigrated; old patterns get reintroduced; reusable components are
rediscovered by luck. The mechanism = 6 parts (blacklist rules · catalog skill · generated registry ·
scaling ladder · dev-skill gates · clone radar) under `tooling/dry/`.

**Drivers:** zero-recall operation (everything fires inside the normal stages via gates/locks, not
memory) · false-negative insurance (canary, CWD pin, FN corpora) · no rotting backlog (in-flow first,
do-or-drop) · baseline+ratchet adoption (old debt never blocks, new debt never legalized).
**Success:** Post-work of any later phase mechanically reports unmigrated sites / new 3rd copies /
stale cards; Design/Plan sessions cite the catalog before proposing new code.
**Out of scope:** SELFOPT/night anything (owner scope guard); `edit-rights-governance` (own project);
prod image (dev-only, `.dockerignore`).

## 2. Decision — §8 tail resolutions (the approach itself is LOCKED in the concept)

All web/prior-art research was done at concept stage (7 agents, verdicts in seed §5). This phase's
Discover = full repo reading + 3 runnable spikes. Spike artifacts: `others/spike-dry/` (git-ignored;
results cited inline below as EVIDENCE). External facts verified live this session: ast-grep 0.44.1
via `uvx --from ast-grep-cli` · jscpd 5.0.12 via `npx -y` (Node v22.22.1 on LAB) · grimp 3.15 via
`uv run --with grimp` · Ponytail = github.com/DietrichGebert/ponytail (exists, 77.8k★, 7-rung
reuse ladder — WebFetch 2026-07-08).

| # | §8 tail | Decision | Why / evidence |
|---|---|---|---|
| 1 | part-5 diff texts | Written in full in §4.8; applied by PHASE dry-2's Execute (owner-authorized 2026-07-08, standing — no per-edit ask; see §3 Phasing) | owner 2026-07-08: part 5 = its own phase with exact texts fixed in the design |
| 2 | Plan ledger line: hook vs prose | BOTH — prose step in `dev-plan` §3 + one-word hook diff: `REUSE-CATALOG` added to `REQUIRED_GATES` in `.claude/hooks/require-selfverify.sh` | the hook already enforces a keyword list (`require-selfverify.sh:10`) — cheapest possible enforcement, proven mechanism |
| 3 | `apps/*/common/` card-lock softness | WARNING (report-only section in the generated registry, pytest lock does NOT fail) | 2 pilot cards vs whole-repo coverage; libs/ lock-2 is already staged (shrink-only allowlist) — common/ gets the same treatment one notch softer; revisit when card corpus matures |
| 4 | file-length cap | ADOPT: drift-lock, cap 1000 lines (pylint C0302 default), shrink-only allowlist seeded with today's 2 violators | `wc -l` sweep 2026-07-08: `apps/potential/mcp_producer_tools.py` 1169, `apps/lab/services/lab_intake_service.py` 1055; next is 963 < cap. ruff has no such rule (ruff#970) |
| 5 | jscpd `mode` | `weak` (skip comments) | house style mandates rich per-site comments → identical code with different comments is still a dupe. Spike: mild 85 / weak 86 / strict 188 clones — volume unchanged, comment-blindness removed |
| 6 | jscpd install/pin channel | `npx -y jscpd@5.0.12` pinned INSIDE the checked-in gate wrapper; no `package.json` | Node v22.22.1 + npm 9.2.0 already on LAB; a one-tool npm lockfile ecosystem is dead weight; the version string lives in ONE place (the wrapper) |
| 7 | jscpd first-party `dry-refactoring` agent skill + AI reporter | SKIP both | auto-refactoring bypasses our triage model (rule of three, wrong-abstraction tripwire, own-commit discipline); JSON reporter feeds the gate script; revisit only on evidence |
| 8 | card format template | §4.7 (name = registry key · Use when · Extension points · «НЕ для / do not merge with» · one example) | closes concept part-2 tail; hand/script boundary already LOCKED |
| 9 | «public libs module» + ladder-level enum | public = every `libs/**/*.py` module except `_`-prefixed names and the explicit exclusion list (`libs/dev/**` — dev-only redis hooks); enum = `feature \| common \| libs` (PLACE axis) | `libs/` = 19 packages / 114 modules (find sweep 2026-07-08); `libs/dev/` contains only `redis_hooks.py` |
| 10 | registry one-liner source | `ast.get_docstring(module)` first line; missing → literal `(no docstring)` — never red | hand-writing into a generated file is banned by its own header; a docstring wave is NOT this phase's job |
| 11 | month-clock storage for do-or-drop | inline date in the backlog `### dry` row: `добавлено YYYY-MM-DD`; Post-work sweep compares against today | hand-offs are ephemeral; backlog rows are the one surviving accumulator |
| 12 | pairs→classes gate script home + tests | `tooling/dry/jscpd/gate.py`; tests `tests/tooling/dry/` | mirrors-source convention (testing.md §17); grouping algorithm CORRECTED by spike — §4.3 |
| 13 | import-linter part/home | NOT ADOPTED | cross-project boundaries are already drift-locked by `tests/boundary_helpers.py` (project set derived from disk, positive control `tests/test_boundary_helpers.py`) — a second contract system for the same invariant is a DRY violation inside the DRY mechanism. grimp is used DIRECTLY by the registry. Revisit only if intra-libs layering contracts are ever wanted (YAGNI) |
| 14 | CI/pre-commit for the scan (concept §4.4 "decide at Design") | NO — Post-work gate only | no CI test job exists today (dev-setup.md); the canary + CWD-pinned wrapper already convert silent-FN classes into loud failures; pre-commit would add latency to every commit for a scan that only changes at phase boundaries |
| 15 | dev-post-work step insertion | new step 3 «dry gate», full renumbered list in §4.8.4 | dry findings may produce fixes → they must land BEFORE `/test-quality`·`/audit`·review so later gates validate them |

## 3. Changes — overview

**Phasing (owner 2026-07-08):** this design ships as TWO phases, each with its own
Plan → Execute → Post-work.
- **Phase dry-1 — the mechanism:** changes 1–9 + 11–12. Touches NO dev-* skill and no hook.
- **Phase dry-2 — the gates (concept part 5):** change 10. Its Execute APPLIES the §4.8 diff
  texts to the four dev-* skills and `require-selfverify.sh` — the owner AUTHORIZED these
  specific edits on 2026-07-08 («да, я разрешаю править, чтобы не спрашивал») as a standing
  authorization scoped to the §4.8 texts; no per-edit re-ask. Then the LOCKED rollout pipeline
  (skill-creator → `/harden-skill` per modified skill) + a gate-canary acceptance (prove the new
  gates actually fire: a plan missing REUSE-CATALOG is blocked by the hook; dev-post-work's step
  3 runs `check.sh`). ORDER IS HARD: dry-2 only AFTER dry-1 — the gates reference the `dry`
  skill, the registry and `check.sh`, all built by dry-1.

| № | Change | Files |
|---|---|---|
| 1 | Folder skeleton + README + `.dockerignore` line | `tooling/dry/README.md`, `.dockerignore` (owner-governed? NO — `.dockerignore` is not in the owner-governed list; editable) |
| 2 | ast-grep: dev-dep + root config + canary + wrapper | `pyproject.toml` (`ast-grep-cli` dev pin), `tooling/dry/ast-grep/{sgconfig.yml,RULE_TEMPLATE.md,canary/canary_fixture.py,rules/dry-canary.yml}` |
| 3 | Pilot rules + rule-tests (fix-2a extractions) | `tooling/dry/ast-grep/rules/{use-card-ops-edit-card-caption.yml,ban-dynamic-internal-import.yml}` + `rule-tests/*`; migration of the 1 live hit (`apps/lab/services/send_service.py:362`) |
| 4 | jscpd gate: pinned run + pairs→classes + baseline + ratchet | `tooling/dry/jscpd/{config.json,gate.py}`, `tooling/dry/baseline.json` (generated once, committed) |
| 5 | Registry generator + output + 4 drift-locks | `tooling/dry/registry/{build_registry.py,config.py}`, `docs/system/dry-registry.md` (generated), `tests/tooling/dry/test_registry_drift.py` |
| 6 | SIZE axis: ruff C901/PLR enablement + `--add-noqa` wave + noqa ratchet + file-length lock | `pyproject.toml`, `tests/tooling/dry/test_size_ratchets.py` |
| 7 | `@deprecated` layer: mypy error code | `pyproject.toml` (`enable_error_code = ["deprecated"]`) |
| 8 | The ONE gate entry point (Post-work step) | `tooling/dry/check.sh` |
| 9 | `dry` skill born via skill-creator + 3 pilot cards + immediate `/harden-skill` | `.claude/skills/dry/SKILL.md` (autonomous per CLAUDE.md exception 3) |
| 10 | **PHASE dry-2** — apply the part-5 diffs (dev-design/dev-plan/dev-execute/dev-post-work + hook one-worder) + rollout pipeline + gate-canary acceptance | §4.8 texts; owner-authorized 2026-07-08 — dry-2's Execute applies them directly (see Phasing note above) |
| 11 | Backlog `### dry` section (машинные кандидаты) protocol | `docs/development/backlog.md` (section added when first candidate lands) |
| 12 | Tests for gate.py + build_registry.py | `tests/tooling/dry/` |

## 4. Detail

### 4.1 Folders & README
Layout exactly per concept §3 (LOCKED) plus the homes decided here:
```
tooling/
└── dry/
    ├── README.md               # what this is + the tooling/ scaling rule (1 mechanism = 1 folder)
    ├── check.sh                # THE gate entry point (§4.10) — the only thing Post-work calls
    ├── baseline.json           # jscpd debt snapshot (fingerprints, §4.3) — committed, ratcheted
    ├── ast-grep/
    │   ├── sgconfig.yml        # ruleDirs: [rules]; testConfigs: [{testDir: rule-tests}]
    │   ├── RULE_TEMPLATE.md    # FN-trap checklist (§4.2)
    │   ├── canary/canary_fixture.py   # TRACKED (spike: gitignored dirs are NOT walked — others/ fixture was silently skipped)
    │   ├── rules/              # 1 YAML = 1 «старое → новое» decision (+ dry-canary.yml)
    │   └── rule-tests/         # 1 test file per rule
    ├── jscpd/
    │   ├── config.json         # detection knobs ONLY — see the path trap in §4.3
    │   └── gate.py             # pairs→classes + baseline + ratchet (§4.3)
    └── registry/
        ├── config.py           # zones + exclusion list with reasons (§4.4)
        └── build_registry.py   # grimp generator → docs/system/dry-registry.md
```
`.dockerignore` gets a `tooling` line (dev-only). `tests/tooling/dry/` mirrors the scripts.
`tooling/` packages carry `__init__.py` so tests can import them; the exact import mechanism
(rootdir on sys.path vs direct module load) is a Plan-time detail — both work under
`--import-mode=importlib`.

### 4.2 ast-grep (part 1)
- **Install:** `uv add --dev ast-grep-cli` pinned `>=0.44.1` (PyPI, MIT; verified installable —
  spike ran 0.44.1 via uvx). The CLI binary name used in scripts: `ast-grep` (found via
  `uv run ast-grep`). NOTE: `/usr/bin/sg` on LAB is util-linux's setgroups tool, NOT ast-grep —
  scripts MUST NOT call bare `sg`.
- **Config:** as in §4.1. All paths in `sgconfig.yml` resolve relative to the file itself
  (verified: `ast-grep test -c` found rules + tests from any CWD).
- **CWD pin (EMPIRICAL, reproduced 2026-07-08):** rule-level `files:` globs resolve against the
  scan CWD, NOT the config dir. Spike: same scan from `/root` with absolute `-c` and target
  `/root/clinic-bot` → **0 hits, exit 0** (silent false negative); from repo root → 1 hit, exit 1.
  → `check.sh` starts with `cd "$(git rev-parse --show-toplevel)"`.
- **Severity (EMPIRICAL):** `severity: warning` hit → exit **0**; `severity: error` hit → exit
  **non-zero**. Every blacklist rule ships `severity: error` (a warning rule = forever-green gate).
- **Canary (EMPIRICAL; spec corrected by refuter):** the canary fixture MUST live in a tracked
  dir: ast-grep's walker respects `.gitignore` (spike: fixture under `others/` was skipped;
  passing the file as an explicit arg scans it, but the gate scans the tree). Canary rule
  `dry-canary` matches `dry_canary_marker($$$ARGS)` in
  `tooling/dry/ast-grep/canary/canary_fixture.py`. The canary is the ONE deliberate exception to
  the `severity: error` mandate: it is `severity: warning` (an error-severity canary would exit-1
  every clean scan and `set -e` would kill `check.sh` before the check) and it MUST carry
  `files: [tooling/dry/ast-grep/canary/**]` (an unglobbed canary would match from any CWD and
  stop detecting the wrong-CWD failure class). `check.sh` verifies it by GREPPING the scan output
  for the `dry-canary` id (never by exit code); absence = broken harness, never «clean repo».
- **Rule tests:** standard invocation `ast-grep test -c tooling/dry/ast-grep/sgconfig.yml
  --skip-snapshot-tests`. EMPIRICAL: plain `ast-grep test` is snapshot-based and fails with
  `[Wrong] No baseline found` until snapshots are generated/committed; `--skip-snapshot-tests`
  still checks valid/invalid matching, still reports the **`[Missing]`** FN class (reproduced:
  a no-`await` snippet → `[Missing]`, exit 4) and avoids snapshot churn in git. `invalid:`
  corpus comes from the REAL extraction diff (concept §4.3).
- **RULE_TEMPLATE.md checklist:** (a) both call shapes `f()` / `$X.f()` via `any:` (the spike's
  `[Missing]` case was exactly the bare-name shape); (b) relational rules: consider `stopBy: end`;
  (c) `files:` scope + `ignores:` for the legal site(s); (d) `severity: error` mandatory
  (sole exception: the `dry-canary` rule — warning by design, see Canary above);
  (e) ripgrep cross-audit — raw-text count vs rule hits, every difference explained.
- **Pilot rule 1** `use-card-ops-edit-card-caption` (concept §4.2 verbatim). LIVE FINDING: the rule
  already has exactly ONE real hit today — `apps/lab/services/send_service.py:362`
  (`mark_cancelled` tombstone edit; duplicates card_ops' `_EDIT_ERRORS` suppress+warn inline).
  Execute MIGRATES it through `edit_card_caption_raw` (widen `kb: InlineKeyboardMarkup | None`;
  tombstone text is tag-free so `_CARD_PARSE_MODE="HTML"` is harmless — verify with the existing
  cancel-path test) rather than adding an `ignores:` entry — the duplication it carries is the
  exact debt the helper was extracted to kill. Fallback if the migration test reveals behaviour
  drift: `ignores:` entry + a `### dry` backlog row (month clock started).
- **Pilot rule 2** `ban-dynamic-internal-import` (concept part-3 weak-spot (a)): forbid
  `importlib.import_module($$$)` / `pkgutil.$F($$$)` in `apps/**` + `libs/**`, `ignores:
  [libs/core/discovery.py]`. Verified: discovery.py is TODAY the only dynamic-import site in
  prod code (grep 2026-07-08) — the rule freezes that fact.
- **Division of labour + lifecycle + risks:** concept §4.4–§4.7 unchanged.

### 4.3 jscpd gate (part 6)
- **Run (empirically corrected):** `npx -y jscpd@5.0.12 apps libs --absolute --config
  tooling/dry/jscpd/config.json --reporters json --silent --no-tips --output <tmp>`.
  `--absolute` is MANDATORY (refuter-proven): without it report names are relative to EACH scan
  root with the prefix stripped (`call_bot/api/...`, `flows/date_picker.py`) — ambiguous across
  two roots and unopenable from the repo root (a naive gate.py crashes with FileNotFoundError).
  gate.py relativizes the absolute names back to repo-relative for fingerprints.
  **TRAP (EMPIRICAL):** the config-file `path` key resolves relative to the CONFIG FILE's
  directory — `"path": ["apps","libs"]` in `tooling/dry/jscpd/config.json` becomes
  `tooling/dry/jscpd/apps` → **0 files analyzed, exit 0, silent**. Scan roots are therefore passed
  as POSITIONAL CLI args from the repo-root CWD (`check.sh` already pins CWD). `--debug` prints the
  merged config — used in a gate self-test.
  config.json carries ALL detection knobs so they live in ONE place: `minTokens: 100`,
  `mode: "weak"`, `ignore` globs (`**/db/migrations/**`, `**/tests/**`); `minLines` stays at the
  default 5. The wrapper passes only paths + reporters/output. `.gitignore` respected by default
  (flag `--no-gitignore` exists — we do NOT set it) → `others/` auto-excluded. Spike numbers (2026-07-08): 421 files, 64k lines scanned in
  ~107 ms; weak mode → **86 clones / 3.25% duplicated lines** = the initial baseline size.
- **Native exit lever:** v5 has `--exit-code` (exit 1 if any duplicates) and `--threshold` — NOT
  used for the gate (old debt must not block); the gate verdict comes from `gate.py` against the
  baseline. `--exit-code` IS used in the one-shot self-test of the harness (a committed 2-file
  fixture must yield exit 1 — the jscpd analogue of the canary).
- **Pairs→classes (CORRECTED by spike — supersedes the concept's «group by fragment» sketch):**
  v5 JSON `duplicates[]` carries `firstFile/secondFile{name,start,end,startLoc,endLoc{position}}`
  + `fragment` — but `fragment` is EMPTY in the file report (85/85 in spike), and even
  self-extracted fragments are NOT byte-identical across a pair (60/85 raw, 63/85
  whitespace-normalized; token-stream matching tolerates boundary drift). Grouping by fragment
  text therefore UNDERCOUNTS classes. `gate.py` builds clone classes with **union-find over
  LOCATIONS**: each pair links two `(file, line-interval)` nodes; nodes of the same file with
  overlapping intervals merge; class size = distinct locations; **≥3 locations = the
  rule-of-three trigger**.
- **Baseline fingerprint (content-addressed, line-free):** per pair —
  `sha256(normalize(byte_slice(firstFile)))` + same for second + the two repo-relative paths,
  sorted. `byte_slice` = `bytes[startLoc.position : endLoc.position]` (EMPIRICAL: `position` is a
  byte offset; char-based slicing misaligns on Cyrillic comments); `normalize` strips all
  whitespace. Content unchanged elsewhere in the file → fingerprint stable (line numbers never
  enter it). `baseline.json` carries a top-level `"schema": 1` — a fingerprint-ALGORITHM change is
  a rebaseline event exactly like an engine bump (escape hatch (b)); without the field a silent
  algorithm edit would diverge every entry and the ratchet would misread old debt as new. Ratchet +
  `waived:` + the two escape hatches: concept §INITIAL ADOPTION verbatim.
- **Fires:** Post-work step via `check.sh`; finding flow per concept part 6.

### 4.4 Registry (part 3)
- **Engine:** grimp 3.15 (dev-dep, pinned). EMPIRICAL: `grimp.build_graph("apps", "libs")` = 536
  modules in **0.04 s**; `find_modules_that_directly_import()` + `get_import_details()` give
  file:line evidence (spike output in ledger). TYPE_CHECKING-only imports count as consumers —
  acceptable (a type-consumer is a consumer); recorded so nobody "fixes" it.
- **Zones (`config.py`):** counted zones = every `libs/<pkg>` + every `apps/<proj>/common`.
  Coverage lock input = top-level repo dirs; EXPLICIT exclusion list with reasons:
  `tests` (not product code) · `webapp` (JS, no Python import graph) · `ai` (prompt/brain corpus) ·
  `db` (migration runner — importable Python, but consumed only by the composition root:
  `main.py:39` `from db.migrate import run_migrations`; refuter-corrected reason — «SQL» was
  false) · `deployment`, `docs`, `scripts` (no importable product code) · `others` (gitignored
  scratch) · `optimizer` (LAB-only SELFOPT engine) · `tooling` (the mechanism itself) · root
  modules `main.py`/`scheduled_jobs.py` (composition roots — reuse counts would be noise).
  A new top-level dir or `apps/*` package not in config and not in the exclusion list → lock 4 red.
- **Output `docs/system/dry-registry.md`:** header «DO NOT EDIT BY HAND — regenerated each
  Post-work»; table: component (name = card key) · path · one-liner (docstring first line, else
  `(no docstring)`) · consumer count (distinct importer modules) · consuming projects
  (`apps.<proj>` prefixes + `libs`) · ladder level (`feature|common|libs`). **Row population
  (refuter fix — the pilot cards must be able to pass lock 1):** rows = counted-zone modules
  (every `libs/<pkg>` module + every `apps/*/common` module) **∪ every module keyed by a
  `dry`-skill card, wherever it lives** — grimp counts consumers of ANY module, so a card on a
  feature-level module (ladder level `feature`) simply materializes its row. Cards are keyed by
  MODULE (= grimp granularity, seed part-3 weak-spot (b)); a method-level helper (e.g.
  `post_topic_anchor`) is documented INSIDE its module's card, never as its own key. Plus sections:
  **«Кандидаты лестницы»** — ⬇️ demote: `libs` module whose consumers all live in ONE project
  (live example found by the spike: `libs.telegram.group_sender` — 11 consumers, all `apps.lab`);
  ⬆️ promote-to-common: a feature-internal module imported by ≥3 modules of its project OUTSIDE
  its own feature package. Promote-to-`libs/` is NOT machine-detectable (cross-project imports
  are forbidden, so no signal exists in the graph) — that trigger stays human at Design, stated
  honestly in the README. Plus **«Modules without cards»** — report-only (decision #3).
- **Four drift-locks** (`tests/tooling/dry/test_registry_drift.py`): (1) every path cited in a
  `dry`-skill card EXISTS **and every card's component key names a registry component** (an
  orphan card whose component was moved/renamed must go red, not rot) — hard from day one; (2) every public `libs/` module (definition:
  decision #9) HAS a card — SHRINK-ONLY missing-cards allowlist, seeded at Execute with 113 of
  the 114 public libs modules (verified count: 142 `.py` under `libs/` − 28 `__init__.py`; the
  one pilot libs card — `group_sender` — subtracts itself); `apps/*/common` = report-only; (3) freshness = LOCKFILE behaviour: the
  regen runs INSIDE `check.sh` at Post-work and stages the diff; the pytest lock asserts only
  structural invariants (file parses, cited paths exist) at all times; (4) coverage per the zones
  config above.

### 4.5 SIZE axis (part 4, mechanical half)
- ruff enablement (verified against `pyproject.toml` 2026-07-08 — none of these are selected
  today): add `"C901", "PLR0912", "PLR0913", "PLR0915"` to `[tool.ruff.lint] select` (NARROW
  codes, not the whole `PL` family). Thresholds: complexity 10 · branches 12 · statements 50
  (ruff defaults) · **`[tool.ruff.lint.pylint] max-args = 8` — NOT the default 5** (refuter
  fix: «args 5 = handlers.md max-5-DI-deps» was a false equivalence — that rule caps DI deps,
  and a fully-compliant handler legally takes ~3 framework params (event · callback_data ·
  state) ON TOP of 5 `FromDishka` deps; measured 2026-07-08: max-args 5 → 241 violations
  (mostly legal house style), 8 → 44, 10 → 19; 8 = the honest linter mirror of the existing
  house cap).
- Initial wave ≈143 noqas (52 C901 + 38 PLR0915 + 9 PLR0912 + 44 PLR0913@8, measured
  2026-07-08), absorbed ONCE via `ruff check --add-noqa` (committed, diffable), then a
  SHRINK-ONLY noqa-count drift-lock (`tests/tooling/dry/test_size_ratchets.py`: count per-code
  `# noqa: C901|PLR09xx` occurrences, assert ≤ committed baseline JSON, auto-shrink rule per
  concept). One mechanism `/lint`, audits, editors and the dry gate all see (concept, refuter fix).
- File-length lock: same test file; cap 1000 physical lines per `.py` under `apps/`+`libs/`;
  shrink-only allowlist seeded `{apps/potential/mcp_producer_tools.py, apps/lab/services/
  lab_intake_service.py}` (today's only violators — wc sweep).
- PLACE axis thresholds, trigger model, tripwire, extraction floor, per-stage principles, naming:
  concept part 4 verbatim (LOCKED) — the `dry` skill's ladder section carries them.

### 4.6 `@deprecated` layer
`[tool.mypy] enable_error_code = ["deprecated"]` (mypy 1.19.1 ≥ 1.14 — satisfied). Zero current
uses → zero initial violations; the first real use arrives with the first function-level
supersession (division-of-labour table, concept §4.5).

### 4.7 `dry` skill (part 2)
Born at Execute VIA skill-creator (LOCKED; plugin verified installed:
`/root/.claude/plugins/cache/claude-plugins-official/skill-creator/38ae35f99f21`), then IMMEDIATE
owner-pre-authorized `/harden-skill` (project skill exists: `.claude/skills/harden-skill/`).
Autonomous edits per CLAUDE.md standing exception 3. Content: trigger description (skill-creator's
optimization pass) · the reuse ladder (Ponytail-style, POINTS to existing skills per concept part
4) · Sandi-Metz counter-principle · card TOC. **Card template (closes tail #8):**
```markdown
### <component-name>            <!-- = registry component key -->
`<repo-relative path>`
- **Use when:** <the situation, one line>
- **Extension points:** <params/hooks meant for new consumers>
- **НЕ для / do not merge with:** <recorded wrong-abstraction verdicts, if any>
- **Example:** <ONE minimal call, taken from a real consumer>
```
Numbers (consumer counts, projects, level) live ONLY in the registry — linked by component name
(LOCKED hand/script boundary). **3 pilot cards (refuter fix — cards are module-keyed, and the
lock-2 population needs at least one real libs card):** `card_ops` (feature module, fix-2a T1;
consumers verified: handlers + board_service + lab_intake_service + send_service) ·
`board_service` (its card documents the `post_topic_anchor` method as THE reuse surface —
consumers verified: providers/lab + send_service; a method never gets its own card key) ·
`libs.telegram.group_sender` (public libs module, 11 consumers all `apps.lab` — doubles as the
live ⬇️ demote-candidate exemplar).
Split trigger: drift-lock counts SKILL.md lines at Post-work, >500 → red → split into per-zone
card files (concept part 2, LOCKED).

### 4.8 Part-5 diffs — the EXACT texts phase dry-2's Execute applies (owner-authorized 2026-07-08; §3 Phasing)
**4.8.1 `dev-design` SKILL.md** — in §3 Discover, extend the local angle:
> - Our codebase (local): … **Reuse gate: invoke the `dry` skill (catalog cards + ladder) and open
>   `docs/system/dry-registry.md` BEFORE proposing any new module/helper; the design's §2 states
>   the reuse verdict — extend existing component X / compose X+Y / build new (with the ladder rung
>   that justified it).**

**4.8.2 `dev-plan` SKILL.md** — in §3 after «Reuse our own code», add:
> - **Catalog check (MANDATORY):** read the `dry` skill cards + `docs/system/dry-registry.md`; the
>   plan carries a ledger line «каталог проверен: ближайшие X, Y; почему не переиспользованы» (or
>   «reused: X»). A plan without it fails the REUSE-CATALOG gate.
Plus §6 checklist item + the gate keyword in the block template:
> - REUSE-CATALOG: the §3 catalog-check line exists and names the nearest components (or states
>   the reuse).

**4.8.3 hook one-worder** (`.claude/hooks/require-selfverify.sh:10`, owner territory):
```diff
-REQUIRED_GATES="OBSERVABILITY ERROR-SURFACING GROUND-TRUTH CROSS-REFS RED-FIXTURES PATH-PIN BLAST-GREP"
+REQUIRED_GATES="OBSERVABILITY ERROR-SURFACING GROUND-TRUTH CROSS-REFS RED-FIXTURES PATH-PIN BLAST-GREP REUSE-CATALOG"
```

**4.8.4 `dev-execute` SKILL.md** — in §2, after the REFACTOR line:
> - DRY in-flow: NEVER write the 3rd duplicate — extract on the spot in its OWN commit (separate
>   from feature commits), add the ast-grep rule + rule-test in the SAME commit (`tooling/dry/
>   ast-grep/RULE_TEMPLATE.md`), and update/add the component's `dry`-skill card in that commit
>   (autonomous per CLAUDE.md exception 3).

**4.8.5 `dev-post-work` SKILL.md** — insert a new step 3 «dry gate», renumbering to 0–9:
> `0 verify-gate → 1 /lint → 2 conditional gates → 3 dry gate → 4 /test-quality → 5 /audit →
> 6 review-pr → 7 final verify → 8 /commit → 9 close phase`
> ## 3. Dry gate — BLOCKING
> Run `tooling/dry/check.sh` (CWD-pinned wrapper): ast-grep scan (canary must hit) → ast-grep
> rule-tests (`--skip-snapshot-tests`) → jscpd gate vs `tooling/dry/baseline.json` (new-debt-only
> red; ratchet auto-shrink staged) → registry regen (staged like `uv.lock`) → do-or-drop sweep of
> backlog `### dry` rows older than 1 month (execute as a dedicated small change or DELETE with
> «not worth it»). Unmigrated-site hits → fix before phase end or a `### dry` row; cheap pure
> moves right here via `/prove-pure-move` (own commit).
Rationale for position 3: dry findings may produce code fixes — they must precede
`/test-quality`/`/audit`/review so those gates validate the fixed tree. (The ledger hook is
step-count-agnostic — `dev-ledger-gate.sh` checks completeness, not numbering.)

**4.8.6 Rollout pipeline (LOCKED, concept part 5):** after dry-2's Execute applies 4.8.1–4.8.5
(owner-authorized 2026-07-08 — §3 Phasing), EACH
modified dev-* skill passes skill-creator (description/trigger pass) + one owner-authorized
`/harden-skill` run (enforce the new steps AND the skill's pre-existing never-hardened steps).

### 4.9 Backlog `### dry` section + do-or-drop
Row format (Russian, human-readable): `| <candidate — plain words> | добавлено YYYY-MM-DD ·
источник: jscpd class / registry demote / ast-grep hit | <files> |`. Post-work sweep (inside
check.sh output, acted on manually): row older than 1 month → do-or-drop. The section lives in
`docs/development/backlog.md` under `### infra` sibling level; created when the first candidate
lands (Execute pilot may create it with the demote candidate `libs.telegram.group_sender` if the
owner-facing hand-off confirms).

### 4.10 `check.sh` — the ONE entry point
```bash
#!/bin/bash
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"                       # CWD pin (§4.2 EMPIRICAL)
uv run ast-grep scan -c tooling/dry/ast-grep/sgconfig.yml . # blacklist (exit≠0 on error-severity)
# canary self-test: the scan above MUST contain the dry-canary hit (grep its JSON/text output)
uv run ast-grep test -c tooling/dry/ast-grep/sgconfig.yml --skip-snapshot-tests
npx -y jscpd@5.0.12 apps libs --absolute --config tooling/dry/jscpd/config.json ... --output "$TMP"
uv run python tooling/dry/jscpd/gate.py "$TMP/jscpd-report.json"   # classes + baseline verdict
uv run python tooling/dry/registry/build_registry.py               # regen + stage
git add docs/system/dry-registry.md tooling/dry/baseline.json
```
(Sketch — exact flags/error text at Plan. Every sub-step prints a one-line verdict; the script's
exit code is the gate.) Structured-logging note: these are DEV-side scripts (never imported by the
bot) — they log to stdout for the session transcript, and are exempt from the bot's structlog/
error-topic mandates; `tests/tooling/dry/` locks their behaviour instead.

### 4.11 Initial adoption sequence (Execute task order)
1. Folders + configs + canary + wrappers (changes 1–2).
2. `tooling/dry/baseline.json` snapshot from the first jscpd run (~86 entries, weak mode).
3. ruff enablement + `--add-noqa` wave + ratchet locks (change 6) — own commit, diffable.
4. Pilot rules + the send_service.py:362 migration (change 3) — TDD.
5. gate.py + registry + drift-locks (changes 4–5, 12).
6. `dry` skill via skill-creator + 3 pilot cards + `/harden-skill` (change 9).
7. (closes dry-1) Hand-off: `### dry` seed row (change 11). Change 10 is PHASE dry-2 (§3
   Phasing): apply the §4.8 diffs → skill-creator + `/harden-skill` per modified skill →
   gate-canary acceptance.

### 4.12 Non-goals of the scripts
No structlog/Telegram error-topic wiring (dev-only, exempt — §4.10); no i18n (owner-facing
Russian in registry/backlog rows is per concept); no DB; no Redis; no prod deploy surface.

## 5. Grill results (pre-mortem + red-team)

1. **«3 months later: the gate is green but rules silently match nothing»** — the class is
  CLOSED empirically: CWD pin (reproduced silent-0-hits), canary rule (reproduced: wrong CWD → 0
  findings incl. canary), `severity: error` only (reproduced warning→exit 0), `[Missing]` FN corpus
  in rule-tests, ripgrep cross-audit at authoring. Residual: a rule whose `files:` glob rots after
  a folder rename — mitigated by the rule-test corpus (still red) + the relocation path-grep gate
  at Plan.
2. **«baseline.json merge conflicts / churn»** — fingerprints are content-addressed (no line
  numbers); only touched clones rewrite entries; single-writer repo (one session at a time) —
  accepted.
3. **«jscpd upgrade shifts token counts → mass rebaseline»** — pinned exact version in ONE place;
  engine bump = owner-reviewed one-commit rebaseline (concept escape hatch (b)).
4. **«registry regen makes every commit dirty»** — regen runs only in the Post-work ritual
  (lockfile behaviour, decision #15/lock 3), not per-commit.
5. **«the noqa wave hides real complexity forever»** — shrink-only count lock + boy-scout rule:
  touched file → clear its noqas where cheap; accepted residue per Fowler (untouched corners).
6. **«skill-creator/plugin unavailable at Execute»** — verified installed TODAY; if the plugin is
  gone at Execute, the LOCKED order (skill-creator → harden-skill) blocks change 9 ONLY: build the
  rest, leave the skill for a follow-up session, note in hand-off (prerequisite feasibility:
  confirmed, with fallback).
7. **«part-5 diffs rot while waiting for owner approval»** — texts live in the design (stable) and
  the hand-off carries them verbatim; the hook one-worder is a single line — low drift risk;
  rollout pipeline re-verifies via skill-creator trigger pass anyway.
8. **Inversion check:** guaranteed-failure behaviours — hand-editing the generated registry
  (banned by header + lock 1), adding baseline entries manually (ratchet REFUSES adds; only
  `waived:` with reason, diff-visible), running the scan from a subdir (CWD pin), warning-severity
  rules (template forbids). None practiced.
9. **«union-find grouping has a bug → wrong 3rd-copy triggers»** — gate.py gets its own unit tests
  (`tests/tooling/dry/`) with a hand-built 3-copy fixture + the 2-file `--exit-code` self-test.
10. **Scale pressure:** 86-entry baseline, 536-module graph, 0.04–0.11 s runtimes — no perf seam
  needed (FOUNDATIONAL: none; everything else YAGNI-deferred).
11. **Pre-mortem catalogue pass (fragility lenses on the design itself):** (a) stringly-typed
  contract — the baseline fingerprint format: an algorithm tweak silently diverges every entry →
  mitigated NOW (`"schema": 1` field, §4.3); (b) invisible invariant — card component key ↔
  registry component linkage → mitigated NOW (lock 1 extended, §4.4); (c) load-bearing default —
  jscpd `mode` living only in a CLI flag → mitigated NOW (all detection knobs in config.json,
  §4.3). The full pre-mortem skill workflow (fictional incident reports on production code) does
  not apply to a doc-only phase — its catalogue was applied as the checklist instead.
12. **Adversarial refuter audit (fresh zero-context agent, blind authorship, evidence-mandatory —
  run 2026-07-08 on THIS doc):** 6 findings, ALL accepted and fixed inline (marked «refuter
  fix»): (1) pilot cards structurally failed the design's own lock 1 (feature-module card +
  method-keyed card vs zone-only registry rows) → row-population rule ∪ card-keyed modules,
  cards module-keyed, pilots re-picked to 3 incl. one real libs card (§4.4/§4.7); (2) lock-2
  allowlist arithmetic corrected 112→113/114 (§4.4); (3) canary severity contradiction (error →
  gate permanently red under `set -e`; warning → violated the template mandate) → explicit
  warning + `files:` glob + output-grep verification (§4.2); (4) jscpd report names are
  scan-root-relative with the prefix stripped — the fingerprint recipe crashed as written →
  `--absolute` mandatory + relativize in gate.py (§4.3); (5) «max-args 5 = handlers.md cap» was
  a false equivalence, 241 legal-style violations → measured threshold table, max-args=8
  (§4.5); (6) registry exclusion reason for `db` was false («SQL» — it is an importable
  migration runner) → corrected (§4.4). The refuter independently REPRODUCED and confirmed
  every EMPIRICAL claim (ast-grep exit/CWD/gitignore/Missing semantics; jscpd path-trap, empty
  fragment, byte offsets, clone counts; grimp numbers; all §4.8 diff anchors; the hook line;
  Ponytail). Probe artifacts: `others/refuter-probe/` (gitignored).

## 6. Self-review
Pass 2026-07-08 (author, main context): duplication — part-5 texts appear ONCE (§4.8, hand-off
copies by reference); contradictions — checked §2 decisions against concept LOCKED list (none
overridden; two concept sketches corrected on EVIDENCE and marked as such: fragment-grouping →
union-find §4.3, config-path key → positional args §4.3 — both are technical tails, not owner
decisions); ambiguity — install channels, versions, paths all pinned; scope — 12 changes ≈ 10
Execute tasks, one phase (matches fix-2b scale), no split needed; edge cases — silent-FN classes
enumerated in §5.1; unproven assumptions — none load-bearing left (all EMPIRICAL tags carry a
reproduced spike; the one deliberately deferred detail — tests' import mechanism for `tooling/` —
is flagged as Plan-time with two workable options).

## 7. Out of scope
- (dry-1 only) dev-* skill / hook edits — they are PHASE dry-2's scope, owner-authorized
  2026-07-08 (§3 Phasing / §4.8). CLAUDE.md edits remain fully out of scope for BOTH phases.
- SELFOPT integration; edit-rights-governance (own project).
- PMD-CPD `--ignore-identifiers` deep lane (concept: optional; not adopted now — no evidence of
  need; the catalog covers renamed clones at Design).
- Docstring-coverage wave for libs (registry tolerates `(no docstring)`).
- CI job / pre-commit hook for the gate (decision #14).
- Renamed/semantic clone detection (industry ceiling — concept part 6).
