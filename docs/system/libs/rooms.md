# System — libs/rooms

Technical twin of the two-rooms machinery: the registry, the append-only feed, the roster, the member tags, the translator port and the mirror. Source of truth: `libs/rooms/` code.
Cross-links: `system/apps/lab/general-board.md`, `system/apps/lab/intake.md`, `system/tooling/tg-rooms-mcp.md`, `system/libs/lab-link.md`.

Shared by `apps/lab` today and `apps/doctor` later — which is why it lives in `libs/` rather than inside either app.

## Screens ↔ files

| Concern | File · symbol |
|---|---|
| The vocabulary (languages, kinds, `RoomRef`, `RoomRow`) | `libs/rooms/models.py` |
| The `call_bot.rooms` registry | `libs/rooms/repo.py::RoomsRepository` |
| The append-only record of both rooms | `libs/rooms/feed.py::RoomFeed` |
| Who may be in a room, and as what | `libs/rooms/roster.py::RoomRoster` |
| The member tag per role + language | `libs/rooms/tags.py::tag_for` |
| One line into the other language | `libs/rooms/translator.py::RoomTranslator` / `GeminiTranslator` |
| Carrying messages, edits and reactions across | `libs/rooms/mirror.py::RoomMirror` |
| The bot's own words in every room | `libs/rooms/mirror.py::RoomMirror.post_both` |
| DI (listed BY HAND in `get_libs_providers()`) | `libs/providers/rooms.py::RoomsProvider` |
| The lab's join-request handler | `apps/lab/features/rooms/join.py` |
| The lab's mirror handler | `apps/lab/features/rooms/handlers.py` |

## The vocabulary

Closed sets are types, never bare strings (`libs/rooms/models.py`):
`RoomLanguage = Literal["ru","uz"]` · `RoomPlace = Literal["general","girl_topic"]` ·
`CardCopy = Literal["board","topic"]` · `OwnerKind{lab,doctor}` ·
`FeedKind{message,edit,reaction,deletion_note}` · `AuthorKind{human,bot_mirror,bot_own}`.
`RoomRef(room_id, group_id, language)` is the narrow view most callers want;
`RoomRow` is the full `call_bot.rooms` row and exposes `.ref`.

## Storage

`call_bot.rooms` (mig `call_bot/027`) — `id`, `owner_kind`, `owner_id`, `language`, `group_id`, `invite_link`, `is_active`. One row per chat the bot speaks in. `RoomsRepository.by_group_id` is how an update learns which room it came from; `active_for(owner_kind, owner_id)` is the startup snapshot the lab registry joins.

`call_bot.room_messages` (mig `conduit/012`) — the append-only feed. `append` is the ONLY INSERT; an edit writes a NEW row that `revises` the old one; `mark_deleted` is the single permitted UPDATE and stamps a time while leaving every word in place. `twin_of(room_id, message_id)` finds the copy in the other room from EITHER end of the pair (a mirrored line points at its origin through `mirror_of`; the origin points at nothing), and `rows_for_room` is keyset-paged, never OFFSET.

`call_bot.room_send_surfaces` (mig `lab/012`) — one row per (send, room): `thread_id`, `board_message_id`, `header_message_id`. It lives in `apps/lab` (`repositories/lab_rooms_repo.py`) because it FKs `lab_sends`; `libs/rooms/mirror.py` reaches it only through the `SendSurfaces` Protocol, so `libs` never imports `apps`.

## The roster (C3, C18)

A room holds lab operators, managers/the owner, doctors and nurses at once, and each profession lives in its own table. `RoomRoster` unions all four in ONE query — `role_of` / `is_allowed` run on every update that reaches a room, so four round-trips was never an option. The UNION order is load-bearing: a person in two tables reads as the more specific clinical role (a doctor who also holds a manager row is a doctor in the room). Callers that STORE the role resolve it at WRITE time, so a later role change never rewrites who somebody was when they spoke.

## The mirror (T35–T38)

`RoomMirror.mirror_message(origin=, twin=, msg=)` is the whole surface for a human line. `MirrorMessage` / `MirrorReaction` / `BotText` are frozen records of PRIMITIVES — no aiogram type crosses the seam (`handlers.md` §3), so the engine tests without a Telegram object anywhere.

Order, and each step is a rule:
1. **The feed row for the ORIGIN is written FIRST**, before the twin is posted — a failed post leaves a recoverable row rather than a lost line.
2. **The twin's place is resolved.** General maps to General; a girl's topic maps through `room_send_surfaces`, because her topic in the twin room is a different thread id in a different chat. No such place yet → the line is SKIPPED loudly (`room_mirror_no_twin_surface`, C14) rather than posted into General, where her conversation does not belong.
3. **The words are translated.** A translation the engine could not produce degrades to the ORIGINAL text plus `room_mirror_untranslated` at ERROR — the other room puzzling over a line beats never seeing it.
4. **The twin is posted.** Files ride ONE album with the SAME `file_id` (no re-upload) and the words REPLY to it — queue №9's shape, applied to a mirrored pack. A quote points at the TWIN of what the original quoted (feed lookup); a missing twin drops the QUOTE and keeps the message.
5. **The feed row for the TWIN is written** with `author_kind='bot_mirror'` and `mirror_of=<origin id>`.

`mirror_edit` appends an `edit` row that `revises` the previous one and re-posts the recomposed speech onto the twin — the feed keeps BOTH versions; `twin_of` anchors on the newest NON-edit row, so an edited message keeps its twin for later edits, reactions and quote anchors (post-work fix). `mirror_reaction` sets the same standard emoji on the twin, and an EMPTY list IS the removal (which is how Telegram reports one).

`post_both(origin=, rooms=, text=BotText(...))` is the bot's own words (C6): the origin's row is `bot_own`, every other room's is `bot_mirror`. `BotText.render` is the code/Claude split made a CALL-SITE decision — a bilingual template re-renders per language and costs nothing, a sentence Claude wrote goes through the translator, and the mirror never learns which it was handed. A bot line can carry a pack too (2026-08-07): `BotText.files` rides one album with the same `file_id`s and the words REPLY to it — `_post_one` returns the WORDS' id, or the first file's for a caption-less pack, or None when the room has NO place for the line — then NO feed row is written for that room and a persisted-id caller retries later (post-work: the old `0` sentinel was recorded as a real message id) — the same shape step 4 gives a mirrored human pack. `mirror_bot_post(origin=, rooms=, text=, origin_message_id=)` is `post_both` minus the origin's own post, for the one caller that cannot hand its posting over: `BoardService.deliver_message` posts the origin copy itself because the ids it gets back are the Q↔A pairing anchors recorded as delivered refs.

**Echo prevention is NOT here.** `libs/middleware/feature/topic_group_guard.py` drops bot-authored messages before any handler runs, so the bot's own twin post cannot come back round; the reaction arm drops our own actor (and an anonymous admin's `actor_chat`) at the aiogram boundary. `tests/apps/lab/features/rooms/test_mirror_handler.py` pins both.

## The translator (T34, C10/C11/C17)

`RoomTranslator` is one method wide because that is the whole job; `None` is its entire failure vocabulary. `GeminiTranslator` rides the Flash model on the shared Vertex client, inside a module-level `Semaphore(4)`, with NO stamina wrap — the client already retries 408/429/5xx natively (`error-handling.md` §4: never stack retry on an SDK that has one). Usage is recorded as `LlmPurpose.TRANSLATE` / `provider=GEMINI` / `surface=LAB_OPERATOR`. UZ output passes `libs/core/uzbek_latin.py::guard_uzbek_latin`.

Two short circuits come BEFORE the call and both return the text unchanged, because in each the original already IS the answer: a target language equal to the source, and a message with no words in it (a caption-less file). An EMPTY answer is a FAILURE, though — posting nothing into the twin would silently lose the line.

## Membership (T29)

The invite link is a join-REQUEST link, so the link itself grants nothing and can be handed out freely. Every arrival lands in `apps/lab/features/rooms/join.py`, is checked against the roster, and is either approved and tagged (`tags.tag_for(role, language)` — the SAME doctor gets the Uzbek word in the Uzbek room and the Russian one in the Russian room) or declined. The Bot API methods are called by NAME rather than through aiogram's `event.approve()` shortcut: the shortcut resolves through `bot(method)` and hides the call from the mock-parity drift-lock.

## Router wiring

`apps/lab/features/rooms/__init__.py::setup` builds ONE router (`lab_rooms`, PRIORITY 0) carrying the join handler and the mirror sub-router, filtered to the lab's chats and guarded per room by `TopicGroupGuard`. It runs FIRST and cannot inherit the board's access check, so it carries its own — the mirror must never copy words the guard would have refused. The message handler then `raise SkipHandler`, which resumes propagation: aiogram stops on the first matching handler, so a mirror that returned normally would silently switch off the board's file intake and the dialog's brain entry.

`main.py` asks Telegram for exactly the updates the dispatcher resolved — `set_webhook(allowed_updates=sorted(dp.resolve_used_update_types()))`, computed AFTER feature discovery and carried by the retry loop too. That list REPLACES Telegram's default, which omits `message_reaction` and `chat_join_request` entirely. `tests/test_allowed_updates_drift.py` is the only thing between a refactor and a dead surface.

## Files

- `libs/rooms/models.py` · `repo.py` · `feed.py` · `roster.py` · `tags.py` · `translator.py` · `mirror.py`
- `libs/providers/rooms.py`
- `apps/lab/repositories/lab_rooms_repo.py` · `apps/lab/features/rooms/`
- Migrations: `db/migrations/call_bot/027_rooms.sql` · `conduit/012_room_messages.sql` · `lab/012_room_send_surfaces.sql`
- Cross-links: `system/apps/lab/general-board.md` · `system/apps/lab/intake.md` · `system/tooling/tg-rooms-mcp.md`
