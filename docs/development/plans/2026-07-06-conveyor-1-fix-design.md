# Конвейер-1-fix — live-acceptance findings — design

> Source: the live acceptance of Conveyor-1 (Способ Б session 2026-07-05 + the
> autonomous blocks C/C2/S/G/G2/D/H/P/F on 2026-07-06, artifacts in
> `others/acceptance/conveyor-1/`). The first runs of the REAL producer brain and
> the REAL lab group exposed the defects below; every E2E mocks the brain
> (`testing.md` #25), so none were caught by the suite.
>
> **#1 (`contact_id` never reached the brain, deploy-blocker) is FIXED** —
> commit `c84958bf` (2026-07-06, owner-authorized during the acceptance):
> code-supplied `contact_id` via `ToolContext`, removed from all producer
> schemas, drift-locked. Details live in the commit and `producer-dialog.md`
> §Tool seatbelts.
>
> Every remaining finding below carries an owner decision made during the
> acceptance (2026-07-06) or in this design session. This document restructures
> them into two executable phases + one carved-out phase.

## 1. Problem

**Context.** Conveyor-1 (producer dialog → lab send → lab group intake →
collected report) is built and dev-live but NOT deployed to prod. Live
acceptance proved the happy paths and the seatbelts, and exposed one systemic
weakness — the lab group's Telegram flood ceiling (20 messages/min per group;
sends AND edits share that one budget — TDLib maintainer, tdlib/td#3034)
breaks the intake pipeline in three distinct ways (file loss, false verdicts,
red error noise) — plus a set of smaller UX and correctness gaps.

**Decision drivers (in priority order):**
1. **A file must never be lost** — an inbound analysis file with zero DB/GCS
   trace (F-C7, proven live) is the worst possible failure of a medical intake.
2. **Operator trust in verdicts** — a false «🔁 Dublikat» on an accepted file
   (F-C4, proven live) poisons the board's core promise.
3. **Flood budget is a hard physical constraint** — pacing must be designed in,
   not retried around.
4. **The $200/mo Agent-SDK pool** — every unnecessary re-run of vision/operator
   is paid money (the blur file was read 5×, live).
5. Hard-UZ lab surface, bilingual templates via `_t`, structured logging,
   Redis-first state — the standing project rules.

**Success criteria.** RERUN.md scenarios C-1 (selfie), C-2 (blur), C-7 (broken
PDF), C-9 (injection) re-run clean; a forced `TelegramRetryAfter` at any group
send/edit point loses no file, produces no duplicate operator run, no false
verdict, and no unhandled red error; suite green.

**Out of scope.** The Z-gaps session findings (F-Z1a, F-Z1b, F-Z8a, Z9.6 … —
owner decides over its `solution-packet.md` separately); F-S1 (guard toast
language); the WAITING_* stranded-button pre-deploy item (backlog
«Pre-big-bang» block); userbot / access-management MCP / lab-group bootstrap —
carved out to the new `lab-access-mcp` phase (§4.14).

## 2. Decision

Per-finding target behaviour was decided by the OWNER during the acceptance and
in this session (each §4 item cites its decision). The design-level decisions
taken here:

- **D1 — one central flood-aware sender, not per-callsite try/except.** The
  acceptance showed the whack-a-mole shape of the alternative: F-C3 (callback
  answer), F-C3-kin (premature reply), F-C5 (placeholder sends), F-C7 (first
  send), F-C4 (verdict edit) are the SAME root failing at five different call
  sites. One choke point with queue + pacing + retry-after handling kills the
  class. Placement: `libs/telegram/` — the Конвейер-2 doctor group is the
  second consumer (same forum-group shape); rule-of-two across projects.
- **D2 — archive-first.** `capture()` (files row + GCS blob) moves BEFORE the
  first UI touch in `intake_file`. Even a total failure after capture leaves
  the file recoverable by `file_id`.
- **D3 — two phases (owner: «maximum two»).** fix-1 = mechanics (reliability,
  verdict truth), fix-2 = visible UX (button, ladder, checklist, naming).
  `lab-access-mcp` (userbot + access MCP + bootstrap) is its own future phase.
- **D4 — freshness: single 14-day threshold** (owner, this session). A result
  older than 14 days is rejected («2 weeks covers holidays»). The 8–60-day
  «accepted-stale» band is REMOVED; its enum members stay as legacy-read only.
- **D5 — #7 and #11 stay as their own fixes, not folded into #14.** The sender
  (D1) removes the flood CAUSE; #7 (middleware retry branch) protects EVERY
  surface, not only the lab group, and #11 (recorded-file invariant) is a
  data-integrity guarantee that must hold even if a future caller bypasses the
  sender. F-C3-kin (premature reply) IS folded into #14 (all group I/O goes
  through the sender). Defense in depth, deliberately.

No weighted matrix: every fork had ≤2 real options with one dominant criterion
(skill §7 short path); the acceptance evidence made the calls.

## 3. Changes — overview

Presented to the owner 2026-07-06 (this session); adjustments applied: #9 +
the #8.1 group bootstrap carved out to `lab-access-mcp`; freshness → 14 days;
two phases maximum; topic title carries NO counter — status emoji only
(owner first said yes to an n/m counter, then REVERSED it after the verified
fact that every rename drops a visible «topic renamed» service message into
the topic; renames now happen only on arrival-status change).

| № | Finding | Change (one line) | Phase |
|---|---|---|---|
| 1 | #14 | Central flood-aware group sender (`libs/telegram/group_sender.py`) — ALL lab-group sends/edits go through it; capture-before-placeholder; `_park_unexpected` enqueues even with `reply_id=None` | fix-1 |
| 2 | #11 + #12C | Enqueue predicate flips to «real technical failure only» (`error_text`), never after a recorded trail; the poller checks the trail before re-running → idempotent repaint, no second operator run | fix-1 |
| 3 | #7 | `TelegramErrorMiddleware`: the retry call inside `except TelegramRetryAfter` is wrapped by the same BadRequest/Forbidden catches as the first call | fix-1 |
| 4 | #6 | `TopicGroupGuard` early-passes bot messages + service content types (`forum_topic_created` & kin) | fix-1 |
| 5 | #12A/B/E | Vision `doc_type` vocabulary widened (`selfie / receipt / screenshot / document`); «handled» ≡ trail written (brain rule — already applied in the tree, committed here); last-resort fallback reply when a clean turn records nothing | fix-1 |
| 6 | #13 | `record_analysis` gains an `unreadable` outcome → the dead `FileVerdict.UNREADABLE` activates («⚠️ O'qib bo'lmadi» + the model's reason), replacing the false «not an analysis» label | fix-1 |
| 7 | NEW (supersedes §10.4) | Freshness: accept ≤14 days, reject older («⛔ 2 haftadan eski»); the STALE band + `ACCEPTED_STALE` writer removed (enum members legacy-read) | fix-1 |
| 8 | #2 | Passport date arithmetic moves to CODE: `read_file` appends ready-made `date_checks` facts (`expired / issue_in_future / age / date_order_ok`) for passports; the brain states them, never computes | fix-1 |
| 9 | #4 | Two-layer thinking: code appends one THINK-HARD line to the producer prompt on the turn that CARRIES a file (not the sticky `last_file_id`) | fix-1 |
| 10 | #5 | [📂 Mavzu] two states: 🟢 green URL button straight into the live topic / 🔵 blue callback that (re)creates + repaints to 🟢 + toast; the transient «топик готов» post deleted; the 24h sweep repaints 🟢→🔵; flood → «try in N s» toast | fix-2 |
| 11 | #10 + #10.2a | Per-file reply ladder (📥→⏳→👀→🧾→verdict, icons only, edited in place, reply ON the file); ONE checklist card = passport photo + caption checklist + buttons, IDENTICAL on the board and pinned in the girl's topic (one renderer; ✅/⬜ marks, [📋] toggle both places, green [📋] on collected; worst case measured 831/1024); NO dots animation anywhere in the group — incl. the lab-topic Q&A placeholder (static in group; §4.11а). **+ §4.11а download-failure closure (owner 2026-07-07): journal INSERT first-of-all · idempotent capture (probe, not attempt-0) · 📥 BEFORE download · download-failure + dead-letter edit the ladder reply · stamina mini-retry on get_file/download** · **+ §4.11б grace-window double-run closure (owner 2026-07-07): attempt-0 row born `processing` (deadline 900 s, poller-invisible; crash-rescue claim + mig lab/006 index) · same-`file_id` re-record idempotent → ACCEPTED, never false «Дубликат»** | fix-2 |
| 12 | #8 (reduced) | Girl-topic title `⏳/✅/❌ Фамилия И.О. (Manager)` — NO counter (renames only on status change; every rename posts a service message into the topic); topic icon by program (🤰 / 👶); 👶 replaces 🥚 EVERYWHERE (lists, reports, lab) | fix-2 |
| 13 | #3 | Migration DROP `lab_partners.panel` + `LabConfig`/`LabPartner`/SELECT cleanup + ~14 test fixture files | fix-2 |
| 14 | #9 + #8.1 | CARVED OUT → new phase `lab-access-mcp`: access MCP tools (add/remove people, rights), userbot-vs-invite-link decision, foreign-member policy, `bootstrap_lab` (create 🧪/❓ topics with icons, hide General, post + pin the board header — closes F-A2) | own phase |
| 15 | Post-work review (owner 2026-07-07) | Hardening batch §4.15: H1 `final_check` failure → ERROR + redue-retry (never a silently un-collected send) · H2 `_report_collected` narrow except + replayable 🟢 flip (`collected_reported` flag) · H3 GroupSender dedup-dict size cap (512) · H4 `QueueCategory`/`FileKind` Literals through the repo write path | fix-2 |

## 4. Detail

### 4.1 Central flood-aware group sender + archive-first (#14; fix-1)

**Live evidence.** F-C7 (16:33): broken PDF → the FIRST intake step (the
placeholder reply into the group) caught `TelegramRetryAfter 34s` → the
catch-all parked with `reply_id=None` → `_park_unexpected` returns early
(`lab_intake_service.py:554`) → **file lost with zero trace** (0 `files`, 0
GCS, 0 `lab_events`, 0 queue rows — verified in DB). Plus dozens of
double/quintuple runs across block C: every group send/edit is unpaced, so a
burst floods, the edit throws, the catch-all parks an already-recorded file,
the poller re-runs vision (paid) and re-writes events.

**Root.** `intake_file` order today: placeholder (`:273/:297`) → download →
`capture` (`:322`) → operator. The placeholder is FIRST, the archive later;
and no group I/O path handles `TelegramRetryAfter` (`_edit` at `:606` catches
only BadRequest/NotFound/Forbidden).

**Change A — `GroupSender` (`libs/telegram/group_sender.py`, new).**
- Per-chat queue + single worker task per chat; pacing ≤ ~18 actions/min per
  group (the documented budget is 20 msg/min, and sends+edits SHARE it —
  tdlib/td#3034; ~18 leaves headroom) + ≥1.1 s between edits of the SAME
  message id (heuristic safety margin — no per-message number is documented
  anywhere; the 20/min shared pool is the real constraint).
- `TelegramRetryAfter` → the WHOLE per-chat queue pauses `retry_after`
  seconds, then retries the same item transparently (never raises to the
  caller) — the python-telegram-bot AIORateLimiter «global brake» model; a
  LARGE retry_after additionally halves the drain rate for the next minute
  (the server signals «slow down», not just «wait»).
  BadRequest/NotFound/Forbidden pass through unchanged (business handling
  stays where it is).
- **No-op edits are skipped locally:** the sender keeps the last-sent
  text/markup hash per message and drops an identical edit before it reaches
  Telegram — a no-op edit still burns a budget slot AND raises «message is
  not modified» server-side.
- **Every send stamps an explicit `message_thread_id`** — a reply does NOT
  reliably inherit its target's topic (server-side inheritance is
  unconfirmed; field reports show replies landing in General when the thread
  id is omitted).
- API mirrors the aiogram calls the lab uses today: `send_message`,
  `send_photo`, `send_document`, `edit_message_text`, `edit_message_caption`,
  `edit_message_reply_markup`, `pin_chat_message`, `edit_forum_topic`. Send
  calls return the sent `Message` (callers need ids) — callers await through
  the queue.
- **Edit coalescing:** a newer queued edit for the same `(chat_id,
  message_id)` drops the older waiting one. This, not raw pacing, is the
  flood killer for the reply ladder (§4.11) and the checklist-card edits.
- **Ordering + await semantics (explicit):** per-message FIFO — coalescing
  only DROPS superseded edits, never reorders (a verdict edit can never be
  overtaken by an earlier stage icon). Awaiting a coalesced-away edit
  resolves normally (no error, marked superseded); awaiting a send resolves
  with the sent `Message` after the queue executes it.
- `create_forum_topic` / topic posts made during `open_topic` ride the sender
  too — topic creation and rebuild are group actions on the same budget.
- DI: the class lives in `libs/telegram/` (Конвейер-2 doctor group = second
  consumer); its APP-scope provider lives in `apps/lab/providers/` (new file,
  auto-discovered, zero edits elsewhere — DI rule 6). Lifecycle: provider
  `yield` + drain ≤5 s + cancel on shutdown.
- Logging: `group_send_retry_after` (WARNING, `retry_after`),
  `group_send_dropped_coalesced` (DEBUG), queue-depth WARNING at >20.
- Consumers rewired in fix-1: everything in `lab_intake_service.py`
  (`_ensure_reply`, `_ensure_header`, `_edit`, `_sync_header`,
  `_park_unexpected`), `board/handlers.py` (`on_premature_file`'s
  `message.reply` — closes F-C3-kin; `_edit_card`, `_edit_markup`),
  `board_service.py` (`deliver_message`, `open_topic` posts, pin),
  `send_service.py` (board card posts/edits/renames). The manager-DM dialog
  path is NOT touched — private-chat limits are per-chat and mild.

**Change B — archive-first.** `intake_file` new order: download → `capture`
(attempt 0) → placeholder reply → operator. The placeholder rides the sender
and cannot throw RetryAfter into the catch-all at all; even a hard crash after
capture leaves the file re-runnable by `file_id`.

**Change C — park without a reply.** `_park_unexpected` drops the
`if reply_id is None: return` guard: it enqueues with `reply_message_id=NULL`
(migration if the queue column is NOT NULL today); on a poller re-run
`_ensure_reply(reply_id=None)` posts the placeholder it never got. Belt for
whatever A+B did not foresee.

**Change D — journal-first (restart crash-safety; self-review find).** The
«file is never lost» invariant today holds only while the process lives: a
restart between capture and the verdict leaves a captured file NOBODY will
ever process (no queue row, no trail, no reply — silent). Fix with the
machinery we already have: right after capture (attempt 0) `intake_file`
INSERTS the queue row up front with `due_at = now + 5 min` (a processing
journal, not a retry), and `mark_done`s it on success. A crash anywhere later
→ the poller claims the overdue row and the §4.2 trail check decides: trail
exists → repaint only; no trail → re-run. `_on_failure`/`_park_unexpected`
stop inserting and instead re-due the existing row. One row per file, always —
the queue becomes the intake work journal.

**Tests.** Sender unit: RetryAfter → delivered after sleep, no exception;
coalescing drops superseded edits; per-message edit spacing (frozen clock).
Intake: forced RetryAfter at placeholder → file captured + queued + replied on
retry (F-C7 regression). Drift-lock: source-grep `apps/lab/` for direct
`_bot.send_ / _bot.edit_ / message.reply(` outside the sender module (allowed
list: DM paths, error topic).

### 4.2 A recorded file is never parked + the poller repaints (#11, #12C; fix-1)

**Live evidence.** F-C4 (15:19–15:22): a blood-group file fully recorded
(`analysis_slotted`, slot filled, 1/11) → the verdict EDIT caught RetryAfter →
the catch-all parked → the poller re-ran the operator → slot already filled →
«duplicate» → the reply was REWRITTEN to «🔁 Dublikat» + a phantom
`analysis_rejected`. DB truth, screen lie. Also C-1 (15:53): a clean brain
turn that deliberately did not slot (asked the operator a question) was parked
as `no_trail` and re-run — a second PAID vision pass.

**Invariant.** After a successful record (`_last_trail(snapshot, file_id) is
not None`) the file NEVER enters `lab_intake_queue`. Anything failing later
(reply edit, header sync, `final_check`) is a RENDER failure, not a processing
failure.

**Changes.**
- `intake_file` catch-all splits: before-record → park (as today);
  after-record → `logger.exception("lab_intake_render_failed")`, best-effort
  finish the render through the sender, return True. With §4.1 the RetryAfter
  case disappears from this path; the split guards bugs and non-flood errors.
- `_on_failure(enqueue=…)`: enqueue ONLY when `error_text` is non-empty (a
  real engine/infra failure: Claude down, timeout, credit pool). A clean turn
  with no trail does NOT enqueue — the reply becomes the last-resort fallback
  line (§4.5E, replacing the false «queued» promise) + WARNING
  `lab_intake_no_trail`.
- Poller (`intake_queue_poller.py::_poll_due`): before re-running, read the
  snapshot; if `_last_trail(row.file_id)` exists → NO operator run: repaint
  the reply from the trail (`file_reply(trail.verdict, …)`) + resync the
  header via the sender, `mark_done`, log
  `lab_intake_retry outcome=repainted`. Idempotent by construction.
- **`final_check` must survive render failures (self-review find):** if the
  LAST file records and the exception fires before the completeness check,
  «collected» would never trigger (no more files coming). Both the
  after-record branch AND the poller repaint branch therefore run
  `final_check` when `is_complete(snapshot) and not snapshot.collected`.

**Tests.** Unit: exception after record → no queue row, True; clean no-trail
turn → no queue row, fallback reply, WARNING. Poller unit: row with an
existing trail → repaint, no `_run_operator`, no new events (false-Dublikat
regression). E2E: the C-2 blur cascade replayed → exactly one vision run.

### 4.3 Error-middleware retry branch gets the same catches (#7; fix-1)

**Live evidence.** F-C3 (13:09:13): flood → the middleware slept 17 s → re-ran
the handler → the callback had expired → `answerCallbackQuery` threw «query is
too old» FROM THE RETRY — and the retry call (`error_handler.py:39-43`) sits
inside `except TelegramRetryAfter`, outside the BadRequest/Forbidden branches
→ red «Cause exception while process update» noise.

**Change.** Extract one helper (`_call_guarded(handler, event, data)`) carrying
the BadRequest («message is not modified», «query is too old») / Forbidden
handling; call it from BOTH the first attempt and the retry. The retry keeps
its own `TelegramRetryAfter` → `logger.error` + raise (unchanged).

**Known limits of the whole-handler retry (verified 2026-07-06, recorded — NOT
expanded here).** aiogram never auto-retries API calls on 429 (polling-loop
backoff only; we run webhooks) — this middleware is the ONLY retry layer. Two
inherent hazards of re-running the WHOLE handler: (a) a non-idempotent handler
that wrote to the DB before the throw duplicates its side effects on the
re-run (the false-«Dublikat» cascade was exactly this shape one layer down);
(b) while the middleware sleeps `retry_after`, `events_isolation` keeps the
user's FSM key locked (up to 60 s) — their other clicks queue. Both hazards
SHRINK sharply once §4.1 routes lab-group I/O through the sender (RetryAfter
stops reaching the middleware from the lab surface); the remaining consumers
are DM surfaces with mild limits. A call-level-retry rework of this middleware
is deliberately out of scope — this fix only stops the retry branch from
throwing spurious reds.

**Tests.** Unit: RetryAfter → BadRequest«query is too old» → swallowed, DEBUG;
RetryAfter → Forbidden → warning, swallowed; RetryAfter twice → still raises.

### 4.4 The guard passes bot + service messages (#6; fix-1)

**Live evidence.** F-C2 (13:08:18): topic creation emits a service
`forum_topic_created` message AUTHORED BY THE BOT; `TopicGroupGuard._on_message`
treated it as a stranger's text → delete attempt («message can't be deleted»,
`group_delete_skipped`) + a self-deleting «🔴 нет доступа» hint posted into the
fresh topic. Junk on EVERY topic creation.

**Change.** `TopicGroupGuard._on_message` silently IGNORES (returns None — no
delete attempt, no hint, no handler) when (a) `msg.from_user.is_bot`, or (b)
the message is a service update. NOT a pass-through to handlers: since Bot API
10.0 bots can «see certain messages sent by other bots in groups» — passing a
foreign bot's photo through would feed it straight into the paid intake.
Ignoring is correct for both kinds: service messages have nothing to handle,
and another bot's content is neither deletable by us (admin bots) nor ours to
process (INFO log only). Service detection: extract the `_svc` marker list
`ManagerAccessMiddleware` already keeps (`forum_topic_created/edited/closed/
reopened`, `pinned_message`, `new_chat_members`, `left_chat_member`,
`message_auto_delete_timer_changed`) into a shared `libs/telegram/` frozenset
so the two middlewares use ONE list.

**Tests.** Unit: bot-authored service message in the board topic → no delete,
no hint, no handler call; a foreign bot's photo in a girl topic → ignored
(intake NOT invoked); a human's junk text still deleted + hinted (regression).

### 4.5 Vision vocabulary + «handled ≡ trail» + fallback reply (#12; fix-1)

**Live evidence.** C-1 selfie (15:53): vision returned `doc_type="other"`; the
brain followed its then-rule (ask, don't record) → no trail → parked → the
poller re-ran (a second paid vision pass) and force-recorded `not_a_form`,
trampling the dialog. The brain obeyed its rule — the defects are code +
vocabulary.

**Changes.**
- **A. Vision names things.** `gemini_reader.py::_NEUTRAL_PROMPT` (`:75-79`):
  the doc_type set widens to `analysis_form | conclusion | ultrasound_video |
  passport | selfie | receipt | screenshot | document | other | unreadable`;
  the Claude fallback reader prompt gets the SAME list (drift-lock compares
  both). `unreadable` stays the control-flow sentinel
  (`document_reader.py:38`) — untouched. `doc_type` is open/model-supplied
  downstream — no enum to extend.
- **B. «Handled» = trail written.** The brain half — record FIRST
  (`record_analysis is_form=false` + a one-line `seen_description`), then act
  on intent (mistake? / message for the manager? / mixed drop) — is the
  reworked «not a result form» rule in `ai/surfaces/lab-operator/CLAUDE.md`:
  owner-approved wording, ALREADY APPLIED in the working tree during the
  acceptance, committed with this design (Execute smoke-tests it live).
- **C. Enqueue on real failure only** — delivered by §4.2.
- **D. Re-check only on human initiative** — no code needed: with B+C a
  handled file never re-enters the queue; «перепроверь» is a normal new turn.
- **E. Last-resort reply.** A clean turn + no trail → the per-file reply
  becomes `BoardTemplates.could_not_process()` (new, `_t` pair): «Bu faylni
  tushunolmadim. Tahlil bo'lsa — blankani aniqroq qilib qayta yuboring.
  Menejerga xabar bo'lsa — nima yetkazishni yozing.» / RU mirror.

**Tests.** Reader unit: prompt carries the widened set (drift-lock on the
literal, both readers); intake unit: clean-no-trail → fallback reply text;
brain drift-lock: `lab-operator/CLAUDE.md` contains «record it as seen» before
the intent fork (source-grep — the rule must not regress to ask-first).

### 4.6 `unreadable` outcome for `record_analysis` (#13; fix-1)

**Live evidence.** C-2 blur (15:59): a REAL but blurred HIV form; both eyes
returned `unreadable`; the brain recorded `is_form=false` (its only lever) →
the label said «⚠️ Не результат анализа» — a lie; the model's reason line
(«пришлите чётче») was right. `FileVerdict.UNREADABLE` + its template exist
but nothing sets them (verified — no writer).

**Changes.**
1. `mcp_tools.py::_RECORD_SCHEMA`: new OPTIONAL boolean `unreadable` («the
   file WAS a form/document but could not be read — resend clearer»);
   `_run_record` threads it into `SlottingInput.unreadable: bool = False`.
2. `slotting.py::apply_slotting`: `unreadable=True` → trail entry +
   `FileVerdict.UNREADABLE` (checked before the `is_form` gate; slots
   untouched; the file is closed — trail exists, no retry per §4.2).
3. Brain rule (`lab-operator/CLAUDE.md`, the existing «could not read»
   bullet): `read_file` → `doc_type=unreadable` ⇒ record with
   `unreadable=true` (NOT `is_form=false`); `seen_description` = the short
   reason («blurry / cropped / glare — resend»).

On screen: `⚠️ O'qib bo'lmadi` (code label) + the model's reason line —
`intake_render.file_reply` already composes label+reason; zero render change.

**Tests.** Slotting unit: `unreadable=True` → UNREADABLE, slots unchanged,
trail written; schema check: required list unchanged (old queued rows re-run
fine).

### 4.7 Freshness: single 14-day threshold (owner, this session; fix-1)

**Owner decision.** «Старше 2 недель не принимаем — 2 недели дают запас на
праздники.» Girls bring PRE-EXISTING results (done earlier elsewhere) to avoid
paying twice; anything older than 14 days must be redone. The 8–60-day
«accepted, flagged old» band dies; with it dies the §10.4 «✅ (eski)» open
question (there are no stale accepts to mark).

**Changes.**
- `slotting.py`: single `MAX_AGE_DAYS = 14` (replaces `FRESH_DAYS=7` +
  `STALE_DAYS=60`); `classify_freshness` → ≤14 `FRESH`, else `TOO_OLD`; the
  `stale` flag is never set (`Slot.stale` stays for snapshot-parse compat,
  always False); the `ACCEPTED_STALE` writer at `:168` is deleted.
- `models/enums.py`: `Freshness.STALE` deleted (in-process only, nothing
  persists it); `FileVerdict.ACCEPTED_STALE` KEPT as legacy-read (LAB dev
  snapshots/trails contain `accepted_stale`; prod has no lab data) with a
  `# legacy-read, no writer` comment; its template stays for old-trail
  rendering; `_ACCEPT_VERDICTS` (`lab_intake_service.py:63`) keeps it for the
  same reason.
- `templates.py:157`: `REJECTED_OLD` → «⛔ Старше 2 недель» / «⛔ 2 haftadan
  eski».
- **Undated forms — unchanged:** a form whose date the operator could not
  read (`form_date=None`) is still treated as fresh and accepted (today's
  behaviour; the 14-day rule gates only DATED forms).
- Docs sync (knowledge-sync gate): `docs/system/apps/lab/intake.md:154`,
  `logging-events.md:35`.

**Tests.** Slotting boundary parametrize: 14 → ACCEPTED, 15 → REJECTED_OLD;
drift-lock: source-grep — no writer emits `ACCEPTED_STALE`.

### 4.8 Passport date facts computed by code (#2; fix-1)

**Already done** (committed `2590cad3`): `ai/common/rules/passport-authenticity.md`
— the surface-neutral authenticity guide (print↔MRZ mismatch = suspect, stop),
attached ONLY to `MANAGER_ANALYSES` (`NormalizerProvider.common`); refusal-tone
likewise shipped.

**Remainder — the «date logic» check leaves the brain.** Live, the brain called
issue date `06.10.2025` «in the future» while it was in the past: models are
unreliable at temporal arithmetic. Equality comparison (print 1984 ≠ MRZ 1991)
stays brain-side; RELATIVE-date reasoning moves to code (dev-ai-brain Hard
rule 4: deterministic math in code, judgment in the brain; now: harden-skill
brain-template.md Hard rule 4).

**Changes.**
- `libs/core/passport_dates.py` (new): `passport_date_checks(fields:
  dict[str, str], *, today: date) -> PassportDateChecks | None` — frozen
  dataclass `{age: int | None, expired: bool | None, issue_in_future: bool |
  None, date_order_ok: bool | None}`. Sources, in order: an MRZ line found
  among the fields (dob/expiry parsed from it — `libs/core/mrz.py` already
  knows the shapes), else label-matched printed fields (RU/UZ/EN keys for
  birth/issue/expiry; `dd.mm.yyyy` + ISO formats). An unparseable member →
  None; nothing parseable → None (block omitted). Reuses `age_from_dob` +
  `business_today` from libs — no inline clocks (timezone rule 4).
- `libs/llm/mcp/tools/read_file.py::_run`: when `facts.doc_type ==
  "passport"`, append `"date_checks": {…}` to the returned JSON (omitted when
  None).
- Brain rules (`8-producer.md` identity ladder + one line in
  `passport-authenticity.md` date-logic signal): «Date checks are computed FOR
  you and arrive in the read_file result (`date_checks`: expired,
  issue-in-future, age, date order). State them from there — NEVER compute or
  compare dates yourself. If `date_checks` is absent, say the dates were
  unreadable.»

**Tests.** Unit parametrize: expired / issue-in-future / age boundary /
dd.mm.yyyy vs MRZ source / garbage → None (fixtures from harvest passports).
Existing drift-lock stays: authenticity rule in `NormalizerProvider.common`,
NOT in treatment.

### 4.9 Think-hard line on heavy producer turns (#4; fix-1)

Adaptive-thinking steering per the official Anthropic doc (per-message «think
carefully» suffix; verified during the acceptance session against
platform.claude.com adaptive-thinking §Tuning). Two layers, owner-approved:
layer 1 — all normal turns untouched (latency + the shared $200/mo pool;
thinking tokens are billed output); layer 2 — CODE deterministically appends
ONE constant line on heavy turns.

**Change.** `producer_dialog.py::on_dialog_input`: heavy turn ≡ THIS message
carries a file (`msg.photo or msg.document` — deliberately NOT the persisted
`last_file_id` (`:220`), which stays set for the rest of the dialog and would
sticky-escalate every later turn). After the prompt is built (both the
first-turn and the `INPUT:` branch): `prompt += "\n" + THINK_HARD_LINE`
(module constant: reading + authenticity + the identity ladder happen in this
one turn). Standing pattern for future conveyors: each new surface names its
heavy turns at its own Design (doctor verdicts, purchase-control anti-fraud
are the known candidates) and reuses this lever; do NOT suppress thinking on
easy turns (the doc: hurts quality, saves pennies).

**Tests.** Unit: the prompt ends with the line ⇔ the turn carried a file.

### 4.10 [📂 Mavzu] green/blue button (#5; fix-2)

**Live evidence.** Every [📂] click posts a transient «топик готов» message
with a URL button (self-deleting, `handlers.py:150-159`); 4 rapid clicks →
`TelegramRetryAfter 17` (13:08:56), operator left with no feedback. The topic
itself was created on the first click.

**Target (owner-approved at the acceptance).**
- **🟢 topic is live** → the card button IS a URL button (`style="success"`;
  colors on URL buttons proven live 2026-07-06 —
  `others/acceptance/probe_button_colors.py`, msg 2786: `style` is orthogonal
  to the action fields, Bot API 9.4+) with `board_service.jump_link()`
  (`t.me/c/<internal>/<thread>`). The click opens the topic with ZERO bot
  involvement — no messages, no callbacks, no flood.
- **🔵 no topic** (never created / swept / deleted on no-show/cancel) →
  callback button (`style="primary"`): the handler calls `board.open_topic`
  (create or the existing `prior` 1:1 rebuild), repaints the card keyboard
  (button becomes 🟢 URL) and toasts «Mavzu ochildi» / «Топик открыт». First
  press creates, second press jumps.
- The transient «топик готов» post + its `schedule_delete` are REMOVED
  (`BoardTemplates.topic_ready()` / `open_topic()` retire) — the flood source
  disappears.
- **The sweep repaints the card.** `_run_lab_topic_sweep_once::on_deleted`
  (today only `repo.mark_topic_swept`, `scheduled_jobs.py:118`) additionally
  repaints the card keyboard 🟢→🔵 via the sender — a green link must never
  point at a swept topic. The no-show/cancel paths already repaint.
- **Flood toast:** the 🔵 handler catches `TelegramRetryAfter` from
  `open_topic`'s group posts → toast «Juda tez-tez — N soniyadan keyin qayta
  urinib ko'ring» / «Слишком часто — попробуйте через N секунд», N =
  `e.retry_after`. Templates in `libs/templates/topic_group.py` (reusable by
  any group surface; lab renders force_uz). Machine-gun clicks stay silenced
  by the existing global `ThrottleMiddleware` — nothing added.
- **Accepted gap (owner):** a topic hand-deleted by a Telegram admin is
  invisible to the bot → the 🟢 link 404s until the next sweep pass (≤24 h).
  The lab does not hand-delete topics; no bot is in the loop on a URL click.
- **Toast timing edge (accepted):** `CallbackAnswerMiddleware(pre=True)`
  acknowledges the click instantly; the dynamic toast (pre=False path) must
  land within the callback answer window (~10–15 s, unpublished — community
  measurements) — if the sender queue is saturated and `open_topic` takes
  longer, the toast dies with «query is too old and response timeout
  expired» (logged quietly, §4.3 pattern); the card repaint still happens.
- **Deep-link scope (verified):** `t.me/c/<internal>/<thread>` links resolve
  ONLY for members of the private supergroup — exactly our audience (lab
  operators + owner are members). Non-members would see «channel is
  private»; no such clickers exist on the board.
- **Old-client note:** `style` colors ship with Bot API 9.4 (Feb 2026);
  clients predating it render default buttons — the button still works, only
  the color is lost. No minimum-client requirement documented; accepted.
- **Bot rights note:** the 24 h sweep's `deleteForumTopic` requires
  `can_delete_messages` (NOT covered by `can_manage_topics`); the bot's
  admin set is Manage Topics + Delete Messages + Pin Messages + Invite
  (already granted on the live group — recorded so lab-access-mcp's
  bootstrap checklist carries it).

**Mechanics.** `render.keyboard()` (`:117`): the ARRIVED/NO_SHOW branches need
the live thread — extend the call with `thread_id`/`group_id` (callers hold
`send` + cfg; `has_topic` today is computed only for NO_SHOW). URL support:
extend `styled_button` with `url=` (XOR `callback_data`) or construct
`InlineKeyboardButton(url=…, style=…)` directly at the call site — Plan picks
(mock-server validators already accept URL buttons).

**Tests.** Render unit: ARRIVED + thread → green URL button; no thread → blue
callback; handler unit: 🔵 click → open_topic + repaint + toast; RetryAfter →
flood toast carrying N; sweep unit: `on_deleted` repaints 🟢→🔵.

### 4.11 Per-file reply ladder + ONE dynamic checklist card (#10, #10.2a; fix-2)

**Live evidence.** C2-№1 (14:29): the placeholder is a SEPARATE message (not a
reply on the file), the topic header is one unpinned line appearing only with
the first file, the board checklist is all-⬜ («no marks in LAB1»), [📋] is
always blue. C2-№2 (15:20): the 1.5 s `HeaderAnimator` ate the group flood
budget → the verdict edit caught RetryAfter 28 s → the F-C4 cascade. Owner set
the target UX below.

**A. Reply ladder — each file gets its OWN reply (on the file), icons only,
edited in place, ending as the verdict:**

| Stage | Reply | Real state behind it |
|---|---|---|
| 1 | `📥` | file accepted, downloading + capturing |
| 2 | `⏳` | waiting for a pool slot (`LabPool` semaphore busy — a 6-file volley shows 4 honest ⏳) |
| 3 | `👀` | vision reading (`read_file` invoked) |
| 4 | `🧾` | recognized — cross-checking (name/list/date/duplicate) |
| final | verdict line + `seen_description` | full text, as today |

- The reply is sent with `reply_to_message_id` = the file message id —
  `on_premature_file` passes `message.message_id` into `intake_file` (new
  `source_message_id` param; the queue row keeps anchoring on
  `reply_message_id` for retries, unchanged). Reply mechanics (verified):
  `allow_sending_without_reply=True` + the reply targets a message in the
  SAME topic it is sent to (Telegram forces the flag to False across
  chats/topics) — so a deleted file message degrades to an unanchored status
  message instead of «message to be replied not found».
- Stage 2 appears only when the semaphore is actually contended (non-blocking
  acquire probe). Stages 3/4 hook via a new OPTIONAL
  `ToolContext.on_stage: Callable[[str], None] | None` invoked by the
  `read_file` tool and `record_analysis` (code-side; brains see nothing).
- Every edit rides the sender with coalescing — a fast file may visibly skip
  stages (📥→verdict); under load 1–2 edits per file. Each file's ladder is
  independent (one 🟢 while a neighbour is 👀).
- Errors/refusals — the same per-file reply, never a general message. The old
  shared «⏳ Загружаю / 🔎 Проверяю» placeholder texts retire into the ladder
  (video keeps its two stages inside the same reply).

**B. ONE checklist card — ONE MESSAGE SHAPE in both places (owner, this
session): the passport PHOTO + the checklist as its caption + buttons,
IDENTICAL on the board and PINNED in the girl's personal topic. One renderer,
one message kind, reused — «код в одном месте».**

```
[passport photo]
🤰 · 🟡 Yig'yapman 3/11        ← status line (STATIC — no dots, ever)
✅ OAK (umumiy qon tahlili)
✅ Qon guruhi + Rh
⬜ AMH
⬜ Kichik tos UZI
…
[📋 Ro'yxat]   [📂 Mavzu — board card only]
```

- In the personal topic the separate header message DISAPPEARS: the pinned
  passport anchor IS the card (its caption carries the checklist; today's
  `_ensure_header` text message + `set_header_message_id` mechanics retire —
  the snapshot field re-points to the pinned card).
- `panels.py::panel_block` gains marks: ✅ filled / ⬜ waiting, from
  `snapshot.slots` (today it renders plain ⬜ from the program only).
- `intake_render.header_caption` becomes the shared caption builder for BOTH
  places; the ONLY differences: the board keyboard adds [📂 Mavzu], and the
  toggle default — board = collapsed (many girls), topic = expanded (the
  operator works this girl and sees what's missing).
- **[📋 Ro'yxat] is a toggle in BOTH places**; it turns GREEN
  (`style="success"`) when `🟢 Yig'ildi m/m`. The topic card gets its own
  callback scope (Plan picks the `LabCardCb` shape within the 64-byte
  budget).
- A rejected file (⛔/⚠️/🔁) does NOT touch the card — the reason lives only
  on the file reply.
- **The card is posted AND PINNED at topic creation** (`open_topic` create +
  rebuild branches — the passport post there simply becomes the full card).
  A rebuild restores it in the CURRENT state (counter + ✅ marks from the
  snapshot) and re-pins — nothing is lost. Pin facts (verified): photo
  messages pin fine; pins STACK (no auto-unpin — one pin per topic here, so
  no accumulation); the pin drops a one-time «pinned message» service line
  into the topic (`disable_notification=True` silences only the push) — the
  §4.4 guard skips it, and one line per topic lifetime is accepted.
- **NO dots animation anywhere in the group** (owner #10.2a, after the live
  flood): `HeaderAnimator` + `_ANIM_INTERVAL` + the lab's `with_dots` usage
  are DELETED (`intake_render.py:68-119`; start/stop sites
  `lab_intake_service.py:336/:345/:393`); both card spots edit ONLY on events
  (counter, status, a ✅ lighting up). The manager-DM dialog animation is
  untouched (private-chat limits are mild). «Work is happening» is carried
  entirely by the reply ladder.
- Highlighting the specific in-flight list item is impossible before reading
  (the bot does not yet know which analysis the file holds) — by design the
  ladder carries all the in-flight signal.

**C. Caption-1024 check — MEASURED, fits (spike 2026-07-06).** Both card spots
are now photo captions — the official limit is «0-1024 characters after
entities parsing», counted in UTF-16 code units (BMP chars = 1, emoji = 2;
HTML tags do not count, the rendered text does). Live measurement over the
real `PANEL_ITEMS` (uv run, UTF-16 counting): worst case — SURROGATE_DONOR, 36
items all ✅, status line, board base line, realistic note_uz — = **831/1024**
(surrogate 753, donor 360); ~190 units of headroom. Residual risk is the
unbounded `note_uz` and future panel growth → guard unit test renders the
worst case and asserts ≤ 1024−50; if a long note ever pushes a card over, the
renderer degrades THAT card to «✅ yig'ildi N» + the missing-⬜ lines only
(deterministic, never a silent edit failure).

**Tests.** Ladder unit (stage sequence; coalescing collapses under load);
`panel_block` marks from snapshot; caption worst-case length; pin on create +
re-pin on rebuild; toggle in the topic; green [📋] on collected; E2E: two
files in parallel live independent ladders; regression: no `HeaderAnimator`
references remain in the lab (source-grep).

### 4.11а Download-failure closure — journal first-of-all + idempotent capture (fix-2; owner 2026-07-07)

**Live evidence.** fix-1 Execute surfaced the residual corner (fix-1 hand-off
«Owner — proposals», [MED · behaviour]): a failure DURING download at attempt 0
(empty `file_path` from a misconfigured local Bot API server; a network blip in
`bot.download`) happens BEFORE capture+journal in the fix-1 order →
`queue_id` is None → no journal row, no reply. The operator sees PERMANENT
silence; only the error topic is paged. **Owner decision 2026-07-07: close it
so a download failure becomes a NORMAL parked-and-retried case, not an edge.**

**Change D2 — journal FIRST OF ALL.** The queue-journal INSERT moves to the
VERY TOP of `intake_file` (attempt 0), BEFORE download: it needs only
`send_id/file_id/file_kind/thread_id` — all known at entry — with
`reply_message_id=NULL`, `category="transient"`, `next_attempt_at = now +
JOURNAL_GRACE_S`. Nothing before it can fail except Postgres itself (with
which the whole bot is down anyway). Any later failure — now INCLUDING
download — leaves a claimable row; `mark_done` on success as today.

**Change B2 — idempotent capture replaces «attempt-0 only».** The fix-1 guard
`if attempt == 0: capture` becomes «capture UNLESS already captured»: probe
the files row by telegram file_id (`by_telegram_file_id`) — a row with
non-NULL `gs_uri` exists → skip capture; else capture. This is what makes D2
sound: a poller re-run whose attempt-0 died BEFORE capture now captures on
the re-run (invariant (a) «archive before any operator run» keeps holding),
while a re-run after a successful capture cannot duplicate — the PROBE
decides, not the attempt counter, so the `by_telegram_file_id ORDER BY id
DESC` shadowing hazard from the fix-1 comment is void (no second row is ever
inserted). The 1d orphan-GCS reconciliation note stays for rows left with
`gs_uri=NULL` by a failed attempt-0 put.

**Ladder stage 1 timing (sharpens §4.11 A).** `📥` posts IMMEDIATELY on
entry — right after the journal INSERT and BEFORE download (through the
sender; `set_queue_reply` fills the anchor as soon as the message id
returns). The fix-1 «2–3 s first-feedback silence» (capture-first trade-off,
pre-mortem item 2) disappears; safety holds because the sender absorbs 429s
(they no longer reach the intake catch-all) and D2 covers crashes.

**Download-failure surface (the closure itself).** A `get_file`/`download`
failure edits the ladder reply to «⚠️ Yuklab ololmadim, yana urinib
ko'raman» (transient park; the journal row redues exactly as an engine
failure does today). When the poller exhausts `MAX_ATTEMPTS`, it dead-letters
(unchanged ERROR → error topic) AND edits the reply to «⚠️ Yuklab bo'lmadi —
shu faylni qayta yuboring» — the dead path is never silent toward the lab.

**Instant mini-retry.** `get_file` + `download` get a `stamina` retry
(narrow: `TelegramNetworkError`, 2–3 attempts within seconds —
error-handling.md §4 «External APIs») — an ordinary network blip resolves
inline, without burning a 5-minute journal cycle; the journal stays the
safety net for real outages.

**No-dots rule extends to the Q&A placeholder (completes #10.2a).** The
lab-topic dialog placeholder (`run_once` «⏳ Ishga tushyapman» + `_animate`'s
1.5 s tick edits) spends the SAME 20/min group budget the HeaderAnimator did:
in GROUP topics the placeholder is STATIC — posted once, no tick edits,
replaced by the answer. The manager-DM animation is untouched (private-chat
limits are mild).

**Tests (plan-ready).** (1) e2e: download fails at attempt 0 → journal row
exists, reply shows «yana urinib ko'raman», poller re-run
downloads+captures+slots, row done, reply = verdict; (2) capture-probe
idempotence: an already-captured file re-run → NO second files row / GCS put;
(3) dead-letter edits the reply to «qayta yuboring» (and still ERRORs);
(4) mini-retry: two network blips then success → no journal redue at all;
(5) drift-lock: no tick-animated placeholder addressed at a group chat id —
group placeholders render once; (6) the F-C7 + false-Dublikat regression pins
stay green unchanged.

### 4.11б Grace-window double-run closure — `processing` state + same-file idempotency (fix-2; owner 2026-07-07)

**Live evidence (fix-1 Post-work correctness review, F1 — CONFIRMED reachable).**
The fix-1 journal-first order INSERTs the attempt-0 row `status='queued'`,
`next_attempt_at = now + JOURNAL_GRACE_S (300 s)`, then runs the operator with
NO lock on the row. Under flood — GroupSender pacing (18/min) + `LabOperatorPool`
(sem=2) — a later file's attempt-0 legitimately runs PAST 300 s while still in
progress. The minute poller then claims the still-`queued` row, `repaint_from_trail`
returns False (no trail yet) and launches a SECOND concurrent operator read of the
SAME file. Slotting (`slotting.py` — same-or-older on a filled slot → skip →
`filled_any` False) answers the second run `FileVerdict.DUPLICATE` → a false
«🔁 Дубликат» + a duplicate paid read — the exact bug fix-1 targeted, reintroduced
through the timing gap. **Owner decision 2026-07-07: close from BOTH sides in
fix-2 (this section rides the §4.11а `intake_file` restructure).**

**Change J1 — the attempt-0 row is born `processing`, not `queued`.** §4.11а's
journal-first-of-all INSERT (Change D2) uses a new status value `processing`
(text column, no CHECK constraint — no schema change to the column) with
`next_attempt_at = now + PROCESSING_DEADLINE_S` (new constant, **900 s**;
`JOURNAL_GRACE_S=300` dies with it — its whole job is replaced by the state).
The poller's claim takes `status IN ('queued','processing') AND next_attempt_at
<= now` — so an in-flight attempt-0 is INVISIBLE to the poller for 15 minutes
(never a concurrent second run), while a crashed attempt-0 (process died: row
stuck at `processing`) is RESCUED after the deadline — the journal safety-net
invariant of §4.11а holds. Terminal transitions: success → `mark_done` ('done')
as today; engine failure → `redue` gains `status='queued'` in its SET (the
re-armed row is a normal queued retry; today redue never changes status — with
J1 it MUST, or a failed attempt-0 row would wait the full 15 min instead of
`retry_seconds(category)`). A poller claim of a `processing` row is a crash
rescue — log it as its own event (`lab_intake_rescued`, INFO, `queue_id` +
overdue seconds) so floods vs crashes are distinguishable in analytics.

**Migration `lab/006`** (append-only, two statements): re-create the partial
claim index as `WHERE status IN ('queued','processing')` (the fix-1 index
`lab_intake_queue_due WHERE status='queued'` no longer covers the claim — DROP
+ CREATE under the new predicate, same `(next_attempt_at)` key); no column
changes. Bump the migration-count drift-lock (`test_migrate_fresh_db.py`,
32 → 33 — the fix-1 hand-off's standing note).

**Change J2 — same-file re-record is idempotent (kills the false «Дубликат»
category-wide).** In `apply_slotting`'s slot loop, BEFORE the `_is_newer`
duplicate check: `slot.filled and slot.file_id == inp.file_id` → count the slot
as filled (`filled_any = True`) and `continue` — state unchanged, NO rewrite.
A re-run of a file that already filled its slots then ends `ACCEPTED` (a second
ACCEPTED trail entry appends — harmless, repaint reads the LAST trail), never
`DUPLICATE`. «Дубликат» now means what it says: a DIFFERENT file carrying
same-or-older data. J2 is the belt to J1's suspenders: even a double-run that
slips through some future path renders ✅ twice, never a false ❌.

**Tests (plan-ready).** (1) THE RACE PIN: attempt-0 in flight (operator stub
blocks on an Event) + `claim_due(now + 300 s)` → returns NOTHING (row is
`processing`); release the stub → row goes `done`; (2) crash rescue:
`processing` row overdue past `PROCESSING_DEADLINE_S` → claimed, re-run,
`lab_intake_rescued` logged; (3) redue flips `processing → queued` and the row
is claimable at `retry_seconds(category)`, not 900 s; (4) J2 idempotency:
re-record the SAME `file_id` on a filled slot → `ACCEPTED`, snapshot unchanged,
no `DUPLICATE`; a DIFFERENT file, same-or-older date → still `DUPLICATE`
(the real-duplicate behaviour is pinned unchanged); (5) migration drift-lock
count 33; (6) fix-1's F-C7/F-C4 pins stay green unchanged.

### 4.12 Girl-topic title + icons + 👶 everywhere (#8 reduced; fix-2)

- **Title format** (today `[✅/❌ ]🤰 <date>` — `render.py:30-43`):
  **`{⏳|✅|❌} Фамилия И.О. (Manager)`**, e.g.
  `⏳ Rahmonova O.A. (Aynura)` → `✅ Rahmonova O.A. (Aynura)`.
  - The status glyph uses the SAME dictionary as the card (⏳ Kutyapmiz / ✅
    Keldi / ❌ Kelmadi) — topic list and card always agree.
  - Surname + initials from `lab_sends.snapshot.passport_name` (code-side
    shortening helper); the manager pseudonym from `managers` (Plan wires the
    read into `topic_title`'s callers).
  - **NO counter in the title (owner, this session — REVERSED the earlier
    yes):** every `editForumTopic` drops a visible «topic renamed» service
    message INTO the topic (Bot API, verified) — a per-accept counter would
    litter the girl-topic feed with up to 36 service lines and burn the
    group flood budget. The title therefore changes ONLY on arrival-status
    change (⏳→✅/❌, 2–3 renames per topic lifetime, via the sender); the
    n/m progress lives on the pinned card and the board card. The date
    leaves the title (it stays on the card).
  - **Rename hygiene (verified against Bot API 10.1):** the title is always
    COMPUTED from our own state — Bot API cannot read a topic's current name
    back (no getForumTopic; updates carry only the thread id), so never
    assume Telegram knows better; clamp the computed name at 128 chars
    (createForumTopic limit is 1–128); rename-only calls OMIT
    `icon_custom_emoji_id` (aiogram None = omitted = icon kept; an empty
    string would STRIP the icon); catch `TelegramBadRequest` matching
    `NOT_MODIFIED` quietly (a no-op rename raises `TOPIC_NOT_MODIFIED` at
    the server).
  - Rebuild after sweep / no-show reassembles title + icon + pinned card from
    the current send state (owner-confirmed).
- **Topic icon by program, set at creation, never changed by status** (owner):
  🤰 surrogate / surrogate+donor, 👶 donor. 🥚 is NOT in Telegram's fixed
  `getForumTopicIconStickers` set (112 stickers, live-probed 2026-07-06);
  owner: «донор даёт ребёнка». `TopicService.ensure_personal_topic`
  (`topic_service.py:99`) gains an optional `icon_custom_emoji_id`. The 🧪/❓
  icon ids (`5411138633765757782` / `5377316857231450742`) belong to
  `lab-access-mcp`'s bootstrap — recorded there (§4.14).
- **👶 replaces 🥚 EVERYWHERE** (owner; in plain text 🥚 works — this is the
  one-visual-language decision): potential `list_view.py:63-64` (`🤰🥚→🤰👶`,
  `🥚→👶`), `report/templates/summary.py:61-62`, `report/templates/detail.py:30/:32`,
  `report/enums.py` comments, and lab `render.py::program_emoji` becomes
  per-program (🤰 / 🤰👶 / 👶 — retiring the LAB1 one-glyph placeholder).
  Future doctor surfaces inherit the rule (Конвейер-2 design input).

**Tests.** `topic_title` unit (three statuses × counter × shortening);
`program_emoji` per program; UZ-branch template tests; a 🥚 source-grep
drift-lock over render/template paths (expected zero sites).

### 4.13 Drop `lab_partners.panel` (#3; fix-2)

Dead column (live-verified 2026-07-06): written only as the default `''` (no
UPDATE/setter), read into `LabConfig.panel` and never consumed; the real
checklist comes from `panel_items(program)` materialized into
`lab_sends.snapshot` at send time. YAGNI: if per-lab panels become real
(Конвейер-2+), reintroduce consciously.

- Migration `db/migrations/call_bot/NNN_drop_lab_partners_panel.sql`:
  `ALTER TABLE call_bot.lab_partners DROP COLUMN IF EXISTS panel;`
  (safe: deployed prod code predates `lab_partners` entirely — the big-bang
  is not shipped; dev code stops reading in the same change).
- `apps/lab/config.py`: drop `LabConfig.panel` + the `registry_from_partners`
  mapping line. `apps/lab/repositories/lab_partners_repo.py`: drop from
  `LabPartner` + the SELECT.
- Test fixtures: ~14 files construct `panel=…` (grep-verified: test_config,
  test_board_service, test_lab_dialog_e2e, test_deliver, test_cancel_send,
  test_handlers (board), test_lab_wiring_smoke, test_topic_sweep_source,
  test_send_service, test_lab_partners_repo, test_lab_dialog, …) — the Plan's
  path-grep task enumerates the exact list (relocation-completeness rule).

### 4.14 Carved out → `lab-access-mcp` (own phase, own Design session)

Owner (this session): the access-management MCP deserves its own conversation
— «I want an MCP that makes adding/removing people and their rights quick».
Moved there wholesale:
- **#9 userbot access automation** — Hydrogram service-number userbot vs the
  bot-only invite-link path (`createChatInviteLink` +
  `approveChatJoinRequest`); Bot API forbids ANY bot adding members directly.
  Rights matrix (operator = plain member of her own group; trainees =
  viewers; owner = bypass; bot = admin). Secrets: new `API_ID/API_HASH` under
  a service number, session as a volume-level secret. Compose/deploy.
- **The MCP tool set** — `add_manager / deactivate_manager / add_lab_operator
  / remove_lab_operator / sync_group_members / bootstrap_lab` (final list at
  that Design, WITH the owner; the same mechanics fire automatically on table
  inserts).
- **Foreign-member policy** (report-first vs kick-now) — the former §9.5 open
  question moves there.
- **#8.1 lab-group bootstrap** — create 🧪 «Анализы» + ❓ «Общие вопросы» with
  icons, `hideGeneralForumTopic`, post + PIN the board header message —
  revives the dead `BoardTemplates.board_header` (`templates.py:84`) +
  `TopicService.bootstrap_board` (`topic_service.py:88`), closing F-A2 —
  persist both topic ids in `lab_partners`. Manual residue = exactly two
  clicks: create the group + grant the bot admin, and pin the two topics (Bot
  API has no pin-TOPIC method — live-verified).

Nothing in fix-1/fix-2 depends on this phase (girl topics are created by the
existing flows). Backlog gets a `lab-access-mcp` concept row.

### 4.15 Hardening batch — fix-1 Post-work review findings (fix-2; owner 2026-07-07)

Four independent small fixes from the fix-1 Post-work multi-agent review
(2026-07-07), owner-approved to ride fix-2 as ONE task group — three of the
four live in files fix-2 already rewrites.

**H1 — `final_check` failure surfaces + retries (silent-failure review #1;
pre-existing).** Today a `final_check` operator error is `logger.warning
("lab_final_check_error")` + return: it never reaches the error topic
(`TelegramErrorHandler` is ERROR+), and — since `final_check` fires only when
the panel is complete — NO further file re-triggers it: the send stays
PERMANENTLY un-collected (header never green, sink never called), invisibly.
Fix: on `error_text` route through the standard failure path — `logger.error`
via the classify/log choke point (→ error topic) AND do NOT `mark_done` the
current file's journal row; instead `redue(queued, retry_seconds(category))`.
The poller's re-run finds the trail → `repaint_from_trail` → its own
completeness branch re-attempts `final_check`. Bounded by `MAX_ATTEMPTS`
dead-letter as any failure. Test: final_check returns error_text → row re-dued
(not done), `logger.error` emitted; poller re-run with a healthy operator →
collected, header green, row done.

**H2 — `_report_collected` narrow except + real replay (silent-failure review
#2; pre-existing `7c7256bf`).** Today: bare `except Exception` wraps BOTH the
sink call and the deviations dict-build (a snapshot-shape bug masquerades as
`lab_sink_write_failed`), and the docstring's «replayable from lab_events» is
FALSE — `_report_collected` runs only on the FIRST collected write
(`already_collected` skips it), so one transient sink failure permanently
loses the girl-card 🟢 flip. Fix: (a) narrow the except to infra
(`asyncpg.PostgresError, asyncpg.InterfaceError, ConnectionError,
TimeoutError`) — bugs propagate; (b) make the flip replayable: a
`collected_reported` flag on the snapshot (folded from a new event/payload
key, written ONLY after a successful sink write); `mark_collected` calls
`_report_collected` whenever `collected and not collected_reported` — so the
next intake/final_check/repaint on that send retries the sink until it lands.
Test: sink raises once → flag stays false → next mark_collected call
re-reports → flag true; a `KeyError` in the deviations build propagates (not
swallowed as `lab_sink_write_failed`).

**H3 — GroupSender per-message dedup dicts get a size cap (correctness review
F3; fix-1 code).** `_last_content` / `_last_edit_at` (keyed
`(chat_id, message_id)`) grow one entry per message ever edited, forever.
Fix: cap each at `DEDUP_CACHE_MAX = 512` entries — on overflow evict the
OLDEST insertion (plain dict preserves insertion order; `next(iter(d))` pop).
Consequence of eviction is benign by design: one redundant no-op edit slot or
one missed 1.1 s spacing on a message untouched for 512 edits — never a
correctness loss. Test: 513th distinct edit key evicts the first; dedup still
suppresses within the window.

**H4 — queue closed sets typed (type-design review #1).** `QueueCategory =
Literal["transient", "credit_limit"]` and `FileKind = Literal["photo",
"document", "video"]` (in `lab_repo.py`, exported): `enqueue`/`redue` params +
`QueueRow` fields + the service-side locals move onto them; the intake
handlers narrow their inbound `str` ONCE at the boundary (the aiogram
content-type dispatch already guarantees the three values — assert-narrow
there, no runtime cost). mypy then proves the write side matches the read
side. Test: none beyond mypy strict (the drift IS the type check).

**Sequencing note (plan).** H1+H2 touch `lab_intake_service.py` — land them
WITH/AFTER the §4.11а/§4.11б restructure tasks, not before (avoid double
rework). H3+H4 are standalone — any slot.

## 5. Grill results (pre-mortem / red-team)

1. **The sender becomes a serial bottleneck** — one 30 s RetryAfter stalls
   everything behind it. Mitigated: per-CHAT queues (labs independent),
   edit-coalescing (most load is superseded edits), depth WARNING >20, and
   the ladder tolerates skipped stages by design. Accepted residue: under a
   true flood the UI lags — but never lies and never loses data.
2. **Capture-first delays first feedback** by download+GCS (~1–3 s on big
   PDFs). Accepted: the 📥 reply is queued immediately after capture; the
   operator sees a reply within seconds either way.
3. **Caption 1024 overflow** on the expanded checklist (36-line
   SURROGATE_DONOR panel; both card spots are photo captions after the
   unification) — MEASURED live 2026-07-06: worst case 831/1024, fits with
   ~190 headroom; residual risk (unbounded note_uz, panel growth) guarded by
   a worst-case render test + a deterministic missing-only degrade (§4.11C).
4. **`ACCEPTED_STALE` removal breaking old snapshots** — avoided: the enum
   member stays legacy-read, only the writer dies, a drift-lock asserts no
   writer; LAB dev data still parses; prod has no lab rows (§4.7).
5. **Widened doc_type vocabulary degrades form classification** (a conclusion
   PDF drifting to `document`). Mitigated: `analysis_form`/`conclusion` stay
   first in the in-prompt list; both readers get the identical list
   (drift-lock); RERUN C-1/C-2 re-run live at Execute validates.
6. **Stage hooks leaking complexity into brains** — avoided: `on_stage` is an
   optional code-side callback on `ToolContext`; prompts and schemas are
   untouched.
7. **Topic renames spam the topic feed** — every `editForumTopic` posts a
   visible «renamed» service message inside the topic (cannot be disabled).
   Resolved by the owner: NO counter in the title; renames only on
   arrival-status change (2–3 per lifetime). The guard (§4.4) also skips
   these service messages, so the bot never fights them.
8. **Date-facts extraction misfires on exotic printed labels** → members turn
   None and the brain is instructed to say «dates unreadable», never to
   compute; the unit corpus uses real harvest passports (§4.8).
9. **Park-with-NULL-reply rows** — the poller must post the missing
   placeholder on re-run; the NULL path is unit-covered; queue-column
   nullability checked in the migration (§4.1C).
10. **Inversion — what would guarantee failure:** keeping ANY direct
    `bot.send/edit` call into the lab group. The Plan carries a drift-lock:
    source-grep `apps/lab/` for direct group I/O outside the sender module.
11. **Restart mid-intake silently strands a captured file** (self-review
    find) — closed by §4.1 Change D: the queue row exists BEFORE the operator
    run, so the poller always finds the file after a crash; the §4.2 trail
    check keeps the recovery idempotent.
12. **Prerequisite feasibility** — fix-1/fix-2 need NO owner-side or external
    setup; every Telegram capability used was live-probed 2026-07-06 (URL
    button styles, the 112-icon set, no pin-topic API, flood ceilings lived).
    The risky external bet (userbot) moved to `lab-access-mcp`, to be spiked
    there before commitment.

## 6. Self-review

Passed 2026-07-06 (author, main context): duplication — the checklist renderer
is unified board↔topic (one code path); contradictions — §4.7 supersedes the
old §10.4 open question and the 60-day rule (decision-reversal sweep done: all
`STALE_DAYS` / «Старше 2 месяцев» / spec sites enumerated in §4.7); scope —
split into fix-1 / fix-2 / lab-access-mcp per the owner's two-phase cap; every
finding carries live evidence, verified `file:line`, and named tests; new
components follow the conventions (frozen dataclasses, `_t` templates,
provider-per-file, structured `*_started`/`*_completed`; the key new event
names are named per item, the full registry lands with the Plan's
`logging-events.md` sync). External facts verified 2026-07-06 against Bot API
10.1 / aiogram 3.29.1 via context7 + official docs + live probes (forum
topics, buttons, limits — see §4 citations; 3 research agents, ~60 confirmed
facts).

## 7. Out of scope

- Z-gaps findings (F-Z1a identity-suppression, F-Z1b phone search, F-Z8a,
  Z9.6 glossary, …) — owner decides over
  `others/acceptance/conveyor-1/solution-packet.md`; a later batch.
- F-S1 guard-toast language (not in the accepted finding set).
- The WAITING_* stranded callback — pre-big-bang-deploy list in the backlog.
- Userbot / access MCP / lab bootstrap — the `lab-access-mcp` phase (§4.14).
- The manager-DM dialog animation, potential-pipeline flows, the treatment
  surface — untouched.
