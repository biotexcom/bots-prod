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
- [ ] **LIVE GATE — the owner accepts the fixes live.** E2 does not start before it.
- [ ] Execute E2 (T15–T31) · commit ``
- [ ] Execute E3 (T32–T46) · commit ``
- [ ] Post-work · commit ``

## E1 IS COMPLETE — where it landed (read this first)

| Task | State | Commit |
|---|---|---|
| T0 reconcile | DONE — no divergence | `793296992` |
| T1 №2 pending-identity banner | DONE | `8a1326806` |
| T2 №4 anketa-age line | DONE | `218779f62` |
| T3 №6 analyses reschedule reason | DONE | `2a3bd785d` |
| T4 №1 kind-safe brain photo send | DONE (plan amended — see below) | `338edf3bf` |
| T5 №9abc reply anchor + `own_batch` | DONE | `d57ce778f` |
| T6 №9d delivery album | DONE | `5ae783f89` |
| T7 №7/№7a both-copies seam | DONE (plan DoD corrected — see below) | `d60627a40` |
| T8 card-edit sweep + drift-lock | DONE (+ one estate repair) | `1f7cfb381` |
| T9 aiogram 3.30 + mock rich parity | DONE | `b05d76220` |
| T10 rich-edit LIVE probe | **RAN LIVE — PASSED on everything measurable** (see below) | — |
| T11 №5 search shows everyone, cap 10 | DONE | `fa71f3196` |
| T12 №3 the rich confrontation + brain delta | DONE (found a real predicate bug — below) | `2fc9b70d3` |
| T13 №10 the rich card | **DONE — whole**, production + tests + specs + the manager skill | `006af93fc` |
| T14 client-update acceptance | step 1 DONE (the audience, from the PROD DB) · step 3's probe POSTED LIVE · steps 2 + the per-device look are the owner's | — |

Base `ca56b476b` → HEAD `006af93fc`. Suite at HEAD: **9345 passed, 7 skipped, 1 xfailed,
0 failed** (`uv run pytest tests/`); `uv run mypy apps libs main.py` Success, **668 files**;
`mypy tests/` **24** (ceiling 27, unmoved); `uv run ruff check` clean on every touched tree.
The count fell 9354 → 9345 because T13 RETIRED tests, deliberately — see its section below.

**Nothing offline is left in E1.** What remains is the owner's: the LIVE GATE, and T14's
announcement + one look per device.

## WHAT this phase is
ONE phase for the whole backlog row. Phases 1–4 (plan T1–T14): the nine remaining live-acceptance
fixes (№8 already shipped inside lab-dob-cross-check) — three card-line deletions, the kind-safe
send seam, the code-owned reply anchors, the both-copies repaint seam, then aiogram 3.30 and the
two rich messages (the identity confrontation №3+№5 and the lab checklist card №10, the latter
gated by a live edit-survivability probe). Then a LIVE GATE. Phases 5–7 (plan T15–T46): each lab
becomes two mirrored single-language rooms with one append-only DB feed, the relay + belt +
confirm screens + topic sweep die, a reschedule reuses one card+topic, Claude does exactly two
jobs, and the SAME phase builds the owner-invoked `tooling/mcp/tg_rooms/` MCP + the 16-switch
permission set + the bot's 7 admin rights with drift-locks.

## LOCKED decisions
- Everything queue §1–§16 marks decided — never re-ask (incl. the §15 (6) trap list: rights
  matrix impossible · prod-token guardrail answered · library = PyroTGFork · join-by-link).
- The cancelled design's owner-approved calls, carried in design §2.3: Gemini 3.5 Flash
  translation behind `RoomTranslator` · rooms TABLE + FK from the feed · the roster does not pin
  a role to a room · the userbot deletes the twin itself · per-environment daemon (dev on LAB,
  prod on prod; session secrets never ride ssh) · ONE cycle phase, staged.
- Migrations land FK-correct in THREE namespaces — `call_bot/027_rooms.sql` ·
  `conduit/012_room_messages.sql` · `lab/012_room_send_surfaces.sql` (`db/migrate.py:21-30`
  order `call_bot→potential→lab→conduit→doctor` decides; fresh-DB count 56 → 59).
- Design §2.2's fix-half calls: NO code fallback for old clients (an organizational update gate
  instead) · the rich-edit probe gates №10 ONLY · no shared rich-builder module (rule of three) ·
  №9's three anchor seams · `soft_age_warning` flag stays (only the render dies) · №2's
  fold-thread deletion was conditional on a Plan re-grep — **the re-grep RAN and confirms**
  (plan C23), so the whole thread dies · fix order №7→№10 and №1→№3.
- Member tags: APPROVED; the tag language follows the ROOM; UZ chief doctor = «bosh shifokor».
  Uzbek wording is NEVER brought to the owner for veto or review — his standing order, repeated
  2026-08-06; correctness is the session's own duty.
- ONE plan for everything; the owner is told the TASK COUNT and decides any split — the session
  never splits it itself.
- **NEW at Plan (the four gaps the design left, closed in the plan's clarify log C19–C22 — do not
  re-litigate). C19 and C21 were put to the owner in chat on 2026-08-06 and he RULED on both:**
  (C19 a) the confrontation's number buttons ARE the manager's answer — a number press links that
  candidate, «✖️ Совпадений нет» refutes every listed one. Answering in WORDS keeps working; the
  buttons are the fast lane, not the only one. **OWNER-CONFIRMED.**
  (C19 b) **OWNER'S OWN ADDITION, verbatim: «она не может пропустить этот ход, Клод скажет нажми
  одну из кнопок, он умный и должен напомнить, сообщение уже висит».** So an unanswered
  confrontation BLOCKS the next turn: the producer's STATE gains an open-identity-question line
  (derived with the SAME predicate `identity_search`'s `pending` SQL uses — one source of truth),
  and while it is present the brain opens its answer by asking her to press a button and does NOT
  carry out what she asked for. His words every time — no fixed sentence and no fixed emoji in
  code. He NEVER re-posts the confrontation; the message is still hanging. This REINFORCES fix
  №2 rather than fighting it: the banner leaves the CARD, and the reminder lives in the DIALOG,
  which is exactly «он зайдёт ещё раз… он спросит», only now it cannot be walked past.
  (C20) the «Совпадает: …» line is CODE's, not the brain's — the owner's wording rule is fully
  mechanical (a key a shown photo proves prints as a bare field name; a key no photo can show
  prints as its raw value).
  (C21) the producer brain's screen-B section MUST change with the code or it double-posts —
  the brain delta ships INSIDE plan T12. `door_brain` is `closed` in the selfheal DB, but that
  door binds the SELF-REPAIR machine, not a cycle stage's own owner-approved deliverable (the
  same scope rule the breaker carries); the live precedent is `9bac8ffb3 feat(lab-dob): the brain
  delta`, plus `0551bb0f3` and `b96134d4c`. **OWNER-APPROVED 2026-08-06 («да все верно!»).**
  (C22) «one reply per file» needs BOTH halves: a code-owned default anchor AND a per-line
  `own_batch` cut in the conductor, because the conductor batches a topic's lines into ONE turn.

## SCOPE of next step
**Execute — session E1 of THREE** (the owner split it 2026-08-06; the plan is NOT split, its §6a
carries the boundaries):

| Session | Range | Tasks |
|---|---|---|
| **E1 — the next one** | T0 → T14 | 15 |
| — | **LIVE GATE** — the owner accepts the fixes live, escalations calm | — |
| E2 | T15 → T31 | 17 |
| E3 | T32 → T46 | 15 |

E1 starts with T0 (the reconcile — no code), then T1–T14, and **STOPS at the LIVE GATE**. Every
session re-runs T0 at its head and re-reads this file's `## NOT DONE / residual` first. **One
Post-work for the whole row, after E3** — the design's «seven phases» are internal stages of ONE
cycle phase.

**Session model — the OWNER's call 2026-08-06, in chat: E1/E2/E3 all on Opus 5, Post-work on
Fable.** That matches `agent-models.md`'s stage table as written.
- **DATED OVERRIDE of one rule row, by his word.** The same rule says «a stage authoring BRAIN
  wording that lands in the file verbatim → Fable», and marks that row as WINNING over every
  other. Exactly two tasks fall under it — **T12** (producer brain, screen-B delta) and **T41**
  (lab-operator brain, refusal strings). The owner put them on Opus 5 with everything else. The
  rule file is NOT edited; the plan's header carries the record, and one word flips it back.
- Consequence to carry into Execute: on Opus those two tasks lean on their brain-contract tests
  (T12 step 10, T41 test 7) — the tests, not the model, are then the only thing between a sloppy
  sentence and production.
- The plan deliberately does NOT contain the brain's final sentences — it specifies the delta's
  CONTRACT (what must be said, what must be deleted, which test pins it).

## READ-FIRST
1. `docs/development/plans/2026-08-06-lab-acceptance-queue-plan.md` — the whole plan. §0 briefing,
   §2 the API ledger (do NOT re-verify what it already proved at source), §5 the 30-row clarify
   log, §6 the graph + the per-task run/rollback norms.
2. `docs/development/plans/2026-08-06-lab-acceptance-queue-design.md` — the spec; §2.2/§2.3 are
   the decisions, §5 the risk list.
3. `docs/development/plans/2026-08-05-lab-acceptance-queue.md` — §3 is the SINGLE source of the
   accepted confrontation layout (13 cases + the wording rule), §10 of the accepted card layout,
   §13's component-fate lists (re-verify by grep, never delete by name).
4. `docs/system/apps/lab/general-board.md` + `intake.md` — the live surface being reshaped.
5. `.claude/skills/dry/cards-lab.md` + `cards-libs-telegram.md` + `cards-libs-flows.md` — the
   composed components' contracts, AND the three cards this plan REVERSES (see GOTCHAS).

## GOTCHAS
- **The bump is a BLOCKER, not a nicety.** aiogram 3.29.1 ALREADY has `Bot.send_rich_message`,
  so «it exists» proves nothing — its `InputRichMessage` carries only `html`/`markdown`, and NO
  `InputRichBlock*` class exists at all. The accepted layouts need `InputRichBlockDetails`
  (collapsed groups), `InputRichBlockPhoto` and `InputRichBlockListItem.has_checkbox`, and all
  three arrive only with 3.30 / Bot API 10.2. T12 and T13 cannot be written before T9.
- **Collapsed is `is_open=False`.** There is no `is_collapsed` field; the design's word maps to
  this. `InputRichBlockSectionHeading.size` is REQUIRED (no default). A block's `text` accepts a
  LIST mixing plain `str` and `RichText*` nodes — bold is a NODE, HTML tags render literally.
- **A rich message IS editable:** `EditMessageText.rich_message` exists (already in 3.29.1). The
  API path is real; T10's live probe answers only whether the RENDERED formatting survives ten
  edits. If it does not, №10 is DEAD by the owner's own rule and T13 is dropped — everything else
  lands unchanged (T7's seam is render-agnostic on purpose).
- **`InputRichBlockPhoto.photo` is an `InputMediaPhoto`** — a document-stored passport CANNOT ride
  it. That is why T4 (kind resolution) must land before T12, and why a candidate whose passport is
  a document simply shows no picture rather than crashing the message.
- Three dry cards CONTRADICT this plan and must be updated in the SAME commit as their component
  change (dry SKILL §1): `libs.flows.brain_reply_send`'s «NOT for: `libs.telegram.file_send`»
  verdict is REVERSED by T4 · `apps.lab.features.board.card_ops`'s Example cites
  `send_service._edit_board_card`, which T7 retires · `libs.flows.topic_turns` gains the
  `own_batch` extension point at T5. T13 adds a fourth: `libs.telegram.group_sender` gains
  `send_rich_message`.
- **`test_file_send_guard` will FIGHT you at T4 in the right way.** `libs/flows/brain_reply_send.py`
  is allowlist entry 7; removing the raw sends WITHOUT removing the entry reds
  `test_stale_allowlist_entries`. Remove both.
- The conductor BATCHES (`build_lab_batch_runner`: «one topic's buffered lines → ONE batched
  turn»), so the anchor alone does not deliver «one reply per file» — the `own_batch` cut is the
  other half, and its default `False` is what keeps the doctor byte-identical.
- **The fixes have NOT landed as of this hand-off** (re-verified this session):
  `libs/flows/brain_reply_send.py:175` still raw · `board_expanded` 9 production hits ·
  `no_writing_here` 2 · `flood_wait` 4 · `force_uz()` **31** · `_edit_board_card` 4 call sites ·
  `is_operator` 0 hits in the board handlers · `allowed_updates` 0 hits in `main.py` ·
  `setMessageReaction` 0 hits in the mock server. Every one of these is a plan RED fixture (§9).
- `TopicGroupGuard` is SHARED with the doctor — «General opens» is a per-surface FLAG threaded
  through **FOUR** construction sites (lab board `:70` + lab dialog `:53` pass False; doctor board
  `:43` + doctor dialog `:55` keep True), not the two the cancelled plan implied.
- The mock server routes NONE of `sendRichMessage` / `setMessageReaction` /
  `approve|declineChatJoinRequest` / `createChatInviteLink` / `setChatMemberTag`; the parity
  drift-lock greps production `bot.<method>(` calls, so each mock route lands with (or before) its
  production call — T9 for the rich half, T39 for the rooms half.
- `PyroTGFork` pins EXACTLY `==2.2.24` (2.1.33.6 / 2.2.19 / 2.2.20 are yanked — re-checked live
  2026-08-06); the deletion observer uses `on_raw_update` + `raw.types.UpdateDeleteChannelMessages`,
  NOT `on_deleted_messages` (the supergroup shape is unverifiable). Re-check BOTH libraries live
  again before writing the dependency lines — that is the queue's own rule.
- The daemon runs OUTSIDE the bot process — it attaches `setup_telegram_error_handler` to its OWN
  Bot or its failures are invisible.
- `channels.updatePinnedForumTopic` on General (topic 1) is UNPROVEN — the first live daemon
  probe; failure = cosmetic skip, never a bootstrap abort.
- §13's C→B order is load-bearing: unwire the lab call sites FIRST, re-run the consumer sweep,
  delete only what THEN shows zero consumers.
- The lab-dob mix-up belt survives the relay teardown; its answer seam
  (`FateHookSeams.mixup_answer`) re-wires onto the direct-post path, same `resolve_mixup_answer`
  contract.
- **Owner-supplied prerequisites.** The DEV userbot is DONE: service number +380 97 096 99 45,
  account id `7172139170`, session `/root/.tg_rooms/dev/tg_rooms_dev.session` (chmod 600, OUTSIDE
  the repo), riding pair `TELEGRAM_API_ID=34193717` by the owner's dated override (queue §15 (5a)
  — dev only; prod keeps the full separation). PROD number + prod pair are still DEFERRED
  («для прода не даю, пока») — raise as 🔴 at the T20 boundary, not before. Login lesson for
  prod's turn: a login code FORWARDED or TYPED inside any Telegram chat is voided instantly by
  Telegram (two codes died that way); the working shape is the `others/tg-rooms-login/login_dev.py`
  wait-mode — one connection holds while the owner types the code into the terminal.
- This work lives on branch `worktree-lab-two-rooms-design`; merge to master is pending the
  owner's word / the main-checkout claim clearing.

## PLAN AMENDMENTS made during E1 (all committed with their task)
1. **T4** — the DM branch could NOT call `send_as_photo_or_document` as the plan assumed: that
   function and `FileSendApi` typed the thread as a required `int`, because every consumer until
   now was a forum topic (the very reason the old allowlist entry read «the DM branch carries no
   thread id»). Reversing that verdict forces the port to aiogram's own `int | None`, so
   `libs/telegram/file_send.py`, `libs/telegram/group_sender.py` and `libs/flows/brain_dialog.py`
   are touched too, plus a FOURTH dry card. Contravariance is what forces the `GroupSender`
   widening, and it costs no guarantee — `_general_to_none` already maps the General sentinel to
   None. A NEW `PhotoLookSource` Protocol lives in `file_send.py` so `libs` never imports `apps`.
2. **T7** — the DoD demanded ZERO `edit_card_caption|post_card_photo` hits in `send_service`,
   which contradicts the plan's OWN T8 sweep table. Two writes legitimately stay: a CREATE
   (`ensure_send_surface`) and the cancel TOMBSTONE. Corrected to 4 hits (2 imports + 2 calls).
3. **T7** — `_RECREATE_DEGRADE` gained `TelegramNotFound` (aiogram makes it a SIBLING of
   `TelegramBadRequest`, not a subclass). Not mechanical, and load-bearing: T7 hands the recreate
   to `SendService`'s four tails, where it runs AFTER a committed transition.

## FINDINGS the next session must carry
- **`mypy tests/` now measures 24, not 27.** T9's `MediaUnion` fix removed three pre-existing
  errors. `testing.md` §28 asks for a hand re-baseline, but the rule states the number in its own
  PROSE too, so lowering it is a RULES edit under the full door contract (wording-reader subagent
  + own commit + journal). Left at 27 deliberately — the guard still blocks growth. **Post-work
  should re-baseline the guard and the rule's prose together.**
- **The rich-message response is NOT a mirror of what was sent.** aiogram 3.30's OUTPUT
  `RichBlockListItem` REQUIRES a `label` the INPUT item does not carry, so echoing the tree fails
  aiogram's own validation. The mock therefore answers WITHOUT `rich_message` and `ChatState`
  keeps what was sent. If T12/T13 code ever wants to read the tree back off a send, it cannot —
  read it from what you built, not from the reply.
- **One estate repair, journaled as selfheal repair 718 (`friction`, status `fixed`).** Adding a
  test file reshuffled the xdist split and four `test_board_service` cases failed together with
  «The future belongs to a different loop»: `lab_send_watchman._ANCHOR_TASKS` is module-level and
  outlives any loop, and `test_topic_icon_*` opened a topic without draining. The teardown now
  filters by running loop, the leaking test drains, and a guard test reproduces the corpse. The
  suite had been green by ORDERING, not by correctness.
- **T7's re-read is a deliberate behaviour change.** The seam reads the send row itself (as
  `_sync_card` always did) instead of trusting the caller's object, so three `test_send_service`
  mocks needed one more `repo.get` entry. Any new caller gets the freshest row for free.

## T10 — THE PROBE RAN, and what it settled

`others/t10_rich_edit_probe.py`, against REAL Telegram, 2026-08-06, into the
dev test group `-1004349282840` (the bot is admin there). A card-shaped payload
— bold counter, three collapsed groups, five native checkboxes — posted, then
**edited TEN consecutive times**, flipping a checkbox and the counter each time.

**Every edit succeeded**, and after every one the server returned the full
structure: 4 blocks, 3 details, the checkbox states exactly as sent, the bold
node intact. Nothing degraded across ten edits.

**The one anomaly, chased rather than guessed.** `is_open` never comes back in
the response. A raw-JSON dump (`others/t10_raw_dump.py`) settled which of the two
readings is true: the output tree carries NO `is_open` key at all, so the field
is **INPUT-ONLY** — Telegram accepts it and simply does not report it. Its
absence therefore proves nothing about collapse, and there is no mechanism by
which an edit could "lose" it: every repaint re-sends the whole tree, so the
preference travels with each edit.

**What is left for a human, and it is one glance.** The server cannot say how a
CLIENT paints a valid tree. The owner already accepted collapse-on-SEND live on
2026-08-04 (probes 4497–4506); what nobody has seen is collapse-after-EDIT.
**Message 608 in that test group has had ten edits applied and is still there** —
open it and confirm the three groups are still folded. If they are not, №10 dies
by his own rule and T13 is dropped; T7's seam is render-agnostic on purpose, so
nothing else moves.

## T13 — №10 shipped: the card is a rich message

`006af93fc`. The layout the owner accepted on probes 4497–4506: the passport as the
FIRST block (it renders as the message's top image), the header, the 8-cell bar with
a BOLD counter beside it, the dated state line, the manager, then three COLLAPSED
`details` groups — «Tahlillar» / «UZI» / «Anketa», no counts — of NATIVE checkboxes.
NEW `apps/lab/features/board/rich_card.py` builds the tree and calls `intake_render`'s
three zone seams rather than re-deriving a string, so the wording and zone order are
provably unchanged.

**Three things DIED, and each is a deletion the next session must not "restore".**
1. The `[📋]` toggle, its four callback actions, both handlers, both labels,
   `BoardService.toggle_list`/`toggle_topic_card`, `LabSnapshot.board_expanded` and
   `LabRepository.set_board_expanded`. The CLIENT expands a collapsed group now.
   F2-54 («a repaint must not close a list the operator opened») is answered
   structurally instead of by persisted state. `board_keyboard` is what survives them.
2. `intake_render.card_caption` with `checklist_blocks` / `panel_marks` /
   `CAPTION_BUDGET` / `_utf16_len`, plus `BoardTemplates.collected_short`. A second
   render of the same card that nothing calls is worse than none — no test could keep
   it in step with the shipped one. `test_card_caption.py` and
   `test_caption_budget_property.py` went with it; `test_card_zones.py` and the card
   half of `test_intake_render.py` were MIGRATED onto `build_rich_card`, not dropped.
3. The card's HTML boundary. `test_card_parse_mode_boundary.py` now freezes THREE
   classes (card = no parse_mode · per-file replies = HTML · operator text = plain).

`[📂 Mavzu]` therefore owns the top row alone, and the pinned TOPIC card ends up with
no keyboard at all. The card-edit seam allowlist SHRANK 3 → 2. Knowledge-sync ran with
the change rather than waiting for T45: `general-board.md`, `intake.md`,
`doctor/core.md` and the `lab-general-board` manager skill are synced to shipped code.

## T14 — the audience, and the probe that is already waiting for his eyes

**Step 1 (done, from the PRODUCTION DB, not memory).** **Eight people**, all
managers — the owner (Albert, `592879756`) plus seven trainees: Aynura `832151611` ·
Мадина `7522054697` · Sabina `8542208463` · Nigora `8600100901` · Ruxshana
`8742625139` · Zaynab `8778530878` · Sevinch `8922646511`. **No lab operators:**
`call_bot.lab_partner_operators` does not exist on prod, and neither does
`call_bot.lab_sends` — which confirms queue §11 (10), the lab surface is undeployed.
So today the rich CONFRONTATION (T12) is the only rich message a production user could
meet, and its audience is exactly those eight; the rich CARD (T13) has no production
audience at all until the lab deploys.

**Step 3, the half a session can do (done).** `others/t14_acceptance_probe.py` posts
the REAL shipped builders — `build_rich_card` and `build_identity_confrontation`, not
probe-shaped lookalikes — into the dev room. Ran 2026-08-06 into
`-1004395148425`: **card = message 2328, confrontation = message 2329**, both still
there. The per-device check is now one look, not a rebuild.

**Steps 2 + the per-device result are the owner's and cannot be faked:** announce the
client update (≥ the July-2026 generation — his own desktop showed «сообщение не
поддерживается» on 6.7.5 and rendered correctly on 7.0.8), then open messages 2328 and
2329 on at least one manager's phone and record the result here. Until that line
exists, phase 4 is NOT accepted and the LIVE GATE stays shut.

## NOT DONE / residual (mandatory)
- **The `dev-execute` §6 self-audit RAN over E1's whole diff and found nothing to change.**
  `try-except`: exactly FOUR catches were added to production, all narrow and named — the card
  recreate's `_RECREATE_DEGRADE`+asyncpg tuple, its pin arm, the keyboard strip's
  `contextlib.suppress(*_STRIP_ERRORS)`, and `confront_identity`'s `except KeyError` on its own
  args. No bare `except Exception` anywhere. `tighten-types`: ZERO `: Any`, ZERO `# type: ignore`
  and ZERO `cast(` in added production lines; the two `dict[str, Any]` are an MCP tool schema and
  its args, the shape every tool in that file already uses.
- **RETIRED-BEHAVIOUR SWEEP — ran twice (once at T12, once at T13).** Phrases swept:
  `_edit_board_card` · `pending_identity`/`PendingIdentity` · `compute_pending_identity` ·
  `line_anketa_age_unconfirmed` · «жду ответа» · «Ladder ordering» · `_LIMIT = 20` ·
  `board_expanded` · `card_caption` · `checklist_blocks` · `CAPTION_BUDGET` · `collected_short` ·
  `list_show`/`list_hide` · `LIST_SHOW`/`LIST_HIDE` · `toggle_list` · `📋` · `Ro'yxat` ·
  `expanded=`. On ADDED lines every hit is a deliberate historical reference (a docstring saying
  what a thing REPLACED, or a test asserting the phrase is ABSENT) — no prose describes the old
  world as current. **T13's own hits were all FIXED in its commit**, in code comments
  (`handlers.py`, `panels.py`, `board_service.py` ×3, `send_service.py`,
  `libs/telegram/board_card.py` ×2) and in the specs. What is left for T45 is the T1/T2/T7 set,
  no re-derivation needed:
    · `docs/system/apps/lab/general-board.md` — `_edit_board_card` (retired at T7)
    · `docs/system/apps/potential/lab-receive.md` — `pending_identity` ×2 +
      `compute_pending_identity` (all deleted at T1); it ALSO cites
      `test_unseen_and_pending.py`, which is the rename pending below
    · `docs/system/apps/potential/main-card.md` and `card-modes.md` —
      `line_anketa_age_unconfirmed` (deleted at T2)
  (`general-board.md`'s `board_expanded` rows were T13's and are already rewritten.)
- **The harden `spec-template.md` and `user-template.md` WERE invoked at T13** (read in full,
  self-review gate run) for `docs/system/apps/lab/general-board.md`,
  `docs/system/apps/lab/intake.md`, `docs/system/apps/doctor/core.md` and
  `ai/surfaces/qa-assistant/lab/skills/lab-general-board/SKILL.md`. That is a DEPARTURE from the
  plan, which parks knowledge-sync at T45: T13 deleted a whole render, and leaving four documents
  describing a card that no longer exists — through a LIVE GATE the owner is meant to accept
  against — was the worse of the two options. T45 still owns the T1/T2/T7 rows above.
- **T13's collapse-after-EDIT is still one human glance.** T10 proved the SERVER keeps the
  tree intact across ten edits and settled that `is_open` is input-only; what no probe can
  say is how a CLIENT paints it. Message 608 in `-1004349282840` has had ten edits applied
  and is still there. If its groups are NOT folded, №10 dies by the owner's own rule and
  `006af93fc` is reverted whole — T7's seam is render-agnostic on purpose, so nothing else
  moves.
- **T14's device acceptance is UNPROVEN** — it needs the owner's announcement and one look
  per device at messages 2328 / 2329 in `-1004395148425`.
- `tests/apps/potential/services/track_state/test_unseen_and_pending.py` lost its pending half at
  T1 and its NAME is now stale. Left unrenamed on purpose: `docs/system/apps/potential/lab-receive.md`
  cites the path, and T45 owns that doc row — rename both together there.
- **The PROD userbot half is BLOCKED on the owner** (number + api pair). T20's prod rows stay
  blocked; the DEV rows are runnable today.
- Three external facts remain UNVERIFIABLE until live access exists: the high-level
  `on_deleted_messages` supergroup payload (worked around via the raw update) · pin-General on
  topic 1 · every live MTProto call.
- **Spec drafting via the harden templates is NOT done** (paper-only session, no behaviour
  changed); plan T45 carries the knowledge-sync duty at Execute.
- The `tests/` mypy count is **24** against its ceiling of **27**. The ceiling was deliberately
  NOT lowered: `testing.md` §28 says re-baselining is a hand edit, and that file is a rule under
  the door contract — a rule edit for a ratchet nobody is fighting is not this phase's business.
  T46 re-measures.
- **The C19 (b) blocking rule is a BEHAVIOUR the plan specifies but nobody has seen live.** Whether
  «the brain does not carry out what she asked» reads as helpful or as stubborn is a live-acceptance
  question, and T12's tests can only prove the STATE line and the brain contract, not the feel.
  Watch it in the first live session after T12.
- Selfheal observations journaled this session: **1** — repair 680 (`dev-plan`'s File Map has no
  row routing MOCK-SERVER work to the `mock-telegram-server` skill, while `testing.md`'s
  Mock-parity rule is MANDATORY; tripped on this same phase twice now). Proposed to the owner in
  the plan §1, not applied.

## Self-review (E1, mandatory)
- **MISSED — the plan's own DoDs were wrong twice, and both times a TEST is what told me.**
  T7's «zero card writes in send_service» contradicted the plan's own T8 table two tasks later,
  and T4's «the DM branch just calls the photo-look sender» ignored that the port it calls is
  typed group-only. Habit to carry into E2/E3: before starting a task, read its DoD against the
  tasks that come AFTER it — a plan written in one pass can contradict itself across 47 tasks,
  and the §5 self-verify compares sections, not DoD-to-DoD.
- **DID TWICE:** the `_RECREATE_DEGRADE` gap and the xdist flake both cost a
  reproduce-then-diagnose round I could have skipped by reading the exception HIERARCHY first
  (`TelegramNotFound` is a sibling, not a subclass) and by checking whether the leaking test
  drained. Both were one `uv run python -c` away.
- **SIMPLER:** keeping `LabIntakeService._sync_card` as a one-line delegate instead of rewriting
  four call sites is what kept T7's diff readable AND let five existing tests prove the move was
  behaviour-preserving. The plan said «the four call sites call the seam»; the delegate is the
  same thing with one copy of the deps bundle instead of four.
- **TIME leak:** the dry symbol shards drift on every commit that shifts a documented symbol's
  LINE number, so `uv run python -m tooling.dry.symbols.build_symbols` had to run before almost
  every commit — five suite re-runs were spent discovering that rather than doing it up front.
  Next session: regenerate the shards as the last step before every commit, unconditionally.

## NEXT
**The LIVE GATE — the owner's, not a session's.** E1 is finished (T0–T14, fifteen commits,
base `ca56b476b` → HEAD `006af93fc`). No offline work remains before the gate; a session that
starts E2 without it is jumping the owner's own split.

Three things are waiting for him, all small:
1. **Collapse-after-EDIT, one glance.** Message **608** in the dev test group `-1004349282840`
   has had ten edits applied and is still there — are its three groups still folded? If they
   are NOT, №10 dies by his own rule: revert `006af93fc` whole and the card stays as it was.
   Everything else in E1 is independent of that answer (T7's seam is render-agnostic by design).
2. **T14 step 2** — announce the client update (≥ the July-2026 generation). The audience is the
   eight people listed above, and it is the whole audience: the lab surface is not on prod.
3. **T14 step 3, the human half** — open messages **2328** (the T13 card) and **2329** (the T12
   confrontation) in `-1004395148425` on at least one manager's phone and record the result in
   this file. Both were posted by the REAL production builders, so a good look accepts the code
   itself, not a mock-up.
4. **The fixes themselves, live** — the nine queue items E1 shipped.

Then **E2 (T15 → T31)** in a fresh session: re-run **T0** at its head (the tree moved by fifteen
commits) and re-read `## NOT DONE / residual` first.
Model: Opus 5, per the owner's 2026-08-06 call.

## OUT of scope
The doctor branch (all of it) · doctor two-rooms adoption · deploy / transport migration ·
uz-translation glossary QA · identity-layer · `lab_partners.group_id` column drop
(post-big-bang) · any push or merge to master without the owner's word.
