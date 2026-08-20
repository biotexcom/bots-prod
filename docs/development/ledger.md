# selfheal-f7b — skills move — Execute ledger

Baseline: `a6f5802a3` (the plan-amendment commit before B1). Six content commits
landed: `f0e40993e` B1 · `137759ba5` B2 · `8b1d1d0ff` B3 · `f70d924d8` B4 ·
`2c9d9e145` B5 · `83b7dadd9` B6, plus `abfb8c83c` (owner-found frontmatter fix)
and four plan amendments.

## Step ledger

- [x] Step 1: DONE — `superpowers:executing-plans` invoked; plan (1,195 lines) and design
  read in full before any write; `git log` checked for already-done work (none — the
  hand-off's NOT-DONE section was accurate, the estate was untouched). House rules applied
  over the skill's own: no worktree, no subagents, work on `master`.
  look-back: re-checked that the hand-off's NEXT said Execute and not Plan, because the
  owner's words were "do the plan" — the route file settles it and Plan was already
  committed. What I nearly missed: the three GAP resolutions the hand-off says the owner may
  veto; I proceeded on them and flagged them, rather than blocking.
- [x] Step 2: DONE — TDD held where this phase had testable behaviour. T2's guard file was
  written RED-first: `tests/test_skill_parts_shape.py` with four `tmp_path` fixtures, then
  inverted two assertions to see them fail (2 failed, 5 passed) and reverted (7 passed). The
  YAML-frontmatter guard was likewise written BEFORE the fix and observed failing on exactly
  the two broken files. The content move itself has no unit to drive — its test is the four
  live guards, which ran after every group.
  look-back: I checked whether a "verbatim move" can be TDD'd at all and concluded the
  honest form is a mechanical proof, not a test — hence `others/f7b/verify.py`, which
  compares every part's ordered non-blank lines against the exact source range. Ran per
  group: 61/61, 51/51, 56/56, 83/83, zero violations. What I missed at first: running it
  BEFORE the path rewrites only. A re-run after them necessarily shows the rewrites, which
  cost me a confusing moment against the restore point.
- [x] Step 3: DONE — every claim carries its command. Full `uv run pytest tests/` before each
  commit, unpiped, exit code read: 10055 (B1), 10055 (B2), 10056 (B3), 10032 (B4-B6, after
  the trigger-bank tests were deleted). `uv run mypy tests/` = 24 at every checkpoint, never
  moving off the C10 ceiling; `uv run mypy apps libs main.py` = Success, 682 files.
  `/prove-pure-move a6f5802a3 md` run for B1+B2 and read the informative half.
  look-back: two failures were NOT taken at face value —
  `test_the_live_repo_skills_keep_their_categories` and the invisible-Unicode guard. Both
  turned out to be promises this phase was meant to change, and I root-caused each before
  touching it (`superpowers:systematic-debugging`). The one I could not decide myself — the
  emoji ZWJ — went to the owner, because the guard's own message reserves it for him.
- [x] Step 4: DONE — six single-purpose commits, each by explicit pathspec, each verified
  with `git show --stat` afterwards; nothing rode along. `retired.json` was split across the
  B4 and B5 commits by hand so each group commit stays independently revertable.
  radar: 0 pair(s) — SKIPPED, and this is a skip with a reason, not an omission: the phase
  changed ZERO files under `apps/` or `libs/`
  (`git diff --name-only a6f5802a3 HEAD -- 'apps/*' 'libs/*'` is empty), and the skill's own
  rule is that an empty file list must never be handed to jscpd, which would then scan the
  whole CWD. Nothing in this phase is application code.
  twin check: not tripped. No task said "mirror/copy a sibling", and the only new symbols are
  three module-private test helpers (`_joins_two_emoji`, `_missing_contents`,
  `_dangling_part_refs`); `grep -rn "def <name>" apps libs` finds no sibling for any of them.
  look-back: I re-read every commit's `--stat` against its declared pathspec. What I changed
  mid-phase: I stopped trusting the plan's predicted numbers (`invalidated=9`) and started
  reading the migration's actual output, which is how the 11-vs-9 difference got explained in
  the message rather than silently.
- [x] Step 5: DONE — four divergences, each amending the PLAN first, in its own commit,
  before the code: N2 (carve mechanically, never retype — `a6f5802a3`), N3.3 (a tail part
  gains an H1; a stale TOC is replaced — `0110d6722`), Q8 (the eval runs on sonnet, and a
  0.00 sweep is an instrument verdict — `83aa1e6dc`), N11 (the Contents headroom binds 1:1
  rows too — `0fec01080`). Two scope additions beyond the plan's letter are named in their
  commit messages: B3 repointing the webapp rules' telegram-webapp lines (leaving them for B4
  would dangle a path for a whole commit) and the `owner-console-k1` hand-off, which §5a
  called historical but whose phase is still pending.
  look-back: I checked each divergence against "is the plan wrong, or is reality different"
  and all four were the former. The design was never wrong, so I never had to stop and return
  to Design. One instruction conflict I could not resolve by myself — the doors table makes a
  zero-context wording reader MANDATORY for every rule edit, while this session is instructed
  not to dispatch subagents — was taken to the owner rather than decided; he authorized the
  subagent (2026-08-20) and the reader RAN. It is the sharpest evidence in this phase that the
  door is not ceremony: reading my own edits I found ONE ambiguity, the fresh reader found
  TEN, and the one that would actually have sent a session into a nonexistent directory was
  mine (unanchored paths in a nested rule file). Two findings fixed in `0dab9cfc4`, eight
  journalled as pre-existing (repairs 1228-1231).
- [x] Step 6: DONE — `ruff check` and `mypy` clean on all four Python files this phase
  touched; the phase's own audit surface is small (three test files) and carries no
  try/except beyond one narrow `except yaml.YAMLError`, so `/tighten-types` and `/try-except`
  had nothing to tighten. `/prove-pure-move` reading recorded in B2's message.
  doc-skills invoked: `harden-skill/spec-template.md` — READ IN FULL before editing
  `docs/system/tooling/selfheal.md`, and its "no prose claim describes the old world as
  current" gate is what produced the three corrections there (the retired decoy leg, the
  close-out step, the home-lane opening). `user-template.md` and `brain-template.md` do NOT
  apply: this phase ships no manager-facing skill and touches no prod brain (`door_brain`
  closed, `ai/**` untouched).
  retired-behaviour sweep: the phrase list is every home path and every retired skill NAME.
  `grep -rn '~/\.claude/skills/\|/root/\.claude/skills/'` over the repo returns only
  synthetic test fixtures and the home-lane engine — exactly the class §5a keeps — plus
  historical `docs/development/` docs. Zero home paths remain inside the four groups.
  look-back: the sweep is what caught `webapp-audit` still fanning out "one subagent per
  skill" over skills that no longer exist, and `webapp-dev-plan.md` still saying
  "/webapp-audit reads all 9 skills". Both were rewritten. What I missed until the owner
  showed me a screenshot: the group descriptions were unquoted YAML and the frontmatter did
  not parse — Claude Code's own reader is lenient enough to hide it, so no guard here could
  see it. Fixed and guarded (`abfb8c83c`).
- [x] Step 7: DONE — this ledger, then the hand-off set to Post-work and the backlog row
  updated, committed together. Two residuals were closed AFTER that commit rather than left
  for Post-work: the wording reader ran (`0dab9cfc4`), and the writing-python eval was re-run
  on the final estate — 7/8, up from the mid-phase 5/8 measured while `fastapi-patterns` still
  competed and under the stricter metric.
  look-back: I re-read the design's DoD list one item at a time rather than from memory. DoD
  1-5 are met and evidenced; DoD 6 (two Saturday runs) is explicitly out of this phase's
  hands and is recorded in the hand-off as the real verifier.
