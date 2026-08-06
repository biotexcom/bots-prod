# Hand-off — lab-two-rooms (the two-rooms concept + tg_rooms MCP)

**Backlog row:** `docs/development/backlog.md` → «lab — acceptance queue» → the concept half of
the single row.
**Design:** `docs/development/plans/2026-08-06-lab-two-rooms-design.md` (READ FIRST — the full
spec) + its decisions source `docs/development/plans/2026-08-05-lab-acceptance-queue.md`
§11–§16 (the owner's verbatim rulings — the design cites, never restates them all).
**Plan (TWO parts, owner's ask 2026-08-06 — ~16 tasks per Execute session):**
· PART 1 — `docs/development/plans/2026-08-06-lab-two-rooms-plan.md` (the briefing for BOTH
parts + T0–T15: reconcile · daemon/MCP/permissions · the three migrations + the registry ·
access, language, join+tags)
· PART 2 — `docs/development/plans/2026-08-06-lab-two-rooms-part2-plan.md` (T16–T32: cards in
every room · the mirror · the narrowed brain · the teardown · docs + green gate). Part 2 is
tasks only and is NOT followable without part 1.

## Checklist
- [x] Design · commit `653ab36cd` — APPROVED by the owner 2026-08-06 («да» in chat, same
  session; covers the design incl. §2.1 Gemini translation and §2.3 room-by-link; member tags
  §16 (6) approved SEPARATELY the same day — see LOCKED decisions)
- [x] Plan · commit `635e7f0ef` (whole plan) + the two-part split, same day
- [ ] Execute part 1 (T0–T15) · commit ``
- [ ] Execute part 2 (T16–T32) · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Each lab becomes TWO mirrored single-language Telegram rooms (UZ: lab workers + managers; RU:
doctor/head doctor/nurses). The bot mirrors everything both ways (messages translated via Gemini
Flash, files by file_id, replies, edits, reactions; deletions via the userbot observer); one
append-only DB feed records both rooms; the relay machinery + its belt + confirm screens + the
topic sweep die; a reschedule reuses one card+topic; Claude does exactly two things (answer about
an unaccepted file as a reply to it; one second look per file on request). The SAME phase builds
the owner-invoked `tooling/mcp/tg_rooms/` on one per-environment PyroTGFork userbot (room
bootstrap, roster tools, join-by-link approval, the 16-switch permission constant + 7 bot admin
rights with drift-locks).

## LOCKED decisions
- Everything queue §11–§16 marks decided — never re-ask (the §15 (6) trap list: rights matrix
  impossible · prod-token guardrail answered · library = PyroTGFork · join-by-link).
- Design §2.1–§2.6 (the design's own calls): Gemini 3.5 Flash translation behind
  `RoomTranslator` · rooms TABLE + FK from the feed · roster does not pin a role to a room ·
  the userbot deletes the twin itself · per-environment daemon (dev on LAB, prod on prod;
  session secrets never ride ssh) · ONE cycle phase, staged S0–S6.
- Owner approval LANDED 2026-08-06 («да»): the design as a whole, incl. Gemini translation
  (§2.1) and role-not-pinned-to-room (§2.3).
- Member tags §16 (6): APPROVED same day, asked separately («да тоже делаем, на узбекском
  узбекская, на русском русская») — BUILD, and the tag language follows the ROOM (§12 (2)):
  UZ room «laborant / menejer / shifokor / hamshira», RU room «лаборант / менеджер / врач /
  главврач / медсестра».
- **NEW at Plan — the four corrections the design did not carry** (plan §5 clarify log; each is
  binding for Execute): migrations are **027/028/029**, not 024–026 (C1) · the reaction arm
  needs its OWN bot-actor echo guard (C4) · bot-authored room texts appear in BOTH rooms, with
  Claude's sentence translated for the twin (C6) · a reschedule TRANSFERS the
  `room_send_surfaces` rows to the new send in one transaction (C7).
- **NEW at Plan — the tag word the owner never said:** UZ chief doctor = «bosh shifokor»
  (C8). Everything else is his verbatim. 🟡 reported in chat for veto; a veto changes ONE
  constant + its test.

## SCOPE of next step
**Execute PART 1 only** — `2026-08-06-lab-two-rooms-plan.md`, tasks T0–T15 in its stated order:
**T0 reconcile** (mandatory — the fixes №1–№10 land first and rewrite the card seams) → S0
(T1 permissions · T2 pyrotgfork pin · T3 daemon · T4 MCP · T5 units · T6 live-fire) → S1
(T7–T10 the three migrations + the registry) → S2 (T11–T15 roster, arrival gate, General opens,
per-room language, join+tags). One commit per task, TDD per task, full `uv run pytest tests/`
before each commit. Part 2 (T16–T32) is a SEPARATE Execute session, run right after — the
surface is half migrated in between and must not sit that way for long (see GOTCHAS).

## READ-FIRST
1. `docs/development/plans/2026-08-06-lab-two-rooms-plan.md` — PART 1, the briefing for both
   parts; its §0.3 lists what to open before task 1, §4 is the norms, §5 the clarify log, §6 the
   graph + the run-command / rollback / E2E-marker / boundary-guard norms. Read it in full even
   when executing part 2 —
   `docs/development/plans/2026-08-06-lab-two-rooms-part2-plan.md` repeats none of it.
2. `docs/development/plans/2026-08-06-lab-two-rooms-design.md` — the spec the plan implements
   (§5 grill is the risk list).
3. `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §11–§16 — the owner's rulings;
   §13's component fate lists (re-verify by grep at execution time, never delete by name).
4. `docs/system/apps/lab/general-board.md` + `intake.md` — the live surface being reshaped.
5. `.claude/skills/dry/cards-lab.md` + `cards-libs-telegram.md` + `cards-libs-flows.md` — the
   composed components' contracts.

## GOTCHAS
- **The plan is in TWO parts and the halfway point is a half-migrated surface.** After part 1's
  T15 the registry knows two rooms and people can join and be answered in each room's language,
  but cards and topics still live in ONE room and nothing mirrors. That is safe only because
  nothing is deployed (the in-between states live on `master`/LAB alone — design §6). Run part 2
  right after part 1; do not park the phase in between.
- **The phase must not START before fixes №1–№10 are closed** and live traffic is calm (queue
  «Order»). The plan is written; Execute may not begin until then. **T0 is the reconcile that
  re-grounds every seam this plan names** — run it first, always.
- Migrations `call_bot/024–026` are TAKEN. Use **027/028/029** and bump
  `tests/libs/test_migrate_fresh_db.py:77` from `applied == 56` to **59**. T9's FK crosses from
  the `call_bot` namespace to `lab_sends` (namespace `lab`) — check `db/migrate.py`'s namespace
  ORDER first; the fresh-DB test is the proof, and the alternative path
  (`db/migrations/lab/012_*.sql`) is written into T9.
- `main.py::set_webhook` passes NO `allowed_updates` today → setting any list REPLACES
  Telegram's default set (verified live at core.telegram.org). Build it from
  `dp.resolve_used_update_types()` — routers ARE included before the webhook is set
  (`main.py:413` precedes `:425`) — and drift-lock it, or an unnamed update type silently kills
  its surface. `chat_join_request` is in the DEFAULT set today, so it must be NAMED once the
  list becomes explicit.
- **The design's echo argument is incomplete.** The guard's `is_bot` branch drops bot-authored
  MESSAGES; a `MessageReactionUpdated` never passes through it. The reaction arm drops updates
  whose actor is our bot, or the twin reaction loops forever (plan C4).
- `force_uz()` has **31 call sites in `apps/lab`**, not the queue's 8 (the 8 are the RENDER
  pins). Re-count at T0 — the fixes may move some.
- The mock server routes NONE of `setMessageReaction` / `approveChatJoinRequest` /
  `declineChatJoinRequest` / `createChatInviteLink` / `setChatMemberTag`. The parity drift-lock
  greps production `bot.<method>(` calls, so the mock route MUST land with (or before) the
  production call — T25 is written to go red-then-green on purpose.
- `SetChatMemberTag` DOES exist in the installed aiogram 3.29.1 (`chat_id · user_id · tag`) —
  no raw-method fallback is needed for member tags.
- PyroTGFork pins EXACTLY `==2.2.24` (2.2.19/2.2.20 were yanked). The deletion observer uses
  `on_raw_update` + `raw.types.UpdateDeleteChannelMessages` (documented field set), NOT the
  high-level `on_deleted_messages` — whose supergroup `chat` shape could not be verified at Plan.
- **The daemon runs OUTSIDE the bot process**, so nothing forwards its errors: it attaches
  `setup_telegram_error_handler` to its OWN Bot at startup (plan T3), or its failures are
  invisible.
- `channels.updatePinnedForumTopic` on General (topic 1) is UNPROVEN — the daemon's first task
  is one live probe on a dev room; failure = cosmetic skip, never a bootstrap abort.
- Fix №7/№10 land on the ONE-room world first; this phase generalizes their repaint seam to N
  copies (`room_send_surfaces`) — build the drift-lock against N from day one (grill №6).
- The lab-dob mix-up belt survives the relay teardown but its answer seam
  (`FateHookSeams.mixup_answer` via observer proposals) must be re-wired onto the direct-post
  path — same `resolve_mixup_answer` contract (design §4.6, plan T27).
- §13 (C→B) order is load-bearing: unwire lab call sites FIRST, re-run the consumer sweep,
  delete only what THEN shows zero consumers — a parallel phase can add a consumer.
- `TopicGroupGuard` is SHARED with the doctor. «General opens for talk» becomes a per-surface
  FLAG (`general_is_cards_only`), never a deletion for everyone (plan T13).
- Owner-supplied prerequisites at Execute start: two service numbers + two my.telegram.org api
  pairs + prod secret placement (design grill №11) — surface as 🔴 then, not before.

## NOT DONE / residual (mandatory)
- **No code was written this session** — Plan is a paper stage. Nothing was run against a live
  room, no migration was applied, no test was executed beyond the read-only probes listed below.
- **Three external facts are explicitly UNVERIFIABLE at Plan** and carry that flag in plan §2
  row 3: (a) the high-level `on_deleted_messages` payload shape for a supergroup — worked around
  by using the raw update instead; (b) `channels.updatePinnedForumTopic` on topic 1; (c) every
  live MTProto call, which needs the owner's service number. All three are T6's live-fire
  checklist.
- **`db/migrate.py`'s namespace ORDER was not read** — T9 carries the check and the alternative
  path instead of a decided answer. Reason: the answer changes only WHICH directory the file
  lands in, and the fresh-DB test proves it either way in seconds at Execute.
- **Spec drafting via the harden templates is NOT done** (paper-only session; no behaviour
  changed). The design §4 carries the draft content; T31 applies the templates at Execute per
  the knowledge-sync gate.
- **The plan's RED-fixture evidence is grep/read-level, not pytest-level** for the eight
  behavioural claims (plan §9): each is proven by the live code that contradicts the fixture
  (counts of 0, an unconditional `submit`, the live 📅 glyph), not by running a not-yet-written
  test. New-module ImportError cases are exempt by the gate's own rule.
- **Selfheal observations journaled this session: 0 (honest zero).** The one estate wrinkle was
  a PROPOSAL, and the owner APPROVED it the same day («допиши в таблицу»): `.claude/skills/
  dev-plan/file-map.md` now carries a `mock-telegram-server` row, shipped through the harden
  pipeline's owner-authorized path (`others/harden/marker.md` — gitignored, so the marker itself
  does not travel with the commit; its content is quoted in the commit body).
- **The two-part split was NOT re-gated end to end.** The whole-plan self-verify ran BEFORE the
  split; the split moved T16–T32 verbatim (`sed -n '996,1411p'`) and part 2 carries its own
  block certifying only what the split could break (contiguity, dependency direction, the
  half-migrated intermediate). The phase-level gates were not re-run over the two files
  separately — the text is byte-identical, so re-running them would test the same content twice.
- **This work lives on branch `worktree-lab-two-rooms-design`** (base `97683d567`), NOT on
  master — the main checkout was claimed by another live session at Design. Merge
  (fast-forward preferred) is still pending the owner's word / the claim clearing.

## Self-review (mandatory)
- **MISSED, then caught by the self-verify gate (six real defects):** (1) the daemon runs in its
  own process and would have paged nobody — `setup_telegram_error_handler` is now a T3
  requirement; (2) the design's echo claim covers `Message` only, so the reaction mirror would
  have looped (C4); (3) migrations 024–026 were already taken (C1); (4) the `force_uz()` count
  was 8 in the queue and 31 in the tree; (5) two dependency edges were missing from the graph
  (T9→T16, T7/T11→T15); (6) `mock-telegram-server` was recorded as a MISSING skill after I
  `cat`-ed the PROJECT path instead of `~/.claude/skills/`. Actionable habit from (6): an
  «artifact absent» claim is only true after checking the path the LOADER uses, not a plausible
  sibling.
- **DID TWICE:** read `libs/middleware/feature/topic_group_guard.py` twice — once for the access
  question, once for the echo question. One targeted read holding both questions would have been
  cheaper; the habit is to list the questions for a file BEFORE opening it.
- **SIMPLER:** the plan cites BEHAVIOUR + symbols instead of line numbers everywhere the fixes
  will move code — that single choice is what makes T0 a reconcile rather than a rewrite.
- **TIME leak:** two PyroTGFork documentation deep-links 404'd before the handler index
  answered. Fetch the index page first when a doc site's URL scheme is unknown.

## NEXT
Execute — invoke `dev-execute` → **part 1 first** (`2026-08-06-lab-two-rooms-plan.md`, T0→T15),
one commit per task; then a SECOND Execute session for part 2
(`2026-08-06-lab-two-rooms-part2-plan.md`, T16→T32).
**Gate:** Execute stays blocked until fixes №1–№10 are closed and live traffic is calm (queue
§11 (11)); both plan parts are complete and need nothing further.

## OUT of scope
Fixes №1–№10 (their own execution track) · the doctor branch (untouched, owner's word) · deploy
/ transport migration · member tags without the owner's §16 (6) yes (he gave it) · uz-translation
glossary QA (roadmap) · identity-layer · any push or merge to master without the owner's word.
