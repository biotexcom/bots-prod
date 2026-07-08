# tooling/dry — reuse mechanism (WIP concept — owner discussion in progress)

**Status 2026-07-08 (final):** ALL 6 parts agreed with the owner (§6 + §8.1); an adversarial
REFUTER pass (fresh zero-context session, 2026-07-08) audited the doc and its accepted fixes are
integrated INLINE below — refuter-corrected passages are marked «(refuter fix)». NEXT: a formal
`dev-design` phase turns this into the design (§8 lists tails deliberately left open). A fresh
session picking this up: read top-to-bottom; every decision marked **LOCKED** is owner-confirmed
— do NOT re-litigate.

**Scope guard (owner 2026-07-08):** this is a DAYTIME mechanism built now. Do NOT couple it to
SELFOPT/night-watchman («ночную не думаем вообще, её нет») — SELFOPT §15.3 overlaps in intent
but is irrelevant here.

## 1. Problem

When duplicated code is merged into a helper (e.g. fix-2a T1: three copies of "edit card caption
+ suppress errors + warn" → `card_ops.py`), the knowledge "we now write it ONLY via the helper"
lives in the session's memory and dies at `/clear`. Consequences: (a) a missed 4th duplicate stays
unmigrated; (b) a later session, unaware of the helper, reintroduces the old pattern; (c) at
Design/Plan, existing reusable components are rediscovered by luck (grep + memory), not
systematically.

Industry evidence this failure mode is real and AI-amplified: GitClear's 211M-line study — 8×
rise in duplicated 5+-line blocks; in 2024 copy/pasted lines exceeded refactored ("moved") lines
for the first time (gitclear.com/ai_assistant_code_quality_2025_research).

## 2. The mechanism — six parts (overview)

| # | Part | What it is | Stage it serves | Home |
|---|---|---|---|---|
| 1 | **Чёрный список старого кода** — ast-grep rules | Executable memory of every "old pattern → use helper X" decision | Execute (rule authored) → Post-work/CI (scan) | `tooling/dry/ast-grep/` |
| 2 | **Каталог-скилл** (витрина) | Curated "what reusable blocks exist, when to use, extension points, when NOT to merge" | Design + Plan (read before proposing new code) | `.claude/skills/dry/` (autonomous edits — §7 exception, in CLAUDE.md) |
| 3 | **Реестр** (generated) | One line per component: path · one-liner · consumer count · ladder level. GENERATED, never hand-maintained; two-way drift-locks | Design/Plan input; Post-work refresh | `tooling/dry/registry/` (script) → `docs/system/dry-registry.md` (output) |
| 4 | **Лестница масштабирования** | function → `<project>/common/` → `libs/` promotion thresholds computed from consumer counts (rule of three); demotion too | Post-work (candidates listed) | rule inside part 2 + script inside part 3 |
| 5 | **Гейты** | Design: reuse decision-ladder step (Ponytail-style). Plan: ledger line «каталог проверен: ближайшие X,Y; почему не переиспользованы». Execute: helper change ⇒ card update same commit | dev-* skills (owner-governed — diffs to owner) | — |
| 6 | **Радар дублей** — jscpd v5 | Finds NEW clones (the "third copy" trigger for extraction) | Post-work/CI | `tooling/dry/jscpd/` |

Division vs context7 (owner asked): **context7 = not writing EXTERNAL code from memory** (fresh
library docs); **this mechanism = not writing OUR OWN code from memory**. Complementary layers,
both read at Design/Plan.

## 3. LOCKED structural decisions (owner 2026-07-08)

- **New root folder `tooling/`** — the ONE home for dev-time machinery. Scaling rule, two levels:
  `tooling/` grows by **one folder per MECHANISM**; inside a mechanism, one folder per detail.
  The repo root is frozen — no new root folders per instrument, ever.
- **This mechanism's folder: `tooling/dry/`** (name = the DRY principle, already in CLAUDE.md
  vocabulary; owner rejected `reuse/`).
- **`tooling/` goes into `.dockerignore`** — dev-only, never ships in the prod image.
- **`sgconfig.yml` lives INSIDE `tooling/dry/ast-grep/`**, not at repo root — verified: `ast-grep
  scan -c <path>` exists ("Path to ast-grep root config, default is sgconfig.yml") and all paths
  in the file resolve relative to the file itself. Root gets ZERO new files.
- **Promotion symmetry:** if a detail is one day needed by TWO mechanisms, it promotes a level up
  (same rule-of-three as code).

```
tooling/
└── dry/
    ├── ast-grep/
    │   ├── sgconfig.yml        # ruleDirs + testConfigs (relative to this file)
    │   ├── RULE_TEMPLATE.md    # checklist against the known FN traps (§4.6)
    │   ├── rules/              # 1 YAML = 1 «старое → новое» decision
    │   └── rule-tests/         # 1 test file per rule
    ├── registry/               # part 3: generator (grimp consumer-counter) — TBD
    ├── jscpd/                  # part 6: duplication radar config — TBD
    └── README.md               # what this mechanism is + the scaling rule
```

## 4. Part 1 IN FULL — «чёрный список старого кода» (AGREED)

### 4.1 What ast-grep is
Rust CLI scanner (`uv add --dev ast-grep-cli`; PyPI 0.44.1, 2026-07-04; MIT). Name: **A**bstract
**S**yntax **T**ree + grep — searches by parse-tree structure, not text; a pattern is ordinary
Python with metavariable holes (`await $SENDER.edit_message_caption($$$ARGS)`), immune to
formatting/line breaks. Two commands: `ast-grep scan` (run rules), `ast-grep test` (test rules).
The docs do NOT expand "sg" — it is the tool's short command name (`sgconfig` = "sg config").

### 4.2 Rule anatomy (example born from fix-2a T1)
```yaml
id: use-card-ops-edit-card-caption
language: python
severity: error   # refuter fix: scan даёт exit 0 на warning-хиты — механизированный гейт был бы вечно зелёным
message: Правка caption мимо card_ops — используй card_ops.edit_card_caption
note: |
  Новое место: apps/lab/features/board/card_ops.py::edit_card_caption
  (сам подавляет _EDIT_ERRORS и логирует lab_board_edit_failed).
rule:
  any:                                   # BOTH call shapes — FN trap №2 (§4.6)
    - pattern: await $SENDER.edit_message_caption($$$ARGS)
    - pattern: await edit_message_caption($$$ARGS)
files: [apps/lab/**]
ignores: [apps/lab/features/board/card_ops.py]   # the one legal site
```

### 4.3 Rule test anatomy
```yaml
id: use-card-ops-edit-card-caption
valid:      # must NOT match (false positive = test failure)
  - await edit_card_caption(sender, group_id=g, message_id=m)
invalid:    # MUST match (miss = test failure, reported as class `missing`)
  - await self._sender.edit_message_caption(chat_id=g, message_id=m, caption=c)
```
`ast-grep test` outcome classes include **`missing`** = a false NEGATIVE on an `invalid:` snippet
— so the `invalid:` list is the FN regression corpus. Populate it with REAL fragments from the
extraction's git diff (the code just replaced), never invented examples.

### 4.4 Lifecycle
| Moment | Action | Who |
|---|---|---|
| Birth: Execute merges dups into a helper | Rule + test in the SAME commit (~10 min); `invalid:` from the diff | session |
| Work: Post-work of every phase (+ optionally CI/pre-commit — decide at Design) | via a CHECKED-IN wrapper script: `cd "$(git rev-parse --show-toplevel)"` → `ast-grep scan -c tooling/dry/ast-grep/sgconfig.yml` (refuter fix, EMPIRICAL: rule-level `files:` globs resolve against the scan CWD, not the config dir — official docs claim otherwise; wrong CWD = silent 0 hits, exit 0) — hits = unmigrated sites → hand-off/backlog; recidivism fixed before phase end | session, gate step |
| Guard: same Post-work | `ast-grep test` — no rule has gone blind | automatic |
| Death: old pattern physically impossible (helper's predecessor deleted), 0 hits long-term | DELETE the rule (git = archive) — the folder must not grow forever | session, noted in hand-off |

### 4.5 Division of labour
| Replacing | Tool | Why |
|---|---|---|
| A code SHAPE (multi-line wrapper/combo) | ast-grep rule | a decorator can't express shape |
| A specific function/class | `@warnings.deprecated("use X")` (PEP 702, stdlib 3.13) + mypy `--enable-error-code=deprecated` (≥1.14, opt-in) | type-aware — catches aliases/wrappers where patterns are blind |
| A one-off migration, old code already gone | nothing | a dead rule is dead weight |

### 4.6 False-negative insurance stack (owner's worry — all evidence-backed)
1. `invalid:` corpus from the REAL git diff + `missing` outcome class (docs: guide/test-rule).
2. `RULE_TEMPLATE.md` checklist against the TWO documented Python FN traps: (a) relational rules
   default `stopBy: neighbor` — one level only; always consider `stopBy: end`; (b) `f()` and
   `$X.f()` are DIFFERENT node kinds — pattern both shapes (`any:`). (Sources: docs
   relational-rule + FAQ/discussion #2030.)
3. ripgrep cross-audit when authoring (canonical semgrep-world practice, r2c methodology blog):
   raw text-grep count vs rule hits — every difference explained by eye.
4. Independent `@deprecated`+mypy layer for the commonest case (§4.5) — no pattern to be narrow.
5. A miss is DEGRADED, not broken: unmigrated old code still works (tech debt, not a bug). Worst
   case is strictly better than today's "nothing is caught".
6. CANARY rule (refuter fix): one rule + a committed fixture that MUST always hit; a scan
   reporting 0 total findings (canary included) = broken harness (CWD, `./`-glob, config typo),
   never «clean repo» — every silent-false-negative class becomes a loud failure.

Style/layout donors: official Python catalog (ast-grep.github.io/catalog/python — incl. the
migration genre: OpenAI SDK migration, `Optional[X]`→`X | None`) and coderabbitai/ast-grep-essentials
(48 Python rules, each with a paired test; Apache-2.0).

### 4.7 Risks (weighed, accepted)
- **Single-maintainer project** (2,756 commits vs 14 for the next human; pre-1.0). Counterweights:
  15k★, monthly releases, 0 open bug-labeled issues, Python bugs fixed fast (#2231, #2485, #1405),
  CodeRabbit builds on it. Our exposure is dev-only (the BOT never depends on it); if it dies,
  rules remain readable YAML knowledge → port to pytest drift-locks (house pattern). Pin the
  version in `pyproject.toml`.
- **Purely syntactic, no types** — `$X.f(...)` matches any receiver. Fine for rare method names;
  for common ones narrow via `files:`/`inside:` or take the `@deprecated` path.

## 5. Research base (4 web agents, 2026-07-08 — primary-source verified)

| Verdict | Item |
|---|---|
| copy wholesale | ast-grep (rules+tests+scan), PEP 702 `@deprecated`+mypy, jscpd v5 (Rust rewrite, 24–37× faster, SARIF+thresholds+AI-reporter/MCP), import-linter v2.13 (boundary contracts), ~30-line grimp script (programmatic "who imports X" with file:line), Ponytail decision-ladder text (77k★) |
| take idea | Backstage colocated-descriptor + generated index; aider repo-map / RepoMapper (tree-sitter+PageRank auto-map — optional layer under the curated catalog); Anthropic best practices: inventory NOT in root CLAUDE.md → a skill loaded on demand; tach (tach-org, MIT) as import-linter alternative if its deprecated-deps/public-interfaces features are wanted; semgrep-world rule-QA practices (annotation tests, ripgrep cross-audit) |
| skip / watch | semgrep (registry-rules license tightened; ast-grep lighter for our genre), Fixit (alpha), OpenRewrite-Python (commercial Moderne only), Codemod.com (no Python), vector DB for the catalog (small corpus; files are git-diffable + drift-lockable; house precedent: SELFOPT glossary decision), pylint R0801 / PMD CPD (jscpd picked) |
| nothing exists | a general-purpose "reuse registry for coding agents" (closest: shadcn registry — UI-only); rule coverage/mutation tooling; a packaged "frontmatter + generated index for LLM" — we build these small pieces ourselves |

## 6. Parts 2–6 — concept level (each gets its own discussion round)

- **Part 2, каталог-скилл** `.claude/skills/dry/SKILL.md` (**LOCKED: skill named `dry`** — one
  brand for the whole mechanism; discovery is the description's job, not the name's): per reusable block —
  when to use, extension points, «extend, don't copy», PLUS the counter-principle (Sandi Metz:
  duplication is cheaper than the wrong abstraction — when NOT to merge). Read at Design+Plan.
  **Agreed 2026-07-08:** flat skill dir (nested grouping folders under `.claude/skills/` are NOT
  supported — verified vs code.claude.com/docs/en/skills.md; prefix naming is the only grouping);
  supporting-files pattern is official («Keep SKILL.md under 500 lines. Move detailed reference
  material to separate files» — same page); split trigger is MECHANICAL: a drift-lock counts
  SKILL.md lines at Post-work, >500 → red → same phase splits cards into per-zone files
  (`cards-libs.md`, `cards-lab.md`, `cards-potential.md`, `cards-call-bot.md` — monorepo
  boundaries), SKILL.md shrinks to trigger + ladder + table-of-contents; **LOCKED (owner
  2026-07-08): EVERY new skill born inside this mechanism is created VIA `skill-creator` — never
  hand-rolled; the three things used from it: (1) structure/frontmatter scaffold, (2) description
  optimization for triggering accuracy, (3) trigger eval before sign-off.** `/harden-skill` runs
  IMMEDIATELY after creation per §8.5 (refuter fix: an earlier «only later if skipped» sentence
  here contradicted the LOCKED §8.5 order — §8.5 wins, contradiction removed); edit rights: see
  §7 exception (now also in CLAUDE.md as the third standing exception).
  Still open: exact card format finalization, curated-vs-generated boundary vs part 3.
- **Part 3, реестр — AGREED IN FULL (owner 2026-07-08):**
  - **What:** machine inventory generated from the import graph; complements the hand-written
    catalog (part 2). Built on **grimp** (BSD-2, v3.14 2025-12; the library under import-linter;
    Rust core + cache — seconds): `find_modules_that_directly_import()`, `get_import_details()`
    (file:line evidence). Generator ≈ 50–80 lines on top.
  - **Layout (LOCKED):** `tooling/dry/registry/build_registry.py` + `config.py` (zones) →
    output `docs/system/dry-registry.md` (generated table, header «DO NOT EDIT BY HAND —
    regenerated each Post-work»); drift-locks in `tests/tooling/dry/test_registry_drift.py`.
  - **Output columns:** component · path · consumer count (distinct modules) · consuming
    projects · ladder level; plus a **«Кандидаты лестницы»** section (⬆️ promote / ⬇️ demote)
    consumed by part 4 and copied into the phase hand-off.
  - **FOUR drift-locks:** (1) every path cited in a `dry`-skill card EXISTS; (2) every public
    `libs/` module HAS a card (apps/*/common — warning, not failure; finalize at Design);
    (3) freshness — LOCKFILE BEHAVIOR (refuter fix: consumer counts change with nearly every
    Execute task; a hard always-on diff-lock would redden the suite for the whole stage): the
    registry is regenerated-and-staged AUTOMATICALLY by a script step of the commit ritual (like
    `uv.lock`); the pytest lock asserts structural invariants (paths exist, coverage) at all
    times, FRESHNESS only at Post-work; (4) coverage: every top-level Python
    package in the repo is either in the scan config or in an EXPLICIT exclusion list with a
    reason — a new `apps/*` project is auto-discovered (glob, zero edits), a new top-level folder
    that nobody registered turns the suite red instead of becoming a silent blind spot.
  - **Hand/script boundary (closes the part-2 tail):** numbers live ONLY in the registry, never
    in cards. Card = opinions (when to use · extension handles · «НЕ для» · one example); registry
    = facts (path · counts · projects · level · candidates). Linked by component name. The script
    never writes into cards; the hand never writes counts.
  - **Detector, not fixer:** a red lock names the lying card/path precisely; the FIX is manual and
    MUST land in the same phase (red suite blocks Post-work). A card cannot lie longer than one phase.
  - **Weak spots — decided handling:** (a) static-imports-only blindness → NARROWED by part 1
    (refuter fix: a blanket ban would red the MANDATED auto-discovery — `libs/core/discovery.py`
    uses `pkgutil`+`importlib` per handlers.md §6 / DI-rules §6): the ast-grep rule bans dynamic
    import of internal modules everywhere EXCEPT `libs/core/discovery.py` (`ignores:`); discovery
    TARGETS (`apps/*/features|providers`) are outside registry consumer-counting BY DESIGN —
    recorded so no session «fixes» auto-discovery; (b) module granularity accepted —
    ladder decisions are about modules; per-function counts = ad-hoc ripgrep; (c) consumer count
    (not call intensity) is the CORRECT ladder metric by design — recorded so a future session
    does not "improve" it.
- **Part 4, лестница — AGREED IN FULL (owner 2026-07-08; evidence-backed by web research):**
  - **Two axes, do not conflate.** SIZE axis (function → class → module → package) grows when code
    BLOATS — judged by mechanical linter thresholds + review. PLACE axis (feature → `<proj>/common/`
    → `libs/`) grows with CONSUMERS — computed by the registry (part 3). Independent axes.
  - **PLACE thresholds are RULES, not owner decisions (owner: «чтобы я решения не принимал»):**
    (1) 2nd consumer in one project = MAY extract (if same meaning), 3rd = MUST (rule of three —
    Fowler/Roberts, Refactoring 1999, still mainstream); the registry auto-files the backlog task.
    (2) 2nd PROJECT needs it = MUST move to `libs/` immediately — no counter, cross-project imports
    are forbidden by contract, so `libs/` is the only legal path. (3) external-repo consumer →
    standalone lib: FROZEN (single repo — recorded so nobody "improves" it). (4) DEMOTION (ход
    вниз): a `libs/` module with single-project consumers for **1 month (owner 2026-07-08)** →
    do-or-drop (see trigger model below), move via `/prove-pure-move`. Owner only reads hand-offs;
    intervenes only to veto.
  - **TRIGGER MODEL (owner instinct CONFIRMED by industry research 2026-07-08 — in-flow first,
    no rotting backlog):** evidence: Fowler opportunistic/preparatory refactoring + «a team
    refactoring well should hardly ever need planned refactoring»; Beck «make the change easy,
    then make the easy change»; refactoring backlogs are a DOCUMENTED failure mode (Jeffries «Not
    on the Backlog!»; industrial study: 62/209 tracked debt items ever paid); Google eng-practices:
    refactor in a SEPARATE commit from behavior change; SWE-at-Google ch.22: standalone moves =
    dedicated small changes. THE MODEL: (1) PRIMARY — in-phase: Design/Plan read the catalog; a
    threshold hit inside the phase's own code becomes the phase plan's FIRST task (preparatory —
    the fix-2a T1 pattern); Execute never writes the 3rd duplicate — extracts on the spot, in its
    own commit, separate from feature commits. (2) SAFETY NET — Post-work scans catch what
    slipped: a cheap pure move is done RIGHT THERE (`/prove-pure-move`, own commit); the rest =
    one row in backlog section `### dry (машинные кандидаты)` (human-readable Russian rows;
    hand-off «⚠️ Owner» carries the plain-language summary). (3) DO-OR-DROP CAP — a dry-candidate
    older than 1 MONTH is, at the next Post-work, either executed as a dedicated small change or
    DELETED with «not worth it» noted (Fowler: debt in rarely-touched code may go unpaid). The
    section structurally cannot accumulate. No cron/daemon — everything fires inside the normal
    Design→Plan→Execute→Post-work stages.
  - **Wrong-abstraction tripwire (objective, not taste)** — Sandi Metz «The Wrong Abstraction»
    (sandimetz.com 2016; RailsConf 2014): the documented decay is «new case almost fits → add a
    parameter + conditional per consumer → thicket». RULE: if merging two similar blocks requires
    per-consumer params/branches in the shared code — NOT one component, do not merge; record
    «do not merge with X» in the card once. Cure for an existing wrong abstraction = inline back
    into callers, delete unused branches (Metz's prescription — grounds the demotion path).
    Codified successor: Kent C. Dodds AHA («Avoid Hasty Abstractions»).
  - **Extraction floor (corrected by evidence — no authority gives a human threshold):** the only
    industry numbers are detector floors — pylint `duplicate-code` min-similarity-lines = 4;
    SonarQube/PMD CPD = 100 tokens (≈10–15 lines). RULE: below the detector floor do NOT extract
    (even the radar stays silent); EXCEPTION: a business rule is extracted however short.
  - **SIZE axis enforced mechanically via ruff (defaults verified docs.astral.sh):** C901
    max-complexity=10 · PLR0913 max-args=5 (matches the existing handlers.md «max 5 DI deps») ·
    PLR0915 max-statements=50 · PLR0912 max-branches=12; Google Python Style Guide «~40 lines —
    think about splitting» stays a REVIEW heuristic (no linter). **Known gap:** ruff has NO
    file-length rule (pylint C0302 max-module-lines=1000 unimplemented, ruff#970) — if a file cap
    is wanted it is a small custom drift-lock; decide at Design. **GAP verified in-repo
    (2026-07-08):** our `pyproject.toml` selects only E/W/F/I/UP/B/SIM/A/C4/T20/RUF — `C901`,
    `PLR*` and `N*` (pep8-naming) are NOT enabled today; enabling them (+ triaging the initial
    violation wave) is an explicit Execute task of this mechanism.
  - **Per-stage principles (the dry skill's ladder section POINTS to existing skills, never
    duplicates):** function — SRP, guard clauses, naming; class — SOLID, `__slots__`/frozen,
    Protocol boundaries; module — one concern, fits-in-head; package — Martin's component
    principles (Clean Architecture ch.13): CCP «changes together → lives together», CRP «don't
    force consumers to depend on what they don't use», REP; the CCP↔CRP/REP **tension triangle**
    (young project → CCP dominates; mature/reused → REP/CRP) is the compass for `libs/` package
    growth: new libs code joins its existing domain package by CCP; a new package only for a new
    domain. Boundaries = import-linter contracts; moves = `/prove-pure-move`; NO big-bang libs
    redesign.
  - **When improvements STOP (evidence-backed):** improvement is EVENT-driven, never scheduled
    polishing — Fowler «Opportunistic Refactoring» (ride-along with a change, know when to «call
    it a day»), Kent Beck «make the change easy, then make the easy change» + «Tidy First?»
    (timing decided economically), fitness-function framing (Building Evolutionary Architectures)
    = our drift-locks. Code is DONE when: all locks green + not in ladder candidates + not in the
    clone radar + under ruff thresholds. Touching it without such a driver is forbidden churn (YAGNI).
  - **Naming:** PEP 8 (files/functions/vars snake_case · classes PascalCase · constants
    UPPER_SNAKE — peps.python.org/pep-0008 #naming-conventions) + the project's standing
    «self-explanatory names» rule. The ladder references, does not restate.
- **Part 5, гейты**: Design reuse-ladder step; Plan ledger line; Execute same-commit card update.
  ⚠️ all dev-skill edits are owner-governed — this part ships as DIFFS for owner approval.
  **Rollout pipeline (owner 2026-07-08):** after the owner applies the part-5 diffs, EACH modified
  dev-* skill (dev-design / dev-plan / dev-execute / dev-post-work) passes: (1) `skill-creator` —
  description/triggering pass (the new steps must be reflected in the trigger description or the
  skill won't fire when needed); (2) an owner-authorized `/harden-skill` run so the new gate steps
  become ENFORCED (ledger/hook), not advisory — and the SAME run hardens the skill's pre-existing
  never-hardened steps («усилить то, что не усилил»).
- **Part 6, радар — AGREED IN FULL (owner 2026-07-08; jscpd v5 facts source-verified by agent):**
  - **What it covers:** NEW, unknown duplication (parts 1/3 only handle KNOWN patterns/components).
    Token-based (Rabin-Karp) → catches exact copy-paste and reformatting; **does NOT catch renamed
    identifiers** (refuter fix of a false earlier claim — v5 hashes token TEXT, source-verified
    `cpd-core/src/hash.rs`). Renamed AND semantic clones stay with the catalog at Design + review
    (industry ceiling confirmed: Sourcery=IDE-only, PyCharm=no CI, LLM detectors=papers); optional
    Design decision: a slow PMD-CPD `--ignore-identifiers` lane for periodic deep scans.
  - **Config (LOCKED):** `tooling/dry/jscpd/config.json` passed via `--config` (discovery order
    verified: `--config` → `./.jscpd.json` → package.json). Keys verified from source: `path` =
    apps+libs; `minTokens: 100` (industry floor; jscpd default 50 doubled); `ignore` globs:
    `db/migrations/**`, `tests/**` (AAA similarity is legal), webapp vendor; `.gitignore`
    respected by default → `others/` auto-excluded; `reporters: console, json` (JSON feeds the
    gate script; AI-reporter −79% tokens + first-party `dry-refactoring` agent skill — EVALUATE
    at Design, name collision is coincidence); version PINNED to an exact release — jscpd is NOT
    a Python package (install channel npm/binary = Design tail), and v4→v5 measures **17–83% MORE
    clones** (jscpd's own performance-comparison.md; the earlier «1–2%» was false — refuter fix),
    so never mix engines in one baseline and treat any engine bump as a rebaseline event (escape
    hatch (b) below). Perf: non-issue (17k files/3.4s verified benchmark).
  - **Pairs→classes:** v5 JSON has NO clone-class id (source-verified) but each pair carries
    `fragment` (raw duplicated text) → the gate script groups pairs by fragment (~10 lines) so
    the rule-of-three trigger counts REAL 3rd copies. PMD CPD (native grouping) rejected: JVM
    dependency for what 10 lines solve.
  - **False-positive levers (all source-verified for Python):** `# jscpd:ignore-start/end`
    comment markers (tokenizer test covers Python `#`); `ignorePattern` regex for framework
    boilerplate (handler signatures, DI providers); `minTokens` as the primary knob.
  - **Fires:** Post-work of every phase, as a gate step (like /lint + pytest); manual anytime;
    NO own schedule — code only changes in phases. Finding flow: 2nd copy → recorded, nothing
    done (rule of three); 3rd copy → cheap = merge right there (own commit) + ast-grep rule,
    else → `### dry` row (month started).
- **INITIAL ADOPTION — baseline + ratchet (LOCKED, owner 2026-07-08; solves the «море работы на
  первом Post-work» wave):** at the mechanism's Execute, ONE command snapshots existing jscpd
  findings into `tooling/dry/baseline.json` (in git) as FINGERPRINTS, not counts — fragment text
  hash + file set (NOT line numbers — they churn). **ruff-size violations are NOT in
  baseline.json** (refuter fix: ruff has no baseline mechanism — ruff#1149 — and a side-file would
  make `/lint`/audits disagree with the dry gate by construction): the C901/PLR wave is absorbed
  ONCE via `ruff check --add-noqa` (committed, diffable), then ratcheted by a shrink-only
  noqa-count drift-lock — ONE mechanism that `/lint`, audits, editors and the dry gate all see.
  Gate rule: RED only for findings NOT in the snapshot — old debt blocks nothing. RATCHET: the
  gate script auto-removes snapshot entries that disappeared (one-way shrink); it REFUSES to add
  new entries (new debt is fixed, never legalized); manual additions forbidden (frozen-judge
  principle, cf. SELFOPT §15.2); the sole manual action is a `waived: <reason>` field on an entry
  (baseline is JSON — no literal strike-through; refuter fix), visible in the commit diff for
  owner review. **TWO legal escape hatches (refuter fix — without them the ratchet deadlocks):**
  (a) touching one copy of an old clone diverges its fingerprint — the entry may be REWRITTEN
  (old hash → diverged hash) in the same commit, diff-visible; (b) engine upgrade → owner-reviewed
  one-commit rebaseline. **(d) part-3's card-coverage lock ships STAGED** (refuter fix: ~113
  `libs/` modules vs 2 pilot cards would redden the first Post-work — the exact wave this section
  solves): lock 1 (cited paths exist) hard from day one; lock 2 starts as a shrink-only
  missing-cards allowlist — the baseline principle applied to the mechanism itself. BURN-DOWN of old debt: (a) Design of every phase
  peeks at the snapshot for ITS files → cheap items become preparatory plan tasks (owner's idea);
  (b) boy-scout on Execute — touched a file, clear its snapshot findings (that file only);
  (c) untouched corners keep their debt indefinitely — correct per Fowler (debt in rarely-touched
  code may go unpaid). `git log` of baseline.json = the debt burn-down chart for free. Industry
  validation: SonarQube's default quality gate is exactly «duplication on NEW code ≤3%».

## 7. Constraints & relations

- **Owner-governed — PART-2 EXCEPTION GRANTED (LOCKED, owner 2026-07-08):** the owner explicitly
  authorized Claude to CREATE and EDIT the skills of THIS mechanism (the `dry` skill + its card
  files) autonomously — no per-edit ask; card updates land in the same commit as the component
  change. Scope is THIS mechanism's skills only («в этом случае разрешаю клоду создавать и править
  скилы»); all OTHER skills/rules stay owner-governed as before. **Recorded in CLAUDE.md as the
  third standing NARROW exception (applied 2026-07-08, owner-approved wording).** Part 5 (edits to
  dev-* skills) still ships as diffs for owner approval.
- **SELFOPT §15.3** (component-catalog) overlaps in intent; this mechanism is built daytime-now,
  independent of it. If SELFOPT ever ships, ITS maintenance duties can absorb this — not our concern.
- **House precedents reused:** registry-table + keep-in-sync + drift-lock (`timezone.md`,
  `templates.md` §12); ledger gates (`require-selfverify.sh`); `/prove-pure-move`; CLAUDE.md DRY
  rule (`common/` → `libs/`, rule of three) — part 4 makes it computed instead of remembered.
- **Owner rule for these discussions (memory `feedback-verify-claims-online`):** no factual claim
  without explicit evidence — say «посмотрю в интернете» and verify (web agents pre-approved;
  NOT /deep-research).

## 8. Next steps

1. ~~Discussion rounds with the owner~~ **DONE 2026-07-08 — all 6 parts agreed** (this doc holds
   every LOCKED decision). Small tails LEFT FOR DESIGN: exact part-5 diff texts for dev-* skills
   (owner-approval diffs) — **incl. the dev-post-work step list (scan → rule-tests → jscpd gate →
   registry regen → do-or-drop sweep) and the hook-vs-prose decision for the Plan ledger line
   (the hook is owner territory)**; `apps/*/common/` card-lock softness (warning vs failure);
   file-length cap (custom drift-lock or skip); jscpd `mode` (mild vs weak) + install/pin channel
   + evaluate jscpd's first-party `dry-refactoring` agent skill; exact card format template;
   **refuter-added tails:** «public libs module» definition + the ladder-level enum; the registry
   one-liner's source (docstring extraction — hand-writing into a generated file is banned by its
   own header); month-clock storage for demotion candidates = a backlog `### dry` row (hand-offs
   are ephemeral); the pairs→classes gate script's home + its tests; import-linter's part/home +
   decision vs the existing regex boundary drift-locks (avoid a DRY violation inside the DRY
   mechanism); Ponytail = github.com/DietrichGebert/ponytail (URL was missing).
2. When all parts agreed → formal `dev-design` phase (fresh session) referencing this doc → Plan →
   Execute (folders, rules, scripts, gates as owner-approved diffs).
3. First real content: backfill rules/cards for the fix-2a extractions (`card_ops`,
   `post_topic_anchor`) as the pilot.
4. ~~LAST step: governance moves to a skill~~ **SPLIT OUT (owner 2026-07-08) into its own
   project — `edit-rights-governance`** (backlog row + WIP doc
   `2026-07-08-edit-rights-governance-design.md`), which supersedes this step entirely: three-floor
   architecture (проза/железо/приказы), TWO skills (`edit-rights` + `skill-crafting`), CLAUDE.md
   lock-line, retro STRUCTURE dimension. Dry's Execute runs under CURRENT rules (exception 3 is
   sufficient for its own skills).
5. Order at skill creation (LOCKED): `skill-creator` (scaffold + description optimization +
   trigger eval) → immediately `/harden-skill` on it (owner pre-authorized 2026-07-08) — double
   lock: found reliably + steps not skippable.
