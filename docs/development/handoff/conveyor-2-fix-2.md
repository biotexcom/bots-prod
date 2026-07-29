# Hand-off — conveyor-2-fix-2

**Backlog row:** `docs/development/backlog.md` → ### potential → "conveyor-2-fix-2".
**Design:** `docs/development/plans/2026-07-29-conveyor-2-fix-2-design.md` (the full spec).
**Plan:** `docs/development/plans/2026-07-29-conveyor-2-fix-2-plan.md` — **the WHOLE
phase, all 15 changes, 23 tasks** (Part I = T1–T9 the quick-UX slice; Part II =
T10–T23 threads, links, badges, removals, instant ✅, brain voice, doctor screens).

## Checklist
- [x] Design · commit `f55c6e360` — amended `47743aa6e` + `24daee15b` (phases
  collapsed; change 15 CLOSED with the owner in chat)
- [x] Plan (Part I slice) · commit `06e7a8930`
- [x] Plan (whole phase, changes 1–15) · commit `665d28f88`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Turn the 11 owner findings of the 2026-07-28/29 live run
(`others/acceptance/conveyor-2/conveyor-2-fix-2.md` — gitignored, lives in the MAIN
checkout's `others/`, readable from any session by absolute path) into shipped
behaviour: human bot voice, ONE thread-message per correspondence
(manager↔lab/doctor) with temp file links, unified 💬N badges and ✅ buttons,
instant confirm redraw with an unfinished-confirms net, and the brain bans. 14
changes in 4 phases (design §3): A quick UX → B correspondence core → C instant ✅
→ D brain voice.

**Phase A** (this plan) is the quick-UX slice: the thinking bubble loses its Cancel
button · one universal idle prompt · the group confirm gains ✅ and its press finally
toasts · brain Markdown converts at every display boundary · «33 лет» reads «33 года».

## LOCKED decisions
Carried from Design (never re-litigate):
- Conversation = event-fold over `candidate_events` + new per-performer
  `CONVERSATION_READ` event; NO dedicated conversation tables (design §2, D6).
- [Прочитано] = conversation closed; the next message starts a FRESH thread; old
  rounds live only in the DB/brain (owner: «если прочитано — начинается всё заново»).
- Files in threads are word-links («📎 фото 1  📎 фото 2  🎥 видео», SPACES only, no
  dots — owner hates dots) via our `GET /files/{token}` endpoint; tokens die on
  [Прочитано] + safety TTL; NO Google Cloud in this path.
- ONE bot serves every surface (verified `libs/providers/infra.py:90`) — file_id
  fetch works across groups/DM; prod big files come off the local Bot API disk.
- The untracked «plain message» delivery kind is REMOVED — one conversation shape;
  `mark_messages_seen` and the dialog re-telling are retired with it.
- The question line «🔵 … вопрос врачу/лаборатории», its expandable and the
  «💬 есть ответ — спроси меня» card line are REMOVED everywhere;
  `question_state.py` bookkeeping STAYS (gates + Q↔A pairing + brain STATE).
- Correspondence is its OWN layer, decoupled from actions (owner: они никогда не
  блокируют друг друга).
- Confirm buttons: ✅ + word everywhere; every confirm press toasts.
- Universal idle prompt **Что делаем дальше?** / **Endi nima qilamiz?** on the 4
  action surfaces ONLY — mid-flow per-action prompts stay (handlers-potential §39).
- Instant ✅: toast → sync `unfinished_confirms` INSERT → immediate card redraw +
  Redis binding → background work; failures page the error topic + repaint back; a
  startup lifespan step pages stale rows. No replay machinery (owner fixes by hand).
- Brain texts (phase D) are authored VERBATIM at Plan (R1 rider) and owner-approved
  before Execute; calibration examples from the findings ledger are NEVER
  transferred into the brain (not into 3-examples.md either).
- Native private-chat topics and Mini App chat: rejected/deferred — do not re-open
  (design §7).

Added by this Plan session (phase-A scope, grounded in code — see the plan's clarify log):
- Change 2's real target is `libs/templates/flows.py::FlowPrompts.brain_entry_prompt`
  — NOT `templates/main_card.py` / `analysis_templates.py` as design §3 says (C1).
- Change 4 is TWO independent leaking sites, not one (C7): `compose_relayed_speech`
  (escapes but never converts) and `render/inbox_items.py` (neither escapes nor
  converts).
- The lab confirm handler is the silent press the ledger asked us to find (C5).
- `md_to_telegram_html` gains a keyword-only `quote` flag so `libs/telegram/speech.py`
  keeps its deliberate `quote=False` apostrophe decision (C9).

## SCOPE of next step
**Execute** — the plan, T1 → T23, one commit per green task. Part I first (T1–T5 are
`[P]`), then Part II per its graph (T10/T11/T12 `[P]`).

**Model: Fable + xhigh** (`agent-models.md` brain-wording row; ultracode adds nothing
at Execute — subagents forbidden for its work).

**OWNER GATE (R1) — SATISFIED, conditionally (owner 2026-07-29, in chat):** «тексты
построены на принципах, нет будет противоречий в мозгу с ними — если да,
подтверждаю» — approval is granted PROVIDED the brain ends up contradiction-free
against the principles. The Plan-session sweep found and eliminated three
contradictions in the same texts (the «present every field» passport rule; screen B's
card-№/phone dump; the 💬-styled lab-note offer) plus the stale responsibility-map
facts — all written into T20/T21 verbatim. The condition's closing proof is T20's R2
whole-bundle sweep at Execute: a NEW contradiction found there is resolved TOWARD the
principles and recorded in the commit — never asked back to the owner.

## READ-FIRST
1. `docs/development/plans/2026-07-29-conveyor-2-fix-2-plan.md` — §1 briefing (exact
   limit values), §2 invariants, §3 clarify log **C1–C28** (every Part II judgment call
   is pre-decided there), then the tasks. Written for a zero-context executor.
2. `docs/development/plans/2026-07-29-conveyor-2-fix-2-design.md` §2 + §4.1–§4.15 —
   the owner intent behind each task (the plan cites it but does not repeat it).
3. `others/acceptance/conveyor-2/conveyor-2-fix-2.md` (MAIN checkout `others/`) — the
   owner-verbatim findings. Read before touching any user-facing string.

## GOTCHAS
Phase-A specific (new this session):
- **`max-args = 8` is the hard wall for T5.** Adding `callback_answer` to
  `on_lab_confirm` (already 8 params) trips `PLR0913`, and `# noqa: PLR0913` is
  ratchet-blocked (`tests/tooling/dry/test_size_ratchets.py`, baseline 59). The plan's
  answer is the `LabConfirmDeps` bundle — do NOT "solve" it with a suppression.
- **T5 must not double-answer the callback.** aiogram's `CallbackAnswerMiddleware`
  answers in an UNWRAPPED `finally`; without `callback_answer.disable()` the second
  `answerCallbackQuery` raises. Read the plan's aiogram ledger row before editing.
- **T5's new Dishka key needs a container blast-grep.** The conduit-1b C3b precedent:
  test containers that do not use `get_all_providers()` raise
  `GraphMissingFactoryError`. The grep command is in T5's risk section.
- **T6 must keep `quote=False` on the speech path.** `tests/libs/telegram/test_speech.py`
  already pins a full string containing an Uzbek apostrophe
  (`test_owner_format_verbatim`) — with `quote=True` it goes red. That test is the
  regression net, not an obstacle to edit.
- **T1 reverses a fix-5 decision (F2-44).** After it, the manager has no way out during
  the busy window — that is the owner's explicit ruling (ledger 2), and the window is
  bounded by `run_once`. Delete the F2-44 comment with the code; leaving it makes it a
  lie.
- **`libs/flows/brain_dialog.py` is 992 lines against a 1000-line cap.** T1 only
  removes lines from it. Any phase-B addition to that file must go to
  `libs/flows/group_confirm.py` instead (that is why that module exists).
- **T7's site dies in phase B.** Design §4.10 replaces the inbox-item flow with the
  thread message. Fixing it now is deliberate (a live crash-on-`<` must not wait);
  phase B deletes it knowingly, and T8's guard survives — its `_COMPOSERS` tuple must
  gain `render/thread_message.py` when that lands.

Carried from Design (still true, for phases B/C/D):
- **Branch:** the design commit `f55c6e360` AND this plan commit `06e7a8930` live on
  the WORKTREE branch `worktree-fix-6-postwork`. `master` has moved to `84e143b59`
  (31 commits, ALL selfheal tooling — `git diff --name-only HEAD...master |
  grep -cE '^(apps|libs|ai)/'` → **0**, so no code this plan touches is stale). The
  merge is no longer a fast-forward and `docs/development/ledger.md` WILL conflict
  (both sides rewrote it) — resolve by union, keeping both phases' rows.
- The findings ledger is GITIGNORED (`others/`) — it exists only as a file in the
  main checkout; do not look for it in git.
- `CONVERSATION_READ` must be strictly per-performer — a lab read must never close
  a doctor thread (grill §5.1).
- Removing the untracked delivery kind: migrate EVERY caller in the same phase —
  producer brain rules, inbox reply path, RelayExecutor, lab General relays
  (design §4.7 caller map) — or doctor relays break at runtime.
- `mark_messages_seen` must be retired WITH the re-telling rule, else the brain
  silently wipes badges (grill §5.6).
- Thread reposts on reply bursts need a debounce (grill §5.7).
- The list ladder (fix-5 `build_b_winner_line`) loses its question rung — re-map,
  don't just delete (grill §5.10).
- Cloud Bot API getFile caps at 20 MB (verified, official FAQ) — dev degrades
  honestly for big files; prod streams from the local Bot API disk.
- The `unfinished_confirms` startup check goes into `main.py` lifespan NEXT TO
  migrations (main.md boot order) — not into a feature router.
- **Design §3's file columns are not trustworthy.** C1 proved change 2's column names
  two files that contain no prompt. Phases B/C/D must grep-verify §4.5 / §4.7 / §4.9 /
  §4.10 file lists the same way rather than trusting the enumeration.

## NOT DONE / residual (mandatory)
- **No code was written or run this session** — Plan stage; the last full-suite
  evidence is fix-6 Post-work's (`51453fb53`). Part II's behavioural RED fixtures are
  cited by the live line they contradict, not pre-run (they need a dispatcher/DB).
- **T20/T21 brain texts are NOT yet owner-approved (R1)** — presented in chat
  2026-07-29; Execute must not touch `ai/**` until his word lands.
- **Change 15 leaves a KNOWN GAP, deliberately unpatched.** The 🤒 Лечение button on the
  doctor screen was the only writer of `ACTION_SCHEDULED(kind="treatment")` against a
  doctor's plan step. Once deleted, a doctor-prescribed treatment step cannot be
  launched until conveyor 3 ships. Owner-sanctioned (`feedback_conveyor_no_interim_stubs`:
  big-bang, nothing on prod until ready, «дыру поздней фазы не пластырить»). Design
  §4.15 records it under KNOWN GAP — do not let a later session "fix" it with a stub.
- **No code was written or run.** Plan stage: every task's RED state was proven by
  probe or by reading the exact source line, but nothing was implemented and
  `pytest tests/` was NOT run this session (there is nothing new to test yet). The
  last full-suite evidence is fix-6 Post-work's, commit `51453fb53`.
- **The worktree branch is still NOT merged to master** (main checkout claimed by a
  live session, PID 1216480). Both the design and this plan exist only on
  `worktree-fix-6-postwork`. The merge is a real merge now, not a ff, and will
  conflict on `docs/development/ledger.md`.
- **T9's lab spec target is not pinned to one file.** `docs/system/apps/lab/` was
  listed but no file unambiguously documents the ✅ press, so T9 states a
  grep-then-choose instead of a path. Deliberate, not an oversight.
- **The universal prompt reaches ONE surface, not four.** Only 🧪 has an idle prompt
  in code today (C2); the other three show a mid-flow prompt or none. If the owner
  meant a prompt to APPEAR on all four, that is a new UI element and needs a design
  amendment — flagged to him in the session report, not decided here.
- **Selfheal journal: 0 observations journaled this session** — honest zero. Two
  design-doc inaccuracies were found (C1, C7) but they belong to an ACTIVE cycle
  document, not to the estate; they are fixed in the plan and recorded above rather
  than filed as estate defects.

## Self-review (mandatory)
- **(whole-phase Plan session, Fable)** What I MISSED until the line-by-line read: the
  `DOCTOR_MESSAGE` payload carries no doctor attribution — the design's per-performer
  threads were unbuildable as specced; caught only by reading both writers' payload
  dicts, became clarify C14 (additive `performer` stamp). Lesson: for any «per-X»
  requirement, verify the X is actually IN the data before planning the fold.
- **(same session)** What could be SIMPLER: the girl-less General thread (C16) is the
  phase's least-grounded corner — no event lane, Redis-only, a special dialog entry
  with `contact_id=0`. I kept it minimal per design §7, but if Execute finds it
  ballooning, the honest move is to flag it for a design amendment rather than grow it.
- **(same session)** Where TIME leaked: reading eight skills in full mid-plan. Correct
  per dev-plan, but half of each was already applied house style; a per-skill delta
  card («what this repo already encodes of it») would cut the re-read cost — Saturday
  candidate, not applied here.
- **The expensive miss: I sized change 15 before reading conveyor-2.** I told the owner
  it was «размером с конвейер» — 10 scenarios plus new brain rules — having looked only
  at the keyboards. He pushed back («ты вообще конвейер 2 смотрел?»), and he was right:
  `doctor_sink.py` already delivers verdict + kind + motivation + the full treatment
  plan, and `doctor_dispatch.py` already sends the girl automatically. Most of those
  buttons were pre-conveyor relics; the real remainder is FOUR manager-side facts. Rule
  for next time: before estimating the size of removing a surface, read what the
  upstream conveyor already writes into the same lane — the estimate was wrong by ~3x.
- **The other expensive miss: I invented a UI detail.** I drew a `[🥼 Врач ответил]`
  button that does not exist, to illustrate a screen. The owner caught it immediately.
  `feedback_only_from_code` exists precisely for this; illustration is not an exemption.
- **Where TIME leaked worst — explaining instead of asking.** Five consecutive attempts
  to put one question to the owner failed («не понял», «в чем суть?»). What finally
  worked was reasoning from what the manager can DO on a screen (can he type here?)
  rather than describing what the code renders. Lead with the user's action, not the
  code's structure.
- **What I MISSED first time:** I recorded `tests/libs/telegram/test_speech.py` as
  non-existent because an early `ls … | head -20` truncated the listing. The §6
  PATH-PIN gate caught it. Habit fix: never pipe `ls` through `head` when the output
  feeds a PATH-PIN claim — the truncation is invisible in the result.
- **What I did TWICE:** I read `apps/lab/features/dialog/handlers.py` in two passes and
  only found `_RelayPress` (the precedent that settled T5's shape) on the second. A
  single full read of the file before designing the task would have been cheaper than
  two targeted `sed` windows.
- **What could be SIMPLER:** T5 is the one heavy task in an otherwise one-line-each
  phase, purely because of the argument cap. It is worth asking at Post-work whether
  `max-args = 8` plus a `# noqa` ratchet is the right pair for aiogram handlers, where
  framework params (`cb`, `state`, `callback_answer`, `dishka_container`) already eat
  half the budget before any dependency.
- **Where TIME leaked:** chasing "the four action surfaces" through `main_card.py`,
  `analysis_templates.py`, `action_prompts.py`, `sub_track_b_menu.py` and
  `track_b_stage_view.py` before reading the owner ledger entry that defined it in two
  sentences. The ledger should have been READ-FIRST item 1, not item 2 — it is the
  source the design paraphrases.

## NEXT
Execute — invoke `dev-execute` → work the plan T1 → T23, one commit per green task,
on **Fable + xhigh**. T20/T21 owner-gated (R1). At session end T23 sets
NEXT: Post-work.

## OUT of scope
Design changes 5–13 (thread message, `ConversationState` fold, message-kind merge,
file-link endpoint + `libs/files/link_tokens.py`, 💬N badge unification, the question-line
removals, instant ✅ + `unfinished_confirms`, normalizer voice, brain bans). Any `ai/**`
edit. Any migration. Mini App chat view; native private-chat topics; general-topic
conversation history; every surface outside потенциальные/lab/doctor correspondence and
the files the plan names.
