# Hand-off — selfheal (ф3 Engine)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» (bottom section) → "selfheal-ф3 — Engine".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — the ONE
design for all nine phases; ф3 material: §3-G, D20–D22, D25–D27, D29 C1–C3/M2–M9, D30).
**Plan:** `docs/development/plans/2026-07-22-selfheal-f3-plan.md` — carries 4 «AMENDED at
Execute» blocks (T2, T5, T7, T9); each explains what reality differed on and why.

## Checklist
- [x] Plan · commit `ed5917e1`
- [x] Execute · commits `5e5c1df2`…`16c21181` (12 task + 4 plan-amendment)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
selfheal-ф3 "Engine" — `tooling/selfheal/engine/`: a deterministic Python asyncio conductor
(limits, run lock, leases via non-overlap batching, merge-one-at-a-time, honest remainder),
fixer/verifier CLI launchers (D26 ladder, C1 deny rules, C3 sandbox), decoy injector, plus
absorbing `optimizer/` (retro script moved, units are now `selfheal-saturday.*`, dir gone).
doors=closed keeps the repair loop dormant — the only live workload is the moved weekly retro.

## SHIPPED (all 12 tasks green)
`engine/`: `limits.py` (T1, FROZEN D22 + drift-lock) · `store.py` engine writes (T2) ·
`repair_queue.py` (T3, probe tiers + non-overlap batching) · `launchers.py` (T4, pure
argv/env/prompt builders) · `claude_proc.py` (T5, subprocess + fail-closed parse) ·
`worktrees.py` (T6, worktree lifecycle + guarded cherry-pick) · `decoys.py` (T7) ·
`interlocks.py` (T8, run lock + doors + owner claim) · `conductor.py` (T9, the loop + CLI).
T10 absorbed `optimizer/`; T11 closed repair 55; T12 ran the live advisor probe + audit.
**Evidence:** full `pytest tests/` = 7501 passed / 1 xfailed · `mypy --strict engine` clean ·
ruff clean · `battery-c.sh` ALL PASS · `tooling/dry/check.sh` GREEN.

## LOCKED decisions (ф1/ф2/Plan ones stand — never re-litigate)
- ONE design serves all nine phases (D30); LIMITS FROZEN (D22 numbers, `limits.py`).
- Conductor is deterministic code; the Opus "head" planning step is ф4 material.
- Verifier: tool-less sandbox, Sonnet, NEVER an advisor; the CONDUCTOR reruns the FACT-tier
  probe mechanically and hands the verifier the output.
- Probe convention: `cmd:` = fact · `text:` = model-opinion (provisional, N=3) · anything
  else = skipped to the honest remainder.
- Deny rules use `Edit(path)` form ONLY; `--settings` is never used for deny.
- Decoy ids stay OUT of the DB during a run; a GREEN decoy closes the doors itself.

## NEW at Execute — decisions the next session must not undo
- **`seed_estate(..., close_doors=False)` for the per-run refresh.** `seed_estate`
  unconditionally set `doors=closed` (ф1 provisioning behaviour). The conductor refreshes
  the registry at EVERY run start, so it would have slammed the breaker shut immediately
  before the repair loop reads it — the loop could never have run, and every Saturday run
  would have silently erased an owner's reopen. The flag DEFAULTS to True, so ф1 behaviour
  and a manual `python -m tooling.selfheal.seed_estate` are unchanged.
- **Timeouts kill the PROCESS GROUP** (`start_new_session=True` + `os.killpg`), not just the
  child. A CLI session forks tool subprocesses; killing only the parent leaks them AND hangs
  `proc.wait()` forever on the inherited pipes (measured).
- **Store payloads are frozen dataclasses** (`RunResult`, `AttemptResult`) and the conductor
  takes a `ConductorConfig` — ruff caps signatures at 8 args and the `# noqa: PLR0913`
  ratchet is shrink-only, so suppression is not available.
- **`stamp_decoy` now also reverts the row** — mark and revert are one fact, and it keeps the
  write inside the store's sanitize choke point.

## T12 ADVISOR PROBE — both open questions answered (raw: `others/research/advisor-consult-probe-f3.txt`)
- `modelUsage` DOES gain a `claude-opus-4-8` key when the consult fires; advisor usage
  itemizes separately (own inputTokens/outputTokens/costUSD). `_sum_tokens` already sums
  across every key, so advisor tokens are in the run's real accounting.
- **Subagent accounting — CONFIRMED twice (live probe 2026-07-22 + official docs).** Probe:
  sonnet main dispatched a haiku subagent; `modelUsage` returned BOTH keys and their costUSD
  sum equals `total_cost_usd` to the last digit (0.2131224 + 0.0151725 = 0.2282949). Official
  cost-tracking doc (code.claude.com/docs/en/agent-sdk/cost-tracking, fetched 2026-07-22)
  states it as a table: `total_cost_usd` and `modelUsage` INCLUDE subagent activity; the
  top-level `usage` field EXCLUDES it ("undercounts as soon as nesting occurs"). The engine
  reads `total_cost_usd` + `modelUsage` and never `usage` — the two fields documented to
  cover the whole tree. Do NOT "simplify" claude_proc.py to read `usage`.
  Same doc confirms the conductor's accumulation pattern is the official one ("The SDK does
  not provide a session-level total … accumulate the totals yourself") and that
  `total_cost_usd` is a CLIENT-SIDE ESTIMATE from a bundled price table — a meter, not a bill
  (consistent with the wallet finding above).
- **A consult is expensive, and PROMPT CACHING DOES NOT HELP IT.** Caching is per-model: in
  the probe the Sonnet main leg read 118_749 tokens from cache and wrote 73_499 (raw input: 4),
  while the Opus advisor got 97_260 input tokens with `cacheReadInputTokens: 0` and
  `cacheCreationInputTokens: 0` — a cache built for Sonnet cannot be read by Opus, so every
  consult pays FULL input price on the whole context. Cost check against Opus 4.8 API rates:
  97_260 × $5/M = $0.486 + 2_602 × $25/M = $0.065 → $0.551 vs the reported $0.55135 — an exact
  match, which proves only that the field is COMPUTED from API prices (it is, on every plan);
  it says NOTHING about which wallet pays. Total $1.03 blew the probe's own $1 cap on turn
  one. Against the FROZEN $10/run that
  is ~9 hard repairs BEST case (a real repair does more than answer one sentence).
  `--advisor` therefore stays strictly on attempt-1 HARD repairs.
- **Which wallet — RESOLVED, and NOT the way CLAUDE.md says (→ repair 62, journaled).** The
  live account: `~/.claude.json` `oauthAccount` gives `billingType=stripe_subscription`,
  `organizationType=claude_max`, `organizationRateLimitTier=default_claude_max_20x`,
  `hasExtraUsageEnabled=False`, plus `cachedExtraUsageDisabledReason=org_level_disabled`; no
  `ANTHROPIC_API_KEY` is set. Extra usage is the ONLY API-rate billing path for a Max seat and
  it is disabled at org level — so **no dollars are charged per token**. `total_cost_usd` is a
  NOTIONAL API-equivalent figure. CLAUDE.md («SEPARATE $200/mo credit … API rates») and design
  D22 («~5% of the shared $200/mo pool», line 249; «$200-pool budget available?», line 237)
  both rest on a pool that does not appear to exist. CLAUDE.md's door is CLOSED, so this is
  journaled as **repair 62** (`lie`), not edited.
  **Consequence for ф4:** the scarce resource is the Max 20x RATE LIMIT (weekly / 5-hour),
  which the machine SHARES with the owner's own interactive sessions — the real risk is the
  Saturday run starving the owner of his own capacity, not a bill. The $10 cap still works
  mechanically (`--max-budget-usd` halted the probe dead), but it is now a proxy for token
  VOLUME, not money. A rate-limit rejection surfaces as a subprocess failure → `run_claude`
  reads it as a failed attempt (fail-closed), so the machine degrades safely.
- **GAP CLOSED (owner word «делай», 2026-07-22, commit `07c9aa65`) — retro cost now read
  into the run row, SPLIT accounting.** `_read_retro_accounting` parses the retro's own log
  (`others/retro/<date>.json`) after the workload: `runs.cost_usd`/`tokens` include retro
  (full visibility), `runs.meta.retro_cost_usd` carries the breakdown, and the frozen $10
  `run_budget_usd` keeps metering the REPAIR LOOP ONLY (folding retro in would silently
  halve Saturday's repair capacity — a live retro is ~$4.68). Fail-closed to zero with a
  `retro_log_missing`/`retro_log_unparseable` warning; a bad log never fails the run.
  Proven by two conductor tests (retro 4.5 vs cap 1.0 → `limit_hit=None`, row carries
  4.5 + `meta.retro_cost_usd`). Plan carries the AMENDED block (T9 step 3b, `197c18b8`).
  Design D22's budget WORDING deliberately not edited — it hangs on the repair-62 owner
  decision; ф4 restates both together.
- Bonus: `--max-budget-usd` enforces for real (`subtype error_max_budget_usd`,
  `terminal_reason budget_exhausted`, `is_error true`) → `run_claude` reads it as a FAILED
  attempt, fail-closed.

## LIVE side effects (outside git — `git revert` does NOT undo these)
- **systemd:** `process-retro.timer` disabled + both unit files deleted;
  `selfheal-saturday.{service,timer}` installed and enabled. Next elapse **Sat 2026-07-25
  00:00 UTC** (= 03:00 Kyiv, D25). Rollback = restore the old units from git history
  (`48c0cab5^`) and `systemctl enable --now process-retro.timer`.
- **live `selfheal` DB:** `runs` row 1 (`manual|completed|0|0|0`, the T10 smoke run);
  repair 55 → `status='fixed', verdict='green', green_tier='fact', commit_sha='3d4164bb'`.
- **`/root/selfheal-holdback/decoys/`** created with 2 starter decoys (timezone-registry,
  logging-pairing). Outside the repo, so nothing to gitignore.
- `state.doors` is STILL `closed|f1-seed` — verified after the smoke run; the refresh did not
  touch it.

## GOTCHAS (this session's finds + carried)
- `bash -c 'sleep N'` EXECS the sleep (one process), so it cannot reproduce the
  killed-parent/orphaned-grandchild bug — a repro that "proves" the code fine may be testing
  the wrong shape. The shim's `hang` mode deliberately uses `sleep 3671; exit 0` so bash
  forks, and the test pgreps that distinctive duration for survivors.
- An untracked file cannot be restored with `git checkout` — mutation-testing a not-yet-
  committed module means reverting the mutation BY HAND (bit me once; verified clean after).
- `# noqa: PLR0913` (and C901/PLR0912/PLR0915) are ratcheted shrink-only in
  `tooling/dry/size-baseline.json` — adding one reds `tests/tooling/dry/test_size_ratchets.py`.
  Fix the signature instead.
- asyncpg accepts plain `float`/`int` for a `numeric` column (probed) — no Decimal needed.
- `claude --help` does NOT list `--advisor`/`--max-turns` — both work. Unknown flags fail
  loud BEFORE any API call (carried).
- Editing `.claude/commands/**` needs `others/harden/marker.md`; DELETE it after the commit
  or the park's write gate stays open (carried, ф2 repair-33).
- `bash tooling/dry/check.sh` self-stages regenerated `docs/system/dry-symbols/*` +
  `FEATURES.md` — expect them in your next `git status` (carried).
- Two sessions never share a checkout — parallel/aux work via `claude --worktree` (carried).

## NOT DONE / residual (mandatory)
- Post-work not started. `/lint` → `/test-quality` → `/audit` + the reviewer fan-out own the
  bug-hunting pass over this diff — Execute deliberately does not do that (owner 2026-07-08).
- **The repair loop has never run against a real `claude`.** Every end-to-end proof is on the
  stub shim; the only live CLI spend this session was the T12 probe. Doors stay closed, so
  the first real fixer/verifier launch is still ahead (ф4 trial).
- Resume-by-session-id survivability is ф4 (noted in the plan; `--session-id`/`-r` exist).
- The uncommitted 2026-07-13 revision of `2026-07-10-dry-4-research-brief.md` and the foreign
  edits in `docs/development/conveyor-5-brain-case-bank.md` still sit in the main checkout —
  NOT this cycle's files. (They are also the live reason for the cherry-pick dirty-path guard.)
  **Incident + fix:** T7 (`c3b388c5`) DID sweep the dry-4 revision into a commit via
  `git add -A … docs/development/plans` — the shared-index collision `dev-setup.md` warns
  about. Caught at close-out and fixed forward in `387bf0c3`: the file's HEAD content is back
  to its pre-session bytes, the foreign revision is uncommitted working-tree work again, both
  verified byte-identical. Nothing of the other session's work was lost. If that session
  wonders why its file briefly appeared in `git log` — this is why.
- The still-open repair `retro18-p9-brain-cyrillic-guard` waits on the owner (unchanged).
- Repair 59 (others/ sweep proposal) untouched — owner queue.
- process-observations this session: **0 rows appended** — the frictions hit were my own
  errors or plan gaps (fixed in-plan), not defective instructions.

## ⚠️ Owner — proposals
- **applied-sync:** `.claude/commands/process-retro.md:1` citation repointed
  `optimizer/scripts/…` → `tooling/selfheal/scripts/process_retro_weekly.sh` (standing
  exception 2 — the target was moved by THIS change). Nothing else in that file touched.
- **decision-by-word:** the $10/run budget vs ~$1 per advisor consult (T12 measurement)
  leaves room for very few hard repairs per Saturday. Raise the budget, or accept that hard
  repairs are rationed? Limits are FROZEN — only the owner moves them.

## Self-review (mandatory)
- MISS: I let a passing repro (`bash -c 'sleep 3600'`) stand in for the real failure shape and
  briefly concluded the timeout code was fine; only measuring the ACTUAL shim path exposed
  that `proc.wait()` hangs. Lesson applied: reproduce the real topology, not a simplification.
- MISS (caught): the first conductor test asserted "no fixer ran" against a sentinel file the
  shim was never told to write — a vacuous assertion that would have passed forever. Armed
  `CLAUDE_SHIM_SENTINEL`, then mutation-tested the doors guard to prove the test really bites.
- TWICE: ran `ruff format` as an afterthought several times before folding it into the
  standing verify command — `/lint` includes it, so it belongs in the loop from task 1.
- SIMPLER: the `seed_estate` doors defect would have been caught at Plan by asking "what does
  each function I call also WRITE?" — reading the callee's side effects, not just its
  signature, is the cheap habit.
- TIME leak: none material; the biggest single cost was the T5 root-cause hunt, which paid for
  itself (that bug would have hung a real Saturday run indefinitely).

## NEXT
Post-work — invoke `dev-post-work`: the strict sequential quality gate over this diff
(`/lint` → `/test-quality` → `/audit` → reviewer fan-out), then close the phase (delete plan +
hand-off + backlog row, seed ф4).

## OUT of scope
ф4+ material: rot checker, package mechanism (CLI + memory rows), miner→DB, retro absorption
INTO Python, file-accumulator deaths + their repointing, records archive, DB dumps, Opus head
planning step, resume-by-session-id survivability, `/mock-sync`/`/checkup`. ф5 CLAUDE.md
rewrite. TRIAL branch mechanics. Prod brains, Telegram delivery (owner rejected), deploys.
Fixing `require-selfverify.sh` (hooks stay owner-button). The pre-existing `apps/` ruff/jscpd
debt.
