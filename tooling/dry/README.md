# tooling/dry — the code-reuse (DRY) mechanism

LANGUAGE POLICY: everything in this mechanism — code, comments, rule messages,
docs — is English-only; the sole legal Cyrillic is the glossary's RU
query-alias data (the table column in the dry SKILL.md).

Dev-only machinery that keeps the codebase on the "less code, better code" track:
it blocks NEW duplication and NEW oversize, surfaces reuse candidates, and never
blocks on old debt. It is NOT imported by the bot, never ships in the prod image
(`tooling` is in `.dockerignore`), and is exempt from structlog/error-topic rules —
scripts print one-line verdicts to stdout; `tests/tooling/dry/` locks behaviour.

## The parts (dry-1 shipped 1–4+6, dry-2 shipped 5 (extended by dry-3), dry-3 shipped 7–12)

1. **ast-grep blacklist** (`ast-grep/`) — one YAML rule per "old → new"
   migration decision; an error-severity hit anywhere = red gate. A permanent
   `dry-canary` warning-rule must ALWAYS hit its fixture — a scan with zero canary
   findings means the harness is broken (wrong CWD, config typo), never a clean repo.
2. **`dry` catalog skill** (`.claude/skills/dry/`) — curated cards describing
   reusable components (what to use, extension points, recorded "NOT for" verdicts).
   A card update ships in the SAME commit as the component change.
3. **Consumer registry** (`registry/` → `docs/system/dry-registry.md`) — generated
   by grimp from the real import graph: component → consumers → ladder level, plus
   machine demote/promote candidate lists. Four drift-locks keep cards, registry and
   tree in sync. HONEST LIMIT: promote-to-`libs/` (a component that SHOULD move up)
   is not machine-detectable — the registry only reports import counts; the human
   (or the `dry` skill at Design/Plan) makes the call.
4. **SIZE axis** — ruff `C901`/`PLR0912`/`PLR0913`(max-args=8)/`PLR0915` enabled
   repo-wide; the pre-existing violation wave is absorbed once via `--add-noqa`
   (one mechanical commit) and then ratcheted: `size_ratchet.py` locks noqa counts
   shrink-only and caps files at 1000 lines (allowlist for the pre-existing
   violators, also shrink-only); check.sh runs `--shrink` then `--check`
   (growth reds the gate).
5. **dev-* skill gates** (shipped in dry-2/dry-3) — the reuse gates wired into
   `dev-design`/`dev-plan`/`dev-execute`/`dev-post-work` + the
   `require-selfverify.sh` hook: a NEW design doc must carry a line-anchored
   `Reuse verdict:` citing ≥1 backticked catalog key (or the honest
   `build new (no catalog neighbour — <why>)` hatch) AND a non-empty
   `## New components/concepts` section with the probe report pasted under it.
6. **jscpd clone radar** (`jscpd/`) — weak-mode copy-paste detector over
   `apps/ libs/`; `gate.py` compares content-addressed fingerprints against
   `baseline.json` and reds ONLY new clones; union-find clone classes with
   ≥3 locations print as rule-of-three candidates (report-only).

## The dry-3 symbol layer

7. **Symbol index** (`symbols/engine.py` + `symbols/build_symbols.py` →
   generated `docs/system/dry-symbols/<package>.md`, one shard per package).
   `engine.py` is the ONLY griffe import site (a griffe swap touches one file);
   scope = MEDIUM minus noise: public module-level functions, value types,
   errors, constants, service classes + their public methods — excluding
   `/providers/` files, module-level functions in `/handlers/` files,
   `StatesGroup`/`CallbackData` subclasses, and value-type methods.
   Regen prints the delta vs the last commit + per-shard stats; `--check`
   re-renders in memory and reds on hand edits or stale shards, EXCLUDING the
   volatile `<!-- generated: … -->` header line — so a sha-only diff never
   reds, and a real drift self-heals by rerunning the regen step. Machine
   consumers NEVER parse the shards — they call `engine.collect_symbols()`
   live; the shards are for human/Design reading only.
8. **W4 docstring ratchet** (`symbols/check_new_symbols.py` +
   `symbols/baseline.json` — NOTE: a DIFFERENT file from the jscpd
   `tooling/dry/baseline.json`). Every NEW in-scope public symbol (CONST is
   exempt) needs a one-line EN docstring, or a trailing
   `# dry: skip -- <reason ≥20 chars, non-stub>` hatch on its def/class line.
   Legacy debt lives in the shrink-only baseline. Hatches are found via
   tokenize COMMENT tokens (a hatch-shaped string literal is data, not a
   hatch); a dead hatch reds `--check`; `--prune` (an explicit local command,
   not a gate step) deletes dead hatches; the suite drift-lock
   `tests/tooling/dry/test_symbol_docstrings.py` is the second trigger.
9. **Reuse probe** (`probe/reuse_probe.py` + `probe/sources/`) — the
   design-time search: 4 sources (live symbol walk · registry rows · raw code
   lines · feature specs/FEATURES.md), glossary-expanded queries (RU→EN via
   the `dry` skill's naming table, `probe/glossary.py`), liveness ranking
   (registry consumers + git recency), catalog-card pointers for carded hits
   (`== catalog cards ==` → the `cards-*.md` shard to read), duplicate-family
   radar section, honest truncation line, exit 0 always. KPI counters (`probe/kpi.py` +
   `probe/kpi.json`) count runs/hits/misses — `print` never writes.
10. **Family clusters** (`probe/clusters.py`) — composes the jscpd gate's
    union-find into design-time families («family of K + your design adds the
    K+1th → extraction moment»); jscpd version read at runtime from the ONE
    `JSCPD_VERSION` pin in check.sh.
11. **Cards freshness** (`cards_freshness.py`) — the back wall: a card
    stamped `**Card scope:** paths … · verified <sha>` is STALE once any
    scope path changed after that sha; `--check` reds the gate until it is
    re-read and restamped.
12. **Feature index** (`features/build_feature_index.py` → generated
    `docs/system/FEATURES.md`) — one row per spec file under
    `docs/system/apps/**` + `docs/system/libs/**`: H1 name, first-prose-line
    description (missing → debt counter ⚠️), git last-modified date
    (untracked → `—`). Zero hand-typed fields.

## The `tooling/` scaling rule

**1 mechanism = 1 folder** in `tooling/`, one folder per detail inside the
mechanism's folder (e.g. `dry/ast-grep/`, `dry/jscpd/`, `dry/registry/`).
Promotion is symmetric: machinery that outgrows dev-only life moves OUT of
`tooling/` into its proper home (`scripts/`, `libs/`, own top-level) with a normal
design cycle — `tooling/` never becomes a second `libs/`.

## File map

```
tooling/dry/
├── README.md               # this file
├── check.sh                # THE gate entry point — the only thing Post-work calls
├── baseline.json           # jscpd debt snapshot (fingerprints) — committed, ratcheted
├── size-baseline.json      # noqa counts + >1000-line allowlist — committed, ratcheted
├── size_ratchet.py         # SIZE counting lib + --snapshot/--shrink/--check CLI
├── ast-grep/
│   ├── sgconfig.yml        # ruleDirs: [rules]; testConfigs: [{testDir: rule-tests}]
│   ├── RULE_TEMPLATE.md    # rule-authoring checklist (FN traps)
│   ├── canary/canary_fixture.py   # TRACKED — gitignored dirs are not walked
│   ├── rules/              # 1 YAML = 1 "old → new" decision (+ dry-canary.yml)
│   └── rule-tests/         # 1 test file per rule
├── cards_freshness.py      # card scope/verified back wall (--check reds)
├── jscpd/
│   ├── config.json         # detection knobs ONLY (scan roots are CLI args — path trap)
│   ├── gate.py             # pairs→classes + baseline + ratchet
│   └── selftest/           # committed 2-file clone — the jscpd analogue of the canary
├── registry/
│   ├── config.py           # zones + exclusion list with reasons
│   ├── cards.py            # dry-skill card parser (+ Card scope line)
│   └── build_registry.py   # grimp generator → docs/system/dry-registry.md
├── symbols/
│   ├── engine.py           # the ONLY griffe import — Symbol extraction
│   ├── build_symbols.py    # shard generator → docs/system/dry-symbols/ + --check
│   ├── check_new_symbols.py  # W4 docstring ratchet + hatches CLI
│   └── baseline.json       # undocumented legacy ids — committed, shrink-only
├── probe/
│   ├── reuse_probe.py      # the 4-source design-time probe CLI
│   ├── glossary.py         # dry-skill naming-table parser + query expansion
│   ├── clusters.py         # jscpd pairs → families (composes gate.clone_classes)
│   ├── kpi.py / kpi.json   # probe run/hit/miss counters — committed
│   └── sources/            # symbols · registry · live_code · features
└── features/
    └── build_feature_index.py  # spec index generator → docs/system/FEATURES.md
```

Generated artifacts staged by the gate (committed, regen-only):
`docs/system/dry-registry.md`, `docs/system/dry-symbols/*.md`,
`docs/system/FEATURES.md`, `tooling/dry/baseline.json`,
`tooling/dry/size-baseline.json`, `tooling/dry/symbols/baseline.json`,
`tooling/dry/probe/kpi.json` (ride-along — the probe bumps it, the gate only
stages it).

`tooling/` itself is OUT of the index/ratchet scope (scan roots are `apps/`
`libs/`) — its docstring discipline is convention, not a gate.

## Running the gate

```bash
tooling/dry/check.sh
```

One command, run from anywhere (it pins its own CWD to the repo root — ast-grep
`files:` globs for `apps/**`/`libs/**` and jscpd scan roots resolve against the
CWD; globs for files inside `tooling/dry/ast-grep/` itself are projectDir-relative
— plan C13). It scans the
blacklist, greps the canary, runs rule-tests, self-tests the jscpd harness, diffs
the radar against `baseline.json`, regenerates the registry (`--check` too),
shrinks the SIZE
ratchets, then runs the dry-3 chain — 7a symbols regen + `--check`, 7b docstring
ratchet (`--check` → `--shrink`; a dead hatch reds `--check`), 7c cards
freshness (`--check`; a stale stamp reds), 7d feature index regen (`--check` too), 7e probe KPI print — and
stages the regenerated artifacts (lockfile behaviour). Exit 0 = green. jscpd's exact version is pinned
in ONE place: `JSCPD_VERSION` in `check.sh` (`probe/clusters.py` reads it at
runtime).
NEVER call bare `sg` — `/usr/bin/sg` is util-linux setgroups; always
`uv run ast-grep`.

## Baseline & ratchet rules

- **RED only for NEW findings** — anything in the snapshot is old debt and blocks
  nothing.
- **Shrink-only, automatic:** the gate auto-removes baseline entries that healed
  and lowers noqa counts that dropped; it REFUSES to add entries. New debt is
  fixed, never legalized; manual additions are forbidden (frozen-judge principle).
- **Shrink is DEFERRED while anything is new** — a stale entry is often the
  PRE-rotation twin of a fingerprint the SAME run reports as new (the phase
  deleted the clone's closer copy, or edited lines near it, so the content hash
  moved). Removing it there would make that false "new" permanent after one run.
  The gate keeps stale entries until a run reports zero new fingerprints — accept
  the rotated ones, fix the real ones — and shrinks them then.
- **`waived: <reason>`** — the sole legal manual edit on a baseline entry
  (informational metadata, visible in the commit diff for owner review); the
  gate stamps it for you when `--accept-pair` is given `--reason <text>`.
- **Two escape hatches** (without them the ratchet deadlocks):
  (a) touching one copy of an old clone diverges its fingerprint — the entry is
  REKEYED (old hash → diverged hash) by the gate itself, in one diff-visible
  write, NEVER by hand-editing `baseline.json`:
  `uv run python -m tooling.dry.jscpd.gate <report.json> --accept-pair '<key>'
  [--reason <text>]` (repeatable). The key is the `key:` line the gate prints
  under its NEW clone; a key absent from the current scan is refused, so the
  hatch cannot legalize debt the radar does not see, and the now-stale entry is
  dropped in the same write;
  (b) engine upgrade (or fingerprint-algorithm change — the `schema` field) →
  owner-reviewed one-commit rebaseline: DELETE the baseline file first, then
  `--snapshot` (snapshot refuses to overwrite an existing file).
- **Dead hatches — explicit prune:** `--check` reporting a dead hatch → run
  `uv run python -m tooling.dry.symbols.check_new_symbols --prune` locally and
  commit the deletion — the gate never rewrites `apps/`/`libs/` source.
- **Boy-scout burn-down:** touched a file → clear its snapshot findings / cheap
  noqas (that file only). Untouched corners keep their debt indefinitely — correct
  per Fowler. `git log` of the baselines is the burn-down chart for free.
- New `tooling/**` code is never noqa'd for the ratchet codes — keep functions
  under the thresholds.

## `### dry` backlog rows — the do-or-drop month clock

Reuse candidates (jscpd rule-of-three classes, registry demote lines, deferred
rule migrations) become rows in a `### dry` section of
`docs/development/backlog.md` (created with the first real candidate). Row format:
`| <candidate — plain words> | added YYYY-MM-DD · source: … | <files> |`.
At Post-work, any row older than 1 month is DO-OR-DROP: schedule it into a phase
or delete the row — the list never silts up.
