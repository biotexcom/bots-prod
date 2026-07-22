# selfheal-ф4 (Saturday) — Implementation Plan

**Goal:** make the Saturday bundle WORK end to end — rot checker, package/memory registry
mechanism, `/mock-sync` + `/checkup` agents, living transcript miner, retro absorption into
Python, records archive, DB dump — and kill the file accumulators with a zero-broken-links
repoint.

**Architecture:** every new work is a small pure-ish module under `tooling/selfheal/` driven
by the deterministic conductor (`engine/conductor.py`); every DB WRITE goes through
`SelfhealStore` (the sanitize choke point, D29-C2); reads may query the pool directly
(`repair_queue.py` precedent). LLM legs (retro, mock-sync, checkup) are headless
`claude -p` subprocesses launched via `launchers.py` + `run_claude` (fail-closed JSON
parsing), never bash wrappers. Report = DB rows only.

**Tech stack:** Python 3.13 · asyncpg 0.31 · structlog · hypothesis · Claude Code CLI
2.1.217 · pg_dump 18.4 · systemd (already installed).

## Global constraints (design D22/D25/D26 — FROZEN, never re-litigate)
- Limits frozen in `tooling/selfheal/engine/limits.py`; owner numbers untouched. New
  ENGINEERING defaults may be appended below the marked line only.
- The $10 `run_budget_usd` meters the REPAIR LOOP only; works spend (retro, mock-sync,
  checkup) is recorded ON TOP (split accounting, owner «делай» 2026-07-22, `07c9aa65`).
  ф4 replaces the retro's file-based cost read with direct `ClaudeOutcome` accounting —
  the SPLIT MODEL itself is unchanged (Clarify 4).
- Machine time is UTC end-to-end (D25). Only the systemd trigger is 03:00 Europe/Kyiv.
- Doors are CLOSED today; `state.doors` gates the repair loop AND the package auto-apply
  lane (D27.2: nothing autonomous operates mid-construction). Reopen = owner only.
- D26 model ladder unchanged. Works models: retro = `claude-opus-4-8` (D22 "weekly deep
  thinking"), mock-sync = `sonnet` (design §H names it), checkup = `sonnet`.
- Decoy identity NEVER appears in the DB during a run (`31aff298`); do not touch the
  neutral naming.
- No Telegram delivery of anything (owner). `.env.test` has no `RETRO_TG_CHAT_ID`
  (probed 2026-07-22: grep count 0) — the dead notify block dies with the bash script.
- English-only artifacts; ruff ≤88 cols; mypy strict-clean on new code; no bare `str`
  for closed sets (Literal/StrEnum); frozen dataclasses `slots=True`; `| None` never
  sentinel strings.

## Read-first for the executor (in order)
1. This plan end to end, then the design `2026-07-20-selfopt-bootstrap-design.md`
   §H (line ~380) · §I · §J · §K + D22/D23/D25/D26/D29.
2. `docs/development/handoff/selfheal.md` — LOCKED decisions + GOTCHAS (esp. the
   kill-on-cancel pattern, `coerce_*` reuse, decoy close-out ordering).
3. `tooling/selfheal/engine/conductor.py` — `_run_workload` order; `_Tally` split
   accounting; `_run_with_pool` finally-block invariants.
4. `tooling/selfheal/store.py` + `model.py` — the write choke point + Literal mirrors.
5. `tests/tooling/selfheal/conftest.py` (throwaway DB) + `engine/conftest.py` (claude
   shim modes ok|error|hang|garbage|crash; hang duration 3671 is taken).

## Out of scope (ф4)
ф5 CLAUDE.md rewrite (only the applied-sync pointer repoint ships here — Clarify 1) ·
ф6–ф9 · reopening doors · editing `.claude/hooks/**`/`settings.json` (owner button) ·
prod brains · Telegram delivery · hook fire-log accounting (no substrate exists — a hook
edit is an owner button; journaled as residual, see Owner report) · frozen limit values.

## §2 Skill audit trail
- READ `python-idioms` — every new line (EAFP, guard clauses, comprehensions, pathlib).
- READ `error-handling-patterns` — fail-soft works vs fail-closed parsing; narrow
  excepts; log-or-raise; CancelledError discipline.
- READ `structured-logging` — every new path emits `*_started/*_completed` + decision
  events at INFO with `run_id` contextvar already bound by the conductor.
- READ `python-testing-strategies` — AAA, factory fixtures, AsyncMock at boundaries;
  project overrides per `testing.md` §1 (auto mode, xdist, canonical `pytest tests/`).
- READ `postgres-patterns` — $1 params only, fetchval/fetch selection, UPSERT, JSONB
  codec (pool init exists), advisory-lock migrations (unchanged — NO new migration, see
  Clarify 12).
- READ `async-python-patterns` — `asyncio.to_thread` for subprocess/file work inside the
  conductor; `asyncio.timeout` already wraps the run; no fire-and-forget.
- READ `test-quality` — hypothesis strategies for checker citation-scanner and outcome
  stamping; mutation-analysis mindset for the stamp rules.
- SKIP `telegram-features`/`mock-telegram-server` — no bot handlers, no mock_server code
  in ф4 (the /mock-sync AGENT edits mocks at runtime; ф4 only launches it).
- SKIP `redis-patterns` (grep: no redis import in tooling/selfheal), `fastapi-patterns`
  (no api routes), `docker-*` (no compose change; systemd unit already installed —
  probed `systemctl list-timers` 2026-07-22), `webapp-*` (no webapp), `python-performance`
  (weekly batch job, no hot path), `python-layered-architecture` (module layout fixed by
  ф1–ф3 precedent: flat modules under tooling/selfheal + engine/), `python-design-patterns`
  (no new class hierarchy — procedural modules + frozen dataclasses, ф3 shapes reused),
  `ios-telegram-style`/`js-*`/`mobile-form-ux`/`vanilla-js-modern` (no frontend).
- `context7` — not triggered: no new LIBRARY API. External surfaces are the Claude CLI,
  pg_dump, systemd, git — all verified by live probes (ledger below), which outrank docs.
- `tighten-types`/`try-except` — Execute-time audit skills, run there per `dev-execute`.

## §3 External-API verification ledger (all probed live 2026-07-22 on this box)
| Surface | Proof |
|---|---|
| `claude --version` → `2.1.217 (Claude Code)` | live probe |
| `claude plugin list --json` → array of `{id, version, scope, enabled, installPath, installedAt, lastUpdated, mcpServers?}` | live probe, output captured in session |
| `~/.claude/plugins/installed_plugins.json` → `{"version": 2, "plugins": {"<id>": [{scope, installPath, version, installedAt, lastUpdated, gitCommitSha}]}}` | live probe |
| `claude plugin update/install/uninstall/disable/validate [--strict]` subcommands exist | `claude plugin --help` probe |
| Marketplace clones at `~/.claude/plugins/marketplaces/<name>` are git repos; upstream NOT uniform — `claude-plugins-official` has NO upstream/origin-HEAD (`fatal`), others have `origin/main|master` | live probe → drift check MUST be fail-soft per clone (T4) |
| `/checkup` = alias of `/doctor`, a bundled skill: "finds unused skills, MCP servers, and plugins versus their context cost", report-first | code.claude.com/docs/en/commands fetched 2026-07-22 |
| `/command` expansion inside `-p` prompt works headless | verified 2026-07-04 (retro script header) + ф3 T12 live probe |
| Headless JSON result shape (`is_error`, `total_cost_usd`, `modelUsage`, `session_id`, `result`, `num_turns`) | ф3 `claude_proc.py` + T12 live probe `others/research/advisor-consult-probe-f3.txt` |
| `--max-budget-usd` enforces (subtype `error_max_budget_usd`) | ф3 T12 live probe |
| `-r/--resume [sessionId]`, `--session-id <uuid>` flags exist | `claude --help` probe |
| `pg_dump` 18.4 present; `psql -d selfheal` live (147 artifacts, 43 repairs, doors=closed) | live probe |
| Memory dirs exist: `~/.claude/projects/{-root,-root-clinic-bot,…}/memory/` | live probe (`ls -d`) |
| systemd: `selfheal-saturday.timer` installed & scheduled Sat 03:00 Kyiv (next: Sat 2026-07-25 00:02 UTC); installed unit == repo copy | live probe (`systemctl list-timers`, `cat /etc/systemd/system/...`) |
| Session-record JSONL shape (assistant `message.usage`, `timestamp`, Skill tool_use) | proven by ф1 miner + backfill against real records |
- Deferred (explicitly): none. Every named surface above is probed.

## §3 Reuse / catalog ledger
- catalog checked: cards read `cards-lab.md`, `cards-libs.md`, `cards-libs-llm.md`,
  `cards-libs-flows.md` + `docs/system/dry-registry.md` + `docs/system/dry-symbols/`
  (no tooling shard exists); nearest components are bot-domain (group_sender, capture
  stack) — nothing in the estate-maintenance domain; why not reused: different domain.
  Design probe report (design §4, `others/research/reuse-probe-2026-07-21.txt`) covered
  rot checker / conductor / miner / package updater; Plan RE-RAN the probe for the
  concepts it did not cover (records archive, DB dump, journal CLI):
  `others/research/reuse-probe-2026-07-22-f4.txt` — no estate-domain neighbour; all
  duplicate families are `apps/potential` handler bodies (unrelated).
- Real reuse: `run_claude`/`Launch` (all LLM legs) · `coerce_float/coerce_int` (every
  untrusted JSON field) · `SelfhealStore` + `sanitize_for_db` · `mine_session` (living
  miner extends it) · `_parse_verdict` fail-closed pattern (works JSON parsing) ·
  throwaway-DB conftest + claude shim (all tests) · seed-key idempotency (checker,
  packages, observation migration).

## Norms & safeguards
- LOGGING: every work emits `<work>_started` / `<work>_completed` / `<work>_failed`
  (INFO/WARNING) with counts; decisions get their own events (`rot_finding_recorded`,
  `package_drift_detected`, `outcome_stamped`, …). `run_id` contextvar is bound.
- ERRORS: a work failure NEVER kills the run (conductor catch-all + per-work guards,
  the `_run_retro` precedent); parsing of any LLM/JSON output is FAIL-CLOSED to "no
  result + warning". Subprocess calls: `check=False` + returncode branch, timeouts via
  `subprocess.run(timeout=…)` inside `asyncio.to_thread` (existing pattern).
  The conductor runs OUTSIDE the bot process — its error surface is structlog console +
  the run row (`status=failed`), per D22; no Telegram error topic (owner rejected).
- SECURITY: no SQL interpolation ($1 only); every DB text write through the store;
  works run with restricted `--disallowedTools`/allowed tools; prompts carry the
  third-party-data warning where foreign text is embedded.
- TYPES: new closed sets as `Literal` mirroring migration 001 CHECKs
  (`Outcome = Literal["holding", "recurred"]`, `PackageOutcome = Literal["held",
  "rolled_back"]`); new shapes = frozen dataclasses `slots=True`.
- TESTS: unit per module + conductor integration on the throwaway DB + shim; happy AND
  failure path; hypothesis where inputs are open-ended (citation scanner, stampings).
- NO new migration; no bot-DB contact; no Dishka.

## Clarify log (every ambiguity → resolution; NOTHING left open)
1. **CLAUDE.md points at the dying `process-observations.md` — but CLAUDE.md's door is
   closed.** → the standing NARROW applied-sync exception (CLAUDE.md «owner-governed»,
   retro P6 2026-07-04) authorizes "repointing a citation whose target THIS change
   moved/deleted, applied in the same change and listed in the hand-off's owner block as
   applied-sync". T10 rewrites ONLY the pointer sentences inside «Propose improvements»
   (exact text in T10); the full block rewrite stays ф5.
2. **dev-post-work / dev-hand-off / harden self-check / `/process-retro` are
   owner-governed skills.** → design §I (owner-approved 2026-07-21) explicitly mandates
   these repoints at ф4 — the design IS the explicit permission (same construction as
   D31 authorizing `owner-report.md`). Only the enumerated repoint lines change.
3. **How do sessions journal observations once the .md dies?** → new CLI
   `uv run python -m tooling.selfheal.journal` (T2) writing a `repairs` row
   (status=proposal) through the store — raw psql INSERT would bypass the D29-C2
   sanitize choke point. Open ⏳/📌 rows of the current file migrate via
   `tooling/selfheal/migrate_observations.py` (T10), seed-key idempotent.
4. **"Retro absorption INTO Python" vs the bash script.** → the script's every job is
   either replaced (pre-mine → T5 miner; lock → conductor run lock; cost read →
   `ClaudeOutcome`; report file + Telegram → dead per §H "report = DB rows only") — so
   `process_retro_weekly.sh` is DELETED and the conductor launches the retro session
   directly via `build_retro_launch` (T7). The hand-off's "log filename lockstep" gotcha
   dissolves with the indirection. `_read_retro_accounting` + its tests are removed in
   the same task (listed, not discovered).
5. **Does the LLM process-retro survive?** → yes (D1: "plus the normal process retro"),
   as a Saturday work: conductor pre-extracts a capped digest (proposal rows + metric
   medians, ids + sanitized text) into the prompt; session (read-only tools) returns a
   JSON proposals array as its `result`; conductor ingests via the store. The
   PRIVILEGED conductor never interprets the texts — it moves sanitized strings
   mechanically (C2 split: "who reads foreign text has no rights").
6. **Rot findings' probe + dedup.** → C3 requires the probe registered at trip time:
   symbol-drift → `cmd:` fact probe (grep must no longer find the dead citation, or the
   path exists again); TTL-expiry → `text:` model-opinion probe (re-verify + restamp).
   An artifact with ANY open repair row is skipped (M2 lease). Seed keys:
   `checker-drift-<path>-<sha1(missing)[:8]>`, `checker-ttl-<path>-<verified_at date>`
   — re-detection is idempotent; a re-verified passport changes the key legitimately.
7. **TTL when the passport is absent.** → TTL applies only to artifacts WITH
   `verified_at` (rot = "passport older than its rot clock"); unpassported artifacts are
   counted into a `passport_missing` metric (their passportization is ф6's whole job).
   Defaults when `rot_ttl_days` NULL: fast=30, medium=90, slow=180 days, no
   rot_speed → symbol-drift only (engineering defaults — Owner report 🟡).
8. **Package auto-apply while doors are closed / trial not run.** → the lane exists in
   code but requires `state.doors == "open"` (D27.2); until then every drift lands as an
   owner-review proposal row. Rollback = best-effort re-install of the recorded prior
   sha, else `claude plugin disable` + proposal row (D23's auto-rollback, bounded).
9. **Marketplace drift check.** → per-clone fail-soft: `git fetch origin` then
   `rev-list --count HEAD..origin/HEAD`, falling back to `origin/main`/`origin/master`;
   a clone with no upstream (probed: claude-plugins-official) logs a warning and
   reports drift=None. Never fails the run.
10. **Self-recursion filter identity (D20-9).** → exclude: session ids recorded in
    `runs.session_id` + `runs.meta` work session ids + `repairs.meta` fixer/verifier
    session ids, AND record dirs matching `*selfheal-fixer*`; the miner also never
    reads `tooling/selfheal/backups/records/` (the archive).
11. **Resume-by-session-id (ф3 residual).** → scope = PERSISTENCE, not auto-resume:
    every work/fixer/verifier session id lands in the DB (`runs.meta.<work>_session_id`,
    `repairs.meta.fixer_session_id`/`verifier_session_id`) so the owner (or a later
    phase) can `claude -p -r <id>`. Auto-resume is rejected here: it doubles spend on
    the same failure and the design's survivability stance is the honest remainder
    (D22.5) — recorded for the Owner report 🟡.
12. **Schema needs.** → NO new migration: package/memory rows fit `artifacts`
    (kind CHECK already lists `package`/`memory`); `package_updates`, `repairs.outcome`,
    `state` all exist (001_init.sql read in full). `artifacts.path` for packages uses
    the synthetic stable key `package:<plugin-id>` / `package:claude-code-cli`
    (unique-indexed; not a file path by design — subject carries the human name).
13. **Works spend cap.** → engineering per-work `--max-budget-usd` caps appended to
    `EngineLimits` engineering section: retro 8.0, mock-sync 3.0, checkup 2.0 USD
    (probe-proven flag). Owner numbers untouched; Owner report 🟡.
14. **`/checkup` headless.** → dispatched as `claude -p "/checkup …report-only…"`
    (command expansion verified); read-only tools; its findings (unused artifacts) are
    the SECOND unused-signal → metrics rows `name='checkup_unused'` ONLY (no direct
    proposals from this leg — the retro/ф6+ consumes both signals; D23 two-step
    deletion stays owner-gated).
15. **Records archive home.** → `tooling/selfheal/backups/records/<session_id>.jsonl`
    (backups/ already gitignored — `.gitignore:45`); dumps `backups/selfheal-<date>.sql.gz`
    keep newest 8 (engineering default — Owner report 🟡).
16. **Timer.** → repo unit == installed unit, already 03:00 Kyiv + conductor ExecStart
    (probed) — T9 carries a VERIFY step only (evidence: diff + `systemctl list-timers`),
    no rewiring. `TimeoutStartSec=12600` (3.5h) still exceeds the 3h wall clock + works.
17. **Where do mock-sync findings go?** → proposal rows (`found_by=checker`,
    `repair_class=mock_drift`, provenance own_session) + `metrics` count; NEVER direct
    edits from the Saturday agent (report-only unattended mode; the design's "small →
    fixer via the normal pipeline" happens through the queue once doors open).

## Task graph (dependency order; [P] = independent of its neighbours)
T1 store/model plumbing → T2 [P] journal CLI → T3 [P] rot checker → T4 [P] packages →
T5 [P] miner → T6 [P] deterministic retro → T7 works launchers + conductor absorption
(needs T1; T5/T6 wired here) → T8 [P] archive + dump → T9 conductor wiring + integration
(needs T3–T8) → T10 file deaths + repoints + guard (needs T2; migration script) →
T11 [P] mypy debt → T12 spec (needs T1–T10 shipped) → T13 final verify + hand-off.

---

### Task 1: Store + model plumbing (foundation)
**Files:** Modify `tooling/selfheal/store.py`, `tests/tooling/selfheal/test_store.py`.
**Interfaces — produces:**
```python
Outcome = Literal["holding", "recurred"]            # mirrors 001 CHECK
PackageOutcome = Literal["held", "rolled_back"]     # mirrors 001 CHECK
class SelfhealStore:
    async def stamp_outcome(self, repair_id: int, outcome: Outcome) -> None: ...
    async def merge_repair_meta(
        self, repair_id: int, meta: dict[str, object]) -> None: ...
    async def merge_run_meta(self, run_id: int, meta: dict[str, object]) -> None: ...
    async def touch_artifact_usage(
        self, path: str, *, invocations_add: int, last_used_at: datetime) -> None: ...
    async def record_package_update(
        self, *, package: str, from_version: str | None, to_version: str | None,
        from_sha: str | None, to_sha: str | None, verified_by: str | None,
        outcome: PackageOutcome | None, run_id: int | None,
        meta: dict[str, object]) -> int: ...
```
All writes sanitize string values (`_clean`/`_clean_meta`); meta merges use
`meta = meta || $2` (the `finish_run` precedent).
- [ ] Step 1 — failing tests (append to `test_store.py`):
```python
async def test_stamp_outcome_sets_holding(selfheal_pool):
    await run_selfheal_migrations(selfheal_pool)
    store = SelfhealStore(selfheal_pool)
    rid = await store.insert_repair_seed(_seed("t1-outcome"))
    await store.stamp_outcome(rid, "holding")
    row = await selfheal_pool.fetchrow(
        "SELECT outcome, updated_at FROM repairs WHERE id = $1", rid)
    assert row["outcome"] == "holding"

async def test_merge_repair_meta_preserves_existing_keys(selfheal_pool):
    ...  # insert seed (meta carries seed_key) -> merge {"fixer_session_id": "s1"}
    # assert BOTH seed_key and fixer_session_id present

async def test_touch_artifact_usage_increments(selfheal_pool):
    ...  # upsert artifact -> touch twice (2 then 3) -> invocations == 5,
    # last_used_at == the newer stamp

async def test_record_package_update_row(selfheal_pool):
    ...  # record held update -> fetchrow package_updates: package/from/to/outcome match
```
- [ ] Step 2 — run: `pytest tests/tooling/selfheal/test_store.py -q` → FAIL
  (`AttributeError: stamp_outcome`).
- [ ] Step 3 — implement the five methods + the two Literals in `store.py`
  (SQL: `UPDATE repairs SET outcome=$2, updated_at=now() WHERE id=$1`;
  `UPDATE repairs SET meta = meta || $2, updated_at=now() WHERE id=$1`;
  `UPDATE runs SET meta = meta || $2 WHERE id=$1`;
  `UPDATE artifacts SET invocations = invocations + $2, last_used_at =
  GREATEST(coalesce(last_used_at, $3), $3) WHERE path = $1 AND invalid_at IS NULL`;
  `INSERT INTO package_updates (…) VALUES (…) RETURNING id`).
- [ ] Step 4 — run same command → PASS. `pytest tests/tooling/selfheal/ -q` → green.
- [ ] Step 5 — commit: `git add -A tooling/selfheal/store.py tests/tooling/selfheal/ &&
  git commit -m "feat(selfheal f4): store plumbing - outcome stamps, meta merges, usage counters, package updates"`
**DoD:** five methods live, sanitized, tested happy+idempotent paths.
**Risk/rollback:** additive only; revert = one commit.

### Task 2: Journal CLI — the sessions' observation writer
**Files:** Create `tooling/selfheal/journal.py`, `tests/tooling/selfheal/test_journal.py`.
**Interfaces — produces:** `build_seed(trigger, evidence, artifact, repair_class) ->
RepairSeed` (pure) + `async journal(pool, seed) -> int | None` + `__main__` argparse:
`uv run python -m tooling.selfheal.journal --trigger owner-correction
--evidence "..." [--artifact <path>] [--class <slug>]`.
Seed: `found_by=SELF_REVIEW`, `status=PROPOSAL`, `repair_class=<--class or trigger>`,
`seed_key=f"obs-{sha1(trigger + evidence).hexdigest()[:12]}"` (dup → prints
`duplicate observation - already journaled`, exit 0).
Triggers = the 9 accumulator triggers as a `Literal`/choices tuple
(rule-unclear, rule-gap, rule-conflict, gate-friction, third-repeat, plan-blindspot,
owner-correction, doc-miss, out-of-scope-idea).
- [ ] Step 1 — failing tests:
```python
def test_build_seed_shapes_proposal_row():
    seed = build_seed(trigger="rule-gap", evidence="X had no rule",
                      artifact=".claude/rules/x.md", repair_class=None)
    assert seed.status is RepairStatus.PROPOSAL
    assert seed.found_by is FoundBy.SELF_REVIEW
    assert seed.repair_class == "rule-gap"
    assert seed.seed_key.startswith("obs-")

async def test_journal_is_idempotent(selfheal_pool):
    ...  # migrations -> journal twice with same args -> first returns id,
    # second returns None; one row in DB
```
- [ ] Step 2 — run → FAIL (ImportError). Step 3 — implement (argparse main mirrors
  `seed_repairs._main`: setup_logging, `open_selfheal_pool`, migrations, print id).
- [ ] Step 4 — PASS + suite green. Step 5 — commit
  `feat(selfheal f4): journal CLI - sessions write observations to the DB`.
**DoD:** `uv run python -m tooling.selfheal.journal --trigger rule-gap --evidence "probe"`
against the live DB inserts a proposal row (manual smoke allowed, then delete the row —
or use `--help` for the no-DB smoke).
**Risk:** none (additive; the .md keeps working until T10).

### Task 3: Rot checker (age + TTL + symbol-drift, 14-day grace)
**Files:** Create `tooling/selfheal/checker.py`, `tests/tooling/selfheal/test_checker.py`.
**Interfaces — produces:**
```python
@dataclass(frozen=True, slots=True)
class RotFinding:
    artifact_id: int; path: str
    reason: Literal["ttl_expired", "symbol_drift"]
    detail: str; probe: str; seed_key: str
DEFAULT_TTL_DAYS = {"fast": 30, "medium": 90, "slow": 180}
GRACE_DAYS = 14
def cited_paths(text: str) -> tuple[str, ...]: ...      # regex, dedup, sorted
def scan_artifact(row: ArtifactRow, repo_root: Path, today: date)
    -> tuple[RotFinding, ...]: ...                       # pure
async def run_checker(pool, store, *, repo_root: Path, run_id: int,
    today: date) -> CheckerSummary: ...
@dataclass(frozen=True, slots=True)
class CheckerSummary:
    findings: int; skipped_leased: int; passport_missing: int
```
Mechanics: read live artifacts (`invalid_at IS NULL`, kind NOT IN ('package','memory'))
+ the set of artifact_ids with an open repair (lease skip, Clarify 6). Grace: skip when
`valid_from` < 14 days old. Symbol-drift: for repo files only — regex
`r"(?:\.claude|ai|apps|libs|tests|tooling|scripts|docs|db)/[\w./-]+\.(?:py|md|sh|sql|json|toml|yaml)"`
over the artifact text (file, or `SKILL.md` for skill dirs); a cited path missing on
disk → finding with fact probe
`cmd: test -e '<missing>' || ! grep -qF '<missing>' '<artifact>'`. TTL: only when
`verified_at` set (Clarify 7); expired → model-opinion probe
`text: passport of <path> expired (verified <date>, ttl <n>d): re-verify against its
truth sources and restamp verified_version/verified_at`. Findings → repairs rows
(`found_by=CHECKER`, `status=OPEN`, seed keys per Clarify 6) + metrics
(`scope='artifact'`, `name='rot_score'`, value = age_days/ttl_days) +
one `name='passport_missing'` count metric.
- [ ] Step 1 — failing tests (primary set):
```python
def test_cited_paths_finds_repo_citations():
    text = "see tooling/selfheal/store.py and .claude/rules/x.md, not http://a/b.py"
    assert cited_paths(text) == (".claude/rules/x.md", "tooling/selfheal/store.py")

def test_scan_flags_missing_citation_with_fact_probe(tmp_path): ...
    # artifact file citing a nonexistent path -> 1 finding, reason symbol_drift,
    # probe startswith "cmd: test -e"

def test_scan_respects_newborn_grace(tmp_path): ...       # valid_from = today-3d -> ()
def test_scan_ttl_expired_only_with_passport(tmp_path): ...
    # verified_at=today-100d rot_speed=medium(90) -> ttl finding; verified_at=None -> none
async def test_run_checker_skips_leased_artifacts(selfheal_pool): ...
    # artifact with an open repair row -> no new row; summary.skipped_leased == 1
async def test_run_checker_is_idempotent(selfheal_pool): ...
    # run twice -> second run inserts 0 (seed_key duplicate)
```
plus hypothesis: `cited_paths` never raises and returns sorted unique tuples for
arbitrary text (`st.text()`, max_examples=50).
- [ ] Step 2 — FAIL (ImportError). Step 3 — implement (pure scan + async runner; reads
  via pool, writes via store; events `checker_started/rot_finding_recorded/
  checker_completed`). Step 4 — PASS + suite. Step 5 — commit
  `feat(selfheal f4): rot checker - ttl + symbol drift with grace and leases`.
**DoD:** against the LIVE db (read-only dry run flag not needed — Saturday-only), unit
summary numbers reproducible; no finding for artifacts younger than 14 days.
**Risk:** false-positive citations (regex over prose) → probe shape makes the repair
trivially closable; class `rot_*` is veto-pattern visible.

### Task 4: Package + memory mechanism (D23; CLI row; kind=memory)
**Files:** Create `tooling/selfheal/packages.py`,
`tests/tooling/selfheal/test_packages.py`.
**Interfaces — produces:**
```python
@dataclass(frozen=True, slots=True)
class PluginInfo:
    plugin_id: str; version: str; install_path: str
    git_sha: str | None; scope: str
def read_installed_plugins(path: Path) -> tuple[PluginInfo, ...]  # version-2 JSON
def cli_version(claude_bin: str) -> str | None                    # "2.1.217"
def memory_files(projects_dir: Path) -> tuple[Path, ...]          # */memory/*.md
def marketplace_drift(clone: Path) -> int | None                  # None = unknowable
async def refresh_package_registry(pool, store, *, plugins_dir: Path,
    projects_dir: Path, claude_bin: str, run_id: int) -> PackagesSummary
async def propose_updates(pool, store, *, plugins_dir: Path, run_id: int,
    doors: str, claude_bin: str) -> PackagesSummary
```
Registry rows (kind=PACKAGE): `path="package:"+plugin_id`, subject=plugin name,
`verified_version=version`, meta={install_path, git_sha, scope}; the CLI itself:
`path="package:claude-code-cli"`, verified_version from `cli_version` (None → row kept,
warning). Memory rows (kind=MEMORY): path=absolute file path, world=DEV,
category="memory", rot fast. Drift (Clarify 9) → proposal repair rows
(`seed_key=f"pkg-{plugin_id}-{drift}"`, class `package_stale`, artifact_path =
the package row's path) + `package_drift_detected` events. AUTO-APPLY lane
(`maybe_auto_update`): only `doors == "open"` AND scope-official marketplace
(`claude-plugins-official`) AND drift>0 — run `claude plugin update <id>`, smoke =
`claude plugin validate <install_path> --strict` exit 0; red → best-effort rollback
(Clarify 8) + `record_package_update(outcome="rolled_back")`; green →
`outcome="held"`. Every subprocess `check=False`, timeout 120s, fail-soft.
- [ ] Step 1 — failing tests: `read_installed_plugins` parses the probed v2 shape
  (fixture JSON verbatim from the live probe incl. `gitCommitSha`); malformed file →
  `()` + warning; `cli_version` parses `"2.1.217 (Claude Code)"` → `"2.1.217"`, shim
  `error` mode → None; `memory_files` finds `a/memory/x.md`, ignores `a/notmemory/`;
  `marketplace_drift` on a tmp git repo without upstream → None;
  `refresh_package_registry` on the throwaway DB writes kind=package + memory rows
  (assert paths + verified_version); `propose_updates` with doors="closed" and a fake
  drift → proposal row, NO update subprocess (sentinel file untouched);
  auto-apply with doors="open" + shim `ok` → `package_updates` row outcome held.
  Reuse `claude_shim` where the binary is invoked (extend the shim with a
  `plugin`-subcommand branch: `[ "$1" = plugin ] && exit 0` before the json-schema
  loop; `--version` branch prints `2.1.217 (Claude Code)`).
- [ ] Step 2 — FAIL. Step 3 — implement. Step 4 — PASS + suite. Step 5 — commit
  `feat(selfheal f4): package mechanism - registry rows, drift proposals, doors-gated auto-apply`.
**DoD:** live smoke `uv run python -c` calling `read_installed_plugins(Path.home()/
".claude/plugins/installed_plugins.json")` prints ≥10 plugins; registry refresh on the
LIVE db adds `package:*` + memory rows (run once, evidence in ledger).
**Risk:** auto-apply path — dormant behind doors; rollback best-effort with the
disable fallback; every branch tested via shim.

### Task 5: Living miner (window mining, self-recursion filters, usage counters)
**Files:** Modify `tooling/selfheal/miner.py`, create
`tests/tooling/selfheal/test_miner_window.py`.
**Interfaces — produces:**
```python
def iter_window_records(project_dirs: Sequence[Path], *, since: datetime,
    exclude_dirs: tuple[str, ...] = ("selfheal-fixer",)) -> Iterator[Path]
async def mine_window(pool, store, *, project_dirs: Sequence[Path],
    since: datetime, run_id: int) -> MinerSummary   # sessions, rows, skipped_own
def lookup_queries(record: dict[str, object]) -> Iterator[str]  # WebSearch/WebFetch
@dataclass(frozen=True, slots=True)
class MinerSummary:
    sessions: int; rows: int; skipped_own: int; repeated_lookups: int
```
Mechanics: files with mtime ≥ since (8-day window default computed by the caller) in
`default_project_dirs()` dirs, excluding dir names containing any `exclude_dirs`
substring. Self-recursion (Clarify 10): collect the exclusion id set from
`runs.session_id` + `runs.meta` `*_session_id` values + `repairs.meta`
`fixer_session_id`/`verifier_session_id`; skip a mined session whose `session_id` is in
it (count `skipped_own`). Dedup: skip session_ids already in metrics
(`SELECT DISTINCT meta->>'session_id' FROM metrics WHERE meta->>'source' IN
('backfill','miner')`). Writes: the same 3 stage metrics + `skill_run` rows as
`backfill._write_session` (extract the shared writer into
`miner.write_session_metrics(store, stats, project_dir, source)` and REUSE it from
backfill — one writer, two sources). Usage counters: for each `skill_runs` name,
resolve artifact path (`.claude/skills/<name>` if dir exists, else
`str(home_skills/<name>)` if exists, else skip) → `store.touch_artifact_usage`.
Repeated lookups (KNOWLEDGE HOLE, D19): normalize WebSearch `query`/WebFetch `url`
tool_use inputs (lower, collapse whitespace); EXCLUDE official-doc hosts
(`code.claude.com`, `docs.anthropic.com`, `context7`, `platform.openai.com`); a value
seen in ≥3 distinct sessions this window → one metric
(`scope='estate'`, `name='repeated_lookup'`, value=count, meta={"query": …}).
- [ ] Step 1 — failing tests: window iterator honors since/exclude (tmp dirs with
  touched mtimes); `mine_window` on throwaway DB with 2 fixture records (one normal,
  one whose session_id is planted into `runs.session_id`) → sessions==1,
  skipped_own==1; re-run → 0 new rows (dedup); usage counter incremented for a
  fixture Skill invocation matching a real `.claude/skills/dry` path (create fake
  record referencing `dry`); `lookup_queries` extracts WebSearch query and skips
  context7 URLs; repeated-lookup metric appears only at ≥3 sessions.
  Backfill regression: `pytest tests/tooling/selfheal/test_miner.py
  tests/tooling/selfheal/ -q` stays green after the writer extraction.
- [ ] Step 2 — FAIL. Step 3 — implement. Step 4 — PASS + suite. Step 5 — commit
  `feat(selfheal f4): living miner - window mining, self-recursion filters, usage counters, repeated lookups`.
**DoD:** metrics rows carry `meta.source='miner'`; a session mined twice writes once.
**Risk:** record-shape drift → `mine_session` already tolerates malformed lines;
filters fail-open to skipping (never crash the run).

### Task 6: Deterministic retro (outcome stamps, auto-holding, veto demotion)
**Files:** Create `tooling/selfheal/retro.py`, `tests/tooling/selfheal/test_retro.py`.
**Interfaces — produces:**
```python
HOLDING_DAYS = 30
def revert_landed(repo_root: Path, repair_id: int) -> bool
    # git log --fixed-strings --grep='Revert "fix(selfheal repair <id>' -n 1 non-empty
async def stamp_outcomes(pool, store, *, repo_root: Path, now: datetime)
    -> RetroSummary
async def demote_veto_patterns(pool, store) -> tuple[str, ...]
@dataclass(frozen=True, slots=True)
class RetroSummary:
    holding: int; recurred: int; veto_demotions: int
```
Rules (Clarify + D20-6/D7): candidates = `status='fixed' AND outcome IS NULL`.
`recurred` when `revert_landed()` OR a newer row exists with the same
`artifact_id` AND `repair_class` AND `found_at > candidate.updated_at`.
`holding` when not recurred AND `now - updated_at >= 30 days`. Else untouched.
Veto demotion: classes with `count(*) FILTER (WHERE status='reverted') >= 2` →
one proposal row per class (`seed_key=f"veto-demote-{class}"`, class
`rule_demotion_proposal`, evidence naming the reverted repair ids; owner button until
the rules door opens — the row TEXT says exactly that).
- [ ] Step 1 — failing tests: fixed row updated 31 days ago, no recurrence → holding;
  fixed 5 days ago → untouched; fixed row + newer open row same artifact+class →
  recurred (regardless of age); `revert_landed` true on a tmp git repo containing a
  `Revert "fix(selfheal repair 7): x"` commit, false otherwise; veto demotion fires at
  2 reverted rows of one class, idempotent on rerun (seed_key), silent at 1.
  Time control: pass `now` explicitly (no clock patching needed — the module takes
  `now` as a parameter; the conductor passes `datetime.now(UTC)`, timezone rule
  respected: machine-facing UTC per `timezone.md` selfheal row).
- [ ] Step 2 — FAIL. Step 3 — implement. Step 4 — PASS + suite. Step 5 — commit
  `feat(selfheal f4): deterministic retro - outcome stamps, 30-day auto-holding, veto demotions`.
**DoD:** stamps are pure SQL+git facts; reruns idempotent.
**Risk:** revert-grep misses a hand-written revert message → recurrence still caught
by the same-artifact rule; accepted residual (noted in spec).

### Task 7: Works launchers + retro absorption into the conductor
**Files:** Modify `tooling/selfheal/engine/launchers.py`,
`tooling/selfheal/engine/limits.py`, `tooling/selfheal/engine/conductor.py`;
DELETE `tooling/selfheal/scripts/process_retro_weekly.sh`; modify
`tests/tooling/selfheal/engine/test_launchers.py`, `test_conductor.py`,
`test_limits.py`.
**Interfaces — produces:**
```python
# limits.py — engineering defaults section ONLY:
retro_budget_usd: float = 8.0
mock_sync_budget_usd: float = 3.0
checkup_budget_usd: float = 2.0
# launchers.py:
RETRO_MODEL = "claude-opus-4-8"; WORKS_MODEL = "sonnet"
def build_retro_launch(digest: str, *, repo_root: Path, limits: EngineLimits) -> Launch
def build_mock_sync_launch(*, repo_root: Path, limits: EngineLimits) -> Launch
def build_checkup_launch(*, repo_root: Path, limits: EngineLimits) -> Launch
def parse_json_result(result_text: str) -> list[dict[str, object]]  # fail-closed []
# conductor.py:
async def _run_works(config, store, pool, run_id, tally) -> None
def build_retro_digest(rows: Sequence[Record], metrics: Sequence[Record]) -> str
```
Launch shapes: `-p "<prompt>" --output-format json --model <m> --max-turns 150
--max-budget-usd <cap> --allowedTools <read-only set>` with cwd=repo_root.
Retro allowed tools = the old script's read set minus Edit/Write
(`"Skill" "Read" "Glob" "Grep" "TodoWrite" "Bash(git log:*)" "Bash(git diff:*)"
"Bash(git show:*)" "Bash(git status:*)" "Bash(ls:*)" "Bash(date:*)"`); prompt =
`/process-retro UNATTENDED DB-era run` + the numbered contract: proposals-only, NO file
writes, NO commits, inputs = the digest below (observation rows: id · class · sanitized
evidence, capped 50 rows × 500 chars each + stage-median lines), output = ONLY a JSON
array `[{"title","dimension","evidence_ids","proposal"}]` as the final result text +
the third-party-data warning line (launchers `_THIRD_PARTY_WARNING` reused).
Mock-sync prompt = `/mock-sync UNATTENDED report-only` + JSON-array contract
(`[{"kind","detail","file"}]`, no fixes); checkup prompt = `/checkup` report-only +
JSON contract (`[{"artifact","signal"}]`). Digest builder truncates honestly
(`… and N more rows` line). Conductor `_run_works` replaces `_run_retro` +
`_read_retro_accounting`: per work — `run_claude` → charge
`tally.works` (NEW fields `works_cost_usd`/`works_tokens` REPLACING
`retro_cost_usd`/`retro_tokens` as the on-top accounting; `meta.retro_cost_usd` is
still written for the retro leg for continuity, plus `meta.works_cost_usd`) → parse →
ingest: retro proposals → `insert_repair_seed(status=PROPOSAL, found_by=SELF_REVIEW,
class="retro_proposal", seed_key=f"retro-{run_id}-{n}")`; mock-sync →
class `mock_drift`, seed `mocksync-{run_id}-{n}`; checkup → metrics
`name='checkup_unused'` rows (Clarify 14). Session ids → `merge_run_meta`
(`retro_session_id` etc., Clarify 11); fixer/verifier ids → `merge_repair_meta` in
`_attempt_repair`/`_verify_and_land` (one line each). Works failures degrade exactly
like `_run_retro` did (warning + continue). `RunSummary.retro_cost_usd` renamed
`works_cost_usd` (console print updated); `ConductorConfig.skip_retro` renamed
`skip_works` and the `--skip-retro` CLI flag renamed `--skip-works` (argparse choices
unchanged otherwise) — `test_conductor.py` uses `skip_retro` at 4 sites (lines ~70,
~290, ~327, ~354), all renamed in the same step.
- [ ] Step 1 — adapt/extend tests FIRST:
  - `test_launchers.py`: retro launch carries `--model claude-opus-4-8`,
    `--max-budget-usd 8.00`, read-only tool set, NO `--disallowedTools`; digest text
    embedded; `parse_json_result('[{"a":1}]') == [{"a": 1}]`,
    `parse_json_result('garbage') == []`, non-list JSON → `[]`.
  - `test_conductor.py`: REWRITE `test_retro_cost_is_recorded_but_never_eats_the_
    repair_budget` + `test_missing_retro_log_records_zero_and_never_fails_the_run` +
    `test_hung_retro_times_out_without_failing_the_run` against the new leg: shim `ok`
    with `CLAUDE_SHIM_COST=4.68` and `CLAUDE_SHIM_RESULT='[]'` → run row
    `meta.works_cost_usd == pytest.approx(4.68 * 3)` (three works) while the repair
    budget is untouched; shim `garbage` → run completes, 0 proposals; shim `hang` with
    `CLAUDE_SHIM_HANG_S=3673` + retro_timeout_s=1 → run completes (timeout absorbed).
    NEW: `test_retro_proposals_land_as_proposal_rows` (shim result = a 1-element JSON
    array → one repairs row status proposal, class retro_proposal);
    `test_work_session_ids_recorded_in_run_meta`.
  - `test_limits.py`: the three new engineering defaults exist and owner numbers
    unchanged (extend the pin list).
  RED proof: these fixtures fail against current code (renamed fields/functions —
  AttributeError), the ImportError-exemption class.
- [ ] Step 2 — run `pytest tests/tooling/selfheal/engine/ -q` → FAIL as predicted.
- [ ] Step 3 — implement; `git rm tooling/selfheal/scripts/process_retro_weekly.sh`
  (its only live references: conductor `_RETRO_SCRIPT` — removed here — and
  `.claude/commands/process-retro.md` line 1 — repointed in T10; grep proof in T10).
- [ ] Step 4 — PASS + full suite. Step 5 — commit
  `feat(selfheal f4): works absorbed into python - retro/mock-sync/checkup legs, split accounting kept, bash script dies`.
**DoD:** conductor with shim runs all three works, records spend on top, repair loop
untouched; no `subprocess bash` retro path remains (`grep -rn process_retro_weekly
tooling/ tests/` → empty).
**Risk:** the LOCKED split-accounting wording mentions the json file read — the plan's
Global constraints record the mechanism swap explicitly; Owner report 🟡 restates it.

### Task 8: Records archive + DB dump
**Files:** Create `tooling/selfheal/archive.py`,
`tests/tooling/selfheal/test_archive.py`.
**Interfaces — produces:**
```python
async def archive_open_repair_records(pool, store, *, projects_dir: Path,
    backups_dir: Path) -> int      # copied count
def dump_selfheal_db(*, backups_dir: Path, database: str = "selfheal",
    now: datetime) -> Path | None  # fail-soft
def prune_dumps(backups_dir: Path, *, keep: int = 8) -> int
```
Archive: rows `status IN ('open','waiting','proposal')` whose
`source_session ->> 'transcript_path'` is set; copy to
`backups_dir/records/<session_id>.jsonl` when absent; `merge_repair_meta`
`{"archived_path": …}`; missing source file → warning, skip (the 30-day
`cleanupPeriodDays` race is exactly why we copy). Dump: `pg_dump -d selfheal`
piped through `gzip` to `backups/selfheal-<YYYY-MM-DD>.sql.gz` (subprocess, 300s
timeout, fail-soft None + warning). Prune keeps newest `keep` by name.
- [ ] Step 1 — failing tests: archive copies a tmp transcript + stamps meta; second
  run copies 0; missing file → 0 + no raise; dump against the throwaway DB
  (`database=_FRESH_DB`, dsn host from `DATABASE_TEST_ADMIN_URL`) produces a
  nonempty .gz; failure path (bad database name) → None; prune keeps newest 8 of 10.
  (pg_dump against :5433 needs the container creds — reuse the conftest DSN parsing;
  if `pg_dump` binary version rejects the container, fall back to asserting the
  COMMAND construction via a `fake pg_dump` on PATH-in-tmp — decide at Execute, both
  paths sketched here so nothing is invented.)
- [ ] Step 2 — FAIL. Step 3 — implement. Step 4 — PASS + suite. Step 5 — commit
  `feat(selfheal f4): records archive + weekly DB dump with retention`.
**DoD:** backups/ stays gitignored (guard test exists — `.gitignore:45`); reruns
idempotent.

### Task 9: Conductor wiring + integration + timer verification
**Files:** Modify `tooling/selfheal/engine/conductor.py`,
`tests/tooling/selfheal/engine/test_conductor.py`.
**Order in `_run_workload` (D22 §3):** estate refresh (unchanged) → package/memory
registry refresh + drift proposals (T4) → rot checker (T3) → living miner (T5,
window = 8 days) → works (T7: retro → mock-sync → checkup) → deterministic retro
stamps + veto demotions (T6) → doors/claim gates → decoys → repair loop (all
unchanged). In `_run_with_pool`'s close-out (AFTER `finish_run`, so a failure here
never corrupts the run row; BEFORE the summary return): records archive + DB dump +
`prune_dumps`, each in its own try/except-warning. Each work step honors
`config.skip_works` where LLM spend is involved; deterministic steps always run.
`ConductorConfig` gains `backups_dir: Path = _REPO_ROOT / "tooling/selfheal/backups"`,
`projects_dir: Path = Path.home() / ".claude" / "projects"`,
`plugins_dir: Path = Path.home() / ".claude" / "plugins"` (test injection points).
- [ ] Step 1 — integration tests (throwaway DB + shim): a full
  `run_conductor` with doors closed executes checker+packages+miner+stamps (assert:
  rot finding row exists for a planted stale artifact; package rows exist; run row
  closes `completed` with `meta.works_cost_usd`); with doors open + decoy + repair —
  the EXISTING green-path test still passes unchanged (regression pin); a crashing
  checker (monkeypatched to raise) → run row `failed` BUT dump/archive still executed
  and decoys still evaluated (extend
  `test_decoys_are_evaluated_even_when_the_run_times_out` family).
- [ ] Step 2 — FAIL. Step 3 — wire. Step 4 — PASS + FULL `pytest tests/` green.
- [ ] Step 5 — TIMER VERIFY (no rewiring, Clarify 16): record into the ledger the
  evidence `diff tooling/selfheal/systemd/selfheal-saturday.timer
  /etc/systemd/system/selfheal-saturday.timer` (empty) + same for .service +
  `systemctl list-timers | grep selfheal`.
- [ ] Step 6 — commit
  `feat(selfheal f4): conductor runs the full saturday bundle - checker, packages, miner, works, stamps, archive, dump`.
**DoD:** one command (`uv run python -m tooling.selfheal.engine.conductor --run-type
manual --skip-works`) performs a live no-LLM Saturday pass end to end (run row +
checker/package/miner effects visible via psql) — execute once as the task's live
smoke, evidence in the ledger.
**Risk:** run-row invariants — pinned by existing tests; close-out additions sit
outside the finally that owns `finish_run`.

### Task 10: File deaths + repoints + zero-broken-links guard
**Files:** Create `tooling/selfheal/migrate_observations.py`,
`tests/tooling/selfheal/test_migrate_observations.py`; modify
`tests/test_selfheal_guards.py`, `.claude/commands/process-retro.md`,
`.claude/skills/dev-post-work/SKILL.md` (line ~58),
`.claude/skills/dev-hand-off/SKILL.md` (lines ~73-75, ~117),
`.claude/skills/harden-skill/self-check.md` (line ~86),
`tooling/dry/probe/kpi.py` (line ~101), `CLAUDE.md` («Propose improvements» pointer,
applied-sync — Clarify 1), plus two PROVENANCE-docstring scrubs so the new guard stays
green: `tooling/selfheal/miner.py` line ~3 (names `others/retro_speed_mine.py` — reword
to "the proven ф1 retro miner, git log") and `tooling/selfheal/seed_repairs.py` line ~7
(names `retro-reports/2026-07-18.md` — reword to "the 2026-07-18 retro report, deleted
at ф4, git log is the archive"); DELETE `docs/development/process-observations.md`,
`docs/development/retro-reports/` (dir), `docs/development/skill-scoreboard.md`,
`others/retro_speed_mine.py` + stale `others/retro/*` stats files (untracked).
- [ ] Step 1 — migration: `migrate_observations.py` parses the CURRENT
  `## Log` table (row shape `| <status> | date | phase | trigger | text | resolution |`),
  takes ⏳/📌 rows only, seeds proposals
  (`seed_key=f"obs-md-{date}-{n}"`, class=trigger slug, evidence = the row text
  verbatim, meta={"seen": n} for 📌) — test on a fixture table (3 rows: ⏳, 📌, ✅ →
  2 rows inserted, rerun inserts 0). Run it ONCE against the live DB (evidence:
  inserted count in ledger) BEFORE the file deletion in this same task.
- [ ] Step 2 — zero-broken-links drift-lock (extend `tests/test_selfheal_guards.py`):
```python
_DEAD = ("process-observations.md", "retro-reports", "skill-scoreboard.md",
         "retro_speed_mine.py", "process_retro_weekly.sh")
def test_no_references_to_dead_accumulators() -> None:
    # scan CLAUDE.md, .claude/**, tooling/**, scripts/**, tests/** (this file
    # excluded), db/**; docs/development/** is EXEMPT (ephemeral cycle artifacts)
    ...
```
  Run → FAIL (live references) — this is the task's RED proof (a real red fixture
  against existing state).
- [ ] Step 3 — repoints (exact replacements):
  - `/process-retro` command: inputs 1/3/8/8b → "observation proposal rows in the
    selfheal DB (`SELECT id, repair_class, red_evidence FROM repairs WHERE
    status='proposal' …`)"; unattended output → "return the ranked proposals as a
    JSON array (the conductor ingests them as DB rows)"; interactive report source →
    "one SELECT over repairs/runs (see docs/system/tooling/selfheal.md)"; scoreboard
    step 8b → DELETED (metrics carry it); report lifecycle §9 → DB rows, no files;
    line 1 script pointer → `tooling/selfheal/engine/conductor.py`.
  - `dev-post-work` step 3: "a miss also gets a process-observations row" → "a miss is
    journaled: `uv run python -m tooling.selfheal.journal --trigger plan-blindspot …`".
  - `dev-hand-off`: lines 73-75 + checklist item 5 → "State how many observations this
    session journaled to the selfheal DB (`tooling/selfheal/journal.py`); an honest
    zero is stated".
  - `harden-skill/self-check.md` line 86: journal line → "journal row via
    `uv run python -m tooling.selfheal.journal` / selfheal DB".
  - `kpi.py` reminder string → "reminder: journal the probe-miss now: uv run python -m
    tooling.selfheal.journal --trigger plan-blindspot --evidence '<pair>'".
  - `CLAUDE.md` applied-sync (minimal pointer swap, block structure kept): the two
    sentences naming `docs/development/process-observations.md` + "format + triggers
    live in that file" become "journal ONE observation row to the selfheal DB THE
    MOMENT you notice it (`uv run python -m tooling.selfheal.journal --trigger <t>
    --evidence "…"`; triggers listed in `--help`)"; "Weekly `/process-retro` turns the
    accumulator into evidence-backed proposals" → "The Saturday run turns journaled
    observations into evidence-backed proposals (report = DB rows)". Listed in the
    hand-off «⚠️ Owner — proposals» as applied-sync.
- [ ] Step 4 — deletions (`git rm` the two tracked files + retro-reports dir;
  plain `rm` for the untracked others/ pieces), citation sweep evidence per file
  (`grep -rn "<name>" .claude/ docs/ tooling/ tests/ CLAUDE.md` → only allowed hits:
  ephemeral docs/development/plans + this plan + ledger + handoff), guard test → PASS.
- [ ] Step 5 — full suite green; commit
  `feat(selfheal f4): file accumulators die into the DB - journal repoints + zero-broken-links guard (design SI, applied-sync CLAUDE.md pointer)`.
**DoD:** guard test green; open observations queryable:
`psql -d selfheal -c "SELECT count(*) FROM repairs WHERE meta->>'seed_key' LIKE
'obs-md-%'"` ≥ the ⏳/📌 count counted at migration.
**Risk:** an over-eager guard blocking legit mentions → scan scope excludes
docs/development/** by design; owner-governed edits are design-§I-authorized
(Clarify 2) and enumerated above — nothing else in those files changes.

### Task 11 [P]: Pre-existing mypy debt (hand-off residual)
**Files:** Modify `tests/tooling/selfheal/test_sanitize_properties.py`
(hypothesis `characters()` categories argument typing — pass a tuple literal of the
exact expected type or add a typed helper), `tests/tooling/selfheal/test_model_sql_sync.py`
(enum iteration typing — iterate `list(Kind)` etc.).
- [ ] Step 1 — reproduce: `uv run mypy tests/tooling/selfheal/test_sanitize_properties.py
  tests/tooling/selfheal/test_model_sql_sync.py` → EXACTLY 3 errors (RED proven live at
  Plan 2026-07-22): `test_sanitize_properties.py:30` + `:77` (`characters()`
  whitelist/blacklist_categories get `tuple[str]`, expects the Literal collection) and
  `test_model_sql_sync.py:57` (`"type" has no attribute "__iter__"`).
- [ ] Step 2 — fix minimally; `uv run mypy tests/tooling/selfheal/` → clean;
  `pytest tests/tooling/selfheal/ -q` → green.
- [ ] Step 3 — commit `fix(selfheal f4): clear pre-existing mypy debt in selfheal test files`.

### Task 12: Spec — `docs/system/tooling/selfheal.md` (design §K)
**Files:** Create `docs/system/tooling/selfheal.md`.
**Knowledge-sync (MANDATORY, named template):** invoke
`.claude/skills/harden-skill/spec-template.md` — Read IN FULL, follow the build
procedure §1–6 AND run its self-review gate. (user-template.md / brain-template.md are
N/A: no user-facing bot feature, no brain — proof: ф4 ships no `apps/**`/`ai/**`
change.)
Content contract (from design D27.5 + §K): H1 + one-line description; the six tables
with column meaning (from 001_init.sql, cite it); the doors/breaker; the D20 cycle
one-paragraph; the frozen limits (cite limits.py); the Saturday works order (cite
conductor.py `_run_workload`); the split accounting; journal CLI usage; **"For the
owner" section**: read Saturday results (`SELECT … FROM runs ORDER BY id DESC LIMIT 1`,
repairs by run_id, proposals awaiting a word), veto (git revert + status update
SQL one-liner), reopen doors (`UPDATE state SET value='open' … WHERE key='doors'` via
any session, who/when recorded) — each as a copy-ready command.
- [ ] Steps: write per template → template self-review gate → `pytest tests/ -q`
  (FEATURES.md index debt unaffected: tooling specs are outside the apps index — grep
  `docs/system/FEATURES.md` generator scope to confirm, else add the description line
  it wants) → commit `docs(selfheal f4): system spec + for-the-owner section`.

### Task 13: Final verify + hand-off
- [ ] Full `pytest tests/` green (canonical command) + `/lint` families on changed
  files clean + `uv run mypy` on `tooling/selfheal/` clean.
- [ ] Step ledger `docs/development/ledger.md` (dev-execute owns the per-task ledger
  at Execute; THIS plan's own ledger is written at the Plan finish per §8).
- [ ] Update `docs/development/handoff/selfheal.md` (dev-hand-off): tick Plan, SCOPE →
  Execute, NEXT: Execute; sync backlog row; commit.

## Spec-coverage map (requirement → task)
| §H/§I/§J/§K + hand-off item | Task |
|---|---|
| rot checker (age+TTL+symbol-drift, 14-day grace) | T3 |
| package mechanism per D23 + CLI row + kind=memory rows | T4 |
| `/checkup` second unused-signal | T7 (launch+ingest), T4 (registry substrate) |
| `/mock-sync` via a Sonnet agent | T7 |
| transcript miner → metrics + self-recursion + usage + repeated lookups | T5 |
| retro absorption INTO Python (stamps, 30-days auto-holding, veto demotion) | T6 |
| retro LLM leg repointed to DB (report = DB rows only, no Telegram) | T7, T10 |
| records archive (30-day cleanupPeriodDays guard) | T8 |
| DB dump | T8 |
| systemd timer 03:00 Kyiv | T9 (verify-only, Clarify 16) |
| file-accumulators die + repointing + zero-broken-links guard (§I/§J) | T10 |
| observation journaling home after the death | T2 + T10 migration |
| spec `docs/system/tooling/selfheal.md` + For the owner (§K) | T12 |
| resume-by-session-id survivability (hand-off residual) | T7 + Clarify 11 |
| mypy debt in two test files (hand-off residual) | T11 |
| repair 62 restatement (hand-off residual) | Owner report (no code) |
| conductor works order per D22 §3 | T9 |
No orphan requirement; no orphan task (T1 is substrate for T2–T10).

## Suggested skill/rule improvements (report-only, owner decides)
- `.claude/commands/mock-sync.md` scope text is stale (audit finding, design D24) —
  already an open repair candidate; ф4 does not edit it beyond nothing (the unattended
  wrapper lives in the launcher prompt).
- `dev-post-work` step 2 conditional gate list mentions `/mock-sync` as a bot-API
  gate — unchanged; after ф4 the Saturday run ALSO exercises it weekly (fyi).

## Owner report queue (surface at session end, per owner-report.md)
- 🟡 mechanism swap inside a LOCKED wording: retro spend now accounted directly from
  the subprocess result instead of `others/retro/<date>.json` (split model itself
  unchanged) — say the word to veto.
- 🟡 engineering defaults set without owner numbers: TTL 30/90/180d · dump retention 8
  · works budget caps $8/$3/$2 · retro model Opus · archive home backups/records/ ·
  no auto-resume (persistence only).
- 🟡 repair 62 (D22 budget wording vs subscription-wallet reality) still awaits the
  owner's word — restated per the Execute hand-off.
- ⚪ hook fire-log accounting (D7 gate false-fire) has no substrate until a hook edit
  (owner button) ships a fire log — journaled as a proposal row at Execute.

## Self-verify (gate — Plan)
- [x] CONSISTENCY: PASS — every §H/§I/§J/§K item + hand-off residual maps to a task
  (coverage map); terminology (works, split accounting, leases, honest remainder)
  matches design + code; `skip_works` rename propagated to T7/T9 + the 4 test sites.
- [x] COMPLETENESS: PASS — coverage map has no orphans; every work has happy + failure
  path + degrade rule; Clarify log items 1–17 all carry resolutions, nothing open.
- [x] GRANULARITY: PASS — 13 tasks, each with its own test cycle and commit; no
  mega-step (T4/T7 largest, each single-reviewer-rejectable); no TBD/placeholder — the
  `...` sketch lines each carry their concrete assertions inline.
- [x] DEPENDENCY: PASS — T1 substrate first; [P] marks verified (T2/T3/T4/T5/T6/T8/T11
  independent of neighbours; T7 needs T1; T9 needs T3–T8; T10 needs T2+migration before
  deletion); no migrations, so no two-deploy split applies.
- [x] TESTABILITY: PASS — every task names test file, run command, expected FAIL/PASS;
  integration pinned on the throwaway :5433 DB + claude shim.
- [x] FRESH-EXECUTOR: PASS — exact signatures, prompts, SQL shapes, repoint line
  numbers, probe evidence embedded; zero-context reader needs no outside question.
- [x] SAFETY: PASS — auto-apply lane dormant behind doors; T10 migrates observations
  BEFORE deleting the file; every task = own commit (one-revert rollback); no
  irreversible step without recorded evidence (live seeds/migration counts to ledger).
- [x] RELOCATIONS: PASS — deleted files' references enumerated by repo-wide grep at
  Plan (process_retro_weekly.sh → conductor + command line 1; process-observations.md →
  CLAUDE.md/kpi.py/dev-post-work/dev-hand-off/self-check/process-retro;
  retro_speed_mine.py → miner docstring + retro command; retro-reports →
  seed_repairs docstring + command) — each hit has a named repoint/scrub in T7/T10;
  docs/development/** exempt (ephemeral).
- [x] OBSERVABILITY: PASS — Norms mandate `*_started/*_completed/*_failed` + decision
  events per work with `run_id` contextvar; run row carries the honest remainder +
  works spend; DEBUG payloads via structlog defaults.
- [x] ERROR-SURFACING: PASS — conductor runs OUTSIDE the bot process; error channel =
  structlog + run row status (`failed`) per D22; Telegram delivery owner-rejected
  (D29) — no user-facing surface exists, bilingual fallback N/A by design.
- [x] GROUND-TRUTH: PASS — External-API ledger fully probed live 2026-07-22 (CLI
  2.1.217 plugin list/update/validate, installed_plugins.json v2 shape, /checkup=alias
  of /doctor via official docs, marketplace upstream non-uniformity, pg_dump 18.4,
  systemd timer state, live DB counts); internal facts carry file:line
  (`.gitignore:45`, `kpi.py:101`, `self-check.md:86`, dev-hand-off 73–75/117,
  001_init.sql CHECKs, `claude_proc.coerce_*`); zero deferred items.
- [x] CROSS-REFS: PASS — post-renumber grep: Clarify 1–17 exist and every `Clarify N`
  reference targets the intended entry; T1–T13 numbering consistent across graph,
  bodies, coverage map; no stale `§`/`Task` pointers.
- [x] RED-FIXTURES: PASS — T11 mypy RED proven by live run at Plan (3 errors at
  :30/:77/:57, output recorded); T10 guard RED proven by the Plan-time grep (live
  references exist); all other failing fixtures are new-module ImportError /
  renamed-symbol AttributeError (exempt class), stated per task.
- [x] PATH-PIN: PASS — every cited path verified by ls/grep at Plan
  (spec-template.md, self-check.md, kpi.py, test_selfheal_guards.py, FEATURES.md,
  advisor-consult-probe-f3.txt, reuse-probe-2026-07-22-f4.txt, conftest shim, .env.test)
  or explicitly marked «created by Task N» (checker.py, packages.py, retro.py,
  archive.py, journal.py, migrate_observations.py, spec).
- [x] BLAST-GREP: PASS — no DI graph, no bot migration (fresh-DB count test
  untouched — NO new selfheal migration either, Clarify 12); hardcoded-count sweep:
  no drift-lock enumerates the dying files (tests grep at Plan: only
  test_conductor.py, adapted in T7); no ban-/scope-list touched; the new guard's own
  scope excludes ephemeral docs and itself.
- [x] REUSE-CATALOG: PASS — §3 ledger names the four cards-*.md read + registry +
  symbols shards; nearest components named with why-not; probe RE-RUN for the
  design-uncovered concepts recorded at others/research/reuse-probe-2026-07-22-f4.txt.
