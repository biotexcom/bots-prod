# dry-3-fix — seed (owner-approved scope, Design NOT yet run)

**Status:** SEED. Born at dry-3 Post-work (2026-07-12) from the 6-reviewer fan-out over
the Execute diff. The owner approved the split the same day: fire patches shipped inside
dry-3 Post-work (`83ac52cf`); everything below is THIS phase. The Design session turns
this seed into the buildable spec (fresh session, invoke `dev-design`).

**Reuse verdict:** extend `tooling/dry/symbols/engine.py::collect_symbols` +
`tooling.dry.symbols.check_new_symbols` + `tooling/dry/probe/` (ladder: repair/extend the
shipped dry-3 mechanism in place — no new subsystem).

## 1. CORE defect — the catalog is blind to @dataclass methods (CONFIRMED, measured)

`engine.py::_class_kind` labels any `@dataclass` class `VALUE_TYPE`; `_collect_class`
walks members ONLY for `SERVICE_CLASS`. `templates.md` §2 MANDATES
`@dataclass(frozen=True, slots=True)` on every template class → the project's own rule
guarantees the blindness. Measured on the live tree (2026-07-12): **333 methods indexed,
541 public methods on 63 dataclass classes invisible** — 62% of the public method
surface, concentrated exactly on the reuse-heavy `render_*`/`build_*` template shapes the
naming glossary canonicalizes. Consequences: the design-time probe (MANDATORY at Design,
hook-gated) answers "does this exist?" wrongly; the W4 ratchet never demands docstrings
for those methods; the shards misstate the public surface.

**Fix options discussed with the owner (2026-07-12, chat; RECOMMENDED, not locked):**
- Engine: **(1) walk public methods of EVERY non-excluded class** (classification stays
  honest, a field-only dataclass contributes nothing) — recommended; (2) drop the
  `"dataclass" in cls.labels` disjunct (mislabels real value types); (3) a third
  "template class" kind via heuristic (overkill).
  Design-stage check for (1): does it drag in noise (e.g. pydantic `@field_validator`
  classmethods)? If yes → exclude by decorator, one line.
- Baseline: **(1) additive merge** — current 582 ids + the newly visible ~541, ONE
  owner-signed commit (the in-tool rebaseline flow: shrink-only after that) —
  recommended; (2) mass-write 541 docstrings (rejected as one-shot: auto-docstrings
  need review or they pollute the catalog); (3) hybrid — merge now + a creeping
  "template docstrings" slice per phase, `remain` counter shows progress.

**Re-measure before sizing the merge — the exact script (run from repo root):**
```bash
uv run python - <<'EOF'
import ast, pathlib
from tooling.dry.symbols.engine import collect_symbols, SymbolKind
indexed = sum(
    1 for s in collect_symbols(pathlib.Path(".")) if s.kind is SymbolKind.METHOD
)
classes = dropped = 0
for p in [*pathlib.Path("apps").rglob("*.py"), *pathlib.Path("libs").rglob("*.py")]:
    if "__pycache__" in p.parts or p.name.startswith("_"):
        continue
    try:
        tree = ast.parse(p.read_text())
    except SyntaxError:
        continue
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        decs = {ast.unparse(d).split("(")[0] for d in node.decorator_list}
        if not any("dataclass" in d for d in decs):
            continue
        methods = [
            n for n in node.body
            if isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef)
            and not n.name.startswith("_")
        ]
        if methods:
            classes += 1
            dropped += len(methods)
print(f"methods indexed: {indexed}")
print(f"dataclass classes with public methods: {classes}; methods INVISIBLE: {dropped}")
EOF
```
2026-07-12 output (re-verified verbatim at seed-review): `methods indexed: 333` ·
`dataclass classes with public methods: 63; methods INVISIBLE: 541`.

**Suggested priority (Design may re-cut, but do NOT silently drop the tail):**
§1 core + the "Gate blindness" block are the phase's reason to exist; probe quality +
type design + internal DRY are strongly wanted; docs/test blocks can trail as late
tasks — but every finding gets an explicit fix-or-reject line in the design.

## 2. Deferred review findings

All verified against code at dry-3 Post-work. The Design session fixes or CONSCIOUSLY
rejects each — every rejection gets a recorded reason; silent drops are a defect.

### Gate blindness / silent failure (silent-failure-hunter + code-reviewer)
- check.sh 7a is a tautology: regen OVERWRITES shards, then `--check` compares against
  what was just written. No drift-lock anywhere on the COMMITTED shards. Fix: suite test
  `check_shards(_ROOT, docs/system/dry-symbols) == 0` (check-before-regen would red on
  every legit change — wrong shape).
- Every probe source degrades to `[]` silently (glossary moved → no RU expansion;
  dry-registry.md missing → liveness ranking silently alphabetical; FEATURES.md moved →
  source blind). Fix: per-source floors + a printed `SOURCES: symbols ok · registry
  MISSING …` status line; sentinel-term canary (a known-present symbol must hit).
- `clusters.run_radar` swallows jscpd rc/stderr (`check=False, capture_output=True`) and
  raises bare `FileNotFoundError` when npx/registry is unavailable — contradicting the
  probe's own "Exit 0 ALWAYS" contract. Fix: narrow except → "radar unavailable" line.
- Feature index: 0 spec rows → rewrites FEATURES.md to `features: 0`, exit 0, staged.
  Needs the same non-empty floor.
- cards_freshness: 0 parsed cards → "all clean"; a typo'd/renamed `Card scope:` path
  makes a card PERMANENTLY fresh (`git log <sha>..HEAD -- bogus/path` exits 0 empty).
  Fix: scope paths must exist on disk → else stale/red. (Type-reviewer's "no stamped
  cards yet" was WRONG — 4 cards are stamped at `be9f6869`; migration needed.)
- 5 git shell-outs ignore returncode + discard stderr and degrade to plausible defaults
  (`build_symbols.py::print_delta` → git failure reports EVERY row as new;
  `reuse_probe.py::_last_modified_unix` → 0 → liveness ranking silently alphabetical;
  `kpi.py::_head_commit_date` also omits `-C repo_root` — CWD-dependent).
- `prune` rewrites apps/libs source during the gate but check.sh stages only generated
  docs — pruned edits land unstaged and untested in that pass.
- File reads use locale encoding — `LANG=C` (cron) crashes on Cyrillic sources; use
  `encoding="utf-8"` / `tokenize.open()`.
- engine: annotation-only constant renders `FOO = None` in shards
  (`value=str(member.value)` without a None guard) — small real bug.

### Probe quality (code-reviewer)
- Glossary CANONICAL column is inert: terms like `build_*` are globs fed to substring
  matchers → 0 hits (only synonyms carry signal). Fix: strip `*`/`<...>` on expansion +
  a drift-lock that ≥1 real-table expansion produces a non-zero symbols hit.
- `_in_area` returns True for everything when `--area` omitted → whole-repo families
  printed under "in your area". `if size >= 2` in render is dead code.

### Type design (type-analyzer; apply judgement, not wholesale)
- `Card`: `scope_paths`/`verified_sha` "both or neither" invariant → `CardScope | None`.
- `_undocumented_mandate` → return `tuple[Symbol, ...]` (kills `row[3]` indexing);
  violations as `Violation(symbol, defect: Defect(StrEnum))` — tests stop grepping prose.
- `_SOURCES` → `Mapping[ProbeSource, SourceFn]` + drift-lock `set(_SOURCES) ==
  set(ProbeSource)`; derive the print-halves from the enum (delete `_SYMBOL_HALF`).
- baseline JSON → one `_BaselineData` TypedDict parse (meta currently re-read unchecked;
  `"hatches_previous"` literal in 3 places); kpi.json declares `schema` but never checks.
- Minor: `Family.in_area` is query-state in a domain record; `_Pair` underscore-private
  yet a public param type; `SpecRow.last_modified` uses `"—"` where `None` belongs;
  `line: int` uses 0-sentinel.
- Test-infra option (touches production `libs/llm/mcp/registry.py` — needs its own
  care): replace `clear_registry()` with a save/restore `empty_registry()`
  contextmanager — makes the poisoning class unrepresentable; would retire the conftest
  guard + `_TOOL_MODULES` list.

### DRY of the dry tooling itself (code-simplifier)
- One `tooling/dry/common/`: `paths.py` (7× hand-counted `parents[N]` repo-root + 4×
  apps/libs walk + path↔module), `git.py` (7 subprocess sites, one byte-identical pair),
  `ratchet.py` (3× baseline load/write/refuse-snapshot/mode-args shell — NOT an ABC over
  the three measure bodies), `generated.py` (header + `comparable_lines` → registry and
  FEATURES gain the `--check` tooth symbols already has).
- DELETE `probe/sources/features.py::_index_candidates` (provably contributes only
  false-positives from the `⚠️ no description` placeholder); `_spec_candidates` should
  call `build_feature_index.collect_specs` instead of re-parsing (~-85 lines).
- `functools.cache` on `collect_symbols` (~8 calls/gate ≈ 5 s) — CAREFUL: prune mutates
  files; cache is safe per-CLI-process but multi-call tests on a mutated tree would go
  stale. Decide at Design.

### Docs / language policy (comment-analyzer)
- LANGUAGE POLICY (dry = English-only) has no durable home + live RU remnants inside the
  mechanism: both ast-grep rule messages, RULE_TEMPLATE.md, README lines, `dry` SKILL.md
  «НЕ для» labels. Fix: README one-liner + cheap grep gate.
- `dev-plan` SKILL self-contradiction (this phase's own edit): header says English-only,
  §Catalog-check mandates a RUSSIAN ledger line («каталог проверен: …»). One must give.
- Ratchet docstring overclaims: "one-line EN docstring" — the tool checks only that a
  first line EXISTS (language/length are review conventions). Also the `_STUB_REASONS`
  branch is unreachable (every stub word < 20 chars → length test fires first).
- README drift: "dry-2 shipped 5" vs item 5's "(dry-2/dry-3)"; SIZE step description
  omits `--check`; "Generated artifacts" lists 3, check.sh stages 7 (and kpi.json is
  ride-along, not regenerated). tooling/'s own out-of-scope-ness is stated nowhere.
- Citation rot policy: ~30 comments cite (C1..C16)/(§4.x)/(grill #N)/(review mNN) — docs
  that die at Post-work; two DIFFERENT §4.10s are cited without naming the doc. Keep the
  constraint text, drop/replace bare labels with durable anchors.
- 6 new CLI `main()`s have no docstring while the phase's thesis is "every new public
  symbol carries one" (tooling/ self-exemption — state it, or fix it).

### Test gaps (pr-test-analyzer)
- No tests at all: `probe/sources/registry.py` (find + consumers_by_module — real-file
  drift-lock like the glossary's), `live_code.py` (cap + dedupe), `_shrink` (had ZERO
  tests — the fire patch added blind-scan floors; add heal-shrink + never-grow cases).
- `build_symbols --check`: extra-shard and vanished-package branches untested.
- Pin the empty-docstring (`"""   """` = missing) behaviour; `load_baseline` schema
  mismatch; split the count-only bare-hatch/stub assertion; strengthen the probe's
  "nothing found" negative (matches per-half print today).
- The canonical test command (`testing.md` §1) EXCLUDES `tests/tooling/` → the ratchet's
  suite tooth never fires in the day-to-day loop, only at Post-work. Decide placement.
- jscpd version pin duplicated: `test_probe_clusters.py` hardcodes "5.0.12" next to
  check.sh's "ONE pinned version" claim.

## 3. Also in this phase
- **/harden-skill × 6** (`dry`, `dev-design`, `dev-plan`, `dev-execute`, `dev-post-work`,
  `dev-system-spec`) — owner-authorized at dry-3; DEFERRED here (2026-07-12) because this
  phase re-touches several of them; run once at THIS phase's end.
- dry-3 designs stay authoritative: `2026-07-11-dry-3-design.md` (buildable spec) +
  `2026-07-09-dry-3-design.md` (seed §OWNER DECISIONS, binding). Delete BOTH at THIS
  phase's Post-work if no other row references them.

## Prior art — web research 2026-07-12 (4 agents, all claims URL-verified)

Ran at seed-hardening after the owner asked "how do others do this?". Two findings
CHANGE the seed's §2 recommendations; the rest confirm or sharpen them.

**A. Suppression/baseline consensus — our prune/shrink design is against ALL prior art
(CHANGES §2).** PHPStan, ESLint bulk suppressions (v9.24+), mypy-baseline, basedmypy,
Betterer: (1) NONE auto-rewrites SOURCE files — suppressions live in a separate
committed file, and obsolete entries make the gate FAIL LOUDLY for a human to remove
via an explicit command (PHPStan `reportUnmatchedIgnoredErrors: true` default; ESLint
"unused suppressions" error + explicit local `--prune-suppressions`; mypy-baseline
`filter` fails on fixed-but-baselined by default). (2) Baseline updates are explicit
reviewed commits, NEVER a write inside the gate — the gate has NO write path to the
baseline at all; that structure is their answer to our "blind scan heals the baseline"
class (none documents an explicit 0-findings guard — the write path simply doesn't
exist). Design implication: consider splitting our verbs — gate runs `--check` ONLY
(reds on new debt AND on unmatched/healed baseline ids, like PHPStan); `--shrink` and
`--prune` become explicit local commands whose output lands in a reviewed commit;
`--prune` reports (or moves hatch bookkeeping out of source) instead of rewriting
apps/libs files. The 83ac52cf floors stay as defence-in-depth either way.
URLs: phpstan.org/user-guide/baseline · eslint.org/docs/latest/use/suppressions ·
github.com/orsinium-labs/mypy-baseline ·
phenomnomnominal.github.io/betterer/docs/results-file

**B. Committed-snapshot consensus — the 7a-tautology fix is the two-verb split
(CHANGES §2).** api-extractor (`--local` updates the committed api.md; CI production
build FAILS on mismatch without writing), cargo-public-api (`UPDATE_SNAPSHOTS=yes` vs
plain `cargo test`), Kotlin binary-compatibility-validator (`apiDump` vs `apiCheck`;
check also FAILS on a missing snapshot). No tool's check mode writes the committed
file. Design implication, ADAPTED to our flow (check.sh is deliberately BOTH the local
update and the gate): keep the gate as the "update" verb (regen + stage), and put the
"verify" verb where it never regenerates — a SUITE drift-lock asserting the COMMITTED
shards match the code (`check_shards(_ROOT, docs/system/dry-symbols) == 0`), exactly
§2's first bullet. Running check-before-regen inside the same gate would red on every
legit change (§2's note stands) — the two-verb consensus is satisfied by suite=verify,
gate=update. api-extractor also gates API-report diffs via CODEOWNERS review — matches
our "owner-signed rebaseline" idea. URLs: api-extractor.com/pages/overview/demo_api_report
· github.com/Kotlin/binary-compatibility-validator ·
github.com/cargo-public-api/cargo-public-api

**C. Independent canary is cheap and real (CONFIRMS + sharpens the blind-scan
defence).** Ruff's D100–D107 (missing-docstring, pydocstyle) are STABLE rules;
`ruff check --select D101,D102,D103,D106 --statistics` gives per-rule counts natively.
Ruff has NO baseline mechanism (issue #1149 open) — so it can't replace the ratchet,
but it is a perfect ORDER-OF-MAGNITUDE cross-check from an independent parser (Rust
AST, walks files on disk — catches exactly a blind griffe package-walk): assert
"ruff D1-count > 0 while baseline non-empty" and "griffe undocumented count within a
band of ruff's". Semantics differ (underscore heuristic, D105/D107 separate, overloads
flagged unless `lint.pydocstyle.ignore-decorators`) — band, not exact match. Prior art
for the floor pattern itself: pytest exit code 5 "no tests collected" as a DISTINCT
failure. URLs: docs.astral.sh/ruff/rules · github.com/astral-sh/ruff/issues/1149 ·
docs.pytest.org/en/stable/reference/exit-codes.html

**D. griffe facts (CONFIRMS §1; kills a residual doubt).** The dataclass blindness is
PURELY our filter: griffe's visitor walks every class body regardless of decorators;
labels ("dataclass" from a decorator→label map) never gate member walking; the
built-in dataclasses extension only ADDS a synthesized `__init__`. Decorator-lineno is
DELIBERATE griffe behaviour (visitor source: `lineno = node.decorator_list[0].lineno`)
— our header-span fix is the right shape, not a workaround for a bug. Known quirk:
a class INHERITING from a dataclass does NOT get the label (griffe#239) — one more
argument for engine option (1) (walk all classes) over label tests. Pydantic noise
check for option (1): WITHOUT griffe-pydantic, BaseModel subclasses stay clean except
validator classmethods — exclude by decorator canonical path
(`pydantic.field_validator` / `pydantic.model_validator`), mirroring griffe's own
decorator→label mechanism. Adopt-note: `griffe dump` (stable JSON, published schema)
could one day replace hand-rolled extraction for the shards; `griffe check` diffs two
code versions (breakage only, no additions) — complements, does not replace, the
committed-shard freshness gate. URLs:
mkdocstrings.github.io/griffe/guide/users/navigating ·
mkdocstrings.github.io/griffe/extensions/built-in/dataclasses ·
mkdocstrings.github.io/griffe/guide/users/serializing ·
mkdocstrings.github.io/griffe-pydantic · github.com/mkdocstrings/griffe/issues/239

## New components/concepts
- Engine member-walk for all non-excluded classes (extends `collect_symbols`) — no new
  module.
- W4 baseline additive merge (one owner-signed rebaseline commit).
- `tooling/dry/common/` (paths/git/ratchet-shell/generated-header) — the only genuinely
  NEW module; everything else repairs shipped dry-3 files in place.

Probe report (run 2026-07-12, terms "symbols engine class method walk baseline merge
ratchet floor"): 127 raw symbol matches (top: `ClaudeProcessManager.*` — unrelated
surface; nothing resembling a second symbol-walk or ratchet shell), FEATURES hits are
engine-doc rows, 34 clone families repo-wide with 3 nearest to this area (webapp
schemas, redis_call_state, archive/return flows) — none overlap the planned extraction.
No catalog neighbour duplicates the planned components; the `common/` extraction TARGETS
existing in-tooling duplication listed above.

## Self-verify (seed genre — paths and claims, not a TDD plan)
- [x] Every file:symbol named above exists at the cited location (verified while
  reproducing each finding at dry-3 Post-work, 2026-07-12).
- [x] The 541/333 measurement is reproducible — the exact script is INLINE in §1
  (was only in the session log; fixed at seed-hardening 2026-07-12).
- [x] Fire patches are NOT re-listed as work (shipped in `83ac52cf`).
- [x] Probe report pasted above is from a real run, not memory.
- [x] Prior-art section: every claim carries an agent-verified URL (4 read-only web
  research agents, 2026-07-12); items the agents could not verify were dropped or are
  marked UNVERIFIED in their reports (session transcript), not asserted here.
