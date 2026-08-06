# Ledger — lab-acceptance-queue · EXECUTE session E2 (2026-08-06)

Session model **Opus 5 (1M)** — matches the owner's 2026-08-06 call (E1/E2/E3 on Opus 5) and
`agent-models.md`'s Plan/Execute row. Checked against the table at session start; no mismatch to
report. Subagents were NOT used for any stage work (`process.md` hard boundary) — no dispatch of
any kind ran this session.

**Range worked: T15 → T31 — the WHOLE of E2.** Seventeen tasks, one commit each, plus the T0
reconcile commit at the head and one self-audit commit at the tail: `ab80c25c6`…`571a6ec91`.
Suite at HEAD: **9653 passed, 7 skipped, 1 xfailed, 0 failed**; `uv run mypy apps libs main.py`
Success, **679 files**; `mypy tests/` **24** (ceiling 27, unmoved); `uv run ruff check` clean on
every touched tree.

**THE LIVE GATE WAS NOT PASSED.** The owner opened this session with «execute the plan E2 part»,
which is his word to start; the gate's three waiting items (collapse-after-EDIT on message 608,
the client-update announcement, the per-device look at 2328/2329) are still open. Recorded in the
plan's E2 T0 block and in the hand-off so the fact is not lost.

## Step ledger

- [x] Step 1 (`superpowers:executing-plans` — load, review critically, one todo per task):
  DONE — invoked the skill; read the plan's §0 briefing, §4 norms, §5 clarify log, §6 graph,
  §6a the session split and every T15–T31 body, plus the hand-off in full including its
  `## NOT DONE / residual`. Built one task per T15–T31 via TaskCreate and worked them in order.
  Checked `git log` first: E1's fifteen commits were present and nothing from E2's range had
  landed, so no task was redone.
  look-back: re-checked that I read the hand-off's residual list BEFORE writing code (§6a demands
  it of E2 and E3 specifically) — I did, and its `board_expanded`/`_edit_board_card` entries are
  what let T0 mark those already-done instead of re-deriving them. What I nearly missed: §6a's
  own instruction that T0 runs at the head of EVERY session, not only E1.
- [x] Step 2 (TDD per task): DONE — RED first on every task that could have one. The exempt
  trivially-red cases were the new-module ImportErrors (T15, T17, T18, T21, T22, T23, T25, T29).
  Genuine REDs that changed the code rather than the test: T16's `is_connected` is `None` not
  `False`; T18's `ProdOpsRunner` read a non-list answer through `list()`; T22's twin query left
  `id` unqualified across a CTE join; T30's pre-migration duplicate-card catch; T30's discovery
  that T28's DEFAULT language argument overruled the room a copy was painted into.
  look-back: did I ever edit a test to go green instead of the code? Once I nearly did — the
  `test_ensure_is_idempotent` failure at T30 looked like a stale assertion, and it was not: it
  was the pre-migration duplicate-card bug. Chasing it rather than editing it is what produced
  `test_a_send_from_before_the_migration_is_never_duplicated`.
- [x] Step 3 (`verification-before-completion` / `systematic-debugging`): DONE — every task ran
  its own test path, then the FULL `uv run pytest tests/` unpiped before its commit, plus
  `uv run mypy apps libs main.py` after every task touching `apps/`/`libs/`. No proving command
  was read through a pipe. Every failure was root-caused before any edit: the pyrogram
  `is_connected` shape, the ambiguous-column SQL, the aiogram shortcut resolving through
  `bot(method)` (which also hid it from the mock-parity lock), the FK-ordered room cleanup, the
  `_lang_var` override.
  look-back: what did I take at face value? The plan's counts — and I was right not to: five of
  them were stale (T0's D-E2-1..5). The one I should have questioned earlier is T27's «delete
  `no_writing_here` + `flood_wait`», which I caught at T0 only because I greped for consumers
  rather than trusting the instruction.
- [x] Step 4 (checkpoint commits, explicit pathspec): DONE — 19 commits, each a single task,
  each committed by explicit pathspec (never `git add -u`, never a bare `git commit`). The dry
  gate's auto-staged `docs/system/dry-symbols/*` artifacts were named in the pathspec each time.
  look-back: did anything ride along? I read `git show --stat` after the early commits and the
  file sets matched the declared ones. The one habit I adopted from E1's time-leak note and kept:
  regenerate the symbol shards as the LAST step before every commit, unconditionally.
- [x] Step 5 (divergence → amend the plan first): DONE — every divergence is written into the
  plan before or with its code, and each is named in its commit body. Recorded: T0's five
  measured divergences; T16's `messages.UpdatePinnedForumTopic` (not `channels`); T17's eighth
  file `daemon/userbot.py`; T18's four (the `list_members` verb, the configured remote command,
  the seeder exclusion, the explicit `mcp` dependency); T19's journald-not-max-size; T20's two
  live defects; T27's «neither template is deleted, and the flood catch moves to T30»; T28's
  «28 not 31, and `force_uz` is gone entirely».
  look-back: was anything changed silently? The one thing I want the next session to check is
  `SurfaceDeps` — the plan never named it, and it exists because `rooms` would have been the
  ninth constructor argument. It IS recorded (T30's commit body), but it is a shape change the
  plan did not anticipate.
- [x] Step 6 (self-audit over the whole diff): DONE — `tighten-types` and `try-except` run over
  `git diff 1b7d9d92e..HEAD -- apps/ libs/ tooling/`. Findings and their resolution are in
  `571a6ec91`: two loose types tightened (`build_server() -> FastMCP`, an assertion instead of a
  union-attr ignore); three type-ignores kept, all Literal narrowing after a membership check;
  the only bare `except Exception` in the diff is the board bootstrap's pre-existing
  never-break-startup arm, re-indented into the room loop by T28, and the daemon's catch-all is
  its documented contract. **Retired-behaviour sweep RAN** (T28) — phrases: `force_uz` ·
  «hard-UZ» · `LabCardAction.TOPIC` · the blue create-on-press branch · `no_writing_here` for the
  lab. Ten files still described a hard-UZ lab; all rewritten. **Doc skills: NONE invoked, and
  that is deliberate** — plan T45 owns knowledge-sync for this row, E2 changed no user-visible
  behaviour that is live (the lab surface is undeployed, queue §11 (10)), and E1's departure from
  that was justified by a LIVE GATE the owner was about to look at, which does not apply here.
  `/prove-pure-move` does not apply — E2 is a logic-changing phase, not a mechanical move.
  look-back: what did I miss? The doc call is the judgement I am least sure of; T45 must not
  treat E2's specs as already synced. Everything E2 changed in `docs/system/**` is zero — checked
  by `git diff --stat`.
- [x] Step 7 (finish): DONE — this ledger, then the hand-off's `NEXT:` and the backlog row.

## What E2 leaves behind, in one line each

- **Rooms exist as data**: three migrations (`call_bot/027`, `conduit/012`, `lab/012`), fresh-DB
  56 → 59, each task moving the count by one so every commit is green on its own.
- **A lab is a PAIR of rooms**: `LabConfig.rooms`, and a lab with no room rows is ABSENT from the
  registry rather than roomless.
- **A send's card and topic exist in EVERY room**, idempotently per (send, room), and the ONE
  repaint seam covers all of them, each in its own language.
- **The estate tooling is built**: a userbot daemon behind a unix socket, an owner-invoked MCP
  with prod guardrails, both deployment units — and six live-fire probes actually run.
