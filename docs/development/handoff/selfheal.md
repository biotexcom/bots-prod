# Hand-off — selfheal (ф3 Engine)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» (bottom section) → "selfheal-ф3 — Engine".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (READ FIRST — the ONE
design for all nine phases; ф3 material: §3-G, D22 conductor loop + FROZEN limits, D26 model
ladder, D29-C3 verifier independence, D21 in-the-moment rules, D25 schema).
**Plan:** — not written yet

## Checklist
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
selfheal-ф3 "Engine" — build `tooling/selfheal/` into the repair machine's runtime (§3-G):
conductor script (absorbs `optimizer/scripts/process_retro_weekly.sh`; the root `optimizer/`
dir dies as a name) · frozen limits config (D22 numbers) · run lock (no second concurrent
run) · merge-one-at-a-time after each verdict + artifact leases (open repair row = lease) ·
fixer launcher (deny rules on `settings*`/`.claude/hooks/**`; `--advisor claude-opus-4-8` on
attempt 1 / Fable MAIN on attempt 2 per D26; `PG_TEST_NS=<run>-<n>`; worktree per fixer) ·
sandboxed verifier launcher (`claude -p --disallowedTools '*' --disable-slash-commands`,
isolated cwd, timeout, Sonnet) · decoy injector (K per run, held-back set OUTSIDE git,
hidden post-hoc mark).

## FIRST FACT (carried from ф2 close — the env contract)
The fixer launcher MUST set `SELFHEAL_REPAIR_ID=<repairs.id>` in the fixer's environment —
the installed `.claude/hooks/selfheal-write-gate.sh` keys on it (today inert: nothing sets
it). The lease it enforces = the repair's declared artifact path (`repairs.artifact_id →
artifacts.path`, exact file or dir prefix) + `tests/**` + `others/**`. Nonexistent or
malformed id = TOTAL write lockout (battery-c scenarios 13b/13c, added at ф2 Post-work).

## LOCKED decisions
- ONE design serves all nine phases (D30) — no new design; do not re-litigate ф1/ф2.
- LIMITS are FROZEN (D22, owner-set): 4 concurrent fixers (hard ceiling 6) · 12 repairs/run ·
  2 attempts then forced demotion · 3h wall-clock · $10/run · 150 turns/session. Changed only
  via an evidenced retro.
- Verifier independence (D29-C3): verifier dispatched by conductor/DB, NEVER by the fixer;
  verifier gets NO advisor; probe registered at trip time.
- Model ladder (D26): attempt 1 Sonnet fixer (+Opus advisor for hard repairs, consult before
  approach, never before-declaring-done); attempt 2 Fable main, no advisor; verifier Sonnet.
- Circuit breaker D27.1: `state.doors` in the DB; today `doors=closed` — machine repairs stay
  journal-only until the owner reopens. Parallelism = batches grouped by artifact NON-OVERLAP.
- Naming `selfheal` everywhere; engine home `tooling/selfheal/` (batteries already live
  there); machine reports stay UTC (D25).

## SCOPE of next step (Plan)
Invoke `dev-plan` → a zero-context TDD plan for ф3 at
`docs/development/plans/2026-07-21-selfheal-f3-plan.md` (or the actual date), covering the
§3-G component list above. Note the plan-stage rule: Plan asks the owner NOTHING.

## READ-FIRST
1. Design §3-G + D22 + D26 + D29-C3 + D21 + D25 (`2026-07-20-selfopt-bootstrap-design.md`).
2. `.claude/hooks/selfheal-write-gate.sh` (the contract the launcher must satisfy) +
   `tooling/selfheal/batteries/battery-c.sh` (the executable spec of every installed gate,
   26 scenarios).
3. selfheal DB `repairs` rows 48–55 — ф2 Post-work review findings, all OPEN, all journal-only
   (hooks/rules doors + breaker). Directly relevant to ф3's own contracts: **52** (write-gate
   lease has NO `status='open'` filter — a closed repair id still grants a lease; the ф3
   launcher/conductor should treat this as part of its contract even before the hook is
   fixed), **48/49** (fail-open on missing sourced lib — a ф3 hook-fix click could bundle
   these), **50/51** (ledger look-back per-step + rules-gate citation scoping), **55**
   (4 estate artifacts missing registry rows, incl. the watchman — extend the enumeration
   seed).
4. `tooling/selfheal/seed_repairs.py` + `tooling/selfheal/store` modules (existing DB access
   layer) — reuse, don't re-derive.
5. `docs/development/process-observations.md` tail — the `require-selfverify.sh` false-fire
   family (6 manifestations; workaround: split stage/commit calls, avoid trigger strings in
   heredocs, use Edit for doc appends).

## GOTCHAS (carried from ф2 — every one was paid for)
- `psql -c "... RETURNING id"` prints the id THEN the command tag on a separate line — always
  capture with `| head -1`.
- `VAR=val command` resolves the COMMAND ITSELF via the overridden PATH — restricted-PATH
  sandboxes need `bash` symlinked in, or exit 127 masquerades as the real failure.
- Any battery sandbox that copies a hook must copy its SOURCED LIBS too
  (`lib-git-classify.sh` family) — a missing lib silently disables checks (this exact family
  is now also repairs 48/49 for the installed hooks themselves).
- `bash tooling/dry/check.sh` self-stages its regenerated artifacts — running twice per
  session is safe and expected.
- Live selfheal DB is real; repo tests touch only throwaway `selfheal_test_*` on :5433;
  battery DB scenarios insert+delete `$$`-suffixed synthetic rows so reruns never collide.
- Two Claude sessions must never share the checkout — auxiliary/parallel work goes through
  `claude --worktree` (claim hooks enforce).

## NOT DONE / residual (mandatory)
- Repairs 48–55 (ф2 Post-work review findings) are OPEN, journal-only: 48 lib-source
  fail-open (rules-gate/dev-ledger-gate/commit-ledger-gate) CRITICAL · 49 watchman
  missing-lib bypass CRITICAL · 50 look-back per-step gap · 51 rules-gate citation scoping ·
  52 lease status filter · 53 selfheal.md doors-row contradiction with CLAUDE.md/process.md
  (owner word) · 54 owner-report.md RU quote vs English-only (owner word) · 55 registry gaps
  (watchman, lib-config-sha, selfheal.md, owner-report.md). Hook fixes 48–52 are a natural
  ONE-CLICK batch for ф3 (diffs are small; battery scenarios per fix).
- `require-selfverify.sh` gate-friction: journaled (now 6 shapes), NOT fixed — hook edits
  stay owner-button.
- The still-open repair `retro18-p9-brain-cyrillic-guard` waits on the owner's own direction
  (unchanged through ф1/ф2).
- The uncommitted 2026-07-13 owner-approved revision of
  `docs/development/plans/2026-07-10-dry-4-research-brief.md` sits in the worktree,
  untouched by this cycle — it belongs to the dry-4 research thread; needs its own commit
  decision by the owner/that thread.
- process-observations this session: 1 row appended (the three new `require-selfverify.sh`
  false-fire shapes, 2026-07-21 selfheal ф2 Post-work).

## Self-review (mandatory)
- Seed grounded ONLY in the design (§3-G/D21/D22/D25/D26/D29) + the ф2 hand-off's carry
  items + this Post-work's own DB rows — no invented progress, no stage ticked.
- What the Post-work pass itself missed at first: the estate registry gaps (repair 55) were
  found only WHILE journaling other rows — enumeration completeness was not on any step's
  checklist; a registry-completeness drift-lock (artifacts rows ⊇ installed hooks + rules
  files) would have caught it mechanically. Left as part of repair 55's fix surface.

## ⚠️ Owner — proposals
- **🟡 Hook-fix click batch (repairs 48–52):** five verified gate defects, all owner-button;
  diffs are 2–6 lines each + battery scenarios. Say the word and a session prepares the batch
  for one click (same shape as the ф2 T15 click).
- **🟡 Doors-row contradiction (repair 53):** `selfheal.md` says the rules door is OPEN;
  `CLAUDE.md` + `process.md` still say rules are READ-ONLY, and root `CLAUDE.md` has no
  mechanical guard at all — pick: scope the row to `.claude/rules/*` only, or add the fourth
  standing exception (may simply wait for the ф5 CLAUDE.md rewrite).
- **🟡 owner-report.md RU quote (repair 54):** English-only policy vs the embedded Russian
  owner quote — translate + cite memory, or bless as a verbatim exception.
- **🔵 `require-selfverify.sh` narrowing** (6 false-fire shapes journaled) and **🔵 hook
  header dedup** (`require_jq`/ROOT-resolution repeated across 5 hooks — simplifier finding)
  — Saturday/queue candidates, no urgency.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/<date>-selfheal-f3-plan.md` per SCOPE
above.

## OUT of scope
ф4+ material: Saturday works (rot checker, package mechanism D23, miner, retro absorption,
file-accumulator deaths, systemd timer), ф5 CLAUDE.md rewrite, ф6–ф9 autonomous phases.
Prod brains, Telegram delivery (owner rejected), deploys. The pre-existing `apps/`
ruff/jscpd debt. Fixing owner-button hooks without the click (repairs 48–52 wait for it).
