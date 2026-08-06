# lab-acceptance-queue — design (the WHOLE row: nine fixes + two rooms + tg_rooms MCP)

> Date: 2026-08-06 · Status: DESIGN — WRITTEN, awaiting the owner's word (chat is his channel).
> Decision source for EVERYTHING already ruled: `docs/development/plans/2026-08-05-lab-acceptance-queue.md`
> §1–§16 (cited as «queue §N»). This design re-litigates NOTHING the queue marks decided; it adds
> the design-level shape for the fixes, carries the concept half's already-approved architecture,
> and settles only the points still open.
>
> **Supersedes (owner 2026-08-06):** `2026-08-06-lab-two-rooms-design.md` + `2026-08-06-lab-two-rooms-plan.md`
> + `2026-08-06-lab-two-rooms-part2-plan.md` are CANCELLED — they covered only the concept half of
> the row. Their content is NOT lost: the design's decisions were owner-approved («да», commit
> `653ab36cd`), the plan's verification ledger + clarify log (C1–C18, commit `635e7f0ef`) and the
> T0 reconcile (`f244feba3` — the migration-namespace correction) are all FOLDED IN below and the
> files remain readable at those shas. The cycle re-runs from Design so that ONE design and ONE
> plan cover the whole backlog row, fixes included (the queue's «No Design needed» phrase
> contradicted the mandatory cycle — repaired `af907bd2f`, selfheal repair 644).
>
> Fix №8 (vision schema, strict core + free pocket) is ALREADY DONE — closed inside
> `lab-dob-cross-check` (`f235f9540`; queue §8). Nine fixes remain.

## 1. Problem

The live acceptance of 2026-08-04/05 convicted the lab/potential surface twice over.

**The nine open fixes (queue §1–§10, minus done №8).** A stored passport sent AS A FILE crashes
the identity confrontation (№1); a cancelled confrontation leaves a stale ⚠️ banner on the card
(№2); the confrontation's layout was rejected and a rich-message replacement was probed to
acceptance message-by-message (№3); the anketa-age warning line must not exist (№4); the identity
search hides candidates behind a ladder and caps at 20 (№5); reschedule reasons vanish behind the
F2-33 importance gate (№6); four send-service paths repaint only ONE of the two lab cards, so the
board and the girl's topic show different truths (№7/№7a); bot answers about files are not
anchored to their subject (№9); the 35-line checklist card with its persisted [📋 Ro'yxat] toggle
must become a rich message with collapsible groups (№10).

**The concept (queue §11–§16).** Each lab becomes TWO mirrored single-language rooms (UZ: lab
workers + managers · RU: doctor, head doctor, nurses). The bot mirrors messages (translated),
files (same file_id), replies, edits, reactions; the userbot mirrors deletions. One append-only
DB feed records both rooms. The relay machinery, its belt, the confirm screens, the topic sweep
and the reschedule's card churn die. Claude does exactly two things (answer about an unaccepted
file — as a reply to it; ONE second look per file on request) in his own words, emoji included.
The SAME phase builds the owner-invoked MCP `tooling/mcp/tg_rooms/` on ONE per-environment
PyroTGFork userbot (deletion observer + command executor), the 16-switch permission set, the
bot's 7 admin rights, and their drift-locks.

**Decision drivers:** never lose a human word (feed + capture) · the mirror must not lie (both
rooms identical in meaning) · both card copies always tell the same truth (№7's rule, later
generalized to N copies) · deterministic code owns mechanics (anchors, file kinds, routing,
permissions), brains own only words · no new load on the shared Claude Max-20x pool for
mechanical work · generic DB shapes (owner's standing instruction) · one userbot login per
environment · prod secrets never leave prod.

**Success criteria:** the nine fixes reproduce their live defects red and go green with their
drift-locks in place; the accepted confrontation and card layouts render pixel-for-word as
probed; after the concept phase a message written in either room appears translated in the other
and survives edit/delete/reaction mirroring; the DB feed reconstructs both rooms; `bootstrap_lab`
creates a working room pair with zero manual clicks except supplying titles; the relay code is
gone and the manager's card still drives send/reschedule/close/program.

**Out of scope:** the doctor branch (owner: «врача пока не трогаем» — only GENERIC shapes are
doctor-ready) · deploy (big-bang rules unchanged, F2-23 order holds) · data migration (prod never
ran the lab correspondence; dev rows drop with the code) · the doctor surface's own two-rooms
adoption · uz-translation glossary QA (roadmap) · identity-layer.

## 2. Decision

### 2.1 Shape of the work — one design, seven phases, one plan

The whole backlog row is ONE design (this file) decomposed into seven numbered phases (§3 maps
every change to its phase). The plan that follows is ONE plan for everything (owner 2026-08-06);
if it comes out large the owner is told the task count and decides any split himself. Phases 1–4
are the fixes in dependency order; a LIVE GATE separates them from phases 5–7 (queue §11 (11):
the concept must not start before the fixes are closed and live traffic is calm). Phases 5–7 are
the cancelled plan's stages S0–S6 kept intact deliberately, so the new plan can lift its 33
recorded task bodies with the recorded amendments instead of re-deriving them.

| Phase | Name | Contents (§3 rows) |
|---|---|---|
| 1 | Card-line fixes | №2 banner · №4 age line · №6 reschedule reason (rows 1–3) |
| 2 | Mechanical seams | №1 kind-safe send · №9 reply anchors + delivery album (rows 4–5) |
| 3 | Repaint seam | №7/№7a both-copies repaint + sweep + drift-lock (row 6) |
| 4 | Rich messages | aiogram 3.30 + edit-probe gate · №3+№5 confrontation · №10 card (rows 7–9) |
| — | **LIVE GATE** | fixes accepted live, escalations rare (queue §11 (11)) |
| 5 | Rooms exist (S0–S2) | daemon+MCP+permissions · 3 migrations+registry · access/language/join (rows 10–19) |
| 6 | Rooms mirror (S3–S4) | cards ×N · translator · mirror · allowed_updates+mock parity (rows 20–23) |
| 7 | Narrowing + teardown (S5–S6) | Claude's two jobs · relay/sweep teardown C→B · docs (rows 24–25) |

### 2.2 Fix-half calls settled here (the queue left each one open)

1. **Old-client fallback for rich messages (№3/№10) — NO code fallback; an organizational gate
   instead.** The Bot API exposes no client-version signal, so code cannot choose per reader; a
   dual-send (rich + plain) would double every confrontation and card forever for everyone. The
   phase therefore ships rich-only, and the plan carries an ACCEPTANCE step before phase 4
   closes: every lab operator's and manager's Telegram client is updated to ≥ the July-2026
   generation (the owner's own desktop showed «сообщение не поддерживается» on 6.7.5 and rendered
   correctly on 7.0.8 — queue §3). The audience is clinic-internal and enumerable; the owner
   announces the update, the acceptance probe confirms on real devices.
2. **The rich-edit survivability probe GATES №10, not phase 4.** One live probe (a dev chat, one
   rich card, ten consecutive `edit`s — the card repaints on every accepted file) runs FIRST in
   phase 4. If formatting does not survive, №10 is DEAD per the owner's own rule (queue §10) and
   the card stays as it is — №3 is unaffected (the confrontation is posted once, never edited),
   and №7's seam is designed to work either way (it repaints whatever render the card has).
3. **No shared rich-message helper up front.** №3's confrontation (potential DM) and №10's card
   (lab group) are structurally different messages (details-blocks-with-photos vs
   checkbox-groups); each builder stays local to its feature. Extraction waits for the rule of
   three (the dry ladder) — the third rich surface, if it comes, triggers it.
4. **№9's seam shape — anchoring is set where the message is SENT, from the source id the
   context already carries.** Three seams, enumerated: (a) the lab topic-line poster (the
   escalation/fork path) sets `reply_parameters` from `TopicLine.message_id`
   (`_FileCtx.source_message_id` already flows into it and is dropped at send time today);
   (b) the confrontation replies to the passport message that triggered it (its trigger id rides
   the flow context); (c) `libs/flows/brain_reply_send.py` already accepts `reply_parameters` —
   the brain's `[[REPLY:]]` marker stays valid as an OVERRIDE, never the only channel. The
   existing relay-duty belt arm is NOT weakened (it guards the relay until phase 7 removes the
   relay itself). Also folded in (queue §9): the lab delivery path (`board_service::_post`)
   posts files one-by-one with the text last and no album — it becomes one album pack
   (`libs.telegram.media_albums`) + the text anchored to it.
5. **№4 deletes the render, keeps the flag.** `soft_age_warning` has non-UI consumers verified
   on this tree (`apps/potential/mcp_producer_tools.py:455` — the producer brain's STATE;
   `apps/potential/services/advisor_context.py:411` — the advisor line): the flag and
   `program_age_block.py` stay; only `main_card.py`'s render branch and
   `MainCardTemplates.line_anketa_age_unconfirmed` die. The brain-facing STATE keeps naming the
   fact — the card just stops showing it (the owner ruled about the CARD).
6. **№2 deletes render AND fold thread IF the sweep confirms.** `build_pending_identity_part`
   has exactly two render call sites (`main_card.py:96`, `sub_track_b_menu.py:99`) + the
   templates; `compute_pending_identity` (`track_state/fold.py:140,224`) feeds ONLY that render
   pair per today's grep — the Plan re-greps and deletes the whole thread (templates included)
   if still true; the `identity_check_pending` EVENT and the search's `pending` flag STAY (they
   drive the in-dialog reminder — queue §2).
7. **Fix ordering is dependency-driven, not number order.** The queue's «number order» is kept
   inside each phase where it matters; the phase split exists because: №7 must land BEFORE №10
   (№10 deletes `board_expanded`, which №7's repaint currently must respect; the seam is built
   on the one-room world first — queue §10 «Do §7's both-copies repaint FIRST or together»);
   №1's kind-resolution seam must land BEFORE №3 (the rich confrontation would crash on a
   document id the same way — queue §3 (b)); the aiogram bump opens phase 4 (both №3 and №10
   need 3.30).

### 2.3 Concept-half calls — carried from the approved design, corrections folded in

Owner-approved 2026-08-06 («да», `653ab36cd`), restated as THIS design's decisions:

1. **Translation engine → Gemini 3.5 Flash** behind a narrow `RoomTranslator` Protocol (one
   impl, `GeminiTranslator`, over the existing `libs/llm/gemini` client — SDK-native retry,
   never stamina-stacked). Reason: the mirror translates EVERY room message; `claude -p` would
   drain the shared Max-20x rate limit for mechanical work. UZ output passes `guard_uzbek_latin`
   at the seam. Degrade: post the ORIGINAL untranslated + `room_mirror_untranslated` ERROR —
   never drop, never block. Accounting: `LlmPurpose.TRANSLATE` (new StrEnum member),
   `provider=GEMINI`, `surface=Surface.LAB_OPERATOR`, own `asyncio.Semaphore(4)`.
2. **Rooms are a TABLE; the feed points AT it (FK)** — `room_id bigint REFERENCES rooms(id)`,
   never a parallel text enum (queue §12 (9) settled). `place` stays text typed as `Literal`
   (`brain_dialogs` precedent).
3. **The roster does not pin a role to a room.** Every allowed person is approvable in EITHER
   room; they join by whichever link they use; the mirror posts to the OTHER room regardless of
   membership. No code knows «which room a role belongs to».
4. **Deletions are mirrored BY THE USERBOT itself** (it observed the deletion; it deletes the
   twin via its own creator rights and stamps the feed). No IPC hop to the bot just to press
   delete; MTProto admin deletion has no 48 h ceiling.
5. **Per-environment daemon, per-environment everything.** Dev userbot on the LAB box (systemd),
   prod userbot on the prod server (compose service), each beside its own DB, bot token and
   session file. Session secrets never ride ssh — only MCP COMMANDS do (unix socket locally,
   the existing ssh channel to prod). The MCP lives only on LAB and names a profile
   (`dev`/`prod`) at EVERY call, never defaulted.
6. **One cycle phase, staged execution** — the owner bound the MCP to the rooms («ONE PHASE and
   ONE PROCESS», queue §14); phases 5–7 are this design's staging of it, all states live only on
   master/LAB.
7. **Plan corrections C1–C18 (`635e7f0ef`) and reconcile D2 (`f244feba3`) are BINDING design
   facts**, folded into §4 below. Headlines: migrations land as **`call_bot/027_rooms.sql` ·
   `conduit/012_room_messages.sql` · `lab/012_room_send_surfaces.sql`** — `db/migrate.py`
   applies namespaces in order `call_bot → potential → lab → conduit → doctor`, so a table's FK
   targets decide its directory (`room_messages` FKs `conduit`-created `files`;
   `room_send_surfaces` FKs `lab`-created `lab_sends`); fresh-DB count 56 → 59 · the reaction
   mirror needs its OWN bot-actor echo guard (the guard's `is_bot` branch sees only `Message`) ·
   bot-authored room texts appear in BOTH rooms (Claude's sentence translated for the twin) · a
   reschedule TRANSFERS `room_send_surfaces` rows to the new send in one transaction · the
   allowed-set union lives in `libs/rooms/roster.py` (no `apps/lab` → `apps/doctor` import) ·
   `allowed_updates=sorted(dp.resolve_used_update_types())` at the one `set_webhook` site,
   drift-locked · twin lookup is DB-only (`mirror_of` + index) · Claude answers in UZ as today,
   the RU room receives the translated twin · speaker role resolved at write time and stored on
   the feed row.
8. **Member tags — APPROVED (owner 2026-08-06: «да тоже делаем, на узбекском узбекская, на
   русском русская»).** Stamped at join approval from the roster role; tag language follows the
   ROOM: UZ room «laborant / menejer / shifokor / hamshira», RU room «лаборант / менеджер /
   врач / главврач / медсестра»; UZ chief doctor = **«bosh shifokor»** (the one word the owner
   never said — the session pins it itself, 13 chars. The owner does not read Uzbek and Uzbek
   wording is NEVER brought to him — his standing order, repeated 2026-08-06; correctness of
   every Uzbek word is the session's own duty).
9. **DEV userbot identity — settled (owner 2026-08-06, after this design was written).** The dev
   service number is +380 97 096 99 45, and it is the number that OWNS the `.env.test` pair
   (`TELEGRAM_API_ID=34193717`); my.telegram.org issues ONE pair per number, so on DEV the
   userbot rides the SAME pair as the local Bot API container — the owner's explicit word,
   overriding queue §15's separation for dev only (accepted blast radius: a flagged pair takes
   dev big-file intake down too). PROD keeps the full separation (own number + own pair,
   supplied later — «для прода не даю, пока»). The queue carries the dated override (§15 (5a)).

**Reuse verdict:** compose `libs.telegram.file_send` (`send_file`/`resolve_kind`/
`send_as_photo_or_document` — fixes №1/№3 and mirrored files) + `libs.telegram.media_albums`
(`post_file_albums` — №9's delivery pack and mirrored albums) + `libs.telegram.group_sender`
(every room post/edit) + `libs.telegram.speech::compose_relayed_speech` (mirrored lines) +
`libs.telegram.board_card` (`topic_jump_button`/`jump_link` — twin cards) +
`libs.topics.topic_service` (twin topic creation, General rename) + `libs.core.uzbek_latin`
(UZ guard) + `libs.llm.gemini` (translator transport + cost) + `apps.lab.features.board.card_ops`
(every card edit) + `libs.middleware.feature.topic_group_guard` (unchanged structure, wider
inputs) + `libs.telegram.direct_address::is_direct_address` (narrowed brain entry); build new
(no catalog neighbour — the probe's nearest hits are `libs.core.i18n` language helpers and
`libs/models/enums.py` role enums; nothing stores rooms, mirrors messages, translates between
groups, or drives an MTProto userbot): `libs/rooms/` (repo · feed · mirror · translator ·
roster), `libs/telegram/room_permissions.py`, the userbot daemon + `tooling/mcp/tg_rooms/`, and
the two feature-local rich-message builders (№3 confrontation, №10 card — deliberately NOT a
shared module, §2.2 (3)).

## New components/concepts

Probe: `uv run python -m tooling.dry.probe.reuse_probe "rich message builder collapsible details
blocks, confrontation candidate rich render, checklist card rich checkbox groups, send-time reply
anchor reply_parameters seam, both-copies card repaint seam drift-lock, kind-safe stored file
send, room registry table, mirrored room message feed, mirror translate repost service,
translation engine adapter, userbot daemon deletion observer, tg_rooms MCP room bootstrap, join
request approver roster, chat permissions constant, per-room language render"` (2026-08-06,
worktree `lab-two-rooms-design`, post-merge base `960338c24`):

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  `current_lang` / `detect_lang` / `lang_preserved` · libs/core/i18n.py — bilingual i18n
  helpers (registry `libs.core.i18n`); `BloodType` / `City` / `FileCategory` ·
  libs/models/enums.py — stored-value enums. showing 7 of 1043 raw matches
== similar FEATURES ==
  Logging event registries (lab/potential/dispatcher) · Redis keys (call_bot) · Webapp design
  decisions · ad-intake · add-contact. showing 7 of 29 raw matches
== duplicate families in your area ==
  repo-wide duplicate families: 22 — ALL pre-existing potential-pipeline flow/picker/render
  boilerplate (archive/return pairs, track_a picker pairs, confirm/other_text) + one
  redis_call_state pair; none overlaps this design's new components.
```

Nearest neighbours are language helpers and role enums — none stores rooms, mirrors messages,
or drives a userbot; the fixes' new pieces are edits to shipped components plus two
feature-local builders. The Reuse verdict above stands on this report.

## 3. Changes — overview

| № | Phase | What changes | Where |
|---|---|---|---|
| 1 | 1 | №2: the ⚠️ pending-identity banner stops rendering on the card + track-B submenu; event + `pending` flag stay | `apps/potential/.../render/main_card.py`, `render/sub_track_b_menu.py`, `templates/analysis_templates.py`, `services/track_state/fold.py` |
| 2 | 1 | №4: the anketa-age warning line + its template die; `soft_age_warning` flag stays for advisor/producer | `render/main_card.py:74-76`, `templates/main_card.py:34` |
| 3 | 1 | №6: reschedule reason ALWAYS in the analyses-line expandable (F2-33 reversed for this track only) | `render/track_b_analyses_line.py` (`reason_important` gate at :51-52) |
| 4 | 2 | №1: `brain_reply_send` photo path routes through `send_file`/`send_as_photo_or_document`; repo-wide drift-lock: no raw `bot.send_photo`/`send_video` outside `libs/telegram/file_send.py` (shrink-only allowlist) | `libs/flows/brain_reply_send.py:153-175`, new drift-lock test |
| 5 | 2 | №9: reply anchors set by CODE at the three send seams (topic lines · confrontation · brain replies keep override); lab delivery becomes one album + anchored text | `apps/lab/services/lab_intake_service.py` (fork path), `apps/lab/services/board_service.py::_post`, `libs/flows/brain_reply_send.py`, drift-lock + per-surface tests |
| 6 | 3 | №7/№7a: every send-service repaint goes through a shared both-copies seam (`_sync_card` lifted); qualitative sweep of EVERY card-editing site with per-site verdicts; drift-lock with shrink-only single-copy allowlist | `apps/lab/services/send_service.py` (:258/:283/:458/:528 → seam), `lab_intake_service.py::_sync_card:2018`, `board_service.py`, `board/card_ops.py` |
| 7 | 4 | aiogram `>=3.29.1` → `==3.30` bump + `/mock-sync` + the rich-edit survivability PROBE (gates row 9) | `pyproject.toml`, `uv.lock`, mock server sync, probe protocol in plan |
| 8 | 4 | №3+№5: confrontation rebuilt as ONE rich message (accepted layout, 13 cases, kind-resolved photos, replies to the passport); ladder deleted, `_LIMIT` 20 → 10 | new builder in `apps/potential/features/potential_pipeline/` + `apps/potential/services/identity_search.py:186,25` |
| 9 | 4 | №10: lab checklist card becomes a rich message (3 collapsed groups, native checkboxes, photo first block, blue buttons + green jumps, bold counter); [📋 Ro'yxat] + `board_expanded` + toggle handlers die | `apps/lab/features/board/intake_render.py`, `render.py`, `handlers.py`, `card_ops.py`, snapshot column |
| 10 | 5 | Rooms registry: mig `call_bot/027_rooms.sql` (a row per room: owner kind/id, language, group id, invite link) + `libs/rooms/repo.py`; `LabConfig` grows its room set; chat→room resolution walks both ids | `db/migrations/call_bot/027_rooms.sql`, `libs/rooms/repo.py`, `apps/lab/config.py`, `providers/lab.py`, filters |
| 11 | 5 | Message feed: mig `conduit/012_room_messages.sql` (append-only; edits are revision rows, deletions are marked; FKs `rooms` + `files`) + `libs/rooms/feed.py` | `db/migrations/conduit/012_room_messages.sql`, `libs/rooms/feed.py` |
| 12 | 5 | Send surfaces ×N: mig `lab/012_room_send_surfaces.sql` (send × room → thread/board/header ids; FKs `lab_sends` + `rooms`) + repository; old columns retired to backwards-read | `db/migrations/lab/012_room_send_surfaces.sql`, `libs/rooms/` repo |
| 13 | 5 | Roster union resolver (`RoomRoster`): operators + managers + doctors + nurses + owner; `role_of` for speaker prefixes; no cross-project import | `libs/rooms/roster.py` |
| 14 | 5 | Access §12: operator-only gate on the arrival pair (two-step); General opens for talk (`no_writing_here` dies, per-surface flag on the shared guard — 4 construction sites); `flood_wait` dies; per-room language replaces all 31 `force_uz()` pins | `apps/lab/features/board/__init__.py`, `handlers.py`, `libs/templates/topic_group.py`, `libs/middleware/feature/topic_group_guard.py`, render paths |
| 15 | 5 | Join requests: one join-request invite link per room (bot-created, stored); `chat_join_request` approver against the roster; member tags stamped on approval (room-language words, §2.3 (8)) | `apps/lab/features/rooms/join.py` (new), `libs/rooms/roster.py` |
| 16 | 5 | Permissions §16: `ROOM_MEMBER_PERMISSIONS` (16 fields explicit) + `ROOM_BOT_ADMIN_RIGHTS` (7 of 17) + 17th-switch drift-lock vs `model_fields` + OFF-switch assertions; `use_independent_chat_permissions=True` | `libs/telegram/room_permissions.py` + tests |
| 17 | 5 | Userbot daemon: PyroTGFork `==2.2.24` (exact pin + smoke test); per-environment process; deletion observer via `on_raw_update` + `UpdateDeleteChannelMessages`; unix-socket command executor; own `setup_telegram_error_handler`; heartbeat | `tooling/mcp/tg_rooms/daemon/` |
| 18 | 5 | `tg_rooms` MCP: generic two-room bootstrap core (owner-supplied titles), lab arm stores the pair; tools `bootstrap_lab / add_manager / deactivate_manager / add_lab_operator / remove_lab_operator / sync_group_members / rename_room / set_room_photo`; per-call profile; prod writes = fixed parameterised ops over ssh; forbidden prod-token calls blocked in code; local-scope registration; excluded from autonomous repair | `tooling/mcp/tg_rooms/` |
| 19 | 5 | Deployment units (dev systemd · prod compose) + the LIVE-FIRE checklist (toggleForum, pin-General probe, deletion observe on a dev room) | `deployment/`, plan checklist |
| 20 | 6 | Cards in EVERY room: `ensure_send_surface` per active room (topic created WITH the card, always-green jump buttons, twins linked both ways); repaint-ALL-copies seam generalizes row 6 to N with the same drift-lock; reschedule reuses card + topic (⏳ back, 📅 glyph retired; surfaces TRANSFER to the new send) | `apps/lab/services/send_service.py`, `lab_intake_service.py`, `board_service.py`, `card_ops.py`, `render.py` |
| 21 | 6 | `RoomTranslator` port + `GeminiTranslator` (3.5 Flash, UZ guard, degrade-to-original, `LlmPurpose.TRANSLATE` accounting) | `libs/rooms/translator.py`, `libs/providers/rooms.py` |
| 22 | 6 | Mirror engine: messages/files/albums/replies both ways over `GroupSender` + `compose_relayed_speech`; edits re-translate + edit the twin; reactions mirrored with bot-actor echo guard; deletions via daemon (feed-stamped, twin deleted); bot-authored texts twin into both rooms | `libs/rooms/mirror.py`, `apps/lab/features/rooms/` |
| 23 | 6 | Webhook + mock parity: `allowed_updates=sorted(dp.resolve_used_update_types())` (drift-locked — the list REPLACES Telegram's default set); mock server gains `setMessageReaction`/`approveChatJoinRequest`/`declineChatJoinRequest`/`createChatInviteLink`/`setChatMemberTag` routes + tests + `/mock-sync` | `main.py::_setup_webhook`, `tests/mock_server/` |
| 24 | 7 | Narrowed brain: girl-topic text enters the conductor ONLY as a reply-to-bot or direct address; Claude's two jobs (file answer as reply; ONE second look — fresh vision call, image only); answers post DIRECTLY; no hard-coded refusal strings or emoji in Claude's lane; lab-dob mix-up belt re-seamed onto the direct path; `SelfReportCheck` stays | `apps/lab/features/dialog/`, `libs/flows/brain_dialog.py` call sites |
| 25 | 7 | Teardown in §13's order: unwire lab call sites (C) → re-run consumer sweep → delete zero-consumer components (B: `RelayDutyCheck`, `no_writing_here`, `flood_wait`, list toggles) + lab topic sweep dies whole + dead-today `cancelled_by_manager` + knowledge-sync docs/cards/logging registry | per queue §13 lists (re-verified by grep at execution), `docs/system/apps/lab/`, dry cards |

## 4. Detail

### 4.1 Phase 1 — card-line fixes (rows 1–3)

**№2 (row 1).** Delete the two render call sites (`main_card.py:96` + `sub_track_b_menu.py:99`)
and `build_pending_identity_part` itself; delete `pending_identity_line`/`pending_identity_full`
(`analysis_templates.py:233,240`) and — after the Plan's re-grep confirms today's finding that
the render pair is their only consumer — the `PendingIdentity` threading
(`compute_pending_identity`, `fold.py:140`, its wiring at `:224`, the `card_data.py` field). The
`identity_check_pending` EVENT and `identity_search`'s `pending` flag STAY (they drive the
in-dialog reminder, fix-3 §4.3). Accepted trade-off, owner's word: an unanswered dup question
surfaces only at the next dialog action. UZ-branch template test updated; spec sync
(`docs/system/apps/potential/`).

**№4 (row 2).** Delete the `soft_age_warning` render branch (`main_card.py:74-76`) and
`MainCardTemplates.line_anketa_age_unconfirmed`. The flag itself stays (§2.2 (5) — advisor
STATE + producer MCP read it; the PASSPORT tier / AGE_STOP path untouched). UZ test + spec sync.

**№6 (row 3).** In `track_b_analyses_line.py`, pass `full_ru`/`full_uz` through unconditionally
(drop the `state.reason_important` ternaries); `important` payload flag and
`reason_is_important` computation STAY (История + doctor lines keep F2-33 — owner spoke only
about the analyses track). Update the line's tests + the F2-33 paragraph in the spec.

### 4.2 Phase 2 — mechanical seams (rows 4–5)

**№1 (row 4).** `brain_reply_send.py::send_photo` (:153) currently ends in raw
`deps.bot.send_photo` (:175) and a raw `deps.group_sender.send_photo` (:166); both branches
resolve the stored kind first and dispatch through `libs/telegram/file_send.py`
(`send_as_photo_or_document` for the DM branch; the group branch keeps `GroupSender` transport
but chooses method by kind). Tests both ways (photo id + document id — the live crash
`0350b6ee`). THE DRIFT-LOCK (repairs selfheal 451's naked promise): a source grep asserting no
`bot.send_photo(`/`bot.send_video(` call site exists outside `libs/telegram/file_send.py`, with
a shrink-only allowlist for the deliberate direct sites found at Plan-time enumeration; it also
covers the `GroupSender.send_photo` shape inside `libs/flows/`.

**№9 (row 5).** (a) The topic-line send seam: where `TopicLine` is posted, a non-null
`message_id` becomes `reply_parameters=ReplyParameters(message_id=…)` — several unclear files
produce ONE reply PER FILE, each anchored to its own file (owner overruled batching; Claude has
no batching behaviour at all). (b) The confrontation message replies to the passport that
triggered it (its trigger message id rides the flow into the №3 builder — row 8 consumes this).
(c) `[[REPLY:]]` stays as override; the relay-duty belt arm is untouched until phase 7 deletes
the relay. (d) `board_service::_post` (:212-226, one-by-one `send_file` + text last) becomes
`post_file_albums` + the closing text anchored to the album's first message. Drift-lock: a
source grep that fails when a NEW send path posts a subject-bound answer without riding the
seam. Tests per surface: lab escalation (one file / a pack), potential confrontation, doctor
relay (existing behaviour asserted unchanged).

### 4.3 Phase 3 — the repaint seam (row 6)

The shared seam is `_sync_card` (`lab_intake_service.py:2018`) LIFTED to a home both services
use (a small card-sync module beside `card_ops` — not a service-to-service import), repainting
board + topic together, each with its own keyboard, reading `board_expanded` for the board copy
as long as that column exists (№10 deletes it later; the seam takes the render as input, so the
deletion changes the caller, not the seam). The four board-only tails in `send_service.py`
(`mark_came:258` · `mark_no_show:283` · `repaint_identity:458` · `rebuild_send_program:528`) are
rerouted through it — direction-agnostic for program switches (35→12, 12→35, and merging into
«сурмама и донор»). THE SWEEP (owner's explicit shape, queue §7): enumerate EVERY lab surface
that edits a card — `send_service`, `board_service`, `lab_intake_service`, `board/card_ops`, the
poller's repaint, the sweep's closing repaint — and per site record «must touch both copies» or
«legitimately single-copy» (a pure keyboard toggle on the pressed message) with a comment
inlining the rule (durable citation: this design + the queue's owner rule, never a section
number alone — architecture.md). THE DRIFT-LOCK: a source grep that fails when a card-editing
call site appears outside the seam; shrink-only allowlist for the recorded single-copy cases.
Tests per flow: came / no-show / rename / program switch (both directions + combined) each
assert BOTH message ids were edited. Phase 6 (row 20) generalizes this same seam and lock to N
copies — built two-copy-shaped here, N-shaped there, one lock evolving, never two.

### 4.4 Phase 4 — rich messages (rows 7–9)

**Row 7 — the bump + the gate.** `aiogram==3.30` (exact pin at Plan; today `>=3.29.1`): both №3
and №10 need `send_rich_message` + `InputRichBlock*` (Bot API 10.1/10.2). Ripples handled in
the same task: `/mock-sync` (testing.md §9), and the §16 permission drift-locks (row 16 —
built later, but if Telegram grew a field between 3.29.1 and 3.30 the constants inherit the new
truth at birth). The rich-edit survivability PROBE runs before row 9 (§2.2 (2)): ten
consecutive edits of a rich card on a dev chat; formatting lost → №10 is DEAD, card stays.
API-shape facts recorded from the queue's live verification (2026-08-05): bold is a
`RichTextBold` NODE (HTML tags render literally) · `InputRichBlockSectionHeading` needs `size` ·
table cells need `align`/`valign` · `InputRichBlockPhoto` takes an `InputMediaPhoto` → the kind
must be resolved first (row 4's seam — a document-stored passport must ride a document block or
be excluded, NEVER assumed a photo; the owner's general rule). The Plan re-verifies the 3.30
surface via context7 before pinning (owner's standing Plan discipline).

**Row 8 — №3+№5, one message.** The builder (feature-local, `potential_pipeline`) renders the
ACCEPTED layout verbatim (queue §3 is the single source: header two paragraphs — «Прочитал
паспорт: <b>ИМЯ</b>.» bold name only, then «Похожих девушек …» count line; ONE collapsed
`details` block per candidate, summary «N. Имя» plain; inside — «Совпадает: …» then her passport
photo when the DB has one; number buttons `style="primary"` five per row; «✖️ Совпадений нет»
always alone on the last row; the wording rule — a photo-proven fact is NAMED, a photo-less fact
is PRINTED raw with no label, never both, never «телефон», never a value legible on the shown
photo; candidate NAMES never among the matches; nothing after the last candidate). The message
replies to the passport (row 5 (b)). All 13 probed cases are the test matrix, incl. the trashed
girl with a surviving photo, 3-at-once, and the 10-cap button rows. №5 in the same wave:
`identity_search.py` — delete the ladder filter (`:186` block; the «Ladder ordering» test
becomes «everyone found is returned»), `_LIMIT = 10` (:25, aligns with Telegram's 10-photo
bound), cap-hit log stays; refuted-pair suppression + pending-reminder behaviour STAY. Brain
side: only sentence-level wording principles survive (which fields matched, how to phrase
«Совпадает»); the LAYOUT is code. The identity spec + brain principles gain the data-side twin
(«the search hands the brain everyone it found»). Verified on a real 3-candidate fixture before
closing (owner's own acceptance shape).

**Row 9 — №10, the card.** `intake_render.card_caption`'s three `checklist_blocks()` paragraphs
become three `InputRichBlockDetails` (COLLAPSED, titles «Tahlillar» / «UZI» / «Anketa», no
counts); rows become native checkbox items (`has_checkbox`/`is_checked`); the passport photo is
the FIRST block (renders as the top image); the counter is BOLD never `code`; buttons
`style="primary"` except the two green `style="success"` URL jumps; [📋 Ro'yxat] DELETED with
`toggle_list`/`toggle_topic_card`, the `LabCardAction.*_LIST_*` callbacks and the persisted
`board_expanded` column (every reader re-greped before removal — 9 hits today). [📂 Mavzu]
takes the top row alone. Wording, zone order, arrival buttons otherwise UNCHANGED («12.07
keldi», «4 / 35», «✅ Keldi» / «❌ Kelmadi»). Rides row 6's seam for every repaint.

### 4.5 Phase 5 — rooms exist (rows 10–19)

**Rows 10–12 — the three tables, in their FK-correct namespaces (§2.3 (7)).**
`call_bot/027_rooms.sql`: `id bigint identity PK` · `owner_kind text` (`lab` now, `doctor`
later — a value, not a schema change) · `owner_id bigint NULL` (FK `lab_partners.id` for lab
rows) · `language text` (`ru`/`uz`) · `group_id bigint NOT NULL UNIQUE` · `invite_link text
NULL` · `is_active boolean` · `created_at timestamptz`; indexes `(owner_kind, owner_id)`,
`group_id`. `conduit/012_room_messages.sql` (append-only): `id PK` · `room_id FK rooms` ·
`place text` (`general`/`girl_topic`) · `contact_id/send_id/thread_id NULL` · `message_id` ·
`author_id` · `author_kind text` (`human`/`bot_mirror`/`bot_own`) · `speaker_role text NULL`
(resolved at write time — history never rewrites) · `lang` · `text` · `file_row_id FK files` ·
`telegram_file_id` · `reply_to_message_id` · `mirror_of` (self-FK, the twin map — DB-only, no
Redis cache) · `kind text` (`message`/`edit`/`reaction`/`deletion_note`) · `revises` (self-FK;
an edit preserves the previous version as the older row) · `deleted_at timestamptz NULL` (the
deletion MARK — the one permitted UPDATE) · `created_at`; indexes `(room_id, message_id)`,
`mirror_of`. `lab/012_room_send_surfaces.sql`: `send_id FK lab_sends ON DELETE CASCADE` ·
`room_id FK rooms` · `thread_id` · `board_message_id` · `header_message_id` · PK
`(send_id, room_id)`. `lab_partners.group_id`, `lab_sends.topic_thread_id`/`board_message_id`,
`snapshot.header_message_id` retire to backwards-read (dropped post-big-bang, database.md §19).
Fresh-DB count `applied == 56 → 59`. Registry rework: `LabConfig{lab_id, name, rooms:
{language: RoomRef{room_id, group_id, language}}}`; chat→room resolution and the guard loop walk
BOTH ids (21 `LabConfig(` sites + 50 `.group_id` readers measured at reconcile — the plan tasks
the repoint).

**Row 13 — roster.** `libs/rooms/roster.py::RoomRoster`: `is_allowed(telegram_id, lab_id)` =
lab's operators + active managers (manager/trainee) + doctors + nurses + owner — the widening
happens in ONE resolver consumed by the guard's `_make_is_allowed`; `role_of(telegram_id,
lab_id) -> SpeakerRole` (operator → LAB_OPERATOR · owner → OWNER · manager/trainee → MANAGER ·
nurse → NURSE · chief doctor → CHIEF_DOCTOR · doctor → DOCTOR) for speech prefixes and tags.

**Row 14 — access + language.** Queue §12 verbatim: membership already answered on buttons (the
guard's `_on_button` arm — verified, no rebuild); what is built is the ROLE gate on the arrival
pair (two-step: membership sentence first, then «🔴 Эту кнопку нажимает только лаборант» /
«🔴 Bu tugmani faqat laborant bosadi» toast; per-lab isolation free via
`is_operator(telegram_id, lab_id)` — called today only in the dialog `:310`, the board's
`on_arrive`/`on_no_show` gain it). General opens: `no_writing_here()` + its branch die — as a
per-surface FLAG on the shared guard (`general_is_cards_only`; FOUR construction sites: lab
board+dialog pass False, doctor board+dialog keep True — the doctor is untouched).
`flood_wait()` + its catch die (unreachable today — GroupSender absorbs RetryAfter). Language:
all 31 `force_uz()` pins (8 render pins + the rest — re-counted at reconcile) become «the
room's language decides»: `force_lang(room.language)` / render-parameterized; the `_t` pairs
already hold both halves. Refusal shapes: writer → message + 3 s schedule_delete both;
presser → toast (middleware.md §5/§11); every string keeps its UZ-branch test.

**Row 15 — join + tags.** The bot creates one `creates_join_request=True` link per room at
bootstrap (stored on the room row; `member_limit` mutually exclusive — verified);
`chat_join_request` handler approves/declines against `RoomRoster`; approval stamps the member
tag (§2.3 (8) words; `setChatMemberTag` exists in aiogram ≥3.29.1). `sync_group_members`
reports roster-vs-room both directions. Strangers who click a leaked link are declined — the
roster is the filter, never a seat count.

**Row 16 — permissions.** `libs/telegram/room_permissions.py`: `ROOM_MEMBER_PERMISSIONS` — ON:
send_messages/photos/videos/documents/audios/voice_notes/video_notes ·
react_to_messages (mandatory — the mirror needs reactions to exist) · other_messages ·
web_page_previews; OFF: polls · edit_tag · change_info · invite_users · pin_messages ·
manage_topics. `ROOM_BOT_ADMIN_RIGHTS` — 7 TRUE: manage_chat · delete_messages · pin_messages ·
manage_topics · restrict_members · invite_users · manage_tags; rest explicitly False.
`USE_INDEPENDENT_CHAT_PERMISSIONS = True`. Drift-locks vs `ChatPermissions.model_fields` /
`ChatAdministratorRights.model_fields` (a 17th switch reds → a human decides) + explicit
OFF-assertions (`can_pin_messages is False` IS the decision).

**Rows 17–19 — daemon + MCP + units.** As approved (§2.3 (4)/(5) + queue §14–§15): one
PyroTGFork `==2.2.24` process per environment (exact pin — 2.2.19/2.2.20 were yanked; smoke
test asserts `Client(in_memory=True)` constructibility, `channels.ToggleForum` /
`channels.UpdatePinnedForumTopic` raw functions, `UpdateDeleteChannelMessages{channel_id,
messages}`); deletion observer via `on_raw_update` (the high-level handler's supergroup shape
is unverifiable — flagged, not relied on); unix-socket command executor (`create_room_pair` →
create → toggleForum → promote bot → write permissions → pin General, where pin-General is
UNPROVEN on topic 1 → first live probe, failure = cosmetic skip); the daemon attaches
`setup_telegram_error_handler` to its OWN Bot (it runs outside the bot process — nothing else
forwards its errors); heartbeat 60 s, `room_daemon_silent` ERROR on a disconnected client. MCP
tools per queue §15 (3) + `rename_room`/`set_room_photo`; `bootstrap_lab(profile, lab_id,
title_uz, title_ru)` — titles are the OWNER's words at call time; `add_*` writes the DB row and
returns the link (never adds by id); every tool takes `profile: Literal["dev","prod"]` never
defaulted, pings the daemon socket first («userbot daemon is not running — start <unit>»), prod
writes ride ssh as FIXED parameterised operations, forbidden prod-token calls
(`logOut`/`close`/`setWebhook`/`getUpdates`) blocked in code, every prod-targeted call logged.
Registration LOCAL-scope only; the whole `tooling/mcp/**` excluded from autonomous repair. Dev
unit = systemd on LAB; prod = compose service (exec-form, `init: true`, named session volume,
log rotation). The LIVE-FIRE checklist (owner prerequisites: two service numbers + two api
pairs) covers toggleForum, pin-General, a real deletion observed on a dev room — a green fake
port is NOT proof (process.md live-fire rule).

### 4.6 Phase 6 — rooms mirror (rows 20–23)

**Row 20 — cards ×N + reschedule.** `ensure_send_surface` runs per ACTIVE room: board card in
that room's General + the girl's topic created WITH the card (the blue create-on-press branch of
`topic_jump_button` dies; both jumps always green URL) + the pinned topic card, each in the
room's language; idempotent per room by persisted state (a failed room leaves its row absent —
the watchman re-attempts; the mirror SKIPS a room with no surface row, `WARNING`, never posts a
girl's line into General). Row 6's repaint seam + drift-lock generalize to «repaint every
`room_send_surfaces` row» — same lock, N-shaped. Twin cards link both ways; a re-posted board
card rewrites the topic-side link in the same operation. Reschedule (queue §9a (iii)): same
topic, SAME card — date updated, glyph back to ⏳ (📅 retired; surviving set ⏳ 🔵 🟢 🔴 ❌,
`status_glyph` stays total), arrival keyboard restored; the DB writes a new send row (history
complete) and the surface rows TRANSFER to it in one transaction (never two live sends pointing
at one message id); the board card is never deleted-and-reposted.

**Rows 21–22 — translator + mirror.** As approved (§2.3 (1) + old design §4.3): the mirror, on
an allowed human message (after the guard, before/instead of any brain): write the original feed
row → translate → resolve the twin destination (same `place`; girl topic maps through
`room_send_surfaces`) → post via `GroupSender` + `compose_relayed_speech(role, name, text)` —
files via `send_file`/`post_file_albums` with the SAME file_id, kind from stored truth (row 4's
rule) — replies aimed at the twin of the replied-to message (`mirror_of` lookup; deleted target:
Telegram keeps the reply, drops the quote — identical both rooms, nothing to do) → write the
twin row (`bot_mirror`). Feed write comes BEFORE the twin post — a post failure leaves a
recoverable row; a feed failure is the one page-worthy loss. Edits: `edited_message` → revision
row → re-translate → edit the twin. Reactions: `message_reaction` → same standard emoji on the
twin; custom/paid emoji skip + INFO; removal mirrors via old/new lists; the bot-actor ECHO
GUARD drops updates whose actor is our bot (the message-side echo is already structural — the
guard's `is_bot` branch — but reactions never pass through it). Bot-authored texts (a per-file
outcome reply, Claude's answer, the collected notice) exist in BOTH rooms: code strings use
their own `_t` half; Claude's sentence is translated by the SAME `RoomTranslator`; anchor = the
twin of the replied-to message; rows `bot_own` + `bot_mirror`. Claude keeps answering in UZ
(engine seam unchanged); the RU room reads the translated twin. Cross-room echo for messages
stays structurally impossible; a test pins each arm.

**Row 23 — updates + mock parity.** `allowed_updates=sorted(dp.resolve_used_update_types())`
at the ONE `set_webhook` site, computed after router discovery (`main.py` discovery precedes
webhook setup — verified); drift-lock asserts the resolved set contains `message`,
`edited_message`, `callback_query`, `chat_join_request`, `message_reaction` — the explicit list
REPLACES Telegram's default set (verified at source), so an unnamed type silently kills its
surface. Mock server: the five missing routes (`setMessageReaction`,
`approve/declineChatJoinRequest`, `createChatInviteLink`, `setChatMemberTag`) + `UpdateBuilder`
entries for the two new update types + feature tests + `/mock-sync` — the parity drift-lock
greps production `bot.<method>(` calls, so each mock route lands with (or before) its
production call.

### 4.7 Phase 7 — narrowing + teardown (rows 24–25)

**Row 24.** Narrowed brain entry: a girl-topic human message reaches the conductor ONLY when it
replies to a bot message or directly addresses the bot (`is_direct_address`); everything else
mirrors brainlessly. Claude's two jobs exactly (queue §11 (4)): answers about an unaccepted
file (escalation forks already land as topic lines; the anchor is CODE's — row 5's seam), and
ONE second look per file on a human's request — a fresh vision call, image only, no history, no
girl's name; «I don't see it» → refusal in his words. Answers post DIRECTLY (the confirm lift
dies with the lab's `group_confirm` wiring); no hard-coded refusal strings OR emoji in Claude's
lane — the code keeps VERDICT values for logs/DB/drift-locks and tells Claude the fact; the
lab-dob mix-up belt survives with `FateHookSeams.mixup_answer` re-wired onto the direct-post
path (same `resolve_mixup_answer` contract); `SelfReportCheck` stays.

**Row 25.** Teardown strictly in queue §13's order: (C) unwire the lab call sites of
`group_confirm` · `delivered_refs` relay reads · `observer_proposals` · `press_toast` · the
thread/unread/«Ответить-Прочитано» lab arms (doctor arms untouched) → re-run the consumer sweep
(`grep -rn "<symbol>" apps/ libs/ --include="*.py" | grep -v test`) → (B) delete what THEN
shows zero consumers: `RelayDutyCheck` + `_relay_duty_violation` (sole construction site is the
lab's), `no_writing_here`, `flood_wait`, `list_show`/`list_hide` remnants — never delete by the
2026-08-05 list alone (a parallel phase can add a consumer). The lab topic sweep dies whole
(`LabOverdueTopicSource`, quiet/ceiling clocks, no-resurrection guard, its startup pass;
`TopicService.sweep` itself stays — doctor). (A) `BoardTemplates.cancelled_by_manager` is
dead TODAY — deleted in the first lab-touching commit after a fresh grep. Knowledge-sync
(MANDATORY): `docs/system/apps/lab/general-board.md` + `intake.md` + the potential specs re-cut
via the harden templates; dry cards for `libs/rooms/` + `room_permissions` + the MCP; the
logging registry gains the rooms section (every new flow carries `*_started`/`*_completed` with
`flow_run_id`; the park-wide pairing guard + lab enumeration apply).

### 4.8 Conventions (park rules applied, all new code)

StrEnum/Literal for closed sets (`RoomLanguage`, `RoomPlace`, `FeedKind`, `AuthorKind`,
`OwnerKind`) · frozen slotted dataclasses in-process, Pydantic at I/O · Protocols defined at the
consumer · DI: new providers in their own files (`libs/providers/` rows are listed by hand in
`get_libs_providers` — DI rule 6) · errors per the handler matrix; degrade paths never bare
`except Exception` · no PII in exception messages; log fields carry it deliberately ·
`_t(ru, uz)` for every human string with a UZ-branch test · timezone: no new human-facing dates
(card dates unchanged) — the timezone rule table is untouched unless one appears · secrets
(session path, prod token) never in logs, fixtures, or repo files.

## 5. Grill results

1. **Rich messages on old clients** («сообщение не поддерживается») — no server-side detection
   exists; mitigated organizationally (§2.2 (1)): enumerable internal audience, owner announces,
   acceptance probes real devices before phase 4 closes. Accepted residual: a manager who skips
   the update sees the unsupported-message stub until they update.
2. **Rich card dies on repeated edits** — the probe gates №10 (§2.2 (2)); failure = №10 DEAD by
   the owner's rule, card stays, everything else lands.
3. **aiogram 3.30 bump ripples** — mock server (`/mock-sync` in the same task), permission
   field-set drift-locks re-verified after the bump (they are DESIGNED to red on a grown field
   set), full suite green before the bump commit closes.
4. **№5 widens what the brain must cover** (up to 10 candidates in one message) — the C39
   coverage belt already enforces per-candidate coverage; the 13-case fixture matrix includes
   the 10-cap case.
5. **№7's sweep misses a call site** — the cure is the drift-lock, not the enumeration: any
   card-editing call outside the seam reds regardless of whether the sweep listed it.
6. **Fixes→concept seam churn** — phases 5–7 name BEHAVIOUR + symbols, never line numbers; the
   one plan carries an internal reconcile step at the phase-5 boundary (the cancelled plan's T0
   discipline, kept because it caught the namespace error and the un-landed fixes).
7. **GroupSender ~20 actions/min vs a chatty room** — accepted: humans rarely sustain it, FIFO
   absorbs bursts, queue depth logs; revisit only on observed lag.
8. **Translator down/garbage** — degrade-to-original + ERROR page (never drop/block); UZ Latin
   guard at the seam; glossary QA rides the existing roadmap.
9. **Echo loops** — messages: structural (guard drops bot authors); reactions: the explicit
   bot-actor guard (a reaction update never passes the message guard); both pinned by tests.
10. **Reactions dark on prod** — the explicit `allowed_updates` list REPLACES the default set;
    built from `resolve_used_update_types()` + drift-locked (an unnamed type = a silently dead
    surface; `chat_join_request` must be named once the list exists).
11. **Userbot flagged/banned/session revoked** — deletion mirroring goes dark, everything else
    stands; heartbeat pages; per-environment identities cap the blast radius. Credential note
    (owner 2026-08-06, §2.3 (9)): on PROD the intake credential stays separate; on DEV the
    userbot shares pair 34193717 with the local Bot API container by the owner's word — a flag
    there also takes dev big-file intake down (accepted, dev-only).
12. **Card copies drift at N rooms** — the seam + lock are proven two-copy in phase 3, ride to
    N in phase 6; a failed room's surface row is absent → watchman re-attempts; the mirror
    never substitutes General for a missing topic.
13. **Pin-General unproven** — first live daemon probe; failure = cosmetic skip, never a
    bootstrap abort.
14. **Leaked join link** — strangers are declined by the roster; links revocable/re-creatable;
    no member_limit conflict (mutually exclusive, verified).
15. **Feed growth** — text rows only, no bytes; retention-forever matches `brain_dialogs`.
16. **Inversion (what would guarantee failure):** translating via the shared Claude pool —
    excluded (§2.3 (1)); per-person Telegram rights — impossible (§16 (1)); deleting shared
    components by name — excluded (C→B order); a second message/file store — excluded (the feed
    references `files`, never re-stores); trusting a four-month-old library snapshot — excluded
    (the Plan re-checks PyroTGFork/aiogram live before pinning).
17. **Prerequisite feasibility** — owner-side: two service numbers + two my.telegram.org api
    pairs (asked at the END of this design per the owner's instruction; needed live only at
    phase 5's live-fire task); prod secret placement already answered (queue §15 c1). Everything
    else runs on existing infra.

## 6. Self-review

Checked: every queue item №1–№16 has a home (№8 marked done; №1–№7a, №9, №10 in phases 1–4;
§11–§16 in phases 5–7; §13 (A) in row 25) · no contradiction between the fix half and the
concept half found EXCEPT the known seam churn (grill №6) and the deliberate №7→row-20
generalization (stated in both §4.3 and §4.6) · migration namespaces re-derived from
`db/migrate.py` read THIS session, matching the reconcile's D2 (the defect the owner flagged) ·
the cancelled artifacts' decisions all carried (C1–C18 folded; member tags + C8 word; approved
§2.1–§2.6) · doctor branch untouched everywhere (guard flag per surface, sweep survives, thread
doctor arms stay) · UZ wording decided without the owner (bosh shifokor; card group titles are
the owner's own probes) · scope: large, but the owner ordered ONE design and ONE plan — the
seven phases are the decomposition; the plan reports its task count for the owner's split
decision. Fixed during self-review: №2's fold-thread deletion made conditional on the Plan
re-grep (a parallel consumer could appear); №7's seam made render-agnostic so №10's later
board_expanded deletion does not rewrite it.

## 7. Out of scope

Doctor branch (all of it) · doctor two-rooms adoption (future phase reuses `rooms` +
`libs/rooms/` + the MCP core with a doctor arm — built then, YAGNI) · deploy / transport
migration · uz-translation glossary QA (roadmap) · identity-layer / person unification ·
`lab_partners.group_id` column DROP (post-big-bang, two-deploy rule) · any push or merge to
master without the owner's word.
