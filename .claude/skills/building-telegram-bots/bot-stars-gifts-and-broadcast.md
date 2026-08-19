# Gift Premium, paid broadcast and the implementation pattern

## Gift Premium subscription (9.0+)

```python
await bot.gift_premium_subscription(
    user_id=user_id,
    month_count=3,                    # must be 3, 6, or 12
    star_count=1000,                  # 1000/3mo, 1500/6mo, 2500/12mo
    text="Happy birthday!",
    text_parse_mode="HTML",
    text_entities=None,
)
```

Fixed prices per month count:
- 1000 Stars for 3 months
- 1500 Stars for 6 months
- 2500 Stars for 12 months

## Paid broadcast (7.11+)

Exceed 30 msgs/sec by paying 0.1 Stars per extra message:

```python
await bot.send_message(
    chat_id=user_id,
    text="...",
    allow_paid_broadcast=True,
)
```

Enable via @BotFather first. Bot needs Star balance to cover the cost.

Up to 1000 msg/sec cap (Telegram-side).

Available on: `sendMessage`, `sendPhoto`, `sendVideo`, `sendMediaGroup`, `copyMessage`, `copyMessages`, `forwardMessage`, `forwardMessages`, `sendInvoice`.

## Typical implementation pattern

```python
# 1. User clicks a button in your bot:
@router.callback_query(BuyItem.filter())
async def on_buy(cb: CallbackQuery, callback_data: BuyItem) -> None:
    order_id = f"order-{uuid.uuid4().hex}"
    await save_pending_order(user_id=cb.from_user.id, order_id=order_id, item_id=callback_data.item_id)
    await cb.message.answer_invoice(
        title=item.title,
        description=item.description,
        payload=order_id,
        currency="XTR",
        prices=[LabeledPrice(label=item.title, amount=item.price_stars)],
        provider_token="",
    )

# 2. User pays, Telegram calls pre_checkout_query:
@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery) -> None:
    order = await get_pending_order(query.invoice_payload)
    if order is None or order.is_expired:
        await query.answer(ok=False, error_message="Order expired")
        return
    await query.answer(ok=True)

# 3. Payment succeeds:
@router.message(F.successful_payment)
async def on_paid(message: Message) -> None:
    await finalize_order(
        order_id=message.successful_payment.invoice_payload,
        charge_id=message.successful_payment.telegram_payment_charge_id,
    )
    await message.answer("Paid! Item unlocked.")
```

## Common errors

| Error | Cause |
|---|---|
| `CURRENCY_INVALID` | Missing `currency="XTR"` or wrong code |
| `PAYMENT_PROVIDER_INVALID` | `provider_token` not empty for XTR |
| `PAYMENT_CHARGE_NOT_FOUND` | Wrong `telegram_payment_charge_id` on refund |
| `SUBSCRIPTION_EXPORT_MISSING` | Tried to edit subscription with wrong charge_id — must be from first payment |
| `BALANCE_TOO_LOW` | Bot tried `allow_paid_broadcast=True` without enough Stars |

## Version requirements

| Feature | Bot API | aiogram |
|---|---|---|
| XTR currency, `sendInvoice` for Stars | 7.4 | 3.7+ |
| `refundStarPayment` | 7.4 | 3.7+ |
| Paid media | 7.6 | 3.9+ |
| `RefundedPayment` message update | 7.7 | 3.10+ |
| `getStarTransactions` | 7.5 | 3.8+ |
| `allow_paid_broadcast` | 7.11 | 3.13+ |
| Star subscriptions, `editUserStarSubscription`, `createInvoiceLink(subscription_period=...)` | 8.0 | 3.15+ |
| Nanostar amounts | 8.1 | 3.16+ |
| `giftPremiumSubscription` | 9.0 | 3.20+ |
| `getMyStarBalance` | 9.1 | 3.21+ |
