# Hand-off — vision-speed

**Backlog row:** `docs/development/backlog.md` → «### potential (Потенциальные)» → "vision-speed".
**Design:** `docs/development/plans/2026-07-31-vision-speed-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-07-31-vision-speed-plan.md` (13 tasks, TDD, zero-context).

## Checklist
- [x] Design · commit `b1d850796`
- [x] Plan · commit `be8191cef`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

> Hash note (integrity rule): the Design STAGE was run by an earlier session on 2026-07-31,
> which got the owner's approval but ended without committing its document or creating this
> hand-off. `b1d850796` is THIS session landing that file verbatim — it is the design's real
> work commit, not a claim that this session did the design work.

## WHAT this phase is
The manager never waits on the eye. Passport and manager-surface reads move from Claude to
Gemini and START AT CAPTURE TIME (a prefetch fired by CODE the moment the file lands, claimed
later by `read_file`), the eye becomes a fixed per-type PERCEPTION layer (verbatim, never
interpretive, `temperature=0`), and all anti-fraud/MRZ wording leaves the producer contract by
the owner's ruling. Riding the same surface: `contact_passports.expiry_date`, passport dates
that WARN and never block, video input, multi-photo identity albums, and the two proven
production defects — a Seatbelt 2 that could not see a `link_by_passport` staged on the same
compose turn (so a NEW girl could never be sent to a lab), and a turn-limit error the engine
misread as a broken resume (so a healthy session was thrown away mid-dialog and the manager
got «Фото до меня не дошло»).

## LOCKED decisions
- **Passport dates NEVER block** (owner 2026-07-31). Stale → a note on the staged reply;
  expired → a warning the brain voices once. No tool refuses on a date.
- **All anti-fraud dropped** (owner). No MRZ, no check digits, no zone comparison, no
  «authenticity» in any prompt. The MRZ CODE stays and goes silent (`mrz` arrives null).
- **The `ai/**` brain deltas ship IN this phase** — the design approval is the owner's button
  for exactly the deltas enumerated in design §4.3, plus ONE added after Plan.
- **C36 leaves BOTH its homes** (owner «убирай», chat 2026-07-31, answering the Plan's 🟡
  finding). The permission to name the previous manager lived twice: in `8-producer.md`
  §screen B and in `CLAUDE.md` «Voice with the manager» rule 5. The design removed only the
  first; the owner ruled the second goes too, so T6 step 2b rewrites it and a guard asserts
  `"who worked with her"` appears nowhere under `ai/`.
- **Prefetch is A1** — a small APP-scoped `VisionPrefetchService`, process-local by design; a
  restart/eviction miss degrades to today's live read (never a wrong answer, only a slower
  one). NOT a `DocumentReaderService` cache (it would silently be shared with lab/doctor) and
  NOT Redis (persisting PII for no gain).
- **The amnesia fix is B1** — a subtype-aware engine (turn-limit ≠ resume failure) + a
  per-surface `fail_and_clear` policy + a pointer-oracle preamble. NOT "auto-continue" (hides
  a cost loop) and NOT "only raise max_turns" (leaves the whole confabulation class alive).
- **Identity-merge is NOT in this phase** (owner: not now; a future phase on his word).
- **Конвейер-5 re-judges every brain before deploy** — so `temperature=0`'s effect on lab
  form reads is accepted here rather than guarded.

## SCOPE of next step
Execute the 13 tasks of the plan, in its order, one commit per task:
1. T1 route flip — `libs/vision/route.py`.
2. T2 perception contract + `temperature=0` + fixed passport keys — `libs/vision/prompt.py`,
   `gemini_reader.py`, `libs/core/passport_dates.py`, `libs/llm/mcp/tools/read_file.py`.
3. T3 `expiry_date` — migration `db/migrations/conduit/011_passport_expiry.sql`, passport repo
   + apply service, `_LINK_SCHEMA` + the tool description, `advisor_context`.
4. T4 stale guard → a stage-time note — `mcp_producer_tools.py`, `mcp_producer_messages.py`.
5. T5 stage-aware Seatbelt 2 — `StagingStore.staged_args`, `FsmStagingStore`,
   `_run_send_to_lab`.
6. T6 anti-fraud removal — the 5 `ai/**` deltas, the deleted shared rule, the bundle line,
   `THINK_HARD_LINE`.
7. T7 shared download helper — NEW `libs/telegram/download.py` + 3 repoints + the `FileKind`
   alias unification.
8. T8 video into the dialog — `open_rule`, the handler's file branch.
9. T9 vision prefetch — NEW `libs/vision/prefetch.py`, the provider, the claim in `read_file`,
   the start in the dialog.
10. T10 `[[PHOTO:]]` albums — `brain_markers.py`, `brain_dialog.py`.
11. T11 engine — `TURN_ERROR_SUBTYPES`, `resume_fallback`, `SurfaceConfig.max_turns`.
12. T12 pointer-oracle preamble — retire `first_turn_done` in the producer dialog.
13. T13 knowledge sync — 5 docs, 2 dry cards, the case bank, the `### dry` backlog row, the
    producer logging drift-lock.

## READ-FIRST
1. `docs/development/plans/2026-07-31-vision-speed-plan.md` — IN FULL, including the Clarify
   log: four of its rows correct the design itself, and an executor who reads only the design
   will write migration `006` (taken), look for `passport_photo_source.py` in `apps/potential`
   (it is in `apps/lab`), and analyse a lab blast radius that does not exist.
2. `docs/development/plans/2026-07-31-vision-speed-design.md` — the WHY behind each decision
   and the ten grill scenarios with their MITIGATE/ACCEPT verdicts.
3. `apps/potential/mcp_producer_tools.py` §`_run_send_to_lab` + `_stage_or_refuse` — the
   staging contract three tasks edit in a row (T3→T4→T5); read it once, edit it three times.
4. `libs/llm/engine/claude_process_manager.py::send` — the resume/retry loop T11 changes; the
   two-iteration bound (`attempt_resume` consumed once) is load-bearing and test-pinned.
5. `.claude/rules/handlers.md` §2 (the 5-DI cap `on_dialog_input` reaches exactly) and
   `.claude/rules/dependency-injection.md` §6 (`libs/providers/` is a MANUAL list —
   `VisionProvider` is already in it, so T9 adds no registration line).

## GOTCHAS
- **Migration number.** `db/migrations/conduit/` already holds `001…010`. The new file is
  **011**, and `tests/libs/test_migrate_fresh_db.py:77` must go `applied == 54` → `55`.
- **`passport_photo_source.py` is in `apps/lab/services/`,** not `apps/potential/` (the design
  says otherwise).
- **The content filter is private-chat-only** (`libs/middleware/dialog/content_filter.py:88`
  returns early for any non-private chat). Adding `"video"` to the shared `open_rule` touches
  the producer DM dialog and NOTHING else — the lab and doctor group dialogs never see that
  rule. Do not "verify the lab unblock"; there is none.
- **One tool description, one edit.** Design §4.3 and §4.4 both rewrite
  `link_by_passport`'s description. The plan lands the FINAL text once, in T3 step 9. T6 must
  not touch it.
- **`row is None` on the press path.** T5 lets a COMPOSE turn pass Seatbelt 2 on a staged
  link. At the press there is no staging (`ctx.staging is None`), so a row-less send is
  refused before the stage point and the code after it may `assert row is not None`. Do not
  "simplify" that assert away — it is the narrowing.
- **The brain-bundle test compares by EQUALITY.** `test_normalizer_brain.py:129-142` lists the
  analyses fragments as a list; dropping `passport-authenticity.md` from the provider without
  editing that list leaves the suite red (by design — it caught a dropped fragment before).
- **Brain corpus locks.** A brain file may not name a `.md` file, and every «Title» citation
  must resolve to a real heading. The T6 replacement wording satisfies both; verified at Plan
  that nothing cites the deleted rule's headings.
- **The `error_max_turns` canary is weak by nature.** The literal is emitted by the CLI, not
  by the Python SDK — it appears only in an SDK comment (`_internal/query.py:335`). The grep
  test is a canary; the real guard is that every error result now logs its `subtype`.
- **The result message DOES reach us before the CLI's non-zero exit** (`_internal/query.py:
  297-322`), which is why branching on `ResultMessage.subtype` works at all. The
  already-shipped fresh-attempt error path has the same shape, so the new branch adds no new
  failure mode.
- **`asyncio.shield` in `claim`.** A cancelled brain turn must not kill the shared prefetch
  task — the manager can cancel at any moment and a second claim must still find the read.
- **Prefetch fires only after a SUCCESSFUL capture.** Without a files row + `gs://` URI the
  eye has nothing to read, and a speculative call would only burn a Gemini read to answer
  `unreadable`.
- **Albums carry no `reply_markup`.** For 2+ photos the ◀ keyboard rides its own trailing
  message and the caption sits on the LAST album item (F2-55, live-proven). The mock server
  already routes `sendMediaGroup` and already exercises a 3-photo album — no mock work owed.
- **`stamina` is disabled in tests** (autouse `set_testing(active=True)`), so a retry test
  asserts the exception TYPE propagating, never the attempt count.
- **The lab intake's `_download` is deliberately NOT absorbed** into the shared helper — it
  branches on the local Bot API server (a video comes back as an on-disk path). Only the retry
  CONSTANTS move. Record that in the new dry card's «NOT for» field, or the next reader will
  "finish" the extraction and break video intake.

## NOT DONE / residual (mandatory)
- **The latency success criterion is unmeasured.** «photo turn ~26 s → ~12–15 s» cannot be
  proven by a unit test. Execute's DoD is structural (one read, started before the brain
  turn); the NUMBER must come from a live dev run and belongs to Post-work / the owner's live
  acceptance. Stated in the plan's coverage map, not hidden.
- **No code was written or run this session** beyond four read-only probes and the reuse
  probe. `pytest tests/` was NOT executed — the tree is unchanged except for documents, so
  there is nothing new to run. Every RED claim in the plan is a probe output, quoted.
- **The potential project still owes a full logging-enumeration drift-lock** (`logging.md`
  §13: "every other flow project owes its own at its next phase"). T13 discharges it for the
  PRODUCER surface only — the project's other flows (track A/C/D, the archive, the transfer)
  remain uncovered. Deliberate: a repo-wide sweep is unrelated to this phase's deliverable.
- ~~`CLAUDE.md` Voice rule 5's «who worked with her» clause is out of scope~~ — RESOLVED
  after Plan: the owner said «убирай», so it is IN scope (T6 step 2b) and the residual is
  closed. Nothing else in `ai/` was reviewed for C36 twins — the guard added in T6 step 1
  greps the whole `ai/` tree, so a third home would surface there rather than in a reading.
- **selfheal journal: 0 observations journaled this session.** Honest zero: the four defects
  found are in the phase's own DESIGN document (a cycle artifact this stage corrects in the
  plan, not an estate artifact), and the one process miss — a Design session that ended
  without its hand-off or commit — is n=1, which is a note in Self-review below rather than a
  registry row. `state.doors` is `closed`, so nothing would have been repaired anyway.

## Self-review (mandatory)
Fresh-eyes pass over this session's own work — what did I miss · what did I do twice · what
could be simpler · where did time leak:
- **MISSED (then caught):** I nearly accepted the design's lab blast-radius reasoning for the
  video ContentRule at face value. Only reading `content_filter.py` itself showed the
  middleware exits early for non-private chats — the design's conclusion was right, its
  mechanism wrong, and an executor trusting it would have looked for a lab effect that cannot
  occur. **Lesson to carry:** when a design explains WHY something is safe, re-derive the
  mechanism from the code, not just the verdict.
- **DID TWICE:** I read `mcp_producer_tools.py` in two passes (it exceeds the read cap at
  2239 lines) and then re-grepped it three more times for `_stage_or_refuse`, `_parse_date`
  and the tool descriptions. A single structural outline first would have cost one call
  instead of four.
- **COULD BE SIMPLER:** the design's twelve change rows collapse into four seams (vision ·
  producer tools · dialog input · engine). Naming the seams up front in the plan's briefing
  made the 13 tasks readable; the design would have been easier to plan against had it been
  organised that way too.
- **TIME LEAKED:** at the start, hunting for the phase hand-off that did not exist. The
  Design session wrote its document but never committed it or created the hand-off, so this
  session began by inferring its own stage from the backlog row and `git status`. n=1, so it
  is recorded here rather than journaled — but if a second Design session ends the same way,
  it is a FRICTION defect in `dev-design`'s close, not a person's slip.

## NEXT
Execute — invoke `dev-execute` → work through
`docs/development/plans/2026-07-31-vision-speed-plan.md` T1…T13, one commit per task, then
re-aim this hand-off at Post-work.

## OUT of scope
- The identity-merge scheme (owner: not now).
- Doctor/lab dialog runners' own `first_turn_done` logic and any `fail_and_clear` adoption
  there — the same engine risk class, a future phase.
- Gemini `media_resolution` / FPS tuning; a third eye; any lab/doctor read-prompt change
  beyond `temperature=0`.
- Retiring `NEUTRAL_VISION_PROMPT` — it stays the lab/doctor contract.
- Restoring any anti-fraud/MRZ behaviour behind a flag — dropped, not parked.
- Any `.claude/rules/*` or root `CLAUDE.md` edit — this phase needs none (verified at Plan),
  so an Execute session that finds itself editing one has drifted.
- Deploy / push — owner's explicit ask only.
</content>
