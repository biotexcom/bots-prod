# LAB1 — General board (system reference)

Living technical twin of `ai/surfaces/qa-assistant/lab/skills/lab-general-board/SKILL.md`. The lab side of the medical
conduit: a laboratory owns a PAIR of private Telegram forum groups — one per
language — and a board card tracks every woman sent to analyses in EACH of them.
The DB is the source of truth; the Telegram topic is a rendering rebuilt 1:1 from
`file_id` on demand. Since the two-rooms concept the topic is no longer
disposable: nothing deletes it on a timer, because it IS the conversation.

## Project layout

New layered project `lab/` (handlers → services → repositories via Dishka),
discovered by `auto_discover()`. No cross-project imports; libs/MED0 machinery is
reused as-is.

| Screen / concern | File |
|---|---|
| Board card buttons + pre-arrival file reply | `lab/features/board/handlers.py` |
| Card keyboard + glyphs + the two jump links | `lab/features/board/render.py` |
| Card body as a rich message (queue №10) | `lab/features/board/rich_card.py` |
| Program checklists (28-line surrogate, etc.) | `lab/features/board/panels.py` |
| Bilingual strings (`_t(ru, uz)`) | `lab/features/board/templates.py` |
| Callback data (`labc` prefix) | `lab/features/board/callbacks.py` |
| Group filter (chat ∈ registry) | `lab/features/board/filters.py` |
| Router build + guard wiring | `lab/features/board/__init__.py::setup` |
| Post card + status transitions | `lab/services/send_service.py` |
| Topic open / rebuild / jump-link / list toggle | `lab/services/board_service.py` |
| Rooms registry / feed / roster / mirror / translator | `libs/rooms/` (spec: `system/libs/rooms.md`) |
| Per-(send, room) surface ids | `lab/repositories/lab_rooms_repo.py` |
| Room membership + the message mirror | `lab/features/rooms/` |
| Background surface post + retry watchman (F2-29) | `lab/services/lab_send_watchman.py` |
| `lab_sends` / `lab_events` access | `lab/repositories/lab_repo.py` |
| Program/status/event enums + `LabSend` | `lab/models/` |
| Registry from `.env` | `lab/config.py` |
| Dishka providers | `lab/providers/lab.py` |
| Migrations (10 files) | `db/migrations/lab/` |
| Card twins repainted in every room | `lab/features/board/card_sync.py` |

## Storage (migration namespace `lab`)

Tables live in the `call_bot` schema; tracked under namespace `lab` in
`call_bot.applied_migrations` (`db/migrations/lab/` — 10 files, 001–010).

`call_bot.lab_sends` — one row per send:
`id`, `lab_id`, `program` (`surrogate` / `surrogate_donor` / `donor`),
`passport_file_id`, `status` (`announced` / `arrived` / `no_show` / `cancelled`),
`board_message_id`, `topic_thread_id` (NULL when no live topic), `snapshot` jsonb,
`created_at`, `last_activity_at`, plus the 1c dispatch link (mig 003):
`contact_id` (FK → `contacts`), `appointment_date`. Indexes:
`lab_id`, `status`, `contact_id` (003), `topic_thread_id` (008), the partial
index `(status, last_activity_at) WHERE topic_thread_id IS NOT NULL` (kept — the
sweep that read it is gone, the index is not worth a migration to drop), and the
partial watchman index `(created_at) WHERE board_message_id IS NULL` (010, F2-29).

`board_message_id`, `topic_thread_id` and `snapshot.header_message_id` are
BACKWARDS-READ since mig lab/012: they hold the PRIMARY room's ids, and the real
per-room ids live in `call_bot.room_send_surfaces` (`lab_rooms_repo.py`). The
columns are dropped in a later phase (`database.md` §19, two deploys).

`call_bot.lab_events` — append-only:
`id`, `send_id` (FK → `lab_sends`, ON DELETE CASCADE), `event_type`, `payload`
jsonb, `created_at`, `created_by` (operator telegram id). Indexes:
`(send_id, created_at)`, `event_type`.

Event types (`LabEventType`, 12): `announced`, `came`, `no_show`,
`topic_created`, `topic_deleted`, `topic_restored`, the LAB2 intake five —
`analysis_slotted`, `analysis_rejected`, `file_queued`, `collected`,
`collected_reported` — and `cancelled` (1d №6). Multi-statement writes (row UPDATE + event INSERT) run in one
transaction so status and the event log never diverge. The jsonb codec is
registered per connection (`_init_connection`), so dict payloads pass through
without manual encoding.

## Card states + transitions

**queue №10 (2026-08-06) — the card is a RICH message.** `rich_card.build_rich_card`
composes an `InputRichMessage` (Bot API 10.2, aiogram 3.30) that is IDENTICAL on the
board and pinned in the girl's topic; `render.card_keyboard` still owns the buttons.
Blocks, in order: the passport as `InputRichBlockPhoto` (FIRST — it renders as the
message's top image), the header paragraph, the bar paragraph (`«{bar}  »` + the
counter as a `RichTextBold` node), the state paragraph, the manager paragraph (also
bold), then the checklist as three `InputRichBlockDetails(is_open=False)` titled
RU «Анализы» / UZ «Tahlillar», RU «УЗИ» / UZ «UZI», RU «Анкета» / UZ «Anketa» — no
counts in the titles, and a group with no slots is OMITTED. Rows are
`InputRichBlockListItem(has_checkbox=True, is_checked=slot.filled)`: the typed ✅/⬜
glyphs are gone. Zone WORDING and zone ORDER are unchanged from the caption it
replaced — `rich_card` calls `intake_render`'s three zone seams (`header_line` ·
`card_state_zone` · `checklist_groups`) rather than re-deriving any string, and
`tests/apps/lab/features/board/test_rich_card.py` pins the layout. The panel program
glyph is per-program (🤰 / 👑 (ф4) / 👶 — fix-2: 👶 replaces 🥚 everywhere).

Three consequences of the container change:
- **no `parse_mode`** — formatting is a NODE, so a `<b>` would render literally; the
  1024-unit caption budget and its deterministic degrade are gone with it, and a long
  pseudonym no longer costs the operator the checklist;
- **no bot-side expand state** — the CLIENT opens a collapsed group, so the `[📋]`
  toggle, its four callback actions, `BoardService.toggle_list`/`toggle_topic_card`
  and the persisted `LabSnapshot.board_expanded` are all DELETED. `board_keyboard`
  is what survives them (the confirm back-out needs the action row rebuilt);
- **`is_open=False` is INPUT-ONLY** — Telegram accepts it and never echoes it back
  (proven live 2026-08-06), so every repaint re-sends the WHOLE tree; the collapse
  preference travels with each edit rather than being stored by us.

**F2-34+доп — the header date:** a live card (`announced`/`arrived`) shows
`send.appointment_date`.

**fix-3 §4.17 (item r) — the collapsed card is THREE ZONES** (`intake_render`:
`_header_name` · `_state_zone` · the manager line), with the date INSIDE the
state line, no middle dots and no parenthesised dates:

| Status | Card zones (the checklist always follows, collapsed) | Keyboard (board) |
|---|---|---|
| `announced` | `🤰 Surname I.` · RU «Ждём 25 июля» / UZ «25 iyul kutyapmiz» · manager | `[📂 Mavzu]` · `[✅][❌]` |
| `arrived` (nothing in yet) | header · `⬜⬜⬜⬜⬜⬜⬜⬜` + **RU «0 из 35» / UZ «0 / 35»** + RU «Пришла 27 июля» / UZ «27 iyul keldi» · manager | `[📂 Mavzu]` |
| `arrived` (filling) | header · `🟩🟩🟩⬜⬜⬜⬜⬜` + **12 / 35** + the came line | `[📂 Mavzu]` |
| collected | header · full bar + RU «Всё собрано 30 июля» / UZ «Hammasi yig'ildi 30 iyul» · manager | `[📂 Mavzu]` |
| `no_show` / `cancelled` | header · RU «❌ Не пришла 25 июля» / UZ «❌ Kelmadi 25 iyul» — or RU «❌ Отменено 26 июля» / UZ «❌ Bekor qilindi 26 iyul» — and NO bar | `[]` — ALWAYS empty (F2-40: no recreate button, ever, regardless of any past `topic_created` event) |

The pinned TOPIC copy renders the same tree with an EMPTY keyboard: it already
lives inside the topic, so it needs no Mavzu button and (since queue №10) has
nothing else to carry.

The bar is `intake_render.progress_bar(filled, total)`: 8 cells, `filled/total`
scaled, one filled slot always lights one cell, `total == 0` renders no bar. The
counter beneath carries the real number.

**fix-3 §4.10 (item j) — the header date is the date of the DEFINING FACT**,
resolved once per render by `apps/lab/features/board/card_dates.py::
card_dates_for` into a frozen `CardDates(closed_at, came_on)`: waiting → the
planned `appointment_date` · ARRIVED → the CAME day (`LabRepository.came_at`,
Tashkent) · COLLECTED → `snapshot.collected_at` · NO_SHOW → the MISSED
`appointment_date` (never the press day; `closed_at` only as a fallback) ·
CANCELLED → `closed_at`. The cancelled tombstone renders the SAME card with its
keyboard stripped.

**The HTML boundary now has THREE classes, not two** (drift-lock:
`test_card_parse_mode_boundary.py`). The CARD carries NO `parse_mode` at all
(queue №10). The per-file replies stay **Telegram HTML**: every per-verdict
status word is bold (F2-50, all 12 `_STATUS_LINES` — the one exception is
`MISSING_FOLLICLE_COUNT`'s UZ variant, which bolds only the summary clause
before the em dash), and every embedded free field (`file_reply`'s
`seen_description`/`duplicate_of_name`) is HTML-escaped at its own boundary;
F2-50 moved the per-file outcome reply
(`lab_intake_service._post_outcome_reply`) to HTML too. Operator/ladder/dialog
text stays PLAIN. Both card sends AND edits still route through
`board/card_ops.py` (`post_card_photo` / `edit_card_caption` /
`edit_card_rich_raw`) — the names and call sites are unchanged, the wire under
them is `sendRichMessage` / `editMessageText(rich_message=…)` through
`GroupSender`.

**F2-54 — RETIRED at queue №10.** It persisted `LabSnapshot.board_expanded` so a
repaint would not close a list the operator had opened. The rich card answers the
same need structurally: every repaint carries all three groups collapsed and the
CLIENT remembers what it had open, so there is no state to lose. `board_expanded`,
`LabRepository.set_board_expanded` and both toggle services are DELETED;
`LabSnapshot` stays tolerant of unknown keys, so an old row that still carries
`board_expanded` parses without error.

Every render forces Uzbek (`render.force_uz`). The `[📂 Mavzu]` button on the
`announced`/`arrived` card has two states (§4.10): 🟢 a `url=` deep-link
straight into the live topic when the thread is known, or 🔵 a `TOPIC`
callback that (re)creates the topic and repaints the button to 🟢
(`refresh_board_keyboard`). **F2-32 retired the eager topic** — a fresh
`announced` card's Mavzu is ALWAYS 🔵 at send time now (see Topic lifecycle
below for the 3 lazy triggers that create it). Since queue №10 Mavzu takes the
top row of its own, and the topic-pinned card carries no keyboard at all. No
dots animation anywhere in the group — the pinned
card edits only on events, and the per-file reply ladder (⏳→👀→🧾→verdict,
lively rotating pools per fix-2a item 11; the pack-aware anchor per item 12)
carries in-flight signal.

Confirm flow (writes nothing until commit): `arr`/`nsh` only swap the keyboard row to
a confirm row; `cxl` restores it; `arr_ok` → `mark_came`, `nsh_ok` → `mark_no_show`.

## Topic lifecycle + sweep

- **F2-32 — 3 lazy triggers, no eager create.** The personal topic is created
  the FIRST time one of 3 triggers fires, all calling the SAME
  `board_service.open_topic` create/rebuild method (never a separate
  topic-creation code path): (1) `SendService.mark_came` ("Keldi") — opens the
  topic if `topic_thread_id is None`, re-fetches the send so the immediate
  board-card repaint + topic-rename branch reflect the fresh thread; (2) the
  first delivered question (`board_service.deliver_message` → `open_topic`);
  (3) the board's blue `📂 Mavzu` callback (unchanged mechanics — item 6's
  button-press fast shell). A fresh `announced` card's Mavzu is therefore
  ALWAYS 🔵 (blue callback) — there is no eager 🟢 state at send time anymore.
  `create_send` posts ONLY the board card (F2-29, below); no topic-creation
  code runs at send time at all.
- **Create / rebuild** (`board_service.open_topic`): `ensure_personal_topic`
  returns the live thread (Redis cache) or creates one (SET-NX lock serializes a
  race), passing the program icon (`PROGRAM_TOPIC_ICON`: 🤰/🤰/👶 by program, fix-2
  §4.12), and the press then BINDS it (`set_topic_thread` → `topic_created` /
  `topic_restored`) and returns. fix-3 §4.16 (item q): the pinned unified card
  that anchors the topic (`build_rich_card`, its groups **collapsed** — fix-2a
  item 5 — with no keyboard, pinned, its id persisted via
  `set_header_message_id`) is posted
  BEHIND the press by `fire_topic_anchor` → `BoardService.ensure_topic_anchor`,
  which is idempotent on `snapshot.header_message_id`. The watchman sweep
  re-attempts every bound-but-anchorless topic
  (`LabRepository.pending_anchor_sends`) and pages ONCE past ten minutes
  (`lab_topic_anchor_stuck`); a delivery into a topic whose anchor has not
  landed drops its native reply quote (`lab_deliver_quote_dropped`). The topic title glyph
  reads **status + slot completeness** (fix-2a item 10, `render.status_glyph`):
  ⏳ announced · 🔵 arrived+incomplete · 🟢 arrived+complete — and, since lab-one
  §4.2, a DISTINCT mark per ending rather than one shared ❌ (`ClosedGlyph`,
  `render.py`): 🔴 no-show · ❌ cancelled · 🟢 collected. **📅 is RETIRED**: a
  reschedule keeps her card and her topic and puts ⏳ straight back, so «closed,
  and it was a reschedule» is a state nothing can be in. `status_glyph` lost its
  `cancel_reason` parameter with it, and `LabRepository.cancel_reason` — a query
  that existed only to keep 📅 stable across a later repaint — is deleted. A closed round now keeps its
  topic for hours, so the title has to say WHICH ending it was — reading a list of
  surviving rooms is only possible if the endings look different. `status_glyph` is
  TOTAL over `LabSendStatus` (`assert_never` at type-check and runtime), so a new
  status cannot silently inherit someone else's glyph.
  Format `⏳/🔵/🟢/🔴/❌ Фамилия И.О. (Manager)`, clamped to 128 chars, NO file
  counter. The rename runs in EVERY room, each title under that room's own
  `force_lang` (`send_service.py::_rename_topic` → `_rename_one_topic`, one
  room per call so a failure in one never stops the other).
- **A closing event does NOT delete the topic (lab-one §4.1/§4.2), and now
  nothing else does either.** `mark_no_show` and the reasoned-close path only
  CLOSE: the board card and the topic title take a closed glyph (`ClosedGlyph`)
  and the room keeps living.
- **The 12h/5h/48h sweep is GONE (queue §9a ii).** `topic_sweep_source.py`, the
  `lab-topic-sweep` job, its `main.py` startup catch-up pass, the DI provider and
  `LabRepository.overdue_topics` are all deleted, and so is the
  `lab_topic_sweep_started`/`_completed` event pair. Her topics ACCUMULATE. The
  sweep made sense while a topic was a scratch surface nobody read twice; it is
  the conversation now — the whole reason the pair of rooms exists — so deleting
  it on a timer deleted the thing the feature is for. A room somebody may still
  need to read is not rubbish.
  This removed a CALLER, not a mechanism: `libs/topics/topic_service.py::sweep`,
  `DoctorOverdueTopicSource` and the doctor's own `doctor-topic-sweep` job are
  untouched (`tests/apps/lab/test_sweep_is_gone.py` pins both halves).
- **A topic can still go missing — by HAND.** `LabRepository.mark_topic_swept`
  survives for exactly that: `board_service.deliver_message` catches
  «thread not found», aligns DB truth, drops the Redis cache and rebuilds 1:1
  through the same F2-32 lazy path (`lab_deliver_thread_gone`).
- **Reliability**: only the bot deletes; "thread not found" is treated as
  already-gone; a stale `file_id` on rebuild posts a placeholder, never crashes
  (all in MED0 `TopicService`).

## Two rooms (the concept, T24–T33)

A laboratory owns a PAIR of rooms — one per language — and every surface below
exists in EACH of them.

- **A lab is its rooms.** `LabConfig.rooms` is a `{language: RoomRef}` map built
  at startup by `providers/lab.py::registry` from `call_bot.lab_partners` joined
  to `call_bot.rooms`. A lab with NO room rows is ABSENT from the registry rather
  than roomless, so an unbound bot routes nothing — exactly what an empty
  registry always did. `rooms_in_order` (sorted by language) is what «post into
  each room» iterates; `primary_room` is the lab's OWN language and is still what
  the not-yet-migrated single-surface call sites resolve.
- **A send's surfaces are per (send, room)**
  (`repositories/lab_rooms_repo.py::LabRoomsRepository`, mig lab/012):
  `thread_id`, `board_message_id`, `header_message_id`. `ensure_send_surface`
  loops the rooms and posts each room's board card, idempotent on the persisted
  row; `open_topic` creates her topic in each (its Redis key is
  `send:{id}:room:{room_id}` — one key across two chats would hand the second
  room a thread id that does not exist there); `ensure_topic_anchor` pins the
  card in each, idempotent per (send, room).
- **ONE seam repaints EVERY copy** (`features/board/card_sync.py::sync_card_copies`):
  up to four cards today, each under its room's `force_lang`, each through
  `card_ops`, each room independent so a lost copy in one is re-posted without
  touching the other. A card-editing call site OUTSIDE the seam is a drift-lock
  violation (`tests/apps/lab/test_card_edit_seam_drift.py`, shrink-only
  allowlist). Within a room the BOARD copy is painted first and the TOPIC copy
  second, because the topic card's 🗂 link carries the board card's message id.
- **The two cards are twins, linked both ways** (queue §12 (7)): the board card
  carries RU «📂 Топик» / UZ «📂 Mavzu» → her topic, the topic card carries
  RU «🗂 Карточка» / UZ «🗂 Kartochka» → her board card. Both are green
  (`style="success"`) URL buttons — a callback would offer to create what already
  exists. `render.py::card_url_for` is `jump_url_for`'s twin; both compute
  `t.me/c/<internal>/<id>` through the one `jump_link`.
- **A reschedule REUSES her card and her topic** (queue §9a iii).
  `cancel_send(reason="rescheduled")` marks the row cancelled and touches NO
  surface — no delete, no tombstone, no closed title. `create_send(reschedule_of=…)`
  then adopts them: `LabRepository.adopt_surfaces` moves the backwards-read
  columns and `LabRoomsRepository.transfer_surfaces` the per-room rows, each in
  ONE transaction that leaves the old send owning nothing (two live sends pointing
  at one message id is what makes a repaint hit the wrong card). The adoption is
  SYNCHRONOUS inside `create_send`; only the repaint is backgrounded. Any OTHER
  cancel reason keeps today's tombstone.
- **The room decides the language** (T28). Every render entrypoint calls
  `render.py::force_lang(<its room's language>)`; no leaf re-pins one.
  `render.OPERATOR_ROOM_LANGUAGE` is a NAMED transitional constant for the six
  operator-pipeline sites that still work from a `send_id` alone.

## Board ↔ topic sync

On `mark_came`, the board card edits to the arrived state and — if a topic exists —
the topic title is renamed via `edit_forum_topic` to carry the new completeness glyph
(🔵→🟢; name only; `icon_custom_emoji_id` OMITTED so the program icon is kept; a «not
modified» no-op is quiet). During intake,
`_sync_card` keeps BOTH the pinned topic card and the board card in step from the
snapshot, each edit carrying its keyboard (a caption edit without `reply_markup`
would strip the buttons).

**A lost twin is re-created, not skipped (fix-4 F2-62).** The owner asked for the
doctor's twin-card rule to hold here too: «сегодняшняя подавленная-"benign" ветка
`lab_card_sync_failed` на WARNING — кандидат на то же правило "пересоздать, не
пропустить"». `features/board/card_ops.py::edit_card_caption` (and its
`edit_card_rich_raw` core — `edit_card_caption_raw` until queue №10) now RETURN
whether the edit landed; a copy that did
not is paged `lab_card_copy_lost` at ERROR and re-posted by
`lab_intake_service.py::_recreate_card` — post → (topic only) pin → rebind the
fresh id via `set_header_message_id` / `set_board_message_id`. A send whose TOPIC
itself is gone is not re-posted here: `open_topic` rebuilds it lazily (F2-32).
Only a card that EXISTED and vanished is recreated; a send with no board card yet
is the normal pre-surface state and belongs to `SendService.ensure_surface`.
The two posting sequences are re-implemented rather than called —
`LabIntakeService` is APP-scoped while `BoardService`/`SendService` are
REQUEST-scoped — and its docstring names both twins plus the extraction point.

## Config + registry (DB — `lab_partners`)

Since 1c the registry lives in the SHARED `call_bot.lab_partners` table
(mig `call_bot/019_lab_partners.sql`; columns incl. `group_id`,
`board_topic_id`, `language`, and since 1d `general_topic_id` —
mig `call_bot/020_lab_general_topic.sql`; the dead `panel` column was DROPPED in
mig `call_bot/021`, fix-2 §4.13). `registry_from_partners`
(`apps/lab/config.py`) assembles `dict[int, LabConfig]` at startup — an empty
table yields an empty registry, so the lab router matches no chats. Adding a
real lab = a `lab_partners` row + an enrolled operator
(`lab_partner_operators`) + bot restart; no `.env` edit.

**fix-2a item 13 — the board lives in General «Анализы».** The board no longer uses
a dedicated `board_topic_id` topic: at startup `board/setup()` → `_bootstrap_boards`
renames Telegram's built-in **General** topic (`message_thread_id = 1`,
`GENERAL_THREAD_ID` in `libs/topics/topic_service.py`) to the board title via
`bootstrap_board` → `GroupSender.edit_general_forum_topic` (failure-isolated — a
misconfigured group never breaks startup). fix-3 §4.18 (item s) deleted the
instruction post that used to follow it: the rename is the WHOLE bootstrap now,
and a restart adds nothing to the operators' screen.
New girl cards post to thread 1; the guard + handlers compare against
`GENERAL_THREAD_ID`. The `board_topic_id` / `general_topic_id` columns stay
(backward-read, no writer).

## Access

`TopicGroupGuard` (MED0) on the lab router: `is_allowed(chat_id, user_id)`
resolves the operator manager from the container per check and applies
`board/__init__.py::_make_is_allowed` — the `lab_partner_operators` whitelist for
this `lab_id` (`LabPartnersRepository.is_operator`), plus an ACTIVE-OWNER bypass.
The `laboratory` manager role is retired (1c §4.9); a chat that maps to no lab is
refused outright. fix-3 §4.19 (item t): the board/General thread holds BOT CARDS ONLY —
the guard deletes EVERY human message there, text or media, allowed operator
included; a non-operator still gets `no_access`. **lab-one §4.7 changed the
manners of that deletion.** The human's message is no longer deleted INSTANTLY:
the hint posts first, then BOTH ids ride one `schedule_delete` at the default 3 s
(the DM content-filter pattern, `middleware.md` §11), so the writer sees the rule
beside the message it answers instead of watching their own text vanish. The belt
is kept — the guard still returns before any handler, so a file in General never
reaches paid intake during its 3 s of life. The hint text is now
`TopicGroupTemplates.no_writing_here()` RU «🔴 Здесь писать запрещено» / UZ
«🔴 Bu yerda yozish taqiqlanadi» (owner wording): it states the rule rather than
directing traffic. `write_in_girl_topic` is deleted (grep empty). The `board_files_pass` flag and the girl-less general Q&A that
used to live here are gone with it (`general_message_deleted` at INFO). The board is deliberately NOT a Telegram-closed topic. The
trainee dialing surface is restricted to the `trainee` role so a `laboratory`
operator can never reach it.

**F2-61 — service-message cleanup (fix-2):** a DELETABLE service plaque
(`DELETABLE_SERVICE_TYPES` in `libs/telegram/service_messages.py` — join/leave,
owner change, title/photo, pin, timer, background, boost, topic edits, video-chat)
is deleted ON SIGHT in the guarded group (`_on_message`'s first branch, BEFORE the
is-bot check, so bot-authored pin plaques go too) via supervised fire-and-forget
`spawn_service_delete`; a rights loss pages ONCE per chat (F2-01, `_FORBIDDEN_PAGED_CHATS`).
The creation plaques (`UNDELETABLE_SERVICE_TYPES` = `forum_topic_created` /
`*_chat_created`) are undeletable by anyone and stay ignored (`group_message_ignored`).
The three groups grant `can_delete_messages` (verified live 2026-07-24).

**General relay press (F2-53 §8):** a General `RELAY_OUT` ✅ (`dialog/handlers.py::
_run_general_relay`) STRIPS the pressed keyboard via the injected `GroupSender`
(never deletes; `observer_confirm_keyboard_stripped`) once the recipient resolves —
an unresolvable recipient refuses first, keyboard intact. Every lab INPUT line now
carries a `[#id]` tag (`runner.py::_compose_prompt`) so the brain can only anchor a
`[[REPLY:#id]]` to an id its input exposed (F2-12/F2-52); the known-id set is the
FSM `seen_message_ids` list (current + past batches, cap 500).

## f8b — deliveries map + reply resolution (girl topics)

`board_service.py::deliver_message` (`_post` returns `(text_msg_id, file_msg_ids)`) writes to `call_bot.delivered_refs` (row 16): one `manager_msg` ref for the text (`ref={sender_id, event_id: null}`) + one `file` ref per posted file. A `sender_id` kwarg (the person whose words these are) rides down from the producer/RelayExecutor. General deliveries store `thread_id=NULL` (C4). All writes ride the degrading `record_delivered_ref` (C15). On a lab GIRL topic, the batch runner (`runner.py::_resolve_lab_replies`, `send is not None` — C13) resolves each incoming reply against the map, so a reply onto a bot-delivered file composes `(reply to: file N — label)` into the INPUT (`delivered_refs.reply_line_suffix`). **f8c:** `_resolve_lab_replies` now runs on the General thread too (the `send is None` early-return dropped), and a General `RELAY_OUT` confirm reads a reply-ref back to its recipient — a `manager_msg` ref's `sender_id` (manager route) or its stored `RelayOrigin` (doctor route, `delivered_refs.latest_with_origin`). See `system/apps/doctor/observer.md` (f8b — file triage; f8c — LAB PARITY).

## Bot API surface

`createForumTopic`, `deleteForumTopic`, `editGeneralForumTopic` (board bootstrap →
General «Анализы», fix-2a item 13), `editForumTopic`, `pinChatMessage`,
`editMessageCaption`, `editMessageReplyMarkup`, `sendPhoto`, `sendMessage`
(jump-link + hints). Admin prerequisites (manual, per group,
post-phase): a private supergroup with Topics enabled, the bot promoted admin
with `can_manage_topics` + `can_restrict_members` + `can_delete_messages`.

## Receive milestones → the manager (1d)

`SendService` takes an optional `CandidateLabSink` (`libs/lab_link`): on
`mark_came` → `sink.lab_came`, on `mark_no_show` → `sink.lab_no_show` (both
at `business_today()`); `LabIntakeService._report_collected` sends
`analyses_collected` with the serialized deviations. Sink calls are isolated
(`_report_milestone` catches + logs) — a potential-side failure never breaks
the lab flow. The manager-side effects: `docs/system/apps/potential/lab-receive.md`.

`cancel_send(send_id, *, reason)` (1d Task 10; reschedule half rewritten T33,
close half rewritten 2026-08-07) — the manager's reschedule/close reaches the
lab as a CANCELLED status (`LabSendStatus.CANCELLED` + `LabEventType.CANCELLED`),
idempotent (`lab_send_cancel_noop`). The girl's topic is NEVER deleted; the two
paths diverge by reason. `reason="rescheduled"` touches NO surface at all — the
card and the topic survive the close and the replacement send adopts them (the
§reschedule block above: `create_send(reschedule_of=…)` → `adopt_surfaces` +
`transfer_surfaces`). Any other reason (a terminal close, no replacement)
renames the topic ❌ and repaints EVERY room's copy — per room, so one room's Telegram transient never blocks the next room's repaint (`lab_card_copy_repaint_failed`) — of the card into the
tombstone (`BoardTemplates.cancelled_by_manager()` — RU «❌ Отменено» / UZ
«❌ Bekor qilindi») through the `_sync_cards` seam — the same seam
`mark_no_show` uses — so `card_keyboard` returns no rows anywhere and no copy in
any room is left pressable (guard:
`tests/apps/lab/services/test_cancel_in_both_rooms.py`). A card is a SCREEN and
can be stale, so the transition has its own floor: an arrival / no-show press on
a round that already ended — cancelled, no-show OR collected — is refused,
unwritten, with the `BoardTemplates.round_already_closed()` popup
(`SendService._round_is_closed` reads `LabRepository.closing_event_at`, the same
closing-event fact `BoardService._ensure_channel_open` refuses topic rebuilds
on). The `reason` set is the closed `LabCancelReason` Literal (`libs/lab_link`).

`BoardService.deliver_message(*, lab_id=None, send_id: int, text_uz, files, …)`
posts a manager message into the GIRL'S topic. fix-3 §4.19 narrowed `send_id` to
required: the General destination is gone, so `deliver_to_topic` / `ask_lab`
refuse (`NOT_DISPATCHED_YET`) for a girl with no live send, and the doctor relay
keeps its proposal pending with a `relay_lab_no_send` page.

## Lab dialog (Q&A composer, 1d Task 15 · conductor ф5а · observer f7)

`apps/lab/features/dialog/` — operator TEXT in a GIRL'S topic is ENQUEUE-ONLY on the
per-topic conductor (`system/libs/flows/topic-turns.md`); the batch runner
(`runner.py::build_lab_batch_runner`) composes ONE turn per burst on the
`brain_dialog` engine (`LabDialogProcessManager`,
`RedisSessionStore(surface="lab")`, `LabOperatorPool`; provider
`apps/lab/providers/dialog.py`). `dialog_key` = `send.id`; the general key
`-lab_id` died with the General questions (fix-3 §4.19), and a line that still
reaches the runner from General is dropped LOUD (`topic_batch_dropped_general`). First-turn prompt: `ROLE: lab-dialog` + PLACE + the
observer STATE lines for THIS topic (f7 — `runner.py::_with_observer_head`;
see `system/apps/doctor/observer.md`) + ОЖИДАЕТСЯ + INPUT (raw lines with
inline reply quotes). Observer semantics (f7): `observer=True` deps (an unsure
raise gets `[✏️][◀]`), the posted reply writes a fate row (surface `lab`).

**T41/T42 — the confirm screen and the relay-duty belt are GONE.** An operator
pressing ✅ on his own words was a button between the room and the manager that
added nothing: the words were already on screen, written by the person who wrote
them. `ObserverSeam.confirm_screen=False` (set in `runner.py::_lab_observer_seam`)
makes `libs/flows/brain_dialog.py::_reply_keyboard` return no keyboard even for a
`[[CONFIRM]]` reply, the lab runner no longer calls
`libs/flows/group_confirm.py::run_turn_with_confirm_lift` (the DOCTOR still does),
and `_run_lab_confirm` / `_confirm_gate` / `_commit_lab_verdict` /
`LabConfirmDeps` are deleted. `[[CONFIRM]]` left the lab-operator brain with them,
and the two drift-locks that pinned it shrank in the same change
(`tests/libs/llm/test_brain_marker_drift.py`, `test_lab_providers.py`).

What the press USED to do that nothing else did is the sink write that lights the
manager's card badge. It moved to the moment the answer is POSTED:
`FateHookSeams.answer_posted` (`libs/flows/fate_seams.py`), wired in
`_lab_observer_seam::_answer_posted` and dispatched by the shared fate hook BEFORE
any repo touch, so the manager learns of the answer even when the analytics path
fails. `lab_dialog_completed` moved there too.

The relay-duty belt is deleted outright (T42 unwired it, T44's sweep found no
consumer): `RelayDutyCheck`, `_relay_duty_violation`, `LAB_OPEN_QUESTION` and
`OpenQuestion` are gone, and `tests/apps/lab/test_relay_is_gone.py` keeps them
gone. Its whole premise was «the answer never leaves this room, so raise the
confirm instead» — with the two rooms, the manager READS the Russian room, and an
answer leaves by being said.

What SURVIVES is `SelfReportCheck`, the surface's one seatbelt, now discharging
`travels_out` by REPLY rather than by a button: `relay_by_reply=True`
(`apps/lab/providers/dialog.py`), and `claim_guard.py::_is_silent_pass` reads both
shapes of silence — an explicit `[[SILENT:]]` line, and an empty body once every
marker is stripped. Reading `is_confirm` there would have blocked every correct
reply the moment the marker left the brain. Turn budget `max_turns` 6, unchanged.

**T40 — only a line ADDRESSED to the bot wakes Claude.**
`handlers.py::submit_lab_dialog_line` (the handler body, extracted so the decision
is testable without a container) submits to the conductor only when
`libs.telegram.direct_address.is_direct_address` is true — a reply to OUR bot, or
his `@username` / name in the text. That is the SAME predicate the doctor surface
flushes on, so «addressed» has one definition in the tree. Everything else is
logged `lab_dialog_line_not_addressed` and dropped; it is NOT lost, because the
mirror ran first and never consumes. The quiet clock is touched either way.
Every line that does enter is `urgent=True` — the debounce now applies only to
the lines this handler drops before they are queued.

**Files keep the intake path** (the board router wins first-match; the dialog
handles TEXT only). fix-3 §4.19: a file in the General thread is deleted by the
guard. Router priority: `lab_rooms=0`, `lab_board=1`, `lab_dialog=2` — the mirror
router runs FIRST and hands the message on with `SkipHandler`, which is what keeps
the board's file intake and the dialog's brain entry alive.

## Logging

`module=lab`. Business events at INFO with `send_id` + `flow_run_id`:
`lab_send_created` (`*_started`/`*_completed`), `lab_came`, `lab_no_show`,
`lab_send_cancelled` (+ `lab_send_cancel_noop`), `lab_dialog_started/turn/
confirmed/completed`. The sweep logs through the SHARED
`libs/topics/topic_service.py::sweep` as `topic_sweep_run` (with a `deleted` count),
not a lab-specific event. Raw button/message capture is inherited from
`BehaviourLogMiddleware`. Full registry: `docs/system/apps/lab/logging-events.md`.

## Scope boundary

LAB1 has no file recognition (vision = LAB2), no manager-side producer/wiring
(LAB3), no `N/M` collected counter or green «collected» state. A file dropped in
a personal topic before arrival gets the 🔴 "she has not arrived yet" reply.


## Resumable send surface + background post (fix-1 F2-27/F2-28, F2-29)

`SendService.ensure_send_surface(send_id, *, resumed=True, snapshot=None)`
posts the board card when `board_message_id IS NULL` (then
`set_board_message_id`) — the topic half is no longer part of this method's
job post-F2-32 (topic creation is fully lazy, see the 3 triggers above). It
is safe to call any number of times (idempotent — the `IS NULL` gate is the
whole contract).

**F2-29 — the manager's confirm never waits on the board-card POST.**
`create_send` no longer awaits `ensure_send_surface` inline: it fires a
supervised background task (`lab_send_watchman.fire_lab_surface`) and returns
immediately after the DB commit. The inline attempt swallows the 6 EXPECTED
transient Telegram exception types (`TelegramBadRequest`/`Forbidden`/
`NotFound`/`NetworkError`/`ServerError`/`RetryAfter`) at WARNING — never a
page on the first try (`libs.telegram.transient_retry` deliberately excludes
SEND methods, so a `send_photo` network blip has no session-level retry of
its own). The live failure this closes: a board-card crash after the DB
commit left «пол-отправки» — a send row with no card, invisible to everyone.

**`LabSendWatchmanService`** (`apps/lab/services/lab_send_watchman.py`,
`scheduled_jobs.py` — every 2 min, `CronTrigger(minute="*/2")`) is the SOLE
retry/escalation path: `run_sweep_once` re-attempts every send whose board
card is still missing past a 2-minute in-flight window
(`LabRepository.pending_surface_sends`, `board_message_id IS NULL`), and a
row still stuck 10 minutes after creation (owner-decided verbatim) pages the
error topic ONCE (`lab_send_surface_stuck`, F2-01 one-page-per-stuck-row,
re-arms on recovery — mirrors `apps/potential/services/doctor_dispatch.py`'s
`_page_row` contract). Events: `lab_send_surface_backgrounded` (create_send
fires the task), `lab_send_surface_posted` (the post lands — either
attempt), `lab_send_surface_inline_attempt_failed` (WARNING, swallowed
transient), `lab_send_surface_sweep_started`/`_completed`,
`lab_send_surface_stuck` (ERROR, paged), `lab_send_surface_sweep_item_failed`
(a genuinely unexpected per-row exception, sweep isolation),
`lab_send_surface_task_failed` (ERROR — an unexpected exception escaped the
background task; the supervision done-callback).
