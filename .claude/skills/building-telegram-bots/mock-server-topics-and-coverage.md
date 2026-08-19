# Forum-topic tests, gotchas and the mock's API coverage

## Forum Topic Tests

For testing group chat with forum topics (topic handlers):

```python
async with MockTelegramBot(
    dp,
    chat_type="supergroup",
    chat_id=-1001234567890,
    message_thread_id=42,
) as bot:
    await bot.send_message("/upload")
    bot.assert_last_bot_message_contains("CSV")

    # Forum topic assertions
    bot.assert_forum_topic_created(chat_id, name="Topic Name")
    bot.assert_forum_topic_closed(chat_id, thread_id)
    topic = bot.get_forum_topic(chat_id, thread_id)
    assert topic.is_closed
```

## Gotchas

### pytest-xdist Parallel Safety
Message IDs start at random bases (100000–900000000) to avoid collisions when tests run in parallel across workers. Never hardcode message IDs — use returned values from `get_last_bot_message().message_id`.

### Edit vs Send Detection
Bot may edit an existing message or send a new one. To distinguish:
```python
msg_before = bot.get_message_count()
await bot.click_button_by_text("Next")
msg_after = bot.get_message_count()
if msg_after == msg_before:
    # Bot edited existing message
    bot.assert_message_edited(some_message_id)
else:
    # Bot sent new message
    assert msg_after == msg_before + 1
```

### clear() vs clear_requests_only()
- `bot.clear()` — resets everything (messages, requests, counters). Use between unrelated test phases.
- `bot.clear_requests_only()` — clears only request tracker, keeps conversation. Use when you want to check "what happened after this point" without losing message history.

### ChatState vs Tracker Assertions
- **ChatState** answers: "What does the conversation look like right now?" — text, buttons, deleted state
- **Tracker** answers: "What API calls did the bot make?" — useful for verifying `deleteMessage` was called, or `answerCallbackQuery` had `show_alert=True`

```python
# Tracker: verify callback was answered with alert
answers = bot.get_callback_answers()
assert answers[-1].data.get("show_alert") is True
```

## Supported Telegram API Methods

See `mock-server-api-coverage.md` for the full list. Summary:

**Fully supported (stateful):** sendMessage, editMessageText, editMessageReplyMarkup, deleteMessage, deleteMessages, sendPhoto, sendVideo, sendVideoNote, sendDocument, sendMediaGroup, editMessageCaption, editMessageMedia, createForumTopic, editForumTopic, closeForumTopic, reopenForumTopic, deleteForumTopic, editGeneralForumTopic, hideGeneralForumTopic, sendMessageDraft, pinChatMessage, setMyName, setMyDescription, setMyShortDescription, getMyName, getMyDescription, getMyShortDescription

**Stub-only (returns success, no state):** getMe, setMyCommands, deleteMyCommands, setWebhook, deleteWebhook, getUpdates, sendChatAction, answerCallbackQuery, getFile

**Not implemented:** sendSticker, sendLocation, sendVenue, sendContact, sendPoll, forwardMessage, copyMessage, banChatMember, restrictChatMember, promoteChatMember, setChatPhoto, and most admin/chat management methods.

## /mock-sync Command

Run `/mock-sync` after:
- Upgrading aiogram version
- Adding new `bot.*` calls in production code
- Telegram Bot API releases new methods you use

It compares production API usage with mock server coverage and reports gaps. See `mock-server-api-coverage.md` for details.

## References

- `mock-server-api-coverage.md` — Full method coverage table, UpdateBuilder types, what's missing
- `mock-server-bot-api.md` — MockBot (lightweight) API for service/worker tests
