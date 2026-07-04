---
name: dev-execute
description: Run the Execute stage — implement the approved plan task-by-task with TDD, verify every change, commit each green task. Invoke when the phase hand-off's NEXT says Execute.
---

# Execute — implement the plan task-by-task, TDD, verified

Runs in ONE main-context session. Subagents FORBIDDEN at Execute (house rule); all work on
`master` (no feature branches / worktrees).
**HARD RULE — if you are EVER unsure, STOP and ASK the owner. NEVER invent or guess** a fact,
file, name, behaviour, or decision. Ground every line in the plan + design + the actual code +
the relevant skill — never model memory.
**MANDATORY skills — INVOKE them, do NOT deliberate or skip** (the only judgement is WHEN each
fires per the steps, never WHETHER): `superpowers:executing-plans` (once — §1) ·
`superpowers:test-driven-development` (every task — §2) · `superpowers:verification-before-completion`
(every completion gate — §3) · `superpowers:systematic-debugging` (every failure/surprise — §3) ·
`tighten-types` + `try-except` + `/code-review low` (end self-audit — §6) ·
`context7` (any unfamiliar library / API — §2). Plus the domain skill for each file touched (the plan's skill list).

## 1. Start — `superpowers:executing-plans`
Load the plan, review it critically, build one todo per task. Check `git log` + the plan for
already-done tasks — NEVER redo completed work (the §4 checkpoint commits are your resume point).
Skip that skill's worktree / subagent / merge sub-steps — house rules.

## 2. Each task — TDD (`superpowers:test-driven-development`)
- RED: write ONE failing test for the behaviour; run it; confirm it fails for the RIGHT reason.
- GREEN: the MINIMAL code to pass (YAGNI — no extra features). Run the test → pass; run the
  suite (the plan's test-scope) → still green.
- REFACTOR: clean up while green; no new behaviour.
Write strict-typed / narrow-except / logged code AS YOU GO — per the plan's per-task shift-left
spec; read the relevant domain skill for the file you touch (the plan's skill list says which:
postgres / async / fastapi / structured-logging …). Unfamiliar library / API → `context7`
(current signatures, not memory).

## 3. Verify before claiming "done" (`superpowers:verification-before-completion`)
The completion GATE (distinct from the TDD loop's iterative runs):
- Run the task's proving command FRESH + FULL; read output + exit code — claim done ONLY on that
  evidence, never "should pass". (TDD's RED step already proved the test catches the behaviour.)
- Any failure / surprise → `superpowers:systematic-debugging` (root cause FIRST; NEVER edit the
  test to go green; never guess-patch).

## 4. Checkpoint commit (pre-authorized — do NOT ask)
Commit each green task as a small, single-purpose commit. `git log` is the durable progress
ledger — it (plus the plan) is what you trust after a context compaction; re-running done tasks
is the costliest failure.

## 5. Divergence / scope
- Plan step wrong, or reality differs → STOP. Amend the PLAN first (say so, commit it), then the
  code — never drift silently. If the DESIGN itself is wrong → STOP, return to Design.
- Touching files the plan did NOT name (esp. config / deploy / deps / security) → STOP, confirm
  scope with the owner.

## 6. Pre-hand-off self-audit (once, on the whole diff)
Run the per-file audit skills over everything you changed: `tighten-types`, then `try-except`.
Re-run the suite → green; commit the cleanups. This is the shift-left pass so Post-work's
`/lint` → `/test-quality` → `/audit` CONFIRM rather than repair.
**Cheap bug-pass on the final diff.** Invoke `/code-review low` (the built-in skill; `low` is
MANDATORY — a single-context, high-confidence-only pass. Without a pinned level it inherits the
session's effort and fans out dozens of agents ≈ millions of tokens, duplicating Post-work's
`review-pr` — proven 2026-07-04, a 3M+-token run. The broad multi-agent sweep belongs to
Post-work ONLY; `ultra` is paid and owner-triggered only) on the phase's WHOLE diff. VERIFY every finding
against the actual code before acting: confirmed real bug → fix it through the normal §2 TDD loop
+ §3 gate; refuted → drop it; design-level question → carry it to the hand-off for the owner.
Zero findings is a fine outcome — this pass confirms the diff, it never pads work.
If this phase is a PURE MECHANICAL MOVE (git mv + import rewrite, zero intended logic change),
ALSO run `/prove-pure-move <pre-phase commit>` and confirm only expected-noise differences
(path-strings in docstrings/patch literals · cosmetic line-wraps · intended shim/re-export
deletions). This guard is mandatory ONLY for mechanical-move phases — on a normal logic-changing
phase the diff is large BY DESIGN, so a big diff there is expected, not a signal.
For a phase that moves NON-`.py` files (markdown/brain/SQL relocation), pass the extensions as a
2nd arg, e.g. `/prove-pure-move <pre-phase commit> md` (default is `py`). If the phase also COPIES
files rather than only moving them, the copies show as added (`>`) lines — not a violation; eyeball
that every `>` is an intended copy.
**Finalize the feature's docs.** Finalize the system spec, manager skill, and any brain to 100%
match shipped code; run each skill's self-review gate (`dev-system-spec` · `dev-manager-skill` ·
`dev-ai-brain`).

## 7. Finish
All tasks done and the suite green (from §6). **Step ledger (BLOCKING) — write `docs/development/ledger.md`:**
a `## Step ledger`, one line per step §1–§7 — `- [x] Step N: DONE — <evidence>` or
`- [skip] Step N: SKIPPED — <reason>` (no `- [ ]` left); `git add docs/development/ledger.md`. THEN update
the phase hand-off (`dev-hand-off`) `NEXT: Post-work` + the backlog row, commit them
(pre-authorized) — the commit is blocked until the ledger is complete (a hook enforces it —
accountability, not truthfulness) — `/clear`. Do NOT merge / PR — the Post-work chain owns that.
