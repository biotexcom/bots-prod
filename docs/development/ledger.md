# Ledger — dry-3-fix Plan session (2026-07-12)

## Step ledger
- [x] Step 1 (Read everything): DONE — read IN FULL, main context: design v2
  `2026-07-12-dry-3-fix-design-v2.md` (32 rows), seed `2026-07-12-dry-3-fix-design.md`,
  dry-3 pair (`2026-07-11-dry-3-design.md` whole; `2026-07-09-dry-3-design.md`
  §OWNER DECISIONS lines 43–537), hand-off `handoff/dry-3-fix.md`,
  `git show 83ac52cf --stat`, ALL touched source (`engine.py`, `check_new_symbols.py`,
  `build_symbols.py`, `check.sh`, `reuse_probe.py`, `glossary.py`, `clusters.py`,
  `kpi.py`, `cards_freshness.py`, `build_feature_index.py`, `sources/*` (4 + init),
  `registry/{cards,build_registry,config}.py`, `size_ratchet.py`, `jscpd/gate.py`,
  `README.md`, both rule YAMLs, `RULE_TEMPLATE.md`, `require-selfverify.sh`) and the
  relevant tests (12 files under `tests/tooling/dry/` incl. `symbols_fixtures.py`).
- [x] Step 2 (Skill checklist): DONE — READ IN FULL: `python-idioms`,
  `error-handling-patterns`, `structured-logging` (tooling exemption recorded),
  `python-testing-strategies`, `python-layered-architecture` (new `common/` package),
  `python-design-patterns` (functions-first / Protocol), `test-quality` (mutation-proof
  genre). SKIPPED with proof: `async-python-patterns` (grep `async def` tooling/dry = 0),
  `telegram-features` / `fastapi-patterns` / `redis-patterns` / `postgres-patterns` /
  `python-performance` / `docker-*` / `mock-telegram-server` (no such surface in any §3
  row), `tighten-types` / `try-except` (Execute-time audit skills). Audit trail in the
  plan doc §Skill audit trail.
- [x] Step 3 (Best solution + reuse + External-API ledger): DONE — deps verified against
  INSTALLED packages, never memory: griffe 2.1.0 (`Function.decorators`,
  `Decorator.callable_path` alias resolution probed live on `fv`/`ft.cache` fixtures;
  raise class `griffe.NameResolutionError` public export confirmed; internal fallback
  read at `_internal/expressions.py:765`) · ruff 0.15.2 (`--select D1 --statistics
  --exit-zero` live run → footer `Found 1668 errors.`, rc 0) · stdlib `tokenize.open`
  (probed) · locale behaviour probed BOTH ways (PEP 538 coercion masks `LC_ALL=C`;
  failure reproduces only with `PYTHONCOERCECLOCALE=0 PYTHONUTF8=0` — pinned into the
  №11 test). Blast greps pasted into the plan: 10 `parents[N]` sites, 7 git sites,
  4 `_Pair` files, 23 encoding-less reads, 5 «НЕ для» sites. Catalog: `dry` cards +
  registry (119 rows) consulted; probe reports = design §New components (no new
  concepts at Plan → no re-run).
- [x] Step 4 (Design re-review): DONE — 11 ambiguities found and closed in the plan's
  Clarify log (top: the №1→№2 transient suite red; probe health/skip semantics;
  DEAD_HATCH modeling; registry `--check` grimp fixture limit). Design itself sound —
  no return-to-Design trigger. Owner asked NOTHING (all closable from the design +
  code + owner forks already on record).
- [x] Step 5 (Write the plan): DONE — `superpowers:writing-plans` invoked; plan written
  to `docs/development/plans/2026-07-12-dry-3-fix-plan.md` — 19 TDD tasks over the 32
  design rows, ordering pins (i)–(iv) honored, cut line = T16+T18.
- [x] Step 6 (Self-verify gate): DONE — all items run; mechanical checks: cross-ref grep
  (task refs 1–19 only, clarify #N all exist), placeholder scan = none; RED fixtures
  proven live (dataclass-method invisibility `render_prompt visible: False`, 13
  Cyrillic sites, C-locale decode error under the pinned env, glossary glob inertness
  `find("build_*")==0` vs `find("build")==99`, live `check_shards` rc 0,
  `business_today` sentinel present); one fix applied during the pass (SourceModule
  Protocol → callable attributes for module implementers). Block appended:
  `## Self-verify (gate — Plan)` — 16 items, all PASS, eight required gates present.
- [x] Step 7 (Test scope): DONE — per-task `pytest tests/tooling/ -n auto` (108 baseline
  ≈ 8.4 s); final gate = full 4-path suite + `tooling/dry/check.sh` (stated in the
  plan's Global constraints).
- [x] Step 8 (Finish): DONE — this ledger; hand-off updated to `NEXT: Execute`; backlog
  row synced; commits per the hash rule (work commit first, then hand-off) with stage
  and commit in SEPARATE Bash calls (require-selfverify bypass guard).
