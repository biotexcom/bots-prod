# Bot API Version Timeline — 7.0 to 10.2

## Contents

- [Full version table](#full-version-table)
- [Feature → version lookup](#feature-version-lookup)
- [Version gates in code](#version-gates-in-code)
- [Upgrade guide](#upgrade-guide)
- [Breaking changes to watch for](#breaking-changes-to-watch-for)

Every feature, which version introduced it, which aiogram supports it. Use as a lookup when writing code that needs a specific API feature.

Source: official changelog at <https://core.telegram.org/bots/api-changelog>.

## Full version table

| Bot API | Date | aiogram | Notable additions |
|---|---|---|---|
| **10.2** | 2026-07-14 | 3.30.0 | Rich Message **blocks** (`InputRichBlockParagraph`/`SectionHeading`/`Preformatted`/`List`/`Table`/`Collage`/`Slideshow`/`Map`/`Details`/`BlockQuotation`/… family, `InputRichMessageMedia`, `InputMediaVoiceNote`, `InputRichBlockListItem`, `blocks` on `InputRichMessage`); **Ephemeral Messages** — group messages and commands visible only to one user and the bot (`BotCommand.is_ephemeral`, `Message.receiver_user`, `Message.ephemeral_message_id`, `receiver_user_id`/`callback_query_id` send parameters) |
| **10.1** | 2026-06-11 | 3.29.0 | **Rich Messages** — structured text and streamed AI replies with rich formatting: the `RichText*` entity family (`RichTextBold`, `RichTextItalic`, `RichTextCode`, `RichTextCustomEmoji`, `RichTextMathematicalExpression`, `RichTextReference`, `RichTextAnchor`, …), `RichText`, and the `RichBlock*` family (`RichBlockParagraph`, `RichBlockSectionHeading`, `RichBlockPreformatted`, `RichBlockList`, `RichBlockTable`, `RichBlockCollage`, `RichBlockSlideshow`, `RichBlockMap`, `RichBlockDetails`, …) plus `RichBlockCaption`, `RichBlockTableCell`, `RichBlockListItem` |
| **10.0** | 2026-05-08 | 3.28.0 | **Guest Mode** — bots receive messages and reply in chats they are not a member of (`answerGuestQuery`, `SentGuestMessage`, `Update.guest_message`, `Message.guest_query_id`/`guest_bot_caller_user`/`guest_bot_caller_chat`, `User.supports_guest_queries`); chat management (`deleteMessageReaction`, `deleteAllMessageReactions`, `can_react_to_messages` on `ChatPermissions`/`ChatMemberRestricted`, `return_bots` on `getChatAdministrators`, visibility of certain other bots' group messages); poll media (`PollMedia`, `InputPollMedia`, `Poll.media`/`explanation_media`, `PollOption.media`, `InputMediaSticker`/`InputMediaLocation`/`InputMediaVenue`) |
| **9.6** | 2026-04-03 | 3.27.0 | Managed Bots (`can_manage_bots`, `getManagedBotToken`, `replaceManagedBotToken`, `KeyboardButtonRequestManagedBot`, `ManagedBotCreated`/`ManagedBotUpdated`); Prepared Keyboard Buttons (`savePreparedKeyboardButton`); poll enhancements (multi-correct `correct_option_ids`, `shuffle_options`, `allow_adding_options`, `hide_results_until_closes`, `description`, up to 12 options); `poll_option_id` on `ReplyParameters` |
| **9.5** | 2026-03-01 | 3.26.0 | `sendMessageDraft` available to **all bots** (universal LLM streaming); `date_time` MessageEntity; member tags (`setChatMemberTag`, `can_manage_tags` admin right); `BottomButton.iconCustomEmojiId` |
| **9.4** | 2026-02-09 | 3.25.0 | **Colored buttons** (`style`: primary/success/danger); `icon_custom_emoji_id` on InlineKeyboardButton/KeyboardButton; `createForumTopic`/`deleteForumTopic` for private chats; custom emoji in bot messages (requires bot owner Premium); `ChatOwnerLeft`/`ChatOwnerChanged` events; `setMyProfilePhoto`/`removeMyProfilePhoto`; `VideoQuality`; `rarity` on Gift |
| **9.3** | 2025-12-31 | 3.24.0 | **Topics in private chats** (`User.has_topics_enabled`, `message_thread_id` in private Message, 15+ send methods support it, management methods for private topics); `sendMessageDraft` (restricted bot cohort); `repostStory`; `UserRating`; `UniqueGiftColors`, `GiftBackground`; `message_effect_id` on forward/copy; paid media star_count cap → 25,000 |
| **9.2** | 2025-08-15 | 3.22.0 | Channel Direct Messages Chats (`is_direct_messages`, `parent_chat`, `DirectMessagesTopic`, `can_manage_direct_messages` admin right); suggested posts; `checklist_task_id` on `ReplyParameters`; `publisher_chat` on Gift |
| **9.1** | 2025-07-03 | 3.21.0 | Checklists (`sendChecklist`, `editMessageChecklist`, `Checklist`, `ChecklistTask`, `ChecklistTasksDone`, `ChecklistTasksAdded`); `getMyStarBalance`; `DirectMessagePriceChanged`; Mini App `hideKeyboard`; polls up to 12 options |
| **9.0** | 2025-04-11 | 3.20.0 | Business Accounts expanded: `BusinessBotRights` (replaces `can_reply`), `readBusinessMessage`, `deleteBusinessMessages`, `setBusinessAccountName/Username/Bio/ProfilePhoto/GiftSettings`, `getBusinessAccountStarBalance`, `transferBusinessAccountStars`, `getBusinessAccountGifts`, `convertGiftToStars`, `upgradeGift`, `transferGift`; Unique Gifts; `giftPremiumSubscription`; `postStory`/`editStory`/`deleteStory` with `StoryAreaType*`; Mini App `DeviceStorage`, `SecureStorage`; Ed25519 signature on initData |
| **8.3** | 2025-02-12 | 3.18.0 | Gifts to chats (`sendGift(chat_id=...)`); video `cover`/`start_timestamp`; reactions on service messages; transaction partners with chats |
| **8.2** | 2025-01-01 | 3.17.0 | `verifyUser`/`verifyChat`, `removeUserVerification`/`removeChatVerification`; `pay_for_upgrade` on `sendGift`; **Breaking**: removed `hide_url` from `InlineQueryResultArticle` |
| **8.1** | 2024-12-04 | 3.16.0 | Nanostar transactions (`nanostar_amount`); affiliate program (`TransactionPartnerAffiliateProgram`, `AffiliateInfo`) |
| **8.0** | 2024-11-17 | 3.15.0 | Star subscriptions (`subscription_period` on `createInvoiceLink`, `editUserStarSubscription`); Prepared inline messages (`savePreparedInlineMessage`); Gifts system (`Gift`, `Gifts`, `getAvailableGifts`, `sendGift`); Emoji Status management (`setUserEmojiStatus`); Mini App Fullscreen mode, Home Screen shortcut, LocationManager, Accelerometer |
| **7.11** | 2024-10-31 | 3.13.0 | `CopyTextButton` (7.7+ button); `allow_paid_broadcast` (0.1 Stars per msg over 30/sec); `TransactionPartnerTelegramApi`; `payload` on `sendPaidMedia` |
| **7.10** | 2024-09-06 | 3.13.0 | `PaidMediaPurchased` update; Star giveaways; `SecondaryButton` in Mini Apps |
| **7.9** | 2024-08-14 | 3.12.0 | Paid Media in any chat (not only channels); `createChatSubscriptionInviteLink`/`editChatSubscriptionInviteLink`; `ReactionTypePaid` (Star reactions, users only) |
| **7.8** | 2024-07-31 | 3.11.0 | Main Mini App (`User.has_main_web_app`); `shareToStory`; business message management params on pin/unpin |
| **7.7** | 2024-07-07 | 3.10.0 | `RefundedPayment` message; `refundStarPayment` (back-compat); Mini App `isVerticalSwipesEnabled` |
| **7.6** | 2024-07-01 | 3.9.0 | `sendPaidMedia`, `InputPaidMedia*`; Mini App launching via t.me links |
| **7.5** | 2024-06-18 | 3.8.0 | `StarTransactions` (`getStarTransactions`); business edit methods accept `business_connection_id` |
| **7.4** | 2024-05-28 | 3.7.0 | Telegram Stars (`currency="XTR"`, `refundStarPayment`); message effects (`message_effect_id`); expandable blockquotes; `show_caption_above_media`. **Breaking**: removed `parse_mode` / `disable_web_page_preview` / `protect_content` kwargs on Bot class → `DefaultBotProperties` |
| **7.3** | 2024-05-06 | 3.6.0 | Business inline keyboards; polls with entities; chat backgrounds (`ChatBackground`); `ChatFullInfo` split from `Chat`; `live_period=0x7FFFFFFF` for indefinite live locations |
| **7.2** | 2024-03-31 | 3.5.0 | Business Integration framework (`business_connection_id` on send methods; `business_connection` update); `message_thread_id` in `ChatActionSender` |
| **7.1** | 2024-02-16 | 3.4.0 | Stories (`Story`); `ChatBoostAdded` service message |
| **7.0** | 2023-12-29 | 3.3.0 | Message reactions (`setMessageReaction`, `message_reaction`, `message_reaction_count` updates); `ReplyParameters` (Replies 2.0, cross-chat reply, quote reply); `LinkPreviewOptions`; `deleteMessages` batch (1–100 IDs); Chat Boosts (`getUserChatBoosts`, `chat_boost`/`removed_chat_boost`); Giveaways |
| **6.9** | 2023-09 | 3.1.0 | `MediaGroupBuilder` (aiogram-side) |
| **6.8** | 2023-08 | 3.0.0 | Stable aiogram 3.x released |
| **6.7** | 2023-04 | 3.0.0b6 | `switchInlineQueryChosenChat`; filter combinators |
| **6.3** | 2022-11 | 3.0.0b6 | Forum topics |

## Feature → version lookup

### Forum topics

| Feature | Bot API |
|---|---|
| Supergroup topics (create/edit/close/delete) | 6.3 |
| General topic methods | 6.3 |
| Channel Direct Messages topics | 9.2 |
| Private chat topics (framework) | 9.3 |
| `createForumTopic`/`deleteForumTopic` in private chats | 9.4 |

### Payments & Stars

| Feature | Bot API |
|---|---|
| Telegram Stars (`XTR` currency) | 7.4 |
| `refundStarPayment` | 7.4 |
| `getStarTransactions` | 7.5 |
| `sendPaidMedia` | 7.6 |
| `RefundedPayment` message | 7.7 |
| Paid media in any chat | 7.9 |
| Star giveaways, `PaidMediaPurchased` | 7.10 |
| `allow_paid_broadcast` (paid broadcasts) | 7.11 |
| Star subscriptions (`subscription_period`, `editUserStarSubscription`) | 8.0 |
| Nanostar amounts | 8.1 |
| `giftPremiumSubscription` | 9.0 |
| `getMyStarBalance` | 9.1 |

### Gifts

| Feature | Bot API |
|---|---|
| Gifts framework (`getAvailableGifts`, `sendGift`) | 8.0 |
| `pay_for_upgrade` on sendGift | 8.2 |
| Gifts to chat_id (channels) | 8.3 |
| Unique Gifts, `upgradeGift`, `transferGift`, `convertGiftToStars` | 9.0 |
| `getBusinessAccountGifts` | 9.0 |
| `publisher_chat` on Gift | 9.2 |
| `rarity` on Gift | 9.4 |

### Stories

| Feature | Bot API |
|---|---|
| Stories framework | 7.1 |
| `postStory`, `editStory`, `deleteStory`, StoryAreaType* | 9.0 |
| `repostStory` | 9.3 |

### Mini Apps

| Feature | Bot API |
|---|---|
| `answerWebAppQuery`, `web_app_data`, `MenuButtonWebApp` | 6.0 |
| `switchInlineQueryChosenChat` | 6.7 |
| Mini App launching via t.me links | 7.6 |
| Main Mini App (`has_main_web_app`) | 7.8 |
| `isVerticalSwipesEnabled` | 7.7 |
| `SecondaryButton` | 7.10 |
| Fullscreen, Home Screen, LocationManager | 8.0 |
| `savePreparedInlineMessage` | 8.0 |
| `DeviceStorage`, `SecureStorage`, Ed25519 initData signature | 9.0 |
| Mini App `hideKeyboard` | 9.1 |
| `savePreparedKeyboardButton` | 9.6 |

### Reactions

| Feature | Bot API |
|---|---|
| `setMessageReaction`, `message_reaction`/`message_reaction_count` | 7.0 |
| `ReactionTypePaid` (Star reactions, users only) | 7.9 |
| Reactions on service messages | 8.3 |

### Business Mode

| Feature | Bot API |
|---|---|
| `business_connection_id` on send methods, business updates | 7.2 |
| Business on edit methods | 7.5 |
| Pin/unpin in business chats | 7.8 |
| `BusinessBotRights`, account management, `readBusinessMessage`, `deleteBusinessMessages` | 9.0 |

### Messages

| Feature | Bot API |
|---|---|
| `deleteMessages` batch | 7.0 |
| `ReplyParameters` (with quote) | 7.0 |
| `LinkPreviewOptions` | 7.0 |
| `expandable_blockquote`, `show_caption_above_media` | 7.4 |
| `message_effect_id` | 7.4 |
| `CopyTextButton` | 7.11 |
| `editMessageMedia` can add media to text-only message | 7.11 |
| `style` / `icon_custom_emoji_id` on buttons | 9.4 |
| `sendMessageDraft` (restricted) | 9.3 |
| `sendMessageDraft` (all bots) | 9.5 |
| `date_time` MessageEntity | 9.5 |

### Checklists

| Feature | Bot API |
|---|---|
| `sendChecklist`, `editMessageChecklist`, `Checklist`, `ChecklistTask` | 9.1 |
| `checklist_task_id` on `ReplyParameters` | 9.2 |

### Bot identity

| Feature | Bot API |
|---|---|
| `setMyName` / `setMyDescription` / `setMyShortDescription` | 6.7 |
| `setMyProfilePhoto` / `removeMyProfilePhoto` | 9.4 |

### Misc

| Feature | Bot API |
|---|---|
| `verifyUser` / `verifyChat` | 8.2 |
| Managed Bots (`getManagedBotToken`, `replaceManagedBotToken`, `can_manage_bots`) | 9.6 |
| `setChatMemberTag`, `can_manage_tags` | 9.5 |
| `ChatOwnerLeft` / `ChatOwnerChanged` | 9.4 |
| `setUserEmojiStatus` | 8.0 |
| Polls up to 12 options | 9.1 |
| Multi-correct quizzes, poll descriptions, shuffling | 9.6 |

## Version gates in code

Check the installed aiogram's supported Bot API:

```python
import aiogram

def supports(min_version: tuple[int, int]) -> bool:
    major, minor = map(int, aiogram.__api_version__.split(".")[:2])
    return (major, minor) >= min_version

# At feature entry point:
if not supports((9, 5)):
    raise RuntimeError(
        f"Feature requires Bot API 9.5+, installed: {aiogram.__api_version__}. "
        f"Upgrade aiogram: pip install -U aiogram"
    )
```

Or use feature flags from your deployment config rather than runtime checks.

## Upgrade guide

```bash
# Check what you have:
python -c "import aiogram; print(aiogram.__version__, aiogram.__api_version__)"

# Upgrade:
pip install -U aiogram

# Verify:
python -c "import aiogram; print(aiogram.__version__, aiogram.__api_version__)"
```

aiogram tracks Telegram Bot API within days. If you're on 3.25 and want 9.5's `sendMessageDraft`, go to 3.26+.

## Breaking changes to watch for

| aiogram | Change | What broke |
|---|---|---|
| 3.7.0 | `parse_mode`, `disable_web_page_preview`, `protect_content` removed from Bot kwargs | Use `Bot(token, default=DefaultBotProperties(...))` |
| 3.14.0 | Dropped Python 3.8 | Upgrade Python |
| 3.17.0 | `hide_url` removed from `InlineQueryResultArticle` | Update inline query responses |
| 3.23.0 | Dropped Python 3.9, Pydantic → 2.12 | Upgrade Python to 3.10+ |
| 3.27.0 | `CommandStart(deep_link=False)` rejects `/start <payload>` | Explicitly pass `deep_link=True` if you used to rely on old behavior |
