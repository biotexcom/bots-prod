# Hand-off — vision-speed

**Backlog row:** `docs/development/backlog.md` → «### potential (Потенциальные)» → "vision-speed".
**Design:** `docs/development/plans/2026-07-31-vision-speed-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-07-31-vision-speed-plan.md` (13 tasks, TDD, zero-context;
it now carries FIVE «AMENDED AT EXECUTE» blocks — read those, they record what the plan got wrong).

## Checklist
- [x] Design · commit `b1d850796`
- [x] Plan · commit `be8191cef`
- [x] Execute · commits `cee65104a`..`3c6164e7c` (13 task commits + 1 plan amendment)
- [ ] Post-work · commit `<hash>`

> Hash note (integrity rule): the Design STAGE was run by an earlier session on 2026-07-31,
> which got the owner's approval but ended without committing its document or creating this
> hand-off. `b1d850796` is a later session landing that file verbatim — it is the design's real
> work commit, not a claim that that session did the design work.

## WHAT this phase is
The manager never waits on the eye. Passport and manager-surface reads moved from Claude to
Gemini and now START AT CAPTURE TIME (a prefetch fired by CODE the moment the file lands,
claimed later by `read_file`); the eye became a fixed per-type PERCEPTION layer (verbatim,
never interpretive, `temperature=0`); and all anti-fraud/MRZ wording left the producer
contract by the owner's ruling. Riding the same surface: `contact_passports.expiry_date`,
passport dates that WARN and never block, video input, multi-photo identity albums, and the
two proven production defects — a Seatbelt 2 that could not see a `link_by_passport` staged on
the same compose turn (so a NEW girl could never be sent to a lab), and a turn-limit error the
engine misread as a broken resume (so a healthy session was thrown away mid-dialog and the
manager got «Фото до меня не дошло»).

**All 13 tasks are shipped and committed.** `pytest tests/` → **8665 passed · 7 skipped ·
1 xfailed** (the xfail is pre-existing, not this phase's); `ruff check` + `ruff format --check`
clean on every file this phase touched; `mypy` → `Success: no issues found in 658 source files`.

## LOCKED decisions
- **Passport dates NEVER block** (owner 2026-07-31). Stale → a note on the staged reply;
  expired → a warning the brain voices once. No tool refuses on a date. SHIPPED (T3/T4).
- **All anti-fraud dropped** (owner). No MRZ, no check digits, no zone comparison, no
  «authenticity» in any prompt. The MRZ CODE stays and goes silent (`mrz` arrives null,
  `mrz_checks` is always `{"present": false}`). SHIPPED (T2/T6).
- **The `ai/**` brain deltas shipped IN this phase** — EXACTLY the six the owner authorized
  (design §4.3's five + his «убирай» for C36's second home). **Two further brain-wording sites
  were found and deliberately NOT touched** — see NOT DONE. Do not treat them as oversights.
- **Prefetch is A1** — a small APP-scoped `VisionPrefetchService`, process-local by design; a
  restart/eviction miss degrades to today's live read (never a wrong answer, only a slower
  one). SHIPPED (T9).
- **The amnesia fix is B1** — a subtype-aware engine (turn-limit ≠ resume failure) + a
  per-surface `fail_and_clear` policy + the pointer-oracle preamble. SHIPPED (T11/T12).
- **Identity-merge is NOT in this phase** (owner: not now; a future phase on his word).
- **Конвейер-5 re-judges every brain before deploy** — so `temperature=0`'s effect on lab form
  reads is accepted here rather than guarded, and T6's brain-template gate leaves its
  golden-eval item honestly unticked.

## SCOPE of next step
Post-work on a COMPLETE, green Execute. Nothing is half-finished; the next session reviews
rather than repairs. Run the strict sequential gate (`dev-post-work`): the code-quality slash
commands + the reviewer fan-out over `2ab0a97e7..HEAD`. The diff is 63 Python files plus the
brains, four system specs, three dry-card shards and the migration.

## READ-FIRST
1. `docs/development/plans/2026-07-31-vision-speed-plan.md` — specifically the FIVE
   «AMENDED AT EXECUTE» blocks (T1 Files list, T2 step 9, T6 DoD, T7 DoD, Clarify C6). Each
   records a place the plan was WRONG and what shipped instead; a reviewer reading only the
   original text will flag correct code as divergent.
2. `docs/development/ledger.md` — the Execute step ledger, including the retired-behaviour
   sweep's phrase list and its 5-fixed / 1-deliberately-left result.
3. `libs/vision/prefetch.py` — the only genuinely NEW concurrency in the phase (a supervised
   task, `asyncio.shield` on claim, lazy eviction that never cancels a RUNNING task). If any
   reviewer dimension deserves extra attention, it is this file.
4. `libs/llm/engine/claude_process_manager.py::send` — the turn-limit branch sits INSIDE the
   `case ResultMessage()` arm and returns BEFORE the resume-retry branch. That ordering is the
   fix; a "simplification" that merges the two branches re-opens the amnesia.
5. `apps/potential/mcp_producer_tools.py::_run_send_to_lab` — three tasks edited it in a row
   (T3→T4→T5). The `assert row is not None` after the stage point is the NARROWING for the
   press path, not decoration.

## GOTCHAS
- **The dry symbol shards drift on almost every code change.** `uv run python -m
  tooling.dry.symbols.build_symbols`, then restore the shards whose ONLY diff is the
  `<!-- generated: sha -->` stamp (the checker excludes that line, so stamp-only churn is
  noise). Forgetting this reds `tests/tooling/dry/test_build_symbols.py` on the FULL suite
  while every scoped run stays green.
- **`libs/flows/brain_dialog.py` is at 919 of the 1000-line cap** after T10 split the sending
  half into `libs/flows/brain_reply_send.py`. The ratchet is shrink-only — the next addition
  to that file may have to split again, and that is the ratchet working, not a defect.
- **`.claude/skills/dry/cards-libs.md` is at 230 of the 250-line cap**;
  `cards-libs-telegram.md` at 230; `cards-libs-flows.md` at 217. A new card in any of them
  needs a zone split (the convention is in `dry/SKILL.md` §4 — split by PACKAGE, prefix
  naming, move cards verbatim, add the link line). vision-speed already did this once:
  `cards-libs-vision.md` was born that way.
- **Two provider-graph tests carry DUPLICATE `_StubInfra` classes**
  (`tests/apps/potential/providers/test_providers.py` and `test_other_service_provider.py`).
  A new libs-provided dependency must be stubbed in BOTH or the graph validator reds. That
  duplication is pre-existing and is a fair `### dry` candidate.
- **`read_file` resolves TWO DI keys on the manager surface** (the reader and the prefetcher),
  so a test container stub must answer per TYPE. `tests/libs/llm/mcp/conftest.py::
  tool_container_get` is that helper; a plain `AsyncMock(return_value=svc)` silently hands the
  tool a prefetcher when it asks for the reader.
- **`session_store` is a PROPERTY**, so `AsyncMock(spec=NormalizerProcessManager)` leaves it a
  plain attribute. Every double that reaches `on_dialog_input` needs
  `pm.session_store.get_pointer = AsyncMock(return_value=…)` — done in the dialog tests and in
  `tests/mock_server/e2e_harness.py`. Without it the handler raises and the E2E scenarios go
  silent-and-red in a confusing way (the bot simply never answers).
- **The perception prompt makes `mrz_checks` self-silencing**, which is intended: it never
  asks for a strip, so `mrz_candidate_line` finds none. If a reviewer sees the MRZ machinery
  as dead code — it is deliberately retained (owner: keep it).
- **`libs/lab_link/__init__.py` re-declares `FileKind` ON PURPOSE.** That port is drift-locked
  to stdlib-only imports (`test_port_boundary`), and `Literal` types are structural, so mypy
  already treats it as the same type. It is NOT the twin alias T7 removed.
- **`stamina` is disabled in tests** by an autouse fixture; the `_real_stamina` fixture
  (`tests/conftest.py`) re-enables it for the one download test that needs a real retry.
- **Albums carry no `reply_markup`** — for 2+ photos the ◀ keyboard rides its own trailing
  message and the caption sits on the LAST album item. The mock server already routes
  `sendMediaGroup`; no mock work was owed (Clarify C11 held).

## NOT DONE / residual (mandatory)
- **The latency success criterion is UNMEASURED.** «photo turn ~26 s → ~12–15 s» cannot be
  proven by a unit test. T9's DoD is structural (one read, started before the brain turn), and
  the structural half IS proven (`test_the_prefetch_starts_after_capture_and_before_the_brain`
  pins the order capture → prefetch → feed). The NUMBER needs a live dev run and belongs to
  Post-work / the owner's live acceptance.
- **NOTHING in this phase was run against a live bot.** Every claim here is test-level.
- **Two brain-wording sites were found and deliberately left** — both need the owner's word,
  because his authorization was exactly six deltas and «any further brain wording is a
  proposal, not an edit»:
  1. `8-producer.md` §The confirm still offers «an MRZ warning» as an example of a material
     caveat. With MRZ silent it can never fire again — a dead instruction. Pinned at exactly
     ONE occurrence by `test_the_one_surviving_mrz_mention_is_the_known_residual`, which
     carries its own delete-me note.
  2. `ai/common/rules/dialog-output.md` still documents the single-id `[[PHOTO: <file_id>]]`
     form. Not wrong — one id is still legal and byte-identical — but a brain reading only
     that shared rule will never emit an album, so C37 principle 3 stays half-enabled for
     every surface except the producer's own screen B.
- **Three files fail `ruff format --check` and were NOT touched** — `apps/lab/services/
  slotting.py`, `libs/flows/topic_turns.py`, `apps/call_bot/features/trainee/handlers/
  disposition.py`. Pre-existing drift in files outside this phase's diff; formatting them
  would have added unrelated noise to a task commit.
- **The potential project still owes a full logging-enumeration drift-lock** (`logging.md`
  §13). T13 discharges it for the PRODUCER surface only (`tests/apps/potential/
  test_logging_events.py`); track A/C/D, the archive and the transfer remain uncovered.
  Deliberate — a repo-wide sweep is unrelated to this phase's deliverable.
- **The doctor and lab dialog runners keep their own `first_turn_done`** write-ahead flags —
  the same defect class T12 fixed for the producer. Explicitly out of scope (design §7).
- **selfheal journal: 0 observations journaled this session.** Honest zero. `state.doors` is
  `closed`, so nothing would have been repaired anyway; the defects this session met were in
  the phase's OWN plan (corrected in the plan, five amendment blocks) rather than estate
  artifacts. The two candidates worth a future row are named under GOTCHAS: the duplicated
  `_StubInfra`, and the shard-regeneration ritual that every code task pays.

## Self-review (mandatory)
Fresh-eyes pass over this session's own work — what did I MISS · what did I do TWICE · what
could be SIMPLER · where did TIME leak:
- **MISSED (then caught by a guard, not by me):** T5's staged-dob donor test passed on its
  first run — but for the WRONG reason: the no-passport branch refused before the age gate was
  ever reached. I only noticed because I stopped to ask *which* line makes this red. **Lesson:
  a test that passes at RED time is not evidence, it is a question.** The fix was asserting
  the age itself appears in the refusal text.
- **MISSED (structural):** I twice shipped a task where the scoped test run was green and the
  FULL suite was red — the dry shards after T1, the size ratchet after T8. Both were caught
  only because `dev-execute` §3 demands the full command. A narrower habit would have pushed
  two broken states into `git log`.
- **DID TWICE:** the dry-shard regeneration + stamp-only-churn restore, after nearly every one
  of 13 tasks. It is four lines of shell I re-typed a dozen times and should have written once
  as a scratch script.
- **COULD BE SIMPLER:** the two duplicated `_StubInfra` provider stubs meant every new libs
  dependency had to be added in two places, and I found the second only because the graph
  validator failed. One shared stub would have made T9 a single edit.
- **TIME LEAKED:** re-deriving where a moved symbol's registries live. T10's split of
  `brain_dialog` broke three separate allowlists (`test_file_send_guard`,
  `test_brain_text_boundary`, the dry card registry) and I found them one failing run at a
  time. A "moving a symbol out of a module" checklist would have found all three in one pass.

## NEXT
Post-work — invoke `dev-post-work` → run its strict sequential gate over
`2ab0a97e7..HEAD`, then delete this hand-off + the plan + the backlog row and seed the next
phase (the design survives only if it has further phases; vision-speed is its LAST, so the
design goes too).

## OUT of scope
- The identity-merge scheme (owner: not now).
- Doctor/lab dialog runners' own `first_turn_done` logic and any `fail_and_clear` adoption
  there — the same engine risk class, a future phase.
- Gemini `media_resolution` / FPS tuning; a third eye; any lab/doctor read-prompt change
  beyond `temperature=0`.
- Retiring `NEUTRAL_VISION_PROMPT` — it stays the lab/doctor contract.
- Restoring any anti-fraud/MRZ behaviour behind a flag — dropped, not parked.
- Any further `ai/**` wording beyond the six authorized deltas — the two residuals above are
  the owner's call, not the next session's.
- Deploy / push — owner's explicit ask only. Nothing in this phase is deployed.
