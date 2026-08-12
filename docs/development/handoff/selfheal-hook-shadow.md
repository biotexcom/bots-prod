# Hand-off — selfheal-hook-shadow

**Backlog row:** `docs/development/backlog.md` → §selfheal → "selfheal-hook-shadow".
**Design:** `docs/development/plans/2026-08-11-selfheal-hook-shadow-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-08-12-selfheal-hook-shadow-plan.md` (READ IN FULL — 17 tasks).

## Checklist
- [x] Design · commit `7642575e8`
- [x] Plan · commit `391002954`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
PRE-PHASE 2 before selfheal-ф7 (owner word 2026-08-11): shadow-doubler verification so the
machine can repair HOOKS itself. The FIXED candidate installs as a full bundle beside the
still-enforcing old hook; on EVERY real firing both run on the same live input and process
topology (mechanizes `process.md`'s LIVE-FIRE rule, repair 258); only the old one decides;
exit codes are compared and logged. The ladder `shadow → warn → enforce` promotes
automatically on clean real-traffic windows; ONE UNDECLARED disagreement auto-disables the
candidate on the spot.

## LOCKED decisions
Carried from Design (unchanged, each already sourced there):
- **FULL AUTOMATION** — owner word 2026-08-11 in chat: hooks heal with ZERO owner
  participation; his only touches are the post-hoc veto and reopening a self-closed breaker.
  Any Execute step that would ask the owner mid-ladder is a design violation.
- **Option A** — synchronous self-exec shadow dispatch (design §2, matrix 465/500).
- **Disagreement mechanism** — the declared-tag allowlist lives in `shadow.json`
  (harness-held, Scientist's model); the candidate emits the tag; only DECLARED tags excuse a
  divergence; one UNDECLARED disagreement kills; candidate errors/timeouts are never
  excusable and never kill (budget ≤3/rung); intended share ≤20% (design §2a/§4.4, research
  verified at source 2026-08-11).
- Shadow rides in hook CONTENT + engine; `settings.json` WIRING is never touched.
- The scenario battery stays NECESSARY, never retired (design driver f).
- `lib-hook-shadow.sh` never rides its own ladder (verify-the-verifier, design §4.8).
- Folder layout owner-approved 2026-08-11 in chat: only
  `.claude/hooks/{lib-hook-shadow.sh,shadows/}` + `tooling/selfheal/{engine/shadow.py,
  batteries/battery-shadow.sh}`; runtime traces in the common `.git/hook-shadow/`.
- Row 551 is NOT a pilot (closed `obsolete` at pre-phase-1 T12); rule row 550 stays with the
  machine's own re-equip lane.

NEW this stage — each measured on this machine 2026-08-12, command + result in the plan:
- **The dispatch stanza is FIXED, verbatim, in plan §3 C3.** Fork-free (`${0%/*}` /
  `${0##*/}`) because the `$(dirname)` form costs 12.4 ms per hook invocation against
  0.44 ms — 99 ms vs 3.5 ms of tax on every Bash tool call across the 8 Bash-matcher hooks.
  The trailing `|| true` is MANDATORY: without it a hook under `set -e` whose dispatcher
  RETURNS non-zero exits 1, i.e. the gate silently stops gating (probed both ways).
- **The decision-hook set is 12 files, not the design's 13** — `checkout-claim-guard.sh` is
  wired twice and was counted twice. Enumerated in plan §3 C1 against `.claude/settings.json`.
- **The manifest's `shadow` flag gates the REROUTE, not just the stanza** (C2) — otherwise
  the six info/lifecycle hooks, the three libs and `commit-ledger-gate.sh` (all explicitly
  out of scope) become permanently unrepairable.
- **A changed-behaviour battery scenario must be a TAG PIN** (C4) — a scenario asserting the
  new behaviour outright is RED against the installed old hook, so `settle_landed_hook` would
  revert the install commit and the weekly sweep would open a `battery_sweep_red` row.
- **The shadow lane's probe is `--admit`, never a bare battery run** (C5) — `battery-c.sh`
  and `battery-git-guards.sh` are GREEN on this tree, so the design's §4.11 probes would trip
  the vacuous-probe pre-check and park all three pilots without a single attempt.
- **`selfheal-write-gate.sh` must learn the shadow lease** (C6) — it licenses only
  `$DECLARED | $DECLARED/* | tests/* | others/*`, so every shadow fixer would be blocked on
  its first write.
- **The Saturday leg splits across the doors gate** (C10) — ingest ungated (tokenless, no git
  writes), settle behind the doors + owner-claim gates, because promote/enforce commit to
  master.
- **T1 and T2 share ONE commit** — measured: the lib alone reds
  `test_every_hook_file_is_wired` until a hook names it in the stanza.

## SCOPE of next step
Execute stage: implement plan tasks T1–T17 in graph order, one commit per task (T1+T2 share
one). Nothing in the plan is left for the executor to decide — every ambiguity is closed in
its §3 Clarify log, both bash snippets and both prompt blocks are given verbatim, and every
task names its files, its failing test, its run command and its Definition of Done.

## READ-FIRST
1. `docs/development/plans/2026-08-12-selfheal-hook-shadow-plan.md` — IN FULL. Its §8 baseline
   before anything else: the suite and the batteries are NOT green on a clean tree, and an
   executor who does not know that will chase failures it did not cause.
2. `docs/development/plans/2026-08-11-selfheal-hook-shadow-design.md` — the spec every §4
   signature comes from.
3. `.claude/skills/harden-skill/hooks.md` — the hook repair contract (exit codes, the
   fail-closed law, the scenario battery's RED definitions). Execute edits 13 hook files.
4. `docs/system/tooling/selfheal.md` — the shipped machine, and the file T16 syncs.
5. `psql -d selfheal` rows 457/719/776 — RE-READ them at T17 («sync at apply time»); their
   VERDICT texts are where the division-of-labor wall is quoted.

## GOTCHAS
Carried from Design and re-verified this stage:
- The pilots park on TWO walls: the live-fire wall AND the division-of-labor wall (457's
  verdict demanded the conductor-owned config re-stamp; 332's demanded battery scenarios
  outside the fixer's lease). A plan that ships the shadow but drops the §4.6 prompt footer
  + the lease widening re-parks them — covered by T12 and T14.
- `lib-config-sha.sh` globs `.claude/hooks -type f -name '*.sh'` RECURSIVELY, so bundle `.sh`
  files ride the config sha: install, enforce swap, removal and disable each need the
  conductor re-stamp. `shadow.json` is NOT covered, so engine stage flips need none.
- Hooks run under `set -u` (`checkout-claim-guard.sh:12`) and `set -uo pipefail`
  (`config-change-watchman.sh:19`); NO decision hook currently uses `set -e` (verified by
  `grep -nE '^[[:space:]]*set[[:space:]]+-' .claude/hooks/*.sh` on 2026-08-12), but the
  stanza is `set -e`-safe anyway and battery-shadow §2 pins it.
- The hook wire timeout is 5 s per hook (`settings.json`). Measured 2026-08-12: the slowest
  decision hook is `dev-ledger-gate.sh` at 62 ms on a plain payload, so old + candidate
  (`timeout 2`) + dispatcher ≈ 2.2 s fits.
- `events.jsonl` lines must stay well under PIPE_BUF for O_APPEND atomicity —
  `getconf PIPE_BUF /` = 4096 on this host; the plan caps the line at 1024.
- `checkout-claim-guard.sh` is wired TWICE (Bash + Edit|Write|NotebookEdit) — one file, one
  bundle; events carry the `tool` field to tell the surfaces apart.
- `require-harden-marker.sh` gates `.claude/hooks/**`, `shadows/**` included; fixer worktrees
  already receive the marker (`worktrees.py::_GOVERNED_RE` matches `.claude/hooks/`), so no
  new marker logic is needed — but EXECUTE ITSELF must write `others/harden/marker.md`
  (target · date · docs-fetch · form) before its first hook edit.
- The immediate `$PPID` of a shadow-executed candidate is the dispatcher shell, not the
  harness wrapper — ancestry-walking (`lib-checkout-claim.sh::_session_pid`, ≤10 hops,
  comm=claude) is the required pattern; the fixer footer restates it.
- Free migration number: `ls tooling/selfheal/db/migrations/` (008 was free when this plan
  was written — re-derive before creating the file).

NEW this stage:
- **The suite is NOT green on a clean tree.** `uv run pytest tests/` at HEAD `0a0520bd7`:
  1 failed / 9851 passed / 7 skipped / 1 xfailed — `test_skill_size_drift` fails because
  `.claude/skills/dev-plan/SKILL.md` is 284 lines vs the 250 cap (repair 815). Every
  `EXPECT PASS` in the plan means «that one failure and nothing else».
- **`battery-b` is RED on a clean tree**, scenario 4 only: its marker fixture writes
  `target`/`date`/`docs-fetch` while `require-harden-marker.sh` has demanded a `form:` line
  since 2026-08-03. Proven both ways by probe (no `form:` → rc 2; with it → rc 0). Repair
  817. Consequence: `lib-config-sha.sh` is currently unrepairable by the machine
  (`judge_hook_change` reads a master-red battery as `battery_infra_red`).
- **`mypy tests/` is AT its ceiling: 26 of 26.** This phase's new test files must add ZERO
  errors — annotate every fixture and helper, and run `uv run mypy tests/tooling/selfheal/`
  after T6, T8 and T9.
- **The size ratchets do NOT reach this phase's files.** `test_noqa_counts_do_not_grow` and
  the 1000-line cap walk `SCAN_ROOTS = ("apps", "libs")` (`tooling/dry/common/paths.py:6`) —
  that is why the 1426-line `conductor.py` is neither red nor allowlisted. The C14 module
  split is a house norm, not a gate.
- **Measured ruff headroom** for the functions Execute grows (caps 50 statements / 12
  branches): `_run_workload` 34/6 · `_run_repair_loop` 23/4 · `_verify_and_land` 23/6 ·
  `battery_admits` 14/4 · `_skip_reason` 7/5. No extraction is forced; no `# noqa` is owed.
- `seed_estate.py`'s `.claude/hooks/**/*.sh` glob DOES catch a bundle — proven by planting
  one (T15's RED).

## NOT DONE / residual (mandatory)
- **No code was written.** Plan produced only the plan doc, this hand-off, the ledger and the
  backlog row. Every task in §5 is unimplemented.
- **Not read in full, only grepped:** `works.py`, `home_estate.py`, `decoys.py`, `janitor.py`,
  `miner.py`, `packages.py`. Each was proven irrelevant by a targeted grep for the status
  literals and lane predicates this phase moves (`grep -rn "AttemptStatus\|status IN (\|
  'fixed'" tooling/selfheal`), but none was read cover to cover — if Execute finds a status
  assumption in one of them, that is why.
- **The `--admit` RED is scheduled, not yet run.** T8 step 3 runs the exact pilot command on
  the live tree; today only its logical precondition (no bundle exists) is established.
- **The live-fire probe of T2 step 5 has NOT been run** — it belongs to Execute, after the
  stanza is installed. `process.md` is explicit that a green battery without it is NOT DONE.
- **457's `form:`-line interaction is untested.** 457's candidate edits the very hook whose
  `form:` requirement broke battery-b's scenario 4 (repair 817). If 817 is fixed before T17,
  re-read battery-c's marker fixtures before writing 457's TAG PIN.
- **Repairs 815 and 817 were journaled, not fixed** — 815's target is the skill this stage was
  itself executing, and a Plan session ships no code.
- **Observations journaled to the selfheal DB this session: 2** — repair 815 (`gate-friction`,
  dev-plan's SKILL.md over the house cap) and repair 817 (`doc-miss`, battery-b scenario 4
  rotted, with its proven diagnosis and one-line fix).
- Test-debt claims carried from Design: none — the Design hand-off recorded no test-debt line
  (re-read 2026-08-12 before writing this).

## Self-review (mandatory)
- **What I MISSED on the first pass:** four self-verify items were written as evidence-shaped
  sentences without the evidence behind them — invented ruff counters, a ratchet scope that
  does not bind, two «grep empty» proofs that return 20 and 124 hits, and a property-test
  sweep naming 2 of 7 files. All four were caught by running the commands and are corrected
  in the committed plan, with the correction stated in the text rather than quietly patched.
  The failure had ONE shape: writing the conclusion a check would produce instead of
  producing it. Repair candidate: dev-plan §6's gate list says «PASS — <proof>» but never
  says the proof must be a command RUN IN THIS SESSION, which is exactly the gap I fell into.
- **What I did TWICE:** read the dry card shards in full for a phase that touches no `apps/`
  or `libs/` file — ~1700 lines for zero matches, the second session in a row to pay it
  (repair 813 already journals the missing estate-zone carve-out). Not re-journaled; 813
  covers it.
- **What could be SIMPLER:** the plan's §3 Clarify log carries 16 entries, six of which are
  corrections to the design rather than details the design deferred. That is a signal about
  the Design stage, not about this plan: a design whose §4 is self-consistent on the page can
  still be wrong against the running machine, and only executing its claims finds it.
- **Where TIME leaked:** ~25 min re-reading engine modules I had already grepped, because I
  did not decide up front which files needed a full read versus a targeted grep — the
  residual list above is that decision, written down after the fact instead of before it.

## NEXT
Execute — invoke `dev-execute` → implement `docs/development/plans/2026-08-12-selfheal-hook-shadow-plan.md`
T1–T17, one commit per task (T1+T2 together), and write `others/harden/marker.md` before the
first hook edit.

## OUT of scope
`.claude/settings.json` and hook WIRING · the six info/lifecycle hooks · the three libs as
SHADOW subjects · the unwired `commit-ledger-gate.sh` · the OOM cause (repair 803) ·
selfheal-ф7's skills merge · frozen-limit changes beyond the design's shadow knobs · fixing
repairs 815/817 (journaled; not this phase's work) · bot code (`apps/`, `libs/`, `webapp/`) ·
deploy / `main` merge.
</content>
