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
- [x] Execute **E1 — ALL FIFTEEN tasks** (T0–T14), one commit each. T10 ran LIVE and passed;
  T13 shipped whole (`006af93fc`); T14's mechanical half is done and both shipped renders are
  posted live in the dev room — what is left of it is the owner's announcement and one look
  per device.
- [ ] **LIVE GATE — the owner accepts the fixes live. STILL OPEN** (E2 and E3 both ran on his
  «execute the plan E<n> part» instead — see below).
- [x] Execute E2 **— ALL SEVENTEEN tasks** (T15–T31): `ab80c25c6`…`571a6ec91` (19 commits).
- [x] Execute E3 **— ALL FIFTEEN tasks** (T0 + T32→T46): `cdf996f1d`…`d3da94c9d` (17 commits,
  across a context compaction — part 1 stopped at T40 and handed off, the owner said «да
  заканчивай полностью часть 3», part 2 finished T41→T46).
- [x] **POST-MERGE FIXES, outside any stage** (2026-08-07, `86c0f8041`…`71eaa965d`, 5 commits)
  — the owner asked what E3 had left behind, the audit found real defects, and he said fix them.
  **NOBODY HAS REVIEWED THEM.** See «What landed after the merge» below; they are the part of
  the range Post-work should read hardest.
- [ ] Post-work · commit ``

**EXECUTE IS COMPLETE. All 47 plan tasks are shipped**, merged to `master` (fast-forward,
81 commits), and then FIVE more commits landed on top outside the cycle. The next stage is
Post-work.

**THE RANGE POST-WORK OWNS IS `a80677832..71eaa965d`** — E3 plus the post-merge fixes. For a
review that fans out over the whole plan it is `1b7d9d92e..71eaa965d`. Do NOT stop at
`d3da94c9d`: that was E3's tip, and the five commits after it are the least-reviewed code in
the phase.

## What landed AFTER the merge (2026-08-07) — read this hardest

Five commits made outside any cycle stage, on `master`, on the owner's word, with no plan
behind them and no reviewer after them. Each has tests and the suite is green, but «green»
here means «the author's own tests pass».

| # | commit | what |
|---|---|---|
| 1 | `86c0f8041` | A cancel now tombstones the card in EVERY room, and a closed round refuses every arrival press |
| 2 | `4fe0f9837` | Deleted what T43 orphaned: `strip_board_keyboard`, `refresh_board_keyboard`, `TopicGroupTemplates.use_buttons` |
| 3 | `2856352e4` | The delivered QUESTION and the brain's ANSWER now reach both rooms (`BotText.files`, `mirror_bot_post`, `render_translated`) |
| 4 | `77ca09535` | The confirm row appears on the card in every room, and the back-out restores every room |
| 5 | `71eaa965d` | Claude lives in the lab's OWN room, stated as a decision instead of an accident |

**What to scrutinise, in the author's own order of doubt:**
- **`mirror_bot_post` vs `post_both`** (`libs/rooms/mirror.py`). `post_both` was refactored to be
  `_post_one` + `mirror_bot_post`. The feed rows, the twin anchoring and the `bot_own`/`bot_mirror`
  split all moved with it. If that refactor is wrong, EVERY bot line in both rooms is wrong.
- **`BotText.files`** — a bot line can now carry a pack. `_post_one` posts the album, then the
  words reply to it, and returns the WORDS' id (or the first file's for a caption-less pack).
  The human mirror has the same shape beside it; check they did not drift.
- **The cancel now paints from a re-read row.** `cancel_send` gained a third `repo.get` (the seam
  re-reads). Several existing tests had to move from `return_value` to `side_effect` because of
  it — verify the production path, not just that the tests were made to pass.
- **The tombstone kept its photo.** It used to pass `photo_file_id=None`; through the seam it
  keeps the passport. Justified as «no-show never dropped it either», which is a consistency
  argument, not an owner ruling. Worth a second opinion.
- **`_round_is_closed` reads `closing_event_at`, which INCLUDES `collected`.** So an arrival
  press on a COLLECTED round is now refused too. Deliberate; say so if you disagree.
- **`FateHookSeams.answer_posted` grew a third parameter** (the posted msg ids). Lab-only, and a
  test asserts the doctor never wires it — confirm that assertion is real and not vacuous.
- **`_answer_into_other_rooms` does NOT translate**: it uses the brain's own `text_ru` from the
  FACTS line. If the brain omits `text_ru`, the Russian room gets the Uzbek text. Accepted
  degrade — check it is the right one.
- **The DI change**: the REQUEST-scope `BoardService` now takes `rooms` + `mirror`. Nine test
  containers already list `RoomsProvider()`; make sure no tenth was missed.

**What the author DELIBERATELY did not do**, so nobody re-opens it by accident:
- the «one queue per girl» refactor. It exists to route a secondary-room question to the brain,
  and the owner ruled there is no such question («они не будут к боту обращаться»). Commit 5
  states that decision in code.
- lowering the `mypy tests/` ceiling (measured 25, ceiling 27) — the shrink is tree churn.
- restamping the 25 stale dry cards whose components this phase never touched.

## Where E3 landed

| Task | State | Commit |
|---|---|---|
| T0 reconcile (E3 head) | DONE — two divergences, both scope-SHRINKING | `cdf996f1d` |
| T32 twin links | DONE (+2 amendments — the twin room had no topic card at all) | `0d98d1d99` |
| T33 reschedule reuse | DONE (+4 — 📅 took a whole thread with it) | `a53b78bf4` |
| T34 room translator | DONE | `6f4a9d7b5` |
| T35 mirror engine | DONE (+4 — `SkipHandler`, the guard, nine containers) | `bb1337290` |
| T36 edits + reactions + `allowed_updates` | DONE (+3) | `dc5bfd546` |
| T37 deletion mirroring | DONE — feed adapter + failure arm + daemon wiring | `7e105c272` |
| T38 bot texts in both rooms | DONE (+2 — `render` is a CALLABLE) | `4fd8a0351` |
| T39 mock parity | DONE — routes were there; builders and tests were not | `cc17f78da` |
| T40 narrow the brain entry | DONE (+2 — one predicate, not two) | `717be4db4` |
| T41 Claude's two jobs, direct answers | DONE (+5 — incl. the `relay_by_confirm` regression) | `5f96b25be` |
| T42 relay teardown step C (unwire) | DONE | `e29a75e52` |
| T43 sweep removal | DONE — the doctor's sweep untouched and pinned | `fb234deb5` |
| T44 consumer sweep + step B deletions | DONE | `36328270e` |
| T45 knowledge-sync | DONE (+A-E3-25 — two files the table did not list) | `773e009eb` |
| T46 green gate + §6 self-audit | DONE (+A-E3-26 — format, shards, 21 card stamps) | `d3da94c9d` |

Base `a80677832` → HEAD `d3da94c9d`. **Suite: 9711 passed, 7 skipped, 1 xfailed, 0 failed**
(`uv run pytest tests/`, 39.77s) · `uv run mypy apps libs main.py` **Success, 681 files** ·
`mypy tests/` **25** (ceiling 27) · `uv run pytest tests/tooling/dry -q` **196 passed** ·
`uv run pytest tests/test_rule_guards_drift.py -q` **13 passed** · `ruff check` clean on every
touched tree.

**THE LIVE GATE IS STILL OPEN.** The owner said «execute the plan E3 part», which is his word to
START, not a report that the gate passed. Its three waiting items are unchanged and still his:
message **608** in `-1004349282840` (are the three groups still folded after ten edits?), the
client-update announcement, and one look at messages **2328** / **2329** in `-1004395148425`.

## WHAT E3 CHANGED — the eight sentences that matter

1. **Her two cards are twins.** The board card keeps 📂 Топик; the topic card gains 🗂 Карточка,
   and — the part T30 had left undone — the topic card now EXISTS in the twin room at all.
2. **A reschedule reuses her card and her topic.** `cancel_send(reason="rescheduled")` touches no
   surface; the replacement adopts them. 📅 is retired and took the whole `cancel_reason` thread
   with it.
3. **Every human word crosses.** One handler mirrors every message into the twin room —
   translated, under the same name, in the same place, quoting the twin of what the original
   quoted — then gets out of the way with `SkipHandler`. Edits, reactions and deletions cross too.
4. **The bot's own words cross.** `post_both` posts one line into every room; a bilingual template
   re-renders per language, a Claude sentence is translated, and the mirror never learns which.
5. **Only a line addressed to him wakes Claude.** Two people arranging a courier no longer wake
   the brain twice — and the line still reached the other room, because the mirror ran first.
6. **The confirm screen is gone.** An operator pressing ✅ on his OWN words was a button between
   the room and the manager that added nothing. The answer posts directly; the sink write that
   lights the manager's badge moved from the press to the moment the answer is POSTED.
7. **The relay-duty belt is gone.** Its premise was «the answer never leaves this room»; with two
   rooms the manager READS the Russian one, and an answer leaves by being said.
8. **Topics accumulate.** The 12h/5h/48h sweep is deleted. A topic is not scratch paper — it IS
   the conversation the pair of rooms exists to keep.

## E3's REAL FINDINGS — what no reading of the plan would have produced

- **The twin room's topic had NO card.** T30 opened her topic in every room but pinned ONE anchor,
  into the primary. The twin room's topic stood empty — and an empty topic has nowhere to carry
  T32's 🗂 button. `ensure_topic_anchor` loops rooms now, idempotent per (send, room).
- **The mirror handler would have switched off the board and the dialog.** aiogram stops
  propagation on the first matching handler. A mirror that ran first (it must) and returned
  normally would have consumed every line in the room. `raise SkipHandler` is what keeps the file
  intake and the brain entry alive — and it is the reason T40's narrowing is safe.
- **T41 broke the seatbelt it was not touching.** `SelfReportCheck.relay_by_confirm` discharged
  `travels_out` by reading `[[CONFIRM]]` — the marker T41 deleted from the brain. Every CORRECT
  reply would have been blocked. Renamed `relay_by_reply` with a new `_is_silent_pass` that reads
  both shapes of silence (an explicit `[[SILENT:]]` line, and an empty body once markers are
  stripped). A check that reads a marker is coupled to the brain that emits it (A-E3-23).
- **Deleting the confirm nearly deleted the manager's badge.** The ✅ press was the ONLY writer of
  the lab sink event. It moved to `FateHookSeams.answer_posted`, dispatched BEFORE any repo touch,
  so the manager learns of the answer even when the analytics path fails.
- **`observer_proposals.py` crossed the 1000-line cap** while T41 was adding a seam to it.
  Extracted `libs/flows/fate_seams.py` (968 left) rather than suppressing the ratchet (A-E3-20).
- **dishka validates the WHOLE graph at container build.** `LabProvider.room_mirror` composes
  `RoomFeed` + `GeminiTranslator`, so NINE test containers went red at once — `libs/providers/`
  never auto-registers (DI §6). A new REQUEST provider is a cross-tree change, not a local one.
- **A `TYPE_CHECKING` import is invisible to `@inject`.** `from __future__ import annotations`
  makes the annotation a string dishka resolves at CALL time → NameError in nine E2E tests.
- **The mock parity lock fires the moment a production call exists.** T36's reaction arm turned it
  red three tasks before T39 was due; the GREEN half had to land in the same commit — a green
  suite outranks the plan's task order (A-E3-11).
- **`jsonb_set` refuses a scalar.** The test pool carries the production JSON codec, so a Python
  `str` parameter is encoded as a JSON *string*. A jsonb literal in the test SQL, not a parameter.
- **Three dry cards were lying and no symbol check could see it** (T46). `claim_guard` denied the
  lab wires a self-check; `group_sender` was missing `set_message_reaction`; `observer_proposals`
  still claimed `FateHookSeams`. Every NAME they cite still exists — only the PROSE was wrong,
  which is exactly the gap the retired-behaviour sweep exists for.

## PLAN AMENDMENTS made during E3 (all committed with their task)

Twenty-six, `A-E3-1`…`A-E3-26`, each written into the plan's own task body before or with its
code and named in its commit. The six with the widest blast radius:
1. **A-E3-1 (T32)** — `ensure_topic_anchor` loops the lab's rooms; `post_topic_anchor` takes a
   `RoomRef` instead of the whole `LabConfig`. Only the primary room writes the backwards-read
   `snapshot.header_message_id`.
2. **A-E3-2 (T32)** — the card-sync seam paints BOARD before TOPIC, so a re-posted board card is
   rewritten into the topic's 🗂 link in the same operation.
3. **A-E3-4/5 (T33)** — retiring 📅 deleted `LabRepository.cancel_reason`, the `cancel_reason`
   parameter on `status_glyph` / `topic_title` / `_rename_topic`, its guard test and the four
   transient-delete cases. `_rename_topic` loops rooms now.
4. **A-E3-14 (T38)** — the outcome reply takes a COMPOSE CALLABLE, not a rendered string; every
   room re-renders the bilingual template under its own `force_lang`.
5. **A-E3-20 (T41)** — `FateHookSeams` + its two dispatchers moved to `libs/flows/fate_seams.py`.
6. **A-E3-23 (T41)** — `relay_by_confirm` → `relay_by_reply` + `_is_silent_pass` (above).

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
- The Plan's C19–C30 clarify rows are decided and were shipped at E1/E2 — do not re-litigate.
- **E3's own:** «a line only enters the conductor when it is ADDRESSED to the bot» uses
  `is_direct_address` — the SAME predicate the doctor surface flushes on. There is no second
  definition of «addressed» anywhere, and there must not be one (A-E3-16).
- **E3's own:** a surface discharges `travels_out` ONE way — `relay_tools` (the doctor calls a
  tool) or `relay_by_reply` (the lab's reply IS the outgoing message). `__post_init__` refuses
  the pair; a third surface must pick one (A-E3-23).

## SCOPE of next step
**Post-work.** Nothing is left to build. Invoke `dev-post-work` and run its chain over the range
**`a80677832..71eaa965d`** — E3's fifteen tasks AND the five post-merge fixes above (47 tasks
across three Execute sessions; E1 `1b7d9d92e`, E2 `a80677832`, E3 `d3da94c9d`, post-merge
`71eaa965d`). The owner asked for this explicitly: «хочу чтобы чистая сессия пост-ворк это всё
проверила — она проверит и эти правки тоже». Concretely, Post-work owns:
- the reviewer fan-out (bug-hunting review of the whole diff — explicitly NOT an Execute step);
- `/lint` → `/test-quality` → `/audit`, which Execute's §6 self-audit is meant to have made
  CONFIRM rather than repair;
- the `mypy tests/` ceiling re-baseline decision (measured 25, ceiling 27 — Execute deliberately
  did NOT lower it, see the ledger's Step 7);
- deleting the plan + this hand-off + the backlog row, and deleting the design (this is its LAST
  phase), then seeding whatever comes next;
- the merge question: this work lives on `worktree-lab-two-rooms-design` and merging to `master`
  is the OWNER's word plus the main-checkout claim clearing.

## READ-FIRST
1. `docs/development/ledger.md` — E3's step ledger, its seven look-backs and its `## NOT DONE`.
   Step 6 records the self-audit's outcome and the retired-behaviour sweep's phrase list.
2. `docs/development/plans/2026-08-06-lab-acceptance-queue-plan.md` — the **A-E3-1…A-E3-26**
   amendment blocks inside T32–T46 say what the tree actually looks like now, task by task.
3. `docs/system/apps/lab/general-board.md` + NEW `docs/system/libs/rooms.md` + NEW
   `docs/system/tooling/tg-rooms-mcp.md` — the shipped behaviour, synced at T45. If a reviewer
   disagrees with the code, one of these two is wrong and the disagreement is the finding.
4. `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §11 (10) — why nothing routes in
   dev until `bootstrap_lab` has run once per lab.
5. `.claude/skills/dry/cards-libs-rooms.md` + `cards-lab.md` — the components E3 added.

## GOTCHAS
- **`SkipHandler` is load-bearing.** The mirror router is PRIORITY 0 and matches every message. If
  anything makes its handler return normally instead of raising, the board's file intake and the
  dialog's brain entry both go silent with no error anywhere.
  `tests/apps/lab/features/rooms/test_mirror_handler.py` pins the raise.
- **`allowed_updates` REPLACES Telegram's default.** `tests/test_allowed_updates_drift.py` is the
  only thing between a refactor and a dead surface: an update type Telegram is not asked for never
  arrives, and nothing logs an error.
- **The doctor shares `run_turn_with_confirm_lift`, `TopicGroupGuard`, `TopicService.sweep`,
  `claim_guard`'s sibling arms and the `doctor-topic-sweep` job.** E3 deleted the LAB's callers of
  three of those and pinned the doctor's halves alive (`tests/apps/lab/test_sweep_is_gone.py`,
  `test_relay_is_gone.py`). A reviewer reading «the sweep is gone» must read those two tests too.
- **`_post_outcome_reply` and `post_notice` take a CALLABLE now**, not a string. Any new caller
  passes `Templates.x` (the bound method), never `Templates.x()`.
- **`SendService` no longer takes `bot=`** and `LabIntakeService` takes `mirror=`. Both are
  constructed in `apps/lab/providers/lab.py` (twice — the REQUEST provider and the watchman's
  inline APP graph) and in `apps/lab/providers/intake.py`.
- **Nine test containers list `RoomsProvider()` + `LlmUsageProvider()`.** A tenth container built
  anywhere in `tests/` that resolves the lab graph needs both, or dishka fails the whole build.
- **The fixes/rooms surfaces are STILL undeployed** (queue §11 (10)) — the lab routes nothing until
  `call_bot.rooms` has rows. Dev needs `bootstrap_lab` run once per lab, or the room INSERTs the
  scenario conftests do.
- `PyroTGFork` pins EXACTLY `==2.2.24`; the deletion observer uses `on_raw_update` +
  `raw.types.UpdateDeleteChannelMessages` (WIRED at T37).
- The daemon runs OUTSIDE the bot process — it attaches `setup_telegram_error_handler` to its OWN
  Bot and opens its OWN 1–2 connection pool from `TG_ROOMS_DSN`.
- **Owner-supplied prerequisites.** The DEV userbot is DONE: service number +380 97 096 99 45,
  account id `7172139170`, session `/root/.tg_rooms/dev/tg_rooms_dev.session` (chmod 600, OUTSIDE
  the repo). PROD number + prod pair are still DEFERRED («для прода не даю, пока»).

## NOT DONE / residual (mandatory)

- **The five post-merge fixes are UNREVIEWED** (the block above). They were written and tested
  by the same session, outside any stage, with no plan behind them. The suite is green; nobody
  independent has read the code. This is the single largest open item.
- **Nothing shipped today was exercised against real Telegram.** Every claim about the two rooms
  — the cancel reaching both, the question and the answer crossing, the confirm row appearing in
  the twin — rests on tests with a mocked Bot. Live-fire is still owed.
- **The LIVE GATE is unpassed** (above) — the owner's, not a session's. Post-work must not treat
  any of the fix half as accepted-in-production because of it.
- **T20 probe 5 is BLOCKED, probe 6 UNBLOCKED but not run.** Join-by-link needs a SECOND human
  account (the dev userbot is the room's creator and cannot request to join its own group).
  Reaction mirroring now HAS a mirror to exercise (T36) — the next live-fire candidate.
- **The PROD userbot half is BLOCKED on the owner** (number + api pair).
- **`lab_sends.board_message_id` / `.topic_thread_id` / `snapshot.header_message_id` are still
  BACKWARDS-READ.** E3 ADDED writers (T32's per-room anchor, T33's `adopt_surfaces`) but moved no
  readers onto `room_send_surfaces`. The column drop is a LATER phase (`database.md` §19, two
  deploys). Do not drop them.
- **`render.OPERATOR_ROOM_LANGUAGE` is NOT retired.** Six operator-pipeline sites (intake service
  ×3, burst collector ×2, dead-letter poller ×1) still work from a `send_id` and still use the
  pin. `grep -rn OPERATOR_ROOM_LANGUAGE apps/` is the live list.
- **`LabConfig.primary_room` is NOT at zero use.** Its docstring still calls itself transitional.
- **`TopicGroupTemplates.use_buttons` is now DEAD** — no consumer in `apps/` or `libs/` since the
  lab's General opened at T27 (only its own bilingual test references it). Not deleted: outside
  this phase's scope, belongs in the selfheal queue.
- **`tooling/mcp/tg_rooms` has no dry card** though the plan's BUILT-NEW list names it. Its SPEC
  is written (`docs/system/tooling/tg-rooms-mcp.md`); the card is skipped because the catalog
  indexes reusable `apps/`+`libs/` components and has no `tooling/` card anywhere — adding the
  first one is a catalog-scope decision, not a phase deliverable.
- **25 dry cards read STALE** (down from 30 at T46's start). All belong to components E3 never
  touched; restamping without re-reading is the one thing the stamp exists to prevent.
- **31 tree-wide files remain unformatted by `ruff format`; 30 ruff findings remain.** All in
  files outside this phase's diff, left alone on purpose.
- **`mypy tests/` measures 25 against its ceiling of 27.** Execute did NOT lower it — the shrink
  is tree churn, not a fix of this phase (`testing.md` §28 permits the re-baseline only in the
  same commit as the fix). Post-work's call.
- **`/mock-sync` ran PARTIALLY.** The mechanical half is green — the parity drift-lock proves
  every production `bot.<method>` call is routed, and the coverage table is synced. NOT done: a
  full context7 sweep of aiogram 3.30's type surface against `UpdateBuilder`/`ChatState`.
- **Selfheal observations journaled across E3: 0.** Nothing tripped that was not a plan
  divergence, which the plan's own amendment channel absorbed. Two candidates were surfaced to
  the owner in chat instead (the dead `use_buttons`, the `tooling/` card-scope question).

## Self-review (E3, mandatory)
- **MISSED — I did not check the mock-parity lock's trigger before writing T36's production call.**
  The plan said it would go red at T39 and I read that as «T39 handles it», when it meant «no
  commit between here and T39 can be green». Habit earned: before adding ANY new `bot.<method>`
  call, check the mock route exists in the same change.
- **MISSED, and worse — I did not grep the CONSUMERS of a marker before deleting it.** T41 removed
  `[[CONFIRM]]` from the lab brain and `claim_guard` was still reading it; the suite caught it,
  not me. A marker is an interface between two artifacts, and deleting one half needs the same
  consumer grep a symbol deletion gets.
- **DID TWICE:** built the same «extract the handler body into a module-level function so it can
  be tested without a container» twice (T35's `mirror_room_message`, T40's `submit_lab_dialog_line`
  after `@inject` cost five red tests). It is now a known shape.
- **SIMPLER:** T40 ended as ONE line (`if not await is_direct_address(msg): return`) after I had
  written a second predicate beside it. Read the predicate before writing its sibling.
- **TIME leak, twice over:** (a) the nine test containers — three fix passes instead of one,
  because I did not enumerate them first (`grep -rln "LabSinkProvider()" tests/` lists all nine);
  (b) `git add X && git commit …` in ONE Bash call, which the ledger-gate hook evaluates BEFORE it
  runs, so it reads the stale staged copy and blocks. `git add` must be its own call — I
  rediscovered this three times before writing it down.

## NEXT
**Post-work** — invoke `dev-post-work`, in a FRESH `/clear`'d session (the owner's explicit ask:
he wants a clean session to check all of it, the post-merge fixes included). Model: Fable +
ultracode (writer ≠ reviewer, `agent-models.md`'s stage table). Range
**`a80677832..71eaa965d`**, or `1b7d9d92e..71eaa965d` if the review fans out over all 47 tasks.
Start with «What landed AFTER the merge» above — it is the least-reviewed code in the phase.

**Still the owner's, unchanged since E1:** the LIVE GATE's three items — message **608** in
`-1004349282840`, the client-update announcement, and one look at **2328** / **2329** in
`-1004395148425`.

## OUT of scope
The doctor branch (all of it) · doctor two-rooms adoption · deploy / transport migration ·
uz-translation glossary QA · identity-layer · `lab_partners.group_id` column drop
(post-big-bang) · dropping the backwards-read `lab_sends` columns · any push or merge to master
without the owner's word.
