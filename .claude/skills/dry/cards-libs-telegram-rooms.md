# dry cards — libs.telegram rooms zone

Split out of `cards-libs-telegram.md` (238/250 lines) when the rooms concept
arrived — same parent-prefix shape as `cards-libs-flows-confirm.md`.

## Contents
- `libs.telegram.room_permissions` — the 16 member switches + the bot's 7 admin rights, all named

### libs.telegram.room_permissions
`libs/telegram/room_permissions.py`
**Card scope:** paths `libs/telegram/room_permissions.py` · verified `773e009eb`
- **Use when:** anything writes a room's permission state to Telegram —
  `setChatPermissions` on a freshly created room, a re-sync after a manual change
  in the app, or a test asserting what a room grants. Import
  `ROOM_MEMBER_PERMISSIONS` and pass `use_independent_chat_permissions=
  USE_INDEPENDENT_CHAT_PERMISSIONS` beside it: without that flag Telegram couples
  the nine media switches to `can_send_messages` and the chat silently ends up
  with a set nobody asked for. `ROOM_BOT_ADMIN_RIGHTS` is what the userbot
  promotes the bot with.
- **Extension points:** none by design — the constants name EVERY aiogram field
  explicitly, so a Bot API that grows a 17th member switch reds
  `tests/libs/telegram/test_room_permissions.py::test_member_permission_field_set_matches_aiogram`
  and a HUMAN decides ON or OFF. Never add `**kwargs`, never build a variant by
  copying and flipping one switch — a second set is a second policy.
- **NOT for / do not merge with:** per-USER restrictions
  (`restrictChatMember` — that is one person, this is the chat's floor);
  the doctor's board/dialog groups, which are cards-only surfaces the userbot
  never touches; `libs.middleware.feature.topic_group_guard`, which enforces
  behaviour INSIDE a room and is unrelated to what Telegram permits.
- **Example** (room bootstrap): `await bot.set_chat_permissions(chat_id,
  permissions=ROOM_MEMBER_PERMISSIONS, use_independent_chat_permissions=
  USE_INDEPENDENT_CHAT_PERMISSIONS)`.
