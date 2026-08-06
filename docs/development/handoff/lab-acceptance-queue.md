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
- [ ] **LIVE GATE — the owner accepts the fixes live. STILL OPEN** (E2 ran on his
  «execute the plan E2 part» instead — see below).
- [x] Execute E2 **— ALL SEVENTEEN tasks done** (T15–T31), one commit each, plus the T0
  reconcile at the head and one self-audit at the tail: `ab80c25c6`…`571a6ec91` (19 commits).
- [ ] Execute E3 (T32–T46) · commit ``
- [ ] Post-work · commit ``

## E2 IS COMPLETE — where it landed (read this FIRST)

| Task | State | Commit |
|---|---|---|
| T0 reconcile (E2 head) | DONE — **five divergences**, all folded into the plan | `ab80c25c6` |
| T15 room permissions | DONE — 16 + 17 switches, all named | `cdf173f74` |
| T16 pyrotgfork pin | DONE — PyPI re-checked live; found the pin call is on `messages`, not `channels` | `982f42baf` |
| T17 userbot daemon | DONE (+ an 8th file the plan never named — below) | `c4b3d53ed` |
| T18 tg_rooms MCP | DONE (+ four amendments — below) | `aad1b5f59` |
| T19 deployment units | DONE — journald, not `max-size` (below) | `18e91e9d5` |
| T20 LIVE-FIRE probes | **RAN — 4 pass, 1 blocked, 1 deferred; TWO REAL DEFECTS found** | `32afede8f` |
| T21 mig 027 rooms | DONE | `c4756a639` |
| T22 mig conduit/012 feed | DONE | `5d691429c` |
| T23 mig lab/012 surfaces | DONE — fresh-DB 59 | `4810fa23a` |
| T24 registry rework | DONE — the widest blast radius, 53 readers repointed | `a56e130e2` |
| T25 room roster | DONE — one UNION ALL over four professions | `6bb155677` |
| T26 arrival operator gate | DONE — all FOUR presses, not two | `388063f30` |
| T27 General opens | DONE — **the plan's deletion would have broken the doctor** | `eb4133259` |
| T28 per-room language | DONE — `force_uz` is at ZERO production hits | `df9aaf277` |
| T29 join + tags | DONE (+ four mock routes pulled forward from T39) | `20d08a52a` |
| T30 surfaces per room | DONE — **caught a duplicate-card bug for every pre-migration send** | `e99df7ad3` |
| T31 N-copies seam | DONE — the ONE seam generalised, never a second | `f4f6a7dd8` |
| self-audit | DONE | `571a6ec91` |

Base `1b7d9d92e` → HEAD `571a6ec91`. Suite at HEAD: **9653 passed, 7 skipped, 1 xfailed,
0 failed**; `uv run mypy apps libs main.py` Success, **679 files**; `mypy tests/` **24**
(ceiling 27, unmoved); `uv run ruff check` clean on every touched tree.

**THE LIVE GATE IS STILL OPEN.** The owner said «execute the plan E2 part», which is his word to
start, not a report that the gate passed. Its three waiting items are unchanged and still his:
message **608** in `-1004349282840` (are the three groups still folded after ten edits?), the
client-update announcement, and one look at messages **2328** / **2329** in `-1004395148425`.

## WHAT E2 CHANGED — the four sentences that matter

1. **Rooms exist as data.** Three migrations in three namespaces; the fresh-DB count moved
   56 → 57 → 58 → 59, one per task, so every commit is green on its own.
2. **A lab is a PAIR of rooms.** `LabConfig.rooms` replaced `group_id`; a lab with NO room rows
   is ABSENT from the registry rather than roomless — an unbound bot routes nothing, exactly as
   an empty registry always behaved. **Consequence for dev: the lab surface stays dark until
   `call_bot.rooms` has rows for it** (the MCP's `bootstrap_lab` writes them).
3. **A send's card and topic exist in EVERY room**, idempotent per (send, room), and ONE seam
   repaints all of them, each in its own language.
4. **The estate tooling is built and partly proven live**: daemon, MCP, both units, six probes.

## E2's REAL FINDINGS — the ones no offline test could have produced

- **The room silently banned every media kind.** `setChatPermissions` returned success and
  `getChat` then read photos/videos/documents/audios/voices/round-videos back as **False**.
  pyrogram writes MTProto's LEGACY umbrella `send_media` from `can_send_media_messages`, which
  aiogram DROPPED when Bot API split media into six kinds — so it arrived as `None`, and
  «unknown» writes as «banned», overriding the six granular flags sent beside it. A room that
  cannot carry a photo is a room the lab surface cannot use at all. Fixed by deriving the
  umbrella; `tests/tooling/mcp/tg_rooms/test_permission_translation.py` holds it offline now.
- **`promote_bot` cannot take a bot ID.** `PEER_ID_INVALID`: a fresh MTProto session holds no
  access hash for a user it has never seen, and a non-member cannot be promoted. It takes a
  `@username`, adds the bot, then promotes.
- **General IS pinnable.** `messages.updatePinnedForumTopic` on topic 1 succeeded — the design's
  «unproven, cosmetic skip if refused» risk is closed. The refusal arm stays as a belt.
- **A duplicate card for every existing send.** T30's loop keys idempotency on
  `room_send_surfaces`, and every send created before mig lab/012 has NO such row — the next
  watchman sweep would have posted a SECOND card into the primary room for each of them. The
  primary room's `lab_sends.board_message_id` is read as its surface; a test holds it.
- **T27's instruction would have broken the doctor.** «Delete `no_writing_here` + `flood_wait`»
  — both have live DOCTOR consumers the plan never named. Neither template was deleted; the LAB's
  reach to them died instead.
- **T28 introduced a bug that T30 caught.** The `language` parameter on `build_rich_card` /
  `sync_card_copies` was given a DEFAULT, which silently overruled the room a copy was being
  painted into: both of a lab's rooms came out in the same language. It is now
  None-means-keep-the-caller's, with two tests on it.

## PLAN AMENDMENTS made during E2 (all committed with their task)

1. **T16** — the forum pin is `raw.functions.MESSAGES.UpdatePinnedForumTopic(peer, topic_id,
   pinned)`. It is NOT on `channels`, where the plan and T20's probe row named it. The smoke test
   asserts both halves. `ToggleForum.tabs` is REQUIRED in this fork.
2. **T17** — an EIGHTH file, `daemon/userbot.py`: the plan named the port and the fake but never
   the concrete adapter, without which T20 could not run at all. It restates no policy — it reads
   T15's constants field-by-field into pyrogram's identically-named models.
3. **T18** — four. An eighth daemon verb `list_members` (the Bot API cannot enumerate a
   supergroup, so the seven-verb table could not serve `sync_group_members`, which the plan itself
   specifies); the prod remote command is CONFIGURED, not a container name this repo cannot
   verify; the seeder exclusion was ADDED (`tooling/mcp` joins `tooling/selfheal` —
   verify-the-verifier); `mcp>=1.28` became an explicit dependency.
4. **T19** — rotation is journald's. All five prod services log to journald with a tag;
   `max-size`/`max-file` are `json-file` options journald ignores, so the plan's shape would have
   made this the ONE service journald never rotates.
5. **T27** — neither template is deleted (above), and the lab's `TelegramRetryAfter` catch moved
   to T30, which deletes the handler it lives in. The flag is REQUIRED with no default.
6. **T28** — 28 sites, not 31, and `force_uz` is GONE rather than justified: the pin became the
   named `render.OPERATOR_ROOM_LANGUAGE` with a stated lifetime (E3 T35).
7. **T29** — the four mock routes landed HERE, not at T39. Production calls the Bot API methods
   by NAME rather than through aiogram's `event.approve()` shortcut, because the shortcut resolves
   through `bot(method)` and hides the call from the parity drift-lock.
8. **T30** — `SurfaceDeps` bundles the three optional collaborators; `rooms` would have been the
   ninth constructor argument, and the house cap says a bundle, never a suppression. The plan
   never named this shape.

## E1 — where it landed (kept for reference)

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
**Execute — session E3 of THREE** (the owner split it 2026-08-06; the plan is NOT split, its §6a
carries the boundaries):

| Session | Range | Tasks |
|---|---|---|
| E1 — DONE | T0 → T14 | 15 |
| — | **LIVE GATE** — still OPEN, still the owner's | — |
| E2 — DONE | T15 → T31 | 17 |
| **E3 — the next one** | T32 → T46 | 15 |

E3 starts with **T0 again** (the tree moved by nineteen commits) and re-reads this file's
`## NOT DONE / residual` before writing code. **One Post-work for the whole row, after E3** — the
design's «seven phases» are internal stages of ONE cycle phase.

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

**From E2 — read these before writing any E3 code.**
- **T20 probe 5 is BLOCKED and probe 6 is DEFERRED.** Join-by-link needs a SECOND human account:
  the dev userbot is the room's creator and cannot request to join its own group. Reaction
  mirroring has no mirror to exercise until T35 — running it in E2 could only have tested a fake.
  T20's table in the plan carries both outcomes.
- **The PROD userbot half is still BLOCKED on the owner** (number + api pair). Everything E2
  built is dev-runnable today; `ops_prod.py` additionally needs `TG_ROOMS_PROD_REMOTE_CMD`, which
  is deliberately configuration rather than a container name this repo cannot verify.
- **The lab surface routes NOTHING until `call_bot.rooms` has rows.** T24 made a roomless lab
  absent from the registry. Dev needs `bootstrap_lab` run once per lab, or the four test-shaped
  room INSERTs the scenario conftests do. This is intended (queue §11 (10): the lab is
  undeployed) but it WILL look like «the lab broke» to anyone who starts the bot without it.
- **`lab_sends.board_message_id` / `.topic_thread_id` and `snapshot.header_message_id` are now
  BACKWARDS-READ.** T30 writes the primary room's ids to them so every not-yet-migrated consumer
  keeps working; **E3's teardown owns moving those readers onto `room_send_surfaces`**, and the
  column drop is a LATER phase (`database.md` §19 two-deploy). Do not drop them in E3.
- **`render.OPERATOR_ROOM_LANGUAGE` is a NAMED transitional constant with a stated end.** Six
  operator-pipeline sites use it (intake service ×3, burst collector ×2, dead-letter poller ×1);
  they work from a `send_id` and would each need a DB read to learn their lab. **T35 threads the
  room through the mirror and should retire it.**
- **`LabConfig.primary_room` is transitional too.** T30 replaced the call sites that meant «the
  lab's one group» with real loops, but the property remains for the sites that still resolve a
  single room. Its docstring says so; E3's teardown should shrink its use to zero.
- **`_NoRoomSurfaces` / `NoRoomSurfaces` is the pre-rooms stand-in** in
  `apps/lab/repositories/lab_rooms_repo.py`. It exists so a light unit test need not build a
  database. Every service that has a real repository is wired with it in the providers.
- **Selfheal observations journaled this session: 0.** Nothing tripped that was not a plan
  divergence (which the plan's own amendment channel absorbed).
- **`mypy tests/` measures 24 against its ceiling of 27**, unchanged from E1. `testing.md` §28's
  hand re-baseline is still Post-work's (T46 re-measures).
- **Knowledge-sync did NOT run in E2, deliberately.** Plan T45 owns it for this row; E2 changed
  no live user-visible behaviour (the lab surface is undeployed), and E1's departure from that was
  justified by a LIVE GATE the owner was about to look at — which does not apply here. **T45 must
  not treat E2's specs as already synced:** `docs/system/apps/lab/general-board.md` and
  `intake.md` still describe a single-group lab with a blue create-on-press 📂 button.

## Self-review (E2, mandatory)
- **MISSED — I trusted a plan instruction once and it would have broken an out-of-scope surface.**
  T27 said «delete `no_writing_here` + `flood_wait`». Both have live DOCTOR consumers. I caught it
  only because T0's re-grep counted CONSUMERS rather than confirming the symbols exist. Habit for
  E3: for every «delete X» in the plan, grep who CALLS X across all of `apps/`, not just the app
  the task names.
- **DID TWICE:** chased the same class of bug in two places — a DEFAULT value that silently
  overrules a caller. First `build_rich_card(language=...)` (T28 introduced it, T30 caught it),
  then nearly again with `TopicGroupGuard(general_is_cards_only=...)`, where I made the parameter
  REQUIRED instead. The second cost nothing because the first had just taught me.
- **SIMPLER:** generalising T7's ONE seam to N rooms instead of adding a room-aware second one is
  what kept `test_card_edit_seam_drift` a single lock. Two locks would have needed a rule about
  which one wins.
- **TIME leak:** the biggest was T24 — 53 readers and 22 construction sites repointed by hand
  before I wrote the throwaway rewriter. For T28's 28 sites I wrote the script FIRST and it took a
  quarter of the time. E3's teardown has the same shape; script it from the start.

## NEXT
**Execute E3 (T32 → T46)** in a fresh session. Re-run **T0** at its head — the tree moved by
NINETEEN commits — and re-read `## NOT DONE / residual` above before writing code.
Model: Opus 5, per the owner's 2026-08-06 call.

E3 builds the mirror (twin links, reschedule reuse, the translator, the mirror core, edits +
reactions + `allowed_updates`, deletions, bot-text twins, mock parity), then narrows the brain,
runs the teardown in the queue's load-bearing C→B order, syncs the docs and closes the green gate.

**Still the owner's, unchanged since E1:** the LIVE GATE's three items — message **608** in
`-1004349282840`, the client-update announcement, and one look at **2328** / **2329** in
`-1004395148425`.

## OUT of scope
The doctor branch (all of it) · doctor two-rooms adoption · deploy / transport migration ·
uz-translation glossary QA · identity-layer · `lab_partners.group_id` column drop
(post-big-bang) · any push or merge to master without the owner's word.
