# lab-two-rooms — design

> Date: 2026-08-06 · Status: DESIGN — WRITTEN, awaiting the owner's word (autonomous session;
> the owner reads the chat report). Source of every already-made decision: the queue file
> `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §11–§16 (cited below as «queue §N»).
> This design does NOT re-litigate anything the queue marks decided; it settles ONLY the points
> the queue left open for Design, and the architecture/placement the queue never fixed.
> Start condition (queue, unchanged): this phase must not START before fixes №1–№10 are closed
> and live traffic has been seen with escalations rare. Writing this design early was the
> owner's explicit ask on 2026-08-06.

## 1. Problem

The lab surface today is one Uzbek-only forum group wired to the manager's DM through a relay:
the brain paraphrases people's words, confirm screens gate every outgoing message, unread badges
and a living thread mirror the correspondence into the manager's card, and a sweep deletes idle
topics. The live acceptance of 2026-08-04/05 convicted this shape: relay drops, confirm fatigue,
язык pinned to UZ while doctors/nurses read Russian, and topics vanishing mid-conversation.

The owner's decided replacement (queue §11): each lab becomes TWO mirrored single-language rooms
(Uzbek: lab workers + managers; Russian: doctor, head doctor, nurses). Everything mirrors both
ways — messages (translated), files (same file_id), replies, edits, reactions, deletions, and the
checklist card (rendered per language by code). People talk to each other directly; Claude does
exactly two things (answer about a file the code could not accept — as a reply to that file; a
single second look on request) and writes those answers in his own words. The relay machinery,
its belt, the confirm screens, the topic sweep and the reschedule's card churn are deleted. The
same phase builds the owner-invoked MCP `tooling/mcp/tg_rooms/` on ONE per-environment PyroTGFork
userbot that both watches deletions and executes commands (queue §14–§15), plus the room's
16-switch permission set and the bot's 7 admin rights with their drift-lock (queue §16).

**Decision drivers:** never lose a human word (feed + capture) · mirror must not lie (both rooms
identical in meaning) · no new load on the shared Claude Max-20x pool for mechanical work ·
generic DB shapes (owner's standing instruction — rooms and feed must take the doctor without a
rewrite) · one userbot login per environment · prod secrets never leave prod · deterministic
code owns mechanics (anchors, routing, permissions), brains own only words.

**Success criteria:** a message written in either room appears translated in the other within
seconds and survives edit/delete/reaction mirroring; the DB feed reconstructs both rooms fully;
`bootstrap_lab` creates a working room pair with zero manual clicks except supplying titles;
every refusal path shows the right string in the right shape; the relay code is gone and the
manager's card still drives send/reschedule/close/program.

**Out of scope:** fixes №1–№10 (execute without design, before this phase) · the doctor surface
(owner: «врача пока не трогаем» — the doctor branch keeps working as today; only the GENERIC
shapes are doctor-ready) · deploy (big-bang rules unchanged, F2-23 order holds) · data migration
(prod never ran the lab correspondence; dev rows drop with the code, queue §11 (10)).

## 2. Decision

The queue already fixed the WHAT. The axes genuinely open for Design, each a two-option call
decided here with its reason (dev-design §7 short path — no matrix needed):

1. **Translation engine → Gemini 3.5 Flash** via the existing `libs/llm/gemini` client, behind a
   narrow `RoomTranslator` Protocol (one impl today). Reason: the mirror translates EVERY room
   message — running that through `claude -p` draws the shared Max 20x rate limit down for purely
   mechanical work (`claude-budget.md`: the scarce resource is the shared rate limit), while
   Gemini rides the separate GCP bill (foundation §7) through a client, cost table and retry
   story that already exist. Uzbek output passes `guard_uzbek_latin` at the mirror seam (the
   measured ≈1/3 Cyrillic-leak rule). Failure degrade: post the ORIGINAL text untranslated into
   the twin room + `room_mirror_untranslated` at ERROR (error topic) — the mirror never drops a
   message and never blocks on a down engine. The uz-translation-quality roadmap (glossary,
   back-translation QA) later applies to this port without redesign. 🟡 owner veto point.
2. **Rooms as a TABLE, messages point AT it (FK)** — queue §12 (9) left «enum vs FK» open. The
   feed's `room_id` is a foreign key to `rooms.id`. Reason: the registry row already IS the room
   (whose, language, group id); a parallel text enum would describe the same room twice in two
   shapes — the exact defect the queue forbids. `place` stays a text value (`general` /
   `girl_topic`) per the brain_dialogs precedent (text, no DB enums).
3. **A Russian-speaking manager's room** — queue §11 fix-shape question. Decided by MECHANISM:
   the roster does not pin a role to a language. Every allowed person is approvable in EITHER
   room; they join by whichever link they use (default advice to managers stays «the Uzbek
   room», queue §11 (10)). A person sitting in both rooms is harmless — the mirror posts to the
   OTHER room regardless of who is a member of what. No code knows «which room a role belongs
   to», so the question cannot rot. 🟡 owner veto point.
4. **Deletion mirroring is executed BY THE USERBOT** (not relayed to the bot). The daemon that
   observes a human deletion also deletes the twin via its own MTProto rights (it created the
   group — it outranks the bot's admin) and stamps the feed row. Reason: queue §14 already made
   the userbot an ACTOR («it listens for deletions and it executes commands»), and the
   alternative — an IPC hop to the bot just to press delete — adds a channel with no gain. The
   48h Bot-API own-message ceiling (queue §11 fix shape) becomes moot on the twin side: MTProto
   admin deletion has no such ceiling; on the ORIGINAL side nothing deletes at all (humans delete
   their own messages, Telegram permitting — we only mirror the fact).
5. **Per-environment daemon placement — each daemon lives WITH its environment** (refines queue
   §15 (5c) without contradicting it): the dev userbot process runs on the LAB box, the prod
   userbot process runs on the prod server, each beside its own DB, bot and session file. The
   session secret therefore NEVER rides ssh — only MCP COMMANDS do (LAB → prod daemon over the
   existing ssh channel). The MCP still lives only on LAB and names a profile at every call.
   Reason: queue §c1 keeps prod secrets on prod; a prod-session-holding process on LAB would
   re-open exactly that hole.
6. **One cycle phase, staged execution** — not a phase split. The owner bound the MCP to the
   two-rooms phase («ONE PHASE and ONE PROCESS», queue §14); the surface is undeployed, so the
   in-between states live only on master/LAB (the house big-bang precedent, foundation §17).
   The §4 stages S0–S6 are the plan's ORDER, not separate cycles.

**Reuse verdict:** compose `libs.telegram.group_sender` (paced room posting) +
`libs.telegram.file_send` / `libs.telegram.media_albums` (kind-safe file and album mirroring) +
`libs.telegram.speech::compose_relayed_speech` (the mirrored line's icon + bold name shape) +
`libs.topics.topic_service` (twin topic creation) + `libs.core.uzbek_latin` (UZ output guard) +
`libs.llm.gemini` (translation transport) + `libs.middleware.feature.topic_group_guard`
(unchanged structure, wider inputs); build new (no catalog neighbour — the probe's closest hits
are i18n helpers and role enums, none of which store rooms, mirror messages, or drive a userbot):
`libs/rooms/` (rooms repo · message feed · mirror engine · translator port), the userbot daemon,
and `tooling/mcp/tg_rooms/`.

## New components/concepts

Probe: `uv run python -m tooling.dry.probe.reuse_probe "room registry table, mirrored room
message feed, mirror translate repost service, translation engine adapter, userbot daemon
deletion observer, tg_rooms MCP room bootstrap, join request approver roster, chat permissions
constant, role gate arrival buttons, per-room language render"` (2026-08-06, worktree
`lab-two-rooms-design` @ master `97683d567`):

```
SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows
== similar symbols ==
  [symbols] `current_lang` — The current UI language, narrowed to {ru, uz}. · libs/core/i18n.py:30
  [symbols] `detect_lang` — Resolve a Telegram language_code to a supported UI language. · libs/core/i18n.py:16
  [symbols] `lang_preserved` — Restore the ambient UI language after a cross-surface call. · libs/core/i18n.py:102
  [registry] `libs.core.i18n` — Bilingual i18n helpers with per-request language via ContextVar.
  [symbols] `ManagerRole` — Manager roles — stored as text in public.managers. · libs/models/enums.py:12
  [symbols] `SpeakerRole` — Who wrote a relayed/prefixed line. · libs/models/enums.py:21
  [symbols] `Surface` — Which BRAIN is running. · libs/models/enums.py:36
  showing 7 of 678 raw matches
== similar FEATURES ==
  Advisor history scoping · Logging event registries (lab/potential/dispatcher) · RETIRED
  laboratory-role note · Redis keys (call_bot) · Webapp design decisions — showing 7 of 24
== duplicate families in your area ==
  repo-wide duplicate families: 22 — ALL pre-existing potential-pipeline flow/picker/render
  boilerplate (track_a..d flows, sub_* renders, archive/return pairs) + one redis_call_state
  pair; none overlaps this design's new components.
```

No neighbour stores rooms, mirrors messages, translates between groups, or drives an MTProto
userbot — the new components above are genuinely new; everything else composes catalog parts
(per the Reuse verdict). Full report: `others/`-class scratch, load-bearing content quoted here.

## 3. Changes — overview

Presented to the owner via the session report (autonomous session — chat is his only channel).

| № | What changes | Where |
|---|---|---|
| 1 | `rooms` table + registry rework: a row per room (owner kind/id, language, group id, invite link); `LabConfig` grows its room pair; chat→room resolution | mig `call_bot/024`; `apps/lab/config.py`, `apps/lab/repositories/lab_partners_repo.py`, `apps/lab/providers/lab.py`; new `libs/rooms/repo.py` |
| 2 | `room_messages` feed: append-only, one feed for every room; edits are revision rows, deletions are marked; references `files`/`lab_sends`, never a parallel capture | mig `call_bot/025`; `libs/rooms/feed.py` |
| 3 | Mirror engine: message/edit/reaction/reply/file/album mirroring, both directions, over GroupSender; renders via `compose_relayed_speech`; twin map read from the feed | `libs/rooms/mirror.py`; lab wiring `apps/lab/features/rooms/` |
| 4 | `RoomTranslator` port + `GeminiTranslator` (3.5 Flash); UZ guard at seam; degrade = original + page | `libs/rooms/translator.py`; provider `libs/providers/rooms.py` |
| 5 | Webhook update surface: `allowed_updates` explicitly extended (+`message_reaction`, keep the default set otherwise); `chat_join_request` approver against the roster | `main.py` (`set_webhook`), `apps/lab/features/rooms/join.py` |
| 6 | Access §12: allowed-set union (lab operators + managers + doctors + nurses) in `_make_is_allowed`; operator-only role gate on the arrival pair; General open for talk (`no_writing_here` deleted); `flood_wait` deleted; per-room language render (the 8 `force_uz()` pins become a per-room language) | `apps/lab/features/board/__init__.py`, `board/handlers.py`, `libs/templates/topic_group.py`, all render call sites |
| 7 | Card surfaces ×N: `room_send_surfaces` table (send × room → thread/board/header ids); repaint-ALL-copies seam (generalizes fix №7's both-copies rule to 2 rooms × 2 copies); topics created WITH the card in BOTH rooms, jump buttons always green URL; twin cards linked both ways | mig `call_bot/026`; `apps/lab/services/send_service.py`, `lab_intake_service._sync_card`, `board_service.py`, `board/card_ops.py` |
| 8 | Reschedule reuses card + topic (queue §9a iii): same topic, same card, date updated, ⏳ restored, arrival buttons back; 📅 glyph retired; board card never deleted-and-reposted | `send_service.cancel_send`/`create_send` reshaped; `render.status_glyph` |
| 9 | Topic deletion removed entirely (queue §9a ii): lab sweep job, `LabOverdueTopicSource`, quiet/ceiling clocks, no-resurrection guard + tests die; shared `TopicService.sweep` stays (doctor) | `scheduled_jobs.py`, `apps/lab/services/topic_sweep_source.py` (delete), `main.py` startup pass |
| 10 | Relay teardown (queue §11 (10), §13 C→B): lab unwired from `group_confirm`, `observer_proposals`, `press_toast`, thread/unread lab arms, delivered-refs relay reads; `RelayDutyCheck` deleted (sole consumer); confirm screens gone; manager-DM lab correspondence gone; manager card keeps send/reschedule/close/program | `apps/lab/features/dialog/*`, `apps/lab/providers/dialog.py`, `libs/llm/hooks/claim_guard.py`, potential-side thread/badge lab arms |
| 11 | Narrowed brain path: only a girl-topic human message that is a REPLY TO A BOT message (or direct address, `libs.telegram.direct_address`) enters the conductor; Claude's two jobs only; answers post directly (no confirm lift); code sets `reply_parameters` always; second look = fresh vision call, image-only, once per file; lab-dob mix-up belt re-seamed onto the direct path; `SelfReportCheck` stays | `apps/lab/features/dialog/handlers.py`/`runner.py` (narrowed), `libs/flows/brain_dialog.py` call sites |
| 12 | Userbot daemon (PyroTGFork ==2.2.24 pinned + smoke test): per-environment process (dev on LAB, prod on prod) — deletion observer (marks feed, deletes twin via creator rights) + MCP command executor over a unix socket; systemd unit (dev) / compose service (prod); session = volume secret | new top-level `tooling/mcp/tg_rooms/daemon/` (code) + `deployment/` units |
| 13 | `tg_rooms` MCP: generic two-room bootstrap core (owner-supplied titles, Topics on, bot admitted + admin, permission set written, General renamed by bot on boot, General pinned among topics — live-verify first), lab arm stores the pair in `rooms`; tools `bootstrap_lab / add_manager / deactivate_manager / add_lab_operator / remove_lab_operator / sync_group_members / rename_room / set_room_photo`; join by link only; per-call profile (dev/prod), prod writes over ssh as fixed parameterised ops; local-scope registration; excluded from autonomous repair | `tooling/mcp/tg_rooms/` |
| 14 | Permissions §16: `ROOM_MEMBER_PERMISSIONS` (all 16 fields explicit) + `ROOM_BOT_ADMIN_RIGHTS` (7 of 17) in `libs/telegram/room_permissions.py`; drift-lock vs `ChatPermissions.model_fields` / `ChatAdministratorRights.model_fields`; `use_independent_chat_permissions=True`; member tags stamped on approval (behind the owner's §16 (6) yes) | `libs/telegram/room_permissions.py` + tests |
| 15 | Dead-code sweep (queue §13): (A) `cancelled_by_manager` deleted now; (C) unwire lab call sites; re-run the consumer sweep; only then (B) delete zero-consumer components | per §13's lists, re-verified by grep at execution time |
| 16 | Capture alignment: room chatter files ride the EXISTING total capture (`files` + GCS, foundation §10); the feed stores `files.id` links; Claude's answers land in `brain_dialogs` as today — the feed references, never duplicates | `libs/rooms/feed.py` + capture call sites |

## 4. Detail

### 4.1 Rooms registry (№1)

`call_bot.rooms`: `id bigint identity PK` · `owner_kind text` (`lab` today; `doctor` later — a
value, not a schema change) · `owner_id bigint NULL` (FK `lab_partners.id` for `lab` rows) ·
`language text` (`ru`/`uz`) · `group_id bigint NOT NULL UNIQUE` · `invite_link text NULL`
(the bot-created join-request link, stored after bootstrap) · `is_active boolean` ·
`created_at timestamptz`. Indexes: `(owner_kind, owner_id)`, `group_id`.
`lab_partners.group_id` is retired to backwards-read (no writer after cutover; dropped
post-big-bang, database.md §19) — the registry (`apps/lab/providers/lab.py::registry`) reads
`rooms` joined to `lab_partners` and builds `LabConfig{lab_id, name, rooms: {language: RoomRef}}`
where `RoomRef{room_id, group_id, language}`. Chat→room resolution (`_cfg_for_chat`, the guard
loop, `LabGroupFilter`) walks BOTH group ids of each lab. Adding the doctor's rooms later = rows
with `owner_kind='doctor'` + a doctor-side registry reader; no schema change (owner's generic-DB
order, queue §11 (7)).

### 4.2 Message feed (№2, №16)

`call_bot.room_messages` (append-only archive; brain_dialogs precedent — text-typed kinds, no FK
to contacts): `id bigint identity PK` · `room_id bigint NOT NULL REFERENCES rooms(id)` ·
`place text` (`general`/`girl_topic`) · `contact_id bigint NULL` · `send_id bigint NULL` ·
`thread_id bigint NULL` · `message_id bigint NOT NULL` · `author_id bigint NOT NULL` (telegram
id; the bot's own posts carry its id) · `author_kind text` (`human` / `bot_mirror` / `bot_own`) ·
`speaker_role text NULL` (roster role at write time) · `lang text` · `text text` ·
`file_row_id bigint NULL` (→ `files.id`) · `telegram_file_id text NULL` ·
`reply_to_message_id bigint NULL` · `mirror_of bigint NULL` (self-FK — the original row this row
mirrors) · `kind text` (`message` / `edit` / `reaction` / `deletion_note`) · `revises bigint
NULL` (self-FK for `edit` rows — the previous version is preserved as the older row, the owner's
history rule) · `deleted_at timestamptz NULL` (the deletion MARK — the one permitted UPDATE,
worded by the owner himself) · `created_at timestamptz`. Unique `(room_id, message_id, kind,
id)` is NOT needed — `(room_id, message_id)` gets a plain index (edits/reactions repeat it);
mirror-pair lookup index on `mirror_of`. The feed REFERENCES the existing capture (`files`,
`lab_sends`, `brain_dialogs` via flow ids in payload context) — never a second store of bytes or
brain turns (foundation §8/§10). Chatter files (a photo in conversation) go through the existing
total-capture seam so `file_row_id` is set; a capture failure degrades to `telegram_file_id`
only + page.

### 4.3 Mirror engine (№3, №4, №5)

`libs/rooms/mirror.py`, driven by lab feature handlers (`apps/lab/features/rooms/`): on an
allowed human `Message` in either room — after the guard, before/instead of any brain — the
mirror (1) writes the original feed row (speaker role from the roster union resolver), (2)
translates (`RoomTranslator.translate(text, source_lang, target_lang)`; UZ target passes
`guard_uzbek_latin`), (3) resolves the twin destination: same `place`; a girl topic maps through
`room_send_surfaces` (§4.5) to the twin room's thread, (4) posts via `GroupSender` using
`compose_relayed_speech(role, name, translated)` (`libs.telegram.speech` — the icon + bold name
+ words shape already locked by the owner), files via `send_file` / `post_file_albums` with the
SAME `file_id` (no re-upload; kind from the stored/message truth — the queue's «never assume»
rule from №1), replies via `reply_parameters` aimed at the twin of the replied-to message (feed
`mirror_of` lookup; target deleted → Telegram keeps the reply and drops the quote — identical in
both rooms, queue §11 fix shape, so nothing to do), (5) writes the twin feed row
(`author_kind='bot_mirror'`, `mirror_of=orig`). Edits: `edited_message` → append `edit` row →
re-translate → `edit_message_text/caption` on the twin. Reactions: `message_reaction` update
(bot is admin; `allowed_updates` extended in `main.py` — today's `set_webhook` passes none, so
reactions are silently absent until this lands) → `setMessageReaction` with the same standard
emoji on the twin (custom/paid emoji the bot cannot set → skip + `room_reaction_unmirrored`
INFO); reaction removal mirrors the same way (the update carries old/new lists). Deletions:
§4.7 (userbot). Ordering: the per-chat GroupSender FIFO keeps each room's twin order stable;
cross-room echo is impossible — the guard's existing `is_bot` branch drops bot-authored
messages before any handler, so a mirrored copy never re-enters the mirror. Translation
failure: post the ORIGINAL + `room_mirror_untranslated` ERROR (never drop, never block).

### 4.4 Access + language + refusals (№6, №14)

Exactly queue §12, mechanically: the union resolver (one function,
`board/__init__.py::_make_is_allowed`) reads `lab_partner_operators` + active `managers`
(manager/trainee roles) + the `call_bot/023` doctor registry (doctors + nurses) + the owner
bypass; the guard keeps its structure. The arrival pair gains the SECOND step (operator of THIS
lab — `LabPartnersRepository.is_operator`, called today only in the dialog): membership toast vs
role toast per the queue's matrix, exact strings + shapes pinned by tests. `no_writing_here()` +
its General branch and `flood_wait()` + its catch die. Language: the room's `language` drives
every render — the 8 `force_uz()` call sites become `force_lang(room.language)` (the `_t` pairs
already hold both halves); the card render (№7's per-room copies) passes the room language the
same way. `libs/telegram/room_permissions.py` holds the two explicit constants + the
model_fields drift-lock + an OFF-switch assertion test (queue §16 (7): «an assertion that
can_pin_messages is False is the only thing standing between this decision and a future ‹why
not just allow it›»). Member tags: APPROVED by the owner
2026-08-06 («да тоже делаем, на узбекском узбекская, на русском русская») — stamped at join
approval from the roster role, ≤16 chars, no emoji, and the TAG LANGUAGE FOLLOWS THE ROOM
(the §12 (2) rule applied): UZ room «laborant / menejer / shifokor / hamshira», RU room
«лаборант / менеджер / врач / главврач / медсестра» (exact words pinned at Plan);
`can_edit_tag` stays OFF so a self-written tag cannot destroy the signal (queue §16 (6)).

### 4.5 Card surfaces ×N + topics-with-card + reschedule reuse (№7, №8)

`call_bot.room_send_surfaces`: `send_id bigint FK lab_sends ON DELETE CASCADE` · `room_id
bigint FK rooms` · `thread_id bigint NULL` · `board_message_id bigint NULL` ·
`header_message_id bigint NULL` · PK `(send_id, room_id)`. `lab_sends.topic_thread_id` /
`board_message_id` / `snapshot.header_message_id` are retired to backwards-read.
`ensure_send_surface` posts, per ACTIVE room of the lab: the board card in that room's General
AND the girl's topic (created WITH the card — queue §9a (i); the blue create-on-press branch of
`topic_jump_button` dies, both jump buttons are always green URL), then the pinned topic card;
each render in the room's language. The repaint seam (`_sync_card` generalized) enumerates ALL
`room_send_surfaces` rows for the send and repaints every copy — the drift-lock demanded by fix
№7 is built here against N copies from day one (a card-editing call site outside the seam goes
red; deliberate single-copy cases keep a shrink-only allowlist). Twin cards link both ways
(green «📂 Топик» on the board card → her topic; green «🗂 Карточка» on the topic card → the
board card, rewritten in the same operation if the board card is ever re-posted — queue §12
(7)). Reschedule (queue §9a (iii)): `cancel_send(reason="rescheduled")` no longer deletes the
board card and `create_send` no longer posts a new one for a reschedule — the SAME send-surface
rows are reused: date updated, title glyph back to ⏳, arrival keyboard restored; the DB still
writes its own send row per round (history complete). The 📅 glyph is retired; the surviving
set is ⏳ 🔵 🟢 🔴 ❌ (`status_glyph` stays total with `assert_never`).

### 4.6 Sweep removal + relay teardown + narrowed brain (№9, №10, №11)

Sweep: the lab arm dies whole — `_run_lab_topic_sweep_once`, the startup pass,
`LabOverdueTopicSource`, `topic_sweep_source.py`, the quiet/ceiling clocks, `_exchange_closed`
and their tests; `TopicService.sweep` itself stays (doctor). Topics accumulate (owner accepts).
Relay teardown runs in queue §13's order — unwire (C), re-run the consumer sweep, delete only
what then shows zero consumers (B), `RelayDutyCheck` first among them (sole consumer is
`apps/lab/providers/dialog.py:57`). Manager side: the lab arms of the thread
(`track_b/thread.py` performer=lab), unread counters and the «Ответить/Прочитано» lab surface
stop; the DOCTOR arms stay untouched. The narrowed brain path: girl-topic human text enters the
conductor ONLY when it replies to a bot message or directly addresses the bot
(`is_direct_address` — the reuse card's exact purpose); everything else mirrors without a brain
turn. Claude's two jobs (queue §11 (4)): answers about an unaccepted file (the escalation forks
already land as topic lines; the reply anchor is CODE's — fix №9's seam), and ONE second look
per file on request — a fresh vision call, image only, no history, no girl name; «I don't see
it» refuses with his words. Answers post DIRECTLY (the confirm lift dies with group_confirm's
lab wiring); `SelfReportCheck` stays on the surface; the lab-dob mix-up belt survives with its
answer seam re-wired onto the direct path (same `resolve_mixup_answer` contract, no observer
proposal row). No hard-coded refusal strings anywhere in Claude's lane — including emoji
(queue §11 (4)); the code keeps the VERDICT values, logs and drift-locks.

### 4.7 Userbot daemon + tg_rooms MCP (№12, №13)

One long-running PyroTGFork (`==2.2.24` pinned; the 2.2.19/2.2.20 yanks are why — re-checked
live 2026-08-06: still the newest, Python ≤3.14) process per ENVIRONMENT, holding that
environment's ONE service-number session (volume secret): dev daemon on the LAB box (systemd
unit), prod daemon on the prod server (compose service) — decision §2.5: the session never
leaves its environment; the MCP's commands travel instead (unix socket locally, the existing
ssh channel to prod). Jobs: (a) deletion observer — on a human deletion in a mirrored room,
stamp `deleted_at` on the feed row and delete the twin via its own creator rights (decision
§2.4), `room_deletion_mirrored` INFO; (b) command executor for the MCP: create the two groups,
`toggleForum` (users-only — verified at source, queue §15 (4i)), invite + promote the bot,
write the §16 permission set (`use_independent_chat_permissions=True`), pin General among the
topics (`channels.updatePinnedForumTopic` — NOT YET PROVEN on topic 1: the FIRST daemon task is
one live probe on a dev group; failure = cosmetic skip, never a bootstrap abort), rename/set
photo on owner command. The MCP (`tooling/mcp/tg_rooms/`, stdio, local-scope registration only,
reuses `libs/` directly, excluded from autonomous repair with the whole `tooling/mcp/**` — queue
§5a) implements the queue-named tools; `add_*` writes DB rows + returns the room link (nobody
is added by id — join-request only, queue §6); `remove_*`/`deactivate_*` kick + write;
`sync_group_members` reports roster-vs-room both ways; every prod-targeted call is logged and
the forbidden prod-token calls (`logOut`/`close`/`setWebhook`/`getUpdates`) are blocked in
code. The bot's join approver (`chat_join_request` → roster union → approve/decline; both need
`can_invite_users`, held per §16 (5)) is BOT code, not the MCP's. First-call-on-fresh-env rule
(queue §14): every MCP tool checks the daemon socket first and fails with «userbot daemon is
not running — start <unit>» instead of an obscure timeout.

### 4.8 Logging + tests (cross-cutting)

Every mirror/feed/daemon flow logs `*_started`/`*_completed` pairs with `flow_run_id` +
`contact_id`/`send_id` where known (`logging-events.md` gains a rooms section; the park-wide
pairing guard applies). New surfaces keep `module=lab`. Tests: per-refusal string+shape tests
(UZ branch included) · per-lab operator isolation · mirror round-trip (message/edit/reaction/
reply/file/album; mock server — reaction + join-request update types join `tests/mock_server/`
per the Mock-parity MANDATORY rule, `/mock-sync` in the same phase) · repaint-all-copies
drift-lock · permission constants drift-lock + OFF assertions · feed reconstruction test (both
rooms rebuilt from the feed) · daemon logic unit-tested behind a fake MTProto port; the live
half (toggleForum, pin-General, deletion observe) is a LIVE-FIRE checklist at Execute on dev
rooms — a green fake proves nothing about the one thing the daemon exists to touch.

## 5. Grill results

1. **GroupSender 20 actions/min per chat vs a chatty room** — a burst beyond ~20 msg/min grows
   mirror latency unboundedly. Accepted: human rooms rarely sustain it; the FIFO absorbs bursts;
   queue-depth already logs. Revisit only on observed lag (no speculative second queue).
2. **Translation engine down / garbage** — mitigated: degrade-to-original + error-topic page
   (never drop, never block); UZ Latin guard at the seam; glossary QA rides the existing
   uz-translation-quality roadmap.
3. **Echo loop** — prevented structurally: the guard drops bot-authored messages before any
   handler; the mirror only ever sees humans. Test pins it.
4. **Reactions dark on prod** — `set_webhook` today passes NO `allowed_updates`; adding
   `message_reaction` REPLACES the default set, so the explicit list must name every type the
   bot consumes (message, edited_message, callback_query, chat_join_request, message_reaction,
   …) or a missing name silently kills a surface. Mitigated: the list is built from the
   dispatcher's registered update types (`dp.resolve_used_update_types()` + the additions) and
   drift-locked.
5. **Userbot flagged/banned or session revoked** — deletion mirroring goes dark; everything
   else stands (queue §14 already scoped this). Daemon heartbeat → error topic on silence;
   per-environment numbers keep blast radius to one environment; big-file intake credentials
   are already separated (queue §15 (5a)).
6. **Four card copies drift** — the repaint-all-copies seam + drift-lock is built BEFORE the
   mirror goes live (stage order S3 < S4); fix №7's two-copy rule proves the seam shape on the
   one-room world first.
7. **Pin-General unproven** — one live probe is the daemon's first task; failure is a cosmetic
   skip (bootstrap still succeeds). Never load-bearing.
8. **Leaked join link** — strangers raise requests, the roster declines them; links are
   revocable+re-creatable via the MCP (`rename_room`'s sibling op); no member_limit conflict
   (mutually exclusive with join requests — verified at source, queue §6).
9. **Feed growth** — text rows only; retention-forever matches brain_dialogs; no bytes.
10. **Inversion (what would guarantee failure):** translating via the shared Claude pool
    (rate-limit starvation) — excluded by §2.1; per-role Telegram rights (impossible,
    §16 (1)) — excluded by design; deleting shared components by name instead of by consumer
    sweep — excluded by §13's C→B order; a second store of messages/files — excluded by §4.2.
11. **Prerequisite feasibility** — owner-side: two service numbers + two my.telegram.org api
    pairs + prod secret placement; all owner-supplied at Execute start (🔴 at that point, not
    now). Everything else runs on existing infra (ssh path exists since 2026-06-29).

## 6. Self-review

Checked: no duplication with the queue file (decisions cited, not restated where avoidable) ·
feed/rooms shapes align with brain_dialogs/delivered_refs precedents · every queue-open point
has a decision here (§2.1–§2.6) and every queue-closed point is left closed · teardown order
(C→B) preserved · doctor branch untouched · stage order S0 (MCP+daemon+dev rooms) → S1 (DB) →
S2 (access+permissions) → S3 (cards ×N + topics-with-card + reschedule) → S4 (mirror) → S5
(brain narrowing + relay teardown + sweep removal) → S6 (dead-code sweep + spec sync) keeps
every in-between state runnable on LAB. Ambiguity found and fixed in draft: «allowed_updates
addition» rewritten as full-list replacement semantics (grill №4). Scope is large but the owner
bound MCP+rooms into one phase; the stages are the plan's decomposition.

## 7. Out of scope

Fixes №1–№10 · the doctor surface's own two-rooms adoption (future phase reuses `rooms` +
`libs/rooms/` + the MCP core with a doctor arm — built then, not now, YAGNI) · member tags
without the owner's yes · deploy/transport migration · uz-translation glossary QA (roadmap) ·
`identity-layer`/person unification (separate project).
