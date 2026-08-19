# Paid Media

## Contents

- [sendPaidMedia](#sendpaidmedia)
- [InputPaidMedia types](#inputpaidmedia-types)
- [Sending](#sending)
- [purchased_paid_media update](#purchased-paid-media-update)
- [Incoming messages with paid media](#incoming-messages-with-paid-media)
- [Rules](#rules)
- [Channel / paid-subscription use case](#channel-paid-subscription-use-case)
- [Refund flow](#refund-flow)
- [Combining with message effects](#combining-with-message-effects)
- [Common errors](#common-errors)
- [Version requirements](#version-requirements)

Photos/videos locked behind a Star paywall. Users pay to see. Bot API 7.6+, aiogram 3.9+.

## sendPaidMedia

```
sendPaidMedia(
    chat_id: int | str,
    star_count: int,                    # 1–10000 (raised to 25000 in Bot API 9.3)
    media: list[InputPaidMedia],        # 1–10 items, mixed photo+video OK
    payload: str = None,                # bot-only identifier, 0–128 bytes (7.10+)
    caption: str = None,
    parse_mode: str = None,
    caption_entities: list[MessageEntity] = None,
    show_caption_above_media: bool = False,
    disable_notification: bool = False,
    protect_content: bool = False,
    reply_parameters: ReplyParameters = None,
    reply_markup: ... = None,
    business_connection_id: str = None,
    message_thread_id: int = None,
    allow_paid_broadcast: bool = False,
) -> Message
```

### star_count

- 1 to 10,000 (initially).
- Raised to **25,000** in Bot API 9.3 (aiogram 3.24+).
- Integer only.

### payload (7.10+)

Bot-only identifier echoed back in the `purchased_paid_media` update. Up to 128 bytes. Use for your order tracking.

## InputPaidMedia types

### InputPaidMediaPhoto

```python
from aiogram.types import InputPaidMediaPhoto

InputPaidMediaPhoto(
    type="photo",
    media="<file_id or URL or attach://...>",
)
```

### InputPaidMediaVideo

```python
from aiogram.types import InputPaidMediaVideo

InputPaidMediaVideo(
    type="video",
    media="<file_id or URL or attach://...>",
    thumbnail=None,                 # InputFile, optional
    cover=None,                     # InputFile, 8.3+ — video cover frame
    start_timestamp=None,           # int seconds, 8.3+ — where the cover frame is in the video
    width=None,
    height=None,
    duration=None,
    supports_streaming=None,
)
```

## Sending

```python
from aiogram.types import FSInputFile, InputPaidMediaPhoto, InputPaidMediaVideo

media = [
    InputPaidMediaPhoto(type="photo", media=FSInputFile("photo1.jpg")),
    InputPaidMediaVideo(
        type="video",
        media=FSInputFile("video1.mp4"),
        cover=FSInputFile("cover.jpg"),
        start_timestamp=5,
    ),
]

await bot.send_paid_media(
    chat_id=chat_id,
    star_count=100,
    media=media,
    payload="album-123",
    caption="Premium content",
    show_caption_above_media=True,
)
```

## purchased_paid_media update

When a user pays to see the media, Telegram sends a `purchased_paid_media` update. Opt-in via `allowed_updates`.

```python
@router.purchased_paid_media()
async def on_purchase(event: PaidMediaPurchased) -> None:
    # event.from_user             — who bought
    # event.paid_media_payload    — the payload you set on sendPaidMedia
    await grant_access(event.from_user.id, event.paid_media_payload)
```

Without opt-in, you won't know about the purchase server-side. For analytics / access grants you need this.

## Incoming messages with paid media

When the bot observes a `Message` containing paid media (e.g. a channel post), inspect:

```python
message.paid_media  # PaidMediaInfo{star_count, paid_media: Array of PaidMedia}
```

`PaidMedia` union types:
- `PaidMediaPreview{type, width, height, duration}` — what users see BEFORE paying.
- `PaidMediaPhoto{type, photo: Array of PhotoSize}` — what paying users see.
- `PaidMediaVideo{type, video: Video}` — same.

The bot's own `send_paid_media` response contains the purchased media, not just the preview — bots have post-purchase access automatically.

## Rules

- **1–10 items** per album, same as `sendMediaGroup`.
- **Photos and videos CAN mix.** Documents and audio CANNOT be in paid media.
- **Star balance**: user must have ≥ `star_count` Stars to unlock.
- **Preview**: Telegram auto-generates blurred previews from the media.
- **Caption**: visible to everyone (including non-payers). Don't put sensitive info in the caption.
- **One-time purchase per message** — user pays once, access is permanent for that message.

## Channel / paid-subscription use case

Paid media is commonly used in channels for premium content. Users subscribing to the channel (via `createChatSubscriptionInviteLink`, 7.9+) don't pay per-media; subscription covers it.

For 1:1 bot-sold paid media: just call `sendPaidMedia` in a private chat.

## Refund flow

Paid media charges behave like other XTR invoices. Refund via:

```python
await bot.refund_star_payment(
    user_id=user_id,
    telegram_payment_charge_id=charge_id,  # from the purchase's successful_payment / purchased_paid_media event
)
```

After refund, the user loses access to the media.

## Combining with message effects

```python
await bot.send_paid_media(
    chat_id=chat_id,
    star_count=50,
    media=[...],
    message_effect_id="...",   # 7.10+ — private chats only
)
```

## Common errors

| Error | Cause |
|---|---|
| `STARS_AMOUNT_INVALID` | `star_count` out of range |
| `MEDIA_INVALID` | Bad file reference in `InputPaidMedia.media` |
| Media group rules violated | Mixed document/audio with photo/video |

## Version requirements

| Feature | Bot API | aiogram |
|---|---|---|
| `sendPaidMedia`, InputPaidMedia types | 7.6 | 3.9+ |
| `payload` field on sendPaidMedia | 7.10 | 3.12+ |
| `purchased_paid_media` update | 7.10 | 3.13+ |
| Paid media in any chat (not only channels) | 7.9 | 3.12+ |
| Video `cover` / `start_timestamp` | 8.3 | 3.18+ |
| star_count cap raised to 25000 | 9.3 | 3.24+ |
