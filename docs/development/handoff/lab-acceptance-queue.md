# Hand-off — lab-acceptance-queue (the WHOLE row: nine fixes + two rooms + tg_rooms MCP)

**Backlog row:** `docs/development/backlog.md` → «lab — acceptance queue» (the single row).
**Design:** `docs/development/plans/2026-08-06-lab-acceptance-queue-design.md` (READ FIRST — the
full spec, seven phases) + its decisions source
`docs/development/plans/2026-08-05-lab-acceptance-queue.md` §1–§16 (the owner's verbatim rulings
— the design cites, never restates them all).
**Plan:** `docs/development/plans/2026-08-06-lab-acceptance-queue-plan.md` — **47 tasks**, ONE
plan for everything (the owner's order).

## Checklist
- [x] Design · commit `9ae607a35` — APPROVED by the owner 2026-08-06 («закрывай дизайн» in
  chat, same session; later same-day decisions folded as §2.3 (9) + the queue's §15 (5a) DEV
  OVERRIDE, commit `94dedb48a`)
- [x] Plan · commit `b566b5252`
- [x] Execute **E1 — ALL FIFTEEN tasks done** (T0–T14), one commit each. T10 ran LIVE and
  passed; T13 shipped whole (`006af93fc`); T14's mechanical half is done and both shipped
  renders are posted live in the dev room — what is left of it is the owner's announcement
  and one look per device.
- [ ] **LIVE GATE — the owner accepts the fixes live. STILL OPEN** (E2 and E3 both ran on his
  «execute the plan E<n> part» instead — see below).
- [x] Execute E2 **— ALL SEVENTEEN tasks done** (T15–T31), one commit each, plus the T0
  reconcile at the head and one self-audit at the tail: `ab80c25c6`…`571a6ec91` (19 commits).
- [ ] Execute E3 — **PART 1 DONE: T0 + T32→T40** (`cdf996f1d`…`717be4db4`, ten commits).
  **T41→T46 NOT DONE** — the next session's range.
- [ ] Post-work · commit ``

## E3 PART 1 — where it landed (read this FIRST)

| Task | State | Commit |
|---|---|---|
| T0 reconcile (E3 head) | DONE — **two divergences**, both scope-SHRINKING | `cdf996f1d` |
| T32 twin links | DONE (+ two amendments — the twin room had no topic card at all) | `0d98d1d99` |
| T33 reschedule reuse | DONE (+ four amendments — 📅 took a whole thread with it) | `a53b78bf4` |
| T34 room translator | DONE | `6f4a9d7b5` |
| T35 mirror engine | DONE (+ four amendments — `SkipHandler`, the guard, nine containers) | `bb1337290` |
| T36 edits + reactions + `allowed_updates` | DONE (+ three amendments) | `dc5bfd546` |
| T37 deletion mirroring | DONE — the real feed adapter + the failure arm + the daemon wiring | `7e105c272` |
| T38 bot texts in both rooms | DONE (+ two amendments — `render` is a CALLABLE) | `4fd8a0351` |
| T39 mock parity | DONE — the routes were already there; the builders and tests were not | `cc17f78da` |
| T40 narrow the brain entry | DONE (+ two amendments — one predicate, not two) | `717be4db4` |
| **T41 → T46** | **NOT DONE** | — |

Base `a80677832` → HEAD `717be4db4`. Suite at HEAD: **9733 passed, 7 skipped, 1 xfailed,
0 failed**; `uv run mypy apps libs main.py` **Success, 682 files**; `mypy tests/` **25**
(ceiling 27); `uv run pytest tests/tooling/dry tests/test_rule_guards_drift.py` **209 passed**;
`uv run ruff check` clean on every touched tree.

**THE LIVE GATE IS STILL OPEN.** The owner said «execute the plan E3 part», which is his word to
start, not a report that the gate passed. Its three waiting items are unchanged and still his:
message **608** in `-1004349282840` (are the three groups still folded after ten edits?), the
client-update announcement, and one look at messages **2328** / **2329** in `-1004395148425`.

## WHAT E3 PART 1 CHANGED — the five sentences that matter

1. **Her two cards are twins.** The board card keeps 📂 Топик; the topic card gains 🗂 Карточка,
   and — the part T30 had left undone — the topic card now EXISTS in the twin room at all.
2. **A reschedule reuses her card and her topic.** `cancel_send(reason="rescheduled")` touches no
   surface; the replacement adopts them. 📅 is retired and took the whole `cancel_reason` thread
   with it.
3. **Every human word crosses.** One handler mirrors every message into the twin room —
   translated, under the same name, in the same place, quoting the twin of what the original
   quoted — and then gets out of the way with `SkipHandler` so the board and the dialog still
   see it. Edits, reactions and deletions cross too.
4. **The bot's own words cross.** `post_both` posts one line into every room; a bilingual template
   re-renders per language, a Claude sentence is translated, and the mirror never learns which.
5. **Only a line addressed to him wakes Claude.** Two people arranging a courier no longer wake
   the brain twice — and the line still reached the other room, because the mirror ran first.

## E3 PART 1's REAL FINDINGS — what no reading of the plan would have produced

- **The twin room's topic had NO card.** T30 opened her topic in every room but pinned ONE anchor,
  into the primary. The twin room's topic stood empty — and an empty topic has nowhere to carry
  T32's 🗂 button. `ensure_topic_anchor` loops rooms now, idempotent per (send, room).
- **The mirror handler would have switched off the board and the dialog.** aiogram stops
  propagation on the first matching handler. A mirror that ran first (it must) and returned
  normally would have consumed every line in the room. `raise SkipHandler` is what keeps the file
  intake and the brain entry alive — and it is the reason T40's narrowing is safe.
- **`SendService` was holding a raw `Bot` it no longer used.** Its only caller was the reschedule's
  `delete_messages_chunked`, and a reschedule deletes nothing now. A service holding an unused
  `Bot` is an invitation to the exact direct-group-IO regression its own guard exists to prevent.
- **dishka validates the WHOLE graph at container build.** `LabProvider.room_mirror` composes
  `RoomFeed` + `GeminiTranslator`, so NINE test containers went red at once — `libs/providers/`
  never auto-registers (DI §6). Two provider lines each, and the lesson is that a new REQUEST
  provider is a cross-tree change, not a local one.
- **A `TYPE_CHECKING` import is invisible to `@inject`.** `from __future__ import annotations`
  makes the annotation a string dishka resolves at CALL time → NameError in nine E2E tests. Any
  type a handler injects must be imported at RUNTIME.
- **The mock parity lock fires the moment a production call exists.** T36's reaction arm turned it
  red three tasks before T39 was due. The red-then-green proof is real and recorded, but the GREEN
  half had to land in the same commit — a green suite outranks the plan's task order (A-E3-11).
- **`jsonb_set` refuses a scalar.** The test pool carries the production JSON codec, so a Python
  `str` parameter is encoded as a JSON *string*. A jsonb literal in the test SQL, not a parameter.

## PLAN AMENDMENTS made during E3 part 1 (all committed with their task)

Seventeen, `A-E3-1`…`A-E3-17`, each written into the plan's own task body before or with its code
and named in its commit. The five with the widest blast radius:
1. **A-E3-1 (T32)** — `ensure_topic_anchor` loops the lab's rooms; `post_topic_anchor` takes a
   `RoomRef` instead of the whole `LabConfig` (a lab has more than one room, so `cfg` could no
   longer say which). Only the primary room writes the backwards-read `snapshot.header_message_id`.
2. **A-E3-2 (T32)** — the card-sync seam paints BOARD before TOPIC, so a re-posted board card is
   rewritten into the topic's 🗂 link in the same operation. Four tests carry the reason now.
3. **A-E3-4 (T33)** — retiring 📅 deleted `LabRepository.cancel_reason`, the `cancel_reason`
   parameter on `status_glyph` / `topic_title` / `_rename_topic`, its guard test and the four
   transient-delete cases. `_rename_topic` also loops rooms now (A-E3-5).
4. **A-E3-14 (T38)** — the outcome reply takes a COMPOSE CALLABLE, not a rendered string; every
   room re-renders the bilingual template under its own `force_lang`. `BotText.render` is the
   entire code/Claude split, made a call-site decision.
5. **A-E3-16/17 (T40)** — the predicate is `is_direct_address` ALONE (it already counts a reply to
   OUR bot, and comparing `msg.bot.id` is narrower than «any bot»); the handler body moved to
   `submit_lab_dialog_line` so the decision is testable without a container.

## WHAT this phase is
ONE phase for the whole backlog row. Phases 1–4 (plan T1–T14): the nine remaining live-acceptance
fixes. Then a LIVE GATE. Phases 5–7 (plan T15–T46): each lab becomes two mirrored single-language
rooms with one append-only DB feed, the relay + belt + confirm screens + topic sweep die, a
reschedule reuses one card+topic, Claude does exactly two jobs, and the SAME phase builds the
owner-invoked `tooling/mcp/tg_rooms/` MCP + the 16-switch permission set + the bot's 7 admin
rights with drift-locks.

## LOCKED decisions
- Everything queue §1–§16 marks decided — never re-ask (incl. the §15 (6) trap list: rights
  matrix impossible · prod-token guardrail answered · library = PyroTGFork · join-by-link).
- The cancelled design's owner-approved calls, carried in design §2.3: Gemini 3.5 Flash
  translation behind `RoomTranslator` · rooms TABLE + FK from the feed · the roster does not pin
  a role to a room · the userbot deletes the twin itself · per-environment daemon · ONE cycle
  phase, staged.
- Migrations land FK-correct in THREE namespaces — all three SHIPPED at E2; fresh-DB count is 59.
- Design §2.2's fix-half calls (all shipped at E1): NO code fallback for old clients · the
  rich-edit probe gates №10 ONLY · no shared rich-builder module · №9's three anchor seams ·
  `soft_age_warning` flag stays · fix order №7→№10 and №1→№3.
- Member tags: APPROVED; the tag language follows the ROOM; UZ chief doctor = «bosh shifokor».
  Uzbek wording is NEVER brought to the owner for veto or review — his standing order, repeated
  2026-08-06; correctness is the session's own duty.
- ONE plan for everything; the owner is told the TASK COUNT and decides any split — the session
  never splits it itself.
- The Plan's C19–C30 clarify rows are decided and were shipped at E1/E2 — do not re-litigate.
- **NEW, and it is E3's own:** «a line only enters the conductor when it is ADDRESSED to the bot»
  uses `is_direct_address` — the SAME predicate the doctor surface flushes on. There is no second
  definition of «addressed» anywhere, and there must not be one (A-E3-16).

## SCOPE of next step
**Execute — E3 PART 2: T41 → T46.** Six tasks. The plan is unchanged; §6a's session table still
describes E3 as one session, which the owner's «execute the plan E3 part» started and this
session did not finish.

| Task | What it is | Blocked by |
|---|---|---|
| **T41** | Claude's two jobs; answers post DIRECTLY | — (start here) |
| **T42** | relay teardown step C — UNWIRE, delete nothing | T41 (plan edge) |
| **T43** | sweep removal | — (independent; can go before T42) |
| **T44** | consumer sweep + step B deletions | T42 + T43 (the queue's C→B order is load-bearing) |
| **T45** | knowledge-sync | T41–T44 |
| **T46** | green gate | last |

Then the FINISHING steps this session deliberately did not run: `dev-execute` §6's self-audit
(`tighten-types` + `try-except` over the WHOLE `a80677832..HEAD` diff) and the
`docs/system/**` half of the retired-behaviour sweep.

**T41 is four independent halves** — do them as four RED/GREEN cycles, not one:
1. `apps/lab/features/dialog/runner.py:544` drops `run_turn_with_confirm_lift` (the lab arm only —
   the DOCTOR runner drives the same helper and must not move).
2. `apps/lab/features/dialog/handlers.py` — `_run_lab_confirm` + `_commit_lab_verdict` die with
   the confirm screen; the callback handler registration goes with them.
3. `apps/lab/services/lab_intake_service.py` — the second look: ONE fresh vision call per file,
   image-only, no history, no girl name; a second second-look is refused.
4. `FateHookSeams.mixup_answer` re-wires onto the direct path (same `resolve_mixup_answer`
   contract — `apps/lab/features/dialog/runner.py:323-373`), and the lab-operator brain's
   refusal-string rules land in `ai/surfaces/lab-operator/`.

## READ-FIRST
1. `docs/development/plans/2026-08-06-lab-acceptance-queue-plan.md` — §7's T41–T46 bodies, and the
   **A-E3-1…A-E3-17 amendment blocks inside T32–T40**, which say what the tree actually looks like
   now. §2 the API ledger (do NOT re-verify what it proved at source), §5 the clarify log.
2. `docs/development/ledger.md` — this session's step ledger, including the skipped Step 6 and why.
3. `docs/development/plans/2026-08-06-lab-acceptance-queue-design.md` — the spec; §2.2/§2.3 are
   the decisions, §5 the risk list.
4. `docs/development/plans/2026-08-05-lab-acceptance-queue.md` — §13's component-fate lists for
   T42/T44 (re-verify by grep, NEVER delete by name), §8 for T41's brain-worded verdicts.
5. `libs/rooms/mirror.py` + `apps/lab/features/rooms/` — the new machinery T41's direct-post path
   has to compose with. `post_both` is how a Claude answer reaches both rooms (T38).
6. `.claude/skills/dry/cards-libs-rooms.md` — the three cards E3 added (`translator`, `mirror`,
   and `post_both` on the mirror's card).

## GOTCHAS
- **`SkipHandler` is load-bearing.** The mirror router is PRIORITY 0 and matches every message. If
  anything makes its handler return normally instead of raising, the board's file intake and the
  dialog's brain entry both go silent with no error anywhere.
  `tests/apps/lab/features/rooms/test_mirror_handler.py` pins the raise.
- **`allowed_updates` REPLACES Telegram's default.** `tests/test_allowed_updates_drift.py` is the
  only thing between a refactor and a dead surface: an update type Telegram is not asked for never
  arrives, and nothing logs an error. T41 deletes a CALLBACK handler — check the resolved set still
  contains `callback_query` afterwards (the board router registers plenty, so it will, but check).
- **The doctor shares `run_turn_with_confirm_lift`, `TopicGroupGuard`, `no_writing_here`,
  `flood_wait`, `TopicService.sweep` and `claim_guard`'s sibling arms.** E2 already caught one
  «delete X» instruction that would have broken the doctor. For EVERY «delete X» in T41–T44, grep
  who CALLS X across all of `apps/`, not just the app the task names.
- **`_post_outcome_reply` and `post_notice` take a CALLABLE now**, not a string. Any new caller
  passes `Templates.x` (the bound method), never `Templates.x()`.
- **`SendService` no longer takes `bot=`** and `LabIntakeService` takes `mirror=`. Both are
  constructed in `apps/lab/providers/lab.py` (twice — the REQUEST provider and the watchman's
  inline APP graph) and in `apps/lab/providers/intake.py`.
- **Nine test containers list `RoomsProvider()` + `LlmUsageProvider()`.** A tenth container built
  anywhere in `tests/` that resolves the lab graph needs both, or dishka fails the whole build.
- **`tests/apps/lab/test_activity_touch_points.py` names FUNCTIONS, not handlers.** T40 moved the
  dialog body to `submit_lab_dialog_line`; the lock follows the body.
- **The fixes/rooms surfaces are STILL undeployed** (queue §11 (10)) — the lab routes nothing until
  `call_bot.rooms` has rows. Dev needs `bootstrap_lab` run once per lab, or the room INSERTs the
  scenario conftests do.
- `PyroTGFork` pins EXACTLY `==2.2.24`; the deletion observer uses `on_raw_update` +
  `raw.types.UpdateDeleteChannelMessages` (now WIRED, T37).
- The daemon runs OUTSIDE the bot process — it attaches `setup_telegram_error_handler` to its OWN
  Bot, and since T37 it opens its OWN 1–2 connection pool from `TG_ROOMS_DSN`.
- **Owner-supplied prerequisites.** The DEV userbot is DONE: service number +380 97 096 99 45,
  account id `7172139170`, session `/root/.tg_rooms/dev/tg_rooms_dev.session` (chmod 600, OUTSIDE
  the repo). PROD number + prod pair are still DEFERRED («для прода не даю, пока»).
- This work lives on branch `worktree-lab-two-rooms-design`; merge to master is pending the
  owner's word / the main-checkout claim clearing.

## NOT DONE / residual (mandatory)

**The six tasks E3 still owes — the top of the next session's list.**
- **T41 (Claude's two jobs) is UNTOUCHED.** Its four halves are enumerated under SCOPE. It also
  carries the plan header's DATED MODEL OVERRIDE: the owner put brain-wording tasks on Opus 5, so
  T41's test 7 (a source-grep drift-lock over the verdict→sentence boundary) is the only thing
  between a sloppy sentence and production.
- **T42 / T43 / T44 are UNTOUCHED.** T43 is independent and can go first. T44 is AFTER T42+T43 by
  the queue's load-bearing C→B order. `BoardTemplates.cancelled_by_manager` is already at ZERO
  consumers in `apps/`, `libs/` AND `tests/` (measured at T0); `RelayDutyCheck` has exactly one
  construction site left (`apps/lab/providers/dialog.py:57`).
- **T45 (knowledge-sync) is UNTOUCHED and now owes MORE than the plan's table lists.** E3 part 1
  invalidated, and nobody has fixed: `docs/system/apps/lab/general-board.md` (the 📅 glyph at
  `:195` and `:201`, the `ClosedGlyph` set, `cancel_send`'s per-reason behaviour at `:365`, the
  twin cards, the per-room topic anchor) · `docs/system/apps/lab/intake.md` (the outcome reply now
  reaches both rooms; the brain entry is narrowed) · `docs/system/apps/lab/logging-events.md`
  (every new event: `room_mirror_started`/`_completed`, `room_mirror_untranslated`,
  `room_mirror_no_twin_surface`, `room_mirror_speaker_unknown`, `room_edit_mirrored`,
  `room_reaction_mirrored`, `room_reaction_unmirrored`, `room_reaction_echo_dropped`,
  `room_translate_failed`, `room_bot_text_no_place`, `room_deletion_twin_failed`,
  `lab_dialog_line_not_addressed`, `lab_send_surfaces_transferred`, `lab_topic_anchor_no_thread`).
- **T46 (green gate) not run as a gate.** Its commands WERE run at this session's tail and their
  output is in the ledger, but a gate belongs to the finished range.
- **`dev-execute` §6's self-audit (`tighten-types`, `try-except`) was NOT run — deliberately.**
  Those skills audit the phase's whole diff, and T41–T46 will change
  `apps/lab/features/dialog/**`, `lab_intake_service.py`, the relay teardown and the docs. Running
  it now would audit a half-diff and have to be re-run. It belongs to the session that finishes
  the range. The retired-behaviour sweep's CODE half ran per task (T33's 📅, T40's «every line
  enters»); its `docs/system/**` half is the T45 list above.
- **`/mock-sync` ran PARTIALLY.** The mechanical half is green — the parity drift-lock proves every
  production `bot.<method>` call is routed, and the coverage table is synced (it was three phases
  stale: it named neither `sendRichMessage` nor the four T29 membership methods). What was NOT
  done: a full context7 sweep of aiogram 3.30's type surface against `UpdateBuilder`/`ChatState`.
  T9 did the 3.30 bump and its parity work; a fresh sweep is a Post-work-scale job.
- **T20 probe 5 is still BLOCKED and probe 6 still DEFERRED** (unchanged from E2): join-by-link
  needs a SECOND human account; reaction mirroring now HAS a mirror to exercise (T36), so probe 6
  is unblocked for the first time — it is the next live-fire candidate.
- **The PROD userbot half is still BLOCKED on the owner** (number + api pair).
- **`lab_sends.board_message_id` / `.topic_thread_id` / `snapshot.header_message_id` are still
  BACKWARDS-READ.** E3 part 1 did NOT move their readers onto `room_send_surfaces` — it ADDED
  writers (T32's per-room anchor, T33's `adopt_surfaces`). The column drop remains a LATER phase
  (`database.md` §19 two-deploy). Do not drop them.
- **`render.OPERATOR_ROOM_LANGUAGE` is NOT retired.** The hand-off's E2 residual said «T35 should
  retire it»; T35 threaded the room through the MIRROR, but the six operator-pipeline sites
  (intake service ×3, burst collector ×2, dead-letter poller ×1) still work from a `send_id` and
  still use the pin. `grep -rn OPERATOR_ROOM_LANGUAGE apps/` is the live list.
- **`LabConfig.primary_room` is NOT at zero use.** T32/T33 removed several call sites and ADDED
  two (`_post_outcome_in_every_room`'s origin, the poller's group id). Its docstring still calls
  itself transitional; shrinking it to zero is not done.
- **Selfheal observations journaled this session: 0.** Nothing tripped that was not a plan
  divergence, which the plan's own amendment channel absorbed.
- **`mypy tests/` measures 25 against its ceiling of 27** (it was 24 at E2's head; this session
  added two test files' worth and fixed the five errors it introduced, `testing.md` §28 (b)).
  The hand re-baseline `testing.md` §28 asks for is still Post-work's.

## Self-review (E3 part 1, mandatory)
- **MISSED — I did not check the mock-parity lock's trigger before writing T36's production call.**
  The plan told me it would go red at T39 and I read that as «T39 handles it», when it actually
  meant «no commit between here and T39 can be green». Caught at T36's full-suite run, cost one
  extra round-trip. Habit for part 2: before adding ANY new `bot.<method>` call, check the mock
  route exists in the same change.
- **DID TWICE:** built the same «extract the handler body into a module-level function so it can
  be tested without a container» twice — once in T35 (`mirror_room_message`) and again in T40
  (`submit_lab_dialog_line`), the second time only after `@inject` cost me five red tests. It is
  now a known shape; part 2's T41 handler deletions should assume it from the start.
- **SIMPLER:** T40 ended up as ONE line (`if not await is_direct_address(msg): return`) after I had
  already written a second predicate beside it. The plan's own wording («a reply to a bot message
  OR a direct address») invited the duplicate; reading `is_direct_address`'s body is what dissolved
  it. Read the predicate before writing its sibling.
- **TIME leak:** the nine test containers. Each one failed the same way and I fixed them in three
  passes instead of one because I did not enumerate them first (`grep -rln "LabSinkProvider()"
  tests/` would have listed all nine in one command). A new REQUEST provider is a cross-tree
  change — enumerate the containers BEFORE the first fix.

## NEXT
**Execute — E3 PART 2 (T41 → T46)** in a fresh session. Re-run **T0** at its head (the tree moved
by TEN commits) and re-read `## NOT DONE / residual` above before writing code. Then run
`dev-execute` §6's self-audit over the WHOLE `a80677832..HEAD` diff, finish the ledger's Step 6,
and only then hand off to Post-work.
Model: Opus 5, per the owner's 2026-08-06 call.

**Still the owner's, unchanged since E1:** the LIVE GATE's three items — message **608** in
`-1004349282840`, the client-update announcement, and one look at **2328** / **2329** in
`-1004395148425`.

## OUT of scope
The doctor branch (all of it) · doctor two-rooms adoption · deploy / transport migration ·
uz-translation glossary QA · identity-layer · `lab_partners.group_id` column drop
(post-big-bang) · dropping the backwards-read `lab_sends` columns · any push or merge to master
without the owner's word.
