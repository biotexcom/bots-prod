# Media groups, parse modes, entities and length limits

## Media Groups (Albums)

```python
from aiogram.utils.media_group import MediaGroupBuilder

mgb = MediaGroupBuilder(caption="shared caption on first item")
mgb.add_photo(media=FSInputFile("a.jpg"))
mgb.add_photo(media=FSInputFile("b.jpg"))
mgb.add_video(media="https://example.com/c.mp4", thumbnail=FSInputFile("c_thumb.jpg"))

messages: list[Message] = await bot.send_media_group(
    chat_id,
    media=mgb.build(),
    disable_notification=False,
    protect_content=False,
    message_effect_id=None,
    reply_parameters=None,
    business_connection_id=None,
    message_thread_id=None,
    allow_paid_broadcast=False,
)
```

Rules:
- **Length**: 2–10 items strictly.
- **Homogeneity**: photos + videos CAN mix. Documents must all be `InputMediaDocument`. Audio must all be `InputMediaAudio`. Cannot mix document/audio with photo/video.
- **Size**: each file up to 50 MB via cloud Bot API, 2 GB via self-hosted `telegram-bot-api` server.

Editing albums:
- `editMessageMedia` on one message edits **that single item**.
- Caption: belongs to whichever item has it (usually first). Edit via `editMessageCaption` on that message.
- Cannot change the count of items in an existing album.

## Parse modes

- **HTML** (recommended): `<b>bold</b>`, `<i>italic</i>`, `<u>underline</u>`, `<s>strike</s>`, `<tg-spoiler>spoiler</tg-spoiler>`, `<code>inline</code>`, `<pre>block</pre>`, `<pre><code class="language-python">py</code></pre>`, `<a href="tg://user?id=123">mention</a>`, `<a href="https://...">link</a>`, `<tg-emoji emoji-id="...">👍</tg-emoji>`, `<blockquote>quote</blockquote>`, `<blockquote expandable>long quote</blockquote>` (7.4+).

- **MarkdownV2**: escape `_`, `*`, `[`, `]`, `(`, `)`, `~`, `` ` ``, `>`, `#`, `+`, `-`, `=`, `|`, `{`, `}`, `.`, `!` everywhere. Use `aiogram.utils.markdown.markdown_decoration.quote` to escape user input.

- **Markdown** (legacy): avoid for new code.

Set default globally:
```python
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

bot = Bot(token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
```

## MessageEntity types

Fields on `MessageEntity`:
- `mention`, `hashtag`, `cashtag`, `bot_command`, `url`, `email`, `phone_number`
- `bold`, `italic`, `underline`, `strikethrough`, `spoiler`
- `blockquote`, `expandable_blockquote` (7.4+)
- `code`, `pre`
- `text_link` (has `url`), `text_mention` (has `user`)
- `custom_emoji` (has `custom_emoji_id`)
- `date_time` (9.5+)

## Common errors — message operations

See `bot-error-handling.md` for the full table. Most relevant here:

| String | Meaning | Action |
|---|---|---|
| `message is not modified` | Edit with identical content | Debug-level log, return |
| `message to edit not found` | Deleted | Warning, /start recovery |
| `MESSAGE_TOO_LONG` | Text >4096 or caption >1024 | Truncate or split |
| `can't parse entities` | Malformed HTML/MarkdownV2 | Escape user input |
| `MEDIA_EMPTY` | Empty file reference | Validate before send |
| `WEBPAGE_CURL_FAILED` | Preview URL unreachable | Disable preview or accept |

## Length limits

| Field | Limit |
|---|---|
| Message text | 4096 chars |
| Media caption | 1024 chars |
| `MessageEntity` count per message | ~100 |
| Forum topic name | 1–128 chars |
| `ReplyParameters.quote` | 0–1024 chars |
| `answerCallbackQuery` text | 0–200 chars |
| Invoice title | 1–32 |
| Invoice description | 1–255 |
