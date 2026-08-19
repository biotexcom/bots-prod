# Mock Server API Coverage

## Contents

- [Telegram Bot API Methods](#telegram-bot-api-methods)
- [UpdateBuilder Types](#updatebuilder-types)
- [Adding a New Method](#adding-a-new-method)

## Telegram Bot API Methods

### Fully Supported (Stateful — maintains ChatState)

| Method | Handler File | Notes |
|--------|-------------|-------|
| `sendMessage` | `methods/messages.py` | Stores in ChatState, returns message with ID |
| `sendMessageDraft` | `methods/messages.py` | Streaming preview — updates the `(chat_id, draft_id)` slot only, never the history |
| `editMessageText` | `methods/messages.py` | Updates stored message, sets `edited_at` |
| `editMessageReplyMarkup` | `methods/messages.py` | Updates only keyboard |
| `deleteMessage` | `methods/messages.py` | Soft delete (sets `is_deleted=True`) |
| `deleteMessages` | `methods/messages.py` | Batch delete — loops through `message_ids` |
| `sendPhoto` | `methods/media.py` | Generates fake photo sizes (small + full) |
| `sendVideo` | `methods/media.py` | Generates fake video metadata (1920x1080, mp4) |
| `sendVideoNote` | `methods/media.py` | Generates round video metadata (240x240) |
| `sendDocument` | `methods/media.py` | Generates fake document metadata (pdf, 200KB) |
| `sendMediaGroup` | `methods/media.py` | Batch media (min 2 items enforced; no max enforced, despite the Bot API's 10-item limit), unique media_group_id |
| `editMessageCaption` | `methods/media.py` | Updates caption only |
| `editMessageMedia` | `methods/media.py` | Does NOT mutate ChatState — fetches the existing message but never edits it; returns a synthetic response with fake `new_media` photo, leaving stored photo/video/document fields and `edited_at` unchanged |
| `createForumTopic` | `methods/forum.py` | Creates topic with auto-generated thread_id |
| `editForumTopic` | `methods/forum.py` | Updates name/icon |
| `closeForumTopic` | `methods/forum.py` | Sets `is_closed=True` |
| `reopenForumTopic` | `methods/forum.py` | Sets `is_closed=False` |
| `deleteForumTopic` | `methods/forum.py` | Removes the topic; unknown thread → error |
| `editGeneralForumTopic` | `methods/forum.py` | Renames General (thread 1); same name → `TOPIC_NOT_MODIFIED` |
| `hideGeneralForumTopic` | `methods/forum.py` | Hides the General topic |
| `pinChatMessage` | `methods/forum.py` | Sets `is_pinned=True` on message |
| `sendRichMessage` | `methods/rich_messages.py` | Bot API 10.2 block tree. The reply does NOT echo the tree back (the OUTPUT `RichBlockListItem` requires a `label` the INPUT item has no field for), so read what you SENT, never the response |
| `setMessageReaction` | `methods/reactions.py` | `ChatState.reactions[(chat_id, message_id)]`; an EMPTY list DROPS the key, which is what a removal is |
| `approveChatJoinRequest` | `methods/membership.py` | Appends to `ChatState.membership.approved` |
| `declineChatJoinRequest` | `methods/membership.py` | Appends to `ChatState.membership.declined` |
| `setChatMemberTag` | `methods/membership.py` | `ChatState.membership.tags[(chat_id, user_id)]` |
| `createChatInviteLink` | `methods/membership.py` | Returns a join-REQUEST link; `ChatState.membership.invite_links` |
| `setMyName` | `methods/profile.py` | Writes `BotProfile.name[language_code]` (missing lang → `""` key) |
| `setMyDescription` | `methods/profile.py` | Writes `BotProfile.description[language_code]` |
| `setMyShortDescription` | `methods/profile.py` | Writes `BotProfile.short_description[language_code]` |
| `getMyName` | `methods/profile.py` | Reads the stored name back (unset → `""`) |
| `getMyDescription` | `methods/profile.py` | Reads the stored description back (unset → `""`) |
| `getMyShortDescription` | `methods/profile.py` | Reads the stored short description back (unset → `""`) |

### Stateless (returns success, no state changes)

| Method | Response |
|--------|----------|
| `answerCallbackQuery` | `True` (validates callback_query_id) |
| `getFile` | Fake `File` object with `file_path` |
| `getMe` | Fake bot profile (ID: 1234567890, "TestBot") |
| `setMyCommands` | `True` |
| `deleteMyCommands` | `True` |
| `setWebhook` | `True` |
| `deleteWebhook` | `True` |
| `getUpdates` | `[]` (empty) |
| `sendChatAction` | `True` (tracker records the request) |

### Not Implemented

These methods return 404 if called. Add handlers in `tests/mock_server/methods/` if production code starts using them:

- `sendSticker`, `sendAnimation`, `sendVoice`, `sendAudio`
- `sendLocation`, `sendVenue`, `sendContact`, `sendPoll`
- `forwardMessage`, `copyMessage`
- `banChatMember`, `restrictChatMember`, `promoteChatMember`
- `setChatPermissions` — the room permission set is written by the USERBOT (MTProto), not the bot
- `setChatPhoto`, `setChatTitle`, `setChatDescription`
- `getChatMember`, `getChatMemberCount`, `getChatAdministrators`
- `leaveChat`, `exportChatInviteLink`

## UpdateBuilder Types

The `UpdateBuilder` can create these user-action updates:

| Method | Creates |
|--------|---------|
| `make_message_update(text)` | Text message from user |
| `make_photo_update(file_id, caption)` | Photo upload |
| `make_video_update(file_id, caption, duration)` | Video upload |
| `make_video_note_update(file_id, duration)` | Round video |
| `make_document_update(file_id, file_name, mime_type)` | Document upload |
| `make_contact_update(phone_number, first_name, last_name)` | Contact share |
| `make_callback_update(callback_data, message_id)` | Button click |
| `make_voice_update(file_id, duration, mime_type)` | Voice message |
| `make_edited_message_update(text, message_id)` | A message reworded — the id is the CALLER's |
| `make_message_reaction_update(message_id, emoji, old=)` | A reaction set, or (empty `emoji`) removed |
| `make_chat_join_request_update()` | Somebody asks to be let into a room |

### Not in UpdateBuilder

These update types are not yet supported — add to `tests/mock_server/updates.py` if needed:

- `poll_answer` — poll responses
- `inline_query` — inline bot queries
- `chosen_inline_result` — inline result selection
- `shipping_query` / `pre_checkout_query` — payments
- `chat_member` — member status changes

## Adding a New Method

1. Create handler function in `tests/mock_server/methods/<category>.py`:
   ```python
   def handle_send_sticker(
       data: dict[str, Any], chat_state: ChatState
   ) -> dict[str, Any]:
       chat_id = _safe_int(data.get("chat_id"))
       if not chat_id:
           return make_error_response("chat_id is required")
       # Store in ChatState, return response
       ...
   ```

2. Register in `server.py` → `_route_method()`:
   ```python
   "sendSticker": lambda d: handle_send_sticker(d, self.tracker.chat_state),
   ```

3. Write test in `tests/mock_server/tests/`:
   ```python
   async def test_send_sticker_stores_message(mock_bot: MockBot):
       result = await mock_bot.bot.send_sticker(chat_id=123, sticker="sticker_id")
       assert result.sticker is not None
   ```

4. Run `/mock-sync` to verify coverage matches production usage.
