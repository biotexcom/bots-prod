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
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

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

## NOT DONE / residual (mandatory)
- **No code was written and no test was run against new code** — Plan is a paper stage. The full
  suite was NOT re-run this session (nothing changed under `apps/`/`libs/`); the last recorded
  green is the T0 reconcile's `9261 passed, 7 skipped, 1 xfailed, 0 failed` on base `960338c24`.
  Execute's first task re-establishes it.
- **T10's rich-edit survivability is UNPROVEN** and cannot be proven offline — it needs a live dev
  chat on the bumped runtime. Until it runs, T13 is conditional.
- **T14's device acceptance is UNPROVEN** — it needs real phones.
- **The PROD userbot half is BLOCKED on the owner** (number + api pair). T20's prod rows stay
  blocked; the DEV rows are runnable today.
- Three external facts remain UNVERIFIABLE until live access exists: the high-level
  `on_deleted_messages` supergroup payload (worked around via the raw update) · pin-General on
  topic 1 · every live MTProto call.
- **Spec drafting via the harden templates is NOT done** (paper-only session, no behaviour
  changed); plan T45 carries the knowledge-sync duty at Execute.
- The `tests/` mypy ceiling (27) and the size ratchets were NOT re-measured this session — no
  code changed, so nothing could move them; T46 re-measures.
- **The C19 (b) blocking rule is a BEHAVIOUR the plan specifies but nobody has seen live.** Whether
  «the brain does not carry out what she asked» reads as helpful or as stubborn is a live-acceptance
  question, and T12's tests can only prove the STATE line and the brain contract, not the feel.
  Watch it in the first live session after T12.
- Selfheal observations journaled this session: **1** — repair 680 (`dev-plan`'s File Map has no
  row routing MOCK-SERVER work to the `mock-telegram-server` skill, while `testing.md`'s
  Mock-parity rule is MANDATORY; tripped on this same phase twice now). Proposed to the owner in
  the plan §1, not applied.

## Self-review (mandatory)
- **MISSED, then caught (twice, and both were real defects).** (1) I nearly took the design's
  «both №3 and №10 need `send_rich_message`» as the bump's justification; probing the INSTALLED
  package showed 3.29.1 already has that method, and the real blocker is the absent block model.
  Habit: when a plan's whole phase hangs on «library X supports Y», import the package and print
  the field set — a method name is not a capability. (2) The self-verify pass caught that T31's
  allowlist assertion referenced «its T13 size», which is undefined when T10's probe kills T13.
- **DID TWICE:** ran the reuse probe twice (once truncated by the duplicate-families tail, once
  for the head) — the second run was the one that mattered; piping the probe through `head` from
  the start would have cost one call, not two.
- **SIMPLER:** the design's instruction to LIFT the cancelled plan's 33 task bodies instead of
  re-deriving them is what made a 47-task plan affordable in one session. The lift is only safe
  because the amendments were folded INTO the bodies rather than left as a separate errata list —
  the exact defect the previous hand-off's own self-review warned about.
- **TIME leak:** reading ~4 200 lines of global skills is the stage's single biggest fixed cost
  and it repeats every Plan session. Nothing in this phase can fix it; it is named here as a
  standing observation, not a repair proposal.

## NEXT
Execute — invoke `dev-execute` → work the plan from T0, **stopping at the LIVE GATE after T14**.
Run T12/T41's sessions on Fable per the model split in SCOPE.

## OUT of scope
The doctor branch (all of it) · doctor two-rooms adoption · deploy / transport migration ·
uz-translation glossary QA · identity-layer · `lab_partners.group_id` column drop
(post-big-bang) · any push or merge to master without the owner's word.
