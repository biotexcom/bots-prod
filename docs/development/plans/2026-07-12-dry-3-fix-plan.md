# dry-3-fix — Implementation Plan (TDD, zero-context)

> **Executor note:** run via `dev-execute` in MAIN context — subagents are FORBIDDEN for
> Execute work (`.claude/rules/process.md` §Hard boundaries). Steps use checkbox syntax
> for the task ledger. Every task: RED test → minimal impl → GREEN → ruff+mypy on changed
> files → commit.

**Goal:** repair the dry-3 read-side — the engine walks methods of ALL non-excluded
classes (+672 methods), the baseline merges once (owner-signed), every gate loses its
silent-success paths, the tooling deduplicates into `tooling/dry/common/`, and the docs /
language policy / test gaps close.

**Architecture:** extend the shipped dry-3 mechanism in place (`tooling/dry/**`), one new
package `tooling/dry/common/` (paths · git · ratchet · generated — FUNCTIONS ONLY, no
ABC). No prod (`apps/`/`libs/`) edits. Design authority:
`docs/development/plans/2026-07-12-dry-3-fix-design-v2.md` (32 rows); findings authority:
`2026-07-12-dry-3-fix-design.md` (seed).

**Tech stack:** Python 3.13 · griffe 2.1.0 (dev-only, `engine.py` sole import site) ·
ruff 0.15.2 · pytest + xdist · bash (`check.sh`).

## Global constraints

- **English-only** in every `tooling/dry/**` file (LANGUAGE POLICY, dry-3 seed) — the ONE
  legal Cyrillic is the RU query-alias column in `.claude/skills/dry/SKILL.md` (outside
  the gate's glob).
- **Tooling exemptions:** no structlog / error-topic wiring (`tooling/dry/README.md`
  lines 6–7 — scripts print one-line verdicts; suite locks behaviour); tooling never
  ships in prod (`.dockerignore`).
- **Line length ≤ 88 cols** in every snippet copied from this plan; ruff families
  F E W I UP B C4 SIM RET PTH TC (+ANN, S); `mypy --strict`-clean; NO new `noqa` for the
  ratchet codes (C901/PLR091x) in `tooling/**`.
- **Fire patches `83ac52cf` must not regress** — sole authorized supersession: the 7b
  order test loses `--prune` (design §2.4); the blind-scan floors, header-span hatches,
  hatch-delta stamp order (check BEFORE shrink) all stay.
- **Owner authorizations already given (design header — do NOT re-ask):** baseline merge
  №2 (delete + `--snapshot`, ONE commit); skill edits №19/№20 (apply per design →
  skill-creator validation → `/harden-skill` at phase end); `testing.md` §1 edit №29
  (applied-sync). dry-3 §OWNER DECISIONS (2026-07-09 seed) remain binding.
- **Test command (tooling):** `pytest tests/tooling/ -n auto` (baseline 108 passed
  ≈ 8.4 s). Final gate: `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/
  tests/tooling/` + `tooling/dry/check.sh` GREEN.
- **Hooks:** `require-selfverify.sh` blocks combined stage+commit for `docs/development/
  plans/**` — stage and commit those in SEPARATE Bash calls.

## Context briefing — read FIRST

1. `docs/development/plans/2026-07-12-dry-3-fix-design-v2.md` — the buildable spec; §3
   row numbers (№1–№32) are cited per task below.
2. `tooling/dry/check.sh` + `tooling/dry/symbols/{engine,check_new_symbols,
   build_symbols}.py` — the three files most tasks touch.
3. `git show 83ac52cf --stat` — the fire patches this plan must not regress.
4. Out of scope (design §7): no cycle re-gating; no rules edits beyond №29; no semantic
   probe source; no `griffe dump`; no mass docstrings for merged ids; no prod `libs/`
   edits (`empty_registry` REJECTED, design §4.15); WA/obzvon/conveyor untouched.

## Skill audit trail (dev-plan §2)

- `python-idioms` — READ (every line of tooling code: guard clauses, EAFP, walrus,
  comprehensions, pathlib).
- `error-handling-patterns` — READ (narrow excepts for run_git/run_radar/decorator
  fallback; log-or-raise; try-scope discipline).
- `structured-logging` — READ; tooling is explicitly EXEMPT from structlog
  (`tooling/dry/README.md:6-7`), print-verdict contract applies instead.
- `python-testing-strategies` — READ (AAA, factory fixtures, parametrize, tmp_path
  trees, one concept per test).
- `python-layered-architecture` — READ (new `tooling/dry/common/` package placement;
  helpers-with-consumers, no upward imports: `common/` imports nothing from siblings).
- `python-design-patterns` — READ (functions-first: `common/` is FUNCTIONS ONLY per the
  owner Q4 fork; StrEnum + dict dispatch for `Defect` prose; Protocol for probe source
  modules).
- `test-quality` — READ (mutation-proof mindset for the new gate teeth; house pattern =
  dry-2 gate-locks `f947a2b8`; hypothesis/mutmut NOT adopted here — drift-locks + RED/
  GREEN fixture pairs are the established tooling harness).
- SKIPPED with proof of absent topic: `async-python-patterns` (zero async in
  tooling/dry — grep `async def tooling/dry` = 0), `telegram-features` /
  `fastapi-patterns` / `redis-patterns` / `postgres-patterns` (no bot/api/redis/sql
  surface in any §3 row), `python-performance` (no hot path; gate is a dev CLI, budget
  = seconds), `docker-patterns` + `docker-networking-images` (no deployment change),
  `mock-telegram-server` (no handler tests), `tighten-types` / `try-except` —
  Execute-time audit skills, run on written code per `dev-execute`.

## External-API verification ledger (dev-plan §3) — all proven LIVE this session

**griffe 2.1.0** (installed package, probed 2026-07-12):
- [x] `griffe.Function.decorators` → `list[griffe.Decorator]` — probed on the real
  `FormUpdateRequest.validate_name`.
- [x] `Decorator.callable_path: str` (property) resolves ALIASED imports to the
  canonical path — probed: `from pydantic import field_validator as fv` →
  `pydantic.field_validator`; `import functools as ft; @ft.cache` → `functools.cache`.
- [x] `Decorator.value: str | Expr`; `str(value)` = raw source (`"fv('x')"`) — the
  fallback tail source.
- [x] Raise surface: `callable_path` → `Expr.canonical_path`; griffe itself catches
  `NameResolutionError` internally (`_internal/expressions.py:765`), and
  `griffe.NameResolutionError` is a public export (probed) — our fallback catches
  exactly that class (defensive; pre-mortem pin §5.13 of the design).
- [x] `griffe.Attribute.value is None` for annotation-only constants (engine already
  reads `.value`; the None guard is №1's const fix).
- [x] No retry/backoff concerns — local library, no I/O.
- [x] Structured-output/schema limits — N/A (no LLM/API schema surface).
**ruff 0.15.2** (installed, probed live): `uv run ruff check apps libs --select D1
--statistics --exit-zero` → per-rule lines (`916\tD102\t…`) + footer `Found 1668
errors.`, rc 0. Parse the footer regex `Found (\d+) errors`. Count TODAY = 1668
(matches the dry-3 spike exactly).
**stdlib `tokenize.open(filename)`** (probed): PEP 263-aware, defaults UTF-8 — replaces
locale-dependent `.open()` in `find_hatches`.
**locale trap (probed live — CHANGES the №11 test):** under `LC_ALL=C` alone Python
3.13 coerces to UTF-8 (PEP 538) and `read_text()` does NOT fail; the failure reproduces
only with `PYTHONCOERCECLOCALE=0 PYTHONUTF8=0 LC_ALL=C LANG=C`
(`preferred: ANSI_X3.4-1968` → `UnicodeDecodeError`). The LANG=C regression test MUST
pin all four env vars or its RED fixture is false-green.
**git CLI** — `git -C <root> …` semantics unchanged; `run_git` treats ANY nonzero rc as
`None` (no exception classes to enumerate — subprocess, not SDK). No native retry
(deliberate: a failing git must DEGRADE HONESTLY, not retry).
**jscpd** — invocation untouched this phase (version pin refactor is test-side only,
№28).

## Reuse-catalog ledger (REUSE-CATALOG)

catalog checked: nearest `tooling.dry.registry.build_registry` (generator shape),
`tooling.dry.size_ratchet` (ratchet shell — now COMPOSED via `common/ratchet.py`),
`tooling.dry.jscpd.gate.clone_classes` (already composed by clusters); why not reused
further: the `common/` extraction IS the reuse move (rule of three measured inside the
mechanism: 10 `parents[N]` sites · 7 git sites · 3 baseline shells · 3 generated-header
emitters — enumerated below from live grep). `dry` skill cards + `docs/system/
dry-registry.md` (119 rows) consulted; probe reports = design doc §New components
(2 real runs pasted there; this plan introduces NO component the design's probe did not
cover, so no re-run needed). `libs/core/config.py::REPO_ROOT` is product config —
deliberately NOT imported (tooling self-containment, design header).

## Norms & safeguards

- `common/` imports NOTHING from its sibling tooling packages (leaf helpers only).
- Print-verdict contract: every CLI failure path PRINTS its reason; a gate red is
  `rc != 0`; report-only tools keep `rc 0` + a visible warning line.
- Baseline invariants: `--snapshot` refuses overwrite; shrink-only; blind-scan floors
  red WITHOUT touching the file; the merge goes through delete + `--snapshot`, NEVER
  `--shrink`.
- New value shapes: `Defect(StrEnum)` · frozen `Violation` / `CardScope` / `SourceStatus`
  / `BaselineFile` (slots=True) · `tuple[...]` returns · absence = `| None` (never
  sentinel strings; the pre-existing `line: int` 0-sentinel is a RECORDED design
  rejection №15, keep it).
- Tests: mirror source under `tests/tooling/dry/`; every new tooth ships a RED fixture +
  a GREEN fixture; live-repo drift-locks only where the design pins them (shards №4,
  sentinel №5, glossary №12, band №30, cards ≥4 №8) — registry/FEATURES deliberately get
  NO committed-freshness suite lock (design §4.4/§4.16).

## Clarify log (all resolved — nothing open)

1. **Transient suite red between №1 and №2.** After Task 1 (engine walks +642
   undocumented methods) `test_no_new_undocumented_public_symbols` is RED until Task 2
   merges the baseline — unavoidable because the merge commit must contain ONLY
   baseline+shards (design §2.2) while shards must ride the engine commit (§3 pin i).
   Resolution: Tasks 1 and 2 are executed and committed BACK-TO-BACK in one session;
   Task 1's DoD explicitly allows exactly this ONE red; Task 2's DoD restores full
   green. No other task may start between them.
2. **№11 test env** — must pin `PYTHONCOERCECLOCALE=0 PYTHONUTF8=0 LC_ALL=C LANG=C`
   (ledger above); `LC_ALL=C` alone is false-green on Python 3.13.
3. **`_Pair` rename blast radius** — 4 files, not 2: `tooling/dry/jscpd/gate.py`,
   `tooling/dry/probe/clusters.py`, `tests/tooling/dry/test_jscpd_gate.py`,
   `tests/tooling/dry/test_probe_clusters.py` (live grep this session).
4. **Probe health semantics (№5)** — each source module gains
   `health(repo_root) -> SourceStatus`; the probe SKIPS `find()` for a not-ok source
   (else the engine's scan-root raise would crash the probe and break its exit-0
   contract) and shows the degradation in the `SOURCES:` line. `symbols.health` reuses
   the engine's raise PREDICATE via a new public `engine.has_scan_roots()` — no double
   walk. The glossary is not a `ProbeSource`; its status is an extra `SOURCES:` segment
   computed in `reuse_probe` (`glossary N rows` / `glossary EMPTY (<path>)`).
5. **`Defect.DEAD_HATCH` modeling (№10/№14)** — a dead hatch has no `Symbol`, so it is
   NOT a `Violation`; `_check` computes dead-hatch keys separately and prints them via
   the same `_DEFECT_PROSE[Defect.DEAD_HATCH]` template (one prose table, tests assert
   enum members).
6. **№18 plumbing form** — `symbols: tuple[Symbol, ...] | None = None` keyword param on
   `violations` / `live_hatch_count` / `prune_dead_hatches`; `None` → collect once
   inside. CLI modes collect ONCE and pass down; unit tests may omit it. Zero implicit
   state (design §2.5 honored; `functools.cache` stays rejected).
7. **№16 "suite drift-locks" for registry/FEATURES** = fixture-tree tests that the
   `--check` MODE works (determinism tooth) — NOT live-repo committed-freshness locks
   (design §4.4 pre-mortem correction). `build_registry --check` is additionally only
   wiring+unit-testable (grimp needs importable real packages — fixture trees can't
   feed it); its determinism compare is extracted pure and unit-tested.
8. **`config._module_files` stays put entirely** (zone-semantic filters differ:
   skips `_*.py` + `__init__.py`); the shared `paths.python_files` covers the three
   scan-root walks only (design §4.16 "the last stays put" honored).
9. **№17 cost note** — the features probe source now calls `collect_specs`, which runs
   one `git log -1` per spec (~78 files, sub-second total); accepted for a dev CLI.
10. **№24 scope** — "the 6 CLI `main()`s" = the six dry-3-born CLIs: `build_symbols`,
    `check_new_symbols`, `reuse_probe`, `kpi`, `cards_freshness`,
    `build_feature_index` (seed wording "6 NEW CLI main()s"; `gate`/`build_registry`/
    `size_ratchet` are dry-1 and out of the thesis).
11. **kpi.json is dirty at plan time** (runs 2→6 from the design session's probe runs) —
    rides this plan's finish commit; accepted lockfile behaviour (dry-3 grill #5).

## Task graph

Order (dependencies → topological): **T1 → T2** (back-to-back, clarify #1) → **T3 → T4
→ T5 → T6** (common/ block; T3 before T5 (needs `generated.py`) and before T6 (pin iii:
№16 precedes №9)) → **T7 → T8** (types before the dead-hatch verb — T8 consumes
`Defect`) → **T9 → T10 → T11 → T12** (probe/floors block; independent of each other
except T9 before T12 (T12 adds `features.health` beside T9's other healths)) → **T13 →
T14 → T15** → **T16** → **T17 → T18** → **T19**. `[P]` truly independent of neighbors:
T13, T14, T15 (any order among themselves after T8).

**Cut line (design §3):** T18 (№22–24) and T16 (№25–28) drop cleanly if the phase runs
fat; everything else must ship. Recommendation: do not cut.

**Suite-green invariant:** every commit leaves `pytest tests/tooling/ -n auto` green —
sole exception: Task 1's single documented red (clarify #1).

---

### Task 1: Engine walks ALL non-excluded classes + shards regen + committed-shards lock (№1+№3+№4)

**Files:**
- Modify: `tooling/dry/symbols/engine.py`
- Modify: `tooling/dry/symbols/build_symbols.py` (renderer coverage assert)
- Modify: `tests/tooling/dry/symbols_fixtures.py`
- Test: `tests/tooling/dry/test_symbols_engine.py`, `tests/tooling/dry/test_build_symbols.py`
- Regenerated: `docs/system/dry-symbols/*.md` (same commit — §3 pin i)

**Interfaces:**
- Produces: `engine.collect_symbols` now yields METHOD rows for dataclass / Protocol /
  Error / BaseModel classes; NEW public `engine.has_scan_roots(repo_root: Path) -> bool`
  (Task 9 consumes it); pydantic-validator methods excluded; annotation-only CONST has
  `value=None`, `signature == name`.

- [ ] **Step 1: extend the shared fixture tree** — append to `_FIXTURE_FILES` in
  `tests/tooling/dry/symbols_fixtures.py`:

```python
    "apps/demo/templates.py": '''
"""Templates module."""

from dataclasses import dataclass
from typing import Protocol

from pydantic import BaseModel, field_validator as fv


@dataclass(frozen=True, slots=True)
class DemoTemplates:
    """Demo template texts."""

    @staticmethod
    def render_prompt(name: str) -> str:
        """Renders the demo prompt."""
        return name


class DemoPort(Protocol):
    """Demo DI port."""

    def fetch_thing(self, key: str) -> str: ...


class DemoRequest(BaseModel):
    """Demo request model."""

    name: str

    @fv("name", mode="before")
    @classmethod
    def validate_name(cls, v: str) -> str:
        """Pydantic plumbing — must be excluded from the index."""
        return v


ANNOTATION_ONLY: int
''',
```

  (griffe parses statically — pydantic import needs no runtime resolution; the `fv`
  alias deliberately exercises the alias-proof exclusion.)

- [ ] **Step 2: write the failing tests** — append to `test_symbols_engine.py`:

```python
def test_dataclass_and_protocol_methods_are_indexed(tmp_path: Path) -> None:
    ids = {symbol_id(s): s for s in collect_symbols(make_tree(tmp_path))}
    tpl = ids["apps/demo/templates.py::DemoTemplates.render_prompt"]
    assert tpl.kind is SymbolKind.METHOD
    assert tpl.docstring_first_line == "Renders the demo prompt."
    port = ids["apps/demo/templates.py::DemoPort.fetch_thing"]
    assert port.kind is SymbolKind.METHOD


def test_pydantic_validator_methods_are_excluded(tmp_path: Path) -> None:
    ids = {symbol_id(s) for s in collect_symbols(make_tree(tmp_path))}
    assert "apps/demo/templates.py::DemoRequest" in ids
    assert "apps/demo/templates.py::DemoRequest.validate_name" not in ids


def test_annotation_only_const_renders_without_value(tmp_path: Path) -> None:
    ids = {symbol_id(s): s for s in collect_symbols(make_tree(tmp_path))}
    const = ids["apps/demo/templates.py::ANNOTATION_ONLY"]
    assert const.value is None
    assert const.signature == "ANNOTATION_ONLY"
```

  And to `test_build_symbols.py` (№4 lock + renderer coverage):

```python
def test_committed_shards_match_code() -> None:
    _ROOT = Path(__file__).resolve().parents[3]
    rc = check_shards(_ROOT, _ROOT / "docs/system/dry-symbols")
    assert rc == 0, (
        "committed shards drifted from code — regenerate AND commit them:\n"
        "  uv run python -m tooling.dry.symbols.build_symbols"
    )


def test_render_shard_covers_every_kind(tmp_path: Path) -> None:
    symbols = collect_symbols(make_tree(tmp_path))
    text = render_shard("demo", [s for s in symbols if s.package == "demo"], sha="x")
    assert "render_prompt" in text  # METHOD of a dataclass — the №1 class
    for section in ("## types", "## errors", "## services", "## constants"):
        assert section in text
```

- [ ] **Step 3: run to verify RED**

Run: `pytest tests/tooling/dry/test_symbols_engine.py tests/tooling/dry/test_build_symbols.py -v`
Expected: the three new engine tests FAIL with `KeyError:
'apps/demo/templates.py::DemoTemplates.render_prompt'` (proven live at Plan:
`render_prompt visible: False` on the current engine) /
`ANNOTATION_ONLY` signature mismatch (`"ANNOTATION_ONLY = None"` today);
`test_committed_shards_match_code` PASSES for now (shards fresh pre-change — it reds
mid-task after the engine change until Step 6 regen).

- [ ] **Step 4: implement in `engine.py`**
  - Import: `from griffe import NameResolutionError` is WRONG namespace style here —
    keep the module import and reference `griffe.NameResolutionError` (engine already
    does `import griffe`).
  - Add after `_EXCLUDED_BASES`:

```python
_EXCLUDED_METHOD_DECORATORS = frozenset({"field_validator", "model_validator"})
```

  - Add helpers:

```python
def has_scan_roots(repo_root: Path) -> bool:
    """True when at least one symbol scan root exists under repo_root."""
    return any((repo_root / top).is_dir() for top in _SCAN_ROOTS)


def _decorator_tails(fn: griffe.Function) -> frozenset[str]:
    """Final dotted segment of each decorator's callable path (alias-proof).

    `@field_validator("x")`, `@pydantic.field_validator("x")` and an aliased
    import all end in the same segment; when griffe cannot resolve the path
    (exotic alias), fall back to the raw expression's tail — never raise.
    """
    tails: set[str] = set()
    for dec in fn.decorators:
        try:
            path = dec.callable_path
        except griffe.NameResolutionError:
            path = str(dec.value).split("(")[0]
        tails.add(path.split(".")[-1])
    return frozenset(tails)
```

  - In `_collect_class`: DELETE the `if kind is not SymbolKind.SERVICE_CLASS: return`
    guard; in the member loop add, after the `_`-name/Alias skip and before the
    `isinstance(member, griffe.Function)` append:

```python
        if isinstance(member, griffe.Function):
            if _decorator_tails(member) & _EXCLUDED_METHOD_DECORATORS:
                continue
            out.append(...)  # unchanged METHOD Symbol construction
```

  - In `_collect_member` CONST branch (annotation-only fix):

```python
    if isinstance(member, griffe.Attribute) and member.name.isupper():
        value = str(member.value) if member.value is not None else None
        signature = (
            f"{member.name} = {member.value}" if value is not None else member.name
        )
        out.append(
            Symbol(..., signature=signature, ..., value=value)
        )
```

  - In `collect_symbols` replace the inline root check with
    `if not has_scan_roots(repo_root): raise RuntimeError(...)` (message unchanged).
- [ ] **Step 5: renderer coverage assert in `build_symbols.render_shard`** — count every
  emitted row and assert totality (design §4.3):

```python
    row_count = 0
    # verb sections: rows = _sorted_rows(by_verb[verb]); row_count += len(rows)
    # singletons:    row_count += len(singleton_rows)
    # fixed sections: rows = _sorted_rows(...); row_count += len(rows)
    assert row_count == len(symbols), (
        f"render_shard rendered {row_count} of {len(symbols)} symbols — "
        "a SymbolKind member is missing from the section map"
    )
```

- [ ] **Step 6: regenerate the shards** (same commit — pin i)

Run: `uv run python -m tooling.dry.symbols.build_symbols`
Expected: per-package stats lines; methods grow ≈ +670 net; RECORD the printed
per-shard numbers for the hand-off (design §4.3).

- [ ] **Step 7: run the tooling suite**

Run: `pytest tests/tooling/ -n auto`
Expected: everything green EXCEPT `test_symbol_docstrings.py::
test_no_new_undocumented_public_symbols` — RED with ≈642 new undocumented ids
(clarify #1; the ONLY allowed red). `test_live_repo_walk_scope` stays green
(symbols grow ~1238 → ~1910, still > 800).

- [ ] **Step 8: lint + commit**

```bash
uv run ruff check tooling/dry/symbols/engine.py tooling/dry/symbols/build_symbols.py \
  tests/tooling/dry/ && uv run mypy tooling/dry/symbols/engine.py \
  tooling/dry/symbols/build_symbols.py
git add tooling/dry/symbols/engine.py tooling/dry/symbols/build_symbols.py \
  tests/tooling/dry/ docs/system/dry-symbols
git commit -m "feat(dry-fix): engine walks methods of ALL non-excluded classes (№1+3+4)

+672 method rows (dataclass 535 · Protocol 135); pydantic validators excluded
by decorator tail; annotation-only consts render bare; renderer coverage
assert; committed-shards suite lock. KNOWN transient: W4 ratchet red until the
baseline merge lands in the NEXT commit (design §2.2)."
```

**DoD:** engine tests + shard tests green; shards regenerated and staged in the same
commit; exactly ONE red suite test (`test_no_new_undocumented_public_symbols`),
message listing only the new method ids. **Risk/rollback:** revert the commit — shards
regenerate back on next gate run.

---

### Task 2: W4 baseline additive merge — owner-signed (№2; AUTHORIZED, do not re-ask)

**Files:**
- Replace: `tooling/dry/symbols/baseline.json` (delete → `--snapshot`)
- (shards already fresh from Task 1)

**Interfaces:** Produces the merged baseline (~1224 ids, `hatches_previous: 0`) every
later task's suite runs depend on.

- [ ] **Step 1: merge via the documented rebaseline flow** (NEVER `--shrink`; the
  blind-scan floor would also red a shrink here):

```bash
rm tooling/dry/symbols/baseline.json
uv run python -m tooling.dry.symbols.check_new_symbols --snapshot
```

Expected: `symbols ratchet: snapshot written — <N> undocumented ids` with N ≈ 1224
(582 kept + ~642 new; RECORD the exact N — it is the review artifact, design §2.2).

- [ ] **Step 2: verify the meta + suite**

```bash
uv run python -c "import json; d=json.load(open('tooling/dry/symbols/baseline.json')); \
print(d['schema'], len(d['undocumented']), d['meta'])"
pytest tests/tooling/ -n auto
```

Expected: `1 <N> {'hatches_previous': 0}`; suite FULLY green (108 + Task-1 additions).

- [ ] **Step 3: commit — baseline only (the merge commit stays reviewable)**

```bash
git add tooling/dry/symbols/baseline.json
git commit -m "chore(dry-fix): W4 baseline additive merge — <N> ids (№2)

Owner-authorized 2026-07-12 (design v2 header — delete + --snapshot flow,
design §2.2). Hatched-but-undocumented symbols would enter the baseline and
their hatches become legally dead (0 live hatches today — preventive)."
```

**DoD:** baseline schema 1, N ids recorded, `hatches_previous == 0`; full tooling suite
green; commit contains ONLY baseline.json. **Risk/rollback:** `git revert` restores the
582-id baseline; the suite then reds again with the 642 list (Task-1 state).

---

### Task 3: `tooling/dry/common/` — paths.py + generated.py (№16, pure move part A)

**Files:**
- Create: `tooling/dry/common/__init__.py` (empty), `tooling/dry/common/paths.py`,
  `tooling/dry/common/generated.py`
- Modify (repoints, live-grep enumeration): `tooling/dry/size_ratchet.py:152`,
  `tooling/dry/probe/clusters.py:23`, `tooling/dry/registry/build_registry.py:27`,
  `tooling/dry/symbols/check_new_symbols.py:308` (+`_python_files`),
  `tooling/dry/features/build_feature_index.py:19`,
  `tooling/dry/probe/reuse_probe.py:38`, `tooling/dry/jscpd/gate.py:26,228`,
  `tooling/dry/symbols/build_symbols.py:193` (+`comparable_lines` move),
  `tooling/dry/cards_freshness.py:18`, `tooling/dry/probe/sources/live_code.py` (walk)
- Test: `tests/tooling/dry/test_common.py` (new), `tests/tooling/dry/test_build_symbols.py`
  (repoint the `comparable_lines` import)

**Interfaces:**
- Produces: `common.paths.REPO_ROOT: Path` · `SCAN_ROOTS: tuple[str, str]` ·
  `python_files(root: Path, tops: tuple[str, ...] = SCAN_ROOTS) -> list[Path]` ·
  `module_for_path(rel: str) -> str` · `path_for_module(module: str) -> str`;
  `common.generated.GENERATED_MARKER = "<!-- generated:"` ·
  `generated_line(sha: str, extra: str = "") -> str` ·
  `comparable_lines(text: str) -> list[str]` ·
  `check_generated(fresh: str, on_disk: str) -> bool` (Task 5 consumes).

- [ ] **Step 1: failing test** — `tests/tooling/dry/test_common.py`:

```python
"""tooling/dry/common helpers: repo root, tree walk, generated compare (№16)."""

from pathlib import Path

from tooling.dry.common.generated import (
    check_generated,
    comparable_lines,
    generated_line,
)
from tooling.dry.common.paths import (
    REPO_ROOT,
    module_for_path,
    path_for_module,
    python_files,
)


def test_repo_root_is_the_actual_repo() -> None:
    assert (REPO_ROOT / "tooling/dry/check.sh").exists()


def test_python_files_walks_and_excludes_pycache(tmp_path: Path) -> None:
    (tmp_path / "apps/x/__pycache__").mkdir(parents=True)
    (tmp_path / "apps/x/a.py").write_text("", encoding="utf-8")
    (tmp_path / "apps/x/__pycache__/a.cpython-313.pyc").write_text("", encoding="utf-8")
    files = python_files(tmp_path)
    assert [f.name for f in files] == ["a.py"]


def test_module_path_roundtrip() -> None:
    assert module_for_path("apps/x/y.py") == "apps.x.y"
    assert path_for_module("apps.x.y") == "apps/x/y.py"


def test_check_generated_ignores_volatile_line_only() -> None:
    fresh = "# t\n<!-- generated: aaa -->\nbody\n"
    assert comparable_lines(fresh) == ["# t", "body"]
    assert check_generated(fresh, "# t\n<!-- generated: bbb -->\nbody\n")
    assert not check_generated(fresh, "# t\n<!-- generated: aaa -->\nEDITED\n")
    assert generated_line("abc1234") == "<!-- generated: abc1234 -->"
```

- [ ] **Step 2: run RED** — `pytest tests/tooling/dry/test_common.py -v` →
  `ModuleNotFoundError: No module named 'tooling.dry.common'`.
- [ ] **Step 3: implement** — `paths.py` (module docstring: "Shared repo-root and
  tree-walk helpers for the dry tooling (dry-3-fix №16)."):

```python
REPO_ROOT = Path(__file__).resolve().parents[3]
SCAN_ROOTS = ("apps", "libs")


def python_files(root: Path, tops: tuple[str, ...] = SCAN_ROOTS) -> list[Path]:
    """Sorted *.py under the given top dirs, __pycache__ excluded."""
    files: list[Path] = []
    for top in tops:
        base = root / top
        if not base.is_dir():
            continue
        files += [
            p for p in sorted(base.rglob("*.py")) if "__pycache__" not in p.parts
        ]
    return files


def module_for_path(rel: str) -> str:
    """``apps/x/y.py`` -> ``apps.x.y``."""
    return rel.removesuffix(".py").replace("/", ".")


def path_for_module(module: str) -> str:
    """``apps.x.y`` -> ``apps/x/y.py``."""
    return module.replace(".", "/") + ".py"
```

  `generated.py`: `GENERATED_MARKER`, `generated_line`, `comparable_lines` (MOVED from
  `build_symbols` — keep behaviour byte-identical), `check_generated` (bodies as in the
  Interfaces block; each with a one-line docstring).
- [ ] **Step 4: repoint consumers** — the 10 `parents[N]` sites → `paths.REPO_ROOT`
  (`clusters._CHECK_SH = REPO_ROOT / "tooling/dry/check.sh"`; `gate._DEFAULT_BASELINE =
  REPO_ROOT / "tooling/dry/baseline.json"`; CLI `--root` defaults KEPT as
  `default=None` → `REPO_ROOT` fallbacks); the 3 scan-root walks
  (`check_new_symbols._python_files` → wrapper over `python_files` returning rel-posix
  strings; `size_ratchet._scan_files` → `python_files(root)`;
  `live_code.find` loop → `python_files(repo_root)`); `build_symbols`: delete the local
  `comparable_lines`, `from tooling.dry.common.generated import comparable_lines`;
  `registry/build_registry._module_path` → `paths.path_for_module`;
  `live_code._module_of` → `paths.module_for_path`. `config._module_files` UNTOUCHED
  (clarify #8). `probe/sources/registry.py`/`features.py` have no repo-root constant —
  untouched here.
- [ ] **Step 5: prove the move pure** — `pytest tests/tooling/ -n auto` → ALL green with
  ZERO test-body edits except the `comparable_lines` import repoint in
  `test_build_symbols.py` (`/prove-pure-move` genre: the suite is the multi-path lock;
  no behaviour test changes).
- [ ] **Step 6: lint + commit**

```bash
uv run ruff check tooling/dry tests/tooling/dry/test_common.py && \
  uv run mypy tooling/dry
git add tooling/dry tests/tooling/dry
git commit -m "refactor(dry-fix): tooling/dry/common — paths + generated (№16, pure move)"
```

**DoD:** grep `parents\[[0-9]\]` in `tooling/dry` returns ONLY
`common/paths.py` (1 site); suite green unchanged. **Risk/rollback:** revert commit;
no behaviour delta to unwind.

---

### Task 4: `common/ratchet.py` — the shared baseline shell (№16, pure compose part B)

**Files:**
- Create: `tooling/dry/common/ratchet.py`
- Modify: `tooling/dry/symbols/check_new_symbols.py`, `tooling/dry/size_ratchet.py`,
  `tooling/dry/jscpd/gate.py`
- Test: `tests/tooling/dry/test_common.py` (extend)

**Interfaces:**
- Produces:
  `load_json_baseline(path: Path, *, schema: int) -> dict[str, object]` (raises
  `ValueError` on schema mismatch) ·
  `write_json_baseline(path: Path, payload: dict[str, object], *,
  ensure_ascii: bool = True) -> None` ·
  `refuse_existing_snapshot(path: Path, tool: str) -> bool` (prints the house message,
  True = refuse) · `add_ratchet_modes(parser: argparse.ArgumentParser, *modes: str) ->
  None` (mutually-exclusive `--<mode>` group, required).
- Module docstring MUST carry the wrong-abstraction pin verbatim: "FUNCTIONS ONLY — the
  three baselines have different schemas; an ABC over the measure bodies is the Metz
  wrong abstraction (owner Q4, pinned — do not 'improve')."

- [ ] **Step 1: failing tests** (extend `test_common.py`):

```python
def test_load_json_baseline_rejects_wrong_schema(tmp_path: Path) -> None:
    p = tmp_path / "b.json"
    p.write_text('{"schema": 99}', encoding="utf-8")
    with pytest.raises(ValueError, match="schema"):
        load_json_baseline(p, schema=1)


def test_refuse_existing_snapshot_message(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    p = tmp_path / "b.json"
    assert refuse_existing_snapshot(p, "symbols ratchet") is False
    p.write_text("{}", encoding="utf-8")
    assert refuse_existing_snapshot(p, "symbols ratchet") is True
    out = capsys.readouterr().out
    assert "rebaseline is an owner-reviewed commit: delete the file first" in out
```

- [ ] **Step 2: RED** (`ImportError`), **Step 3: implement** (bodies per Interfaces;
  `write_json_baseline` appends `"\n"`, `indent=2`, honors `ensure_ascii`).
- [ ] **Step 4: compose the three shells** — behaviour-preserving ONLY:
  - `check_new_symbols`: `load_baseline` keeps its public name/signature but delegates
    parse to `load_json_baseline(path, schema=_SCHEMA)`; `_write_baseline` →
    `write_json_baseline`; `_snapshot` uses `refuse_existing_snapshot(path,
    "symbols ratchet")`; `main` uses `add_ratchet_modes(parser, "snapshot", "shrink",
    "check", "prune")`.
  - `size_ratchet`: same three swaps (`tool="size ratchet"`, modes snapshot/shrink/
    check); `load_baseline` keeps returning `SizeBaseline`.
  - `jscpd/gate`: `_load_baseline` delegates (catch `ValueError` → return `None`,
    preserving the "unknown schema → RED rebaseline event" print path);
    `_write_baseline` → `write_json_baseline(..., ensure_ascii=False)` (byte-parity);
    `_snapshot` → `refuse_existing_snapshot(path, "jscpd gate")`.
- [ ] **Step 5: prove pure** — `pytest tests/tooling/ -n auto` green with ZERO
  behaviour-test edits (existing snapshot-refuse / schema tests in
  `test_check_new_symbols.py`, `test_size_ratchets.py`, `test_jscpd_gate.py` are the
  lock). Byte-parity spot-check:
  `uv run python -m tooling.dry.size_ratchet --check` output unchanged.
- [ ] **Step 6: lint + commit** — `refactor(dry-fix): common/ratchet baseline shell (№16)`.

**DoD:** the three files share ONE load/write/refuse/modes implementation; no ABC; suite
green. **Risk/rollback:** revert; baselines on disk untouched by this task.

---

### Task 5: registry + FEATURES `--check` determinism tooth + check.sh wiring (№16 part C)

**Files:**
- Modify: `tooling/dry/registry/build_registry.py`,
  `tooling/dry/features/build_feature_index.py`, `tooling/dry/check.sh`
- Test: `tests/tooling/dry/test_feature_index.py`, `tests/tooling/dry/test_build_registry.py`,
  `tests/tooling/dry/test_check_sh.py`

**Interfaces:**
- Produces: `build_feature_index.main(["--root", <p>, "--check"]) -> int` (1 on
  determinism drift/hand edit, 0 clean, file untouched in check mode);
  `build_registry.main(["--check"]) -> int` (same semantics; regen path unchanged);
  both compare via `common.generated.check_generated`.

- [ ] **Step 1: failing tests** — `test_feature_index.py`:

```python
def test_check_mode_red_on_hand_edit_green_after_regen(tmp_path: Path) -> None:
    from tooling.dry.features.build_feature_index import main

    repo = _make_repo(tmp_path)
    assert main(["--root", str(repo)]) == 0          # regen writes the index
    assert main(["--root", str(repo), "--check"]) == 0
    out = repo / "docs/system/FEATURES.md"
    out.write_text(
        out.read_text(encoding="utf-8").replace("media intake", "EDITED"),
        encoding="utf-8",
    )
    assert main(["--root", str(repo), "--check"]) == 1
    assert "EDITED" in out.read_text(encoding="utf-8")  # check never writes
```

  `test_build_registry.py` (pure-compare unit — grimp can't walk fixture trees,
  clarify #7):

```python
def test_registry_check_compare_is_volatile_line_free() -> None:
    from tooling.dry.common.generated import check_generated

    a = "# DRY registry — generated\n| `k` | `p` | d | 1 | libs | libs |\n"
    assert check_generated(a, a)
    assert not check_generated(a, a.replace("| 1 |", "| 2 |"))
```

  `test_check_sh.py` additions (wiring lock):

```python
    assert text.count("tooling.dry.registry.build_registry") == 2   # regen + --check
    assert text.count("tooling.dry.features.build_feature_index") == 2
```

- [ ] **Step 2: RED** — `--check` is an unknown flag today (`argparse` SystemExit 2 /
  count assertions fail).
- [ ] **Step 3: implement** — both CLIs: render fresh text in memory (registry: reuse
  the whole `main` build path up to `_render`; extract
  `_render_current() -> str` used by both modes); `--check`: read the on-disk file
  (missing file → print + rc 1), `check_generated(fresh, on_disk)` → rc; regen mode
  unchanged (always writes, rc 0). `build_registry.main` gains `argv: list[str] | None
  = None` + argparse (`--check` only — no `--root`: grimp walks the real repo by
  construction).
- [ ] **Step 4: wire check.sh** — step 6 becomes regen THEN `--check`; step 7d likewise:

```bash
# 6. registry regen (lockfile behaviour) + determinism/hand-edit tooth
uv run python -m tooling.dry.registry.build_registry
uv run python -m tooling.dry.registry.build_registry --check
...
# 7d. feature index regen + determinism tooth
uv run python -m tooling.dry.features.build_feature_index
uv run python -m tooling.dry.features.build_feature_index --check
```

- [ ] **Step 5: GREEN** — targeted tests, then `tooling/dry/check.sh` end-to-end
  (expected: `== dry gate: GREEN ==`).
- [ ] **Step 6: lint + commit** — `feat(dry-fix): registry+FEATURES --check tooth (№16)`.

**DoD:** hand edit of either generated file reds the GATE (not the suite — deliberate,
design §4.16: no committed-freshness suite locks for these two); check mode never
writes. **Risk/rollback:** drop the two `--check` lines from check.sh.

---

### Task 6: `common/git.py` + honest git degradation at all 7 call sites (№9)

**Files:**
- Create: `tooling/dry/common/git.py`
- Modify: `tooling/dry/symbols/build_symbols.py` (`_short_sha`, `print_delta`),
  `tooling/dry/probe/reuse_probe.py` (`_last_modified_unix`, `rank`, `main`),
  `tooling/dry/probe/kpi.py` (`_head_commit_date`),
  `tooling/dry/cards_freshness.py` (`_is_stale`),
  `tooling/dry/features/build_feature_index.py` (`_spec_date`, `_short_sha`)
- Test: `tests/tooling/dry/test_common.py`, `tests/tooling/dry/test_build_symbols.py`,
  `tests/tooling/dry/test_reuse_probe.py`

**Interfaces:**
- Produces: `common.git.run_git(repo_root: Path, *args: str) -> str | None` — stdout on
  rc 0, `None` on ANY nonzero rc (caller prints its own honest degradation ONCE).
- New failure behaviours (design §4.9): `print_delta` on unavailable git → print
  `delta unknown (git unavailable) — skipping` (never "every row new"); missing HEAD
  blob for a NEW shard keeps all-rows-new; probe recency unavailable → ONE line
  `liveness: git recency unavailable — ranking by consumers only` + consumers-only
  rank; `kpi._head_commit_date(repo_root=REPO_ROOT)` gains `-C`; `_spec_date` → `None`
  (Task 11 renders `—`); `_is_stale` unknown-sha behaviour unchanged (now explicit).

- [ ] **Step 1: failing tests**:

```python
# test_common.py
def test_run_git_returns_stdout_or_none(tmp_path: Path) -> None:
    from tooling.dry.common.git import run_git

    assert run_git(tmp_path, "rev-parse", "HEAD") is None  # not a repo
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    assert run_git(tmp_path, "rev-parse", "--is-inside-work-tree") == "true\n"


# test_build_symbols.py
def test_print_delta_honest_when_git_unavailable(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    tree = make_tree(tmp_path)          # NOT a git repo
    out = tree / "docs/system/dry-symbols"
    write_shards(tree, out)
    print_delta(tree, out)
    text = capsys.readouterr().out
    assert "delta unknown (git unavailable) — skipping" in text
    assert "new symbols since last commit" not in text


# test_reuse_probe.py
def test_probe_prints_recency_unavailable_outside_a_repo(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = main(["mime", "--root", str(_tree(tmp_path)), "--no-radar"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "liveness: git recency unavailable — ranking by consumers only" in out
```

- [ ] **Step 2: RED** — run the three files; `ImportError` /
  `print_delta` currently prints `new symbols since last commit: N` with every row
  (plausible-default defect, seed §2) / no liveness line.
- [ ] **Step 3: implement** — `git.py` docstring: "One git runner for the dry tooling —
  a nonzero exit yields None, callers print their own honest degradation (№9)."

```python
def run_git(repo_root: Path, *args: str) -> str | None:
    """Stdout of ``git -C repo_root *args``; None on any nonzero exit."""
    proc = subprocess.run(
        ["git", "-C", str(repo_root), *args],
        capture_output=True,
        text=True,
    )
    return proc.stdout if proc.returncode == 0 else None
```

  Callers: `_short_sha` (both files) → `(run_git(root, "rev-parse", "--short",
  "HEAD") or "").strip() or "0000000"`; `print_delta` → first
  `if run_git(repo_root, "rev-parse", "HEAD") is None: print("delta unknown (git
  unavailable) — skipping"); return`, per-shard `run_git(..., "show", f"HEAD:{rel}")`
  → `None` = new shard = all rows new; `reuse_probe`: `_last_modified_unix` returns
  `int | None` via `run_git`; `main` computes `use_recency = run_git(repo_root,
  "rev-parse", "HEAD") is not None`, prints the liveness line when False, passes
  `rank(..., use_recency=use_recency)`; `rank` signature gains keyword
  `use_recency: bool = True` (skips the recency dict when False);
  `kpi._head_commit_date(repo_root: Path = REPO_ROOT)` via `run_git` → `"unknown"`;
  `cards_freshness._is_stale` via `run_git` → `None` = stale (comment: unknown sha /
  no repo → restamp); `build_feature_index._spec_date` via `run_git` → `None` on
  failure or empty (return type changes land in Task 11 — HERE keep `"—"` mapping
  inline to stay green).
- [ ] **Step 4: GREEN** — `pytest tests/tooling/ -n auto`.
- [ ] **Step 5: lint + commit** — `fix(dry-fix): honest git degradation via common/git (№9)`.

**DoD:** grep `subprocess.run(\n?\s*\["git"` under `tooling/dry` → only
`common/git.py`; every degradation path has a printed line + a test.
**Risk/rollback:** revert; prior plausible-default behaviour returns (known-bad but
non-destructive).

---

### Task 7: Ratchet type design + one-collect plumbing + honest wording (№14-part, №18, №21)

**Files:**
- Modify: `tooling/dry/symbols/check_new_symbols.py`, `tooling/dry/probe/kpi.py`
- Test: `tests/tooling/dry/test_check_new_symbols.py`,
  `tests/tooling/dry/test_symbol_docstrings.py`, `tests/tooling/dry/test_probe_kpi.py`

**Interfaces (Produces — Task 8 and Task 15 consume):**

```python
class Defect(StrEnum):
    MISSING_DOCSTRING = "missing_docstring"
    BARE_HATCH = "bare_hatch"
    STUB_REASON = "stub_reason"
    DEAD_HATCH = "dead_hatch"

@dataclass(frozen=True, slots=True)
class Violation:
    symbol: Symbol
    defect: Defect

@dataclass(frozen=True, slots=True)
class BaselineFile:
    ids: frozenset[str]
    hatches_previous: int

def load_baseline(path: Path) -> BaselineFile: ...
def render_violation(violation: Violation) -> str: ...
def violations(
    repo_root: Path,
    baseline: frozenset[str],
    *,
    symbols: tuple[Symbol, ...] | None = None,
) -> tuple[Violation, ...]: ...
def live_hatch_count(
    repo_root: Path, *, symbols: tuple[Symbol, ...] | None = None
) -> int: ...
def prune_dead_hatches(
    repo_root: Path, *, symbols: tuple[Symbol, ...] | None = None
) -> list[str]: ...
```

`_undocumented_mandate(symbols: tuple[Symbol, ...]) -> tuple[Symbol, ...]` becomes a
pure filter; `_DEFECT_PROSE: Mapping[Defect, str]` is the ONE prose table
(MISSING_DOCSTRING → `"missing docstring (add a first-line docstring or a reasoned
hatch)"` — presence-honest, №21). `_STUB_REASONS` + its branch DELETED (every member
< 20 chars — `_MIN_REASON_LEN` fires first; unreachable). `_load_meta` DELETED —
`"hatches_previous"` literal lives only in `BaselineFile` parsing. `kpi._load`
validates `data["schema"] == 1` → `ValueError` on mismatch.

- [ ] **Step 1: rewrite the touched tests RED-first** — in
  `test_check_new_symbols.py` update every `violations(...)` call site to the typed
  API, e.g.:

```python
def test_new_undocumented_symbol_is_red(tmp_path: Path) -> None:
    tree = _tree(tmp_path, "def fresh_helper(x: int) -> int:\n    return x\n")
    out = violations(tree, baseline=frozenset())
    assert len(out) == 1
    assert out[0].defect is Defect.MISSING_DOCSTRING
    assert out[0].symbol.qualname == "fresh_helper"
```

  Split the count-only assertion (№27 pre-work rides here naturally):

```python
def test_bare_hatch_is_flagged_as_bare(tmp_path: Path) -> None:
    body = "def a(x: int) -> int:  # dry: skip\n    return x\n"
    out = violations(_tree(tmp_path, body), baseline=frozenset())
    assert [v.defect for v in out] == [Defect.BARE_HATCH]


def test_short_reason_is_flagged_as_stub(tmp_path: Path) -> None:
    # every old _STUB_REASONS word is < 20 chars — the length floor subsumes
    # the deleted stub-word list; "todo" pins that class.
    body = "def b(x: int) -> int:  # dry: skip -- todo\n    return x\n"
    out = violations(_tree(tmp_path, body), baseline=frozenset())
    assert [v.defect for v in out] == [Defect.STUB_REASON]
```

  New pins: `load_baseline` on `{"schema": 2, ...}` raises `ValueError`;
  `load_baseline` returns `BaselineFile(ids=frozenset({...}), hatches_previous=0)`;
  `test_probe_kpi.py`: `_load`-backed `summary_line` on `{"schema": 2, ...}` raises
  `ValueError`. `test_symbol_docstrings.py` becomes:

```python
def test_no_new_undocumented_public_symbols() -> None:
    baseline = load_baseline(_BASELINE)
    out = violations(_ROOT, baseline=baseline.ids)
    assert not out, (
        "new public symbols need a first-line docstring or a reasoned hatch "
        "(`# dry: skip -- <why, >=20 chars>`):\n"
        + "\n".join(render_violation(v) for v in out)
    )
```

- [ ] **Step 2: RED** — `ImportError: cannot import name 'Defect'` etc.
- [ ] **Step 3: implement** per the Interfaces block. CLI `_check`/`_shrink`/
  `_snapshot`/`_prune` each do `symbols = collect_symbols(repo_root)` ONCE and pass
  `symbols=symbols` down (№18 — same 2–3 s saving as the rejected cache, zero
  implicit state). `_check` prints `render_violation(v)` per row
  (`f"{s.file}:{s.line} {s.qualname} — {_DEFECT_PROSE[defect]}"`).
- [ ] **Step 4: GREEN + suite**, **Step 5: lint + commit** —
  `refactor(dry-fix): Violation/Defect + BaselineFile + one-collect plumbing (№14/18/21)`.

**DoD:** tests assert enum members, not prose substrings; `grep -c "hatches_previous"
tooling/dry/symbols/check_new_symbols.py` == 2 (dataclass parse + snapshot/shrink
write helper); `_STUB_REASONS` gone; kpi schema checked. **Risk/rollback:** revert —
public CLI behaviour is unchanged (prints/exit codes identical), so no data migration.

---

### Task 8: `--prune` leaves the gate; `--check` reds on dead hatches (№10, §2.4 supersession)

**Files:**
- Modify: `tooling/dry/symbols/check_new_symbols.py` (`_check`),
  `tooling/dry/check.sh` (7b), `tooling/dry/README.md` (verb split, two sections)
- Test: `tests/tooling/dry/test_check_new_symbols.py`, `tests/tooling/dry/test_check_sh.py`

**Interfaces:** `_check` rc 1 when EITHER violations OR dead hatches exist; dead-hatch
line format:
`dead hatch <file>:<line> — no longer suppresses anything; run 'uv run python -m
tooling.dry.symbols.check_new_symbols --prune' and commit` (rendered through
`_DEFECT_PROSE[Defect.DEAD_HATCH]`, clarify #5).

- [ ] **Step 1: failing tests**:

```python
def test_check_reds_on_a_dead_hatch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from tooling.dry.symbols.check_new_symbols import main

    body = (
        "def done(x: int) -> int:  # dry: skip -- was undocumented, now it is not\n"
        '    """Documented now — the hatch above is dead."""\n'
        "    return x\n"
    )
    tree = _tree(tmp_path, body)
    baseline = tmp_path / "b.json"
    baseline.write_text(
        json.dumps(
            {"schema": 1, "undocumented": ["keep/one.py::f"],
             "meta": {"hatches_previous": 0}}
        ),
        encoding="utf-8",
    )
    rc = main(["--check", "--root", str(tree), "--baseline", str(baseline)])
    out = capsys.readouterr().out
    assert rc == 1
    assert "dead hatch" in out and "--prune" in out
```

  (baseline carries one still-alive foreign id so the blind-scan floor does not fire —
  the fixture tree has 0 undocumented symbols… **NO**: 0 undocumented vs non-empty
  baseline IS the blind-scan floor. Give the tree a second, undocumented function
  `def legacy(x: int) -> int: ...` whose id IS the baseline entry — then undocumented
  count is 1, floor silent, hatch dead. Write the fixture exactly so:)

```python
    body = (
        "def done(x: int) -> int:  # dry: skip -- was undocumented, now it is not\n"
        '    """Documented now — the hatch above is dead."""\n'
        "    return x\n\n\n"
        "def legacy(x: int) -> int:\n"
        "    return x\n"
    )
    ...
    {"schema": 1, "undocumented": [f"{_PKG}/svc.py::legacy"],
     "meta": {"hatches_previous": 0}}
```

  `test_check_sh.py`: order test becomes

```python
    assert order == ["--check", "--shrink"]
```

  plus `assert "check_new_symbols --prune" not in text`.
- [ ] **Step 2: RED** — dead hatch passes `--check` today (rc 0); order test asserts
  the old triple.
- [ ] **Step 3: implement** — in `_check` after the violations print:

```python
    all_hatches = find_hatches(repo_root, _python_files(repo_root))
    dead = set(all_hatches) - _live_hatch_keys(repo_root, symbols=symbols)
    for file, line in sorted(dead):
        print(f"  {_DEFECT_PROSE[Defect.DEAD_HATCH].format(file=file, line=line)}")
    ...
    return 1 if out or dead else 0
```

  check.sh 7b — remove the `--prune` line; comment explains the verb split (gate =
  check+shrink; prune = explicit local command; pointer to README "Running the gate");
  README: update the 7b description in "Running the gate" + add the explicit-prune flow
  to "Baseline & ratchet rules" ("`--check` reporting a dead hatch → run
  `check_new_symbols --prune` locally and commit the deletion — the gate never
  rewrites `apps/`/`libs/` source"). This is the ONE authorized `83ac52cf` supersession
  (§2.4): the check-BEFORE-shrink essence stays.
- [ ] **Step 4: GREEN + `tooling/dry/check.sh` run**, **Step 5: lint + commit** —
  `feat(dry-fix): dead-hatch red in --check; prune leaves the gate (№10)`.

**DoD:** gate chain = `--check → --shrink`; dead hatch = rc 1 with remediation command;
prune still works as a CLI mode (existing prune tests untouched and green).
**Risk/rollback:** re-add the 7b prune line (one-line revert in check.sh).

---

### Task 9: Probe per-source health + `SOURCES:` line + sentinel canary (№5 + №14-part)

**Files:**
- Modify: `tooling/dry/probe/sources/__init__.py` (+`SourceStatus`),
  `tooling/dry/probe/sources/{symbols,registry,live_code,features}.py` (+`health`),
  `tooling/dry/probe/reuse_probe.py` (`_SOURCES` Mapping, SOURCES line, halves from
  enum, glossary segment)
- Test: `tests/tooling/dry/test_reuse_probe.py`

**Interfaces:**

```python
# sources/__init__.py
@dataclass(frozen=True, slots=True)
class SourceStatus:
    source: ProbeSource
    ok: bool
    note: str

class SourceModule(Protocol):
    # AMENDED at Execute (live mypy 2026-07-12): callable ATTRIBUTES do NOT
    # typecheck — protocol attributes are mutable, hence INVARIANT, so mypy
    # demands an exact positional-only Callable match and rejects named-param
    # module functions. METHOD members are the form mypy's module-as-protocol
    # support actually handles (self is dropped for module assignment; proven
    # in a scratch probe, dict-literal context included). Plan pin superseded.
    def find(
        self, terms: frozenset[str], repo_root: Path
    ) -> list[Candidate]: ...
    def health(self, repo_root: Path) -> SourceStatus: ...

# reuse_probe.py
_SOURCES: Mapping[ProbeSource, SourceModule] = {
    ProbeSource.SYMBOLS: symbols_source,
    ProbeSource.REGISTRY: registry_source,
    ProbeSource.LIVE_CODE: live_code_source,
    ProbeSource.FEATURES: features_source,
}
```

Health rules (design §4.5): symbols/live_code → `engine.has_scan_roots(repo_root)`
(note `no symbol scan root (apps/libs) under <root>`); registry → file exists AND ≥1
parsed row (note `MISSING (docs/system/dry-registry.md)` / `0 rows parsed`); features →
≥1 `*.md` under the two spec bases (note `no spec files under docs/system/apps|libs`).
Probe main: compute all statuses; print ONE line before the halves —
`SOURCES: symbols ok · registry MISSING (docs/system/dry-registry.md) · live_code ok ·
features ok · glossary 4 rows`; SKIP `find()` of not-ok sources (clarify #4); DELETE
`_SYMBOL_HALF` (symbol half = `c.source is not ProbeSource.FEATURES`); exit 0 always.

- [ ] **Step 1: failing tests**:

```python
def test_sources_line_reports_missing_registry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = main(["mime", "--root", str(_tree(tmp_path)), "--no-radar"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "SOURCES:" in out
    assert "registry MISSING (docs/system/dry-registry.md)" in out
    assert "symbols ok" in out


def test_sources_drift_lock_every_enum_member_mapped() -> None:
    from tooling.dry.probe.reuse_probe import _SOURCES

    assert set(_SOURCES) == set(ProbeSource)


def test_sentinel_business_today_is_findable() -> None:
    # business_today is drift-locked by timezone.md's registry table — the most
    # rename-proof anchor in the repo (design §4.5).
    _ROOT = Path(__file__).resolve().parents[3]
    hits = symbols_source.find(frozenset({"business_today"}), _ROOT)
    assert any(c.file == "libs/core/timezone.py" for c in hits)
```

- [ ] **Step 2: RED** — no `SOURCES:` line today; `_SOURCES` is a tuple (TypeError on
  `set(_SOURCES) == set(ProbeSource)` semantics — assert fails); sentinel test is GREEN
  already (proven live at Plan — it is a canary pin, not a change test; keep it).
- [ ] **Step 3: implement** per Interfaces (each `health` ~5 lines; `symbols.health`
  and `live_code.health` import `has_scan_roots` from the engine — Task 1 produced it).
- [ ] **Step 4: GREEN + suite**, **Step 5: lint + commit** —
  `feat(dry-fix): probe source health + SOURCES status line (№5)`.

**DoD:** a probe run on a tree with a missing/degraded source shows it in EVERY pasted
report; drift-lock pins enum↔mapping totality; gibberish query still exits 0.
**Risk/rollback:** revert — probe returns to silent-`[]` behaviour (known-bad).

---

### Task 10: run_radar honesty + area semantics + `Pair` rename (№6, №13, №14-part)

**Files:**
- Modify: `tooling/dry/jscpd/gate.py` (`_Pair` → `Pair`),
  `tooling/dry/probe/clusters.py` (import + `RadarResult` + `families`/`render_report`)
- Test: `tests/tooling/dry/test_probe_clusters.py`, `tests/tooling/dry/test_jscpd_gate.py`,
  `tests/tooling/dry/test_reuse_probe.py`

**Interfaces:**

```python
# gate.py — rename only (public param type of clusters.families / run_radar):
class Pair(TypedDict): ...      # was _Pair; no alias kept (tooling-internal)

# clusters.py
@dataclass(frozen=True, slots=True)
class RadarResult:
    pairs: list[Pair] | None    # None = radar unavailable
    note: str | None            # first stderr line / exception text

def run_radar(repo_root: Path) -> RadarResult: ...
```

`run_radar` wraps the `npx` run + report read in
`try/except (FileNotFoundError, OSError, json.JSONDecodeError, KeyError)` →
`RadarResult(None, <reason>)`; nonzero rc WITH a report file stays legal (jscpd exits 1
on clones); nonzero rc WITHOUT a report → `RadarResult(None, first stderr line)`.
`_print_radar`: `pairs is None` → print
`duplicate-families radar unavailable — <note>`, still exit 0. `render_report` with
empty `areas` titles `repo-wide duplicate families: N` (no fake "in your area"); with
areas — unchanged. DELETE the dead `if size >= 2` guard; `families` test asserts
`all(len(f.locations) >= 2 for f in fams)` instead.

- [ ] **Step 1: failing tests**:

```python
def test_run_radar_unavailable_without_npx(monkeypatch, tmp_path: Path) -> None:
    from tooling.dry.probe import clusters

    def _no_npx(*args: object, **kwargs: object) -> object:
        raise FileNotFoundError("npx")

    monkeypatch.setattr(clusters.subprocess, "run", _no_npx)
    result = clusters.run_radar(tmp_path)
    assert result.pairs is None
    assert "npx" in (result.note or "")


def test_render_report_repo_wide_title_without_area() -> None:
    pairs = [_pair("apps/x/a.py", "apps/x/b.py")]
    fams = families(pairs, areas=())
    text = render_report(fams, areas=())
    assert text.startswith("repo-wide duplicate families: 1")
    assert "in your area" not in text
    assert all(len(f.locations) >= 2 for f in fams)
```

  Probe-side (exit-0 contract survives a dead radar):

```python
def test_probe_exit_zero_when_radar_unavailable(
    tmp_path: Path, capsys, monkeypatch
) -> None:
    from tooling.dry.probe import clusters

    monkeypatch.setattr(
        clusters, "run_radar",
        lambda root: clusters.RadarResult(pairs=None, note="npx not found"),
    )
    rc = main(["mime", "--root", str(_tree(tmp_path))])   # radar NOT disabled
    out = capsys.readouterr().out
    assert rc == 0
    assert "duplicate-families radar unavailable — npx not found" in out
```

- [ ] **Step 2: RED** — `run_radar` raises `FileNotFoundError` today (probe contract
  violation, seed §2); title says "in your area" without areas.
- [ ] **Step 3: implement** + rename `_Pair` → `Pair` across the 4 files (clarify #3):
  `gate.py`, `clusters.py`, `test_jscpd_gate.py`, `test_probe_clusters.py` — grep
  `_Pair` afterwards MUST return zero hits.
- [ ] **Step 4: GREEN + suite**, **Step 5: lint + commit** —
  `fix(dry-fix): radar unavailability is printed, never raised; honest area title (№6/13)`.

**DoD:** probe exits 0 with the unavailable line when npx/report is missing; repo-wide
title honest; `Pair` public; zero `_Pair` references. **Risk/rollback:** revert commit.

---

### Task 11: Feature-index floor + cards_freshness floors + Card/SpecRow types (№7, №8, №14-part)

**Files:**
- Modify: `tooling/dry/features/build_feature_index.py`,
  `tooling/dry/cards_freshness.py`, `tooling/dry/registry/cards.py`
- Test: `tests/tooling/dry/test_feature_index.py`, `tests/tooling/dry/test_cards_freshness.py`

**Interfaces:**

```python
# cards.py
@dataclass(frozen=True, slots=True)
class CardScope:
    paths: tuple[str, ...]
    sha: str

@dataclass(frozen=True, slots=True)
class Card:
    key: str
    path: str
    scope: CardScope | None = None      # replaces scope_paths + verified_sha

# cards_freshness.py
@dataclass(frozen=True, slots=True)
class StaleEntry:
    card: Card
    reason: str        # "changed since <sha>" | "path gone: <p>"

class FreshnessReport:   # stale becomes tuple[StaleEntry, ...]
    stale: tuple[StaleEntry, ...]
    fresh: tuple[Card, ...]
    unstamped: tuple[Card, ...]

# build_feature_index.py
class SpecRow:
    last_modified: str | None    # None = untracked / git failure; render "—"
```

Floors: `build_feature_index.main` regen mode — `if not rows: print("feature index:
RED — 0 spec rows (docs/system/apps + docs/system/libs missing or empty); file
untouched"); return 1` (check.sh `set -e` propagates). `cards_freshness`:
(a) a stamped card with ANY scope path missing on disk → `StaleEntry(card,
f"path gone: {p}")` (today `git log <sha>..HEAD -- bogus` is empty → forever fresh —
the seed's permanent-freshness hole); (b) `parse_cards(...) == ()` → print
`cards freshness: WARNING — 0 cards parsed (parser or skill-dir breakage?)` (still
rc 0 — report-only); (c) NEW suite drift-lock: the REAL skill dir parses ≥ 4 cards
(the `be9f6869` stamped set). On-disk card format UNTOUCHED — `CardScope` is in-memory
only (design §4.14).

- [ ] **Step 1: failing tests**:

```python
# test_feature_index.py
def test_zero_spec_rows_is_red_and_file_untouched(tmp_path: Path) -> None:
    from tooling.dry.features.build_feature_index import main

    (tmp_path / "docs/system").mkdir(parents=True)   # no apps/, no libs/
    out = tmp_path / "docs/system/FEATURES.md"
    out.write_text("previous content\n", encoding="utf-8")
    assert main(["--root", str(tmp_path)]) == 1
    assert out.read_text(encoding="utf-8") == "previous content\n"


# test_cards_freshness.py
def test_gone_scope_path_flags_stale(tmp_path: Path) -> None:
    repo, sha = _make_repo(tmp_path)
    card = (
        f"### libs.demo.x\n`libs/demo/x.py`\n"
        f"**Card scope:** paths `libs/demo/GONE.py` · verified `{sha}`\n"
        "- **Use when:** testing.\n"
    )
    report = check_freshness(repo, _skill_dir(tmp_path, card))
    assert len(report.stale) == 1
    assert report.stale[0].reason == "path gone: libs/demo/GONE.py"


def test_real_skill_dir_parses_stamped_cards() -> None:
    _ROOT = Path(__file__).resolve().parents[3]
    cards = parse_cards(_ROOT / ".claude/skills/dry")
    assert len(cards) >= 4, "0/few cards parsed — parser or skill-dir breakage"
    assert sum(1 for c in cards if c.scope is not None) >= 4   # be9f6869 set
```

  Update existing scope tests to `card.scope.paths` / `card.scope.sha` /
  `card.scope is None`; update `test_untracked_spec_renders_dash_date` to
  `fresh.last_modified is None` + a render assert that the row prints `—`.
- [ ] **Step 2: RED** — regen writes `features: 0` rc 0 today; gone-path card reports
  FRESH today; `Card.scope` attribute missing.
- [ ] **Step 3: implement** (parser emits `CardScope` when the scope line matches;
  `check_freshness` checks `all((repo_root / p).exists() for p in card.scope.paths)`
  BEFORE the git call; `main` prints `reason` beside each stale key).
- [ ] **Step 4: GREEN + suite**, **Step 5: lint + commit** —
  `feat(dry-fix): feature-index + cards floors; CardScope | None (№7/8/14)`.

**DoD:** 0-spec regen reds without touching the file; a typo'd scope path can no longer
keep a card eternally fresh; the two invalid states (`paths` without `sha`) are
unrepresentable. **Risk/rollback:** revert; report-only surfaces, no data risk.

---

### Task 12: features probe source dedup via `collect_specs` (№17)

**Files:**
- Modify: `tooling/dry/probe/sources/features.py` (≈ −85 lines),
  `tooling/dry/features/build_feature_index.py` (two-consumer comment pin)
- Test: `tests/tooling/dry/test_reuse_probe.py`

**Interfaces:** `features.find` reimplemented over
`build_feature_index.collect_specs(repo_root)`; `Candidate.key = row.name`,
`file = f"docs/system/{row.rel_path}"`, `context = row.description or row.name`;
DELETE `_index_candidates` + `_FEATURES_ROW_RE` + `_h1_name` + `_spec_candidates`
(FEATURES.md is DERIVED from the same specs — its only unique rows were
`⚠️ no description` placeholders = false positives, verified at dry-3 Post-work).
`collect_specs` gets the load-bearing comment: "Two consumers: the FEATURES.md
generator AND the probe's features source (№17) — a parser change here can silently
blind the probe; the probe keeps its own fixture tests."

- [ ] **Step 1: failing tests** (probe-side fixtures, independent of the index —
  pre-mortem pin §5.13):

```python
def test_features_source_finds_by_description(tmp_path: Path) -> None:
    cands = features_source.find(frozenset({"mime detection"}), _tree(tmp_path))
    assert [c.key for c in cands] == ["media intake"]
    assert cands[0].context == "Inbound media files: mime detection."


def test_features_source_ignores_features_md(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    ghost = tree / "docs/system/FEATURES.md"
    ghost.write_text(
        "| [ghost row](apps/x/ghost.md) | only in the index | — |\n",
        encoding="utf-8",
    )
    assert features_source.find(frozenset({"ghost"}), tree) == []
```

- [ ] **Step 2: RED** — `ghost` IS found today via `_index_candidates`;
  description-match already passes (H1+description grep) — keep as a pin.
- [ ] **Step 3: implement**, **Step 4: GREEN + suite** (existing
  `test_features_source_matches_spec_h1` must stay green — `collect_specs` extracts the
  same H1 name), **Step 5: lint + commit** —
  `refactor(dry-fix): features source reads collect_specs, index grep deleted (№17)`.

**DoD:** one spec-parsing implementation (`collect_specs`); FEATURES.md never read by
the probe; ≈85 lines gone (`git diff --stat` shows net negative).
**Risk/rollback:** revert restores the double parser.

---

### Task 13 [P]: UTF-8 everywhere + the pinned-env locale regression test (№11)

**Files:**
- Modify: every `read_text()` / `.open()` / `write_text()` in `tooling/dry/**/*.py`
  (live-grep enumeration, 23 read + 7 write sites across 14 files — see DoD grep);
  `find_hatches` switches to `tokenize.open`
- Test: `tests/tooling/dry/test_check_new_symbols.py`

**Interfaces:** none new — every file I/O gains `encoding="utf-8"`;
`find_hatches` reads via `tokenize.open(repo_root / rel)` (PEP 263-aware, UTF-8
default).

- [ ] **Step 1: failing test** (env pins are LOAD-BEARING — ledger: `LC_ALL=C` alone is
  false-green on 3.13):

```python
def test_hatch_scan_survives_c_locale(tmp_path: Path) -> None:
    # PEP 538 coercion masks the C locale unless explicitly disabled — proven
    # at Plan 2026-07-12: with these four vars, plain read_text() raises
    # UnicodeDecodeError (preferred encoding ANSI_X3.4-1968).
    body = (
        "def f(x: int) -> int:"
        "  # dry: skip -- причина по-русски достаточной длины для флора\n"
        "    return x\n"
    )
    tree = _tree(tmp_path, body)
    env = os.environ | {
        "LC_ALL": "C",
        "LANG": "C",
        "PYTHONCOERCECLOCALE": "0",
        "PYTHONUTF8": "0",
    }
    code = (
        "from pathlib import Path\n"
        "from tooling.dry.symbols.check_new_symbols import violations\n"
        f"print(len(violations(Path({str(tree)!r}), baseline=frozenset())))\n"
    )
    proc = subprocess.run(
        ["uv", "run", "python", "-c", code],
        env=env,
        cwd=Path(__file__).resolve().parents[3],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip().splitlines()[-1] == "0"   # valid RU-reason hatch
```

- [ ] **Step 2: RED** — `UnicodeDecodeError` in `find_hatches` (`.open()` uses the C
  locale's ASCII), rc 1.
- [ ] **Step 3: implement** — sweep with
  `grep -rn "read_text()\|\.open()\|write_text(" tooling/dry --include='*.py'`;
  every hit gains `encoding="utf-8"` (json read/write sites included — deterministic
  regardless of env); `find_hatches`:

```python
        with tokenize.open(repo_root / rel) as handle:
```

- [ ] **Step 4: GREEN + suite**, **Step 5: lint + commit** —
  `fix(dry-fix): UTF-8 everywhere; tokenize.open for hatches; C-locale test (№11)`.

**DoD:** the DoD grep `grep -rn "read_text()\|\.open()" tooling/dry --include='*.py'`
returns ZERO encoding-less hits (only `tokenize.open` + `encoding="utf-8"` forms);
regression test green. **Risk/rollback:** none — pure explicitness.

---

### Task 14 [P]: Glossary CANONICAL column made live (№12)

**Files:**
- Modify: `tooling/dry/probe/glossary.py`
- Test: `tests/tooling/dry/test_probe_glossary.py`

**Interfaces:**

```python
_STOPWORDS = frozenset({"for", "via"})
_MIN_STEM = 3

def canonical_stems(canonical: str) -> tuple[str, ...]:
    """Meaningful stems of a CANONICAL cell: strip `/`-splits, backticks,
    glob/placeholder syntax (`*`, `<...>`, `_` separators); drop stems shorter
    than 3 chars and the {for, via} stopwords."""
```

Behaviour (design §4.12): `` `build_*` / `render_*` `` → `("build", "render")`;
`` `<x>_for_<y>` `` → `()`; `` `*_via_chain` / `walk_*` `` → `("chain", "walk")`;
`` `ensure_*` / `validate_*` `` → `("ensure", "validate")`. Both `_row_tokens`
(matching) and `expand` (emission) use the stems — raw globs never enter the expansion
set.

- [ ] **Step 1: failing tests**:

```python
@pytest.mark.parametrize(
    ("canonical", "stems"),
    [
        ("`build_*` / `render_*`", ("build", "render")),
        ("`<x>_for_<y>`", ()),
        ("`*_via_chain` / `walk_*`", ("chain", "walk")),
        ("`ensure_*` / `validate_*`", ("ensure", "validate")),
    ],
)
def test_canonical_stems(canonical: str, stems: tuple[str, ...]) -> None:
    assert canonical_stems(canonical) == stems


def test_expand_emits_stems_not_globs(tmp_path: Path) -> None:
    md = tmp_path / "SKILL.md"
    md.write_text(_MINI, encoding="utf-8")
    expanded = expand(["маппинг"], parse_glossary(md))
    assert "mapping" in expanded and "lookup" in expanded
    assert not any("*" in t or "<" in t for t in expanded)


def test_real_glossary_canonical_column_is_live() -> None:
    # kills the "inert CANONICAL column" class: the STEMS alone (no synonyms)
    # of >=1 real-table row must hit the live symbol walk.
    _ROOT = Path(__file__).resolve().parents[3]
    rows = parse_glossary(_ROOT / ".claude/skills/dry/SKILL.md")
    for row in rows:
        stems = frozenset(canonical_stems(row.canonical))
        if stems and symbols_source.find(stems, _ROOT):
            break
    else:
        raise AssertionError("no glossary row's canonical stems hit any symbol")
```

- [ ] **Step 2: RED** — `canonical_stems` does not exist; the live-probe proof at Plan:
  `expand(["отрисовать"])` today emits the raw `build_*`/`render_*` globs
  (`find("build_*") == 0` vs `find("build") == 99` — measured), so
  `test_expand_emits_stems_not_globs` is red on the glob assert.
- [ ] **Step 3: implement** (`re.split(r"[*<>_]+", token)` per `/`-part, filter by
  `_MIN_STEM` + `_STOPWORDS`; `expand` updates the emission set; the loop breaks at
  the first hit so the live drift-lock usually costs ONE engine walk).
- [ ] **Step 4: GREEN + suite**, **Step 5: lint + commit** —
  `fix(dry-fix): glossary canonical stems are live probe terms (№12)`.

**DoD:** a RU query reaches `build`/`render`-named symbols through the CANONICAL column
alone. **Risk/rollback:** revert; synonyms-only signal returns.

---

### Task 15 [P]: Independent ruff-band canary (№30)

**Files:**
- Test: `tests/tooling/dry/test_symbol_docstrings.py` (append)

**Interfaces:** consumes Task 7's `load_baseline` (`BaselineFile.ids`).

- [ ] **Step 1: write the test** (no impl — the test IS the deliverable; it must be
  GREEN immediately given live numbers ruff 1668 vs engine ≈1224 → ratio ≈ 0.73):

```python
def test_independent_docstring_band() -> None:
    # Order-of-magnitude tripwire from an INDEPENDENT parser (ruff, Rust AST):
    # catches PARTIAL engine blindness the 0-floors cannot see (design §4.30).
    # Semantics differ by design (ruff counts D100/D104/D105/D107 + handlers/
    # providers the engine excludes) — band, not equality.
    baseline = load_baseline(_BASELINE)
    if not baseline.ids:
        pytest.skip("empty baseline — band undefined")
    proc = subprocess.run(
        ["uv", "run", "ruff", "check", "apps", "libs",
         "--select", "D1", "--statistics", "--exit-zero"],
        cwd=_ROOT,
        capture_output=True,
        text=True,
    )
    match = re.search(r"Found (\d+) errors", proc.stdout)
    assert match is not None, proc.stdout + proc.stderr
    ruff_count = int(match.group(1))
    engine_count = len(violations(_ROOT, baseline=frozenset()))
    assert ruff_count > 0 and engine_count > 0
    assert 0.2 <= engine_count / ruff_count <= 5.0, (
        f"engine {engine_count} vs ruff {ruff_count} — partial blindness?"
    )
```

  (`violations(_ROOT, baseline=frozenset())` = every in-scope undocumented symbol —
  the engine-side count; reference at Plan: ≈1224 post-merge vs ruff 1668.)
- [ ] **Step 2: run** — `pytest tests/tooling/dry/test_symbol_docstrings.py -v` →
  both tests PASS (this canary is a pin, not a change; its RED case is a FUTURE
  partial-blindness regression). Verify the tripwire once by hand: temporarily narrow
  `_SCAN_ROOTS` to `("libs",)` in a scratch run → the band assert fires (mutation
  proof, dry-2 `f947a2b8` genre — do NOT commit the mutation).
- [ ] **Step 3: lint + commit** — `test(dry-fix): independent ruff D1 band canary (№30)`.

**DoD:** band test green on the live tree; mutation-proof witnessed (record the failing
assert text in the ledger). **Risk/rollback:** delete the test.

---

### Task 16 [cuttable]: Test top-ups — registry/live_code sources, `_shrink`, `--check` branches, pins (№25–28)

**Files:**
- Test: `tests/tooling/dry/test_reuse_probe.py` (registry+live_code source tests),
  `tests/tooling/dry/test_check_new_symbols.py` (`_shrink`),
  `tests/tooling/dry/test_build_symbols.py` (№26), `tests/tooling/dry/test_probe_clusters.py`
  + `tests/tooling/dry/test_check_sh.py` (№28), `tests/tooling/dry/test_symbols_engine.py` (№27 pin)

**Interfaces:** none new — pins over existing behaviour.

- [ ] **Step 1: №25 registry source** (fixture registry file in the probe `_tree` +
  real-file drift-lock):

```python
_REGISTRY_ROW = (
    "| `libs.demo.media` | `libs/demo/media.py` | Maps kinds | 3 | libs | libs | \n"
)


def test_registry_source_finds_and_counts(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    reg = tree / "docs/system/dry-registry.md"
    reg.parent.mkdir(parents=True, exist_ok=True)
    reg.write_text(
        "| component | path | description | consumers | projects | level |\n"
        "|---|---|---|---|---|---|\n" + _REGISTRY_ROW,
        encoding="utf-8",
    )
    cands = registry_source.find(frozenset({"maps"}), tree)
    assert [c.key for c in cands] == ["libs.demo.media"]
    assert registry_source.consumers_by_module(tree) == {"libs.demo.media": 3}


def test_registry_source_real_file_drift_lock() -> None:
    _ROOT = Path(__file__).resolve().parents[3]
    consumers = registry_source.consumers_by_module(_ROOT)
    assert "libs.core.timezone" in consumers   # 119-row registry parses
```

- [ ] **Step 2: №25 live_code cap + dedupe**:

```python
def test_live_code_caps_at_50_and_dedupes(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    blob = "\n".join(f"mime_line_{i} = {i}" for i in range(80)) + "\n"
    (tree / "libs/demo/bulk.py").write_text(blob, encoding="utf-8")
    cands = live_code_source.find(frozenset({"mime"}), tree)
    assert len(cands) == 50
    assert len({(c.file, c.line) for c in cands}) == 50
```

- [ ] **Step 3: №25 `_shrink` heal + never-grow** (drive `main` on a fixture tree with
  a baseline of one healed + one live id; assert healed id leaves, live id stays, and
  a hand-added bogus id is REMOVED, never joined by new ids):

```python
def test_shrink_heals_and_never_grows(tmp_path: Path) -> None:
    from tooling.dry.symbols.check_new_symbols import main

    body = (
        'def healed(x: int) -> int:\n    """Now documented."""\n    return x\n\n\n'
        "def legacy(x: int) -> int:\n    return x\n"
    )
    tree = _tree(tmp_path, body)
    baseline = tmp_path / "b.json"
    ids = [f"{_PKG}/svc.py::healed", f"{_PKG}/svc.py::legacy", "bogus/hand.py::x"]
    baseline.write_text(
        json.dumps({"schema": 1, "undocumented": ids,
                    "meta": {"hatches_previous": 0}}),
        encoding="utf-8",
    )
    assert main(["--shrink", "--root", str(tree), "--baseline", str(baseline)]) == 0
    kept = json.loads(baseline.read_text(encoding="utf-8"))["undocumented"]
    assert kept == [f"{_PKG}/svc.py::legacy"]
```

- [ ] **Step 4: №26 `check_shards` branch tests** (extra shard → rc 1 with
  `extra shard (package gone)`; regen deletes a stale shard + prints
  `shard removed (package gone)`).
- [ ] **Step 5: №27 pins** — engine: `def f():\n    """   """\n` →
  `docstring_first_line is None`; probe negative per-half (strengthen
  `test_gibberish_query_empty_and_exit_zero`: assert BOTH `== similar symbols ==` and
  `== similar FEATURES ==` headers present AND `out.count("nothing found") >= 2`).
  (`load_baseline` schema pin + bare/stub split landed in Task 7.)
- [ ] **Step 6: №28 jscpd pin de-dup** — `test_probe_clusters.py`:

```python
def test_jscpd_version_pin_is_semver_shaped() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", jscpd_version(_ROOT / "tooling/dry/check.sh"))
```

  `test_check_sh.py`: replace `assert 'JSCPD_VERSION="5.0.12"' in text` with
  `assert re.search(r'^JSCPD_VERSION="\d+\.\d+\.\d+"', text, re.MULTILINE)` — the VALUE
  lives ONLY in check.sh.
- [ ] **Step 7: run all new tests RED-first where they pin a change, GREEN where they
  pin existing behaviour** (№25/26/27 are green pins of shipped behaviour — expected
  GREEN on first run; №28's semver test green; the REMOVED hardcoded assert is the
  change). `pytest tests/tooling/ -n auto`.
- [ ] **Step 8: lint + commit** — `test(dry-fix): source/shrink/check-branch pins (№25–28)`.

**DoD:** `sources/registry.py`, `sources/live_code.py`, `_shrink` each have their first
direct tests; the jscpd version literal appears in exactly ONE tracked file (check.sh).
**Risk/rollback:** tests only.

---

### Task 17: Language policy — translations + Cyrillic gate + dry-skill field labels (№19)

**Files:**
- Modify: `tooling/dry/README.md` (policy line + 5 RU lines),
  `tooling/dry/ast-grep/rules/ban-dynamic-internal-import.yml`,
  `tooling/dry/ast-grep/rules/use-card-ops-edit-card-caption.yml`,
  `tooling/dry/ast-grep/RULE_TEMPLATE.md`, `tooling/dry/probe/glossary.py` (docstring),
  `.claude/skills/dry/SKILL.md` (5 «НЕ для» sites — autonomous edit, standing
  exception; same-commit rule)
- Test: `tests/tooling/dry/test_language_policy.py` (new)

**Interfaces:** none — text only. The RU query-alias COLUMN in the dry skill STAYS (it
is probe data, lives outside the gate's glob).

- [ ] **Step 1: failing gate test** (RED today — live grep found 13 Cyrillic lines):

```python
"""LANGUAGE POLICY gate: tooling/dry is English-only (№19, design §4.19)."""

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_CYRILLIC = re.compile(r"[а-яА-ЯёЁ]")
_SUFFIXES = {".py", ".yml", ".sh", ".md", ".json"}
# Future LEGAL Cyrillic sites go here — additions are diff-visible (grill §5.5).
_ALLOWED: frozenset[str] = frozenset()


def test_no_cyrillic_inside_the_dry_mechanism() -> None:
    offenders: list[str] = []
    for path in sorted((_ROOT / "tooling/dry").rglob("*")):
        if path.suffix not in _SUFFIXES or "__pycache__" in path.parts:
            continue
        rel = path.relative_to(_ROOT).as_posix()
        if rel in _ALLOWED:
            continue
        if _CYRILLIC.search(path.read_text(encoding="utf-8")):
            offenders.append(rel)
    assert not offenders, f"Cyrillic inside the mechanism: {offenders}"
```

- [ ] **Step 2: RED** — offenders = README.md, both rule YAMLs, RULE_TEMPLATE.md,
  glossary.py (live-grep verified list).
- [ ] **Step 3: translate — exact texts**:
  - README line 3: `…keeps the codebase on the "less code, better code" track:`
  - README under the H1, NEW normative line: `LANGUAGE POLICY: everything in this
    mechanism — code, comments, rule messages, docs — is English-only; the sole legal
    Cyrillic is the glossary's RU query-alias data (the table column in the dry
    SKILL.md).`
  - README lines 11 + 105: `«старое → новое»` → `"old → new"`.
  - README line 16: `recorded «НЕ для» verdicts` → `recorded "NOT for" verdicts`.
  - README line 181 row format: ``| <candidate — plain words> | added YYYY-MM-DD ·
    source: … | <files> |`` (nothing parses it; no backlog rows exist yet).
  - `ban-dynamic-internal-import.yml` — `message: Dynamic import outside
    libs/core/discovery.py is forbidden — the grimp registry cannot see it`; `note:`
    `Auto-discovery lives ONLY in libs/core/discovery.py (handlers.md §6).\nA dynamic
    import anywhere else is a blind spot of the consumer registry.`
  - `use-card-ops-edit-card-caption.yml` — `message: Caption edit bypassing card_ops —
    use card_ops.edit_card_caption / edit_card_caption_raw`; `note:` `The new home:
    apps/lab/features/board/card_ops.py::edit_card_caption(_raw)\n(it suppresses
    _EDIT_ERRORS itself and logs lab_board_edit_failed).`
  - `RULE_TEMPLATE.md` line 3: `One YAML rule = one "old → new" migration decision.`
  - `glossary.py` docstring: `…a RU query ("mapping" queried as its Russian alias)
    finds EN-named symbols.` — the «маппинг» literal leaves the docstring.
  - `.claude/skills/dry/SKILL.md`: the 4 card field labels
    `**НЕ для / do not merge with:**` → `**NOT for / do not merge with:**` and the §2
    mention `record the verdict in the card's «НЕ для» field` → `…card's "NOT for"
    field` (5 sites; `cards.py` does not parse the field — zero code impact;
    autonomous-edit exception, rides THIS commit per the same-commit rule).
- [ ] **Step 4: GREEN** — gate test + `uv run ast-grep test -c
  tooling/dry/ast-grep/sgconfig.yml --skip-snapshot-tests` (rule-tests check matches,
  not messages — must stay green) + full `tooling/dry/check.sh`.
- [ ] **Step 5: lint + commit** —
  `docs(dry-fix): English-only policy line + translations + Cyrillic gate (№19)`.

**DoD:** the gate test green with an EMPTY allowlist; ast-grep harness green; dry skill
cards updated in the same commit. **Risk/rollback:** revert (messages are advisory
text).

---

### Task 18 [cuttable]: README drift + citation anchors + CLI docstrings (№22–24)

**Files:**
- Modify: `tooling/dry/README.md`; ~30 comment sites across `tooling/dry/**/*.py`; the
  6 dry-3 CLI `main()`s (clarify #10)

- [ ] **Step 1: №22 README edits** — header line 9 part attribution: `(dry-1 shipped
  1–4+6, dry-2 shipped 5 (extended by dry-3), dry-3 shipped 7–12)`; SIZE bullet (part
  4) gains `; check.sh runs --shrink then --check (growth reds the gate)`; "Generated
  artifacts" line becomes the full staged list: `docs/system/dry-registry.md`,
  `docs/system/dry-symbols/*.md`, `docs/system/FEATURES.md`,
  `tooling/dry/baseline.json`, `tooling/dry/size-baseline.json`,
  `tooling/dry/symbols/baseline.json`, `tooling/dry/probe/kpi.json (ride-along — the
  probe bumps it, the gate only stages it)`; add the scope line: `tooling/ itself is
  OUT of the index/ratchet scope (scan roots are apps/ libs/) — its docstring
  discipline is convention (№24), not a gate.`
- [ ] **Step 2: №23 citation sweep** — enumerate:
  `grep -rnE "\(C[0-9]+\)|§4\.[0-9]+|grill #|review m[0-9]+|plan C[0-9]+" tooling/dry
  --include='*.py' --include='*.sh'`; for EVERY hit keep the constraint prose, replace
  the bare label with a durable anchor (README part №, rule file, or
  `tests/tooling/dry/<file>` path) or drop it when the prose is self-sufficient; the
  two unnamed `§4.10` cites (in `check_new_symbols.py` docstring + `check.sh` header)
  get their document NAMED or the content inlined. Rule of thumb: a comment must
  survive the Post-work deletion of every design doc it cites.
- [ ] **Step 3: №24 docstrings** — one-liners on the six `main()`s, e.g.
  `"""CLI: regen the per-package symbol shards, or --check them (design row 1)."""` →
  build_symbols; `"""CLI: W4 ratchet — snapshot / shrink / check / prune."""` →
  check_new_symbols; `"""CLI: the 4-source design-time reuse probe."""` → reuse_probe;
  `"""CLI: print or record the probe KPI counters."""` → kpi; `"""CLI: card freshness
  report (report-only)."""` → cards_freshness; `"""CLI: regen or --check
  docs/system/FEATURES.md."""` → build_feature_index.
- [ ] **Step 4: verify** — `pytest tests/tooling/ -n auto` (comment/doc edits must not
  move hatch/violation line numbers in ways tests pin — they don't: fixtures are
  tmp_path trees) + citation grep returns ONLY durable anchors.
- [ ] **Step 5: lint + commit** — `docs(dry-fix): README truth + durable citation anchors + CLI docstrings (№22–24)`.

**DoD:** README lists 7 staged artifacts; zero ephemeral-doc citations left; six
`main()`s documented. **Risk/rollback:** docs-only.

---

### Task 19: dev-plan ledger line EN (skill-creator) + `testing.md` §1 canonical command (№20, №29)

**Files:**
- Modify: `.claude/skills/dev-plan/SKILL.md` (line 77 region — via skill-creator edit
  mode; owner-authorized at design approval), `.claude/rules/testing.md` §1
  (owner-authorized Q3 — applied-sync)
- Test: `tests/tooling/dry/test_gate_wiring_drift.py` (verify still green — it greps
  `Catalog check (MANDATORY)` and REUSE-CATALOG counts, both untouched)

- [ ] **Step 1: №20 via skill-creator** — invoke `skill-creator` (existing-skill edit
  mode) on `dev-plan`; the ONE change: the ledger-line template
  `«каталог проверен: ближайшие X, Y; почему не переиспользованы» (or «reused: X»)` →
  `"catalog checked: nearest X, Y; why not reused" (or "reused: X")`. Validation per
  the owner procedure (structure intact; description untouched; trigger unaffected).
  `/harden-skill dev-plan` rides №31 at phase end — do NOT run it here.
- [ ] **Step 2: №29 testing.md** — §1 run line becomes:
  `pytest tests/apps/call_bot/ tests/libs/ tests/apps/potential/ tests/tooling/`
  (measured cost: 108 tests ≈ 8.4 s standalone, less inside `-n auto`). Only the
  command string changes; the SINGLE-SOURCE note stays. Grep first:
  `grep -rn "tests/apps/potential/'" .claude docs --include='*.md'` — at Plan time the
  command string lives ONLY in `testing.md` + a historical retro report (not updated —
  history).
- [ ] **Step 3: verify** — `pytest tests/tooling/dry/test_gate_wiring_drift.py -v` all
  green; run the NEW canonical command once end-to-end (expected: full suite green,
  ~6200 tests + tooling).
- [ ] **Step 4: commit** —
  `skills(dry-fix): dev-plan ledger line EN (№20, owner-authorized) + testing.md §1 gains tests/tooling (№29, applied-sync)`.
  The hand-off's «⚠️ Owner — proposals» block MUST list:
  `applied-sync: testing.md §1 canonical command += tests/tooling/ (Q3, design v2 header)`
  and note the №20 skill edit as owner-authorized-at-design (for after-the-fact review).

**DoD:** both edits applied and cited in the hand-off; drift-locks green; new canonical
command runs green. **Risk/rollback:** revert the two files.

---

## Post-work obligations (NOT Execute tasks — recorded for the phase tail)

- №31: `/harden-skill` × 6 — `dry`, `dev-design`, `dev-plan`, `dev-execute`,
  `dev-post-work`, `dev-system-spec` (owner-authorized at dry-3; run ONCE at phase end,
  after all skill-touching work).
- №32: orphan sweep at Post-work — delete `2026-07-09-dry-3-design.md`,
  `2026-07-11-dry-3-design.md` (+ `2026-07-10-dry-3-research-session1.md`,
  `2026-07-11-dry-3-adversarial-review.md` if no backlog row references them), this
  phase's seed + design-v2 + this plan + the hand-off.
- Gate + suite evidence for the hand-off: `tooling/dry/check.sh` GREEN transcript; the
  merge commit sha + exact id count; per-shard growth numbers (Task 1 Step 6).
- kpi cross-check (`kpi record hit|miss`) per dev-post-work step 3.

## Spec-coverage map (design §3 row → task)

| № | Task | № | Task |
|---|---|---|---|
| 1 | T1 | 17 | T12 |
| 2 | T2 | 18 | T7 (plumbing; cache stays rejected) |
| 3 | T1 | 19 | T17 |
| 4 | T1 | 20 | T19 |
| 5 | T9 | 21 | T7 |
| 6 | T10 | 22 | T18 |
| 7 | T11 | 23 | T18 |
| 8 | T11 | 24 | T18 |
| 9 | T6 | 25 | T16 |
| 10 | T8 | 26 | T16 |
| 11 | T13 | 27 | T7 (splits/schema) + T16 (engine/probe pins) |
| 12 | T14 | 28 | T16 |
| 13 | T10 | 29 | T19 |
| 14 | T7+T9+T10+T11 (per §4.14 sub-items) | 30 | T15 |
| 15 | no task — RECORDED rejections (design §4.15) | 31 | Post-work |
| 16 | T3+T4+T5 (+T6 consumes git.py) | 32 | Post-work |

No orphan rows; no orphan tasks (every task cites its № set).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §3 row maps to a task or a recorded
  rejection/Post-work note (coverage map); terminology matches the design (`Defect`,
  `CardScope`, `SourceStatus`, `run_git`, `has_scan_roots`) and the existing code
  (probed reads of all touched files this session).
- [x] COMPLETENESS: PASS — coverage map has no orphans; every new failure path has a
  printed line + a test (T5–T11); clarify log closes 11 ambiguities with NOTHING open;
  design §4.15 rejections carried, not re-litigated.
- [x] GRANULARITY: PASS — 19 tasks, each independently testable and
  reviewer-rejectable; the only coupled pair (T1↔T2) is coupled BY DESIGN (§2.2 merge
  purity) and documented in clarify #1.
- [x] DEPENDENCY: PASS — topological order stated in the Task graph; pins (i)–(iv)
  honored (T1 bundles №1+3+4; T2 after T1; T3/T4 before T6; T8 updates the order test
  in-task); `[P]` marks verified (T13/T14/T15 touch disjoint files).
- [x] TESTABILITY: PASS — every task names exact test files, run command, expected
  RED/GREEN output; suite-green invariant stated with its single documented exception.
- [x] FRESH-EXECUTOR: PASS — exact file:line repoint lists (live grep pasted into T3/
  T6/T10), verbatim translation strings (T17), exact fixture bodies and env pins.
- [x] SAFETY: PASS — every task carries risk/rollback; the ONE irreversible-ish action
  (baseline merge) is owner-pre-authorized with the revert path stated (T2).
- [x] RELOCATIONS: PASS — no file is moved or renamed this phase (common/ is NEW;
  every edit is in place); the only symbol relocation (`comparable_lines` →
  `common/generated.py`) had its consumers grepped (build_symbols internal +
  `test_build_symbols.py` import — repoint task line in T3); `_Pair→Pair` blast radius
  grepped: 4 files (clarify #3).
- [x] OBSERVABILITY: PASS — tooling is print-contract (README 6–7, structlog-exempt);
  every new failure/degradation path PRINTS its reason (SOURCES line, radar
  unavailable, delta unknown, liveness unavailable, dead hatch, 0-rows RED,
  0-cards WARNING) and each print is test-asserted.
- [x] ERROR-SURFACING: PASS — no prod-reachable paths (dev tooling; no bot user waits);
  the error-topic mandate does not apply outside the bot process (tooling exemption
  recorded in Norms); gate failures surface as nonzero exit in check.sh + suite reds.
- [x] GROUND-TRUTH: PASS — External-API ledger filled for griffe (constructor N/A —
  library walk; call + decorator surface + raise class probed on the INSTALLED 2.1.0),
  ruff CLI (live run, exact footer format + count 1668), tokenize.open (probed),
  locale behaviour (probed BOTH ways — coercion masks; pinned env reproduces), git CLI
  (no SDK; nonzero-rc contract); nothing deferred to Execute.
- [x] CROSS-REFS: PASS — after final numbering, grepped this doc for `Task N` /
  `T\d` / `№\d+` / clarify `#\d`: task references match the 19-task list; coverage map
  rechecked against §3 row numbers 1–32; clarify refs #1–#11 all exist.
- [x] RED-FIXTURES: PASS — proven red against LIVE code at Plan time:
  dataclass-method invisibility (probe: `render_prompt visible: False`), Cyrillic gate
  (13 RU lines grep), C-locale read (UnicodeDecodeError under the pinned env — and the
  false-green trap without `PYTHONCOERCECLOCALE=0` documented), glossary glob
  inertness (`find("build_*") == 0` vs `find("build") == 99`), dead-hatch pass-through
  / radar crash / 0-spec rewrite / plausible git defaults (red by code reading of the
  shipped implementations — behaviour cited file:line in the seed, re-verified in this
  session's reads); ImportError cases (common/, Defect, canonical_stems, SourceStatus)
  trivially red; №25/26/27 pins EXPLICITLY labeled green-pin tests (Task 16 Step 7) —
  no false TDD lesson.
- [x] PATH-PIN: PASS — every cited existing path read or ls'd this session; created
  paths marked: `tooling/dry/common/{__init__,paths,git,ratchet,generated}.py` (T3/T4/
  T6), `tests/tooling/dry/test_common.py` (T3), `tests/tooling/dry/
  test_language_policy.py` (T17).
- [x] BLAST-GREP: PASS — no DI/container change (tooling has no Dishka);
  the analogous blast greps done and pasted: 10 `parents[N]` sites, 7 git-subprocess
  sites, 4 `_Pair` files, 23 encoding-less reads, 5 «НЕ для» sites, canonical-command
  citations (testing.md + historical retro only).
- [x] REUSE-CATALOG: PASS — ledger present ("Reuse-catalog ledger" section): nearest
  components named, extension-in-place verdict carried from the design, probe reports
  cited (design §New components — no new concepts introduced at Plan, no re-run
  needed).
