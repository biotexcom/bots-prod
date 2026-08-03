# lab-one — design

ONE merged phase (owner 2026-08-03: «я считаю их надо объединить в одну»), three parts:
PART A (ex lab-topic-dialog) · PART B (ex lab-intake-speed) · PART C (ex identity-findings,
seed `docs/development/plans/2026-08-01-identity-findings-seed.md`). Every owner ruling of
2026-08-01 is preserved from the backlog seed row; this doc turns them into buildable detail.
Foundation: `docs/development/plans/2026-07-02-conduit-0-foundation-design.md`. Owner
reviewed the numbered §3 overview + the three forks in chat 2026-08-03 and said «пиши дизайн».

## 1. Problem

**Context.** The lab surface today has three structural defects proven live on 2026-08-01:
(1) a girl-round's Telegram topic dies INSTANTLY on cancel/reschedule/no-show and blindly at
12h idle — a live exchange can be cut mid-answer, while a closed round's dead channel can
also be resurrected by the F-Z4a rebuild branch; (2) intake pays a full Claude turn per file
(plus a `final_check` turn), is slow (~26 s class per file before vision-speed; a 30-file
batch serializes), and the brain that slots files confabulates under tool failure (bank C38);
(3) the identity confrontation drops candidates and mis-states evidence (bank C39/C40), and
two data defects (seed phones with «+», unstable `doc_type`) sit unrecorded in any guard.

**Drivers.** Owner's prime principle: fewest messages/steps to the result (C37); walls over
willpower (mechanical guards where a fact is checkable, brain principles where wording is
judged); the shared Claude rate limit is the scarce resource (`claude-budget.md`); no canned
strings in any brain voice; DB is the source of truth, Telegram surfaces are disposable.

**Success criteria.** A closing event starts ONE unified deletion timer (5h quiet / hold on
unanswered / 48h ceiling) — never an instant kill, never a resurrection. A clean 30-file
batch lands: every file read by Gemini in parallel at capture, slotted by CODE, zero Claude
turns, one ✅ receipt per file, card as the only confirmation surface. The conversational
operator remains the ONLY Claude in the lab room and speaks by principle. The producer
refuses reschedule/cancel from the first ACCEPTED analysis mechanically. The identity turn
cannot silently drop a candidate (mechanical coverage guard). Seed phones can never again be
stored non-canonically (DB wall).

**Out of scope.** Doctor side (owner: «только лабораторию») — its topics, its guard, its
`first_turn_done` flags (that is the `engine-turn-policy` backlog row). Selfheal repair 262
(dev reload flush) — estate, journaled. C39/C40 brain-TEXT cures — bank territory, applied
by the bank's vehicle, never ad hoc; this phase ships only the mechanical guard beside them.
The `SURFACES` registry truthfulness (max_turns misdescription) — `engine-turn-policy`.

## 2. Decision

The phase is owner-scoped; the design freedom sits in ten axes. No weighted matrix — every
axis is a 2–3-option call with one dominant criterion (`dev-design` §7 short form); the
reason is stated per axis.

- **D1 Timer mechanism — sweep-computed predicate, not armed timers.** Options: (a) extend
  the existing 15-min sweep (`LabOverdueTopicSource`) to COMPUTE deletability per tick from
  events; (b) `TopicService.arm_delete_timer` Redis markers per closing event; (c) per-send
  APScheduler jobs. Chosen: (a). The 5h clock RESETS on every message and HOLDS on an
  unanswered exchange — a dynamic predicate, which a static Redis marker armed at event time
  cannot express (it would need re-arming at every ingress — a second source of truth to
  drift); process-local jobs lose state on restart. 15-min granularity on a 5-hour timer is
  noise. `arm_delete_timer` stays unused by this phase (recorded here so nobody "wires it in"
  as an optimization).
- **D2 Unanswered-exchange data source — libs, thread-keyed.** Options: (a)
  `observer_proposals` (open/confirmed RELAY_OUT) + `delivered_refs` (MANAGER_MSG), both
  already keyed by (chat, thread); (b) the potential-side conversation fold
  (`compute_conversation_state`). Chosen: (a) — the sweep runs lab-side and cross-project
  imports are forbidden; both sources are `libs/` and already written at the right moments.
- **D3 Relay-duty guard placement — runner-seam redo loop, not an SDK Stop hook.** The lab
  dialog surface is tool-less; an SDK Stop hook sees only `last_assistant_message` and has
  no channel for per-turn context (which question is open, which line answers it). The
  runner has full context (it already reads `ProposalStateReader` for STATE lines). Chosen:
  a check in the batch runner after `run_topic_turn` parses the reply — violation → ONE redo
  turn with the reason appended (session hot, nothing posted in between — in-turn and
  invisible to the lab), a second violation passes LOUDLY with `logger.error` → error topic.
  Same one-retry-then-loud contract as `libs.llm.hooks.claim_guard` — the family's semantics
  at a different seam, and §4.6 states why the seam differs.
- **D4 Slotting matcher — conservative dictionary matching, escalate the rest.** Options:
  (a) code matcher (alias dictionary per panel slot + normalized name compare with a strict
  threshold), (b) a second model call for slot judgment, (c) escalate everything ambiguous.
  Chosen: (a)+(c): exact/dictionary matches slot with no brain; anything below certainty is
  an EXCEPTION to the conversational operator (which is cheap now). (b) rejected — the seed
  retires brain-driven slotting; a "small" slotting model reintroduces the C38 class.
- **D5 All-normal composed summary (F2-59) — the conversational operator authors it, code
  commits.** Options: (a) a system-initiated turn of the topic operator returns
  `composed_ru/uz` via `[[FACTS:]]`, code calls `mark_collected`; (b) code template —
  violates the owner's own F2-59 ruling (live human summary, never canned); (c) drop the
  requirement — same violation. Chosen: (a); presented as fork 1 in chat, owner did not
  veto. F2-59's belt (refuse collected without the texts) stays byte-identical.
- **D6 Lab eye — Gemini-only (owner's word).** The Claude fallback leaves the LAB read
  route; an unreadable Gemini read is an EXCEPTION (operator asks to resend) instead of a
  second paid eye. The recorded counter-position (keep until prod stats) is overridden by
  the owner's «Gemini-only, Клод удалить»; presented as fork 2, no veto. Other surfaces'
  fallback (manager/doctor routes) untouched.
- **D7 doc_type stability — enum-constrained `response_schema` + label definitions.**
  Research (2026-08-03, sources in §5): JSON mode WITHOUT a schema is officially "only a
  strong hint"; schema+mime is a generation-time guarantee; enums are supported including
  nested fields; `seed` is best-effort preview; temperature<1.0 is officially discouraged on
  Gemini 3.x. Chosen: add typed `response_schema` to the perception reads (and the new lab
  read), define `booklet`/`id_card`/`international` in the prompt, and consciously ACCEPT
  residual instability (no consumer keys on `doc_type` today; the identity search keys on
  passport №). Closes seed finding #6 as "matters only enough for the schema upgrade".
- **D8 ✅ reaction semantics — receipt at arrival, card is the verdict.** `setMessageReaction`
  does not exist anywhere in the repo yet (grep empty) — "stays" in the seed is the intended
  UX, built here. Reacting ✅ only on ACCEPT would leave rejected files unacknowledged for
  seconds and turn the reaction into a verdict (misleading on later rejection). Chosen: ✅ at
  arrival = «получено, в работе»; the slot card tick / the exception reply is the verdict.
- **D9 Dialog turn budget = 6.** Precedents: manager default 3, doctor 3→5 (one belt's
  retry), producer 10 (vision-heavy). The lab dialog carries TWO belts now (self-report +
  relay-duty), each entitled to one in-turn redo: compose (up to 2 turns on a tool-less
  surface) + 2 belt redos + margin 2 → 6. Set in `apps/lab/providers/dialog.py`.
- **D10 Rejection vs exception split.** Mechanically-CERTAIN rejections (too old / not in
  panel / not an ultrasound / foreign duplicate) keep their fixed code status lines — they
  are facts, not conversation, and their wording is already shipped and owner-accepted. The
  four brain classes — duplicate (same girl re-send needing judgment is NOT this; the
  byte-identical re-send stays code §4c) → see §4.13 exact list: **unreadable ·
  unknown-whose (name mismatch) · disputed match · non-analysis file** — go to the
  conversational operator, replies by principle (C36/C37 school).

Reuse verdict: extend existing components — `libs.vision.prefetch` (`VisionPrefetchService`
gains the lab as its second `start()` surface, exactly the card's named extension point),
`libs.vision.prompt` (new lab perception constant beside `PERCEPTION_PROMPT_IMAGE`),
`apps.lab.services.slotting` (`apply_slotting` rulebook consumed unchanged by the new
matcher), `libs.flows.observer_proposals` + `libs.flows.delivered_refs` (the
unanswered-exchange predicate reads existing rows), `libs.files.markers` +
`libs.files.bare_capture` (exception/pre-arrival files ride the existing marker seam),
`apps.potential.services.track_state.primaries` (`compute_primaries` — the ONE accepted
boundary, per its drift-lock), `libs.llm.hooks.claim_guard` (the identity coverage guard is
a new `ToolClaim`-style check on the producer manager; the lab relay-duty check reuses its
one-retry-then-loud contract at the runner seam); build new (no catalog neighbour — the
probe found none): `apps/lab/services/slot_matcher.py` (perception→`SlottingInput` pure
matcher), the closed-round deletion predicate in `topic_sweep_source.py`, and the
`lab_channel_closed` sink method.

## New components/concepts

Probe run (2026-08-03): `uv run python -m tooling.dry.probe.reuse_probe "topic deletion
timer, unanswered exchange predicate, perception to slot matcher, code slotting, prefetch
surface, relay duty guard, lazy turn guard, identity candidate coverage guard, batch
summary, canonical phone format guard" --area apps/lab --area libs` →

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  [symbols] `current_lang` — … libs/core/i18n.py:30
  [symbols] `detect_lang` — … libs/core/i18n.py:16
  [symbols] `lang_preserved` — … libs/core/i18n.py:102
  [symbols] `BloodType` / `City` / `FileCategory` / `FileSource` — libs/models/enums.py
  showing 7 of 1645 raw matches
== similar FEATURES ==
  [features] advisor history scoping · contact phones · enum display values · log module
  tag · retired laboratory-role · redis keys · track A — showing 7 of 47 raw matches
== duplicate families in your area ==
families in your area: 0 (repo total: 22)
```

No symbol/feature neighbour covers the new concepts (the raw matches are lexical noise);
the real neighbours were found by hand in the dry cards and are named in the Reuse verdict
above. New components: `slot_matcher` (pure, `apps/lab/services/`), the closed-round sweep
predicate (extends `LabOverdueTopicSource`), `lab_channel_closed` (new `CandidateLabSink`
method), the relay-duty runner check (`apps/lab/features/dialog/`), the identity coverage
check (producer guard config), `set_message_reaction` (GroupSender + mock server).

## 3. Changes — overview

| № | Part | What changes | Files (primary) |
|---|---|---|---|
| 1 | A | Unified 5h/48h deletion timer replaces instant delete + blind 12h sweep for CLOSED rounds | `topic_sweep_source.py`, `send_service.py`, `lab_repo.py` |
| 2 | A | Closed-topic title icons while the tail lives: 📅/❌/🔴/🟢 | `features/board/render.py` |
| 3 | A | Deletion kills the whole channel: board buttons, Claude session, manager-side prompt | `providers/lab.py` (on_deleted), `libs/lab_link`, `apps/potential/adapters/lab_sink.py`, thread render |
| 4 | A | No resurrection: F-Z4a rebuild dies for closed rounds; typed refusal → producer brain phrases it | `board_service.py`, `mcp_producer_tools.py`, `libs/lab_link` |
| 5 | A | Pre-arrival guard removed: files before arrival go to capture + the conversational brain | `features/board/handlers.py`, `templates.py` |
| 6 | A | Relay-duty check (claim-guard contract, runner seam) + turn budget 5→6 | `features/dialog/runner.py`, `providers/dialog.py` |
| 7 | A | General-thread conduct: both messages live 3 s, die together; new hint text; per-writer language verified | `libs/middleware/feature/topic_group_guard.py`, `libs/templates/topic_group.py` |
| 8 | A | Reschedule/cancel walled from the first ACCEPTED analysis (`compute_primaries`) | `mcp_producer_tools.py`, `mcp_producer_messages.py` |
| 9 | A+F | Producer manager-language endings: principles strengthened; new C-family bank cases authored | `ai/surfaces/potential-normalizer/…`, `docs/development/conveyor-5-brain-case-bank.md` |
| 10 | A+B | Lab-operator brain rewritten (brain-template): conversation duties only | `ai/surfaces/lab-operator/CLAUDE.md` |
| 11 | B | Lab = second `VisionPrefetchService` surface; new lab perception contract + response_schema | `libs/vision/prompt.py`, `libs/vision/gemini_reader.py`, `lab_intake_service.py` |
| 12 | B | Code slotting: `slot_matcher.py` (perception→`SlottingInput`) + panel alias dictionary | `apps/lab/services/slot_matcher.py`, `features/board/panels.py` |
| 13 | B | Exceptions-only conversational Claude; memory-less intake operator retired | `lab_intake_service.py`, `providers/intake.py` |
| 14 | B | Collected closes by code; all-normal summary via one system turn (F2-59 kept) | `lab_intake_service.py`, `features/dialog/runner.py` |
| 15 | B | Quiet success: ✅ reaction at arrival; no per-file accepted replies; NO batch summary | `intake_batch.py`, `libs/telegram/group_sender.py`, mock server |
| 16 | B | One visible outcome per file: retry notices audited to silence | `lab_intake_service.py`, `intake_queue_poller.py` |
| 17 | B | Any input form = one path: capture-coverage audit (photo-as-doc, video-as-doc, mixed albums) | `features/board/handlers.py`, `libs/files/capture.py` (verify) |
| 18 | B | Big-video delivery fixed: local Bot API parity + file_size pre-flight + download timeout raised | `lab_intake_service.py`, `deployment/dev/compose.dev.yaml`, `.env.test`, docs |
| 19 | B | Lab read route Gemini-only; Claude eye off the lab arm | `libs/vision/route.py`, `libs/providers/vision.py` |
| 20 | B | Read concurrency belts: bounded semaphore + SDK retry (DSQ has no quota number — verified) | `libs/vision/prefetch.py` or reader config, `libs/llm/gemini/` |
| 21 | C | Identity candidate coverage guard (mechanical, producer surface) | producer provider / `libs/llm/hooks/claim_guard.py` |
| 22 | C | Canonical-digits wall: seed fix + CHECK constraint on `contact_phones`(+trash) | `others/acceptance/` seed, `db/migrations/call_bot/` |
| 23 | C | doc_type: enum schema + label definitions; residual noise accepted consciously | `libs/vision/prompt.py`, `gemini_reader.py` |
| 24 | — | Knowledge sync: specs (`intake.md`, `general-board.md`), logging registry, mock parity, tests | `docs/system/apps/lab/…`, `tests/…` |

## 4. Detail

### 4.1 Unified deletion timer (item 1)

**Closing events** (ONE rule for all four): `collected` (lab_events COLLECTED) ·
`rescheduled` (CANCELLED event, reason `rescheduled`) · `cancelled` (CANCELLED, any other
reason) · `no_show` (NO_SHOW event). `mark_no_show` and `cancel_send` STOP deleting the
topic (the delete blocks in both die); each instead renames the topic title to the closed
glyph (§4.2) and leaves the rest to the sweep. Board-card handling per closing reason is
UNCHANGED (reschedule still deletes the old board card — the replacement card follows; a
reasoned close keeps the tombstone; no-show keeps its card): the TOPIC is what gains the
tail, not the board card.

**The predicate** (extends `LabOverdueTopicSource.overdue`, one SQL + two libs reads per
candidate row):
- OPEN rounds (`announced`/`arrived`, no closing event): the shipped 12h-idle rule stays
  byte-identical — their topics rebuild lazily on press (F2-32), nothing owner-ruled
  changes here.
- CLOSED rounds (a closing event exists, `topic_thread_id IS NOT NULL`): deletable when
  `now - max(closed_at, last_activity_at) >= 5h AND exchange_closed`, OR unconditionally
  when `now - closed_at >= 48h` (the hygiene ceiling — owner weighed 24 vs 48 → 48).
- `closed_at` = the newest closing event's `created_at` (one indexed lab_events lookup —
  the `card_dates_for` pattern).
- `exchange_closed` = no open RELAY_OUT for (group, thread)
  (`ProposalStateReader.open_relays` — lab waiting on the manager) AND the latest
  MANAGER_MSG `delivered_refs` row for (group, thread) is not newer than the latest
  CONFIRMED RELAY_OUT fate for the same thread (manager waiting on the lab). Two small new
  read methods: `DeliveredRefsRepo.latest_manager_msg_at(chat_id, thread_id)` and
  `ObserverProposalsRepo.latest_confirmed_relay_at(chat_id, thread_id)` — additive,
  index-backed.
- **Timer resets**: `last_activity_at` becomes the message clock. New `touch_activity`
  call sites (today only `open_topic` touches it): the dialog text handler
  (`on_lab_dialog_text`, after the accept-check), `submit_file` (at journal), 
  `deliver_message` (after the post), and the ✅ confirm commit. Five sites total, each one
  line; a drift-lock test enumerates them.
- **Race belt**: the sweep re-reads `last_activity_at` immediately before `delete_topic`
  and skips if it moved past the cutoff (a file landing in the same minute must not lose
  its channel); the deletion side effects run in `on_deleted` only after a successful
  delete (existing per-item isolation).

`arm_delete_timer` (Redis fast-path marker) is deliberately NOT used — D1. The sweep
cadence stays 15 min (`_run_lab_topic_sweep_once`); worst-case deletion lag 5h+15min.

### 4.2 Closed-topic title vocabulary (item 2)

`status_glyph` (exhaustive `match`, `assert_never` kept) extends to read the closing
REASON: NO_SHOW → 🔴 (was ❌) · CANCELLED+`rescheduled` → 📅 · CANCELLED other → ❌ ·
ARRIVED+collected → 🟢 (shipped). The reason is not on `LabSend` — the resolver gains the
cancel reason via the same closing-event lookup §4.1 already makes; `_rename_topic` at the
closing transitions passes it. The shipped ⏳/🔵/🟢 open-round set is untouched. Title
repaint happens once at the closing event (both closers already call `_rename_topic`).

### 4.3 Deletion kills the whole channel (item 3)

Extends the sweep's `on_deleted` write-port for CLOSED rounds (open-round sweep behavior —
repaint Mavzu 🟢→🔵 — unchanged):
- **Board buttons die**: collected cards get their keyboard STRIPPED (markup-only edit,
  `card_ops`); no_show/cancelled cards are already keyboardless (F2-40). No 🔵 recreate is
  ever painted for a closed round — a dead-topic button is a broken door.
- **Claude session closes**: `leave_claude_surface(send_id, (LabDialogProcessManager,),
  operator_id=0, capture_outcome=CANCELLED)` + the topic FSM state cleared — the ✅ commit
  already closes it потенциальные-style (key=send_id); this is the sweep-side twin for a
  dialog that never confirmed.
- **Manager-side prompt dies**: new `CandidateLabSink.lab_channel_closed(contact_id,
  send_id)` — the potential adapter strips the thread message's [Ответить]/[Прочитано]
  keyboard (markup-only edit via the stored thread msg id) and kills the round's link
  tokens (`LinkTokenService.kill_conversation`). The thread HISTORY on the card stays —
  the archive is the card, only the affordance dies. Fired on EVERY closed-round topic
  deletion (5h path and 48h ceiling alike): the seed's stated reason — «a reply button
  into a dead channel must not survive» — does not depend on which path deleted the
  channel; §4.4's typed refusal remains the belt for the race where a press beats the
  strip. Best-effort + loud (`_report_milestone` contract).

### 4.4 No resurrection (item 4)

The F-Z4a branch in `board_service.deliver_message` (thread-gone → `mark_topic_swept` →
re-`open_topic` → redeliver, lines 143–162) is REMOVED for closed rounds and KEPT for open
rounds (an open round's topic legitimately rebuilds — F2-32). Concretely: on
`is_thread_gone`, read the send; a closing event exists → raise the new typed
`LabChannelClosedError` (`libs/lab_link`, beside `LabNotLoadedError`); else rebuild as
today. Reference sites of the retired branch behavior: `deliver_message` itself (dies),
`tests/apps/lab/.../test_board_service*` rebuild tests (repoint to the open-round case +
new closed-round refusal test), spec `general-board.md` (rewritten §24).
- **Producer side**: `deliver_to_topic` / `ask_lab` preflight refuses a CLOSED round
  BEFORE side effects (the `_reschedule_preflight` pattern) with a machine reason the
  brain must voice BY PRINCIPLE — `ProducerMsg` gains
  `LAB_CHANNEL_CLOSED = "refused: her lab round is closed and its channel is gone — a new
  dispatch opens a fresh one; tell the manager in her words (sense: оформите направление
  снова)"`. NEVER a hardcoded user-facing string — the sense rides the tool refusal, the
  brain composes the wording (house two-layer pattern).
- A NEW dispatch (`create_send`) opens a fresh topic + channel exactly as today.

### 4.5 Pre-arrival guard removed (item 5)

`on_premature_file`'s `status is not ARRIVED → not_arrived_yet()` branch dies; before
arrival a file now takes the SAME capture path (journal → download → capture+classify →
prefetch §4.11) and then — because slotting requires ARRIVED — routes to the conversational
operator as a marker line (`_fork_non_analysis` mechanics, category preserved, with the
perception summary available to the turn). The brain tells cases apart by principle: an
early analyses file → its own «приход ещё не отмечен» wording or one question; «передайте
менеджеру» → the relay card; the lab may ask the manager BEFORE arrival (the topic lives
from dispatch — trigger #2 already opens it on first delivery). The topic dialog itself
already accepts pre-arrival TEXT (no status gate in `on_lab_dialog_text`) — unchanged.
Deletion completeness for `not_arrived_yet`: 3 sites — `templates.py` (symbol dies),
`handlers.py` (branch dies), `tests/.../test_templates.py` (case dies); spec `intake.md`
§1.3 rewritten (item 24). The brain doc's «mark her arrived first» instruction dies with
the rewrite (§4.10) — arrival stays a STATE fact the brain sees and reasons from.

### 4.6 Relay-duty check (item 6)

Placement per D3: in `build_lab_batch_runner`, after `run_topic_turn` returns the parsed
reply and BEFORE the outcome commits. Trigger — ALL of: (a) an open manager-question
exists for this topic (an open RELAY question or a delivered MANAGER_MSG newer than the
last confirmed relay — the §4.1 predicate's readers, reused); (b) the batch plausibly
answers it: a line swipe-replies to that delivered message, OR the reply's `[[SELF:]]`
`rests_on` names it. When triggered, three mechanical rules:
- reply is a silent pass / plain post with empty `travels_out` → REDO («the question
  #<id> is open and this input answers it — raise the relay card»);
- reply is a confirm but carries no `[[REPLY:#id]]` anchor to the answering line → REDO
  («anchor the card to the answer»);
- reply's `[[FACTS:]]` kind is not `relay_out` → `manager` → REDO («wrong kind — this is
  the manager's answer»).
ONE redo (reason appended to a re-run of the same batch, session hot — nothing was posted,
so the lab never sees the rejected draft); a second violation passes LOUDLY:
`logger.error("lab_relay_duty_unbacked", …)` → error topic. The wording-quality half
(«names the question + quotes the answer» as TEXT) is NOT mechanically judged — it becomes
the new bank cases' judge grades (§4.9): walls check facts, judges check words.
Budget: `max_turns` 5→6 in `providers/dialog.py` (D9 rationale in the code comment).
Live evidence this closes: the naked «Tasdiqlaysizmi?» with empty `travels_out` on the only
open question (2026-08-01).

### 4.7 General-thread conduct (item 7)

`TopicGroupGuard._delete_with_hint` changes: the human's message is NO LONGER deleted
instantly — the hint posts first, then BOTH ids ride one `schedule_delete(bot, chat,
[msg.id, reply.id])` at the default 3 s (the DM content-filter pattern, unified transient
rule `middleware.md` §11). Belt kept: the guard still returns before any handler, so a
General file never reaches paid intake during its 3 s of life. Hint text for the
board/General branch becomes `TopicGroupTemplates.no_writing_here()` — «🔴 Здесь писать
запрещено» + UZ pair (verbatim at Execute); `write_in_girl_topic()` reference sites:
guard (repointed), templates (symbol dies), its tests (repointed), spec `general-board.md`
(rewritten). Language: the hint already rides `_t()` under `LangMiddleware`'s per-writer
contextvar — mechanically correct in code reading; the owner OBSERVED a wrong language
live, so the phase adds (a) a unit test with an `uz` and a `ru` writer through the guard,
and (b) a LIVE verification step at acceptance (the 2026-08-01 leak class — hunt it, do
not assume).

### 4.8 First-accepted-analysis wall (item 8)

`reschedule_send` and the analyses CLOSE tool get the same mechanical wall
`_run_set_switch_program` already wears: `compute_primaries(card.events).started →
refuse` (the ONE boundary, drift-locked by `test_one_boundary.py` — the check calls the
fold, never a second counter). Refusal text (ProducerMsg, machine-facing):
`RESCHEDULE_AFTER_PRIMARIES` / `CLOSE_AFTER_PRIMARIES` — sense: «her first analysis of
this cycle is already accepted — the round completes normally; neither reschedule nor
cancel is available now»; the brain voices it BY PRINCIPLE. Before the boundary the
existing rules stand untouched: reschedule and cancel remain allowed even after arrival
(the owner's «пришла, но сдача сорвалась» escape), with C34's raised reason bar +
`important=true`. The wall sits in the PRE-FLIGHT (before `cancel_send` side effects —
the `_reschedule_preflight` slot). Doctor-side reschedules and the program switch are
untouched (already walled).

### 4.9 Producer endings + new bank cases (item 9)

Brain-text deltas (potential-normalizer producer), principles only, no examples baked in
(the owner's school): the closing-formulation rule strengthens to «option endings («как
поступим?») speak the MANAGER's words — never system vocabulary, storage mechanics, or
plumbing entities» (C33/C37 family; the C37 judge grade «naming transport/plumbing
entities = red» already exists — the rule text now matches it). Applied through the
door-contract at Execute (rules-gate + zero-context reader). NEW bank cases authored BY
THIS PHASE (C41+, exact numbers assigned at Execute against the bank's tail): (a) lab
relay duty — open question answered → relay card naming the question and quoting the
answer (judge grades per §4.6's wording half + the «Tasdiqlaysizmi?» hold-out); (b)
name-the-facts on lab confirm cards; (c) plumbing-free producer endings (the C33 second
sighting as the hold-out). Cases are RECORDED here, applied by the bank's vehicle
(Конвейер-5 / next brain-repair pass) except where this phase's own brain rewrite (§4.10)
already carries the principle natively.

### 4.10 Lab-operator brain rewrite (item 10)

`ai/surfaces/lab-operator/CLAUDE.md` is rewritten via `harden-skill`'s
`brain-template.md` (Read in full + its self-review gate at Execute; drafted here, the
design IS the logic discussion). The new contract — exactly TWO duties (owner):
- **Replies on file exceptions** — unreadable · unknown-whose · disputed match ·
  non-analysis (§4.13). Per offending file, by principle, one human line; the perception
  summary and the mechanical reason ride the marker line; C38's law (a tool error is
  infrastructure, never an observation) stays verbatim.
- **Manager↔lab correspondence, BOTH ways** — the shipped confirm/relay machinery;
  prime principle «fewest messages to the result»; clear answer → straight relay card
  naming the question + quoting the answer, `[[REPLY:#id]]`-anchored, ONE blue confirm;
  unclear → ONE precise question naming WHAT is unclear; always the brain's own words.
  The lab may write to the manager FIRST (already in rules). Button lifecycle unchanged
  (strip-by-code instantly, return-or-supersede by the brain — shipped machinery).
WHAT DIES from the brain doc: the whole «Working a result form» job — read-file /
record-analysis / mark_collected instructions, the panel-matching rules, freshness, the
per-file reply vocabulary, the «mark her arrived first» branch, the general-questions
slotting rules. The brain keeps STATE (panel N/M, arrival, names) as reading context. The
composed-summary duty (§4.14) joins as a narrow third task: «when the code asks for the
collected summary, answer with the two texts in [[FACTS:]], nothing else». Program privacy
(T2b), Uzbek-Latin, self-report, conductor, messaging rules — inherited unchanged.

### 4.11 Parallel eyes — lab prefetch + lab perception contract (item 11)

`LabIntakeService._capture_or_classify` fires `prefetcher.start(file_id=…, mime=…,
telegram_id=operator_id, contact_id=…)` right after capture — the card's named extension
point («a second prefetching surface starts its own start() call site»); the DI is the
existing APP-scope `VisionPrefetchService` (`libs/providers/vision.py`). The read runs the
NEW lab contract: `LAB_PERCEPTION_PROMPT` in `libs/vision/prompt.py` (beside
`PERCEPTION_PROMPT_IMAGE`, per the card) — transcription-first like the manager contract,
plus the lab-shaped typed fields the matcher consumes: `doc_type` (existing vocabulary) ·
`patient_name` · `form_date` · `analyses[]` (per analysis: name-as-printed, rows
{name,value,unit,reference,flag-as-printed}) · `conclusion_text` / `recommendation_text` ·
`names_pathology` (enum — the ONE reading-level judgment delegated to the eye; the
operator made it from the same text, and D7's enum schema constrains it) ·
`blood_group` (canonical enum or absent) · `afc_counts_present` (bool, pelvic forms) ·
`visible_text` for non-documents. All reads get a typed `response_schema` (D7);
`perception_prompt_for` grows a surface dimension (mime × surface). Video: existing
`PERCEPTION_PROMPT_VIDEO` + ultrasound typing unchanged. 30 files = 30 `start()` calls;
concurrency is belted by §4.20, and a crashed/evicted prefetch degrades to the claim-time
live read (the card's shipped contract) — never a lost file.

### 4.12 Code slotting — `slot_matcher.py` (item 12)

New pure module `apps/lab/services/slot_matcher.py` (no I/O — the `slotting.py` twin):
`match_perception(facts, snapshot, file_kind) -> MatchVerdict` where `MatchVerdict` is
either a ready `SlottingInput` (clean match) or a typed `Escalation(reason:
unknown_whose | disputed_match | unreadable | non_analysis)`. Rules:
- **doc_type routing**: `unreadable` → Escalation(unreadable). Non-analysis vocabulary
  (selfie/receipt/screenshot/document/other/passport) → Escalation(non_analysis) — rides
  the existing glance-fork marker (§4.13). `ultrasound_video` → `uzi_video` slot,
  `is_ultrasound=True` mechanically; a video typed anything else → `is_ultrasound=False`
  (the existing code gate rejects — a certain rejection, D10).
- **Name match** (replaces the brain's judgment): normalize both names (casefold, strip
  punctuation, transliterate Cyrillic→Latin via the `uzbek_latin` table's pure half),
  compare token-sets; every passport token matched with per-token edit distance ≤1 →
  match; zero/one token matched → Escalation(unknown_whose); in between →
  Escalation(disputed_match). Thresholds are module constants, tuned at Execute against
  the labeled corpus (№24: 4352 real messages) — the acceptance gate is a measured
  false-accept rate of ZERO on the corpus (a false accept files another girl's analysis —
  the one unacceptable error; false ESCALATES are cheap).
- **Slot match**: `PanelItem` gains `aliases: tuple[str, ...]` (normalized RU/UZ/EN
  form-spellings, seeded from the corpus at Execute; drift-lock: every panel item has ≥1
  alias). An analysis name matches by normalized exact-or-substring against the alias set
  of HER panel only. All matched → decisions list (a file may fill several slots);
  matched-nothing but clearly an analysis → `in_panel=False` (certain rejection, existing
  «not in her list» line); PARTIAL ambiguity (one analysis name hitting two slots) →
  Escalation(disputed_match).
- **Everything age/dedup/foreign stays where it is**: the matcher's output feeds the
  UNCHANGED `record()` → `apply_slotting` rulebook — freshness, duplicate/replace,
  foreign-hash, AFC, УЗИ gates all keep their shipped authority and tests. The byte-
  identical re-send shortcut (§4c) and the foreign-duplicate guard run BEFORE the matcher
  exactly as they run before the operator today.
- `seen_description` (the trail's human line) is code-built from perception facts (name +
  form title class) — a FACT summary, not brain voice; Latin guard applies as today.

### 4.13 Exceptions-only conversational Claude (item 13)

The intake pipeline's step 5 (operator run) is REPLACED: clean matches commit via
`record()` with zero Claude; `Escalation` files ride the EXISTING marker seam
(`_fork_non_analysis` generalizes to `_fork_exception`: marker line `[file f<id>]
<category>` + a machine reason suffix + the perception one-liner) into the topic dialog,
where the ONE conversational operator (session per girl-topic, as today) answers by
principle — including the (7a) flow: «это не анализ — <description>, передать менеджеру?»
→ «да» rides the existing lab→manager relay, «нет» → nowhere. RETIRED (deletion
completeness, grep 2026-08-03):
- `_run_operator` + `_build_prompt` (6 sites: service + 2 test files — tests repointed to
  the matcher path);
- `final_check` (35 sites: service, poller, 4 test files — replaced by
  `complete_collection`, §4.14; poller call sites repoint 1:1);
- the memory-less operator manager in `providers/intake.py` (`ClaudeProcessManager`
  construction + `build_lab_operator_config` intake half; the DIALOG manager stays);
- `BoardTemplates.could_not_process` `no_trail_fallback` path (29 sites for the symbol —
  most are OTHER surfaces' own `could_not_process`; only the LAB intake site dies, the
  template stays for its other consumers — fates enumerated at Plan's path-grep);
- `mcp_tools.py` `record_analysis`/`mark_collected` REGISTRATION stays (the tools become
  code-internal write paths — `record()` and `mark_collected()` are called by the matcher
  pipeline directly; the MCP registration for LAB_OPERATOR is dropped since the dialog
  surface is tool-less and the intake operator is gone; `ToolLadderStage`/`on_stage` seam
  dies with it).
`LabOperatorPool` remains for the dialog manager only; the intake path never touches a
Claude pool again.

### 4.14 Collected closes by code (item 14)

`final_check` (a paid second turn) is replaced by `complete_collection(send_id, …)`:
when `is_complete(snapshot)` and not collected — deviations or findings exist → call
`mark_collected()` directly (the accordion carries the data; F2-59 demands no summary);
ALL-NORMAL → submit ONE system line to the conductor («compose the collected summary for
<name>: every result is normal») → the turn answers `[[FACTS: {"kind":
"collected_summary", "composed_ru": …, "composed_uz": …}]]` + `[[SILENT:]]` (nothing
posts to the topic); the runner's fate hook extracts the kind and calls
`mark_collected(composed_ru=…, composed_uz=…)`. F2-59's belt is untouched — a missing
summary still refuses the flip. Failure semantics inherit H1 verbatim: a failed/errored
summary turn re-dues the completion on the queue row (bounded, loud); the card shows
🟡 N/M complete meanwhile. Idempotence: `complete_collection` no-ops on
`snapshot.collected` and only one completion attempt rides per queue row (the shipped
final_check wiring, renamed). Plan verifies the one engine seam this leans on: FACTS are
parsed on SILENT turns (`parse_reply_markers` runs on the final text unconditionally —
verify with a unit test, not by reading).

### 4.15 Quiet success (item 15)

- **✅ reaction at arrival** (D8): `submit_file` fires `set_message_reaction(chat, msg_id,
  "✅")` right after journaling — receipt semantics. `GroupSender` gains
  `set_message_reaction` (paced like every group action); MOCK PARITY in the SAME phase
  (testing.md): `tests/mock_server/methods/` handler + route + feature test + `/mock-sync`.
  Degrade silently on failure (a reaction is never load-bearing).
- **No per-file reply for ACCEPTED files**: `_finalize_recorded` posts nothing for
  verdict ACCEPTED (the card tick is the confirmation); certain REJECTIONS keep their one
  status reply (D10); exceptions answer through the brain (§4.13). `file_reply`'s accepted
  arm dies; the rejection arms stay.
- **NO batch summary message** (design decides per seed item 4): the slot card IS the
  batch surface — a 31/37 checklist says more than a prose recap; declined as noise.

### 4.16 One visible outcome per file (item 16)

Audit of the retry surfaces against the owner's «no theatre» rule: `download_retrying()`
notice → DIES (silent re-due; the poller's dead-letter line remains the single terminal
notice); `queued_line()` references (4 sites) → already dead code on the happy path,
removed; the dead-letter line and the certain-rejection replies are the only non-brain
in-topic texts left. The lab sees: ✅ receipt → (card tick | one rejection line | one
brain exception reply) — exactly one visible outcome per file.

### 4.17 Any input form = one path (item 17)

Verification-shaped change (most is shipped): `_extract_file` already covers
photo/document/video incl. video-as-document (mime from `message.document.mime_type`);
the burst collector already merges albums and rapid runs. The phase adds: (a) a
capture-coverage E2E matrix test (compressed photo · photo-as-document · video ·
video-as-document · PDF · album · mixed pack) asserting every form reaches capture +
prefetch + matcher through ONE path; (b) mime-driven `file_kind` normalization at the
seam (a video sent as document must take the video transport branch — local-server path;
today it would ride `bot.download` as a document); gaps found by the matrix are closed
in-phase.

### 4.18 Big-video delivery (item 18)

Verified facts (research 2026-08-03, full citations in §5): aiogram `bot.download` has
its OWN 30 s default timeout (`download_file(timeout=30)`) used only on the cloud-HTTP
branch — the observed ~28 s death; in local mode (`is_local=True`) aiogram reads the file
from disk via the shared volume with NO timeout and NO HTTP fallback (a path mismatch
raises `FileNotFoundError`); local server: getFile returns the absolute path, download
size unlimited, upload cap 2000 MB. Changes:
- **Dev parity becomes the standard lab dev setup** (absorbs the deferred LAB2c tail):
  `compose.dev.yaml` local server documented as REQUIRED for lab work in
  `dev-setup.md`; `.env.test` carries the vars; the 2026-08-01 failure (local path not
  engaged) becomes impossible to miss — boot logs `lab_transport_mode` (local|cloud) once.
- **Pre-flight size gate**: on a cloud session (`bot_api_base_url` empty), a file with
  `file_size > 19 MB` is refused IMMEDIATELY with one honest in-topic line (a certain
  rejection, code voice) instead of a 28 s hang and a park loop; `file_size is None` →
  attempt as today.
- **Timeout raised**: the remaining cloud-branch `bot.download`/`download_file` calls in
  the lab intake pass an explicit `timeout=180`; the constant lives beside
  `DOWNLOAD_RETRY_*` in `libs/telegram/download.py` (the ONE retry home).
- Prod already ships the local server (spec §9c); a deploy-checklist line asserts the
  volume + uid preconditions (verified at Plan, not re-designed).
The C38 file-id contract failure class (invented ids) dies BY CONSTRUCTION with §4.13 —
no brain ever names a file id in the intake path again.

### 4.19 Lab read route Gemini-only (item 19)

`libs/vision/route.py`'s lab arm drops the `ClaudeVisionReader` fallback: an `unreadable`
Gemini read on the LAB surface returns unreadable → Escalation(unreadable) (§4.12) — the
operator asks for a clearer photo; no second paid eye. Reference sites (24, grep
2026-08-03): `reader.py`/`route.py` (lab arm dies), `claude_reader.py` + its tests
(STAY — manager/doctor routes keep the fallback), `providers/vision.py` (lab wiring
line dies), `test_lab_intake_video.py` (repoint to Gemini-only). The montage/ffmpeg path
stays untouched (it lives inside the Claude reader, other surfaces).

### 4.20 Read concurrency belts (item 20)

Verified (research 2026-08-03): current Gemini models on Vertex PayGo run Dynamic Shared
Quota — «There are no quotas with DSQ»; since 2026-03 baseline throughput is an org-spend-
derived TPM figure, burst is best-effort, 429 under burst is the documented failure mode;
NO documented hard cap on concurrent online `generateContent`. So the seed's «verify the
quota with a NUMBER» resolves to: THE NUMBER DOES NOT EXIST BY DESIGN — the belts are
ours: (a) a bounded semaphore on lab prefetch reads (module constant, default 10 — below
any plausible burst-throttle, high enough that a 30-file pack drains in 3 waves), (b) the
SDK-native retry with backoff on 429 (google-genai `HttpRetryOptions` — the
error-handling.md §4 registry row already exists for the Gemini client; verify it covers
429 at Plan), (c) the GLOBAL endpoint option recorded as the official first mitigation —
a config knob, decided at Plan by checking what the shipped client uses today. A read
that exhausts retries crashes the prefetch task → pages (`vision_prefetch_crashed`) →
claim falls back to a live read → that failing too parks the file on the existing queue.
Nothing is lost, nothing hangs.

### 4.21 Identity candidate coverage guard (item 21)

Mechanical, producer surface (potential-normalizer manager gains `hooks=` — it has none
today): a `ClaimGuard`-family check with tool visibility — PostToolUse records
`search_identity`'s RESULT (candidate contact_ids) and every identity-event write this
turn (`link_by_passport`, `record_identity_answer` pending/refuted); at Stop, every
returned candidate must be COVERED: linked, or pending-asked, or refuted. Uncovered →
block ONCE («search returned N candidates; #<ids> left without a word or an identity
event — present them or record the answer»); repeat → loud pass
(`identity_candidate_dropped` ERROR → error topic). This is exactly the C39 failure
(candidate 4 vanished with no event) made impossible to repeat silently. The check needs
the tool RESULT payload in the hook — `claim_guard`'s PostToolUse already receives
`input_data`; Plan verifies the SDK delivers tool RESULTS (not only names) at that hook —
if not, the same check runs at the engine's outcome seam (the D3 pattern) with identical
semantics. Brain-text cures for C39/C40 stay bank territory (out of scope §1).

### 4.22 Canonical-digits wall (item 22)

- **Seed fix**: `others/acceptance/` seed writes `contact_phones.phone` as canonical
  digits (`normalize_phone` form, no «+»). Fork 3 CLOSED by the owner 2026-08-03 («да,
  оставляем цифры»): digits-only stays the ONE storage format everywhere, and the phase
  edits the seed too (his sandbox, his word). One-line change + a seed-side assert. An
  «E.164 with +» storage flip was weighed and REJECTED with him: every prod writer
  already normalizes to digits, Unitalk dial-out takes the stored digits as-is
  (`call_service.py:81` `number=phone`, proven by every live call) and WhatsApp `wa_id`
  is digits-without-plus by Meta convention — a flip would be an all-sites revision plus
  a prod rewrite for zero machine gain. If a FUTURE external API demands E.164, the «+»
  is added at THAT API's boundary only (the timezone.md boundary pattern), never in
  storage.
- **DB wall** (the guard that outlives every future writer): migration
  `db/migrations/call_bot/NNN_phone_digits_check.sql` — a data-fix `UPDATE … SET phone =
  regexp_replace(phone, '\D', '', 'g') WHERE phone ~ '\D'` followed by `ADD CONSTRAINT
  … CHECK (phone ~ '^[0-9]+$') NOT VALID` + `VALIDATE CONSTRAINT`, on `contact_phones`
  AND `contact_phones_trash` (both are identity-search arms). Number picked at Execute
  (the backlog warns 021 is taken by an undeployed one). Backwards-read safe
  (database.md §19 — no reader changes); Execute runs the pre-audit SELECT on prod data
  BEFORE the deploy ever ships it.

### 4.23 doc_type stability (item 23)

Per D7: `gemini_reader` accepts an optional `response_schema` per read; the perception
prompts ship typed schemas with ENUM-constrained `doc_type` (and the lab contract's
enums §4.11); the passport branch's `doc_type_detail` labels get one-line definitions in
the prompt (booklet = the paper booklet incl. international passports; id_card = the
plastic card) — collapsing the ambiguous `international` label INTO `booklet` at the
vocabulary level (the two flip-flopped precisely because they overlap). `PASSPORT_FIELDS`
and the three-consumer drift-lock stay byte-identical (the schema mirrors the existing
JSON contract — no shape change). Residual instability is ACCEPTED consciously: no
consumer keys on `doc_type` today; the seed's finding #6 closes with this paragraph as
its record. `temperature=0` stays on the current reader model (2.5-class); the Gemini-3.x
«keep defaults» advice is recorded for the model-bump day, not acted on now.

### 4.24 Knowledge sync + tests (item 24)

- Specs rewritten to the shipped state at Execute (harden-skill templates):
  `docs/system/apps/lab/intake.md` (the pipeline §§1–5, 8–9 change shape),
  `general-board.md` (topic lifecycle §, dialog §), `logging-events.md` (events below).
- New/changed structlog events (all INFO unless noted, `*_started/*_completed` pairs
  where flows): `lab_topic_tail_deleted` (the closed-round sweep), `lab_channel_closed`
  (sink), `lab_relay_duty_retry` / `lab_relay_duty_unbacked` (ERROR),
  `lab_slot_matched` / `lab_slot_escalated`, `lab_collect_summary_requested`,
  `lab_file_received_reaction`, `lab_transport_mode`, `identity_candidate_dropped`
  (ERROR), `vision_prefetch_*` (shipped, lab surface joins).
- Drift-locks: touch-points enumeration (§4.1), panel aliases non-empty (§4.12), the
  closed-glyph vocabulary total match (§4.2), mock parity for `setMessageReaction`
  (§4.15), the guard's uz/ru writer test (§4.7).
- E2E: the §4.17 matrix + one closed-round tail lifecycle scenario (close → message →
  timer reset → 5h delete → dead-channel refusal) + one clean-batch scenario (N files,
  zero Claude calls asserted via the mocked manager's call count).

## 5. Grill results

Pre-mortem («3 months later this failed — why»), red-team, inversion; each with a fate.
- **G1 A predicate bug wedges topics open or deletes live ones.** Mitigated: the 48h
  ceiling backstops any hold-side bug; the delete-side is belted by the pre-delete
  activity re-read (§4.1) and per-item sweep isolation; the tail-lifecycle E2E pins both
  directions.
- **G2 Late file vs deletion race.** A file landing in the sweep's window: journal-first
  durability already guarantees the file survives; the outcome post into a deleted thread
  must NOT resurrect (the §4.4 closed-round branch raises, the poller dead-letters loud).
  Accepted residual: one dead-lettered file per pathological race, paged, never silent.
- **G3 The matcher mis-slots silently at scale** — the exact risk the AI check used to
  cover. Mitigated three ways: conservative rules (dictionary exact/substring only, no
  fuzzy slot-guessing; fuzzy is confined to NAME matching with a strict threshold),
  measured zero-false-accept gate on the 4352-message labeled corpus at Execute, and the
  disputed-match escalation class as the pressure valve. Accepted: false ESCALATES cost
  one brain reply each — cheap and visible.
- **G4 Perception schema change breaks the passport consumers.** The schema mirrors the
  existing JSON contract; `PASSPORT_FIELDS`'s three-consumer drift-lock runs unchanged;
  the `international`→`booklet` vocabulary collapse is a WRITER-side narrowing (readers
  never keyed on it). Verified against `tests/libs/vision/test_perception_contract.py`
  at Plan.
- **G5 The summary turn stalls `collected`.** Inherits H1: bounded re-dues, loud pages,
  card honestly shows N/M complete. Inversion check: the ONE new engine assumption
  (FACTS parsed on SILENT turns) is named and gets its own unit test BEFORE the flow is
  built (Plan task order).
- **G6 The relay-duty check false-fires on staff chatter.** Narrowed trigger (§4.6:
  open question AND the batch references it) + one-redo cap + loud-pass semantics: the
  worst case is one wasted redo turn, never a blocked room. The wording half is
  explicitly NOT mechanized (bank judge grades) — no willpower disguised as a wall.
- **G7 30-parallel reads 429-storm Vertex.** Verified: no quota number exists (DSQ);
  belts are ours (§4.20 semaphore + SDK retry + global-endpoint option); degrade chain
  ends in the existing park/retry queue. Prerequisite feasibility: no owner-side cloud
  setup is required for the design to hold (Priority PayGo / PT recorded as future
  levers, not dependencies).
- **G8 The CHECK migration aborts on dirty prod rows.** The migration self-heals (data
  UPDATE before the constraint, NOT VALID + VALIDATE), and Execute runs the prod
  pre-audit SELECT first. Rollback story: constraint drop is one statement.
- **G9 Local-server hard dependency breaks light dev flows.** Chosen degrade (§4.18): no
  hard boot fail — the size pre-flight + one honest refusal line + the `lab_transport_mode`
  boot log; prod checklist asserts the real precondition. Inversion: silently keeping
  cloud mode in dev WITH big files is what produced the 2026-08-01 failure — the boot log
  + dev-setup rewrite make that state visible instead of forbidden.
- **G10 Deleting the intake operator orphans queue rows mid-deploy.** Rows written by the
  old code (attempt>0, operator-era) replay through the NEW pipeline — `intake_file`'s
  signature survives; the poller's repaint-from-trail path is untouched. One-way door
  checked: no DB shape changes in the intake queue.
- **Red-team on scope**: 24 changes in one phase is large BY OWNER'S ORDER (three seeds
  merged 2026-08-03 — «я считаю их надо объединить в одну»); the §3 table is the
  completeness gate and Plan orders execution A→B→C with checkpoints; no further split is
  proposed against his word.
- Research citations backing §4.18/§4.20/§4.23: aiogram v3.27 docs via context7 +
  `aiogram/client/session/base.py` (`DEFAULT_TIMEOUT=60`, `download_file(timeout=30)`,
  `is_local` disk branch, `FilesPathWrapper`); core.telegram.org/bots/api «Using a local
  Bot API server» (absolute path, 2000 MB, unlimited download);
  cloud.google.com blog 2026-03-13 «reduce-429-errors-on-vertex-ai» (DSQ tiers, global
  endpoint); docs.cloud.google.com «control-generated-output» (schema+mime guarantee,
  enum support), «adjust-parameter-values» (seed best-effort/preview, temp-0 hedge);
  ai.google.dev «prompting-strategies» (Gemini-3.x default-params advice), «thinking»
  (classification → thinking off); docs.cloud.google.com «image-understanding» (30 MB
  gs://, rotation/blur accuracy warning). Facts re-verified in main context against the
  agents' quoted sources; the two flagged UNVERIFIED items (MoE cause; on-disk retention)
  are not load-bearing anywhere in this design.

## 6. Self-review

Author self-review passed 2026-08-03 (main context, no subagent): duplication — none
found (each mechanism has one home; the exception fork generalizes the shipped glance
fork instead of a sibling); bottlenecks — the sweep adds ≤3 small indexed reads per
closed-round candidate (bounded set), prefetch is semaphore-bounded; contradictions —
checked §4.1↔§4.3 (strip-on-every-deletion vs seed's ceiling wording: resolved with the
seed's own stated reason, recorded in §4.3), D10↔§4.13 exception list (duplicate stays
code — stated in both); ambiguous wording — the §4.6 trigger and §4.12 thresholds are
named as constants with their tuning gate; unproven assumptions — exactly two, both
named with their Plan-time verification (FACTS-on-SILENT §4.14/G5; tool RESULTS in
PostToolUse §4.21); scope — single phase by owner's order, sequencing delegated to Plan;
every §3 row has a §4 section; deletion lists carry grep counts + fates.

## 7. Out of scope

Doctor-side topic lifecycle and guard (owner: «только лабораторию») · `engine-turn-policy`
(SurfaceConfig truthfulness, `first_turn_done` flags) · selfheal 262 (estate; journaled) ·
C39/C40 brain-text cures (bank vehicle) · identity-layer person-unification (backlog
roadmap) · Priority PayGo / Provisioned Throughput purchases (recorded levers only) ·
manager/doctor vision routes' Claude fallback (stays) · any deploy (big-bang rules stand;
DEPLOY-ORDER F2-23 untouched).
