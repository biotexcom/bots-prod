# Hand-off — selfheal (ф3 Engine)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» (bottom section) → "selfheal-ф3 — Engine".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — the ONE
design for all nine phases; ф3 material: §3-G, D20–D22, D25–D27, D29 C1–C3/M2–M9, D30).
**Plan:** `docs/development/plans/2026-07-22-selfheal-f3-plan.md` (the zero-context executable —
12 TDD tasks; the Execute session works from THIS file task-by-task).

## Checklist
- [x] Plan · commit `ed5917e1`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
selfheal-ф3 "Engine" — `tooling/selfheal/engine/`: a deterministic Python asyncio conductor
(limits, run lock, leases via non-overlap batching, merge-one-at-a-time, honest remainder),
fixer/verifier CLI launchers (D26 ladder, C1 deny rules, C3 sandbox), decoy injector, plus
absorbing `optimizer/` (retro script moves, units become `selfheal-saturday.*`, dir dies).
doors=closed keeps the repair loop dormant — the only live workload is the moved weekly retro.

## LOCKED decisions (Plan adds; ф1/ф2 ones stand — never re-litigate)
- ONE design serves all nine phases (D30); LIMITS FROZEN (D22 numbers, plan T1).
- **Conductor is deterministic code** — the Opus "head" planning step is ф4 material; ф3
  ordering is the mechanical D22 priority sort (plan Clarify 1).
- **Verifier**: tool-less sandbox (`--disallowedTools "*" --disable-slash-commands
  --safe-mode`, isolated cwd, Sonnet, no advisor); the CONDUCTOR performs the FACT-tier
  probe rerun mechanically; verifier issues the verdict (Clarify 2).
- **Probe convention**: `cmd: …` = fact tier · `text: …` = model-opinion (provisional,
  N=3) · anything else = skipped to honest remainder (Clarify 3). All 25 currently queued
  rows have NULL probes — today's queue legitimately processes nothing.
- **Deny rules use `Edit(path)` form ONLY** — `Write(path)` rules are never matched by file
  checks (official docs, verified 2026-07-22); `--settings` is NOT used for deny (silently
  ignored when invalid in `-p` mode).
- **Advisor**: `--advisor claude-opus-4-8` on attempt-1 HARD repairs only
  (`meta->>'hard'='true'`); attempt 2 = `claude-fable-5` main, no advisor. Flags verified
  live on CLI 2.1.217 (hidden from --help but accepted + pairing-validated).
- Decoy ids stay OUT of the DB during the run (holdback file
  `/root/selfheal-holdback/run-<id>.decoys`); decoys are NEVER merged to master; post-hoc
  stamp + any green decoy verdict → doors close themselves (Clarify 11 + T9.h).
- Timer re-set to `Sat 03:00 Europe/Kyiv` at absorption (D25; syntax proven via
  systemd-analyze); units renamed `selfheal-saturday.{service,timer}`.

## SCOPE of next step (Execute)
Work the plan task-by-task, T1→T12 (T10/T11 may interleave): engine package + tests under
`tests/tooling/selfheal/engine/`, store extensions, retro/systemd absorption, repair-55
close, advisor consult probe, phase audit. Every task = failing test → impl → green →
commit (`feat(selfheal f3 T<N>): …`). Subagents forbidden for the work.

## READ-FIRST
1. The plan IN FULL — it embeds the verified CLI facts (JSON shapes, deny-rule law,
   flag set) the code depends on; do not re-derive from memory.
2. Design §3-G + D22 + D26 + D29-C3 (the plan's Clarify log maps each to code).
3. `.claude/hooks/selfheal-write-gate.sh` + battery-c scenarios 9–13d (the launcher's env
   contract) — battery-c must still pass at T12.
4. `tooling/selfheal/store.py` (T2 modifies it — keep the sanitize choke point intact).

## GOTCHAS (this session's finds + carried)
- `claude --help` does NOT list `--advisor`/`--max-turns` — both work (probed). Unknown
  flags fail loud BEFORE any API call — free probes.
- `-p` mode silently ignores invalid settings files (help text) — never carry iron in
  `--settings`.
- Plain `git worktree add` does NOT run `.worktreeinclude` — the launcher copies
  `.env.test` and (for `.claude/**` artifacts) writes the harden marker itself, or the
  installed require-harden-marker/write-gate hooks block the fixer (T6/Clarify 12).
- Editing `.claude/commands/process-retro.md` (T10 repoint) needs the harden marker too —
  write it, edit, commit, DELETE the marker (ф2 repair-33 lesson).
- Cherry-pick into the MAIN checkout: guard against dirty files under the declared path —
  the dry-4 uncommitted revision still sits in the tree (see NOT DONE).
- `psql … RETURNING id` prints id + command tag — capture with `| head -1` (carried).
- `VAR=val command` resolves COMMAND via the overridden PATH (carried; the T5 shim tests
  pass the shim via `claude_bin` param instead of PATH mutation for this reason).
- `bash tooling/dry/check.sh` self-stages regenerated artifacts — safe to run twice.
- Live selfheal DB is real; engine tests use throwaway `selfheal_test_*` on :5433 via the
  existing conftest fixture; T10's smoke + T11 write a few live rows (evidenced in plan).
- Two sessions never share a checkout — parallel/aux work via `claude --worktree`.
- `require-selfverify.sh` false-fire family (6 shapes journaled): split stage/commit
  calls, no trigger strings in heredocs, Edit tool for doc appends.

## NOT DONE / residual (mandatory)
- Execute not started — no engine code exists yet (plan only).
- Advisor consult-event JSONL shape + token itemization: explicitly unverifiable-at-Plan
  → plan T12 live probe (≤$1).
- The still-open repair `retro18-p9-brain-cyrillic-guard` waits on the owner (unchanged).
- Repair 59 (others/ sweep proposal) untouched — owner queue.
- The uncommitted 2026-07-13 revision of `2026-07-10-dry-4-research-brief.md` still sits
  in the main checkout (dry-4 thread's commit decision, not this cycle's) — also the live
  reason for the plan's dirty-path cherry-pick guard.
- `docs/development/conveyor-5-brain-case-bank.md` has uncommitted foreign edits (case
  bank accumulator — not this cycle's file; left untouched).
- process-observations this session: **1 row appended** (dead `others/research/` citations
  in the long-lived design — dev-design candidate).

## Self-review (mandatory)
- MISS caught late: three plan defects (shim verifier branch, harden-marker block on the
  T10 command-file edit, decoy-merge leak) were found only at the §6 fresh-eyes pass —
  all fixed pre-commit; the decoy-merge one is exactly the class a live run would have
  paid for. TWICE: read the permissions doc once as a wrong page (iam.md → auth) before
  the right one — URL guessing cost one fetch. SIMPLER: the External-API ledger could have
  started with `claude --help` instead of doc-hunting — help + free unknown-flag probes
  answered 80% first. TIME leak: none material beyond the wrong-page fetch.

## NEXT
Execute — invoke `dev-execute` → work `docs/development/plans/2026-07-22-selfheal-f3-plan.md`
T1→T12; commits per task; then hand off to Post-work.

## OUT of scope
ф4+ material: rot checker, package mechanism (CLI + memory rows), miner→DB, retro
absorption INTO Python, file-accumulator deaths + their repointing, records archive, DB
dumps, Opus head planning step, resume-by-session-id survivability, `/mock-sync`/`/checkup`.
ф5 CLAUDE.md rewrite. TRIAL branch mechanics. Prod brains, Telegram delivery (owner
rejected), deploys. Fixing `require-selfverify.sh` (hooks stay owner-button). The
pre-existing `apps/` ruff/jscpd debt.
