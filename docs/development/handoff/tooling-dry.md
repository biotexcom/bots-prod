# Hand-off — tooling-dry-1 (the mechanism; part 5 = phase tooling-dry-2, same design)

**Backlog row:** `docs/development/backlog.md` → `### infra` → "tooling-dry-1" (+ "tooling-dry-2").
**Design:** `docs/development/plans/2026-07-08-tooling-dry-design.md` (the full spec).
**Seed concept (owner-LOCKED decisions):** `docs/development/plans/2026-07-08-dry-tooling-design.md`.
**Plan:** `docs/development/plans/2026-07-08-tooling-dry.md` (READ FIRST — zero-context TDD).

## Checklist
- [x] Design · commit `2ddabc65`
- [x] Plan · commit `5f635bbf`
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
**PHASE dry-1 of the two-phase design (§3 Phasing, owner 2026-07-08).** Build the daytime
code-reuse mechanism `tooling/dry/` — parts ① ③ ④ ⑥ + the skill: ast-grep blacklist
(+canary, CWD-pinned `check.sh`) · `dry` catalog skill (3 pilot cards, skill-creator →
`/harden-skill`) · grimp registry (`docs/system/dry-registry.md`, 4 drift-locks) · SIZE
ratchets (ruff C901/PLR091x, max-args=8, noqa shrink-lock, 1000-line cap) · jscpd radar
5.0.12 (weak, baseline+ratchet). Part ⑤ (dev-* skill gates + hook word) is **PHASE dry-2**,
strictly AFTER dry-1.

## LOCKED decisions
- Everything marked LOCKED in the seed concept (tooling/dry layout · skill named `dry` ·
  CLAUDE.md exception 3 · in-flow-first trigger model · baseline+ratchet · 1-month
  do-or-drop · skill-creator→harden-skill order) — never re-litigate.
- Design §2 decisions (evidence-backed): jscpd 5.0.12 pinned npx · `mode: weak` ·
  `--absolute` mandatory · canary = the ONE warning-severity rule with `files:` glob,
  checked by output-grep · union-find location grouping · max-args=8 · import-linter NOT
  adopted · no CI/pre-commit lane · cards module-keyed; rows = zones ∪ card-keyed modules.
- Plan clarifications (Clarify log C1–C12, all closed): component keys = DOTTED module
  paths; gate.py (T7) BEFORE the baseline snapshot (T8); size-ratchet shrink lives in
  `tooling/dry/size_ratchet.py` + check.sh; pilot rule 1 patterns WITHOUT `await`
  (probe-proven to subsume awaited calls); allowlist seeded 114 → shrunk to 113 at T11.

## SCOPE of next step
Execute the plan's 12 tasks IN ORDER (T5 may float): T1 skeleton → T2 ast-grep infra →
T3 ruff wave (own commit) → T4 size ratchets → T5 mypy deprecated → T6 pilot rules +
send_service migration → T7 jscpd gate → T8 baseline snapshot → T9 registry → T10
check.sh → T11 dry skill → T12 backlog seed + full green. Every task carries its failing
test, run command, expected output, DoD, rollback — follow verbatim; TDD per `dev-execute`.

## READ-FIRST
1. `docs/development/plans/2026-07-08-tooling-dry.md` — THE plan (Global constraints +
   Clarify log C1–C12 + exact file contents per task).
2. Design §4 (per-part detail, EMPIRICAL tags) + §5 (grill — the failure classes each
   task's canary/lock closes).
3. Seed concept §4 (rule anatomy/lifecycle/FN-insurance) + part 4 (ladder text the `dry`
   skill carries) — LOCKED substrate.

## GOTCHAS
- `/usr/bin/sg` is util-linux setgroups, NOT ast-grep — always `uv run ast-grep`.
- ast-grep `files:` globs + jscpd positional roots resolve against the SCAN CWD — silent
  0-hits from a wrong CWD REPRODUCED at Plan for BOTH tools; check.sh pins
  `cd "$(git rev-parse --show-toplevel)"`; run everything from repo root.
- ast-grep walker respects `.gitignore` → canary fixture MUST be tracked; warning-severity
  hits exit 0 (canary is checked by OUTPUT-GREP, never exit code); error hit → exit 1;
  `test --skip-snapshot-tests` mandatory (else `[Wrong] No baseline found`); `[Missing]`
  invalid → exit 4.
- Rule patterns: write them WITHOUT `await` — `$X.f($$$A)` matches awaited AND bare calls
  (probe 2/2); awaited-only patterns silently miss the bare-call shape (the spike's
  `[Missing]` case).
- jscpd: config-file `path` key resolves vs the CONFIG dir (trap) — scan roots are
  positional CLI args; `--absolute` mandatory (report names else ambiguous);
  `startLoc.position` is a BYTE offset (Cyrillic-safe slicing); `fragment` was NON-empty
  in Plan probes (design spike saw empty) — irrelevant, the gate never reads it; selftest
  uses `--exit-code 1` where exit 0 = «saw nothing» = broken harness.
- Live baseline size ≈86 entries (weak, minTokens 100, measured at Plan) — record the
  real number; `--snapshot` REFUSES overwrite (rebaseline = delete first, owner-reviewed).
- ruff: after enabling C901/PLR091x expect exactly 52/9/44(args-8)/38 violations (measured);
  absorb via `--add-noqa` with explicit `--select` in ONE own commit. PLC0415 is NOT
  enabled → no noqa on in-function imports (RUF100 flags unused noqa). New `tooling/**`
  code must NOT be noqa'd — keep functions under the thresholds. E702: no semicolon
  compound lines in tests (E family is selected).
- `tooling.*` imports work everywhere via the editable `.pth` (`/root/clinic-bot` on
  sys.path — proven `import db.migrate, main`); `python -m tooling.dry.…` from repo root.
- T6 migration: existing `tests/apps/lab/services/test_cancel_send.py` asserts
  `bot.edit_message_caption` kwargs that SURVIVE the card_ops helper (stays green);
  tombstone texts are HTML-safe (no `<>&` — verified); the parse-mode boundary drift-lock
  does NOT anchor send_service.py. Fallback on drift: `ignores:` + `### dry` row (plan T6
  step 4).
- Canary rule-test may confuse `ast-grep test` (files-scoped rule) — C10 fallback: delete
  the test file, the output-grep in check.sh is the real canary check; note in hand-off.
- Working tree must stay phase-clean: commit per task, scope `dry`; NO push/deploy.
- **SEQUENCING — owner decision 2026-07-08: dry-1 Execute WAITS for fix-3.** The
  parallel branch `fix-3` (worktree `/root/clinic-bot-fix-3`, conveyor-1-fix-3 Execute
  in progress) heavily edits `apps/potential/mcp_producer_tools.py` (also in our T4
  file-length allowlist) + `apps/lab/services/board_service.py` +
  `libs/topics/topic_service.py` — direct collision with T3's repo-wide `--add-noqa`
  wave. Owner chose: do NOT start dry-1 Execute until fix-3 is MERGED into master; then
  run dry-1 straight on master (no dry branch, no merge protocol) — the noqa wave and
  both baselines snapshot the post-fix-3 tree, so the plan's measured numbers
  (143 noqas / ~86 clones) WILL drift: record the real ones, as the plan already says.
  A session that opens this hand-off while `git branch --list fix-3` still exists or
  the fix-3 backlog row is not closed → STOP, do not Execute, tell the owner.
  Fallback ONLY if the owner re-orders later: dry on its own branch, merged LAST with
  one «merge-settling» commit (catch-up `--add-noqa` → delete+`--snapshot` both
  baselines = sanctioned rebaseline, diff-visible → `check.sh` + full `pytest tests/`
  green).

## NOT DONE / residual
- Nothing of the mechanism is built yet — all 12 tasks are Execute's work (this session
  produced only the plan; evidence: commit `5f635bbf` touches docs only).
- Canary rule-test acceptance under `ast-grep test` unverified at Plan (C10 flag) — the
  one deliberately deferred micro-detail, with a written fallback.
- skill-creator plugin verified installed TODAY — RE-CHECK at Execute before T11 (design
  §5.6 fallback if gone: build T1–T10+T12, leave the skill to a follow-up session).
- Baseline entry count / noqa counts may drift a few units from the measured 86/143 if
  interim commits land before Execute — the plan says record the real numbers, not force
  the measured ones.
- process-observations appended this session: 0 (honest zero — the §4.11 ordering wrinkle
  was resolved as plan Clarify C2, a design-doc nit, not a rule/skill defect).

## ⚠️ Owner — proposals
- **group_sender demote: RESOLVED — VETOED by owner 2026-07-08** («он скоро будет …
  обслуживать проект врача» — a 2nd consuming project is coming, so `libs/` is the
  correct home per PLACE rule 2). Plan T11/T12 updated: the veto is recorded in the
  group_sender card's «НЕ для» field; NO `### dry` backlog row; the registry's machine
  ⬇️ line stays report-only. Nothing pending.

## NEXT
Execute — invoke `dev-execute` → implement `docs/development/plans/2026-07-08-tooling-dry.md`
tasks T1–T12 (TDD, commit per task).

## OUT of scope
dev-* skill / hook edits (= phase dry-2, after dry-1); ANY CLAUDE.md edit (both phases);
SELFOPT; edit-rights-governance (own project); prod image; PMD-CPD deep lane; docstring
wave; renamed/semantic clone detection.
