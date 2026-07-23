# Ledger — selfheal-ф5 (CLAUDE.md rewrite) · Execute session (2026-07-23)

Stage: Execute. Work commits: `81f3d75b` (plan amendment) · `9074b8f1` (T1) · `e6aac815` (T2) ·
`1382bf90` (plan amendment) · `a8bbdd2d` (T3, owner «да») · `620a76af` (T4, owner «ok») ·
`69f8cdf2` (T5) · `4954102c` (T6).
(The Plan-session ledger is in git history at `efbde77e`.)

## Step ledger
- [x] Step 1: DONE — `superpowers:executing-plans` invoked; plan read end to end; todo per task;
  `git log efbde77e..` checked — zero ф5 tasks pre-done, clean resume point. look-back: re-checked
  the working tree was clean at start (it was; a foreign dirty file
  `docs/development/conveyor-5-brain-case-bank.md` appeared MID-session from outside — left
  untouched, every commit staged explicit paths, never `git add -A` after it appeared).
- [x] Step 2: DONE — TDD per task, RED before GREEN each time: T1 citation guard (RED after the
  backtick amendment: 1 offender `dependency-injection.md`; GREEN post-move), T2 anchors (RED: 2
  offenders `process.md` + `dev-hand-off`; GREEN post-repoints), T3 battery case 8c (RED on the
  INSTALLED gate — exit 0 where 2 wanted — the asymmetry proof; ALL PASS post-install), T4 shape
  test (RED: header `# Call Bot`, no compact section; GREEN at 31 lines), T5 anchor (RED: 1
  offender `selfheal.md`; GREEN post-flip), T6 grep-RED (`owner-governed` lines 76+78; 0 hits
  after). No new public Python symbols (test functions only — glossary N/A). look-back: the ONE
  vacuous-green trap (T1 anchors vs backticks) was caught by refusing to accept an unexpected
  PASS — plan amended (`81f3d75b`) BEFORE any estate file moved; nothing else surprised.
- [x] Step 3: DONE — every task's proving command run fresh + full + unpiped before its commit:
  guard-test runs, battery runs (installed AND staged), `pytest tests/` after every task —
  7641→7642 passed, 1 xfailed, throughout. Purity proofs: T1 multiset 33004=33004 (2 intended
  pairs: heading rank, DI citation); T2 33004→33001 (−3 = the dying `## Stack` duplicate lines;
  every `<`/`>` an enumerated repoint). look-back: `/prove-pure-move` itself mis-fired (scans
  gitignored trees, 2.5MB phantom output) — replaced by the identical multiset over `git grep`
  at both refs, defect journaled (repair 134), not walked past.
- [x] Step 4: DONE — 8 checkpoint commits, one per task/amendment, each single-purpose, each
  independently revertable; T3's revert note (sha regeneration) recorded in its commit. look-back:
  commit granularity matches the plan's rollback lines; no mixed move+reword commit exists.
- [x] Step 5: DONE — three plan divergences found; STOPPED and amended the PLAN first each time
  (dev-execute §5): backtick-blind anchors (`81f3d75b`), battery case-number collision 9→8c/8d/8e
  + whole-hooks-dir staging (`1382bf90`). No design divergence. No file outside the plan's map
  touched. look-back: all three amendments narrate WHY in the plan itself (clarify 9 + T3
  amendment note) so Post-work reads one document, not chat history.
- [x] Step 6: DONE — self-audit on the whole diff: only Python touched is
  `tests/test_selfheal_guards.py` — `ruff check` clean, `mypy` clean (tighten-types: constant
  style mirrors the neighbouring `_DEAD`, mypy infers `tuple[str, ...]`; try-except: one block,
  `read_text` only inside `try`, narrow `(OSError, UnicodeDecodeError)`). Doc-skills: harden
  `self-check.md` READ IN FULL and run for T6 (§1 5/5, §2 10 passed, §3 house-numbers only,
  §4 green + 81<100 lines, §4b empty diff; §5 probes SKIPPED — 2-bullet part-file edit, subagents
  forbidden at Execute); `spec-template.md` N/A — T5 Step 3 spec check proved no
  `docs/system/tooling/selfheal.md` edit needed (`grep -n "CLAUDE"` → 0 hits);
  `user-template.md` / `brain-template.md` N/A — no user-facing feature, no brain touched.
  look-back: the phase is text-restructure — no runtime code path exists to audit beyond the
  guard file; verified by the diff file list itself.
- [x] Step 7: DONE — this ledger + hand-off `NEXT: Post-work` + backlog row, committed together
  (pre-authorized). look-back: hand-off carries the NEW gotchas (inert hooks this session —
  repair 138; foreign dirty file; §5 probes deferred) so Post-work inherits them explicitly.

## Session findings (for Post-work)
- Repairs journaled this session: **134** (`/prove-pure-move` scans gitignored trees — proposal:
  `git grep` at both refs), **138** (session launched from `/root` ≠ repo root → ALL repo hooks
  inert for the entire session; gates satisfied by construction — battery + staged guards — but
  the accountability layer never fired; proposal: session-start warning when git toplevel ≠
  `CLAUDE_PROJECT_DIR`).
- Foreign uncommitted change sitting in the tree (NOT mine, untouched):
  `docs/development/conveyor-5-brain-case-bank.md` (+14 lines, «F2-65» note, owner-dated
  2026-07-23) — needs an owner word on who commits it.
- Naked promises relocated AS-IS into `architecture.md` (500ms, Redis-state) — pre-existing
  guard debt, surfaced per plan §Norms, deliberately NOT "fixed" silently.
- harden self-check §5 zero-context probes deferred to Post-work (subagent fan-out is allowed
  there) — run them over the edited `claude-md.md` if Post-work sees fit.
