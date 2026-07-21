# Hand-off — selfheal (ф2 Harden reform)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» (bottom section) → "selfheal-ф2 — Harden reform".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (the ONE design for all nine phases; ф2 material: §3-F, §3-E second click, §3-J ф2 guards, D8, D12, D15, D16/D17, D20+D29-C3, D26, D30 row ф2).
**Plan:** `docs/development/plans/2026-07-21-selfheal-f2-plan.md` (READ FIRST at Execute — 18 tasks, T15 = the owner click; T18 = the D31 owner-report rule, appended post-commit with the owner in-chat).

## Checklist
- [x] Plan · commit `f46753e9`
- [x] Execute · commit `2b7a29da`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
selfheal-ф2 "Harden reform" — rebuild `harden-skill` into the machine's repair engine
(D8: SKILL.md spine with world×kind routing + the D20 11-step cycle amended by D29-C3;
7 inserts incl. new `brains.md`; 3 authoring templates absorbing dev-system-spec /
dev-manager-skill / dev-ai-brain; `self-check.md`; DELETE `skills-global.md`), plus the
**rules-gate** (opens the rules door), the **per-repair "own declared file only" write
gate** (the ф2 second owner click), the **ledger per-step self-check (look-back)**, and
the ф1-seeded hook repairs 26/31/32 folded into ONE owner click.

## LOCKED decisions
- Execute is DONE, all 18 plan tasks closed, T15's owner click already happened
  (2026-07-21, explicit in-chat go) — the rules-gate + write-gate + fail-closed
  park + look-back + brain-sync trigger are LIVE in `.claude/hooks/` today, not
  a future step. Do not re-propose the click or re-litigate ф1/ф2 decisions.
- ONE design serves all nine phases; no further designs (D30). Do not re-litigate ф1.
- Doors map D18 + circuit breaker D27.1 (`state.doors=closed` — machine repairs stay
  journal-only; the phase itself is owner-supervised construction). Verifier
  independence D29-C3. Advisor policy D26. Naming `selfheal` everywhere.
- Skill edits follow `writing-skills` + `skill-creator` discipline (test wording first,
  probe mandatory); owner's explicit go per governed file — batch the asks as the plan's
  Global constraints say (harden set · dev-*/process.md repoints · the T15 click).
- Plan Clarify decisions (owner may veto — see proposals): the three doc skills are
  DELETED at ф2 (D11 "dissolves", seed 26 covered_by); skills-global.md deleted, its
  no-git recipe compresses into skills.md; look-back applies to ALL stage ledgers
  (uniform gate); promise tokens = uppercase MUST/NEVER/ALWAYS/FORBIDDEN/MANDATORY;
  write-gate allowed set = declared artifact path + tests/** + others/**; repair 26
  (brain-sync commit-message token) ships in the click.

## SCOPE of next step (Post-work)
Invoke `dev-post-work` — the strict sequential quality gate that CLOSES this phase. This
was a pure instruction-estate phase (bash/markdown/psql/tests, zero bot code paths), so
most Post-work gates apply in their "nothing to check" form — state that explicitly per
gate, never skip silently. Concretely: `/lint` was already run clean this session on all
9 touched `.py` files (Step 6 evidence in the ledger) — Post-work's own `/lint` pass should
confirm, not repair. `/test-quality` / `/audit` / `/db-audit` / `/perf` / `/e2e` / `/mock-sync`
all have "no applicable surface" answers ready-made (no new Python module, no SQL schema
change, no Redis/async/handler code, no feature flow, no `bot.*` call). The knowledge-sync
gate is N/A (Clarify 12 — confirmed again at Execute §6). At Post-work's close: delete this
hand-off + the plan (`docs/development/plans/2026-07-21-selfheal-f2-plan.md`) + the backlog
row (git log is the archive) — the design doc (`2026-07-20-selfopt-bootstrap-design.md`)
STAYS (D30: one design serves all nine phases; only its LAST phase's Post-work deletes it).
Then SEED the ф3 phase's hand-off from the design's ф3 material (§3-G, D22's engine
mapping) — carry forward the `SELFHEAL_REPAIR_ID` env contract (below) as its first fact.
EVERY session-end chat report from now on closes with the D31 findings table (plain
English, affected files in **bold**) — the owner reads ONLY the chat, never the cycle files.

## READ-FIRST
1. `docs/development/ledger.md` — the Execute step ledger, one line per §1–§7, each with
   its own `look-back:` (first commit checked by the very gate it installed).
2. This hand-off's GOTCHAS below — every debugging lesson from the 18-task run.
3. `.claude/skills/harden-skill/*` as it now exists (12 files, D8 canon,
   `tests/test_harden_inventory_drift.py` pins the set) + `.claude/rules/owner-report.md`
   (D31, new).
4. selfheal DB: repairs 26/31/32 are `status=fixed`/`green_tier=fact`/`commit_sha=94351db1`
   — CLOSED, do not reopen. `artifacts` rows for the three deleted doc-skills carry
   `invalid_at` (superseded, D25 — never re-point code at them). Two new hook rows exist
   (`.claude/hooks/rules-gate.sh`, `.claude/hooks/selfheal-write-gate.sh`).

## GOTCHAS
- **`require-selfverify.sh` re-validates an OLD plan's WHOLE Self-verify block** the
  moment ANY line in that file is touched, even a one-word citation repoint, and demands
  gates (`REUSE-CATALOG`) that postdate the plan's own authorship. Hit on
  `2026-07-07-obzvon-1-plan.md` during T7's repoint sweep; worked around with an honest
  `[N/A] REUSE-CATALOG: predates the gate` line, journaled (process-observations,
  2026-07-21, selfheal ф2 Execute T7) — not fixed (hook edit out of this phase's scope).
  Third occurrence of this exact false-fire family — see the two 2026-07-21 rows above it
  in process-observations.md.
- **`VAR=val command` resolves the COMMAND ITSELF via the overridden PATH**, not just the
  child's environment — every restricted-PATH sandbox in battery-c.sh needed `bash` added
  to its bin dir, or `PATH=X bash script` fails with "bash: command not found" (exit 127),
  which looks exactly like a real jq-missing/psql-missing failure until you check the exit
  code's actual cause.
- **`psql -c "... RETURNING id"` prints the id, THEN the `INSERT 0 1` command tag on a
  SEPARATE line** — capturing with a bare `$(psql ...)` grabs both lines glued together
  and corrupts the next query. Always `| head -1`.
- **T12's fail-closed rewrite of `dev-ledger-gate.sh` (sourcing `lib-git-classify.sh`)
  broke `battery-b.sh` scenario 5** — its sandbox `gate_dir` copied only
  `dev-ledger-gate.sh` + `commit-ledger-gate.sh`, not the new lib dependency, so
  `is_git_commit` was silently undefined and the whole hand-off-check block never ran
  (a false PASS masking a dead check). Fixed in the SAME session (`7f51732b`) — any
  future edit to `dev-ledger-gate.sh`'s sourced dependencies must be checked against
  every battery that copies it into a sandbox, not just the installed-path battery-c run.
- **`enumerate_estate()` walks skills at DIRECTORY granularity** — deleting
  `.claude/skills/dev-ai-brain/` orphaned two `seed_repairs.py` rows whose
  `artifact_path` pointed there; `test_every_seed_artifact_path_resolves_in_estate`
  correctly caught it. Fixed by repointing to `.claude/skills/harden-skill` (where the
  knowledge actually now lives) — this is a STRUCTURAL field, not the descriptive prose
  Clarify 7 protects; the two are different things and only one is off-limits.
- **`bash tooling/dry/check.sh` self-stages its regenerated artifacts** (its own step 8
  runs `git add` on `docs/system/{dry-registry.md,FEATURES.md,dry-symbols/*}` etc.) —
  running it twice in one session is safe and expected, not a sign something is wrong.
- Live selfheal DB is real; repo tests never touch it (throwaway `selfheal_test_*` on
  :5433 only). `battery-c.sh` scenarios 10–13 insert+delete their own synthetic
  artifacts/repairs row with a `$$`-suffixed path so reruns never collide.

## NOT DONE / residual (mandatory)
- ф3 (`tooling/selfheal/` engine: conductor, fixer/verifier launchers, decoys) is NOT
  built — only the `SELFHEAL_REPAIR_ID` env CONTRACT exists (the write gate keys on it,
  currently inert since nothing sets it yet). Carry this into the ф3 seed.
- The still-open repair `retro18-p9-brain-cyrillic-guard` (status=OPEN, unrelated to
  26/31/32) also had its `artifact_path` repointed from the deleted `dev-ai-brain` to
  `harden-skill` in the SAME `seed_repairs.py` fix — its actual content-rework still
  waits on the owner's own direction (unchanged from before this phase).
- `require-selfverify.sh`'s gate-friction (see GOTCHAS) is journaled, NOT fixed —
  editing that hook was out of this phase's declared scope (T1–T18 name specific files;
  this hook isn't one of them).
- process-observations this session: 1 row appended (the `require-selfverify.sh`
  gate-friction finding, 2026-07-21, selfheal ф2 Execute T7).

## Self-review (mandatory)
- **What I missed at first:** three `others/selfheal-f2-batch/hooks/*.sh` files
  (rules-gate.sh, selfheal-write-gate.sh) needed `lib-git-classify.sh` co-located to run
  standalone against the STAGED set — not called out in the plan's file list; caught
  before T14's battery ran, not after.
- **What I did twice:** the DB probe-registration INSERT for repairs 10-13's synthetic
  artifact row (battery-c) had to be redone after a `psql RETURNING` capture bug produced
  a malformed second INSERT — fixed by capturing only the first output line, and made
  idempotent (`$$`-suffixed path + pre-cleanup) so a crash mid-battery never leaves debris
  for the next run to trip over.
- **What could be simpler:** `apply.sh`'s idempotency assertions use two DIFFERENT unique
  substrings per hook file (their header comments don't share a common prefix) — a
  shared naming convention across future new-hook headers (e.g. always start with
  "<hookname> (selfheal fN...") would let one grep pattern cover all of them.
- **Where time leaked:** re-running the full battery-c 24-scenario suite 3 times while
  debugging the PATH/psql/DB-collision bugs above — each was a genuine root-cause fix,
  not guesswork, but a battery this size would benefit from a `--only <N>` scenario
  filter for the debugging loop (proposal only, not built).

## ⚠️ Owner — proposals
- **applied-sync (Execute, already applied):** `process.md:33-34` knowledge-sync
  citations repointed to the harden templates — the standing citation-sync exception;
  applied in commit `f113ad3c`.
- **`require-selfverify.sh` scope-narrowing candidate** (GOTCHAS above, third occurrence
  of the same false-fire family): the gate should only re-validate a plan's Self-verify
  block when the plan's SUBSTANTIVE content changed (diff outside the Self-verify section
  itself), or exempt plans whose phase already closed (a Post-work commit exists in `git
  log` for that phase). Not fixed this phase (out of declared scope).
- **`dev-plan` §2 carve-out idea** (from ф2 Plan's own self-review, carried forward
  unapplied): an explicit rule for phases with no Python surface — still just a proposal.
- ф3 contract: the fixer launcher MUST set `SELFHEAL_REPAIR_ID` (the write gate keys on
  it) — carry into the ф3 seed at Post-work (see NOT DONE above).

## NEXT
Post-work — invoke `dev-post-work` → close this phase per SCOPE above (most gates are
"nothing applicable, already confirmed clean" for this instruction-estate-only phase);
delete this hand-off + the plan + the backlog row; the design STAYS (D30); seed ф3.

## OUT of scope
ф3+ material: `tooling/selfheal/` conductor/limits/leases/decoys (only the
`SELFHEAL_REPAIR_ID` env CONTRACT is defined here), Saturday works, rot checker,
package mechanism, file-accumulator deaths, CLAUDE.md full rewrite, anything
autonomous. Prod brains, night code runs, Telegram (D30). The pre-existing `apps/`
ruff/jscpd debt. No DB schema changes.
