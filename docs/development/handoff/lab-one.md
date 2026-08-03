# Hand-off — lab-one

**Backlog row:** `docs/development/backlog.md` → medtrack → "lab-one".
**Design:** `docs/development/plans/2026-08-03-lab-one-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-08-03-lab-one-plan.md` (READ SECOND — 29 tasks, execute in order).
**Part-C seed (evidence record):** `docs/development/plans/2026-08-01-identity-findings-seed.md`.

## Checklist
- [x] Design · commit `48a8f8ee7`
- [x] Plan · commit `aaa9760c3`
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
ONE merged phase (owner 2026-08-03) rebuilding the lab surface in three parts: PART A —
the girl-topic's life (unified 5h/48h deletion timer, no instant kills, no resurrection,
brain conduct + mechanical relay-duty check, General-thread manners, first-accepted
reschedule/cancel wall); PART B — fast quiet intake (Gemini prefetch per file at capture,
CODE slotting via a new pure matcher, exceptions-only conversational Claude, code-closed
collection, silence on a good file, big-video transport fix); PART C — identity hardening
(candidate coverage guard, digits-only phone wall, doc_type enum schema).

## LOCKED decisions
Design-stage locks (unchanged — never re-litigate):
- Timer = sweep-computed predicate per 15-min tick, NOT armed Redis timers
  (`arm_delete_timer` stays unused) — the 5h clock resets/holds dynamically (D1).
- Unanswered-exchange predicate reads `observer_proposals` + `delivered_refs` (libs,
  thread-keyed), never the potential-side fold (D2).
- Relay-duty check keeps claim-guard's one-retry-then-loud contract (D3) — the SEAM moved,
  see the Plan locks below.
- Slotting matcher is conservative dictionary+threshold code; ambiguity ESCALATES to the
  one conversational operator; acceptance gate = zero false-accepts on the №24 labeled
  corpus (D4).
- All-normal collected summary is authored by the conversational operator, committed by
  code; F2-59 belt untouched (D5 — owner saw the fork twice, no veto; 🟡 post-hoc veto
  right stands).
- Lab read route is Gemini-ONLY; the Claude eye leaves the lab arm only (D6, owner's word).
- Phones stored as DIGITS ONLY everywhere, forever (owner 2026-08-03 «да, оставляем
  цифры»); the phase edits his `others/acceptance/` seed too; «+» is added only at a
  future external API's own boundary if one ever demands E.164.
- **D8 is SUPERSEDED — there is NO arrival reaction at all** (owner 2026-08-03, see the
  Plan lock C15 below). Turn budget 6 (D9). Certain rejections keep code status lines;
  only unreadable/unknown-whose/disputed/non-analysis reach the brain (D10).
- Owner's 2026-08-01 seed rulings are preserved verbatim in the design — never
  re-litigate the 5h/48h numbers, the 48-over-24 choice, «только лабораторию», big-bang.

NEW Plan-stage locks — four design DETAILS were proven wrong against live code (three
kept their DECISION and moved only the mechanism; the fourth was reversed by the owner).
Full evidence in plan §4 (Clarify log):
- **C1 → C15 — the receipt is DROPPED entirely (owner's word 2026-08-03, CLOSED).**
  C1 found that Telegram's `ReactionTypeEmoji` allow-list is closed and contains no
  U+2705 (verified three ways: the official Bot API wording, the aiogram docs page, and
  the installed aiogram 3.29.1 source — 73 members, identical, ✅ absent). The owner then
  ruled on the idea itself: «оставляем без реакции, только реплай если что-то не так —
  дубликат и так далее — и удалить все старые положительные шаблоны реплаев». So T18 is
  now a DELETION task: no reaction anywhere, and the two POSITIVE reply templates
  («🟢 Принято» / «🟢 Qabul qilindi» and the legacy `ACCEPTED_STALE`) die with it. An
  accepted file produces NOTHING — the slot card is the whole confirmation. Do not
  reopen: the reasons (the receipt only covers seconds; through `GroupSender` it would
  land AFTER the tick it was meant to precede; bypassing the sender is an unmeasured bet
  against undocumented reaction limits) are recorded in plan Clarify C15.
- **C2 — the collected summary does NOT ride `run_topic_turn`.** Probe (run at Plan):
  `[[FACTS:]]` never survive a SILENT turn, and the FACTS+SILENT shape POSTS a fallback
  question into the girl's topic (`brain_dialog.py:651-657/669/687-692`). Task 17 runs a
  DIRECT one-shot on `LabDialogProcessManager` (same session key = same operator, memory
  hot) and parses the markers in lab code. Zero surgery on the shared engine.
- **C3 — the relay-duty check is NOT at the runner seam.** `run_topic_turn` returns a
  `TurnOutcome`, not the parsed reply (`brain_dialog.py:747-755`), and the only
  parsed-reply channel (`on_reply_posted`) fires AFTER the post. The check moves to the
  lab's existing ClaimGuard Stop hook with a ContextVar carrying the per-turn open-question
  fact — behind a probe (Task 10 step 0) with a named fallback if the ContextVar does not
  reach the hook.
- **C4 — the digits wall needs writer-normalization FIRST.** Migration
  `014_contact_phones_unique.sql`'s own header records MIXED-format storage, and the Mini
  App composes `dial + digits` (`webapp/src/i18n.js:147`), so a bare CHECK would turn the
  next manager card-save into a hard INSERT failure. Migration 026 ships four ordered
  statements: normalize inside `replace_contact_phones` + `move_to_trash` → data fix →
  `NOT VALID` CHECK → `VALIDATE`.

## SCOPE of next step
Execute the plan's 29 tasks IN ORDER, one commit per green task, with the three
checkpoints. Sequence: T1–T2 (probes, FIRST) → PART A (T3–T8, T10–T12) → CHECKPOINT A →
PART B (T13–T22, with **T9 executed right after T16** — it depends on `_fork_exception`)
→ CHECKPOINT B → PART C (T23–T24) → CHECKPOINT C → brains (T25–T26) → knowledge
(T27–T29). Every task in the plan names its exact files, interfaces, failing test, run
command, expected output, DoD and rollback — follow it, do not re-derive.

Two tasks OPEN WITH A PROBE and must not be built before it answers:
- **T2** — does the CLI actually send `tool_response` on PostToolUse? (the SDK TYPE has it;
  the runtime is unproven). Task 23's implementation branch depends on the answer.
- **T10 step 0** — does a ContextVar set by the runner reach the Stop hook? Branch A/B.

## READ-FIRST
1. `docs/development/plans/2026-08-03-lab-one-plan.md` — the whole plan. Its §4 Clarify log
   is the most important section: it records four places where the design and the code
   disagreed and how each was re-seated. Do not "restore" the design's wording there.
2. `docs/development/plans/2026-08-03-lab-one-design.md` — the WHY behind every task; §5
   G1–G10 carry the risk fates the tasks respect.
3. `docs/system/apps/lab/intake.md` + `general-board.md` — the CURRENT behaviour truth
   (both are rewritten by T27).
4. `apps/lab/services/lab_intake_service.py` (BOTH pages — it is 1657 lines and the Read
   tool truncates it) + `slotting.py` — `apply_slotting` and its tests are the UNTOUCHED
   authority.
5. `docs/development/conveyor-5-brain-case-bank.md` C33–C40 — the principles T25/T26 build
   on; re-check the tail with
   `grep -n "^## C[0-9]" docs/development/conveyor-5-brain-case-bank.md | tail -3` before
   assigning C41+.

## GOTCHAS
Carried from Design, still true:
- `last_activity_at` is touched ONLY by `open_topic` today — the timer is wrong until T3's
  four new touch sites land (drift-locked by T3's own test).
- The F-Z4a rebuild branch must die ONLY for CLOSED rounds — open rounds keep lazy rebuild
  (F2-32); a blanket delete breaks the 12h-idle path.
- Board-card divergence by close reason is UNTOUCHED (reschedule deletes the card, close
  tombstones) — only the TOPIC gains the tail; do not "unify" it.
- `record_analysis`/`mark_collected` MCP REGISTRATION drops, but `record()` /
  `mark_collected()` service methods STAY as code write-paths — the drift-locks around
  `_ACCEPT_VERDICTS` / the F2-59 belt / the УЗИ gate must keep passing untouched.
- aiogram `download(timeout=30)` is a SEPARATE default from the session's 60s — the fix
  targets the download calls, not the session. In LOCAL mode there is NO HTTP fallback: a
  volume/path mismatch raises `FileNotFoundError`, so `TG_BOT_API_DIR` ==
  `LAB__BOT_API_WORK_DIR` must hold.
- Vertex has NO quota number to verify (DSQ) — the plan builds OUR belts.
- The General-guard hint is mechanically per-writer already (`_t` under `LangMiddleware`)
  yet the owner OBSERVED a wrong language live — T11 ships the uz/ru writer unit test AND
  owes a LIVE acceptance check; do not assume the code reading closes it.
- The design names exact refusal-SENSE strings for `ProducerMsg` (machine-facing English);
  user-facing wording is ALWAYS brain-composed — never turn a sense line into a template.

NEW, learned at Plan (each cost real time to find — do not re-derive):
- **The migration number is 026, not 021.** The old «021 is taken» note was two migrations
  stale; `db/migrations/call_bot/` runs 001–025 (24 files; 018 never existed). Do not reuse
  the 018 gap — the runner applies in filename order on a fresh DB. Journaled as repair 324
  with the lesson: a numeric gotcha should name the CHECK, not the number.
- **`tests/libs/test_migrate_fresh_db.py:77` asserts `applied == 55`** (24 call_bot + 6
  potential + 11 lab + 11 conduit + 3 doctor) → becomes 56 with migration 026. It will go
  red the moment the migration lands; that is expected, bump it in the same task.
- **`apps/lab/services/lab_intake_service.py` is the ONLY entry in the file-length
  allowlist.** T16's deletions may HEAL it below 1000 lines, which makes
  `test_allowlist_entries_still_violate` go RED (shrink-only hygiene). T16 ends with the
  check + `tooling/dry/check.sh --shrink`.
- **`FileCategory` (8 members, the glance label) and the vision `doc_type` (10 canonical
  tokens) are DIFFERENT vocabularies.** The matcher routes on `doc_type`, typed as a new
  `DocType` StrEnum. Conflating them silently mis-routes selfies and documents.
- **`test_doc_type_vocabulary.py` walks only IMAGE + VIDEO today** — a new
  `LAB_PERCEPTION_PROMPT` would be UNGUARDED unless T13 adds it to the walked tuple.
- **`perception_prompt_for` must keep its single positional arg** — `surface` is a keyword
  WITH a default, or `test_perception_contract.py:47-50` breaks.
- **Gemini's 429 retry and the global endpoint already ship.** `libs/llm/gemini/client.py`
  pins `HttpRetryOptions(attempts=3, http_status_codes=[408,429,500,502,503,504])` and
  `Settings.gemini_location` defaults to `"global"`. Design §4.20(b)/(c) need NO new code —
  do not add a stamina wrap on top of the SDK retry (`error-handling.md` §4 forbids it).
- **Two semaphores, deliberately.** The new lab prefetch cap (10) bounds in-flight lab
  reads; `GEMINI_VISION_SEMAPHORE` (2) is SHARED with the classifier and manager/doctor
  surfaces — widening it is out of scope.
- **`BoardTemplates.could_not_process` may die entirely** — the design's 29-site grep
  counted DIFFERENT symbols (`FlowPrompts.brain_could_not_process` et al). The lab's own
  template has exactly 3 consumers, all lab.
- **The producer manager that needs `hooks=` is built in
  `apps/potential/providers/normalizer.py::NormalizerProvider`** (the producer dialog
  injects `NormalizerProcessManager` at `producer_dialog.py:392,843`), NOT in
  `providers/producer.py`. `TreatmentNormalizerProvider` is a different surface — leave it.
- **`apps/lab/features/dialog/handlers.py` sits at 9 `container.get` calls (a pinned
  ratchet) and its confirm handler is at the 5-dep cap** — T3's repo rides the existing
  `LabConfirmDeps` bundle, never a 6th `FromDishka` and never a new `container.get`.
- **`libs/lab_link` is stdlib-only and drift-locked** — `lab_channel_closed` takes
  primitives only.
- **Deleting the two positive status lines breaks a totality lock.**
  `tests/apps/lab/features/board/test_templates.py:112` parametrizes
  `test_every_status_line_is_bold_in_both_languages` over `list(FileVerdict)`. T18 narrows
  the source to the POSTABLE verdicts and adds a test pinning `_SILENT_VERDICTS` to
  exactly `{ACCEPTED, ACCEPTED_STALE}` — the contract becomes «every verdict that can be
  POSTED has a bold line», which is stronger than dropping the lock.
- **The silence rule gets ONE home — do not copy it into the call sites** (owner
  2026-08-03: «чтобы с одного места»). `file_reply` has three call sites today
  (`lab_intake_service.py:863` live, `:967` the poller repaint, `:1042` the byte-identical
  re-send). T18 introduces ONE seam, `_post_trail_outcome`, which decides silence and
  posts; all three are rewired to it and each only honours a `None` return. The third is
  routed through it too even though its verdict is already converted to `DUPLICATE` —
  otherwise «one place» would really be «two places and an exception». A source drift-lock
  asserts `SILENT_VERDICTS` is named in exactly one production file. Forgetting `:967`
  specifically would resurrect the deleted text on any crash-recovery repaint.
- **The `require-selfverify` hook needs a literal `## Self-verify` heading** — a numbered
  `## 8. Self-verify` does not match and blocks the commit. Cost one round-trip this stage.
- **Stage and commit in SEPARATE Bash calls** — a combined `git add … && git commit` is
  blocked by the same hook so it can inspect the staged docs.

## NOT DONE / residual (mandatory)
- No code was written this stage — Plan only. Zero production files changed.
- **T2's probe (PostToolUse `tool_response` at runtime) was NOT run** — only the SDK TYPE
  was verified (`claude_agent_sdk/types.py:317-325` carries the field). Running it costs
  one real Claude turn on the shared rate limit, which belongs to Execute, not Plan. Task
  23's implementation branch is therefore UNCHOSEN; the fallback is named in the plan.
- **T10 step 0's probe (ContextVar → Stop hook) was NOT run** — same reason. Branch A/B is
  UNCHOSEN; both branches are fully specified.
- **The panel alias dictionary is NOT built** — it is Execute work against the №24 corpus
  (4352 messages). The plan states the acceptance gate (zero false accepts) but the actual
  thresholds `MAX_TOKEN_EDITS=1` / `MIN_MATCHED_TOKENS=2` are STARTING values, unproven
  against the corpus; if zero-false-accept is unreachable with them, TIGHTEN (more
  escalations) and record the final numbers.
- **The prod pre-audit SELECT for the phone CHECK was NOT run on prod** — only on the dev
  DB (`bots_dev`: 4 rows, all digits-only, 0 non-digit). Prod is where migration 014's
  «mixed format» comment came from, so the real count is unknown. Execute runs
  `SELECT count(*) FROM call_bot.contact_phones WHERE phone !~ '^[0-9]+$'` (and the trash
  twin) on prod BEFORE any deploy.
- **The live General-hint language check was NOT run** — it needs a real group session.
- **New bank case numbers (C41+) are NOT assigned** — Execute assigns them against the
  bank's then-current tail (C40 as of 2026-08-03).
- **No test was executed this stage** beyond the two read-only probes
  (`split_silent_line`/`parse_reply_markers` and the dev-DB phone audit). The full suite
  was NOT run — nothing changed that could affect it.
- Selfheal rows filed this session: **3**. One is LAUNCHABLE WORK, not an observation:
  repair **332** (`open`, class `claim-guard-target-overmatch`, artifact
  `.claude/hooks/checkout-claim-guard.sh`) — the guard extracts its target with an
  unanchored sed over the WHOLE command text, so a `git -C <main checkout>` appearing
  inside a heredoc PAYLOAD is read as the write target and a write into the session's OWN
  worktree is blocked. Second false-fire of this guard the same day (repair 312 is the
  first). Filed with its prescription (anchor the `-C` read to the command-initial git
  invocation `lib-git-classify.sh` already tokenises) and a two-scenario probe: the payload
  case must pass, a real `git -C <main> merge` must still block. The hooks door is OPEN
  battery-gated, so this is launchable. The other two are proposals: repair **323** (stale
  `libs/llm/gemini/client.py` docstring claiming no Dishka provider imports it, while
  `libs/providers/vision.py:70` does) and repair **324** (the stale «021 is taken»
  migration-number gotcha). Both are `doc-miss` proposals; neither was repaired on the spot
  (both are outside this phase's file set and neither blocked the work).

## Self-review (mandatory)
- **MISS caught in-session (the big one):** I wrote the naive `CHECK (phone ~ '^[0-9]+$')`
  into the plan BEFORE reading migration 014, and 014's own header immediately overturned
  the premise it rested on. Habit to carry: when a plan adds a CONSTRAINT to a column,
  read every prior migration that touched that column FIRST — the constraint's safety is a
  property of the write path, not of the column.
- **MISS caught in-session:** I nearly listed `telegram-features` as a skip ("it's one
  reaction call"). Reading it is the only reason the ✅ defect was found. Habit: a skill is
  skipped on PROOF the topic is absent, never on the change looking small.
- **TWICE:** I verified the aiogram download timeout that the Design stage had already
  verified and recorded in its ledger. That re-check was cheap and it is the LAW
  (verify-don't-recall), so I would repeat it — but I should have read the design ledger's
  external-checks line first and re-verified only the design-critical half, not the whole
  list.
- **SIMPLER:** the three big findings (C1/C2/C3) all came from ten minutes of reading
  INSTALLED sources and running one 10-line probe. Running the design's two named
  "unverified assumptions" as probes at the START of Plan — before writing a single task —
  would have saved rewriting two task bodies. Next Plan: probe the design's own flagged
  assumptions first, then write.
- **TIME LEAK:** two commit round-trips lost to hook shapes I could have read first — the
  numbered `## 8. Self-verify` heading and the combined stage+commit. Both are now GOTCHAS
  above so the next stage pays neither.
- **NOT graded by me:** the plan's own quality. The §6 gate ran and its findings (four
  wrong test paths, one missing file line) were fixed, but a gate I run on my own work
  certifies nothing — Execute is the real judge, and a task that turns out under-specified
  is a defect to journal, not to argue with.

## Branch state — NOT merged (read before starting Execute)
Everything (the Design pair + the Plan commits `aaa9760c3` · `1ee1eab49` · `4d75524c3` ·
`ab9dbcb57` · `ff9de55e5`) lives ONLY on `worktree-primary-transition`. `master` sits at
`7ab395e0a` and is a strict ancestor, so the fast-forward is clean and conflict-free.

The merge was ATTEMPTED at the end of the Plan session and BLOCKED: `checkout-claim-guard.sh`
runs in enforce mode and the main checkout carries a live claim from another session
(`a0ef4581-…`, PID 329926, claimed 09:55, still running). That checkout is ON `master`
with a clean tree, so moving the ref under a live session is exactly what the guard exists
to prevent — the block is correct in mechanism even if that session is working elsewhere.

**Execute must NOT start on `master` assuming the plan is there.** Either work in this
worktree (its branch already has everything), or first fast-forward `master` onto
`worktree-primary-transition` from a session that owns the main checkout, then remove this
worktree (`git worktree remove <path>` + `git worktree prune`).

## NEXT
Execute — invoke `dev-execute` → work through
`docs/development/plans/2026-08-03-lab-one-plan.md` T1…T29, one commit per green task.
Session model per `agent-models.md`: **Opus 5 + xhigh** (Plan/Execute — code against ready
decisions; ultracode adds nothing there since subagents are forbidden for the stage's work).

## OUT of scope
Doctor-side topics/guard/flags (`engine-turn-policy` row) · selfheal repairs 262/323/324 ·
C39/C40 brain-TEXT cures (bank vehicle) · identity-layer person table · manager/doctor
vision routes' Claude fallback · widening `GEMINI_VISION_SEMAPHORE` · dropping the
deployed digit-expression indexes (025) · ANY deploy (big-bang + DEPLOY-ORDER F2-23 stand).
