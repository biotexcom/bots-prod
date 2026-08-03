# Hand-off — lab-one

**Backlog row:** `docs/development/backlog.md` → medtrack → "lab-one".
**Design:** `docs/development/plans/2026-08-03-lab-one-design.md` (READ FIRST — the full spec).
**Plan:** `docs/development/plans/2026-08-03-lab-one-plan.md` (READ SECOND — 29 tasks, execute in order).
**Part-C seed (evidence record):** `docs/development/plans/2026-08-01-identity-findings-seed.md`.

## Checklist
- [x] Design · commit `48a8f8ee7`
- [x] Plan · commit `aaa9760c3`
- [x] Execute · commit `2e8ca1c8d` (39 commits, `23e068108`…`2e8ca1c8d` — all 29 tasks)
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

## SCOPE of next step — Post-work

**Execute is COMPLETE: all 29 tasks shipped, green and committed** (39 commits,
`23e068108`…`2e8ca1c8d`). Evidence, run at the close:
- `uv run pytest tests/` → **8919 passed, 7 skipped, 1 xfailed, 0 failed** (35 s).
  Baseline before the phase was 8768.
- `uv run ruff check apps/ libs/` → All checks passed. `uv run mypy apps/ libs/ db/`
  → Success, 662 files. ZERO findings in production code.
- `bash tooling/dry/check.sh` → `== dry gate: GREEN ==`.
- `tests/mock_server/` → 217 passed; the parity drift-locks are green.

**Four commits land AFTER the Execute close commit (`2e8ca1c8d`) — read them, they are
not stragglers.** `d3cd45292` + `bcff339ee` applied both brain texts on the owner's
word and cleared the deploy blocker. `acc0a59f6` + `1f032107f` are ESTATE repairs the
brain work uncovered, not lab-one scope: the harden brain-template's interface-token
gate checked only one direction (it was ticked in good faith on a rewrite that had
dropped six live contracts), and the routing rule «read `superpowers:writing-skills`
before editing skill prose» had no enforcement at all. Both are journaled (repairs
420 · 421 · 423 · 425) and both carry their own guards —
`tests/libs/llm/test_brain_marker_drift.py` and the rebuilt cases in
`tests/test_hook_wiring_drift.py`. The second one was REJECTED by an independent
verifier on its first attempt and redone; the journal row records that, not a clean
success.

Post-work owns: the reviewer fan-out (bug-hunting review of the whole diff is
NOT an Execute step, owner 2026-07-08), `/pr-review-toolkit:review-pr`, and the
merge decision. The diff is large by design — this phase changes behaviour in
three parts; a big diff here is expected, not a signal.

**The phase is NOT deployed and must not be.** `master`→`main` stays closed
(big-bang + DEPLOY-ORDER F2-23). Post-work merges the worktree branch into
`master` locally, nothing more.

## READ-FIRST
1. `git log --oneline 7b7d06073..HEAD` — 39 commits, one per green task, each message
   stating WHAT and WHY. This is the phase's real ledger; read it before the plan.
2. `docs/development/plans/2026-08-03-lab-one-plan.md` — the plan AS AMENDED. Its §4
   Clarify log and the two Execute amendments (T5's two-cutoff defect, T15's dropped
   seatbelts) are the most valuable sections; do not "restore" any wording they replaced.
3. `docs/system/apps/lab/intake.md` + `general-board.md` + `logging-events.md` — the
   CURRENT behaviour truth, rewritten at T27 against the shipped code.
4. `apps/lab/services/slot_matcher.py` (447 lines, read whole) — the module that replaced
   the intake operator. Its docstring states the one constraint everything else follows:
   a false ACCEPT is the only unacceptable error.
5. `apps/lab/services/lab_intake_service.py` (BOTH pages — it is ~1830 lines and the Read
   tool truncates it) + `slotting.py`, whose `apply_slotting` is the UNTOUCHED authority.
6. `docs/development/proposals/` — the TWO brain texts this phase wrote but could not
   apply (`2026-08-03-lab-operator-brain.md`, `2026-08-03-producer-closing-formulation.md`).
   Post-work must surface both to the owner; see the 🔴 residual below.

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

NEW, learned at EXECUTE (each cost real time — do not re-derive):
- **A DI SIGNATURE change is a park-wide change.** T14 added a dep to
  `LabIntakeProvider`; four DOCTOR test containers list providers by hand and
  include the lab set, so their graphs stopped resolving. I missed it because
  after T14 I ran only `tests/apps/lab/` and `tests/libs/vision/`. After ANY
  provider signature change, run `uv run pytest tests/`, not the subtree.
- **Eight hand-written test containers now need `VisionPrefetchService`** —
  four lab (`test_lab_wiring_smoke`, `test_lab_sweep_job`, `board/test_setup`,
  `providers/test_lab_providers`) and four doctor. Production is fine:
  `VisionProvider` is already in `get_libs_providers()`.
- **The one-boundary drift-lock greps PROSE, not just code.** T12's explanatory
  COMMENT named `ANALYSIS_ACCEPTED` and the lock went red. Say «the boundary
  event», never its name, outside `primaries.py`.
- **A retry reason that goes through `str.format` must double its literal JSON
  braces.** T10's kind reason carried `{"kind": "relay_out"…}` and raised
  `KeyError` at block time — caught only because a test drove the block path.
- **The shipped self-report belt already owns the single-id anchor case**, so a
  new anchor rule only covers the MULTI-id gap; a test that expects the new
  wording on a single-id reply will fail with the old belt's message instead.
- **`AsyncMock(spec=…)` defaults are TRUTHY**, which silently arms any new
  `if await repo.something()` guard everywhere. T8's harness needed
  `closing_event_at.return_value = None` as an explicit default.
- **`mark_no_show`/`cancel_send` tests must re-fetch:** the rename paints from
  the send read AFTER the transition, so a static `repo.get.return_value` shows
  the pre-close status. Use `side_effect=[before, after]`.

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
- **The plan gate treats ANYTHING under `docs/development/plans/` as a cycle plan** and
  demands the full 8-gate Self-verify checklist (OBSERVABILITY, ERROR-SURFACING,
  GROUND-TRUTH, CROSS-REFS, RED-FIXTURES, PATH-PIN, BLAST-GREP, REUSE-CATALOG). A brain
  PROPOSAL is neither a plan nor a design, so it now lives in
  `docs/development/proposals/` — a new directory this phase created for exactly that.
  Do not move those files back.
- **A test that enters BELOW a seam cannot see the seam disappear.** This cost the phase
  two real regressions (T15b). The shipped blood-group and AFC tests all call `record()`
  directly, so when the matcher stopped supplying `blood_group` / `afc_counts_present`
  they stayed green while the only road to those gates was cut. When a phase REPLACES a
  write path, enumerate what the OLD path carried and check each field still has a road —
  the tests will not tell you.
- **`_STATUS_LINES` is a bare dict lookup**, so a verdict with no row raises `KeyError` at
  render time. `FileVerdict.QUEUED` therefore stays in the table as legacy-read even
  though §4.16 removed its only writer: a dev trail row stamped `queued` before the change
  would crash a poller repaint. Delete it only together with those rows.
- **`touch_activity` stamps `now()` and takes no `at=`** — a test that needs the room's
  clock at a specific instant writes `last_activity_at` directly (see
  `tests/apps/lab/e2e/test_topic_tail_lifecycle.py::_spoke_at`). Likewise the 48 h ceiling
  needs the CLOSING EVENT backdated (`_closed_long_ago`), not the activity.
- **The delivery guard fires on a NULL thread, not on «the round is closed».** A closed
  round whose room still stands keeps taking messages — that is the entire point of §4.1.
  `LabChannelClosedError` appears only after the sweep has taken the room. Three of my own
  E2E assertions got this backwards before the tests corrected me.

## NOT DONE / residual (mandatory)

**✅ The deploy blocker is CLEARED — both brain texts are APPLIED** (owner's word
«да надо делать», 2026-08-03; commit `d3cd45292`). `ai/surfaces/lab-operator/CLAUDE.md`
no longer instructs the two tools T16 deleted, and
`ai/surfaces/potential-normalizer/CLAUDE.md` carries the closing-question rule.
`door_brain` stays `closed` — the owner opened it once, by word, for these two files.

**Read this before touching either brain again.** Applying them found THREE defects
that a later session would otherwise re-create:
1. The T25 draft was a full REWRITE and silently dropped six live code contracts
   (`travels_out`, `relay_out`/`recipient`, `text_ru`, `[[CONFIRM]]`, `[[TOAST:]]`,
   the T2b privacy line). Three of those are read by `RelayDutyCheck` — this phase's
   own belt. `selfheal.md` forbids full-file rewrites for exactly this reason; the
   applied change is a seven-section delta. Journal: repair **420**.
2. `_fork_exception` sent only the evidence detail, not the design's three-part
   marker — so the brain would have paid for a SECOND read of every exception file.
   Fixed. Journal: repair **421**.
3. The zero-context reader found my new producer rule overlapped rule 8 with no
   tie-breaker. Rules 8 and 9 are now one idea each.

**Six ambiguities the reader found are PRE-EXISTING and still open** (journaled, not
swept): «operator» names both the AI and the human lab worker in the same file · the
confirm's language rule says Uzbek unconditionally in one sentence and «the sender's
language» in the next · «coded status lines» is used and never defined · the
`<example>`'s marker ORDER (TOAST before FACTS) is not stated to be a rule · the
general-topic section's routing line says «her owning manager» in a section whose
premise is that there is no specific girl · a re-ask rule that reads two ways. None
blocks anything; each is a wording repair for a session that opens these files next.

**Never run: no live acceptance, no deploy.** Everything below was verified by tests and
readings, never by a person using the bot:
- The General-hint LANGUAGE check the owner asked for (§4.7). The unit test covers a
  `ru` and a `uz` writer through the guard; the owner OBSERVED a wrong language live, so
  the code reading does NOT close it. Needs a real group session.
- The 5 h / 48 h tail, end to end in a real lab group.
- A real big УЗИ video over the local Bot API server (§4.18's size pre-flight and the
  180 s timeout are unit-tested against stubs only).
- Gemini's actual lab-perception output. `LAB_PERCEPTION_PROMPT` and its
  `response_schema` are tested against CONSTRUCTED `DocumentFacts`, never against a real
  read of a real Uzbek lab form. This is the single largest unverified assumption in the
  phase: every matcher rule consumes those fields.

**The alias dictionary is SEEDED, not corpus-mined.** `_ALIASES` in `panels.py` carries
the RU/UZ/EN spellings and abbreviations Uzbek labs print, written from the panel
definitions and domain knowledge — NOT measured against real forms. A missing alias
costs an escalation (visible, cheap); the drift-lock only proves every slot HAS aliases
and that none is short enough to match as a substring by accident (it caught `"RW"`).

**The T15 acceptance gate could not be run as the plan specified — the corpus is not
what the plan assumed.** The №24 corpus (`others/harvest/data/`, 4332 labeled rows)
labels MESSAGES by discourse category plus a media inventory; it has NO per-file ground
truth (no doc_type, no panel slot, no «this form belongs to that girl»), so «run the
matcher over the labeled corpus and compare slot decisions» has nothing to compare
against. Building that ground truth means hand-labelling thousands of medical images — a
phase of its own. What SHIPPED instead measures the real risk axis against 60 REAL
corpus names: **0 false accepts in 3532 wrong pairings**, own form accepted 60/60,
escalation mix 3484 `unknown_whose` + 48 `disputed_match`, indistinguishable band **8
pairs (0.23 %)**, pinned under 1 %. In this corpus every such pair IS one girl typed
twice («Ендирбаева Фарида» / «Ендербаева Фарида», 34 seconds apart, same manager).
**Owner decision TAKEN 2026-08-03 — CLOSED, do not reopen:** thresholds stay
(`MAX_TOKEN_EDITS=1` / `MIN_MATCHED_TOKENS=2`); dropping to 0 was weighed and REJECTED
(every lab typo would become an extra brain question). The cheap insurance the owner
chose instead — cross-check the DATE OF BIRTH when the form prints one — is the backlog
row **`lab-dob-cross-check`**, its own phase, NOT lab-one's scope.

**Owner decision TAKEN 2026-08-03 — the architecture stays as designed (D4): CLOSED, do
not reopen.** The owner asked whether letting Claude read Gemini's extraction and decide
the routing itself would be more reliable than code deciding. Researched online and
answered NO: the messy half (crooked photo, varied forms, handwriting) is absorbed by
Gemini, where the model is irreplaceable, while a decision over already-extracted text is
where a model adds only run-to-run variance. The honest counter-argument — a hand-written
dictionary is brittle to spellings its author did not foresee — is answered by the
failure DIRECTION: a missing alias escalates VISIBLY, it never fills a wrong slot. What
it does argue for is mining the aliases from real forms (the residual above).

**Two defects I introduced and fixed inside the phase, recorded because the CLASS
matters more than the instances:**
1. The first matcher silently dropped `blood_group` and `afc_counts_present`, killing
   the ф3 donor-AFC seatbelt and the blood-group verification hook — both live BEFORE
   this phase. Nothing went red (see the gotcha about tests entering below the seam).
   Fixed at T15b with tests at BOTH levels; the plan carries the amendment.
2. Wiring the printed group through then exposed a THIRD loss: the enum wall
   `_valid_blood_type` had gone with `mcp_tools.py`, so an unvalidated string could
   reach `contacts.blood_type`. Restored at `record()`, the seam every caller passes.
   Both repairs were run against the broken code first and shown to fail.

**Repo-wide lint baseline, untouched by this phase.** ~28 mypy and 12 ruff findings
remain across the tree, ALL in test files this phase never opened — verified by crossing
each finding's path against `git diff --name-only 7b7d06073..HEAD`. Production code
(`apps/ libs/ db/`) is at ZERO for both. Not this phase's to fix; stated so nobody reads
the repo-wide number as a regression.

**Selfheal journaling: 2 rows this session.** Repair **364** (`fixed`, class
`rule-understates-requirement`) — `dev-setup.md`'s local-Bot-API section was written as
an optional dev convenience while the lab surface actually REQUIRES it; retitled and
rewritten through the door contract (rules-gate + a fresh zero-context wording reader),
own commit `343e4913c`. Repair **365** (`proposal`, class `rule-gap`) — filed, not
repaired. Rows 366–385 in today's window belong to the Saturday machine and other
sessions, not to this one.

**Carried forward from Plan, still open:** repair **332** (`open`, class
`claim-guard-target-overmatch`, `.claude/hooks/checkout-claim-guard.sh`) — the guard
reads its target with an unanchored sed over the WHOLE command text, so a `git -C <main
checkout>` inside a heredoc PAYLOAD is mistaken for the write target. Filed with its
prescription and a two-scenario probe; the hooks door is OPEN battery-gated, so it is
launchable. Also repairs **323** and **324** (both `doc-miss` proposals).

## Self-review (mandatory)

Fresh-eyes pass over this stage's own 39 commits, run right before this hand-off.

- **MISS — the big one, and it is a class not an incident.** I replaced the lab's write
  path (T15/T16) without enumerating what the OLD path carried. Two fields fell on the
  floor (`blood_group`, `afc_counts_present`) and took two live seatbelts with them, and
  the whole existing test suite stayed green because every one of those tests enters
  BELOW the seam I had just removed. It surfaced at T27 only because the spec template
  makes me re-grep every symbol I cite and `_valid_blood_type` did not exist. **Habit to
  carry: when a phase deletes a write path, list its arguments FIRST and prove each one
  still has a road — a green suite is not evidence here, by construction.**
- **MISS — verification scope after a DI change.** T14 added a provider dep; I ran the
  touched subtree and left 11 doctor tests red. A DI SIGNATURE change is park-wide. The
  rule is now a GOTCHA above, and I ran the full suite at every checkpoint afterwards.
- **TWICE — the T15 corpus gate.** My first run reported 8 «false accepts»; they were the
  same girl typed twice, 34 seconds apart. I had to build the measurement twice because
  the first one defined its band without using the matcher's own normalization. The
  second version fixed the GATE's premise rather than the threshold, which was the right
  correction — but reading the corpus's own duplicates BEFORE designing the band would
  have skipped a whole cycle.
- **TWICE — three E2E assertions.** At T28 I wrote three assertions that contradicted
  correct code (candidacy vs deletability, delivery into a closed-but-standing room, the
  ceiling ignoring activity). Each failing test cost a diagnosis round. They were cheap
  because the code was right, but they show I was testing my MEMORY of the rules rather
  than re-reading the predicate I had written a day earlier.
- **SIMPLER — the silence rule.** T18's single seam (`_post_trail_outcome`) is the
  cleanest thing in the phase, and it exists because the owner insisted on «с одного
  места» rather than a rule repeated at three call sites. The same shape would have
  helped elsewhere: `_ESCALATION_CATEGORY`, the two clocks, the alias table are each one
  home for one decision. Where I did NOT do it — the glance category still travels
  alongside the matcher's `doc_type` even though only one of them routes — I had to
  delete a dead set (`_ANALYSIS_ARM`) at T27 to prove it.
- **TIME LEAK — hook shapes, again.** Three commit round-trips: the literal
  `## Self-verify` heading, the combined stage+commit, and the plan gate firing on a
  brain proposal that merely happened to live under `plans/`. The first two were already
  GOTCHAS from Plan and I still paid them; the third is now a GOTCHA and a new directory
  (`docs/development/proposals/`). **Habit: before the first commit of a stage, re-read
  the GOTCHAS I inherited — they are written for exactly this.**
- **NOT graded by me:** whether the matcher's rules are RIGHT for real Uzbek lab forms.
  I proved they are conservative and that the corpus's name distribution does not break
  them; nobody has yet fed them a real Gemini read of a real form. That is acceptance
  work, and Post-work's reviewer fan-out is the next judge — not me.

## Branch state — the work is on `worktree-primary-transition`, NOT yet on `master`

39 commits (`23e068108`…`2e8ca1c8d`) live on the worktree branch
`worktree-primary-transition`, in the worktree at
`.claude/worktrees/primary-transition`. Design and Plan are already on `master`.

**Post-work merges it:** `git merge worktree-primary-transition` from the main checkout
(fast-forward preferred), then remove the worktree (`git worktree remove <path>` +
`git worktree prune`). Never push it. **No deploy** — `master`→`main` stays closed.

Worth knowing, from the Plan session: the merge can be BLOCKED by
`checkout-claim-guard.sh` when another session's claim on the main checkout is still
live. The claim's TTL is **2 h of write-idleness** (`CHECKOUT_CLAIM_TTL_S=7200`,
refreshed on every write), so read its mtime (`stat -c %y <checkout>/.git/session-claim`)
— under 2 h means wait, over means it is already free. Never route around the guard.

## NEXT
Post-work — invoke `dev-post-work`. Session model per `agent-models.md`: **Fable +
ultracode** (writer ≠ reviewer; the review fan-out is where agents may work).

## OUT of scope
Doctor-side topics/guard/flags (`engine-turn-policy` row) · selfheal repairs 262/323/324 ·
C39/C40 brain-TEXT cures (bank vehicle) · identity-layer person table · manager/doctor
vision routes' Claude fallback · widening `GEMINI_VISION_SEMAPHORE` · dropping the
deployed digit-expression indexes (025) · ANY deploy (big-bang + DEPLOY-ORDER F2-23 stand).
