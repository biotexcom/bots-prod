# Ledger — tooling-dry-2 · Execute session · 2026-07-09

Execute ran in worktree `/root/clinic-bot-dry-2` (branch `dry-2`), base `648abe37`, following
`docs/development/plans/2026-07-08-tooling-dry-2.md` T1→T11. Five §4.8 text edits + 1 drift-lock
test file, four harden rollout passes (all no-diff), one live gate-canary acceptance. No bot code.
Task commits: T1 `a684c6b7` · T2 `a5d15492` · T3 `636e1bcf` · T4 `a7646b7f` · T5 `dd85ecf1`
(T6–T9 no-diff, nothing committed; T10 probes unstaged).

## Step ledger
- [x] Step 1 (executing-plans — load + review + todos): DONE — `superpowers:executing-plans`
  invoked; plan read in full, reviewed critically (no blocking concerns); 8 tracked tasks created
  (T1–T5, T6–T9 rollout, T10, T11). Resume point checked: `git log dry-2` had only Plan commits
  (`8f9d815b`/`5631cf19`) — no Execute commit existed, started clean at T1. `.env.test` present in
  worktree; baseline `uv run pytest tests/tooling/` → 32 passed, tree clean.
- [x] Step 2 (TDD per task — `superpowers:test-driven-development` invoked): DONE — every §4.8
  edit was RED→GREEN:
  - T1 dev-design reuse gate (§4.8.1): RED `test_dev_design_has_reuse_gate` (AssertionError
    "Reuse gate" absent) → applied §4.8.1 verbatim → GREEN; suite 33. Commit `a684c6b7`.
  - T2 dev-plan catalog check + REUSE-CATALOG (§4.8.2): RED (Catalog check absent) → 3 sites
    edited (§3 bullet, §6 checklist item, §6 block template SEVEN→EIGHT/all seven→all eight, C1
    applied-sync) → GREEN; `grep -c REUSE-CATALOG` = 4 (≥3); suite 34. Commit `a5d15492`.
  - T3 hook one-worder (§4.8.3): RED (REUSE-CATALOG absent from REQUIRED_GATES) → line 10 + header
    comment → GREEN; behavioural pipe-probe: gate-less plan exit=2 (names REUSE-CATALOG), with the
    line exit=0. Commit `636e1bcf`.
  - T4 dev-execute DRY in-flow (§4.8.4): RED ("NEVER write the 3rd duplicate" absent) → inserted
    after REFACTOR line → GREEN; suite 36. Commit `a7646b7f`.
  - T5 dev-post-work step 3 dry gate + renumber 0–9 (§4.8.5): RED (no "3 dry gate"/"## 3. Dry
    gate"/"check.sh") → step list, new §3 (C2 enumeration matching shipped check.sh f441a2af),
    headings 3→4…8→9, 5 internal cross-refs, dev-ledger-gate.sh §8→§9 messages (C3) → GREEN;
    stale-ref grep (`step 5`/`steps 1-5`/`0–8`/`Step 8`) = 0 hits; headers 0–9 contiguous; suite
    37. Commit `dd85ecf1`.
- [x] Step 3 (verify before done — `superpowers:verification-before-completion`): DONE — every
  task's proving command run FRESH; claims made only on captured output/exit codes. Gate-canary
  acceptance (T10) recorded below IS the phase's behavioural proof (string-grep ≠ behaviour):
  - Hook matrix vs the REAL edited `require-selfverify.sh`: plan without REUSE-CATALOG → **exit=2**
    (stderr "missing required gate 'REUSE-CATALOG'"); with the line → **exit=0**; non-plan commit
    (only src.txt) → **exit=0**; `*-design.md` staged → **exit=0** (design exclusion).
  - Ledger commit-gate (`commit-ledger-gate.sh`, the terminal enforcement all four dev-* skills
    share) §5 pipe-test: incomplete ledger (`- [ ]`) → **exit=2**; complete → **exit=0**; commit
    with no ledger staged → **exit=0**; non-commit command → **exit=0**.
  - `tooling/dry/check.sh` green baseline: **EXIT=0**, "ast-grep scan: OK (canary hit)", "== dry
    gate: GREEN ==", 86 pairs/0 new, all size ratchets OK; `git status` clean after (idempotent).
  - Dry-gate violation canary: `apps/_dry2_canary_probe.py` (dynamic internal import) → **EXIT=1**,
    "error[ban-dynamic-internal-import]", "dry gate: RED"; probe removed → **EXIT=0**, "GREEN";
    `git status --short` EMPTY. The step-3 gate provably trips on real debt and self-heals.
  No `superpowers:systematic-debugging` needed — no failures/surprises arose.
- [x] Step 4 (checkpoint commits): DONE — one small single-purpose commit per green task
  (T1–T5 shas above); stage + commit issued in SEPARATE Bash calls with explicit pathspecs
  (hook gotcha #80). `git log dry-2` is the durable progress ledger.
- [x] Step 5 (divergence/scope): DONE — no plan step proved wrong; reality matched (all anchors
  quoted in the plan matched the current skills verbatim). No files touched beyond the plan's
  named set (5 skill/hook .md/.sh + 1 test). No `CLAUDE.md` edit. Owner-governance boundary held:
  only the §4.8 texts + the C1/C2/C3 applied-syncs were edited.
- [x] Step 6 (pre-hand-off self-audit): DONE — the only Python artifact is
  `tests/tooling/dry/test_gate_wiring_drift.py` (5 source-grep asserts, fully annotated
  `_read(rel: str) -> str` / `_ROOT: Path` / tests `-> None`, zero try/except): `tighten-types`
  → nothing loose; `try-except` → no blocks to narrow. ruff check + ruff format --check + mypy on
  the file → all clean. NOT a mechanical move (no file renamed) → `/prove-pure-move` N/A. No bot
  feature/system-spec/manager-skill/brain touched (dev-side tooling, design §4.10) → doc-finalize
  N/A. T6–T9 harden rollout (skill-creator → /harden-skill per skill): quick_validate all four →
  "Skill is valid!"; description/trigger verdict = NO change (all four gate on the stage —
  "NEXT says X"; §4.8 edits are intra-stage — C5) → no run_loop eval; harden §2 reality audit
  clean (every path ref across the four skills resolves, incl. new `dry` skill / dry-registry.md /
  check.sh / baseline.json / RULE_TEMPLATE.md); §3 `## Step ledger` mandate present in each; §4/§5
  commit-gate already installed, §5 matrix proven (no hook clobbered into main worktree per C6);
  §6 static OK (dev-design 175 / dev-plan 205 / dev-execute 82 / dev-post-work 95 lines, all
  <500, frontmatter valid). No harden edits needed → four no-diff passes (nothing committed).
  Post-audit drift-locks green (5 passed), tree clean.
- [x] Step 7 (finish): DONE — full `uv run pytest tests/tooling/` → 37 passed; this Execute
  ledger written; hand-off updated `NEXT: Post-work` (applied-sync C1/C2/C3 + C7 in Owner-proposals);
  backlog row synced; committed in a separate docs commit. Full `pytest tests/` belongs to
  Post-work step 0 (plan test-scope). Not merged/deployed — owner-gated.

## Addendum — owner-requested follow-ups (same session, owner-authorized in chat 2026-07-09)
Owner reviewed the 4 Execute remarks and ordered all fixed («можешь все 4 сделать по порядку…
reuse-gate тоже»):
1. **Reuse-verdict enforcement** (commit `47829548`, TDD RED→GREEN): `require-selfverify.sh`
   gained a design gate — a NEWLY ADDED `docs/development/plans/*-design.md` without a literal
   `Reuse verdict:` line blocks the commit (`--diff-filter=A`; modified old designs exempt);
   bypass guard extended to untracked design docs in combined `add && commit`; dev-design §3
   names the literal-line requirement, §11 Step-3 ledger line must name the verdict; +2 drift-lock
   fns (7 total). Live matrix: no-verdict→**exit 2** · with-verdict→**0** · modified-old→**0** ·
   combined-untracked→**2**; plan-gate regression **2/0**; `bash -n` OK.
2. **Rollout re-pass on the edited dev-design**: quick_validate → "Skill is valid!"; 178 lines
   (<500); trigger verdict unchanged (intra-stage edit); 7 drift-locks green.
3. **Full suite**: `uv run pytest tests/` in the worktree → **6071 passed, 1 xfailed, 26.15s**.
4. **Gates-live-at-merge**: no code fix possible pre-merge (C7 — sessions load from master);
   hand-off GOTCHAS already instruct Post-work to call `bash tooling/dry/check.sh` by explicit
   worktree path; merge stays owner-gated AFTER Post-work.
