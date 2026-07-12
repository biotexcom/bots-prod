# dry-3-fix — design (buildable spec)

**Status:** Design output 2026-07-12. Supersedes the SEED's §1–§2 *options*
(`2026-07-12-dry-3-fix-design.md` — which remains the authoritative FINDINGS inventory;
every §3 row below traces to a seed finding or an owner fork). The dry-3 pair stays
binding: `2026-07-11-dry-3-design.md` (mechanism spec) + `2026-07-09-dry-3-design.md`
(§OWNER DECISIONS). Fire patches `83ac52cf` are shipped and NOT redone; §2.4 lists the one
conscious supersession.
**Owner forks closed in chat 2026-07-12 (this session):** Q1 engine scope = variant A ·
Q2 prune out of the gate = variant A · Q3 `tests/tooling/` into the canonical test command
= variant A (rules edit AUTHORIZED, ships as applied-sync) · Q4 `tooling/dry/common/`
layout = approved (`paths.py · git.py · ratchet.py · generated.py`, composition, no ABC).
**OWNER APPROVED 2026-07-12 (design-approval chat, delegated finalization «ты сам можешь
решить» + explicit skill instruction):** design accepted; **skill edits (№19/№20)
AUTHORIZED** with the owner's operative procedure — apply the edit per this design, then
skill-creator validation, then `/harden-skill` on the touched skills at phase end (№31);
**baseline merge (№2) AUTHORIZED** under the same delegation — Execute performs the
delete + `--snapshot` merge commit WITHOUT re-asking (this line is the signature).
**NEXT: Plan.**

**Reuse verdict:** extend the shipped dry-3 mechanism in place — `tooling.dry.symbols.engine`
(`collect_symbols` member walk), `tooling.dry.symbols.check_new_symbols` (ratchet verbs),
`tooling/dry/probe/` sources, `tooling.dry.registry.cards` — and extract the measured
in-tooling duplication into a new `tooling/dry/common/` package (ladder: rule of three
INSIDE the mechanism — 10 `parents[N]` sites, 7 git-subprocess sites, 3 baseline shells,
3 generated-header emitters). No new subsystem; no `libs/` involvement (tooling is
registry-excluded dev machinery and must stay self-contained — the probe's `REPO_ROOT`
hit in `libs/core/config.py` is product config, deliberately not imported).

## 1. Problem

dry-3's Post-work review (6 agents, all criticals reproduced) left the read side
incomplete after the fire patches:

- **Core defect:** `engine._class_kind` labels `@dataclass` classes `VALUE_TYPE` and
  `_collect_class` walks members only for `SERVICE_CLASS` — while `templates.md` §2
  MANDATES `@dataclass` on template classes. Re-measured this session (seed §1 script
  verbatim): **333 methods indexed; 63 dataclass classes with 541 public methods
  invisible.** Full option-A simulation (new this session): walking all non-excluded
  classes surfaces **+672 methods** (dataclass +535 · Protocol +135 · BaseModel +2),
  of which **642 undocumented**; pydantic-validator noise = exactly **2 methods**
  repo-wide (`FormUpdateRequest.validate_name`, `ContactCreateRequest.validate_name`).
- **~25 verified non-critical findings** (seed §2): gate tautology, silent `[]`
  degradation in every probe source, plausible git defaults, source rewriting inside the
  gate, locale-dependent reads, probe/glossary dead spots, type-design debt, in-tooling
  duplication, docs/language-policy drift, test gaps.

**Decision drivers:** the probe must answer "does this exist?" truthfully (catalog
completeness ∝ usefulness); a gate must have no silent-success path (floors + independent
canary); the gate must not rewrite source files (prior-art consensus); tooling stays
self-contained, deterministic, English-only; no re-gating of the dev cycle.

**Success criteria:** the probe returns template/`render_*`/`build_*` methods; the W4
ratchet demands docstrings for new methods of ALL non-excluded classes; committed shards
are suite-verified against code; every probe source failure is a printed status, never a
silent `[]`; the gate never edits `apps/`/`libs/`; `tests/tooling/` runs in the
day-to-day suite.

**Out of scope:** §7.

## 2. Decision

### 2.1 Engine scope — variant A (owner, Q1)

Walk public methods of **every non-excluded class** (classification labels stay purely
descriptive; a field-only dataclass contributes nothing). Exclusions unchanged
(`StatesGroup`/`CallbackData` bases, `/providers/` files, `_`-names, aliases) plus ONE new
kind-independent rule: **a method carrying a pydantic validator decorator is out of
scope** (canonical-path check, `pydantic.field_validator` / `pydantic.model_validator`,
mirroring griffe's own decorator→label mechanism — prior-art D). Rationale: the rule
"every class" is simple and honest; Protocol methods (+135) are the declared DI ports and
the interface is the least-noise docstring home; griffe#239 (a dataclass-inheriting class
loses the label) stops being a trap because labels no longer gate member walking.
Rejected: (1b) dataclass-only walk — Protocol methods mirror already-indexed service
methods, but the smaller merge (~1093 vs ~1224) does not pay for a second special case
and the griffe#239 fragility.

### 2.2 Baseline — one owner-signed additive merge (owner-recommended, confirmed)

The documented rebaseline flow: delete `tooling/dry/symbols/baseline.json` →
`--snapshot` → ONE owner-signed commit containing ONLY the new baseline + the regenerated
shards. Size re-measured AFTER the engine change lands (expected ≈582 kept + 642 new ≈
1224 ids; snapshot resets `hatches_previous` to the live count). Pinned interaction:
**hatched-but-undocumented symbols enter the merged baseline and their hatches become
legally dead** (baseline supersedes the hatch as the debt record) — measured today:
0 live hatches, so the rule is preventive, not corrective. Rejected (seed options): mass
docstring writing (541+ unreviewable auto-lines pollute the catalog); merge-plus-forced
per-phase quota (bureaucracy; boy-scout + ratchet already create the creep).

### 2.3 Gate verbs — prune leaves the gate (owner, Q2); shrink stays

Prior-art A consensus: no mature tool's gate rewrites source files; obsolete suppressions
fail the gate loudly and a human removes them with an explicit command.
- `--prune` leaves the `check.sh` chain; it stays a CLI mode (blind-scan floor kept), run
  manually when `--check` reports dead hatches.
- `--check` gains a dead-hatch branch: a hatch comment no longer suppressing any
  undocumented in-scope symbol → RED with
  `dead hatch <file>:<line> — run --prune and commit`.
- **Auto-shrink of `baseline.json` STAYS in the gate** — an accepted, documented deviation
  from prior-art A: it is the shipped house pattern (jscpd gate + size ratchet, dry-1/2,
  owner-approved), diff-visible in the phase commit, and guarded by the `83ac52cf` floors.
  Two-verb consensus (prior-art B) is satisfied by **suite = verify** (drift-lock on
  committed shards, §4.4) and **gate = update**.

### 2.4 Conscious supersession of one fire-patch detail

`83ac52cf` fix 3 shipped 7b order `prune → check → shrink` with a test asserting it. The
ESSENCE (check BEFORE shrink, so the hatch delta compares against the LAST gate's stamp)
is preserved: 7b becomes `check → shrink`. Only prune's placement changes (Q2). The order
test is updated in the same task — this is the single authorized regression of a
fire-patch artifact; everything else in `83ac52cf` stands.

### 2.5 In-process symbol collection — explicit plumbing, no `functools.cache`

Rejected `functools.cache` on `collect_symbols`: check.sh steps are separate processes
(the cache would never span them), and inside the suite a cached result over a mutated
fixture tree is a staleness class waiting to fire. Instead: each CLI mode collects ONCE
and passes the tuple down (`violations(root, baseline, *, symbols=...)` style) — same
2–3 s saving per invocation, zero implicit state.

## 3. Changes — overview

Completeness gate: every seed §2 finding appears below as a fix row or a reasoned
rejection (row 15). Owner reviewed this numbered list in chat before §4 was written.

| № | Change | Files |
|---|---|---|
| 1 | Engine walks public methods of ALL non-excluded classes (variant A); pydantic-validator methods excluded by decorator path; fix annotation-only const rendering `FOO = None` | `tooling/dry/symbols/engine.py` |
| 2 | W4 baseline additive merge — delete + `--snapshot`, ONE owner-signed commit, ~1224 ids; hatched-symbol interaction pinned (§2.2) | `tooling/dry/symbols/baseline.json` |
| 3 | Shards regen (+672 method rows) — same task as №1 | `docs/system/dry-symbols/*.md` |
| 4 | Suite drift-lock on COMMITTED shards: `check_shards(repo, docs/system/dry-symbols) == 0` (7a-tautology fix; suite=verify, gate=update) | `tests/tooling/dry/test_build_symbols.py` |
| 5 | Probe per-source floors + printed `SOURCES:` status line + sentinel-term canary (`business_today` — durable per `timezone.md`) | `tooling/dry/probe/reuse_probe.py`, `sources/*` |
| 6 | `run_radar` narrow except (`FileNotFoundError`/OSError/JSON) → printed `radar unavailable — <reason>` line, exit 0 kept | `tooling/dry/probe/clusters.py` |
| 7 | Feature index floor: 0 spec rows → RED, file untouched | `tooling/dry/features/build_feature_index.py` |
| 8 | cards_freshness: nonexistent scope path → STALE; 0 parsed cards → explicit broken-parser warning line | `tooling/dry/cards_freshness.py`, `registry/cards.py` |
| 9 | All git shell-outs via `common/git.py`: returncode checked, failure → explicit "unknown"/warning, never a plausible default; `_head_commit_date` gains `-C` | `build_symbols.py`, `reuse_probe.py`, `kpi.py`, `cards_freshness.py`, `build_feature_index.py` |
| 10 | Prune out of the gate; `--check` reds on dead hatches; 7b = `check → shrink` (§2.3, §2.4) | `check_new_symbols.py`, `check.sh`, `tests/tooling/dry/test_check_sh.py` |
| 11 | UTF-8 everywhere: `read_text(encoding="utf-8")` / `tokenize.open`; LANG=C regression test | all `tooling/dry/**/*.py` readers |
| 12 | Glossary CANONICAL column made live: strip `*`/`<...>` on expansion; drift-lock: ≥1 real-table row yields a non-zero symbols hit | `tooling/dry/probe/glossary.py`, `tests/tooling/dry/test_probe_glossary.py` |
| 13 | Area semantics: no `--area` → render titled `repo-wide families` (no fake "in your area"); delete dead `if size >= 2` | `tooling/dry/probe/clusters.py` |
| 14 | Type design — ACCEPTED set: `CardScope \| None`; `Violation(symbol, defect: Defect(StrEnum))` + `tuple[Symbol, ...]` mandate; `_SOURCES: Mapping[ProbeSource, SourceFn]` + completeness drift-lock, halves derived from enum (delete `_SYMBOL_HALF`); `_BaselineData` TypedDict single parse + kpi.json schema check; `_Pair` → public `Pair`; `SpecRow.last_modified: str \| None` (render fallback "—") | `cards.py`, `check_new_symbols.py`, `reuse_probe.py`, `sources/__init__.py`, `kpi.py`, `jscpd/gate.py`, `build_feature_index.py` |
| 15 | Type design — REJECTED set (reasons in §4.15): `Family.in_area` relocation; `line: int` 0-sentinel → `None`; `empty_registry()` contextmanager in prod `libs/llm/mcp/registry.py` | — |
| 16 | `tooling/dry/common/` package (owner-approved layout): `paths.py` · `git.py` · `ratchet.py` · `generated.py`; consumers repointed; registry + FEATURES gain the regen-determinism `--check` tooth + suite drift-locks | new `tooling/dry/common/`, all tooling consumers, `check.sh` |
| 17 | DELETE `features.py::_index_candidates` (only false positives); `_spec_candidates` → calls `build_feature_index.collect_specs` (≈−85 lines) | `tooling/dry/probe/sources/features.py` |
| 18 | `functools.cache` REJECTED — explicit one-collect-per-mode plumbing instead (§2.5) | `check_new_symbols.py`, `reuse_probe.py` |
| 19 | Language policy durable home: README one-liner + Cyrillic grep gate over `tooling/dry/**`; translate 2 ast-grep rule messages, `RULE_TEMPLATE.md`, README RU lines, `glossary.py` docstring example; `dry` SKILL.md «НЕ для» → «NOT for» (autonomous edit; RU query-alias column STAYS — it is probe data) | `tooling/dry/**`, `.claude/skills/dry/*` |
| 20 | `dev-plan` SKILL ledger line «каталог проверен: …» → English (owner-governed; authorized at THIS design's approval; applied via skill-creator) | `.claude/skills/dev-plan/SKILL.md` |
| 21 | Honest ratchet wording: violation text says "presence" not "one-line EN docstring"; delete unreachable `_STUB_REASONS` branch (every stub < 20 chars — length floor subsumes it) | `check_new_symbols.py` |
| 22 | README drift: dry-2/dry-3 part attribution; SIZE step mentions `--check`; "Generated artifacts" lists all 7 staged paths (kpi.json = ride-along); explicit "tooling/ itself is out of index scope" line | `tooling/dry/README.md` |
| 23 | Citation rot: ~30 comments citing ephemeral docs (C1..C16 / §4.x / grill #N / review mNN) — keep the constraint prose, replace bare labels with durable anchors (README part / rule file / test path); disambiguate the two §4.10 cites | all `tooling/dry/**/*.py` |
| 24 | Docstrings on the 6 CLI `main()`s (phase-thesis consistency; tooling self-exemption removed) | 6 tooling CLIs |
| 25 | New tests: `sources/registry.py` (find + `consumers_by_module`, real-file drift-lock), `sources/live_code.py` (cap + dedupe), `_shrink` (heal + never-grow) | `tests/tooling/dry/` |
| 26 | `build_symbols --check`: extra-shard + vanished-package branch tests | `tests/tooling/dry/test_build_symbols.py` |
| 27 | Pins: empty docstring `"""   """` = missing; `load_baseline` schema mismatch raises; split the count-only bare/stub hatch assertion; strengthen the probe "nothing found" negative to per-half match | `tests/tooling/dry/` |
| 28 | jscpd pin de-duplicated in tests: tests assert FORM (`jscpd_version()` returns semver / pin line exists), the value lives ONLY in check.sh | `tests/tooling/dry/test_probe_clusters.py`, `test_check_sh.py` |
| 29 | `tests/tooling/` added to the canonical test command (`testing.md` §1) — owner-authorized rules edit (Q3), listed as applied-sync in the hand-off | `.claude/rules/testing.md` |
| 30 | Independent band canary (prior-art C): ruff `--select D1` count vs engine undocumented count — both non-zero while baseline non-empty, ratio within [0.2, 5.0]; catches PARTIAL blindness the 0-floors cannot | `tests/tooling/dry/test_symbol_docstrings.py` |
| 31 | `/harden-skill` × 6 at phase end (owner-authorized at dry-3) | `.claude/skills/*` |
| 32 | Post-work: delete the dry-3 design pair + this phase's docs if unreferenced (orphan sweep) | `docs/development/plans/` |

**Execute ordering pins (for Plan):** (i) №1+№3+№4 land in ONE task — the moment the
engine walks new methods, committed shards are stale and the new drift-lock must regen
them in the same commit; (ii) №2 is sized and run AFTER №1 lands; (iii) №16 (`common/`)
precedes №9 (git fixes consume `common/git.py`); (iv) №10 updates the `83ac52cf` order
test in the same task (§2.4). **Cut line** if the phase runs fat: №22–24 + №25–28 tail
cleanly; the core (№1–4), gate-blindness block (№5–11, 30) and DRY block (№16–18) must
ship. Recommendation: do not cut.

## 4. Detail

### 4.1 Engine member walk (№1)

`_collect_class`: append the class row (unchanged), then walk `cls.members` for **every**
kind (drop the `if kind is not SymbolKind.SERVICE_CLASS: return` guard). Member filter
unchanged (skip `Alias`, `_`-names, non-`Function`) plus the new decorator exclusion:

```python
_EXCLUDED_METHOD_DECORATORS = frozenset({"field_validator", "model_validator"})
# in the member loop:
if _decorator_tails(member) & _EXCLUDED_METHOD_DECORATORS:
    continue
```

`_decorator_tails` takes each `griffe.Decorator`'s callable path's FINAL dotted segment
(import-style-proof: `@field_validator("x")`, `@pydantic.field_validator("x")` and an
aliased import all end in the same segment; canonical-path resolution may fail on
aliases — never raise, fall back to the raw expression's tail; pre-mortem pin). Enum
values / dataclass fields / TypedDict keys are `griffe.Attribute` → already skipped.
Const fix (same file): `value=str(member.value)` → guard `member.value is None` → keep
`value=None` and render the signature without ` = None` (annotation-only constants).
Measured effect (this session): +672 METHOD symbols (535 dataclass · 135 Protocol ·
2 BaseModel-validators excluded → 670 net), 642 undocumented.

### 4.2 Baseline merge (№2) + 4.3 Shard regen (№3)

Per §2.2. The merge commit = baseline.json + shards only, message cites this design; the
count printed by `--snapshot` is the review artifact. Shards: verb-grouping absorbs the
new methods automatically; per-shard stats in the gate output show the growth (expected
largest shard `potential` well under selective-reading pain; report actual numbers in the
hand-off). **Renderer coverage assert (pre-mortem):** `render_shard` gains
`assert rendered_rows == len(symbols)` — today a future `SymbolKind` member would be
collected and mandated yet silently absent from EVERY shard (verb sections cover only
FUNC/METHOD, `_FIXED_SECTIONS` covers the other four), and neither `--check` nor the №4
lock reds because both compare via the same renderer. The assert makes the gap loud.

### 4.4 Committed-shards drift-lock (№4)

`tests/tooling/dry/test_build_symbols.py::test_committed_shards_match_code`:
`assert check_shards(_REPO_ROOT, _REPO_ROOT / "docs/system/dry-symbols") == 0`. This is
the "verify" verb that never regenerates (prior-art B adapted): a hand edit OR a stale
regen reds the SUITE even though the gate's own 7a `--check` runs post-regen (determinism
tooth only). Red message points to the regen command.

**Pinned workflow consequence (pre-mortem):** with №29 in force, adding ANY public
symbol reds the day-to-day suite until `build_symbols` regen rides the same commit —
DELIBERATE and W1-aligned ("registration in the same commit"; the cargo-public-api
`cargo test`-until-snapshot-updated workflow). The red message carries the exact regen
command. This is also WHY registry/FEATURES do NOT get committed-freshness suite locks
(§4.16): their committed rows churn on unrelated import-count / git-date changes — a
suite red there would be friction with no same-commit-registration thesis behind it.

### 4.5 Probe source floors + status line (№5)

Each source keeps `find(terms, repo_root) -> list[Candidate]` but the probe gains a
per-source STATUS: `sources/__init__.py` adds
`SourceStatus(source: ProbeSource, ok: bool, note: str)` returned by a new
`health(repo_root)` per source module (registry: file exists + ≥1 parsed row; features:
≥1 spec file; symbols: engine walk non-empty — reuses the engine's own raise; live_code:
scan roots exist; glossary: parsed rows ≥ 1). `reuse_probe` prints ONE line before the
halves: `SOURCES: symbols ok · registry MISSING (docs/system/dry-registry.md) · …` —
a degraded source is VISIBLE in every pasted report (a design doc carrying a `MISSING`
line is self-indicting). Exit stays 0 (probe contract). Sentinel canary test: on the real
tree, `symbols_source.find({"business_today"}, repo)` MUST hit
(`libs/core/timezone.py` — the symbol is drift-locked by `timezone.md`'s registry table,
the most rename-proof anchor in the repo; comment cites it).

### 4.6 run_radar honesty (№6)

Wrap the `npx` run + report read in `try/except (FileNotFoundError, OSError,
json.JSONDecodeError, KeyError)` → return `None`; `_print_radar` prints
`duplicate-families radar unavailable — <reason>` and the probe still exits 0 (the
families section is auxiliary). Nonzero jscpd rc WITH a report file stays legal (jscpd
exits 1 on clones found); a nonzero rc WITHOUT a report file → the same unavailable line
carrying stderr's first line (no more swallowing).

### 4.7 Feature-index floor (№7) + 4.8 cards_freshness floors (№8)

`build_feature_index`: `if not rows: print(...RED — 0 spec rows...); return 1` — file
untouched (mirrors the symbols blind-scan floor; docs/system/apps+libs vanishing is a
broken walk, never "no features"). check.sh propagates the rc.
`cards_freshness`: (a) a stamped card whose ANY scope path does not exist on disk →
STALE with `path gone: <p>` note (today `git log <sha>..HEAD -- bogus` is empty → forever
fresh); (b) `parse_cards` returning 0 cards → print
`cards freshness: WARNING — 0 cards parsed (parser or skill-dir breakage?)` (report-only
tool keeps exit 0, but the line is in every gate log; a suite drift-lock asserts the REAL
skill dir parses ≥ 4 cards — the stamped set of `be9f6869`).

### 4.9 Git shell-outs via common/git.py (№9)

`run_git(repo_root, *args) -> str | None` — `subprocess.run(["git", "-C", str(repo_root),
*args], capture_output=True, text=True)`; nonzero rc → `None` (caller decides the honest
degradation and PRINTS it once). Repointed callers and their new failure behaviour:
- `build_symbols.print_delta`: `git show` failing for an EXISTING shard →
  `delta unknown (git unavailable) — skipping` instead of reporting every row new;
  missing HEAD blob (new shard) keeps "all rows new" (correct).
- `reuse_probe._last_modified_unix`: `None` → recency 0 AND one printed
  `liveness: git recency unavailable — ranking by consumers only` line (once per run).
- `kpi._head_commit_date`: gains `-C repo_root` (currently CWD-dependent); failure →
  `"unknown"` (existing rendering).
- `cards_freshness._is_stale`: rc != 0 → stale (existing behaviour, now explicit).
- `build_feature_index._spec_date` / `_short_sha`s: failure → `"—"` / `"0000000"`
  (existing honest markers, now via one helper).

### 4.10 Dead-hatch check + prune verb (№10)

`_check` gains: `dead = set(find_hatches(...)) - _live_hatch_keys(...)` → each printed
`dead hatch <file>:<line> — no longer suppresses anything; run
'uv run python -m tooling.dry.symbols.check_new_symbols --prune' and commit`; rc 1.
check.sh 7b: `--check` then `--shrink` (prune line REMOVED; comment explains the verb
split + points to the README section). README "Running the gate" + "Baseline & ratchet
rules" document the explicit-prune flow. The `83ac52cf` 7b-order test is updated to the
new shape in the same task (§2.4).

### 4.11 UTF-8 (№11)

Every `read_text()` / `open()` in `tooling/dry/**` gains `encoding="utf-8"`;
`find_hatches` switches to `tokenize.open` (PEP 263-aware). Regression test runs one
reader under `LANG=C` (env-patched subprocess) over a Cyrillic-содержащий tmp fixture.

### 4.12 Glossary expansion fix (№12)

`_canonical_tokens` / `_row_tokens` strip glob/placeholder syntax before matching:
`build_*` → `build`, `<x>_for_<y>` → `for` is junk → placeholder segments dropped,
yielding `_for_` shapes → keep meaningful stems only (`for` alone is excluded by a
min-length ≥ 3 + stopword set {for, via}). Expansion emits the STRIPPED canonical stems
(e.g. query «отрисовать» → adds `build`, `render`). Drift-lock: parse the REAL SKILL.md
table, expand each row's first RU alias, assert ≥ 1 row produces a non-zero
`symbols_source.find` hit on the real tree (kills the "inert CANONICAL column" class).

### 4.13 Area semantics (№13)

`families(pairs, areas)` keeps `in_area` computation but `render_report` with empty
`areas` titles the section `repo-wide duplicate families: N` (no fake "in your area");
with areas, unchanged. Delete the dead `if size >= 2` guard (union-find classes are ≥ 2
by construction — assert it in the families test instead).

### 4.14 Type design — accepted (№14)

- `Card.scope: CardScope | None` where `CardScope(paths: tuple[str, ...], sha: str)` —
  the "both or neither" invariant becomes unrepresentable; parser emits `CardScope` for
  the 4 stamped cards (`be9f6869`) unchanged — format on disk untouched (no card
  migration needed, only the in-memory shape).
- `_undocumented_mandate` returns `tuple[Symbol, ...]`; `violations` returns
  `tuple[Violation, ...]` with `Violation(symbol: Symbol, defect: Defect)` and
  `Defect(StrEnum)` = {MISSING_DOCSTRING, BARE_HATCH, STUB_REASON, DEAD_HATCH}; the CLI
  renders prose from the enum; tests assert enum members, not message substrings.
- `_SOURCES: Mapping[ProbeSource, SourceFn]`; print halves derived from the enum
  (`_SYMBOL_HALF` deleted — FEATURES is the only non-symbol half member); drift-lock
  `set(_SOURCES) == set(ProbeSource)`.
- `_BaselineData` TypedDict (`schema`, `undocumented`, `meta`) parsed ONCE by
  `load_baseline` (returns a small frozen record; `_load_meta` deleted; the
  `"hatches_previous"` literal lives in one place); `kpi._load` validates
  `data["schema"] == 1` (raises on mismatch — today declared, never checked).
- `jscpd/gate.py::_Pair` → exported `Pair` (it is the public parameter type of
  `clusters.families` / `run_radar`); alias kept one release? No — tooling-internal,
  rename outright, both import sites updated.
- `SpecRow.last_modified: str | None`; `render_index` prints `—` for `None`
  (`_spec_date` returns `None` on failure/untracked).

### 4.15 Type design — rejected, with reasons (№15)

- **`Family.in_area` relocation** (query-state-in-domain-record): the render needs the
  flag per family; moving it to a parallel structure duplicates iteration without making
  any invalid state unrepresentable. Churn > payoff. REJECTED.
- **`Candidate.line`/`Symbol.line` 0-sentinel → `None`:** `0` is the established
  "module/file-level, no line" convention used in sort keys, merge keys and `:N`
  rendering guards; `None` forces `key=lambda` gymnastics in three sorts for zero new
  safety. REJECTED.
- **`empty_registry()` save/restore contextmanager replacing `clear_registry()`** in
  production `libs/llm/mcp/registry.py`: would make the poisoning class unrepresentable
  and retire the conftest guard + `_TOOL_MODULES` list — but it edits a PRODUCTION MCP
  module from a tooling-repair phase, and the `83ac52cf` guard is mutation-proven (A/B/C
  all RED). REJECTED here; candidate for a future libs hygiene phase if the guard ever
  proves insufficient.

### 4.16 tooling/dry/common/ (№16) — owner-approved layout

```
tooling/dry/common/
├── paths.py      # REPO_ROOT · python_files(root, tops) walk · module↔path conversion
├── git.py        # run_git(repo_root, *args) -> str | None (§4.9)
├── ratchet.py    # load/write schema-versioned JSON baseline · refuse-existing-snapshot
│                 # · shared --snapshot/--shrink/--check argparse shell — FUNCTIONS ONLY
│                 # (three baselines have different schemas: an ABC over the measure
│                 # bodies is the Metz wrong-abstraction — pinned, do not "improve")
└── generated.py  # generated-file header render · comparable_lines · check_generated
```

Consumers repointed: 10 `parents[N]` sites → `paths.REPO_ROOT` (CLI `--root` overrides
kept); 4 scan-root walks (`check_new_symbols._python_files`, `size_ratchet._scan_files`,
`live_code` loop, `config._module_files` — the last stays put: registry config is
zone-semantic, only the shared walk helper is imported); 7 git sites → `git.run_git`;
3 baseline shells compose `ratchet.py`; `build_registry` + `build_feature_index` gain
`--check` (in-memory regen vs on-disk, volatile lines excluded via
`generated.comparable_lines`) wired into check.sh as regen+`--check` pairs — the
determinism/hand-edit tooth ONLY. Deliberately NO committed-freshness suite locks for
these two (pre-mortem): registry consumer counts churn on any unrelated import change
and FEATURES dates churn on any spec edit — a suite red there is friction without the
W1 same-commit story that justifies the shards lock (§4.4). Pure moves proven
mechanically where pure (`/prove-pure-move` genre); behaviour CHANGES (git honesty §4.9)
are separate TDD'd commits, never mixed into a move.

### 4.17 features source dedup (№17)

Delete `_index_candidates` (FEATURES.md is DERIVED from the same specs `_spec_candidates`
greps — the only unique rows it ever contributed were `⚠️ no description` placeholders =
false positives, verified at Post-work). `_spec_candidates` reimplemented over
`build_feature_index.collect_specs` (H1-name + description parsing lives ONCE);
`Candidate.context` = description or name. C15's "no ordering dependency" note survives
automatically — collect_specs walks specs directly, FEATURES.md is not read at all.
≈ −85 lines. **Two-consumer pin (pre-mortem):** `collect_specs` becomes load-bearing for
BOTH the index and the probe source — a comment at its def states it, and the features
source keeps its own fixture test (find-by-name + find-by-description) so an
index-motivated parser change that silently blinds the probe reds a test, not a report.

### 4.18 (№18) — decided in §2.5.

### 4.19 Language policy (№19)

README gains one normative line under the title: "LANGUAGE POLICY: everything in this
mechanism — code, comments, rule messages, docs — is English-only; the sole legal
Cyrillic is the glossary's RU query-alias data (`dry` SKILL.md table column)." Gate =
suite test grepping `tooling/dry/**` (py/yml/sh/md) for `[а-яА-ЯёЁ]` — expected ZERO
after this phase's translations (the RU alias column lives in `.claude/skills/`, outside
the globbed tree — no exception list needed). Translations: `use-card-ops-edit-card-caption.yml`
+ `ban-dynamic-internal-import.yml` messages/notes; `RULE_TEMPLATE.md`; README lines 3,
11, 16, 105, 181 (the `### dry` row format becomes
`| <candidate> | added YYYY-MM-DD · source: … | <files> |` — nothing parses it; no
backlog rows exist yet to migrate); `glossary.py` docstring example «маппинг» → "mapping".
`dry` SKILL.md: «НЕ для» field label → «NOT for» in the 4 cards + card template mention
(autonomous edit, same-commit rule; `cards.py` does not parse the field — zero code
impact).

### 4.20 dev-plan skill fix (№20)

`.claude/skills/dev-plan/SKILL.md` line 77: ledger line template becomes
`catalog checked: nearest X, Y; why not reused` (or `reused: X`). Owner-governed —
**authorized by approving THIS design**; applied at Execute via skill-creator
(edit mode), `/harden-skill dev-plan` rides №31.

### 4.21 Honest ratchet wording (№21)

`Defect.MISSING_DOCSTRING` prose → "missing docstring (add a first-line docstring or a
reasoned hatch)" — the tool verifies PRESENCE of a first line; language/length stay
review conventions (README states this). Delete `_STUB_REASONS` + its branch: every
member is < 20 chars, `_MIN_REASON_LEN` fires first — unreachable code (a comment in the
test pins "stub-словам short reasons are rejected by the length floor").

### 4.22 README drift (№22) · 4.23 Citation anchors (№23) · 4.24 CLI docstrings (№24)

№22: header "(dry-1 shipped 1–4+6, dry-2 shipped 5" → "5 (dry-2/dry-3)" consistency; SIZE
bullet mentions the `--check` step; "Generated artifacts" lists the 7 staged paths
(marking kpi.json ride-along); add "tooling/ itself is OUT of the index/ratchet scope
(scan roots are apps/libs) — its docstring discipline is convention, №24" line.
№23: sweep `grep -rn "C1[0-6]\?\|§4\.\|grill #\|review m[0-9]"` over `tooling/dry/**`;
each comment keeps its constraint text; the bare label is replaced by a durable anchor
(README part №, rule file, or test path) or dropped when the prose is self-sufficient;
the two unnamed "§4.10" cites get their doc named (this file / dry-3 design — or inlined).
№24: one-line docstrings on the 6 CLI `main()`s.

### 4.25–4.28 Test top-ups (№25–28)

Per §3 rows; notable shapes: registry-source drift-lock parses the REAL
`docs/system/dry-registry.md` (≥ 1 row hit for a known key, e.g. `libs.core.timezone`);
`_shrink` never-grow = attempt to hand-add an id then shrink → id survives only if still
undocumented, never gains new ids; probe negative asserts BOTH half-headers print with
`nothing found` under each; jscpd pin tests assert form not value (№28).

### 4.29 Canonical command (№29)

`testing.md` §1 run line becomes `pytest tests/apps/call_bot/ tests/libs/
tests/apps/potential/ tests/tooling/` — owner-authorized (Q3); listed as
`applied-sync:` in the hand-off proposals block. Measured cost: 108 tests, ≈8.4 s
standalone, less marginal inside `-n auto`.

### 4.30 Ruff band canary (№30)

`test_symbol_docstrings.py::test_independent_docstring_band`: run
`uv run ruff check apps libs --select D1 --statistics --exit-zero` (subprocess, parse
counts), compute engine undocumented count live; assert (a) both > 0 while
`baseline.json` non-empty; (b) `0.2 <= engine_count / ruff_count <= 5.0`. Semantics
differ by design (ruff counts D100/D104/D105/D107 + handlers/providers the engine
excludes) — the band is an order-of-magnitude tripwire for PARTIAL blindness (a silently
dropped package/family), which the 0-floors cannot see. Reference numbers at design time:
ruff D1 ≈ 1668 (dry-3 spike) vs engine ≈ 1224 post-merge → ratio ≈ 0.73.

### 4.31 harden-skill ×6 (№31) · 4.32 Doc lifecycle (№32)

№31 runs at phase end (after all skill-touching work): `dry`, `dev-design`, `dev-plan`,
`dev-execute`, `dev-post-work`, `dev-system-spec`. №32: Post-work deletes the dry-3 pair
(`2026-07-09` + `2026-07-11`) and this phase's seed + this doc + hand-off per the orphan
sweep.

**Knowledge sync:** the mechanism's spec IS `tooling/dry/README.md` (№10/19/22 keep it
current); no system spec / manager skill / brain applies (dev tooling, no product
surface).

## 5. Grill results

Pre-mortem ("3 months later this failed — why?"), red-team and inversion on the CHOSEN
shape; seed-level risks were already ground through the dry-3 grill + 6-agent review.

1. **The band canary (№30) flakes on legit drift** (docstring campaigns, scope tweaks
   move the ratio) → band deliberately order-of-magnitude [0.2, 5.0]; both endpoints need
   a ~3× real shift; a red here is worth a human look by construction. Accepted.
2. **Dead-hatch red surprises a session at Post-work** (documented a symbol → its hatch
   died → gate red) → the red message carries the exact remediation command; README
   documents the verb split. Cost: one extra local command, occasionally. Accepted.
3. **The 1224-id merge commit is unreviewable id-by-id** → the commit contains ONLY
   baseline + shards; the review artifact is the printed count + this design's sizing;
   the owner signs the FLOW (delete + snapshot), not each id. Mitigated.
4. **`common/` extraction silently changes behaviour under the "pure move" banner** →
   split enforced at Plan level: moves proven pure; git-honesty changes are separate
   TDD'd commits with their own RED tests (№9). Mitigated.
5. **Cyrillic grep gate false-positives** on future legit RU (e.g. a fixture) → the gate
   scopes `tooling/dry/**` only; test fixtures live in `tests/tooling/` (outside) and
   runtime tmp trees; the RU alias data lives in `.claude/skills/`. If a legal site ever
   appears, the test carries an explicit allowlist constant — additions are diff-visible.
   Mitigated.
6. **Shrink-in-gate remains a prior-art deviation** — a future reviewer "fixes" it to
   check-only and breaks the house lockfile flow → §2.3 records the deviation as
   ACCEPTED + WHY; check.sh comment points here. Accepted, documented.
7. **Protocol-method mandate pushes authors to hatch everything** → hatch reasons are
   floor-checked (≥20 chars) and the hatch counter + delta print at every gate; growth
   escalates to the owner (existing W4 mechanics — no new machinery). Accepted.
8. **Red-team — partial engine blindness returns in a new form** (e.g. a future
   `_EXCLUDED_METHOD_DECORATORS` typo eats a family): №30's band + №4's committed-shard
   lock + the delta print triangulate; a family-sized drop moves the ratio and the shard
   diff. Covered.
9. **Inversion:** what guarantees failure? A verify verb that regenerates (removed §4.4);
   silent `[]` sources (floors + SOURCES line §4.5); plausible git defaults (§4.9);
   source rewriting in the gate (§4.10); trusting one parser (№30). None remain.
10. **Prerequisite feasibility:** zero external/owner-side setup; ruff + griffe already
    dev-deps; the only owner acts are sign-offs already given (Q1–Q4) + the merge-commit
    signature at Execute.

Pre-mortem pass (skill run this session; report folded HERE — the design's grill section
is its home, a root-level PRE-MORTEM.md would be an instant orphan). Two design
corrections + three pins it produced:

11. **"New SymbolKind vanishes from shards"** (invisible invariant): collected + mandated
    but rendered nowhere; both check verbs share the renderer so nothing reds →
    renderer coverage assert (§4.3).
12. **Suite-lock friction asymmetry** (load-bearing default): the committed-shards lock's
    mid-phase red is W1-aligned and kept; the same lock on registry/FEATURES would nag on
    unrelated churn → those two get the gate determinism tooth only (§4.4, §4.16 —
    corrected from this design's own first draft).
13. **Decorator matching import-style fragility** → final-dotted-segment matching
    (§4.1); **`collect_specs` two-consumer coupling** → comment pin + probe-side fixture
    test (§4.17); **future RU in ast-grep rule-tests fixtures** → the Cyrillic gate
    carries an explicit allowlist constant from day one (additions diff-visible, §5.5).

## 6. Self-review

Done this session (author, main context): duplication — each §3 row has one home;
`common/` consumers enumerated; contradictions — §2.3 vs №10 checked (shrink stays /
prune leaves — consistent); §2.4 supersession scoped to the order test only; the
pre-mortem's two corrections applied and cross-referenced (§4.4 ↔ §4.16 no longer
disagree about suite locks); scope —
32 rows but repair-sized, one phase with a recorded cut line; edge cases — floors cover
0-symbols, 0-cards, 0-specs, missing registry, git failure, LANG=C, dead hatches,
annotation-only consts; unproven assumptions — none load-bearing: +672/642/2-validator
numbers measured live this session, hatch count (0) measured, tooling-suite cost
(8.4 s) measured, ruff count carried from the dry-3 spike with a re-measure scheduled at
Execute (№30 computes both sides live anyway).

## 7. Out of scope

- No cycle re-gating; no `CLAUDE.md`/rules edits beyond the ONE authorized `testing.md`
  §1 line (№29) — dry-3's out-of-scope list stands.
- No semantic-search probe source (dry-4 research owns it).
- No mass hand-written docstrings for the merged ids (merge-then-creep is the shape).
- No `griffe dump` adoption for shards (prior-art D adopt-note recorded; a future phase
  may evaluate — the engine adapter keeps the swap one-file).
- No prod `libs/` edits (the `empty_registry()` idea explicitly rejected, §4.15).
- The WA/obzvon/conveyor backlogs — untouched.

## New components/concepts

New: `tooling/dry/common/` (paths/git/ratchet/generated helpers) — everything else
repairs shipped dry-3 files in place. Probe runs (2026-07-12, this session, real output):

Run 1 — terms "repo root path resolve git subprocess ratchet baseline shell generated
header comparable lines" `--area tooling/dry --no-radar`:
```
== similar symbols ==
  [symbols] `detect_lang` — Resolve a Telegram ``language_code`` … · libs/core/i18n.py:14
  [symbols] `REPO_ROOT` — REPO_ROOT = Path(__file__).resolve().parents[2] · libs/core/config.py:15
  [registry] `libs.core.timezone` — Timezone helpers … · libs/core/timezone.py
  (+4 protocol rows) · showing 7 of 379 raw matches
== similar FEATURES ==  (3 rows — error-reporting, redis-keys, qa-report; none relevant)
```
Run 2 — terms "symbols engine walk dataclass protocol methods baseline merge"
`--area tooling/dry`:
```
== similar symbols ==  (7 protocol rows, none tooling-adjacent) · showing 7 of 202 raw
== similar FEATURES == (7 spec rows, none tooling-adjacent)
== duplicate families in your area ==
families in your area: 0 (repo total: 34)
```
Verdict feed: the only real neighbour is `REPO_ROOT` in `libs/core/config.py` — product
config, NOT imported by tooling (self-containment pin, header verdict). No second
symbol-walk, ratchet shell, or git helper exists anywhere; the `common/` extraction
targets duplication that lives only inside `tooling/dry/` itself (measured in the
Reuse-verdict line). Scan roots exclude `tooling/` so the probe cannot see tooling
symbols — the duplication counts came from direct grep (session evidence, §3 №16).

## Self-verify (gate — design genre)

- **GROUND-TRUTH** — every §3 row traces to a seed §2 finding (code-verified at dry-3
  Post-work 2026-07-12) or an owner fork answered in THIS session's chat (Q1–Q4 +
  approval, dated 2026-07-12); every load-bearing number was measured LIVE this session:
  seed script re-run (`333/63/541` verbatim), option-A simulation (`672/642/2`),
  `live_hatch_count == 0`, `tests/tooling` `108 passed in 8.39s`; prior-art claims carry
  the seed's agent-verified URLs (§Prior-art A–D there, not re-derived here).
- **CROSS-REFS** — §2.3 (shrink stays) ↔ №10/§4.10 (prune leaves) consistent; §2.4 names
  the ONE fire-patch supersession; §4.4 ↔ §4.16 agree post-pre-mortem (shards get the
  suite lock, registry/FEATURES do not — reason recorded both places); §3 ordering pins
  match §4 details; the seed remains findings-authority, this doc decisions-authority.
- **PATH-PIN** — all cited existing paths verified by reads/greps this session:
  `tooling/dry/symbols/{engine,build_symbols,check_new_symbols}.py`, `check.sh`,
  `probe/{reuse_probe,glossary,kpi,clusters}.py`, `probe/sources/*`,
  `cards_freshness.py`, `registry/{cards,build_registry,config}.py`, `size_ratchet.py`,
  `jscpd/gate.py`, `.claude/skills/dev-plan/SKILL.md:77` («каталог проверен»),
  RU-remnant sites (2 rule YAMLs, RULE_TEMPLATE.md, README lines 3/11/16/105/181,
  glossary.py docstring). Future paths (`tooling/dry/common/*`) are declared NEW.
- **BLAST-GREP** — docs-only change this stage; the new filename is referenced from the
  hand-off + backlog row (updated in this session's finish commits); the seed keeps its
  own name (no collision — `-v2` suffix chosen because seed and design share the date).
- **REUSE-CATALOG** — `Reuse verdict:` line in the header (extend + one new `common/`
  package, rule-of-three measured); probe reports pasted above; `dry` skill + registry
  consulted (session evidence in the ledger Step 3).
- **OBSERVABILITY** — every owner decision carries its fork id (Q1–Q4) + date; the two
  authorizations (skill edits, merge) are recorded in the header as the signature lines
  Execute will cite.
- **ERROR-SURFACING** — rejections are explicit with reasons (§4.15, §2.5); accepted
  prior-art deviation (shrink-in-gate) is documented, not hidden (§2.3, §5.6); the №4
  workflow consequence (mid-phase suite red until shard regen) is pinned, not discovered
  at Execute.
- **RED-FIXTURES** — design genre: no code ships here; every new tooth in §3/§4 names its
  test shape (floors, drift-locks, band canary, LANG=C regression, coverage assert) as
  Execute RED-first deliverables.
