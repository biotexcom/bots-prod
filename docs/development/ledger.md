# Ledger — lab-acceptance-queue · EXECUTE session E3 (2026-08-06/07), COMPLETE

Session model **Opus 5 (1M)** — matches the owner's 2026-08-06 call (E1/E2/E3 on Opus 5) and
`agent-models.md`'s Plan/Execute row. Checked against the table at session start; no mismatch to
report. Subagents were NOT used for any stage work (`process.md` hard boundary) — no dispatch of
any kind ran this session.

**Range worked: T0 (reconcile) + T32 → T46. ALL of E3.** `cdf996f1d`…`d3da94c9d`, seventeen
commits (fifteen task commits + one mid-session hand-off + this one's predecessor). The session
ran in two parts across a context compaction; part 1 stopped at T40 and handed off, the owner
said «да заканчивай полностью часть 3», and part 2 finished T41→T46.

Suite at HEAD: **9711 passed, 7 skipped, 1 xfailed, 0 failed** (`uv run pytest tests/`, 39.77s);
`uv run mypy apps libs main.py` **Success, 681 files**; `mypy tests/` **25** (ceiling 27, not
lowered — the shrink is tree churn, not a fix of mine);
`uv run pytest tests/tooling/dry -q` **196 passed**;
`uv run pytest tests/test_rule_guards_drift.py -q` **13 passed**;
`ruff check` clean on every touched tree.

**THE LIVE GATE WAS NOT PASSED.** The owner opened this session with «execute the plan E3 part»,
which is his word to START — not the gate itself. Its three items (message **608** in
`-1004349282840`, the client-update announcement, messages **2328**/**2329** in
`-1004395148425`) are unchanged and still his. Recorded in the plan's E3 T0 block.

## Step ledger

- [x] Step 1 (`superpowers:executing-plans` — load, review critically, one todo per task):
  DONE — invoked the skill; read the plan's §0 briefing, §4 norms, §5 clarify log, §6 graph, §6a
  the session split and every T32–T46 body, plus the hand-off in full including its
  `## NOT DONE / residual`. Built one task per T32–T46 via TaskCreate and worked them in order.
  Checked `git log` first: E2's nineteen commits were present and nothing from E3's range had
  landed, so no task was redone; after the compaction I re-read `git log` again before resuming
  at T41, for the same reason.
  look-back: did I call everything the skill asks for? Yes, minus its worktree / subagent / merge
  sub-steps, which the house rules override. What I nearly missed: §6a's instruction that T0 runs
  at the head of EVERY session — it is what surfaced D-E3-1 and D-E3-2, both of which shrank a
  task's scope before I wrote a line.
- [x] Step 2 (TDD per task): DONE — RED first on every task that could have one. The exempt
  trivially-red cases were the new-module ImportErrors (T34's `translator.py`, T35's `mirror.py`
  and the mirror handler, T37's `deletion_feed.py`, T41's `fate_seams.py`). Genuine REDs that
  changed the CODE rather than the test: T32's missing 🗂 button and its missing twin-room anchor;
  T33's `reschedule_of` and `adopt_surfaces`; T35's `SkipHandler` (without it the mirror consumed
  every line and silently switched off the board's file intake); T36's `allowed_updates`; T40's
  unconditional `conductor.submit`; T41's sink write, which had to MOVE from the deleted ✅ press
  to the posted answer or the manager's badge would never light again.
  look-back: did I ever edit a test to go green instead of the code? The closest call was T32's
  four card-sync order assertions. I checked first whether the ORDER was incidental — it is not:
  the topic card's 🗂 link carries the board card's message id, so the board copy has to be
  painted first, and the tests carry that reason in a comment now rather than a silent flip.
- [x] Step 3 (`verification-before-completion` / `systematic-debugging`): DONE — every task ran
  its own test path, then the FULL `uv run pytest tests/` unpiped before its commit, plus
  `uv run mypy apps libs main.py` after every task touching `apps/`/`libs/`. No proving command
  was read through a pipe. Every failure was root-caused before any edit: dishka validating the
  WHOLE graph at build (nine test containers needed `RoomsProvider` + `LlmUsageProvider`); a
  `TYPE_CHECKING` import under `from __future__ import annotations` resolving to a NameError
  inside `@inject`; `jsonb_set` refusing a scalar (the pool's production JSON codec encoding a
  Python `str` as a JSON string); aiogram's `edit_date` being an int, not a datetime; and the
  worst of them, `relay_by_confirm` reading a `[[CONFIRM]]` marker T41 had just deleted from the
  brain — a check that would have blocked every CORRECT reply, found because the suite went red
  and not because anything in the plan predicted it (A-E3-23).
  look-back: what did I take at face value? The plan's «T39 adds five mock routes» — T0 measured
  four of them already present. And the `@inject` container requirement, which I only learned by
  running T40's first test; that is what produced the `submit_lab_dialog_line` extraction.
- [x] Step 4 (checkpoint commits, explicit pathspec): DONE — fifteen task commits, each a single
  task, each committed by explicit pathspec, with the dry gate's auto-staged
  `docs/system/dry-symbols/*` named in the same pathspec.
  look-back: **one slip, caught and checked.** T35's commit used `git commit -a` after an explicit
  `git add` of its new files — the skill forbids `-a`. I read `git show --stat` immediately: all
  24 files belonged to T35 and nothing foreign rode along, so the commit stands. Every later
  commit went back to an explicit pathspec. The recurring friction worth naming: `git add X &&
  git commit …` in ONE Bash call is evaluated by the ledger-gate hook BEFORE it runs, so the
  staged copy it reads is the stale one and the gate blocks; `git add` must be its own call.
- [x] Step 5 (divergence → amend the plan first): DONE — every divergence is written into the plan
  before or with its code, and each is named in its commit body. Recorded: T0's two measured
  divergences (D-E3-1, D-E3-2) and twenty-six execute-time amendments A-E3-1…A-E3-26.
  look-back: was anything changed silently? Three shape changes deserve the next session's eye,
  and all three ARE recorded: `SendService` lost its raw `Bot` (A-E3-6); the dialog handler's body
  moved to a module-level `submit_lab_dialog_line` (A-E3-17); and `FateHookSeams` left
  `observer_proposals.py` for a new `libs/flows/fate_seams.py` because the former crossed the
  1000-line cap (A-E3-20) — an extraction the plan did not ask for, done rather than suppressed.
- [x] Step 6 (self-audit over the whole diff): DONE — deferred in part 1 on purpose (auditing a
  half-diff would only have to be re-run) and executed here over the whole `a80677832..HEAD`.
  `tighten-types`: all 40 production files scanned for Any / bare containers / Optional[] /
  missing returns; every hit is an established idiom this phase did not introduce
  (`dict[str, Any]` on JSONB payloads, MCP input schemas, `log_extra`), the phase's own new
  modules have ZERO hits, and the only `# type: ignore`s added anywhere are four narrow ones in
  tests — nothing to change. `try-except`: every try/except the phase added, read in full; two
  broad `except Exception` catches, both deliberate boundary catches that log at ERROR and carry
  their reason in place (`fate_seams.dispatch_answer_posted`, `observer._delete_twin`), the rest
  narrow by type — nothing to change.
  **Doc skills invoked, one per row of plan T45's table** — `spec-template.md` (read in full) for
  `docs/system/apps/lab/general-board.md` · `intake.md` · `logging-events.md` · NEW
  `docs/system/libs/rooms.md` · NEW `docs/system/tooling/tg-rooms-mcp.md` ·
  `docs/system/apps/potential/{main-card,lab-receive,producer-dialog,logging-events,track-b}.md` ·
  `docs/system/libs/flows/topic-turns.md`; `user-template.md` (read in full) for
  `ai/surfaces/qa-assistant/lab/skills/lab-general-board/SKILL.md`. `brain-template.md` does NOT
  apply — T41's brain delta shipped inside T41's own commit, as the plan's task body directs.
  `/prove-pure-move` does not apply — E3 is a logic-changing phase.
  **Retired-behaviour sweep — phrase list and hits.** Phrases: `topic sweep` / `topic_sweep_*` ·
  `overdue_topics` · `12h`/`12-hour`/«automatic cleanup» · `relay duty` / `RelayDutyCheck` /
  `relay_duty` · `[[CONFIRM]]` / «confirm screen» · `run_turn_with_confirm_lift` ·
  `LAB_OPEN_QUESTION` / `OpenQuestion` · `cancel_reason` · 📅 «rescheduled» · «deleted at once» /
  «deleted immediately» · `[📋 Ro'yxat]` toggle · «she has not arrived yet» · `edit_card_caption_raw`.
  Grepped across the whole diff, `docs/system/**`, `ai/surfaces/**` and every touched file's
  comments. Hits outside the lab spec: 12, every one rewritten to the new truth or marked RETIRED
  in this phase. The doctor's own sweep, confirm lift and `[[CONFIRM]]` are untouched and each is
  now said so IN PLACE, so the next reader cannot mistake the lab's deletion for a park-wide one.
  look-back: what did the audit actually earn? Not a type change and not an except change — it
  earned the doc corrections, which is where the rot was. Three dry cards were making claims that
  had stopped being true (claim_guard denying the lab wires a self-check; group_sender missing
  `set_message_reaction`; observer_proposals still claiming `FateHookSeams`), and NONE of them
  would have been caught by the symbol re-grep, because every name they cite still exists. That
  is exactly the gap the prose sweep is for, and it is the second phase running where the sweep
  is the audit's highest-value half.
- [x] Step 7 (finish): DONE — this ledger, then the hand-off's `NEXT: Post-work` and the backlog
  row, both committed.
  look-back: did I call everything? One judgement worth stating plainly: T46's `mypy tests/`
  measured 25 against a ceiling of 27, and I did NOT lower the ceiling. `testing.md` §28 permits
  the re-baseline only «in the same commit as the fix» — the shrink here is other people's tree
  churn, not a fix of mine, so lowering it would claim credit for work I did not do and could red
  a parallel session's in-flight branch. Recorded as a finding instead. What I checked before
  writing the hand-off: `git log` for the exact commit range, the full suite and mypy fresh for
  the evidence lines, and `cards_freshness` to confirm the 30→25 stale drop is real.

## NOT DONE / residual

- **The LIVE GATE is unpassed** (above). It is the owner's, not this session's, and Post-work must
  not treat any of the fix half as accepted-in-production because of it.
- **`mypy tests/` ceiling stays 27** while the tree measures 25 — deliberate, reasoned in Step 7.
- **25 dry cards still read STALE** (down from 30). Every one belongs to a component this phase
  never touched; restamping without re-reading is the one thing the stamp exists to prevent.
- **31 tree-wide files remain unformatted** by `ruff format` and 30 ruff findings remain, all in
  files outside this phase's diff. Left alone on purpose — a formatting sweep of other phases'
  files inside this commit range would bury the phase's own diff.
- **`TopicGroupTemplates.use_buttons` is now DEAD** — no consumer anywhere in `apps/` or `libs/`
  since the lab's General opened (only its own bilingual test references it). Not deleted here:
  it is outside this phase's scope and belongs in the selfheal queue.
- **`tooling/mcp/tg_rooms` has no dry card** even though the plan's BUILT-NEW list names it. Its
  spec (`docs/system/tooling/tg-rooms-mcp.md`) IS written; the card is skipped because the dry
  catalog indexes reusable `apps/`+`libs/` components and the machine-auxiliary `tooling/` tree
  has no card anywhere else in the catalog — adding the first one is a catalog-scope decision,
  not a phase deliverable.
