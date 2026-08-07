# dry cards — libs.rooms zone

The two-language room pair: the vocabulary, the registry, the append-only feed,
the roster and the member tags. Shared by `apps/lab` today and `apps/doctor`
later — which is why it lives in `libs/` rather than inside either app.

## Contents
- `libs.rooms.models` — the room vocabulary: languages, kinds, `RoomRef`, `RoomRow`
- `libs.rooms.repo` — the `call_bot.rooms` registry (create · by-chat · active-for)
- `libs.rooms.feed` — the append-only record of everything said in both rooms
- `libs.rooms.roster` — the ONE allowed set of a room, across four professions
- `libs.rooms.tags` — the member tag: the role's word, in the room's language
- `libs.rooms.translator` — one line, carried into the other room's language
- `libs.rooms.mirror` — every human word said in one room, said in the other
- `libs.providers.rooms` — the DI wiring for all three (manual, DI §6)

### libs.rooms.models
`libs/rooms/models.py`
**Card scope:** paths `libs/rooms/models.py` · verified `773e009eb`
- **Use when:** anything names a room concept. `RoomLanguage` (`"ru"|"uz"`),
  `RoomPlace` (`"general"|"girl_topic"`), `CardCopy` (`"board"|"topic"`),
  `OwnerKind`/`FeedKind`/`AuthorKind` as `StrEnum`, and the two frozen carriers:
  `RoomRef` (room_id + group_id + language — what a caller needs to SPEAK into a
  room) and `RoomRow` (the whole registry row, with `.ref` for the narrow view).
- **Extension points:** a new owner surface adds an `OwnerKind` member and
  nothing else — `rooms.owner_kind` is text on purpose, so no migration follows.
  A THIRD language would widen `RoomLanguage`; every render seam already takes
  the language as a parameter rather than branching on uz-vs-ru.
- **NOT for / do not merge with:** `apps.lab.config.LabConfig`, which BINDS a lab
  to its rooms (that is registry composition, not vocabulary);
  `libs.models.enums.SpeakerRole`, which is about a PERSON, not a place.
- **Example:** `RoomRow(...).ref` → `RoomRef(room_id=3, group_id=-100…, language="uz")`.

### libs.rooms.repo
`libs/rooms/repo.py`
**Card scope:** paths `libs/rooms/repo.py` · verified `773e009eb`
- **Use when:** you need to know which rooms exist, or to record a new one.
  `active_for(owner_kind, owner_id=None)` returns a stable language order —
  passing no owner deliberately returns EVERY room of that kind, which is what a
  mirror sweep wants. `by_group_id(chat_id)` is the chat→room resolution every
  inbound update starts from, and answers None for a chat we do not own.
  `create()` and `set_invite_link()` are the bootstrap's two writes.
- **Extension points:** none needed for a second surface — the doctor passes
  `OwnerKind.DOCTOR` to the same methods and gets its own rows; a test pins that
  the two kinds share the table without colliding.
- **NOT for / do not merge with:** `apps.lab.repositories.lab_partners_repo`
  (that is the LAB registry — a lab is an organisation, a room is a chat, and one
  lab owns two rooms); `libs.rooms.feed`, which stores what was SAID in a room.
  `group_id` is UNIQUE, so never add a second «find the room» path that could
  disagree with `by_group_id`.
- **Example:** `room = await rooms.by_group_id(update.chat.id)` → `None` means
  "not ours, pass the update on".

### libs.rooms.feed
`libs/rooms/feed.py`
**Card scope:** paths `libs/rooms/feed.py` · verified `660494010`
- **Use when:** a line is said, edited, reacted to or deleted in a room. `append`
  is the ONLY insert; `append_edit(previous, text)` writes a NEW row carrying
  `revises`, so the earlier wording survives (queue §11 (7)); `mark_deleted` is
  the single permitted UPDATE and stamps a time WITHOUT touching the text.
  `twin_of` resolves the copy in the other room in BOTH directions in one query
  (a mirrored line points at its origin; the origin has no back-pointer),
  anchoring on the newest NON-edit row — an edit row shares the original's
  key but not its twin pointers.
  `rows_for_room` is keyset-paged — the whole conversation rebuilds from here.
- **Extension points:** `FeedKind` / `AuthorKind` in `libs.rooms.models` — a new
  kind of recorded event adds a member there, not a column here. Files are
  REFERENCED (`file_row_id` → `call_bot.files`), never copied; keep it that way.
- **NOT for / do not merge with:** `libs.llm.capture` (that records what the
  BRAIN was asked and answered — a different conversation); `apps.lab`'s
  `lab_events` (the send's lifecycle, not its words); any Redis cache of twins —
  C12 chose the DB precisely so there is one source of truth.
- **Example:** write the feed row BEFORE posting the twin, so a failed post
  leaves something recoverable rather than a line that was never recorded.

### libs.rooms.roster
`libs/rooms/roster.py`
**Card scope:** paths `libs/rooms/roster.py` · verified `773e009eb`
- **Use when:** asking «may this person be here, and as what». A room holds lab
  operators, managers, the owner, doctors and nurses at once, and each lives in
  its own table — `is_allowed(lab_id, telegram_id)` and
  `role_of(lab_id, telegram_id)` answer from all four in ONE `UNION ALL`, because
  this runs on every update that reaches a room. `members(lab_id)` is the full
  list `sync_group_members` compares a real chat against.
- **Extension points:** a new profession is a `UNION ALL` arm plus a rank. The
  rank ORDER is load-bearing: a person in two tables reads as the more specific
  clinical role (a doctor who also holds a manager row is a doctor in the room).
  Callers that STORE the role resolve it at write time (C18) so a later change
  never rewrites who somebody was when they spoke.
- **NOT for / do not merge with:** `libs.middleware.feature.topic_group_guard`,
  which ENFORCES membership but does not decide it;
  `apps.lab.repositories.lab_partners_repo.is_operator`, which answers a narrower
  question (is this person THIS lab's operator) and is still the right call for
  the arrival-pair gate; `libs.repositories.protocols.ManagerAuthChecker`, which
  is the DM surface's own check.
- **Example:** the lab board's `_make_is_allowed` delegates here — one query per
  update instead of an operator lookup plus a manager lookup.

### libs.providers.rooms
`libs/providers/rooms.py`
**Card scope:** paths `libs/providers/rooms.py` · verified `773e009eb`
- **Use when:** a handler or service needs `RoomsRepository`, `RoomFeed` or
  `RoomRoster` — inject the type, never construct it. All three are REQUEST-scoped
  thin readers over the shared `asyncpg.Pool`, matching every other repository in
  the tree.
- **Extension points:** a new room-side reader adds a `@provide` here. The
  provider is listed BY HAND in `get_libs_providers()` — `libs/providers/` is NOT
  auto-discovered (DI §6, the trap that cost repair 89), so a new one that is not
  added to that list resolves nowhere and fails at first use.
- **NOT for / do not merge with:** `apps.lab.providers.lab`, which owns the LAB's
  own graph (registry, send/board services) and may hold app types; anything
  APP-scoped — these three carry no state worth sharing across requests.
- **Example:** `async def handler(..., roster: FromDishka[RoomRoster])`.

### libs.rooms.tags
`libs/rooms/tags.py`
**Card scope:** paths `libs/rooms/tags.py` · verified `773e009eb`
- **Use when:** stamping the little word beside a name in a room.
  `tag_for(role, language)` is the whole surface: the SAME doctor gets the Uzbek word in
  the Uzbek room and the Russian one in the Russian room, because a tag says the
  role in the ROOM's language. `None` means «no tag» — the OWNER carries none, since he
  is not one of the roles being told apart.
- **Extension points:** a new profession adds one entry per language. Telegram
  caps a tag at 16 characters and refuses emoji; `TAG_MAX_LENGTH` and the tests
  hold both rather than trusting them. The RU words are the owner's verbatim; UZ
  is the session's own duty and is never taken to him for review.
- **NOT for / do not merge with:** `libs.telegram.speech.SPEAKER_ICONS`, which is
  the emoji beside RELAYED words (a different surface, and emoji are forbidden
  here); `libs.models.enums.SpeakerRole`, which is the role itself rather than
  its label; any per-user nickname — a tag is the ROLE, not the person.
- **Example:** `tag_for(SpeakerRole.NURSE, room.language)` returns that room's
  word for a nurse.

### libs.rooms.translator
`libs/rooms/translator.py`
**Card scope:** paths `libs/rooms/translator.py` · verified `773e009eb`
- **Use when:** a line written in one room's language has to appear in the
  other's. `RoomTranslator` is the PORT (one method: `translate(text, source=,
  target=, contact_id=)`), `GeminiTranslator` the only implementation, and
  `translate_line` the function under it. `None` is the whole failure
  vocabulary — the caller posts the ORIGINAL words and pages, because a
  translation nobody could produce must never become a message nobody receives.
- **Extension points:** a second engine implements the Protocol and swaps in the
  provider; nothing else learns about either. Two short circuits come BEFORE the
  call and both return the text unchanged — same language, and no words at all
  (a caption-less file) — so a room that already speaks the origin's language
  costs nothing. UZ output goes through `libs.core.uzbek_latin.guard_uzbek_latin`
  on the way out.
- **NOT for / do not merge with:** `libs.vision.transcribe` (audio → text, a
  different question on the same client); `libs.llm.gemini.client`, which BUILDS
  the client this composes; the Claude engine — a translation is a one-shot call
  with no session, no history and no tools.
- **Guard:** `tests/libs/rooms/test_translator.py` (the answer, the API-error
  None, the Latin guard, the usage row, both short circuits).
- **Example:** `await translator.translate(line, source="uz", target="ru",
  contact_id=send.contact_id)`.

### libs.rooms.mirror
`libs/rooms/mirror.py`
**Card scope:** paths `libs/rooms/mirror.py` · verified `660494010`
- **Use when:** something said in one room has to appear in the other.
  `RoomMirror.mirror_message(origin=, twin=, msg=)` is the whole surface;
  `MirrorMessage` / `MirrorReaction` are frozen records of PRIMITIVES, so no
  aiogram type crosses the seam (`handlers.md` §3) and the engine tests without
  a Telegram object anywhere.
- **Also:** `post_both(origin=, rooms=, text=BotText(...))` — the BOT's own words
  in every room (T38, C6). `BotText.render` is what makes the code/Claude split a
  CALL-SITE decision: a bilingual template re-renders per language and costs
  nothing, a sentence Claude wrote goes through the translator, and the mirror
  never learns which it was handed. The origin's feed row is `bot_own`, every
  other room's is `bot_mirror`; a twin quotes the TWIN of what the original
  quoted, and posts un-anchored when there is none. `mirror_bot_post` is the
  same fan-out minus the origin's own post (for the caller that must keep its
  Q↔A anchor ids); `BotText.files` carries a pack (one album, words reply to
  it); a room with NO place gets `None` back and NO feed row — never a fake id.
- **Extension points:** `SendSurfaces` is the PORT that answers «where does this
  send live in that room» — `apps.lab.repositories.lab_rooms_repo.LabRoomsRepository`
  satisfies it structurally, so `libs` never imports `apps`, and the doctor's
  own repository can satisfy it later unchanged. `speaker_role` travels ON the
  message (resolved at write time, C18) rather than being looked up here, so a
  later role change never rewrites who somebody was when they spoke.
- **The three rules the shape enforces:** the feed row is written BEFORE the twin
  is posted (a failed post leaves a recoverable row); a failed translation
  degrades to the ORIGINAL words plus `room_mirror_untranslated` at ERROR; a
  girl's topic with no twin surface is skipped LOUDLY (C14) rather than posted
  into General, where her conversation does not belong.
- **NOT for / do not merge with:** `libs.rooms.feed`, which STORES what was said
  and talks to no one; `libs.telegram.speech`, which FORMATS one relayed line;
  `apps.lab.features.board.card_sync`, which repaints CARDS in every room (state,
  not conversation). Echo prevention is NOT here either — `TopicGroupGuard` drops
  bot-authored messages before any handler runs.
- **Guard:** `tests/libs/rooms/test_mirror.py` (the round trip, the same file_id,
  the album anchor, replies and lost replies, the untranslated degrade, the
  missing twin surface, both feed rows) +
  `tests/apps/lab/features/rooms/test_mirror_handler.py` (the flattening and the
  `SkipHandler` that keeps the board and the dialog alive).
- **Example:** `await mirror.mirror_message(origin=room, twin=twin, msg=MirrorMessage(...))`.
