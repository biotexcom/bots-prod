# dry cards — libs.rooms zone

The two-language room pair: the vocabulary, the registry, the append-only feed,
the roster and the member tags. Shared by `apps/lab` today and `apps/doctor`
later — which is why it lives in `libs/` rather than inside either app.

## Contents
- `libs.rooms.models` — the room vocabulary: languages, kinds, `RoomRef`, `RoomRow`
- `libs.rooms.repo` — the `call_bot.rooms` registry (create · by-chat · active-for)

### libs.rooms.models
`libs/rooms/models.py`
**Card scope:** paths `libs/rooms/models.py` · verified `HEAD`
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
**Card scope:** paths `libs/rooms/repo.py` · verified `HEAD`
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
