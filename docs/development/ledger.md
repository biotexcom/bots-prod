# Ledger — vision-speed · EXECUTE (2026-07-31)

Session model Opus 5 + xhigh (matches `agent-models.md`: "Plan / Execute (code against ready
decisions)"). This file REPLACES the vision-speed Plan ledger (that copy lives in `git log`,
`be8191cef`). Subagents were NOT used — `process.md` forbids them for the WORK of Execute,
and none of the closed exceptions applied (no `.claude/rules/*` and no root `CLAUDE.md` edit
was made, so the zero-context wording reader was not owed either; `ai/**` is `door_brain`, a
different row of the doors table).

13 task commits + 1 plan-amendment commit, `cee65104a`..`3c6164e7c`.

## Step ledger

- [x] Step 1: DONE — `superpowers:executing-plans` invoked; the plan read IN FULL (3359
  lines, five reads) plus the design (426) and the hand-off (196) before any edit; 13 todos
  created, one per task; `git log` checked for already-done work (none — the phase opened at
  `2ab0a97e7`, a Plan commit). Worktree / subagent / merge sub-steps skipped per the house
  rules named in `dev-execute` §1.
  look-back: I re-checked whether any task was already partly landed by the Plan session
  before starting T1 — `git status` was clean and the tree held only documents, matching the
  hand-off's own "no code was written" claim, so nothing was redone. What I nearly missed:
  the plan's Clarify log is 14 rows and four of them CORRECT the design; reading the design
  first and the plan second (rather than the reverse) is what made those corrections land.

- [x] Step 2: DONE — TDD on all 13 tasks: RED first, run, watched it fail for the RIGHT
  reason, then minimal GREEN. Every RED is quoted in its commit or was run in-session; the
  three that could not fail naturally were proven by MUTATION instead of assumption: the
  `dob` key (reverted the production line → `age=None`, the plan's predicted failure), the
  doc-type vocabulary guard (injected `mugshot` → red), and the C36 tree-wide guard (appended
  the phrase to a brain file → red). `superpowers:test-driven-development` invoked at the
  start and followed per task.
  look-back: I re-checked the tests written AFTER the code (guards, drift-locks) — those are
  the ones TDD cannot drive, and an unmutated guard is a naked promise. That check is why the
  three mutations above exist. What I got wrong first time: T5's staged-dob donor test passed
  for the WRONG reason (the no-passport branch refused it before the age gate ever ran); I
  strengthened it to assert the age in the refusal text, and only then did it RED.

- [x] Step 3: DONE — `pytest tests/` run FRESH and FULL, unpiped, at every task gate; final
  state 8665 passed · 7 skipped · 1 xfailed (pre-existing, not this phase's). The ONE xfail
  this phase created (T2's `expiry_date` in `_LINK_SCHEMA`) was `strict=True` and was deleted
  in T3, exactly as the plan required. `superpowers:systematic-debugging` was not needed as a
  formal loop — every surprise had a mechanical root cause found by reading the failing guard
  itself (see the divergences under Step 5).
  look-back: I re-checked that I never claimed green off a narrowed run. Twice the full suite
  was red where the scoped run was green (the dry symbol shards after T1, the size ratchet
  after T8) — both invisible behind a subdirectory filter, which is exactly `testing.md` §1's
  argument for running everything.

- [x] Step 4: DONE — one small single-purpose commit per green task, 13 of them, each with
  its RED→GREEN story in the message. Pre-authorized by `process.md`; never asked.
  look-back: I re-checked commit granularity against the "durable progress ledger" purpose —
  each commit is independently revertible and names its own rollback. The plan amendment went
  in its OWN commit BEFORE the code it justified (`cee65104a`), so the reasoning is readable
  without the diff.

- [x] Step 5: DONE — five divergences found; each STOPPED, amended the PLAN in writing, then
  proceeded. (1) T1's Files list missed five Claude-primary tests in
  `test_document_reader.py` — and, deeper than a rename, the flip leaves
  `route_vision_read` unable to produce a Claude-primary route at all, so the service's two
  role-swap branches needed an explicit route patch to stay guarded rather than rot into a
  naked promise. (2) T2's test file landed beside its sibling instead of in a new `tools/`
  dir — one tool, one test home. (3) T6's DoD demanded `MRZ` gone from `ai/`, which none of
  the six authorized deltas achieves; NOT shipped (the authorization is exactly six), pinned
  at one occurrence instead and escalated to the owner. (4) T7's DoD miscounted two
  PRE-EXISTING inventories — a fourth `stamina.retry_context` that is a render, not a
  download, and a third `FileKind` that is a deliberately stdlib-only port alias. (5) T9's
  Clarify C6 counted DI deps, but ruff counts ALL parameters — the handler crossed 8, so
  `ProducerIntakeDeps` fired, the escape hatch the design itself had named. No design defect
  was found, so no return to Design.
  look-back: I re-checked each divergence for the temptation to silence rather than solve.
  The two that mattered: T6 (editing the seventh brain site would have been acting without
  authority) and T9 (adding `PLR0913` to the noqa would have broken the plan's own
  no-new-noqa ratchet). Both were solved, not suppressed. What I did twice: regenerating the
  dry symbol shards after nearly every task — mechanical, and I should have scripted the
  drop-stamp-only-churn step once instead of re-typing it each time.

- [x] Step 6: DONE — `tighten-types` then `try-except` over the whole diff, plus the doc
  templates and the retired-behaviour sweep.
  · `tighten-types` — no change shipped. Its one candidate (widening `send_album` to
    `Sequence[MediaUnion]`) was tried and REVERTED: aiogram's own `send_media_group` demands
    a `list`, so widening only buys a copy. mypy --strict clean on 658 files throughout.
  · `try-except` — two precision fixes, zero behaviour change: the `assert` moved out of the
    producer re-upload's try block, and the prefetch `claim`'s deliberately broad catch now
    states WHY it is not `error-handling.md` §5's anti-pattern (the done-callback has already
    paged the failure with its traceback before the awaiter resumes, so nothing is hidden;
    narrowing would only let an unanticipated error escape into the brain's turn).
  · DOC SKILLS — `harden-skill/spec-template.md` READ IN FULL, its 100 %-match gate run over
    four specs: `docs/system/libs/vision/vision-capture.md` ·
    `docs/system/libs/llm/mcp/tools/read-file-service.md` ·
    `docs/system/libs/llm/engine/surfaces.md` ·
    `docs/system/apps/potential/producer-dialog.md`.
    `harden-skill/brain-template.md` READ IN FULL, its self-review gate run over T6's two
    brain files (`ai/surfaces/potential-normalizer/CLAUDE.md` +
    `.claude/rules/8-producer.md`) — 7 of 8 items pass; the golden-eval item is honestly NOT
    ticked, because behaviour is re-judged on the Конвейер-5 polygon before deploy by the
    owner's own decision. `user-template.md` does NOT apply — no manager-facing skill
    changed (`ai/surfaces/qa-assistant/**` untouched, grep empty).
  · RETIRED-BEHAVIOUR SWEEP — phrase list: `passport-authenticity` · `first_turn_done` ·
    "older than 2 months" as a REFUSAL · Claude-first-for-passports / "frontier vision" ·
    `[[PHOTO: <file_id>]]` single-id · authenticity/forged · `_send_reply` / `_CAPTION_MAX` /
    `_resolve_photo_marker`. Grepped across the whole diff, `docs/system/`, `ai/` and every
    touched file's comments. **Hits fixed: 5** — `surfaces.md`'s "frontier vision for
    passports/MRZ" and its `brain_dialog._send_reply` symbol path, the bundle line in two
    specs, and the provider comment still claiming neither path passes `max_turns`.
    **Hits left, deliberately: 1** — `ai/common/rules/dialog-output.md`'s single-id
    `[[PHOTO:]]` form, outside the six authorized brain deltas (owner row 🟡).
    Not a mechanical-move phase, so `/prove-pure-move` does not apply.
  look-back: I re-checked that the sweep looked at PROSE claims, not just symbol names — the
  templates' own re-grep proves only that a NAME exists, and every one of the five hits was a
  sentence describing the old world in a file whose symbols were all still valid. What I
  missed until the sweep ran: the provider comment and the `surfaces.md` model line, neither
  of which any test could have caught.

- [x] Step 7: DONE — this ledger written and staged; the hand-off re-aimed at Post-work and
  the backlog row synced in the closing commit (pre-authorized). No merge, no PR, no push —
  the Post-work chain owns those.
  look-back: I re-checked the two things a next session cannot recover from `git log` alone
  and put both in the hand-off: the unmeasured latency criterion (T9's DoD is structural; the
  ~26 s → ~12–15 s number needs a live dev run) and the two brain-wording residuals awaiting
  the owner's word. What I did NOT do, and flag plainly: nothing in this phase was run
  against a live bot, so every claim here is test-level, not acceptance-level.
