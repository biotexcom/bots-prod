# tooling-dry-1 Implementation Plan

> **For agentic workers:** execute task-by-task, in order, in MAIN context (subagents
> FORBIDDEN at Execute — process.md). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the daytime code-reuse mechanism `tooling/dry/` — ast-grep blacklist
(+canary), jscpd clone radar (baseline+ratchet), grimp-generated registry (4 drift-locks),
SIZE-axis ruff ratchets, `@deprecated` mypy layer, the `check.sh` gate entry point, and the
`dry` catalog skill with 3 pilot cards.

**Architecture:** dev-only scripts under `tooling/dry/` (never imported by the bot, exempt
from structlog/error-topic — design §4.10/§4.12); tests under `tests/tooling/dry/` import
them via the editable-install `.pth` (`/root/clinic-bot` is on `sys.path` — proven, see
Clarify log C1). Generated artifacts: `docs/system/dry-registry.md`,
`tooling/dry/baseline.json`, `tooling/dry/size-baseline.json` — lockfile behaviour (regen
+ stage inside `check.sh`, never per-commit).

**Tech stack:** ast-grep-cli 0.44.1 (uv dev-dep) · jscpd 5.0.12 (pinned `npx -y`, no
package.json) · grimp 3.15 (uv dev-dep) · ruff C901/PLR091x + `--add-noqa` · mypy
`deprecated` error code · stdlib `ast`/`hashlib`/`argparse`.

**Design:** `docs/development/plans/2026-07-08-tooling-dry-design.md` (READ FIRST).
**Seed concept (LOCKED decisions):** `docs/development/plans/2026-07-08-dry-tooling-design.md`.
**Phase scope:** design changes **1–9 + 11–12** (change 10 = PHASE dry-2 — NOT here).

## Global constraints

- Python 3.13; `uv` for deps; ruff line-length 88 (every Python/bash/toml/json snippet
  below fits; YAML rule `message:` strings exceed it — YAML is not ruff-linted).
- `tooling/` is dev-only: add `tooling` to `.dockerignore` (T1). NOT gitignored.
- NO dev-* skill / hook / CLAUDE.md / `.claude/rules/*` edits — that is phase dry-2.
  Sole `.claude/` write allowed: `.claude/skills/dry/**` (CLAUDE.md standing exception 3).
- jscpd version string lives in ONE place: `check.sh` (`JSCPD_VERSION="5.0.12"`).
- Every blacklist rule ships `severity: error`; sole exception `dry-canary` (= `warning`
  + `files:` glob + output-grep check) — design §4.2.
- All scans/gates run from repo root (`cd "$(git rev-parse --show-toplevel)"` pin);
  NEVER call bare `sg` (`/usr/bin/sg` is util-linux setgroups, not ast-grep).
- Generated files carry a «DO NOT EDIT BY HAND» header; hand edits are banned by lock 3.
- Commits: scope `dry` (`feat(dry): …`, `test(dry): …`, `chore(dry): …`) — Execute
  checkpoint commits are pre-authorized. NO push, NO deploy.

## Context briefing — skill audit trail (dev-plan §2)

READ in full this session: `python-idioms` (script code style — pathlib/EAFP/guards),
`error-handling-patterns` (narrow catches, fail-fast, exit-code discipline),
`structured-logging` (to justify the exemption: dev scripts print verdicts, no structlog),
`python-testing-strategies` (AAA, parametrize, factory fixtures, conftest layering),
`test-quality` (union-find is real logic → hand-built edge fixtures; hypothesis optional).
SKIPPED with proof: `python-layered-architecture` (no app-layer code added; the one
`apps/` edit reuses an existing helper in place), `python-design-patterns` (no new class
hierarchy/abstraction — procedural scripts + frozen dataclasses), `async-python-patterns`
(all scripts sync; no event loop), `telegram-features`/`mock-telegram-server` (no new
Telegram API surface — T6 swaps a call to an existing tested helper), `postgres-patterns`/
`redis-patterns` (no DB/Redis), `fastapi-patterns` (no api/ routes), `python-performance`
(measured runtimes: grimp 0.026 s / jscpd 0.78 s / ast-grep <1 s — no hot path),
`docker-patterns`/`docker-networking-images` (one `.dockerignore` line, no
image/compose change). `context7`: no library with an unverified surface — all four
external tools were probed LIVE on this box this session (ledger below); `tighten-types`/
`try-except` are Execute-time audits (dev-execute).

## External-API verification ledger (dev-plan §3 — all proven LIVE 2026-07-08, this session)

- **ast-grep-cli 0.44.1** (source: installed via `uvx --from ast-grep-cli`, spike rules
  re-run): `ast-grep --version` → 0.44.1 ✓; `scan -c <sgconfig> <path>` with an
  error-severity hit → **exit 1**; warning-severity hit → exit 0; `test -c <sgconfig>
  --skip-snapshot-tests` with a `[Missing]` invalid → **exit 4**, without the flag →
  `[Wrong] No baseline found`; rule-level `files:` globs: CORRECTED at Execute — see C13
  (projectDir-relative for in-project files, CWD-relative outside); walker respects `.gitignore` → canary fixture must be
  tracked; pattern `$X.f($$$A)` matches BOTH `await x.f(...)` and bare `x.f(...)` (probe:
  2/2 matches) — closes the spike's `[Missing]` bare-call class. Config keys used:
  `ruleDirs`, `testConfigs[].testDir` (paths relative to the file — spike sgconfig ✓).
  Retry/errors: local CLI, no network at scan time — non-zero exit IS the error surface.
- **jscpd 5.0.12** (source: `npx -y jscpd@5.0.12` run 3× this session): with
  `--config` (`minTokens:100, mode:"weak", ignore` globs) + positional roots `apps libs`
  from repo root → **86 clones / 3.25% / 420 files** (= design baseline size); scan-root
  args resolve vs CWD — wrong CWD → «0 files, exit 0» REPRODUCED this session; report
  JSON: `duplicates[].{firstFile,secondFile}.{name,start,end,startLoc,endLoc}` +
  `startLoc.{line,column,position}`; with `--absolute` `name` is absolute ✓;
  `endLoc.position` byte-slice of the file re-yields the fragment (len 358 probe ✓).
  Flags proven in `--help`: `--exit-code [<EXIT_CODE>]`, `--threshold`, `--no-gitignore`
  (we do NOT set it → `.gitignore` respected). NOTE: `fragment` was non-empty in this
  session's probes (design's spike saw it empty) — irrelevant: the gate never reads
  `fragment` (byte-slice fingerprints + location union-find, design §4.3; fragments are
  not byte-identical across pairs — 60/85 in the design spike — so grouping by them
  undercounts regardless).
- **grimp 3.15** (source: `uv run --with grimp` live): `grimp.build_graph("apps","libs")`
  → 536 modules in 0.026 s; `graph.modules`; `graph.find_modules_that_directly_import(m)`
  → set of importer dotted names — `libs.telegram.group_sender` → **11, all `apps.lab.*`**
  ✓. `get_import_details()` NOT used in dry-1 (no file:line column) — flagged, nothing
  deferred. Errors: `grimp.exceptions.ModuleNotPresent` on unknown module — build_registry
  only queries modules read from `graph.modules`/disk, so unreachable; no retry (local).
- **ruff 0.15.1** (source: `uv run ruff` live): `check apps libs --select
  C901,PLR0912,PLR0915 --statistics` → **52 / 9 / 38**; `--select PLR0913 --config
  'lint.pylint.max-args = 8'` → **44** (total wave = 143); `--add-noqa[=<REASON>]` flag
  exists in `--help` ✓. Config keys: `[tool.ruff.lint] select`,
  `[tool.ruff.lint.pylint] max-args`, `[tool.ruff.lint.per-file-ignores]`.
- **mypy 1.19.1** (source: `uv run mypy` live): `--enable-error-code=deprecated` on a
  scratch `@warnings.deprecated` call → `error: … is deprecated: use new_f [deprecated]`,
  **exit 1** ✓. pyproject key: `[tool.mypy] enable_error_code = ["deprecated"]`.
- **stdlib** `ast.parse`/`ast.get_docstring`, `hashlib.sha256`, `bytes.translate` —
  Python 3.13 stdlib (docs.python.org); exercised by T7/T9 unit tests.
- **skill-creator plugin** — installed:
  `/root/.claude/plugins/cache/claude-plugins-official/skill-creator/` ✓ (fallback if gone
  at Execute: design §5.6 — build everything else, leave T11 for a follow-up, hand-off note).
- **/harden-skill** — project skill exists: `.claude/skills/harden-skill/SKILL.md` ✓.

## Norms & safeguards

- **Typing (mypy --strict):** `LadderLevel(StrEnum)` = `feature|common|libs`; frozen
  `slots=True` dataclasses for `Card`, `RegistryRow`, `CloneLocation`; constant sets =
  `frozenset`; absence = `| None`; no `Any`, no bare `str` for closed sets.
- **Lint:** all new code passes ruff incl. the newly-enabled C901/PLR091x (keep functions
  small — do NOT noqa new code); `tooling/**` gets `per-file-ignores = ["T201"]` (scripts
  print verdicts by design).
- **Errors:** scripts fail LOUD — explicit `sys.exit(1)` with a one-line reason for gate
  verdicts; narrow `except` only where an expected condition exists (none needed — missing
  files are harness bugs → let the traceback surface); `check.sh` = `set -euo pipefail`.
- **Observability exemption (design §4.10):** dev-side scripts log to stdout for the
  session transcript — NO structlog, NO Telegram error topic, NO i18n;
  `tests/tooling/dry/` locks behaviour instead. Every sub-step prints a one-line verdict.
- **Invariants:** baseline/ratchet files only shrink automatically (gate auto-removes
  stale entries; REFUSES to add); generated registry is never hand-edited; canary checked
  by OUTPUT-GREP, never exit code; scan CWD always repo root.
- **Security:** no user input, no SQL, no secrets; jscpd fetched by pinned exact version.

## Clarify log (all closed — nothing open)

- **C1 tests-import mechanism (design §4.1 deferred detail):** RESOLVED — the editable
  install's `_editable_impl_call_bot.pth` puts `/root/clinic-bot` on `sys.path` (probe:
  `uv run python -c "import db.migrate, main"` → OK), so `import tooling.dry.…` works in
  pytest (importlib mode) AND `python -m tooling.dry.…` works from repo root. `tooling/`
  packages carry `__init__.py`; `tests/tooling/` mirrors with `__init__.py` (house
  convention — `tests/libs/__init__.py` exists).
- **C2 baseline-before-gate ordering:** design §4.11 lists the baseline snapshot as step 2
  and gate.py as step 5, but the fingerprint algorithm LIVES in gate.py → dependency-driven
  reorder: gate.py (T7) before the snapshot (T8). Pure sequencing, no design change.
- **C3 noqa-ratchet auto-shrink home:** design names only the test file; shrink needs a
  writer → `tooling/dry/size_ratchet.py` (counting lib + `--snapshot`/`--shrink` CLI),
  invoked by `check.sh`; the pytest lock imports the same counting functions (ONE
  mechanism). Adds one flat file to the §4.1 layout — documented in README.
- **C4 registry component key:** = the full DOTTED MODULE PATH (e.g.
  `apps.lab.features.board.card_ops`) — unambiguous across projects; card `###` headings
  carry the same key (lock 1 needs exact linkage). The design's short pilot names were
  informal labels.
- **C5 lock-2 allowlist seeding:** T9 seeds ALL 114 public libs modules
  (generated, not hand-typed); T11 shrinks it by `libs.telegram.group_sender` when its
  card lands (design's «113 of the 114» final state).
- **C6 pilot-rule-1 patterns drop `await`:** probe proved the awaited pattern misses the
  bare-call shape while the un-awaited pattern matches BOTH → rule uses `$SENDER.…`/bare
  patterns without `await`. Evidence-corrected technical tail, same class as the design's
  own union-find correction; the RULE_TEMPLATE checklist (both call shapes) demanded it.
- **C7 tombstone HTML-safety (T6):** migration adds `parse_mode="HTML"` to the cancel
  tombstone. Texts: `📅 Перенесено`/`❌ Отменено` + UZ + `program_emoji` + ` · ` +
  `format_day_month(...)` — no `<`/`>`/`&` (read live). The parse-mode boundary drift-lock
  (`tests/apps/lab/features/board/test_card_parse_mode_boundary.py`) does NOT anchor
  `send_service.py` (read in full) — no lock update needed. Existing cancel tests assert
  on `bot.edit_message_caption` kwargs that survive the helper → stay green.
- **C8 jscpd `fragment` non-empty this session** (design spike saw empty): design's
  mechanism never reads `fragment` — no impact (ledger note above).
- **C9 backlog `### dry` seed:** design §4.9 says «may create … if the owner-facing
  hand-off confirms» → the owner VETOED the only candidate (2026-07-08: group_sender gets
  a 2nd consuming project — врач/conduit — soon; correct home is `libs/`). T12 therefore
  seeds NOTHING; the section is created when the first REAL candidate lands (design §4.9);
  the veto is recorded in the group_sender card's «НЕ для» field (T11) so no future
  session re-proposes the demote.
- **C10 canary rule-test:** rule-tests exercise the matcher (not `files:` scoping) — T2
  ships a canary rule-test; if `ast-grep test` chokes on it at Execute, DELETE the test
  file (the real canary check is the output-grep in check.sh) and note in hand-off.
- **C11 knowledge-sync gate:** no system spec / manager skill / brain to sync — dev-only
  tooling with no trainee/manager-facing behaviour; `tooling/dry/README.md` is the doc.
- **C12 check.sh assembly point:** design change 8 has no §4.11 slot → T10, after every
  piece it calls exists.
- **C13 `files:` glob anchor (Execute 2026-07-09, live-probed 4 ways):** with `-c
  sgconfig.yml`, a scanned file INSIDE the sgconfig's projectDir is matched against its
  path RELATIVE TO THE PROJECTDIR (`tooling/dry/ast-grep`); a file OUTSIDE it is matched
  against its CWD-relative path. Therefore the canary rule's glob is `canary/**` (the
  planned `tooling/dry/ast-grep/canary/**` NEVER matches — probe: 0 hits), while T6's
  `apps/lab/**`/`apps/**`/`libs/**` globs + file-path `ignores:` work as written (probe:
  send_service.py:362 hit, card_ops.py ignored). The Plan-time claim «globs resolve vs
  the SCAN CWD» holds only for files outside the projectDir; the CWD pin in check.sh
  stays mandatory for exactly those rules. T2's rule snippet + harness-test assertion
  amended accordingly.
- **C14 check.sh CWD pin must anchor on the SCRIPT, not the caller's CWD (Execute
  2026-07-09, probe-caught):** the planned `cd "$(git rev-parse --show-toplevel)"` fails
  the plan's own negative probe — run from `/root` (not a git repo) `git rev-parse`
  errors out (`fatal: not a git repository`). Fix: resolve the repo from the script's
  own location: `cd "$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse
  --show-toplevel)"`. T10's script line + drift-lock assertion amended.

## Task graph

T1 skeleton → T2 ast-grep infra → T3 ruff wave → T4 size ratchets → T5 mypy deprecated
[P with T6] → T6 pilot rules + migration → T7 jscpd gate → T8 baseline snapshot →
T9 registry → T10 check.sh → T11 dry skill → T12 final green sweep (no backlog seed — C9).
Only T5 is truly independent (may run any time after T1); everything else is ordered by
data/file dependencies (design §4.11 adoption sequence, C2-adjusted).

---

### Task 1: Skeleton — folders, README, `.dockerignore`

**Files:**
- Create: `tooling/__init__.py`, `tooling/dry/__init__.py`,
  `tooling/dry/ast_grep_placeholder` — NO (nothing extra; only what's below)
- Create: `tooling/dry/README.md`
- Create: `tests/tooling/__init__.py`, `tests/tooling/dry/__init__.py`
- Modify: `.dockerignore` (append one line)

**Interfaces:** Produces the importable `tooling.dry` package every later task writes into.

- [ ] **Step 1: failing test** — `tests/tooling/dry/test_skeleton.py`:

```python
"""tooling/ is an importable dev-only package (dry-1 T1)."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def test_tooling_package_importable() -> None:
    import tooling.dry  # in-function on purpose: the import IS the assertion

    assert tooling.dry.__file__ is not None


def test_dockerignore_excludes_tooling() -> None:
    lines = (_ROOT / ".dockerignore").read_text().splitlines()
    assert "tooling" in lines


def test_readme_states_scaling_rule() -> None:
    text = (_ROOT / "tooling/dry/README.md").read_text()
    assert "1 mechanism = 1 folder" in text
```

  (No selected ruff family flags an in-function import — PLC0415 is not enabled; do NOT
  add a noqa, RUF100 would mark it unused.)
- [ ] **Step 2:** `uv run pytest tests/tooling/ -v` → FAIL (`ModuleNotFoundError: tooling`).
- [ ] **Step 3: implement** — create `tooling/__init__.py` + `tooling/dry/__init__.py`
  (each: one-line docstring, e.g. `"""Dev-time machinery — one folder per mechanism."""`);
  `tests/tooling/__init__.py` + `tests/tooling/dry/__init__.py` (empty); append `tooling`
  under the `optimizer` line of `.dockerignore` with the comment
  `# Dev-time machinery (DRY mechanism etc.) — never ships in the prod image`;
  write `tooling/dry/README.md` covering: what the mechanism is (6 parts, dry-1 scope),
  the tooling/ scaling rule (verbatim phrase «1 mechanism = 1 folder» in `tooling/`, one
  folder per detail inside, promotion symmetry), the file map (§4.1 of the design incl.
  `size_ratchet.py` + `jscpd/selftest/` — C3), how to run `check.sh`, the baseline/ratchet
  rules (auto-shrink, no manual adds, `waived:` field, two escape hatches, boy-scout),
  the do-or-drop month clock (`### dry` backlog rows), and the HONEST note that
  promote-to-`libs/` is not machine-detectable (design §4.4).
- [ ] **Step 4:** `uv run pytest tests/tooling/ -v` → 3 PASS.
- [ ] **Step 5:** `git add tooling tests/tooling .dockerignore && git commit -m "feat(dry): tooling/dry skeleton — package, README, dockerignore (T1)"`

**DoD:** `uv run python -c "import tooling.dry"` OK; image build ignores `tooling/`.
**Risk/rollback:** none — additive; `git revert`.

### Task 2: ast-grep — dev-dep, sgconfig, canary, RULE_TEMPLATE

**Files:**
- Modify: `pyproject.toml` (+`uv.lock`) via `uv add --dev "ast-grep-cli>=0.44.1"`
- Create: `tooling/dry/ast-grep/sgconfig.yml`, `tooling/dry/ast-grep/RULE_TEMPLATE.md`,
  `tooling/dry/ast-grep/canary/canary_fixture.py`,
  `tooling/dry/ast-grep/rules/dry-canary.yml`,
  `tooling/dry/ast-grep/rule-tests/dry-canary-test.yml`
- Test: `tests/tooling/dry/test_ast_grep_harness.py`

**Interfaces:** Produces `sgconfig.yml` consumed by T6/T10; canary id `dry-canary`
grepped by T10's check.sh.

- [ ] **Step 1:** `uv add --dev "ast-grep-cli>=0.44.1"` then `uv run ast-grep --version`
  → `ast-grep 0.44.1`.
- [ ] **Step 2: failing test** — `tests/tooling/dry/test_ast_grep_harness.py`:

```python
"""Harness drift-locks for the ast-grep half (dry-1 T2, design §4.2)."""

from pathlib import Path

import yaml  # PyYAML 6.0.3 — present transitively (proven at Plan)

_ROOT = Path(__file__).resolve().parents[3]
_AG = _ROOT / "tooling/dry/ast-grep"


def _rules() -> list[dict[str, object]]:
    return [
        yaml.safe_load((_AG / "rules" / p.name).read_text())
        for p in sorted((_AG / "rules").glob("*.yml"))
    ]


def test_canary_fixture_is_tracked_and_matchable() -> None:
    fixture = _AG / "canary" / "canary_fixture.py"
    assert "dry_canary_marker(" in fixture.read_text()


def test_every_rule_is_error_severity_except_canary() -> None:
    for rule in _rules():
        if rule["id"] == "dry-canary":
            assert rule["severity"] == "warning"
            assert rule["files"] == ["canary/**"]  # projectDir-relative — C13
        else:
            assert rule["severity"] == "error", rule["id"]


def test_every_rule_has_a_rule_test_file() -> None:
    for rule in _rules():
        assert (_AG / "rule-tests" / f"{rule['id']}-test.yml").exists(), rule["id"]
```

  NOTE: PyYAML 6.0.3 is importable in the venv today (proven at Plan). It is transitive —
  pin it as a direct dev-dep in Step 3: `uv add --dev "pyyaml>=6.0"` (a YAML-rule
  mechanism must not depend on a transitive accident).
- [ ] **Step 3:** `uv run pytest tests/tooling/dry/test_ast_grep_harness.py -v` → FAIL
  (no `tooling/dry/ast-grep` dir).
- [ ] **Step 4: implement** —
  `sgconfig.yml`:

```yaml
ruleDirs:
  - rules
testConfigs:
  - testDir: rule-tests
```

  `rules/dry-canary.yml`:

```yaml
id: dry-canary
language: python
severity: warning
message: CANARY — must ALWAYS hit its fixture; a scan with 0 canary findings = broken harness (wrong CWD / config typo), never a clean repo
rule:
  pattern: dry_canary_marker($$$ARGS)
files:
  - canary/**   # relative to the sgconfig projectDir — C13 (in-project files strip the prefix)
```

  `canary/canary_fixture.py`:

```python
"""ast-grep canary fixture — the dry-canary rule MUST always match the call below.

Never imported by anything; exists only so a scan reporting zero canary
findings proves the harness is broken (wrong CWD, config typo, gitignored
walk), never a clean repo. MUST stay git-tracked: ast-grep's walker
respects .gitignore.
"""


def dry_canary_marker(*args: object) -> None:
    """Exists so the module-level call below is a real, matchable call."""


dry_canary_marker("dry-canary")
```

  `rule-tests/dry-canary-test.yml`:

```yaml
id: dry-canary
valid:
  - dry_canary("not the marker")
invalid:
  - dry_canary_marker("dry-canary")
```

  `RULE_TEMPLATE.md` — the authoring checklist, verbatim items from design §4.2:
  (a) cover BOTH call shapes — write patterns WITHOUT `await` (`$X.f($$$A)` matches
  awaited AND bare calls — probed 2026-07-08); (b) relational rules: consider
  `stopBy: end`; (c) `files:` scope + `ignores:` for the legal site(s) — globs resolve
  vs the SCAN CWD (repo root, pinned by check.sh); (d) `severity: error` mandatory (sole
  exception: `dry-canary`); (e) ripgrep cross-audit — raw-text count vs rule hits, every
  difference explained; (f) `invalid:` corpus from the REAL extraction git diff, never
  invented; (g) rule file `rules/<id>.yml` + test `rule-tests/<id>-test.yml` in the SAME
  commit as the extraction.
- [ ] **Step 5:** `uv run pytest tests/tooling/dry/test_ast_grep_harness.py -v` → PASS.
- [ ] **Step 6: live harness check** —
  `uv run ast-grep scan -c tooling/dry/ast-grep/sgconfig.yml . | grep dry-canary` →
  the canary hit prints; `uv run ast-grep scan -c tooling/dry/ast-grep/sgconfig.yml . ;
  echo $?` → exit 0 (warning severity);
  `uv run ast-grep test -c tooling/dry/ast-grep/sgconfig.yml --skip-snapshot-tests` →
  exit 0 (canary test passes; apply C10 fallback if it errors).
- [ ] **Step 7:** `git add pyproject.toml uv.lock tooling/dry/ast-grep tests/tooling/dry/test_ast_grep_harness.py && git commit -m "feat(dry): ast-grep harness — dev-dep, sgconfig, canary, RULE_TEMPLATE (T2)"`

**DoD:** scan from repo root shows the canary; rule-tests green; severity lock green.
**Risk/rollback:** ast-grep single-maintainer risk accepted (design §4.7); revert = drop dir + dep.

### Task 3: SIZE axis — ruff C901/PLR091x enablement + one-shot noqa wave

**Files:**
- Modify: `pyproject.toml` (`[tool.ruff.lint]` select, new `[tool.ruff.lint.pylint]`,
  new `[tool.ruff.lint.per-file-ignores]`)
- Modify: ~140 files under `apps/` + `libs/` (mechanical `--add-noqa` — own commit)

**Interfaces:** Produces the noqa population T4 counts.

- [ ] **Step 1: red probe** — `uv run ruff check apps libs 2>&1 | tail -1` → currently
  `All checks passed!`; after the pyproject edit (Step 2) rerun → ~143 errors
  (52 C901 + 9 PLR0912 + 44 PLR0913 + 38 PLR0915 — measured 2026-07-08). That error wall
  IS the failing state TDD needs.
- [ ] **Step 2: edit `pyproject.toml`** — in `[tool.ruff.lint] select` append after
  `"RUF",`:

```toml
    "C901",    # mccabe complexity >10 — SIZE axis (dry design §4.5)
    "PLR0912", # too many branches >12
    "PLR0913", # too many args — house cap 8, see [tool.ruff.lint.pylint]
    "PLR0915", # too many statements >50
```

  and add (before `[tool.mypy]`):

```toml
[tool.ruff.lint.pylint]
# 5 (ruff default) false-flags legal house style: 5 FromDishka deps (handlers.md §2)
# + ~3 framework params. Measured 2026-07-08: 5→241, 8→44, 10→19. 8 = honest mirror.
max-args = 8

[tool.ruff.lint.per-file-ignores]
# Dev-side gate scripts print verdicts to stdout by design (dry design §4.10).
"tooling/**" = ["T201"]
```

- [ ] **Step 3: absorb the wave ONCE** —
  `uv run ruff check apps libs --select C901,PLR0912,PLR0913,PLR0915 --add-noqa`
  → prints `Added ### noqa directives`; then `uv run ruff check apps libs` →
  `All checks passed!`.
- [ ] **Step 4: sanity** — fast suite still green (noqa comments are runtime-inert):
  `uv run pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/ -q` → all pass.
- [ ] **Step 5:** `git add -A apps libs pyproject.toml && git commit -m "chore(dry): enable C901/PLR091x (max-args=8) + one-shot --add-noqa wave (T3)"`
  — own commit, diffable (design §4.11 step 3).

**DoD:** ruff green with new codes; wave visible as one mechanical commit.
**Risk/rollback:** revert the commit restores the old select; no runtime behaviour touched.

### Task 4: SIZE ratchets — `size_ratchet.py` + baseline + drift-locks

**Files:**
- Create: `tooling/dry/size_ratchet.py`, `tooling/dry/size-baseline.json`
- Test: `tests/tooling/dry/test_size_ratchets.py`

**Interfaces:**
- Produces: `count_noqas(root: Path) -> dict[str, int]` ·
  `overlong_files(root: Path) -> dict[str, int]` (repo-rel path → line count >1000) ·
  `load_baseline(path: Path) -> SizeBaseline` (frozen dataclass:
  `noqa: dict[str, int]`, `file_length_allowlist: frozenset[str]`) · CLI
  `python -m tooling.dry.size_ratchet --snapshot|--shrink|--check`.
- Consumed by: T10 check.sh (`--shrink`), the pytest lock (functions).

Constants: `RATCHET_CODES: frozenset[str] = frozenset({"C901", "PLR0912", "PLR0913",
"PLR0915"})`; `MAX_FILE_LINES = 1000` (pylint C0302 default; ruff has no such rule —
ruff#970); scan roots `apps/`, `libs/` only.

- [ ] **Step 1: failing tests** — `tests/tooling/dry/test_size_ratchets.py`:

```python
"""SIZE-axis ratchets: shrink-only noqa counts + file-length lock (dry-1 T4)."""

import json
from pathlib import Path

from tooling.dry.size_ratchet import (
    MAX_FILE_LINES,
    RATCHET_CODES,
    count_noqas,
    load_baseline,
    overlong_files,
)

_ROOT = Path(__file__).resolve().parents[3]
_BASELINE = _ROOT / "tooling/dry/size-baseline.json"


def test_noqa_counts_do_not_grow() -> None:
    baseline = load_baseline(_BASELINE)
    counts = count_noqas(_ROOT)
    for code in RATCHET_CODES:
        assert counts.get(code, 0) <= baseline.noqa[code], (
            f"{code}: new `# noqa: {code}` added — fix the code instead of "
            "suppressing (shrink-only ratchet, tooling/dry/README.md)"
        )


def test_no_file_exceeds_cap_outside_allowlist() -> None:
    baseline = load_baseline(_BASELINE)
    violators = overlong_files(_ROOT)
    fresh = set(violators) - set(baseline.file_length_allowlist)
    assert not fresh, f">{MAX_FILE_LINES}-line files (split them): {sorted(fresh)}"


def test_allowlist_entries_still_violate() -> None:
    # shrink-only hygiene: a healed file must leave the allowlist (check.sh --shrink)
    violators = overlong_files(_ROOT)
    baseline = load_baseline(_BASELINE)
    stale = set(baseline.file_length_allowlist) - set(violators)
    assert not stale, f"healed — run check.sh (--shrink) to drop: {sorted(stale)}"


def test_counting_is_per_code_occurrence(tmp_path: Path) -> None:
    pkg = tmp_path / "apps"
    pkg.mkdir()
    (pkg / "m.py").write_text(
        "def f():  # noqa: C901, PLR0915\n    pass\n"
        "def g():  # noqa: C901\n    pass\n"
    )
    counts = count_noqas(tmp_path)
    assert counts["C901"] == 2
    assert counts["PLR0915"] == 1


def test_snapshot_refuses_overwrite(tmp_path: Path) -> None:
    import subprocess
    import sys

    target = tmp_path / "b.json"
    target.write_text(json.dumps({"schema": 1}))
    proc = subprocess.run(
        [sys.executable, "-m", "tooling.dry.size_ratchet",
         "--snapshot", "--baseline", str(target)],
        capture_output=True, text=True, cwd=_ROOT, check=False,
    )
    assert proc.returncode == 1
    assert "exists" in proc.stdout + proc.stderr
```

- [ ] **Step 2:** `uv run pytest tests/tooling/dry/test_size_ratchets.py -v` → FAIL
  (`ModuleNotFoundError: tooling.dry.size_ratchet`).
- [ ] **Step 3: implement `tooling/dry/size_ratchet.py`** — module docstring (English,
  explains ratchet + shrink-only + who calls it); regex per line
  `re.search(r"#\s*noqa:([A-Z0-9, ]+)", line)` → split codes on comma → count members of
  `RATCHET_CODES`; `overlong_files` = `len(path.read_text().splitlines()) > MAX_FILE_LINES`
  over `sorted((root / "apps").rglob("*.py")) + sorted((root / "libs").rglob("*.py"))`
  (skip `__pycache__`; tolerate a missing root — unit tests build partial trees under
  `tmp_path`); `SizeBaseline` frozen dataclass; JSON schema:

```json
{
  "schema": 1,
  "noqa": {"C901": 52, "PLR0912": 9, "PLR0913": 44, "PLR0915": 38},
  "file_length_allowlist": [
    "apps/lab/services/lab_intake_service.py",
    "apps/potential/mcp_producer_tools.py"
  ]
}
```

  CLI (`argparse`, `--baseline` defaulting to the real path): `--snapshot` writes current
  counts + current violators, **exit 1 with message `… exists — rebaseline is an
  owner-reviewed commit: delete the file first` if the file exists**; `--shrink` lowers
  any count above the measured value and drops healed allowlist entries, prints
  `size ratchet: shrunk <details>` or `size ratchet: OK (nothing to shrink)`, exit 0;
  `--check` prints the comparison, exit 1 on growth (used manually). `main() -> int`,
  `if __name__ == "__main__": sys.exit(main())`.
- [ ] **Step 4: generate the real baseline** —
  `uv run python -m tooling.dry.size_ratchet --snapshot` → writes
  `tooling/dry/size-baseline.json` (noqa counts = the T3 wave — expect 52/9/44/38;
  allowlist = the two live violators: `apps/potential/mcp_producer_tools.py` (1169),
  `apps/lab/services/lab_intake_service.py` (1060) — next-largest is 963 < 1000, measured
  2026-07-08).
- [ ] **Step 5:** `uv run pytest tests/tooling/dry/test_size_ratchets.py -v` → all PASS.
- [ ] **Step 6:** `git add tooling/dry/size_ratchet.py tooling/dry/size-baseline.json tests/tooling/dry/test_size_ratchets.py && git commit -m "feat(dry): SIZE ratchets — noqa shrink-lock + 1000-line file cap (T4)"`

**DoD:** suite red if anyone adds a ratchet-code noqa or a >1000-line file; green today.
**Risk/rollback:** counts drift if T3 wave changes → regenerate via `--snapshot` after
deleting the file (diff-visible); revert = drop files.

### Task 5 [P]: `@deprecated` layer — mypy error code

**Files:** Modify: `pyproject.toml` (`[tool.mypy]`).

- [ ] **Step 1: edit** — add to `[tool.mypy]` (after `plugins`):

```toml
enable_error_code = ["deprecated"]
```

- [ ] **Step 2: verify red-capability + green-repo** — scratch probe (proven this session:
  a `@warnings.deprecated` call site errors, exit 1); repo has ZERO current
  `warnings.deprecated` uses (`grep -rn "warnings import deprecated\|@deprecated" apps libs`
  → empty) → `uv run mypy apps/lab/features/board/card_ops.py` stays clean.
- [ ] **Step 3:** `git add pyproject.toml && git commit -m "chore(dry): enable mypy deprecated error code — PEP 702 supersession layer (T5)"`

**DoD:** first future `@warnings.deprecated("use X")` marking makes every caller a mypy
error. **Risk/rollback:** none today (zero uses); revert the line.

### Task 6: Pilot rules + rule-tests + the send_service migration

**Files:**
- Create: `tooling/dry/ast-grep/rules/use-card-ops-edit-card-caption.yml`,
  `tooling/dry/ast-grep/rules/ban-dynamic-internal-import.yml`,
  `tooling/dry/ast-grep/rule-tests/use-card-ops-edit-card-caption-test.yml`,
  `tooling/dry/ast-grep/rule-tests/ban-dynamic-internal-import-test.yml`
- Modify: `apps/lab/features/board/card_ops.py` (widen `edit_card_caption_raw` `kb` param)
- Modify: `apps/lab/services/send_service.py:355-376` (migrate the tombstone edit)
- Tests (existing, must stay green): `tests/apps/lab/services/test_cancel_send.py`,
  `tests/apps/lab/features/board/test_card_ops.py`,
  `tests/apps/lab/features/board/test_card_parse_mode_boundary.py`

**Interfaces:**
- Consumes: T2's sgconfig; `edit_card_caption_raw(sender, group_id, message_id, caption,
  kb, *, log_event="lab_board_edit_failed")` in card_ops.
- Produces: `kb: InlineKeyboardMarkup | None` widening (runtime-compatible:
  `GroupSender.edit_message_caption` already takes `reply_markup: InlineKeyboardMarkup |
  None = None` — libs/telegram/group_sender.py:224).

- [ ] **Step 1: write the rules** —
  `rules/use-card-ops-edit-card-caption.yml` (patterns per C6 — no `await`):

```yaml
id: use-card-ops-edit-card-caption
language: python
severity: error
message: Правка caption мимо card_ops — используй card_ops.edit_card_caption / edit_card_caption_raw
note: |
  Новое место: apps/lab/features/board/card_ops.py::edit_card_caption(_raw)
  (сам подавляет _EDIT_ERRORS и логирует lab_board_edit_failed).
rule:
  any:
    - pattern: $SENDER.edit_message_caption($$$ARGS)
    - pattern: edit_message_caption($$$ARGS)
files:
  - apps/lab/**
ignores:
  - apps/lab/features/board/card_ops.py
```

  `rules/ban-dynamic-internal-import.yml`:

```yaml
id: ban-dynamic-internal-import
language: python
severity: error
message: Динамический импорт вне libs/core/discovery.py запрещён — grimp-реестр его не видит
note: |
  Auto-discovery живёт ТОЛЬКО в libs/core/discovery.py (handlers.md §6).
  Динамический импорт в другом месте = слепое пятно реестра потребителей.
rule:
  any:
    - pattern: importlib.import_module($$$ARGS)
    - pattern: pkgutil.$F($$$ARGS)
files:
  - apps/**
  - libs/**
ignores:
  - libs/core/discovery.py
```

  `rule-tests/use-card-ops-edit-card-caption-test.yml` (invalid = the REAL fix-2a shapes;
  bare-call shape included — C6 makes it match):

```yaml
id: use-card-ops-edit-card-caption
valid:
  - await edit_card_caption(sender, group_id=g, message_id=m)
  - await edit_card_caption_raw(sender, g, m, caption, kb)
invalid:
  - await self._sender.edit_message_caption(chat_id=g, message_id=m, caption=c)
  - await edit_message_caption(g, m, c)
  - sender.edit_message_caption(g, m, c)
```

  `rule-tests/ban-dynamic-internal-import-test.yml` (invalid from the real discovery.py
  lines 55/58):

```yaml
id: ban-dynamic-internal-import
valid:
  - import importlib
  - from importlib import metadata
invalid:
  - importlib.import_module(f".{module_info.name}", package_name)
  - pkgutil.iter_modules([package_path])
```

- [ ] **Step 2: RED — the live hit** (proven red at Plan time with the spike copy):
  `uv run ast-grep scan -c tooling/dry/ast-grep/sgconfig.yml . ; echo $?` → reports
  `apps/lab/services/send_service.py:362` + exit 1. Rule-tests green:
  `uv run ast-grep test -c tooling/dry/ast-grep/sgconfig.yml --skip-snapshot-tests` → exit 0.
  Ripgrep cross-audit (RULE_TEMPLATE (e)): `grep -rn "edit_message_caption" apps/lab
  --include="*.py"` → exactly card_ops.py (×2: def-adjacent doc + call) and
  send_service.py:362 — matches rule hits + ignores. For rule 2:
  `grep -rn "import_module\|pkgutil" apps libs --include="*.py"` → only
  libs/core/discovery.py (3 call sites) — all inside `ignores:`.
- [ ] **Step 3: migrate** — in `card_ops.py` widen the raw helper (type only, no logic):

```python
async def edit_card_caption_raw(
    sender: GroupSender,
    group_id: int,
    message_id: int,
    caption: str,
    kb: InlineKeyboardMarkup | None,
    *,
    log_event: str = "lab_board_edit_failed",
) -> None:
```

  and update its docstring's last line to note `kb=None` = strip the keyboard (the
  tombstone path). In `send_service.py` (the `try/except` block at 355-376): add
  `from apps.lab.features.board.card_ops import edit_card_caption_raw` to the existing
  card_ops import if present (else a new import line), replace the whole try/except with:

```python
        # Tombstone edit routes through card_ops (dry pilot rule) — the helper
        # owns the _EDIT_ERRORS suppress+warn; kb=None strips the keyboard.
        await edit_card_caption_raw(
            self._sender,
            cfg.group_id,
            send.board_message_id,
            body,
            None,
        )
```

  and remove the now-unused `TelegramBadRequest/TelegramNotFound/TelegramForbiddenError`
  imports IF this was their last use in the file (check with grep; `_edit_board_card`
  already routes through card_ops — ruff F401 will tell).
- [ ] **Step 4: GREEN** —
  `uv run ast-grep scan -c tooling/dry/ast-grep/sgconfig.yml . ; echo $?` → exit 0, canary
  still printed; `uv run pytest tests/apps/lab/ -q` → all pass (the cancel tests assert
  `bot.edit_message_caption` kwargs `chat_id/message_id/caption` — all survive; the
  tombstone gains `parse_mode="HTML"`, safe per C7); `uv run ruff check apps/lab` +
  `uv run mypy apps/lab/services/send_service.py apps/lab/features/board/card_ops.py` clean.
  FALLBACK if a cancel test reveals behaviour drift (design §4.2): revert the send_service
  hunk, add `ignores: [apps/lab/services/send_service.py]` to the rule + a `### dry`
  backlog row (month clock) — and say so in the hand-off.
- [ ] **Step 5:** `git add tooling/dry/ast-grep apps/lab tests/ && git commit -m "feat(dry): pilot rules + migrate send_service tombstone edit through card_ops (T6)"`

**DoD:** scan exit 0 with canary hit; both rule-tests pass incl. the bare-call invalid;
lab suite green. **Risk:** tombstone parse-mode flip — covered by existing cancel tests +
C7 analysis; rollback = the documented `ignores:` fallback.

### Task 7: jscpd gate — config, selftest fixture, `gate.py`, unit tests

**Files:**
- Create: `tooling/dry/jscpd/__init__.py`, `tooling/dry/jscpd/config.json`,
  `tooling/dry/jscpd/gate.py`,
  `tooling/dry/jscpd/selftest/clone_a.py`, `tooling/dry/jscpd/selftest/clone_b.py`
- Test: `tests/tooling/dry/test_jscpd_gate.py`

**Interfaces:**
- Produces: `fingerprint(pair: dict, repo_root: Path) -> str` ·
  `clone_classes(pairs: list[dict]) -> list[frozenset[CloneLocation]]` ·
  `apply_gate(pairs, baseline_path, repo_root) -> int` (exit code; auto-shrinks) ·
  CLI `python -m tooling.dry.jscpd.gate <report.json> [--baseline P] [--snapshot]`.
- Consumed by: T8 (`--snapshot`), T10 (check.sh).

`config.json` (ALL detection knobs live here — design §4.3; scan roots are positional
CLI args because the config-file `path` key resolves relative to the config dir —
EMPIRICAL trap):

```json
{
  "minTokens": 100,
  "mode": "weak",
  "ignore": ["**/db/migrations/**", "**/tests/**"]
}
```

`selftest/clone_a.py` == `clone_b.py` byte-identical (≥60 tokens so default minTokens 50
catches them), e.g. a docstring `"""jscpd harness self-test fixture — clone_b is a
byte-identical copy; check.sh asserts the radar sees this pair."""` + a 12-line typed
function `def _selftest_payload(...)` doing distinct arithmetic assignments and returning
a tuple. Both files identical apart from nothing (same content; module name differs only
by filename — jscpd tokenizes content, not names).

Fingerprint recipe (design §4.3, exact): per side —
`h = sha256(byte_slice.translate(None, delete=b" \t\r\n\x0b\x0c")).hexdigest()` where
`byte_slice = file_bytes[startLoc["position"] : endLoc["position"]]` (BYTE offsets —
Cyrillic-safe) and `p = absolute name relativized to repo root`; sides sorted by
`(p, h)`; key = `f"{p1}@{h1}|{p2}@{h2}"`. Baseline JSON:

```json
{"schema": 1, "entries": {"<key>": {}, "<key2>": {"waived": "reason"}}}
```

Gate semantics: report fingerprints ∩ baseline = old debt (never red, `waived` is
informational metadata preserved as-is); report ∖ baseline = NEW → print each pair
(paths + `start`-`end` lines) → exit 1; baseline ∖ report = healed → auto-remove +
rewrite file (one-way shrink), print count; gate NEVER adds entries (escape hatch (a) —
a diverged old clone — is a manual, diff-visible baseline edit; schema mismatch ≠ 1 →
exit 1 «rebaseline event»). `--snapshot`: write all current fingerprints; **exit 1 if the
baseline exists** (rebaseline = owner-reviewed: delete first). Union-find: nodes =
`CloneLocation(file: str, start: int, end: int)` (frozen, slots) from `startLoc["line"]`/
`endLoc["line"]`; per file, transitively-overlapping intervals merge into one canonical
node first; then union the pair edges; classes with ≥3 distinct canonical locations print
under `== rule-of-three candidates ==` (report-only — the human files a `### dry` row).

- [ ] **Step 1: failing tests** — `tests/tooling/dry/test_jscpd_gate.py` (build report
  dicts inline via a factory; write real tmp files for byte-slice cases):

```python
"""jscpd gate: fingerprints, union-find classes, baseline ratchet (dry-1 T7)."""

import json
from pathlib import Path

import pytest

from tooling.dry.jscpd.gate import apply_gate, clone_classes, fingerprint


def _pair(
    f1: str, s1: int, e1: int, p1: tuple[int, int],
    f2: str, s2: int, e2: int, p2: tuple[int, int],
) -> dict:
    def side(name: str, start: int, end: int, pos: tuple[int, int]) -> dict:
        return {
            "name": name, "start": start, "end": end,
            "startLoc": {"line": start, "column": 1, "position": pos[0]},
            "endLoc": {"line": end, "column": 1, "position": pos[1]},
        }
    return {"firstFile": side(f1, s1, e1, p1), "secondFile": side(f2, s2, e2, p2)}


@pytest.fixture
def two_clones(tmp_path: Path) -> tuple[Path, dict]:
    body = b"x = 1\ny = 2\nz = x + y\n"
    cyr_comment = "# комм\n".encode()  # Cyrillic → byte offset != char offset
    (tmp_path / "a.py").write_bytes(cyr_comment + body)
    (tmp_path / "b.py").write_bytes(body + b"# tail\n")
    off = len(cyr_comment)
    pair = _pair(
        str(tmp_path / "a.py"), 2, 4, (off, off + len(body)),
        str(tmp_path / "b.py"), 1, 3, (0, len(body)),
    )
    return tmp_path, pair


def test_fingerprint_is_content_addressed_and_order_free(two_clones) -> None:
    root, pair = two_clones
    fp = fingerprint(pair, root)
    swapped = {"firstFile": pair["secondFile"], "secondFile": pair["firstFile"]}
    assert fingerprint(swapped, root) == fp          # side order irrelevant
    assert "a.py@" in fp and "|b.py@" in fp          # repo-relative, sorted
    h1 = fp.split("|")[0].split("@")[1]
    h2 = fp.split("|")[1].split("@")[1]
    assert h1 == h2  # identical content → same hash (byte offsets correct)


def test_clone_classes_union_find_three_locations() -> None:
    pairs = [
        _pair("a.py", 1, 10, (0, 1), "b.py", 1, 10, (0, 1)),
        _pair("b.py", 5, 12, (0, 1), "c.py", 1, 10, (0, 1)),  # overlaps b.py 1-10
        _pair("d.py", 1, 5, (0, 1), "e.py", 1, 5, (0, 1)),
    ]
    sizes = sorted(len(c) for c in clone_classes(pairs))
    assert sizes == [2, 3]  # a+b+c merged via overlapping b intervals; d+e separate


def test_gate_red_on_new_debt_and_shrinks_stale(tmp_path: Path, two_clones) -> None:
    root, pair = two_clones
    baseline = tmp_path / "baseline.json"
    stale_key = "gone.py@0f|gone2.py@0f"
    baseline.write_text(json.dumps({"schema": 1, "entries": {stale_key: {}}}))
    rc = apply_gate([pair], baseline, root)
    assert rc == 1                                    # new fingerprint → red
    data = json.loads(baseline.read_text())
    assert stale_key not in data["entries"]           # ratchet auto-shrank


def test_gate_green_when_baselined_and_waived_preserved(tmp_path, two_clones) -> None:
    root, pair = two_clones
    baseline = tmp_path / "baseline.json"
    key = fingerprint(pair, root)
    baseline.write_text(
        json.dumps({"schema": 1, "entries": {key: {"waived": "legacy"}}})
    )
    assert apply_gate([pair], baseline, root) == 0
    assert json.loads(baseline.read_text())["entries"][key] == {"waived": "legacy"}


def test_gate_rejects_unknown_schema(tmp_path: Path, two_clones) -> None:
    root, pair = two_clones
    baseline = tmp_path / "baseline.json"
    baseline.write_text(json.dumps({"schema": 2, "entries": {}}))
    assert apply_gate([pair], baseline, root) == 1
```

- [ ] **Step 2:** `uv run pytest tests/tooling/dry/test_jscpd_gate.py -v` → FAIL
  (`ModuleNotFoundError`).
- [ ] **Step 3: implement `gate.py`** per the interface block above (~150 lines): module
  docstring; frozen `CloneLocation`; pure functions; `main(argv: list[str] | None = None)
  -> int` reading the report path, `report["duplicates"]`; verdict prints:
  `jscpd gate: <N> pairs, <K> new, <R> healed (shrunk), <C> rule-of-three candidates`;
  `if __name__ == "__main__": sys.exit(main())`. Create the two selftest files +
  `config.json`.
- [ ] **Step 4:** `uv run pytest tests/tooling/dry/test_jscpd_gate.py -v` → PASS;
  `uv run ruff check tooling && uv run mypy tooling` → clean.
- [ ] **Step 5: live selftest probe** — `npx -y jscpd@5.0.12 tooling/dry/jscpd/selftest
  --silent --no-tips --exit-code 1 ; echo $?` → exit 1 (the pair is seen — harness canary
  works).
- [ ] **Step 6:** `git add tooling/dry/jscpd tests/tooling/dry/test_jscpd_gate.py && git commit -m "feat(dry): jscpd gate — config, byte-slice fingerprints, union-find classes, ratchet (T7)"`

**DoD:** all unit tests green incl. Cyrillic byte-offset case; selftest fixture detected
live. **Risk:** engine-version drift shifts token counts — version pinned in ONE place
(check.sh, T10); rebaseline = owner-reviewed commit (design escape hatch (b)).

### Task 8: `baseline.json` — the one-time debt snapshot

**Files:** Create: `tooling/dry/baseline.json` (generated by gate.py, committed).

- [ ] **Step 1: run the radar exactly as check.sh will** (from repo root):

```bash
tmp=$(mktemp -d) && npx -y jscpd@5.0.12 apps libs --absolute \
  --config tooling/dry/jscpd/config.json --reporters json --silent --no-tips \
  --output "$tmp" && uv run python -m tooling.dry.jscpd.gate \
  "$tmp/jscpd-report.json" --snapshot
```

  Expected: `snapshot written: 86 entries` (measured 2026-07-08; small drift from
  interim commits is fine — record the real number in the ledger).
- [ ] **Step 2: verify green + idempotence** — rerun the same scan WITHOUT `--snapshot`
  → `0 new, 0 healed`, exit 0; rerun WITH `--snapshot` → exit 1 `exists`.
- [ ] **Step 3:** `git add tooling/dry/baseline.json && git commit -m "chore(dry): jscpd debt snapshot — baseline (~86 weak-mode clones, ratcheted) (T8)"`

**DoD:** committed baseline; gate green against HEAD; snapshot refuses overwrite.
**Risk:** none — data file; rebaseline procedure documented in README (T1).

### Task 9: Registry — zones config, card parser, generator, 4 drift-locks

**Files:**
- Modify: `pyproject.toml` (+`uv.lock`) via `uv add --dev "grimp>=3.15"`
- Create: `tooling/dry/registry/__init__.py`, `tooling/dry/registry/config.py`,
  `tooling/dry/registry/cards.py`, `tooling/dry/registry/build_registry.py`,
  `docs/system/dry-registry.md` (generated, committed)
- Test: `tests/tooling/dry/test_registry_drift.py`,
  `tests/tooling/dry/test_build_registry.py`

**Interfaces:**
- `config.py`: `COUNTED_TOP_LEVEL = frozenset({"apps", "libs"})`;
  `EXCLUDED_TOP_LEVEL: dict[str, str]` (name → reason, VERBATIM design §4.4 reasons):
  `tests` (not product code) · `webapp` (JS, no Python import graph) · `ai` (prompt/brain
  corpus) · `db` (migration runner — importable Python, consumed only by the composition
  root: main.py `from db.migrate import run_migrations`) · `deployment`/`docs`/`scripts`
  (no importable product code) · `others` (gitignored scratch) · `optimizer` (LAB-only
  SELFOPT engine) · `tooling` (the mechanism itself); `EXCLUDED_ROOT_MODULES =
  frozenset({"main", "scheduled_jobs"})` (composition roots);
  `PUBLIC_LIBS_EXCLUDED_DIRS = frozenset({"libs/dev"})` (dev-only redis hooks);
  `MISSING_CARD_ALLOWLIST: frozenset[str]` (seeded Step 4);
  `zone_modules(root: Path) -> tuple[str, ...]` (dotted names: every non-`__init__`
  `libs/**/*.py` + every non-`__init__` `apps/*/common/**/*.py`, `_`-prefixed excluded —
  today 0 such);
  `public_libs_modules(root: Path) -> tuple[str, ...]` (= libs zone minus
  `PUBLIC_LIBS_EXCLUDED_DIRS`; expect 114 − 1 (`libs.dev.redis_hooks`) = 113 — verify live,
  record the number).
- `cards.py`: `Card` (frozen, slots: `key: str`, `path: str`);
  `parse_cards(skill_dir: Path) -> tuple[Card, ...]` — parses `### <key>` headings + the
  following `` `<path>` `` line from `SKILL.md` and any `cards-*.md`; missing dir → `()`.
- `build_registry.py`: `LadderLevel(StrEnum)`; `RegistryRow` (frozen, slots);
  `one_liner(py_file: Path) -> str` (= `ast.get_docstring(ast.parse(...))` first line,
  else `(no docstring)`); `build_rows(...)`, `demote_candidates(rows)` (level `libs` AND
  consuming-projects == exactly one `apps.<proj>`), `promote_candidates(graph, root)`
  (module under `apps/<proj>/features/<feat>/**` imported by ≥3 same-project modules
  OUTSIDE that feature package); `main() -> int` writes `docs/system/dry-registry.md`,
  always exit 0 (regen never red — lock 3 is structural).
- Registry file format (exact — locks parse it): header line 1
  `# DRY-реестр — generated`, line 2 `<!-- DO NOT EDIT BY HAND — regenerated each
  Post-work by tooling/dry/registry/build_registry.py -->`, then the table
  `| component | path | описание | consumers | projects | level |`, then sections
  `## Кандидаты лестницы` (`### ⬇️ demote`, `### ⬆️ promote-to-common`) and
  `## Modules without cards` (subsections `### libs (lock 2 — allowlist)` and
  `### apps/*/common (report-only)`).

- [ ] **Step 1:** `uv add --dev "grimp>=3.15"`; `uv run python -c "import grimp;
  print(grimp.build_graph('apps','libs'))"` → graph object (no error).
- [ ] **Step 2: failing tests** — `tests/tooling/dry/test_build_registry.py` (pure logic):

```python
"""Registry generator units: one-liners, levels, candidates (dry-1 T9)."""

from pathlib import Path

from tooling.dry.registry.build_registry import (
    LadderLevel,
    demote_candidates,
    level_for,
    one_liner,
)
from tooling.dry.registry.cards import parse_cards


def test_one_liner_first_docstring_line(tmp_path: Path) -> None:
    f = tmp_path / "m.py"
    f.write_text('"""First line.\n\nRest."""\nX = 1\n')
    assert one_liner(f) == "First line."


def test_one_liner_missing_docstring(tmp_path: Path) -> None:
    f = tmp_path / "m.py"
    f.write_text("X = 1\n")
    assert one_liner(f) == "(no docstring)"


def test_level_for() -> None:
    assert level_for("libs.telegram.group_sender") is LadderLevel.LIBS
    assert level_for("apps.potential.common.helpers") is LadderLevel.COMMON
    assert level_for("apps.lab.features.board.card_ops") is LadderLevel.FEATURE


def test_demote_only_when_single_project_and_libs() -> None:
    rows = {
        "libs.a": {"apps.lab"},                # candidate
        "libs.b": {"apps.lab", "apps.potential"},
        "libs.c": {"apps.lab", "libs"},        # libs-internal consumer blocks
        "apps.lab.common.x": {"apps.lab"},     # not libs level
    }
    assert demote_candidates(rows) == ("libs.a",)


def test_parse_cards_roundtrip(tmp_path: Path) -> None:
    (tmp_path / "SKILL.md").write_text(
        "---\nname: dry\n---\n\n### apps.lab.features.board.card_ops\n"
        "`apps/lab/features/board/card_ops.py`\n- **Use when:** repainting a card\n"
    )
    cards = parse_cards(tmp_path)
    assert cards[0].key == "apps.lab.features.board.card_ops"
    assert cards[0].path == "apps/lab/features/board/card_ops.py"
```

  and `tests/tooling/dry/test_registry_drift.py` (the FOUR locks, design §4.4):

```python
"""The four registry drift-locks (dry-1 T9, design §4.4)."""

from pathlib import Path

from tooling.dry.registry.cards import parse_cards
from tooling.dry.registry.config import (
    COUNTED_TOP_LEVEL,
    EXCLUDED_ROOT_MODULES,
    EXCLUDED_TOP_LEVEL,
    MISSING_CARD_ALLOWLIST,
    public_libs_modules,
)

_ROOT = Path(__file__).resolve().parents[3]
_SKILL_DIR = _ROOT / ".claude/skills/dry"
_REGISTRY = _ROOT / "docs/system/dry-registry.md"


def _dotted_to_path(key: str) -> Path:
    return _ROOT / (key.replace(".", "/") + ".py")


def test_lock1_cards_cite_real_modules() -> None:
    for card in parse_cards(_SKILL_DIR):
        assert (_ROOT / card.path).exists(), f"card path gone: {card.key}"
        assert _dotted_to_path(card.key) == (_ROOT / card.path), (
            f"card key ≠ its path (orphan/renamed component): {card.key}"
        )


def test_lock2_every_public_libs_module_has_card_or_allowlisted() -> None:
    carded = {c.key for c in parse_cards(_SKILL_DIR)}
    missing = set(public_libs_modules(_ROOT)) - carded - MISSING_CARD_ALLOWLIST
    assert not missing, f"public libs modules need a dry card: {sorted(missing)}"


def test_lock2_allowlist_is_shrink_only_no_stale() -> None:
    carded = {c.key for c in parse_cards(_SKILL_DIR)}
    stale = MISSING_CARD_ALLOWLIST & carded
    assert not stale, f"carded — remove from allowlist: {sorted(stale)}"


def test_lock3_registry_structural() -> None:
    text = _REGISTRY.read_text()
    assert "DO NOT EDIT BY HAND" in text.splitlines()[1]
    paths = [
        line.split("|")[2].strip().strip("`")
        for line in text.splitlines()
        if line.startswith("| `")
    ]
    assert paths, "registry table is empty"
    for p in paths:
        assert (_ROOT / p).exists(), f"registry cites a gone path: {p}"


def test_lock4_every_top_level_is_counted_or_excluded() -> None:
    seen: set[str] = set()
    for entry in _ROOT.iterdir():
        if entry.name.startswith(".") or entry.name == "__pycache__":
            continue
        if entry.is_dir() and any(entry.rglob("*.py")):
            seen.add(entry.name)
        elif entry.suffix == ".py":
            seen.add(entry.stem)
    known = COUNTED_TOP_LEVEL | set(EXCLUDED_TOP_LEVEL) | EXCLUDED_ROOT_MODULES
    unknown = seen - known
    assert not unknown, f"unregistered top-level Python homes: {sorted(unknown)}"
```

  NOTE: lock 4 iterates the real tree — `others/` exists on disk (gitignored) and IS in
  `EXCLUDED_TOP_LEVEL`; a `.venv` name starts with a dot → skipped.
- [ ] **Step 3:** `uv run pytest tests/tooling/dry/test_build_registry.py
  tests/tooling/dry/test_registry_drift.py -v` → FAIL (`ModuleNotFoundError`).
- [ ] **Step 4: implement** config.py / cards.py / build_registry.py per the interface
  block. Seed `MISSING_CARD_ALLOWLIST` GENERATED, not hand-typed:
  `uv run python -c "from tooling.dry.registry.config import public_libs_modules;
  from pathlib import Path; print('\n'.join(sorted(public_libs_modules(Path('.')))))"`
  → paste ALL of them (T11 shrinks by the pilot card). Then generate the output:
  `uv run python -m tooling.dry.registry.build_registry` →
  `registry: <N> rows, <D> demote candidates, <P> promote candidates` — expect
  `libs.telegram.group_sender` in demote (11 consumers, all `apps.lab` — proven live).
- [ ] **Step 5:** `uv run pytest tests/tooling/dry/ -v` → all PASS (lock 1/2 vacuous-green:
  no skill dir yet, allowlist covers all); `uv run ruff check tooling && uv run mypy
  tooling` clean.
- [ ] **Step 6:** `git add pyproject.toml uv.lock tooling/dry/registry docs/system/dry-registry.md tests/tooling/dry/test_registry_drift.py tests/tooling/dry/test_build_registry.py && git commit -m "feat(dry): grimp registry — zones config, generator, 4 drift-locks (T9)"`

**DoD:** committed generated registry lists `group_sender` as the live ⬇️ demote exemplar;
all 4 locks green; a NEW unregistered top-level dir turns the suite red (verified by the
lock-4 unit run). **Risk:** grimp graph misses dynamic imports — by design (rule 2 freezes
discovery.py as the only site); rollback = drop dir + dep.

### Task 10: `check.sh` — the ONE gate entry point

**Files:**
- Create: `tooling/dry/check.sh` (mode 755)
- Test: `tests/tooling/dry/test_check_sh.py`

**Interfaces:** Consumes everything from T2–T9. Produces the single command Post-work
will run (wired into dev-post-work by PHASE dry-2, not here).

- [ ] **Step 1: failing test** — `tests/tooling/dry/test_check_sh.py`:

```python
"""check.sh structural drift-lock: CWD pin, canary grep, pinned jscpd (dry-1 T10)."""

import os
from pathlib import Path

_SH = Path(__file__).resolve().parents[3] / "tooling/dry/check.sh"


def test_check_sh_exists_executable_and_pinned() -> None:
    text = _SH.read_text()
    assert os.access(_SH, os.X_OK)
    assert 'rev-parse --show-toplevel)"' in text             # CWD pin (script-anchored, C14)
    assert '"$(dirname "${BASH_SOURCE[0]}")"' in text        # …resolved from the script
    assert "set -euo pipefail" in text
    assert 'JSCPD_VERSION="5.0.12"' in text                  # the ONE version site
    assert text.count("jscpd@${JSCPD_VERSION}") == 2         # selftest + radar
    assert 'grep -q "dry-canary"' in text  # output-grep, never exit code
    assert "--skip-snapshot-tests" in text
    assert "--absolute" in text
    assert "size_ratchet --shrink" in text
    assert "git add docs/system/dry-registry.md" in text
```

- [ ] **Step 2:** `uv run pytest tests/tooling/dry/test_check_sh.py -v` → FAIL (no file).
- [ ] **Step 3: implement `tooling/dry/check.sh`** (this exact script; `chmod 755`):

```bash
#!/usr/bin/env bash
# tooling/dry — THE Post-work gate entry point (design §4.10).
# Sub-steps print one-line verdicts; the script's exit code is the gate.
set -euo pipefail
# CWD pin — anchored on the SCRIPT's location (C14): callable from ANY directory,
# even outside the repo; ast-grep/jscpd globs resolve vs this CWD.
cd "$(git -C "$(dirname "${BASH_SOURCE[0]}")" rev-parse --show-toplevel)"

JSCPD_VERSION="5.0.12"                  # the ONE pinned version (design §2 decision 6)

echo "== dry gate =="

# 1. ast-grep blacklist scan (error-severity hit => nonzero exit => red)
scan_out="$(uv run ast-grep scan -c tooling/dry/ast-grep/sgconfig.yml .)" || {
  printf '%s\n' "$scan_out"
  echo "dry gate: RED — unmigrated old-pattern sites (fix or ignores:+### dry row)"
  exit 1
}
# 2. canary — grep the OUTPUT (a 0-findings scan is a broken harness, never clean)
if ! grep -q "dry-canary" <<<"$scan_out"; then
  echo "dry gate: RED — canary missing: harness broken (CWD/config), NOT a clean repo"
  exit 1
fi
echo "ast-grep scan: OK (canary hit)"

# 3. ast-grep rule-tests (Missing/Wrong => nonzero exit)
uv run ast-grep test -c tooling/dry/ast-grep/sgconfig.yml --skip-snapshot-tests
echo "ast-grep rule-tests: OK"

# 4. jscpd harness self-test — the committed 2-file clone MUST be seen (exit 1)
if npx -y "jscpd@${JSCPD_VERSION}" tooling/dry/jscpd/selftest \
    --silent --no-tips --exit-code 1 >/dev/null 2>&1; then
  echo "dry gate: RED — jscpd self-test saw 0 clones: radar harness broken"
  exit 1
fi
echo "jscpd self-test: OK"

# 5. jscpd radar vs baseline (new-debt-only red; ratchet auto-shrinks)
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
npx -y "jscpd@${JSCPD_VERSION}" apps libs --absolute \
  --config tooling/dry/jscpd/config.json \
  --reporters json --silent --no-tips --output "$tmp"
uv run python -m tooling.dry.jscpd.gate "$tmp/jscpd-report.json"

# 6. registry regen (lockfile behaviour — staged below like uv.lock)
uv run python -m tooling.dry.registry.build_registry

# 7. SIZE ratchet shrink (noqa counts + file-length allowlist)
uv run python -m tooling.dry.size_ratchet --shrink

# 8. stage generated artifacts
git add docs/system/dry-registry.md tooling/dry/baseline.json \
        tooling/dry/size-baseline.json

echo "== dry gate: GREEN =="
echo "reminder: sweep backlog '### dry' rows older than 1 month (do-or-drop)."
```

- [ ] **Step 4:** `uv run pytest tests/tooling/dry/test_check_sh.py -v` → PASS.
- [ ] **Step 5: live full run** — `tooling/dry/check.sh ; echo $?` → every verdict line
  prints, `== dry gate: GREEN ==`, exit 0. Negative probe (canary insurance): run
  `cd /root && /root/clinic-bot/tooling/dry/check.sh` — must STILL be green (the script
  pins its own CWD; this proves the pin, not the canary). Then a REAL canary probe:
  temporarily rename `tooling/dry/ast-grep/canary/canary_fixture.py` →
  scan reports 0 canary hits → check.sh exits 1 with the canary message; restore the file
  (`git checkout -- .` NOT needed — plain `mv` back), rerun → green.
- [ ] **Step 6:** `git add tooling/dry/check.sh tests/tooling/dry/test_check_sh.py docs/system/dry-registry.md tooling/dry/baseline.json tooling/dry/size-baseline.json && git commit -m "feat(dry): check.sh — the one gate entry point (canary-grepped, ratcheted) (T10)"`
  (the generated files are staged in case step 5's regen shifted them).

**DoD:** one command runs the whole gate green; canary-removal probe proved the red path.
**Risk:** npx needs network on first fetch (cached after) — acceptable dev-only; rollback
= delete script.

### Task 11: `dry` skill via skill-creator + 3 pilot cards + `/harden-skill`

**Files:**
- Create: `.claude/skills/dry/SKILL.md` (autonomous — CLAUDE.md standing exception 3;
  born VIA skill-creator, LOCKED)
- Modify: `tooling/dry/registry/config.py` (shrink `MISSING_CARD_ALLOWLIST` by
  `libs.telegram.group_sender`)
- Modify: `docs/system/dry-registry.md` (regen — card-keyed feature rows materialize)
- Test: `tests/tooling/dry/test_dry_skill.py`

**Interfaces:** Card format (design §4.7, template verbatim below) — keys are DOTTED
MODULE PATHS (C4); numbers live ONLY in the registry.

- [ ] **Step 1: failing test** — `tests/tooling/dry/test_dry_skill.py`:

```python
"""dry-skill locks: ≤500 lines + the 3 pilot cards parse (dry-1 T11)."""

from pathlib import Path

from tooling.dry.registry.cards import parse_cards

_SKILL_DIR = Path(__file__).resolve().parents[3] / ".claude/skills/dry"

_PILOTS = {
    "apps.lab.features.board.card_ops",
    "apps.lab.services.board_service",
    "libs.telegram.group_sender",
}


def test_skill_md_under_500_lines() -> None:
    lines = (_SKILL_DIR / "SKILL.md").read_text().splitlines()
    assert len(lines) <= 500, "split cards into per-zone files (concept part 2, LOCKED)"


def test_three_pilot_cards_present() -> None:
    keys = {c.key for c in parse_cards(_SKILL_DIR)}
    assert _PILOTS <= keys
```

  Run: `uv run pytest tests/tooling/dry/test_dry_skill.py -v` → FAIL (no skill dir).
- [ ] **Step 2: create the skill VIA skill-creator** (LOCKED order): invoke the
  `skill-creator:skill-creator` skill to scaffold `.claude/skills/dry/SKILL.md` —
  frontmatter `name: dry`; description MUST trigger at Design/Plan reuse moments (let
  skill-creator's description-optimization pass produce it; seed intent: «Use when
  designing or planning ANY new module/helper/service, before writing new code, when
  checking what reusable components exist, extraction/promotion/demotion decisions,
  rule-of-three, wrong-abstraction calls»). Body sections (author the content — this is
  the curated half; keep total ≤500 lines):
  1. **What this is** — the catalog half of `tooling/dry/` (README pointer); read cards
     BEFORE proposing new code; card update ships in the SAME commit as the component
     change (exception 3).
  2. **Reuse ladder** — the PLACE rules verbatim from the concept part 4 (2nd consumer
     MAY / 3rd MUST extract; 2nd PROJECT → `libs/` immediately; external-repo FROZEN;
     demotion: single-project consumers 1 month → do-or-drop via `/prove-pure-move`),
     SIZE axis = ruff C901/PLR091x + the 1000-line cap (mechanical, see
     `tooling/dry/size-baseline.json`), extraction floor (below detector floor do NOT
     extract; EXCEPTION: business rule however short), wrong-abstraction tripwire (Metz:
     per-consumer params/branches in shared code → do NOT merge; record «НЕ для» in the
     card; cure = inline back), Sandi-Metz counter-principle, per-stage principles as
     POINTERS to `python-design-patterns`/`python-layered-architecture`/PEP 8 (never
     duplicated), «when improvements STOP» (all locks green + not a candidate = done).
  3. **Cards** — template per card:

```markdown
### <dotted.module.path>            <!-- = registry component key -->
`<repo-relative path>`
- **Use when:** <the situation, one line>
- **Extension points:** <params/hooks meant for new consumers>
- **НЕ для / do not merge with:** <recorded wrong-abstraction verdicts, or —>
- **Example:** <ONE minimal call, taken from a real consumer>
```

  The 3 pilot cards, content FROM THE SOURCES (read them; verified consumers via grimp):
  `apps.lab.features.board.card_ops` (the ONE card post/edit site; extension points:
  `log_event`, `edit_card_caption_raw` with `kb: … | None` for precomputed/tombstone
  paths, single `_CARD_PARSE_MODE`; НЕ для: plain operator/verdict/ladder/dialog text —
  the T2 parse-mode drift-lock; example from `send_service._edit_board_card`);
  `apps.lab.services.board_service` (card documents `post_topic_anchor` (line ~158) as
  THE reuse surface — a method never gets its own card key; consumers:
  `apps.lab.providers.lab`, `apps.lab.services.send_service`);
  `libs.telegram.group_sender` (rate-limited group send/edit with dedupe; its «НЕ для»
  field MUST record: **demote VETOED — owner 2026-07-08: the doctor project (врач,
  conduit) becomes its 2nd consuming project soon, so `libs/` is the correct home per
  PLACE rule 2; the registry's machine ⬇️ candidate line for this module is expected and
  stays report-only — do NOT file a `### dry` backlog row for it**).
- [ ] **Step 3: shrink the allowlist** — remove `libs.telegram.group_sender` from
  `MISSING_CARD_ALLOWLIST` in `tooling/dry/registry/config.py` (lock-2 final state:
  «113 of the 114»); regen: `uv run python -m tooling.dry.registry.build_registry` —
  the two feature-level card rows (card_ops, board_service) materialize with
  `level=feature`.
- [ ] **Step 4:** `uv run pytest tests/tooling/dry/ -v` → ALL green (incl. lock 1 now
  non-vacuous, lock 2 with shrunk allowlist, skill ≤500).
- [ ] **Step 5: harden** — run `/harden-skill dry` (owner PRE-authorized for this
  mechanism's skills — seed concept §8.5 LOCKED); apply its output; rerun Step 4.
- [ ] **Step 6:** `git add .claude/skills/dry tooling/dry/registry/config.py docs/system/dry-registry.md tests/tooling/dry/test_dry_skill.py && git commit -m "feat(dry): dry catalog skill via skill-creator — 3 pilot cards, hardened (T11)"`

**DoD:** skill exists, triggers on reuse questions (skill-creator trigger eval run),
3 cards parse, all locks green. **Risk:** skill-creator plugin gone at Execute → design
§5.6 fallback: skip T11, finish the rest, hand-off note; rollback = delete skill dir +
restore allowlist line.

### Task 12: Final green sweep (no backlog seed — owner veto, C9)

**Files:** none created/modified (verification-only; commit only if the sweep shifted
generated artifacts).

- [ ] **Step 1: NO `### dry` backlog section is created** — the owner VETOED the only
  machine candidate (group_sender demote — 2026-07-08, reason in its T11 card «НЕ для»
  field); per design §4.9 the section appears when the FIRST real candidate lands, at
  some future Post-work. Verify the registry's ⬇️ demote section still lists
  `libs.telegram.group_sender` (expected, report-only) and that its card carries the
  veto note (T11).
- [ ] **Step 2: final full sweep** — `tooling/dry/check.sh` → GREEN;
  `uv run pytest tests/` → full suite green (~15 s; cross-cutting pyproject/lab changes
  justify the full run — testing.md §1); `uv run ruff check apps libs tooling` clean;
  `uv run mypy tooling` clean.
- [ ] **Step 3:** if check.sh staged regenerated artifacts:
  `git commit -m "chore(dry): final gate sweep — regenerated artifacts (T12)"`;
  otherwise nothing to commit — record the sweep evidence in the ledger/hand-off.

**DoD:** phase-complete tree: one command (`tooling/dry/check.sh`) green, full suite
green; no `### dry` section (vetoed candidate documented in the card, not the backlog).
**Risk:** none — verification-only.

---

## Spec-coverage map (design §3 change → task)

| Change | Task(s) |
|---|---|
| 1 skeleton + README + .dockerignore | T1 |
| 2 ast-grep dep/config/canary/wrapper-pin | T2 (pin lives in T10's check.sh) |
| 3 pilot rules + live-hit migration | T6 |
| 4 jscpd gate + baseline + ratchet | T7 (code) + T8 (snapshot) + T10 (self-test) |
| 5 registry generator + output + 4 drift-locks | T9 (+T11 card-row materialization) |
| 6 SIZE axis (ruff + noqa wave + ratchets + file cap) | T3 + T4 |
| 7 @deprecated mypy layer | T5 |
| 8 check.sh entry point | T10 |
| 9 dry skill (skill-creator → 3 cards → harden) | T11 |
| 10 part-5 gates | — PHASE dry-2 (explicitly NOT here) |
| 11 backlog ### dry protocol | protocol documented (README T1 + `dry` skill T11); NO seed row — owner vetoed the only candidate 2026-07-08 (C9); section is born with the first real candidate (design §4.9) |
| 12 tests for gate.py + build_registry.py | T7 + T9 (+T4/T10 harness locks) |

No orphan requirement; no orphan task. Design §5 grill mitigations are embedded: CWD pin
(T10 script + live negative probe), canary output-grep (T10), severity lock (T2 test),
`[Missing]` corpus (T6 rule-tests), fingerprint schema field (T7), union-find unit tests
(T7), lockfile regen (T10 step 8), noqa boy-scout (README T1), skill-creator fallback
(T11 risk), scale = measured (ledger).

## Suggested skill/rule improvements (owner-facing, NOT applied)

- none this session — the dev-plan flow fit; the design's §4.11 step order needed one
  dependency-driven reorder (C2), which is a design-doc nit, not a rule defect.

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every §2/§3 design decision maps to a task (coverage map);
  terminology (canary, ratchet, baseline, zones, cards, ladder) matches the design; C4/C6
  deviations are evidence-tagged in the Clarify log, none touches a LOCKED decision.
- [x] COMPLETENESS: PASS — coverage map has no orphans; every gate failure path (scan
  red, canary missing, self-test 0-clones, new debt, schema mismatch, snapshot-overwrite,
  allowlist stale) has an exit path + test; Clarify log C1–C12 all closed; migration
  fallback (T6 step 4) specified.
- [x] GRANULARITY: PASS — 12 tasks, each independently testable + rejectable; every step
  is one action with a command; no placeholder text (scanned for TBD/TODO/etc. — the two
  «etc.» in prose describe closed lists, not deferred work).
- [x] DEPENDENCY: PASS — topological order stated in the Task graph; only T5 marked [P]
  (proof: touches one pyproject line no other task reads); T7 before T8 (C2); T9 before
  T11 (allowlist); no migrations (no DB) → two-deploy rule N/A.
- [x] TESTABILITY: PASS — every task names exact test files, run commands, and expected
  outputs (exit codes, counts, verdict lines); numbers pinned from live probes (86 clones
  / 143 noqa wave / 52-9-44-38 / 114 libs modules / 11 group_sender consumers).
- [x] FRESH-EXECUTOR: PASS — full YAML/JSON/bash/python content inline; exact paths;
  house gotchas restated in-place (bare `sg`, CWD traps, byte offsets, tracked canary).
- [x] SAFETY: PASS — per-task risk/rollback lines; the only behavioural prod-code change
  (T6) has a designed fallback (`ignores:` + `### dry` row); irreversible actions: none
  (all committed files revertible; no push/deploy).
- [N/A] RELOCATIONS: N/A — no file is moved or renamed this phase (T6 edits in place);
  repo-wide grep of a moved path therefore has no subject.
- [x] OBSERVABILITY: PASS — dev-only scripts are design-exempt from structlog/error-topic
  (§4.10/§4.12, restated in Norms); the mandated substitute is enforced: every sub-step
  prints a one-line verdict (T10 test asserts the script structure; gate/ratchet/registry
  print `<step>: OK/RED/shrunk` lines); the one bot-code change (T6) keeps its existing
  `lab_board_edit_failed` WARNING event via card_ops (same event name, now with
  `message_id` field).
- [x] ERROR-SURFACING: PASS — nothing here runs in the bot process or serves a waiting
  user; gate failures surface as nonzero exits + printed verdicts in the session (the
  design's chosen surface); T6's error path stays the pre-existing suppress+warn inside
  card_ops (drift-locked); no new silent failure introduced (canary + self-test exist
  precisely to kill the silent-green class).
- [x] GROUND-TRUTH: PASS — External-API ledger filled for ALL five deps (ast-grep, jscpd,
  grimp, ruff, mypy) + stdlib + the two skill prerequisites, every line proven by a LIVE
  probe this session (versions, flags, exit codes, JSON shapes, counts) — sources cited
  inline; nothing deferred to Execute except the C10 canary-rule-test micro-fallback,
  explicitly flagged.
- [x] CROSS-REFS: PASS — after final numbering, grepped the doc for `T1`-`T12`, `C1`-`C12`
  and design `§` pointers: every task reference resolves to the intended task (T2 sgconfig
  ← T6/T10; T7 gate ← T8/T10; T9 allowlist ← T11); clarify-log ids C1–C12 all defined and
  each cited at its use site.
- [x] RED-FIXTURES: PASS — non-ImportError red claims PROVEN live at Plan time: pilot
  rule live hit → `ast-grep scan` exit 1 on this tree (spike rules re-run); ruff wave →
  143 violations measured on THIS pyproject edit; mypy deprecated → scratch probe exit 1;
  jscpd wrong-CWD silent-0 → reproduced; 86-clone baseline → reproduced with the exact
  T8 command. All other failing steps are new-module ImportError/no-file cases (exempt).
- [x] PATH-PIN: PASS — every cited existing path verified this session
  (send_service.py:362 area read; card_ops.py read in full; group_sender.py:224 read;
  discovery.py grepped; test_cancel_send.py + test_card_parse_mode_boundary.py read;
  board_service.py:158 `post_topic_anchor` located; pyproject/.dockerignore/backlog read;
  skill-creator plugin + harden-skill dirs listed); every new path is inside a task's
  **Files: Create** block.
- [x] BLAST-GREP: N/A — no DI dependency added, no container graph touched (no provider
  file in any task's file list; `make_async_container` construction sites unaffected —
  tooling never imports the bot).

## Ledger note (dev-plan §8 feeds from here)

Live-probe artifacts for this Plan: scratch `jscpd-probe*/`, `await_probe.py`,
`dep_probe.py` in the session scratchpad; spike copies re-run from `others/spike-dry/`
(gitignored). Measured this session: ast-grep 0.44.1 (hit→exit 1, Missing→exit 4,
no-await pattern subsumes await); jscpd 5.0.12 (86 clones weak/minTokens100, wrong-CWD
silent-0 reproduced, `--exit-code`/`--no-gitignore` flags confirmed, byte-slice verified);
grimp 3.15 (536 modules/0.026 s; group_sender → 11 apps.lab consumers); ruff 0.15.1
(52/9/44@8/38, `--add-noqa` exists); mypy 1.19.1 (deprecated code fires, exit 1);
`import db.migrate, main` via `_editable_impl_call_bot.pth` (C1); libs = 142 py − 28
init = 114 public modules, `_`-prefixed = 0; file-length violators today = 1169 + 1060,
next 963.
