# tooling/dry — the code-reuse (DRY) mechanism

Dev-only machinery that keeps the codebase on the «меньше кода, лучше код» track:
it blocks NEW duplication and NEW oversize, surfaces reuse candidates, and never
blocks on old debt. It is NOT imported by the bot, never ships in the prod image
(`tooling` is in `.dockerignore`), and is exempt from structlog/error-topic rules —
scripts print one-line verdicts to stdout; `tests/tooling/dry/` locks behaviour.

## The six parts (phase dry-1 scope)

1. **ast-grep blacklist** (`ast-grep/`) — one YAML rule per «старое → новое»
   migration decision; an error-severity hit anywhere = red gate. A permanent
   `dry-canary` warning-rule must ALWAYS hit its fixture — a scan with zero canary
   findings means the harness is broken (wrong CWD, config typo), never a clean repo.
2. **`dry` catalog skill** (`.claude/skills/dry/`) — curated cards describing
   reusable components (what to use, extension points, recorded «НЕ для» verdicts).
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
   violators, also shrink-only).
5. **dev-* skill gates** — NOT here; that is phase dry-2 (strictly after dry-1).
6. **jscpd clone radar** (`jscpd/`) — weak-mode copy-paste detector over
   `apps/ libs/`; `gate.py` compares content-addressed fingerprints against
   `baseline.json` and reds ONLY new clones; union-find clone classes with
   ≥3 locations print as rule-of-three candidates (report-only).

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
│   ├── rules/              # 1 YAML = 1 «старое → новое» decision (+ dry-canary.yml)
│   └── rule-tests/         # 1 test file per rule
├── jscpd/
│   ├── config.json         # detection knobs ONLY (scan roots are CLI args — path trap)
│   ├── gate.py             # pairs→classes + baseline + ratchet
│   └── selftest/           # committed 2-file clone — the jscpd analogue of the canary
└── registry/
    ├── config.py           # zones + exclusion list with reasons
    ├── cards.py            # dry-skill card parser
    └── build_registry.py   # grimp generator → docs/system/dry-registry.md
```

## Running the gate

```bash
tooling/dry/check.sh
```

One command, run from anywhere (it pins its own CWD to the repo root — ast-grep
`files:` globs for `apps/**`/`libs/**` and jscpd scan roots resolve against the
CWD; globs for files inside `tooling/dry/ast-grep/` itself are projectDir-relative
— plan C13). It scans the
blacklist, greps the canary, runs rule-tests, self-tests the jscpd harness, diffs
the radar against `baseline.json`, regenerates the registry, shrinks the SIZE
ratchets, and stages the regenerated artifacts (lockfile behaviour). Exit 0 =
green. jscpd's exact version is pinned in ONE place: `JSCPD_VERSION` in `check.sh`.
NEVER call bare `sg` — `/usr/bin/sg` is util-linux setgroups; always
`uv run ast-grep`.

## Baseline & ratchet rules

- **RED only for NEW findings** — anything in the snapshot is old debt and blocks
  nothing.
- **Shrink-only, automatic:** the gate auto-removes baseline entries that healed
  and lowers noqa counts that dropped; it REFUSES to add entries. New debt is
  fixed, never legalized; manual additions are forbidden (frozen-judge principle).
- **`waived: <reason>`** — the sole legal manual edit on a baseline entry
  (informational metadata, visible in the commit diff for owner review).
- **Two escape hatches** (without them the ratchet deadlocks):
  (a) touching one copy of an old clone diverges its fingerprint — the entry may
  be REWRITTEN (old hash → diverged hash) in the same commit, diff-visible;
  (b) engine upgrade (or fingerprint-algorithm change — the `schema` field) →
  owner-reviewed one-commit rebaseline: DELETE the baseline file first, then
  `--snapshot` (snapshot refuses to overwrite an existing file).
- **Boy-scout burn-down:** touched a file → clear its snapshot findings / cheap
  noqas (that file only). Untouched corners keep their debt indefinitely — correct
  per Fowler. `git log` of the baselines is the burn-down chart for free.
- New `tooling/**` code is never noqa'd for the ratchet codes — keep functions
  under the thresholds.

## `### dry` backlog rows — the do-or-drop month clock

Reuse candidates (jscpd rule-of-three classes, registry demote lines, deferred
rule migrations) become rows in a `### dry` section of
`docs/development/backlog.md` (created with the first real candidate). Row format:
`| <candidate — plain words> | добавлено YYYY-MM-DD · источник: … | <files> |`.
At Post-work, any row older than 1 month is DO-OR-DROP: schedule it into a phase
or delete the row — the list never silts up.
