# Gifts and Stories

## Contents

- [Gifts — overview](#gifts-overview)
- [Regular gifts](#regular-gifts)
- [Premium subscription gifts (9.0+)](#premium-subscription-gifts-90)
- [Unique gifts (9.0+)](#unique-gifts-90)
- [Bot-owned gifts (business mode)](#bot-owned-gifts-business-mode)
- [Stories — overview](#stories-overview)
- [Permission flags (on BusinessBotRights)](#permission-flags-on-businessbotrights)
- [Gifts in stories — interaction](#gifts-in-stories-interaction)
- [Version requirements](#version-requirements)
- [Common errors](#common-errors)

Two Bot API 8.0 / 9.0 features that are frequently conflated but distinct. Gifts are collectibles sent with Stars; stories are ephemeral posts.

## Gifts — overview

Three kinds:
1. **Regular gifts** (8.0+) — catalog items, fixed Star price, user receives a digital gift in their profile.
2. **Premium subscription gifts** (9.0+) — gift Telegram Premium months via Stars.
3. **Unique gifts** (9.0+) — upgraded collectibles with model/symbol/backdrop, transferable.

## Regular gifts

### Get catalog

```python
gifts = await bot.get_available_gifts()   # Bot API 8.0+
# gifts.gifts: list[Gift]
# Gift: {id, sticker, star_count, upgrade_star_count, total_count, remaining_count,
#        publisher_chat (9.2+), rarity (9.4+)}
```

### Send a gift

```python
await bot.send_gift(
    user_id=user_id,           # or chat_id (8.3+)
    gift_id="some-gift-id",
    pay_for_upgrade=False,      # 8.2+: pre-pay for the user to later upgrade it
    text="Happy birthday!",
    text_parse_mode="HTML",
    text_entities=None,
)
```

- `user_id` sends to a user; `chat_id` (8.3+) sends to a chat (channel/supergroup).
- `text` displayed with the gift; 0–255 chars.
- Bot's Star balance debited.

### Service message on receive

```python
message.gift: GiftInfo   # regular gift
# .gift: Gift — the gift itself
# .owned_gift_id: str
# .convert_star_count: int | None — how many stars convertible
# .prepaid_upgrade_star_count: int | None (8.2+)
# .can_be_upgraded: bool | None (9.0+)
# .text, .entities, .is_private
```

## Premium subscription gifts (9.0+)

```python
await bot.gift_premium_subscription(
    user_id=user_id,
    month_count=3,              # 3, 6, or 12
    star_count=1000,            # 1000/3mo, 1500/6mo, 2500/12mo
    text="Enjoy Premium!",
    text_parse_mode="HTML",
    text_entities=None,
)
```

Fixed prices — Telegram enforces them. Other combinations fail.

## Unique gifts (9.0+)

Upgraded collectibles with attributes (`model`, `symbol`, `backdrop`). Owned, transferable, can be burned.

Methods (require `business_connection_id`):
- `upgradeGift(business_connection_id, owned_gift_id, keep_original_details, star_count)` — turn a regular gift into a unique gift. Bot spends Stars.
- `transferGift(business_connection_id, owned_gift_id, new_owner_chat_id, star_count)` — send the unique gift to another owner (Star transfer fee).
- `convertGiftToStars(business_connection_id, owned_gift_id)` — destroy the gift, receive Stars equal to `convert_star_count`.

Service message on receive:
```python
message.unique_gift: UniqueGiftInfo
# .gift: UniqueGift{base_name, name, number, model, symbol, backdrop}
# .origin: str — "upgrade", "transfer", "resale"
# .last_resale_star_count: int | None (9.4+)
# .owned_gift_id
# .transfer_star_count
```

## Bot-owned gifts (business mode)

```python
owned_gifts = await bot.get_business_account_gifts(
    business_connection_id=connection_id,
    exclude_unsaved=False, exclude_saved=False,
    exclude_unlimited=False, exclude_limited=False, exclude_unique=False,
    sort_by_price=False,
    offset="",
    limit=100,
)
# owned_gifts.total_count
# owned_gifts.gifts: list[OwnedGift]  (union: OwnedGiftRegular | OwnedGiftUnique)
# owned_gifts.next_offset
```

## Stories — overview

Ephemeral posts on a user's profile. Bot API 9.0+. Only available in Business Mode — the bot posts on behalf of the Business Account owner.

### post_story

```python
from aiogram.types import InputStoryContentPhoto, InputStoryContentVideo, StoryAreaPosition, StoryAreaTypeLink

content = InputStoryContentPhoto(photo=FSInputFile("story.jpg"))
# or InputStoryContentVideo(video=FSInputFile("story.mp4"), duration=5, cover_frame_timestamp=1)

story = await bot.post_story(
    business_connection_id=connection_id,
    content=content,
    active_period=86400,        # 6*3600, 12*3600, 86400, or 2*86400 (6h/12h/1d/2d)
    caption="Check out my new thing",
    caption_parse_mode="HTML",
    caption_entities=None,
    areas=[                     # interactive overlays, optional
        StoryAreaTypeLink(
            url="https://example.com",
            position=StoryAreaPosition(
                x_percentage=50, y_percentage=70,
                width_percentage=80, height_percentage=10,
                rotation_angle=0, corner_radius_percentage=10,
            ),
        ),
    ],
    post_to_chat_page=False,
    protect_content=False,
)
# story.id — story ID for edit/delete later
```

### Active period

Must be one of: `21600` (6h), `43200` (12h), `86400` (1 day), `172800` (2 days). Other values fail.

### Story areas

Interactive overlays on top of the story:
- `StoryAreaTypeLocation{latitude, longitude, address}`
- `StoryAreaTypeSuggestedReaction{reaction_type, is_dark, is_flipped}`
- `StoryAreaTypeLink{url}`
- `StoryAreaTypeWeather{temperature, emoji, background_color}`
- `StoryAreaTypeUniqueGift{name}`

Each area has `position: StoryAreaPosition` with percentage-based coords relative to the story frame.

### Edit, delete, repost

```python
await bot.edit_story(
    business_connection_id=connection_id,
    story_id=story.id,
    content=new_content,
    caption=new_caption,
    caption_entities=None,
    caption_parse_mode="HTML",
    areas=new_areas,
)

await bot.delete_story(
    business_connection_id=connection_id,
    story_id=story.id,
)

# 9.3+ — repost an existing story (yours or another public one)
await bot.repost_story(
    business_connection_id=connection_id,
    story_id=story.id,
    caption=...,
)
```

## Permission flags (on BusinessBotRights)

To post/edit/delete stories:
- `can_manage_stories` — must be True.

## Gifts in stories — interaction

A user can tap a `StoryAreaTypeUniqueGift` area to see a unique gift in your collection. Useful for showcasing.

## Version requirements

| Feature | Bot API | aiogram |
|---|---|---|
| `getAvailableGifts`, `sendGift` | 8.0 | 3.15+ |
| `pay_for_upgrade` on sendGift | 8.2 | 3.17+ |
| `sendGift` to chat_id (channels) | 8.3 | 3.18+ |
| `giftPremiumSubscription` | 9.0 | 3.20+ |
| Unique gifts, `upgradeGift`, `transferGift`, `convertGiftToStars` | 9.0 | 3.20+ |
| `getBusinessAccountGifts` | 9.0 | 3.20+ |
| `publisher_chat` on Gift | 9.2 | 3.22+ |
| `rarity` on Gift | 9.4 | 3.25+ |
| `postStory`, `editStory`, `deleteStory` | 9.0 | 3.20+ |
| `repostStory` | 9.3 | 3.24+ |
| StoryAreaType* (Link, Weather, UniqueGift, Location, SuggestedReaction) | 9.0 | 3.20+ |

## Common errors

| Error | Cause |
|---|---|
| `STAR_COUNT_INVALID` | Wrong star_count for gift or subscription |
| `GIFT_ID_INVALID` | Unknown gift_id |
| `ACTIVE_PERIOD_INVALID` | Story active_period not in allowed list |
| `STORY_CAPTION_INVALID` | Caption too long or malformed |
| Permission denied on story/gift methods | `BusinessBotRights.can_manage_stories` / `can_transfer_and_upgrade_gifts` not granted |
