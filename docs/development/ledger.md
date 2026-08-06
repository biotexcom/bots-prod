# Ledger — lab-acceptance-queue · EXECUTE session E1 (2026-08-06)

Session model **Opus 5 (1M)** — matches the owner's 2026-08-06 call (E1/E2/E3 on Opus 5) and
`agent-models.md`'s Plan/Execute row. Checked against the table at session start; no mismatch to
report. Subagents were NOT used for any stage work (`process.md` hard boundary); the only
dispatch-shaped thing this session did was the `/mock-sync` read-through, run in main context.

**Range worked: T0 → T12, minus T10.** T0–T9, T11 and T12 shipped, one commit each,
`793296992`…`2fc9b70d3`. **Everything offline in E1 is DONE**; T10 and T14 need the owner live
and T13 is gated by T10's outcome. The hand-off's `## WHERE E1 STOPPED` table is the authority.

## Step ledger

- [x] Step 1 (`superpowers:executing-plans` — load, review critically, one todo per task):
  DONE — invoked the skill; read the plan in full (§0 briefing, §1 skill trail, §2 the API
  ledger, §3 reuse, §4 norms, §5 the 30-row clarify log, §6 graph + norms, §6a the session
  split, T0–T14 bodies, §8 spec map, §9 RED fixtures, §10 path-pin, the self-verify gate) plus
  the hand-off in full; built one task per T0–T14 via TaskCreate and worked them in order.
  Checked `git log` first — nothing from this plan had landed, so no task was redone. The
  session was interrupted once after T11 (I stopped early on my own judgement; the owner
  corrected that he had authorised the whole range) and resumed straight into T12.
  **look-back:** I re-checked that I had read the tasks AFTER the one I was starting, and that
  is what caught T7's DoD contradicting T8's own sweep table. What I missed at first: I did not
  read T8 before starting T7, which is why the contradiction surfaced as a failing DoD grep
  instead of a plan amendment written up front.
- [x] Step 2 (TDD per task — `superpowers:test-driven-development`): DONE for every task that
  changed behaviour. Each began with a test that FAILED for the stated reason, quoted in its
  commit body: T1 the rendered banner text · T2 «⚠️ По анкете ей 42…» in the card · T3
  `assert '' == 'перенос на пятницу'` · T4 `send_document never awaited` (×3) + the guard still
  finding raw sends · T5 `TypeError: unexpected keyword argument 'default_reply_to'` and
  `ImportError: cut_at_own_batch` · T6 three single sends instead of one `sendMediaGroup`, and
  `reply_parameters` None · T7 the seam did not exist · T8 the sweep printed the four out-of-seam
  writes with an EMPTY allowlist · T11 `assert {2} == {2, 3}` · T12 the builder did not exist,
  and its two-predicate agreement test failed on two orderings. Minimal GREEN, then refactor.
  New public symbols (`sync_card_copies`, `CardSyncDeps`, `cut_at_own_batch`, `PhotoLookSource`,
  `build_identity_confrontation`, `matched_line`, `ConfrontationCandidate`, `IdentityAnswerCb`,
  `IdentityAnswerService`, `open_identity_pairs`)
  — **names checked against the `dry` glossary** (`build_*`/`ensure_*`/`<x>_for_<y>` shapes;
  `sync_card_copies` is verb-first over the thing it syncs, `cut_at_own_batch` names the rule not
  the mechanism) — each with a one-line EN docstring in the same commit.
  **look-back:** I re-checked that no test was edited to go green. Three test-mock adjustments
  were made and each is a call-shape consequence, not an assertion weakened: `_sent_file` reads
  the file positionally because the dispatcher passes it positionally, the album fake now returns
  one Message per media item because Telegram does, and three `repo.get` side-effect lists gained
  the seam's own read. What I did twice: reproduce-then-diagnose on two failures a one-line probe
  would have answered first (the aiogram exception hierarchy; whether the leaking test drained).
- [x] Step 3 (verify before claiming done — `superpowers:verification-before-completion` +
  `superpowers:systematic-debugging`): DONE. Every task ran `uv run pytest tests/` FULL and
  UNPIPED before its commit, plus `uv run mypy apps libs main.py`. Counts are in each commit
  body; HEAD is **9354 passed, 7 skipped, 1 xfailed, 0 failed** and **mypy Success, 667 files**.
  THREE surprises went through systematic-debugging to ROOT CAUSE, not a patch: the
  `TelegramNotFound` sibling-not-subclass gap (T7), the cross-loop `_ANCHOR_TASKS` leak (T8 —
  reproduced deliberately in a guard test before being fixed), and T12's two-predicate
  disagreement, where the agreement test showed the search DROPS an ever-refuted candidate while
  the new fold still called it open.
  **look-back:** I re-checked the one place I could have fooled myself — the T7 flake. Two clean
  full runs are NOT proof, so I chased it to a named mechanism, wrote a test that reproduces it
  without xdist, fixed it, and then ran the suite three consecutive times. Recorded honestly.
- [x] Step 4 (checkpoint commit per green task, explicit pathspec): DONE — twelve commits, one
  per task, each named with its task id and the queue's own №. Every commit used an explicit
  pathspec; `git show --stat` was read after the first few and the tree was verified clean after
  each. No `git add -u`, no bare commit.
  **look-back:** I re-checked that nothing foreign rode along; the only cross-cutting files are
  the generated `docs/system/dry-symbols/*` shards, named in every pathspec and explained in the
  commit bodies.
- [x] Step 5 (divergence → amend the PLAN first, then the code): DONE, three times, each
  committed WITH its task: T4's port widening (+3 files, +1 dry card), T7's self-contradicting
  DoD, T7's `TelegramNotFound`. No silent drift. No design-level problem was found, so nothing
  returned to Design. Files outside the plan's named set were touched only in T4 and T8 and both
  are written into the plan.
  **look-back:** I re-checked whether the T4 widening should have been an owner question instead
  of a plan amendment. It is inside the task's own reversal (C30 explicitly reverses the «group
  only» verdict), so it is scope the plan already owns — not new scope.
- [x] Step 6 (pre-hand-off self-audit over the whole diff): DONE over the FULL E1 diff
  (`ca56b476b..HEAD`), and it changed nothing because there was nothing to change — which is the
  outcome to record, not a reason to skip it. `try-except`: exactly FOUR catches were added to
  production, every one narrow and named (the recreate's `_RECREATE_DEGRADE`+asyncpg tuple, its
  pin arm, the strip's `contextlib.suppress(*_STRIP_ERRORS)`, `confront_identity`'s
  `except KeyError` on its own args); no bare `except Exception`. `tighten-types`: ZERO `: Any`,
  `# type: ignore` and `cast(` in added production lines. RETIRED-BEHAVIOUR SWEEP: eight marker
  phrases swept over the diff and `docs/system/`; every ADDED-line hit is a deliberate historical
  reference, and FOUR genuinely-stale doc references are named file-by-file in the hand-off for
  T45. **Doc skills: none invoked, on purpose** — the plan parks knowledge-sync at T45 (E3), and
  syncing a spec for behaviour whose other half (T13) may still be dropped by T10's probe would
  have to be redone; the exact stale list is the substitute for doing it early.
  **look-back:** I re-checked whether "found nothing" was real or lazy, by auditing the added
  production lines mechanically rather than by eye. What I missed until the sweep ran: the four
  `docs/system/` lies — no task's own commit could have caught them, which is exactly why this
  step is cross-task.
- [skip] Step 7 (finish — ALL tasks done): SKIPPED, and it can only be skipped: T10 and T14 are
  human-gated by construction (a live dev chat, real phones, the owner's announcement) and T13
  is dropped outright if T10's probe fails. Every task E1 could do offline is committed and
  green. The hand-off carries the per-task table, the three plan amendments, the findings the
  next session must not rediscover, the exact stale-doc list for T45, and a `NEXT` that is three
  numbered owner actions rather than a coding instruction. The backlog row is unchanged — the
  phase has not moved stage.
  **look-back:** I re-checked that «blocked on the owner» is true and not a convenient stop. It
  is: `process.md`'s LIVE-FIRE rule says a green mock test is explicitly NOT a substitute for
  T10, and T14's whole content is other people's phones. Nothing in T13 can be pre-built either
  — building it before the probe is what the owner's own drop-rule exists to prevent.

## Selfheal
- Estate repair **718** (`friction`, `fixed`, commit `1f7cfb381`): the lab anchor-task teardown
  awaited tasks from dead event loops, so the suite was green by xdist ORDERING rather than by
  correctness. One on-the-spot repair — the session's Tier-1 budget, spent once.
- Observation carried to the hand-off, not repaired here: `mypy tests/` shrank 27 → 24, and
  re-baselining the ratchet is a RULES edit under the full door contract. Post-work owns it.

## Findings E1 leaves the estate (beyond repair 718)
- **A plan can contradict ITSELF across 47 tasks** and the `dev-plan` self-verify cannot see it:
  it compares SECTIONS, not DoD-to-DoD. T7's DoD demanded zero card writes in `send_service`
  while T8's sweep table, two tasks later, listed two as legitimate. Cheap habit for E2/E3: before
  starting a task, read the DoDs of the tasks that DEPEND on it.
- **Two implementations of one predicate need a test that runs BOTH**, not a comment claiming they
  agree. T12's shipped with the two answering differently on two of five orderings; the fix was in
  the new code, and only a real-Postgres agreement test could have said so.
