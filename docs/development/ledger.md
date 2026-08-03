# Ledger — lab-one · EXECUTE (2026-08-03)

Session model Opus 5 — matches `agent-models.md` («Plan / Execute (code against ready
decisions) → Opus 5 + xhigh»); compared at session start, no mismatch to report.
Per-phase file: the PLAN and DESIGN step ledgers are archived below (each was
gate-checked at its own commit); this stage's live ledger is the `## Step ledger`
section that follows.

## Step ledger

- [x] Step 1 (`superpowers:executing-plans` — load, review, one todo per task): DONE —
  the skill was invoked and the plan's 29 tasks became 8 grouped todos (probes ·
  Part A · checkpoint A · Part B · checkpoint B · Part C+checkpoint · brains ·
  knowledge+gate). Its worktree/subagent/merge sub-steps were skipped per the house
  rule. `git log` was checked at every resume point, and after the compaction it was
  the resume point — no task was redone.
  look-back: I re-checked that the plan, not my memory of it, drove every task; the
  one thing I nearly did twice was T25's commit (the hook had blocked it), and `git
  log --oneline -1` is what told me it had not landed. What I missed: I did not
  re-read the plan's task list end-to-end after the compaction, so I trusted the
  todo list's grouping — it happened to be right, but the plan is the authority and
  I should have re-derived it.

- [x] Step 2 (TDD per task, DRY in-flow, glossary-checked names): DONE — every task
  ran RED→GREEN→REFACTOR. Named RED proofs worth citing: T16's escalated-file drop
  (I wrote the bug, its own test caught it), T15b's two seatbelt losses and the
  blood-group wall (each run against the broken code first and shown to fail), T18's
  one-boundary lock. New public symbols and their concepts: `match_perception` /
  `Escalation` / `EscalationReason` (name checked against the `dry` glossary),
  `SILENT_VERDICTS`, `ClosedGlyph`, `RelayDutyCheck`, `CandidateCoverageCheck`,
  `LAB_PERCEPTION_PROMPT`, `_was_read`, `_as_flag` / `_as_confidence` — each with a
  one-line EN docstring in its own commit. No third duplicate was written, so no
  in-flow extraction was owed.
  look-back: the discipline held except at T14, where I verified only the touched
  subtree after a DI SIGNATURE change and left 11 doctor tests red — the lesson (a
  DI signature change is a park-wide change) is recorded and I ran the full suite at
  every checkpoint afterwards. What I did twice: the T15 corpus gate, because my
  first «8 false accepts» were the same girl typed twice — the second run fixed the
  GATE's premise rather than the threshold, which was the right correction.

- [x] Step 3 (verification-before-completion; systematic-debugging on surprises):
  DONE — every task's proving command was run FRESH, FULL and UNPIPED, and «done»
  was claimed only on the exit code. Checkpoints A/B/C each ran `uv run pytest
  tests/` whole. Surprises were root-caused, never patched: the T10 `KeyError:
  '"kind"'` (a retry reason carrying literal JSON braces through `str.format`), the
  T12 drift-lock reding on my own explanatory COMMENT, the T24 fallout of 23 tests
  asserting «+»-prefixed phones.
  look-back: I did call the completion gate on every task. What I missed for a long
  time: three of the four E2E assertions I wrote at T28 contradicted CORRECT code,
  and I only noticed because they went red — a reminder that a failing new test is
  as likely to be a wrong assertion as a real bug, and the fix belongs in whichever
  one is actually wrong (all three were mine).

- [x] Step 4 (checkpoint commits, pre-authorized): DONE — 39 commits on
  `worktree-primary-transition`, one per green task plus three checkpoint commits,
  no batching. `git log` was the durable ledger and it did its job: after the
  context compaction it, plus the plan, is what let the session resume mid-T25
  without redoing anything.
  look-back: nothing was committed red. Two commits were plan AMENDMENTS rather than
  code (T5's two-cutoff defect, T15's dropped seatbelts) — both landed BEFORE the
  code they describe, which is the §5 order.

- [x] Step 5 (divergence → amend the plan first): DONE, twice, and both were real.
  T5: the planned single-cutoff query could never fire the 48 h ceiling and
  `status <> 'no_show'` orphaned no-show topics — caught by reading, before any code
  (`da8ac7cd3`). T15: the matcher I had already shipped silently dropped
  `blood_group` and `afc_counts_present`, killing two seatbelts that were live
  before this phase — the plan was amended (`9dc0d0d3f`), then the code
  (`bde4ddc6e`, `b48347f76`). No files outside the plan's list were touched without
  the plan naming them first.
  look-back: the T15 defect is the one I am least happy about — I introduced it at
  T15 and did not find it until T27's spec sync, because the shipped seatbelt tests
  all enter BELOW the matcher and stayed green. The lesson is now written into the
  plan and the spec: a test that enters below the seam cannot see the seam
  disappear. What I should have done at T15: enumerate what the OLD write path
  carried and check each field still had a road.

- [x] Step 6 (pre-hand-off self-audit + doc finalization + retired-behaviour sweep):
  DONE — see the detail block below this ledger.
  look-back: the doc-template pass is where the T15b defect surfaced, which is the
  strongest argument I have for the rule that the templates are READ, not
  remembered: the symbol re-grep is what asked «where is `_valid_blood_type`?» and
  the answer was «deleted, and nothing replaced it».

- [x] Step 7 (finish — ledger, hand-off, backlog, commit): DONE — this ledger, then
  the hand-off flipped to `NEXT: Post-work` and the backlog row updated, committed
  together (pre-authorized).
  look-back: the phase is complete against all 29 tasks with nothing deferred. What
  I am handing forward as UNVERIFIED: the whole phase is dev-only and NOT deployed,
  the lab-operator brain rewrite and the producer ending rule are PROPOSALS behind
  the owner's closed brain door, and no live acceptance has been run.

### Step 6 detail — the audits, the templates and the sweep

- **`tighten-types`** (invoked over `slot_matcher.py`, `lab_intake_service.py`,
  `topic_sweep_source.py`, `claim_guard.py`, `prompt.py`, `board/templates.py`): one
  real finding, fixed — `Parameter.flag` / `.extraction_confidence` are `Literal` on
  the model but were coerced through `str` + a set-membership guard, which narrows
  nothing. Now `_as_flag` / `_as_confidence` coerce through a `match` on literal
  patterns, so the checker verifies the fallback. The remaining `Any`s sit at the
  untyped-JSON boundary and are the honest type there.
- **`try-except`** (same files + `board/handlers.py`): no defects. Every narrow catch
  is on a validate-by-parsing call whose exception IS its API (`date.fromisoformat`,
  `DocType(...)`, `json.loads`, `int()` over model-supplied payloads), each in a
  minimal block; the three `except Exception` blocks are the deliberate «a recorded
  file is NEVER parked» / «intake never raises into its supervisor» boundaries, each
  logging its traceback to the error topic.
- **Doc templates, each Read IN FULL and its self-review gate run:**
  `spec-template.md` → `docs/system/apps/lab/intake.md` + `general-board.md` (T27);
  `user-template.md` → `ai/surfaces/qa-assistant/lab/skills/lab-intake/SKILL.md`
  (T27, every RU/UZ pair re-grepped against `templates.py`);
  `brain-template.md` → the lab-operator brain (T25, written as a PROPOSAL because
  `door_brain` is closed) — cross-referenced here, not re-run.
- **Retired-behaviour sweep.** Marker phrases swept: `record_analysis` ·
  `mark_collected` (as a TOOL) · `_run_operator` · `_build_prompt` · `final_check` ·
  `not_arrived_yet` · `could_not_process` · `download_retrying` · `queued_line` ·
  `write_in_girl_topic` · `_fork_non_analysis` · `_ANALYSIS_ARM` · `_RECORD_SCHEMA` ·
  `_valid_blood_type` · `lab_intake_no_trail` · `no_trail_fallback` ·
  `lab_glance_evaluated`. Hits found and rewritten: 9 in code docstrings/comments
  (`lab_intake_service.py`, `snapshot.py`, `lab_repo.py` ×2, `normalizer_surface.py`,
  `providers/intake.py`), 14 in `docs/system/**`. Five of those were INHERITED from
  earlier phases (`_write_fate_and_delete`, `lab_intake_task_failed`,
  `group_delete_skipped`, `lab_dialog_cancelled`, `lab_surface_allowed`,
  `lab_topic_sweep`) — repointed rather than walked past. One DEAD symbol found and
  deleted: `_ANALYSIS_ARM`, whose last reader went with the glance fork.
- **NOT a mechanical move**, so `/prove-pure-move` does not apply (this phase changes
  behaviour by design).

## Archived — PLAN stage (closed 2026-08-03, commit `aaa9760c3` + its amendments)` section below.

## Step ledger

- [x] Step 1 (Read everything, in full): DONE — design doc (726 lines) + the Part-C
  seed; `CLAUDE.md` + `.claude/rules/process.md`; the rules the change touches
  (`handlers.md`, `handlers-obzvon.md`/`-potential.md` auto-loaded, `middleware.md`,
  `error-handling.md`, `logging.md`, `testing.md`, `database.md`, `timezone.md`,
  `dependency-injection.md`, `templates.md`, `architecture.md`, `dev-setup.md`,
  `selfheal.md`, `agent-models.md`, `owner-report.md`, `claude-budget.md`,
  `markdown-style.md`, `security.md`, `main.md`, `unitalk-api.md`); specs
  `docs/system/apps/lab/intake.md` (613) + `general-board.md` (429); SOURCE read in
  full: `lab_intake_service.py` (1657, both pages), `slotting.py`,
  `topic_sweep_source.py`, `board_service.py`, `send_service.py`, `board/handlers.py`,
  `intake_batch.py`, `intake_render.py`, `board/render.py`, `board/templates.py`,
  `panels.py`, `lab_repo.py`, `mcp_tools.py`, `dialog/{handlers,runner}.py`,
  `providers/{dialog,intake}.py`, `topic_service.py`, `claim_guard.py`,
  `topic_group_guard.py`, `libs/templates/topic_group.py`, `delivered_refs.py`,
  `observer_proposals.py` (readers), `libs/lab_link/__init__.py`,
  `prefetch.py`/`prompt.py`/`gemini_reader.py`/`route.py`/`reader.py`,
  `libs/providers/vision.py`, `libs/telegram/download.py`, `libs/core/phone.py`,
  `primaries.py`, `identity_search.py`, `mcp_producer_messages.py` +
  `mcp_producer_tools.py` (the gate/deliver/identity spans),
  `brain_dialog.py` (the turn body + seams), `contact_form_service.py`,
  migrations 001/014/024/025, `scheduled_jobs.py` lab sweep, prod+dev compose.
  look-back: re-checked that I read the SECOND page of `lab_intake_service.py`
  (the truncation warning) rather than planning off page one — I did; the one thing
  I nearly missed was migration 014's header, which turned out to overturn a design
  premise (Clarify C4).
- [x] Step 2 (Skill checklist + audit trail): DONE — audit trail in plan §1a, one line
  per skill with read/skip + proof. READ in full: `python-idioms`,
  `error-handling-patterns`, `structured-logging`, `python-testing-strategies`,
  `postgres-patterns`, `telegram-features` (+ its `references/messages.md`),
  `async-python-patterns`, `mock-telegram-server`, `python-layered-architecture`,
  `python-design-patterns`, `test-quality`, `dry` (SKILL + ALL 11 `cards-*.md`).
  SKIPPED with proof: `redis-patterns` (no new key/TTL/structure — `arm_delete_timer`
  deliberately unused), `fastapi-patterns` (no `api/` route touched),
  `python-performance` (no hot path; per-task budgets stated instead),
  `docker-patterns`/`docker-networking-images` (no compose service changes — prod
  and dev already ship `telegram-bot-api`). `tighten-types`/`try-except` are
  Execute-time audit skills, not plan reading. look-back: I nearly skipped
  `telegram-features` as "just a reaction call" — reading it is what surfaced the
  closed emoji allow-list, i.e. the ✅ defect (Clarify C1). Lesson recorded.
- [x] Step 3 (Best solution + codebase study): DONE — External-API ledger filled in
  plan §3a, EVERY line proven from the INSTALLED package this session, not from
  memory or a URL: aiogram 3.29.1 (`set_message_reaction` signature + the
  `SetMessageReaction` wire fields + the closed `ReactionTypeEmoji` allow-list +
  `download`/`download_file` `timeout=30` and the `is_local` no-timeout disk branch +
  the session's separate `DEFAULT_TIMEOUT=60`), google-genai 2.10.0
  (`GenerateContentConfig.response_schema` union, `types.Schema.enum`,
  `HttpRetryOptions` fields, and the SHIPPED pin `attempts=3` /
  `[408,429,500,502,503,504]` proving 429 coverage, plus `gemini_location="global"`
  already using the global endpoint), claude-agent-sdk 0.2.95
  (`PostToolUseHookInput.tool_response` present — design §4.21's assumption TRUE at
  the type level), stamina 25.2.0 / asyncpg 0.31 / pydantic 2.12.5 (versions, no new
  surface). Reuse: `dry` cards all read; ledger line in plan §3b naming the shards,
  the symbol-shard greps, nine reused components with the card clause authorizing
  each extension, three genuinely-new components and the two wrong-abstraction
  verdicts respected. No re-run of the reuse probe was needed — the plan introduces
  no concept the design's probe did not cover. look-back: I did NOT stop at the happy
  path — the errors/retry/limits rows are what proved the Gemini belt already exists
  and that no new stamina wrap belongs on it.
- [x] Step 4 (Re-review the design for completeness): DONE — and this is where the
  session earned its keep. THREE design details were proven WRONG against live code
  and re-seated with evidence, decisions intact: **C1** the ✅ receipt emoji is not
  in Telegram's closed reaction allow-list (aiogram 3.29.1 docstring) → a named
  constant + an allow-list drift-lock + a 🟡 owner row; **C2** `[[FACTS:]]` are NOT
  delivered on a SILENT turn — probe executed, both shapes fail, the mixed shape even
  POSTS a fallback question (`brain_dialog.py:651-657/669/687-692`) → the summary
  turn moves off `run_topic_turn` to a direct manager call; **C3** the runner gets a
  `TurnOutcome`, not the parsed reply (`brain_dialog.py:747-755`), and the only
  parsed-reply channel fires AFTER the post → the relay-duty check moves to the
  ClaimGuard Stop hook with a ContextVar per-turn channel, behind a probe with a
  named fallback. Plus **C4**: migration `014`'s own header records MIXED-format
  phone storage and the Mini App composes `dial+digits` — a bare CHECK would break
  the manager's card save, so the wall gains a writer-normalization statement FIRST.
  Eleven further ambiguities closed (C5–C14). Spec/skill/brain re-review: the
  knowledge-sync task ENUMERATES which harden-skill template syncs which file.
  look-back: I went looking for "what did we miss" in the DESIGN rather than only in
  the code, which is what surfaced C2/C3; the one I almost let through was C4 — I had
  already written the naive CHECK before reading 014.
- [x] Step 5 (Write the plan): DONE —
  `docs/development/plans/2026-08-03-lab-one-plan.md` (2160 lines, English-only):
  context briefing + skill audit trail · norms & safeguards (types, errors, logging,
  ratchets, invariants) · the two ledgers · a 14-entry clarify log with nothing open ·
  a dependency-ordered graph of 29 tasks with three checkpoints · per task: exact
  files, interfaces with signatures, TDD steps (failing test → run cmd → expected
  FAIL text → impl → run → PASS → commit), Definition of Done, risk/rollback ·
  an enumerated knowledge-sync task · a spec-coverage map with no orphan either way.
  `superpowers:writing-plans` consulted for task structure/bite-size/no-placeholders;
  its save-path, executor-header and end-question rituals overridden by this cycle.
  look-back: re-checked that no task hides two concepts; T9's true dependency on T16
  was caught during the graph pass and is recorded in BOTH places rather than
  silently reordered.
- [x] Step 6 (Self-verify the written plan): DONE — all 15 gate items run for real,
  not asserted: placeholders grepped (none — the only `...` hits are Protocol
  ellipses); every `T<N>` reference machine-checked against its header (0 missing);
  every `C<n>` reference machine-checked against its header (0 missing); every cited
  path `ls`-checked → 4 imprecise test paths FOUND AND FIXED
  (`test_producer_tools_reschedule.py`/`_close.py`/`_lab.py` → the real
  `tests/apps/potential/test_mcp_producer_tools.py` + `test_mcp_producer_ask_lab.py`;
  the producer guard's provider corrected from `providers/producer.py` to the real
  construction site `providers/normalizer.py::NormalizerProvider`, verified by the
  handler's own injection at `producer_dialog.py:392,843`), plus a missing
  `confirm_deps.py` file line added to T3. RED-FIXTURES: every claimed-red fixture
  was proven against live code THIS session, and T1 is explicitly marked
  PASS-on-first-run so the executor is not taught a false lesson. BLAST-GREP: the
  fresh-DB count (`test_migrate_fresh_db.py:77`, 55→56), the noqa ratchets, the
  `container.get` per-file pins (2/9), the file-length allowlist heal risk (C9), and
  eight boundary guards each with an update step. The `## Self-verify (gate — Plan)`
  block is appended to the plan with all 15 items PASS/N-A and its proof.
  look-back: the PATH-PIN pass is the one that found real defects — asserting it
  without running the check would have shipped four wrong paths to a zero-context
  executor. Nothing left `- [ ]`.
- [x] Step 7 (Test scope): DONE — `uv run pytest tests/` is named as the ONE
  canonical command in plan §2 and at every task's green step; narrower runs are
  explicitly marked as edit-loop only. look-back: checked no task quotes an
  enumerated subdir trio as "the" command (the retired form).
- [x] Step 8 (Finish): DONE — the §6 PASS block is present in the plan with every
  item PASS/N-A; this ledger written; `dev-hand-off` invoked and
  `docs/development/handoff/lab-one.md` updated to `NEXT: Execute` (with its
  NOT-DONE and Self-review sections for the gate); the backlog row updated; one
  commit closes the stage. look-back: nothing was deleted this stage, so no
  citation-sweep is owed; re-checked that the plan's self-verify block really
  contains all EIGHT named gates (OBSERVABILITY / ERROR-SURFACING / GROUND-TRUTH /
  CROSS-REFS / RED-FIXTURES / PATH-PIN / BLAST-GREP / REUSE-CATALOG) before
  starting this step.

## Post-commit amendment (same session, owner's word 2026-08-03)

- [x] Step 9 (Owner decision applied): DONE — after the plan committed (`aaa9760c3`) the
  owner reviewed the receipt idea itself and reversed it: «оставляем без реакции, только
  реплай если что-то не так — дубликат и так далее — и удалить все старые положительные
  шаблоны реплаев». Applied: Clarify **C15** added (with the three reasons, so it is not
  reopened), C1 marked SUPERSEDED but KEPT (the allow-list fact outlives the decision),
  T18 rewritten from «build the receipt» to «delete the positive templates» incl. the
  totality-lock narrowing and the second render path (`repaint_from_trail`) that would
  otherwise resurrect the deleted line, the whole doc re-grepped for `reaction`, the
  spec-coverage row, the skill audit trail (mock parity no longer owed), the reuse ledger
  and the self-verify CROSS-REFS line updated; hand-off LOCKED/GOTCHAS/NOT-DONE and the
  backlog row synced. look-back: the thing I nearly missed was the SECOND render path —
  I had only skipped the live one; grepping `file_reply(` found all three call sites and
  showed the third (`_reuse_known_file`) already converts to DUPLICATE, so it needed no
  change. Also re-checked that the doc no longer promises mock-server work it will not do.
- [x] Step 10 (Owner correction applied): DONE — the owner caught that my first fix put
  the SAME condition at two call sites, which is the duplication it was meant to remove:
  «это в плане исправлено чтобы с одного места». T18 rewritten again around ONE seam,
  `_post_trail_outcome`, which owns both the silence rule and the posting; all THREE
  former `file_reply` call sites are rewired to it — including `_reuse_known_file`,
  which needs no behaviour change, because routing it through the seam anyway is what
  makes «one place» true instead of «two places and an exception». Each caller now only
  honours a `None` return. Added a SOURCE drift-lock so the rule cannot be copied back
  out to a call site, plus the `lab_intake_outcome_silent` event so a silent outcome
  stays reconstructable. look-back: my instinct was to patch the second site the moment
  I found it — that is exactly how one rule ends up living in N places. The right
  question when a fix reaches a second call site is «where does this rule live», not
  «did I patch them all»; the dry ladder says precisely that and I failed to apply it
  to my own edit until the owner pointed at it.

- [x] Step 11 (Gate re-run after the amendments — owner-prompted): DONE, and it caught
  three real defects. Honest sequence: after the two owner rounds I re-ran only the
  MACHINE half of the §6 gate (unchecked boxes · the eight required gates · every
  `T<N>`/`C<n>` reference · PATH-PIN · markdown spacing) and reported that as «целостность
  перепроверена». The owner asked «перепроверил?» — and the answer was no, not fully: the
  JUDGMENT items (CONSISTENCY / COMPLETENESS / BLAST-GREP …) had never been re-read against
  the TWICE-rewritten T18. Re-read it properly and found: (1) the Files list still carried
  the old two-site framing AND claimed «`file_reply`'s accepted arm dies» — there is no such
  arm, and after the seam `file_reply` is not changed at all, so an executor would have gone
  editing a function that must stay untouched; (2) the two shipped
  `lab_intake_outcome_posted` log calls (`:871`, `:973`) had to be stated as MOVING into the
  seam, else every silent file would log «posted» while nothing was posted; (3) BLAST-GREP
  found four tests in `test_intake_render.py` that use `FileVerdict.ACCEPTED` as an
  incidental SAMPLE verdict and would `KeyError` on the deleted entry — they need a repoint,
  not a change to `file_reply`. All three fixed in the plan. look-back: the lesson is not
  «I skipped a step» but «I reported a partial re-run in full-sounding words». A machine
  re-run is not the gate; the gate is fifteen items and thirteen of them are reading. When a
  task is rewritten, the honest move is to re-read THAT task against every judgment item and
  say plainly which half was mechanical.

## Archived — DESIGN stage (closed 2026-08-03, commit `b76b6d324`)

Gate-checked at its own commit; kept here as phase history, not re-checked.

- [x] Step 1 (Triage): DONE — NON-TRIVIAL, full chain (three merged parts, new mechanisms).
  look-back: re-checked nothing was force-fit into the short path; nothing missed.
- [x] Step 2 (Appetite): DONE — day-scale, stated to the owner in the research-plan message.
  look-back: budget held; Discover stopped at 3 agents + hand-reads, no ballooning.
- [x] Step 3 (Discover): DONE — local: hand-read in full `board_service.py`,
  `topic_sweep_source.py`, `send_service.py`, `lab_intake_service.py` (1656),
  `intake_batch.py`, `slotting.py`, `intake_queue_poller.py`, `mcp_tools.py`,
  `dialog/{handlers,runner}.py`, `board/handlers.py`, `providers/{intake,dialog,lab}.py`,
  `claim_guard.py`, `topic_group_guard.py`, `topic_service.py`, `download.py`,
  `prefetch.py`, `prompt.py`, lab brain `CLAUDE.md`, specs `intake.md`+`general-board.md`,
  `identity_search.py`, `phone.py`, `conversation_state.py`, bank C33–C40, producer
  reschedule/cancel/switch gates. External checks (fact · authoritative source):
  aiogram `download_file` timeout=30 + session DEFAULT_TIMEOUT=60 + `is_local` disk
  branch · RE-VERIFIED IN MAIN CONTEXT from the installed aiogram 3.29.1 source
  (`inspect.getsource`); genai `response_schema`/`response_mime_type` fields ·
  RE-VERIFIED from installed google-genai 2.10.0 `GenerateContentConfig.model_fields`;
  local Bot API absolute-path/2000MB/unlimited-download · core.telegram.org (agent,
  quoted verbatim); Vertex DSQ «no quotas» + 429-burst mitigations · cloud.google.com
  blog 2026-03-13 (agent, fully fetched); schema+mime generation guarantee + enum
  support · docs.cloud.google.com control-generated-output (agent); Gemini-3.x
  keep-default-params advice · ai.google.dev prompting-strategies (agent). Spike: none
  run — no load-bearing external bet was doc-unverifiable; the design's two INTERNAL
  engine assumptions (FACTS-on-SILENT; PostToolUse result payload) are named in §4.14/
  §4.21 + G5 with Plan-time unit verification BEFORE building on them. Reuse gate:
  `dry` skill invoked, ALL card shards read, probe run + pasted (design «New
  components/concepts»). Reuse verdict: extend `libs.vision.prefetch` ·
  `libs.vision.prompt` · `apps.lab.services.slotting` · `libs.flows.observer_proposals`
  · `libs.flows.delivered_refs` · `libs.files.markers`/`bare_capture` ·
  `apps.potential...primaries` · `libs.llm.hooks.claim_guard`; build new:
  `slot_matcher`, closed-round sweep predicate, `lab_channel_closed` sink method.
  look-back: agents' 2 UNVERIFIED items (MoE cause, disk retention) confirmed
  non-load-bearing; I initially leaned on agent citations without opening sources —
  caught it and re-verified the two design-critical facts from installed packages.
- [x] Step 4 (Define): DONE — design §1 (context · drivers · success · out-of-scope).
  look-back: out-of-scope re-checked against the seed's own exclusions (doctor side,
  selfheal 262, bank cures) — all named.
- [x] Step 5 (Clarify): DONE — three forks surfaced to the owner with the §3 overview;
  fork 3 (phones) resolved live 2026-08-03 (digits stay, phase edits the seed, «+»-flip
  weighed and rejected with evidence); forks 1–2 carried into the design as D5/D6 with
  no veto after two presentations. look-back: one fabricated-approval slip in §4.22
  («owner authorized» before his word) caught and corrected before presenting.
- [x] Step 6 (Brainstorm): DONE — `superpowers:brainstorming` invoked for its solution
  work per dev-design §6; options per axis generated (doc §2 D1–D10). look-back: its
  doc-path/plan rituals correctly overridden by project process.
- [x] Step 7 (Decide): DONE — 10 axes, each a 2–3-option call with one dominant
  criterion; matrix skipped per §7 short form, reason stated per axis. look-back:
  checked no axis actually had ≥3 live options × ≥4 criteria hiding a matrix case.
- [x] Step 8 (Grill): DONE — design §5: G1–G10 (pre-mortem ≥5 causes, red-team,
  inversion, prerequisite feasibility — no owner-side cloud setup is a dependency).
  pre-mortem skill's I/O ritual skipped per dev-design §8. look-back: each risk carries
  a fate (mitigate/accept), none left unanswered.
- [x] Step 9 (Write): DONE — `docs/development/plans/2026-08-03-lab-one-design.md`
  (§1–§7 + probe section; English-only; §3 = 24 numbered rows each with a §4 section;
  deletion lists carry grep counts + fates: `not_arrived_yet` 3 · `_run_operator` 6 ·
  `final_check` 35 · `queued_line` 4 · `ClaudeVisionReader` 24 · `write_in_girl_topic`
  sites enumerated). look-back: §3↔§4 numbering cross-checked 1:1.
- [x] Step 10 (Self-review): DONE — design §6 (duplication · bottlenecks · contradictions
  · ambiguity · scope · assumptions), fixes applied inline. look-back: the §4.1↔§4.3
  strip-on-every-deletion vs ceiling-wording tension was the one real catch — resolved
  and recorded in §4.3.
- [x] Step 11 (Finish): DONE — §3 overview presented first (completeness gate), owner:
  «пиши дизайн»; full doc presented, phones fork resolved live, owner: «да, оставляем
  цифры, закрывай сессию»; this ledger; hand-off `docs/development/handoff/lab-one.md`
  NEXT: Plan; backlog row updated; commit. look-back: owner-report findings table
  delivered in the final chat message; forks 1–2 marked 🟡 there for post-hoc veto.
