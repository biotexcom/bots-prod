# Hand-off — lab-acceptance-queue (the WHOLE row: nine fixes + two rooms + tg_rooms MCP)

**Backlog row:** `docs/development/backlog.md` → «lab — acceptance queue» (the single row).
**Design:** `docs/development/plans/2026-08-06-lab-acceptance-queue-design.md` (READ FIRST — the
full spec, seven phases) + its decisions source
`docs/development/plans/2026-08-05-lab-acceptance-queue.md` §1–§16 (the owner's verbatim rulings
— the design cites, never restates them all).
**Plan:** — not written yet (ONE plan for everything is the owner's order).

## Checklist
- [x] Design · commit `9ae607a35` — APPROVED by the owner 2026-08-06 («закрывай дизайн» in
  chat, same session; covers the design incl. the §2.2 fix calls and the §2.3 carried concept
  calls; later same-day decisions folded as §2.3 (9) + the queue's §15 (5a) DEV OVERRIDE,
  commit `94dedb48a`)
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
ONE phase for the whole backlog row (owner reopened it at Design 2026-08-06). Phases 1–4: the
nine remaining live-acceptance fixes (№8 already shipped inside lab-dob-cross-check) — card-line
deletions, the kind-safe send seam + code-owned reply anchors, the both-copies repaint seam, then
aiogram 3.30 + the rich confrontation (№3+№5) and the rich checklist card (№10, gated by a live
edit-survivability probe). LIVE GATE (queue §11 (11)). Phases 5–7: each lab becomes two mirrored
single-language rooms (translated messages, same-file_id files, replies/edits/reactions;
deletions via the per-environment PyroTGFork userbot), one append-only DB feed, the relay + belt
+ confirm screens + topic sweep die, a reschedule reuses one card+topic, Claude does exactly two
jobs, and the SAME phase builds the owner-invoked `tooling/mcp/tg_rooms/` MCP + the 16-switch
permission set + the bot's 7 admin rights with drift-locks.

## LOCKED decisions
- Everything queue §1–§16 marks decided — never re-ask (incl. the §15 (6) trap list: rights
  matrix impossible · prod-token guardrail answered · library = PyroTGFork · join-by-link).
- The cancelled design's owner-approved calls, carried in new design §2.3: Gemini 3.5 Flash
  translation behind `RoomTranslator` · rooms TABLE + FK from the feed · roster does not pin a
  role to a room · the userbot deletes the twin itself · per-environment daemon (dev on LAB,
  prod on prod; session secrets never ride ssh) · ONE cycle phase, staged.
- Plan corrections + reconcile, now design facts (§2.3 (7)): migrations land FK-correct in
  THREE namespaces — `call_bot/027_rooms.sql` · `conduit/012_room_messages.sql` ·
  `lab/012_room_send_surfaces.sql` (`db/migrate.py` order call_bot→potential→lab→conduit→doctor
  decides; fresh-DB count 56 → 59) · reaction mirror carries its own bot-actor echo guard ·
  bot-authored texts twin into both rooms · a reschedule TRANSFERS `room_send_surfaces` rows ·
  the roster union lives in `libs/rooms/roster.py` · `allowed_updates` from
  `resolve_used_update_types()`, drift-locked · twin lookup DB-only · speaker role stored at
  write time.
- Member tags: APPROVED (owner «да тоже делаем…»); tag language follows the ROOM; UZ chief
  doctor = «bosh shifokor» (the one non-verbatim word — pinned by the session itself). Uzbek
  wording is NEVER brought to the owner for veto or review — he does not read Uzbek (his
  standing order, repeated 2026-08-06); correctness is the session's own duty.
- New design's own calls (§2.2): NO code fallback for old clients (organizational update gate) ·
  the rich-edit probe gates №10 only · no shared rich-builder module (rule of three) · №9's
  three anchor seams · `soft_age_warning` flag stays (render dies) · №2's fold-thread deletion
  conditional on a Plan re-grep · fix order №7→№10 and №1→№3.
- ONE plan for everything; if large, the owner is told the TASK COUNT and decides any split —
  the session never splits it itself (owner 2026-08-06).
- Uzbek words are decided by the session, never brought to the owner (he does not speak Uzbek).

## SCOPE of next step
Plan (approval landed 2026-08-06): ONE plan implementing design §3's 25 rows across
the seven phases. Lift the cancelled plan's 33 recorded task bodies (`git show 635e7f0ef` for
part 1 incl. §1 skill audit, §2 verification ledger, §5 clarify log C1–C18, §8–§10 gates;
part 2 at the same sha's tree) with the recorded amendments instead of re-deriving; write the
fixes' tasks fresh from design §4.1–§4.4. Report the total task count to the owner.

## READ-FIRST
1. `docs/development/plans/2026-08-06-lab-acceptance-queue-design.md` — the whole spec; §2.2/§2.3
   are the decisions, §5 the risk list.
2. `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §1–§16 — the rulings; §3's
   accepted confrontation layout and §13's component-fate lists (re-verify by grep, never delete
   by name).
3. `git show 635e7f0ef:docs/development/plans/2026-08-06-lab-two-rooms-plan.md` — the cancelled
   plan: its §2 external-API ledger (aiogram field sets, setWebhook semantics, PyroTGFork,
   google-genai) and clarify log are verified material to lift.
4. `docs/system/apps/lab/general-board.md` + `intake.md` — the live surface being reshaped.
5. `.claude/skills/dry/cards-lab.md` + `cards-libs-telegram.md` + `cards-libs-flows.md` — the
   composed components' contracts.

## GOTCHAS
- Approval LANDED 2026-08-06 («закрывай дизайн») — Plan may start. The queue's decisions and
  the design's §2.2/§2.3 calls are all settled; only the EXECUTION gate remains (fixes before
  concept, queue §11 (11)).
- **The fixes have NOT landed** (T0 reconcile D1, re-verified this session:
  `brain_reply_send.py:175` still raw; `board_expanded` 9 hits; `no_writing_here` 2;
  `flood_wait` 4). Phases 5–7 stay gated behind phases 1–4 + calm live traffic.
- Migration namespaces are the trap the owner flagged: a table's FK targets decide its
  directory (`room_messages` FKs conduit-created `files` → `conduit/012`; `room_send_surfaces`
  FKs lab-created `lab_sends` → `lab/012`). The fresh-DB test
  (`tests/libs/test_migrate_fresh_db.py:77`, 56 → 59) is the proof.
- `main.py::set_webhook` passes NO `allowed_updates` today → any explicit list REPLACES
  Telegram's default set; build from `dp.resolve_used_update_types()` (router discovery
  precedes webhook setup) and drift-lock, or an unnamed update type silently kills its surface
  (`chat_join_request` is in the default set and MUST be named once explicit).
- The guard's `is_bot` branch covers `Message` only — the reaction mirror needs its own
  bot-actor drop or it loops (C4).
- `force_uz()` has **31 call sites in `apps/lab`** (8 render pins) — re-count after the fixes
  land; fix №10 rewrites the same render.
- The mock server routes NONE of `setMessageReaction` / `approve|declineChatJoinRequest` /
  `createChatInviteLink` / `setChatMemberTag`; the parity drift-lock greps production
  `bot.<method>(` calls — mock route lands with (or before) the production call.
- `SetChatMemberTag` exists in aiogram 3.29.1 already; PyroTGFork pins EXACTLY `==2.2.24`
  (2.2.19/2.2.20 yanked); deletion observer uses `on_raw_update` +
  `raw.types.UpdateDeleteChannelMessages`, NOT `on_deleted_messages` (supergroup shape
  unverifiable). Re-check both libraries LIVE at Plan before writing dependency lines.
- The daemon runs OUTSIDE the bot process — it attaches `setup_telegram_error_handler` to its
  OWN Bot or its failures are invisible.
- `channels.updatePinnedForumTopic` on General (topic 1) is UNPROVEN — first live daemon probe;
  failure = cosmetic skip, never a bootstrap abort.
- The rich-edit survivability probe (10 consecutive edits, dev chat) gates №10 ONLY; №3 is
  posted once and unaffected. Old clients (< ~July 2026) show «сообщение не поддерживается» —
  the organizational update gate (design §2.2 (1)) closes phase 4.
- §13's C→B order is load-bearing: unwire lab call sites FIRST, re-run the consumer sweep,
  delete only what THEN shows zero consumers.
- `TopicGroupGuard` is SHARED with the doctor — «General opens» is a per-surface FLAG threaded
  through FOUR construction sites (lab board+dialog False, doctor board+dialog True).
- The lab-dob mix-up belt survives the relay teardown; its answer seam
  (`FateHookSeams.mixup_answer`) re-wires onto the direct-post path, same
  `resolve_mixup_answer` contract.
- The aiogram 3.30 bump reds the §16 permission field-set drift-locks IF Telegram grew a field
  — that is the lock working; re-verify after the bump, and run `/mock-sync` in the same task.
- Owner-supplied prerequisites, state as of 2026-08-06 EOD: the DEV service number is SUPPLIED
  (+380 97 096 99 45, owner in chat); prod number + prod pair are DEFERRED (owner: «сейчас
  только для дева»). The owner believed «две пары api_id/api_hash уже есть в .env.test» — the
  file holds ONE pair (`.env.test:42-43`, `TELEGRAM_API_ID=34193717`), and it is the pair the
  local Bot API container runs on. Platform fact verified at source
  (core.telegram.org/api/obtaining_api_id): ONE api_id per phone number, no second app. The
  fork was RESOLVED by the owner the same day: the service number OWNS pair 34193717, so on
  DEV the userbot rides that pair (dated override recorded — queue §15 (5a) + design §2.3 (9),
  commit `94dedb48a`). The dev userbot SESSION is CREATED and VERIFIED (2026-08-06, same
  session): account id `7172139170`, name 'Test main', phone 380970969945; session file
  `/root/.tg_rooms/dev/tg_rooms_dev.session` (chmod 600, OUTSIDE the repo — volume-secret
  rule); a fresh-reconnect smoke printed `session reconnect OK`. The daemon's unit (plan T5
  successor) points at that workdir. Login lesson for PROD's turn: a login code FORWARDED or
  TYPED inside any Telegram chat is voided instantly by Telegram (two codes died that way);
  the working shape is the `others/tg-rooms-login/login_dev.py` wait-mode — one connection
  holds while the owner types the code into the terminal, never into Telegram.
- This work lives on branch `worktree-lab-two-rooms-design`; merge to master is pending the
  owner's word / the main-checkout claim clearing.

## NOT DONE / residual (mandatory)
- The dev userbot session is DONE (evidence in GOTCHAS above). Prod number + prod pair remain
  owner-deferred («для прода не даю, пока») — prod's login reuses the wait-mode script shape.
- **No code was written; no live probe ran.** The rich-edit survivability probe, the pin-General
  probe, toggleForum and the deletion observe remain live-fire items at their phases (the design
  deliberately defers them — they need live chats / the owner's service numbers).
- **Task count is unknown until Plan** — the owner decides any split on the reported number.
- **Spec drafting via the harden templates is NOT done** (paper-only session, no behaviour
  changed); design §4.7 row 25 carries the knowledge-sync duty at Execute.
- Three external facts remain UNVERIFIABLE until live access exists (carried from the cancelled
  plan §2): high-level `on_deleted_messages` supergroup payload (worked around via raw update) ·
  pin-General on topic 1 · every live MTProto call (needs the owner's numbers).
- Selfheal observations journaled this session: **1** — repair 644 (the queue's «No Design
  needed» phrase contradicted CLAUDE.md's mandatory cycle; phrase repaired `af907bd2f`).

## Self-review (mandatory)
- **MISSED, then caught:** the plan-body C1 said migrations `027/028/029` in `call_bot`; the
  APPENDED T0 reconcile (D2) had corrected two paths into other namespaces — reading only a
  plan's body and not its appended reconcile would have shipped the owner's flagged defect
  again. Habit: a plan with an appended reconcile block is read reconcile-FIRST.
- **DID TWICE:** greped the queue for «No Design needed» once before and once after the edit —
  the second grep was the cheap proof and is the keeper; the first was reflex.
- **SIMPLER:** phases 5–7 deliberately mirror the cancelled plan's S0–S6 so the next Plan lifts
  33 recorded task bodies — the single decision that keeps the ONE-plan order affordable.
- **TIME leak:** none material; the queue's file:line evidence (verified 2026-08-05) let every
  fix seam be re-confirmed with one grep each.

## NEXT
Plan — invoke `dev-plan` →
`docs/development/plans/2026-08-06-lab-acceptance-queue-plan.md` (ONE plan, all seven phases;
report the task count; the owner decides any split).

## OUT of scope
The doctor branch (all of it) · doctor two-rooms adoption · deploy / transport migration ·
uz-translation glossary QA · identity-layer · `lab_partners.group_id` column drop
(post-big-bang) · any push or merge to master without the owner's word.
