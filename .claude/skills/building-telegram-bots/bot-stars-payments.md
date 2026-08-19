# Telegram Stars (XTR) Payments

## Contents

- [sendInvoice — basics](#sendinvoice-basics)
- [createInvoiceLink — shareable](#createinvoicelink-shareable)
- [Invoice lifecycle — updates](#invoice-lifecycle-updates)
- [Refunds and subscription control](#refunds-and-subscription-control)
- [Star balance (bot-owned)](#star-balance-bot-owned)
- [Star transactions history (7.5+)](#star-transactions-history-75)

Stars are Telegram's in-app currency for digital goods and services. Introduced Bot API 7.4 (May 2024). Currency code: `"XTR"`. Integer amount (no decimals).

Stars can buy:
- Digital goods in bots (invoices)
- Subscriptions (8.0+)
- Premium gift subscriptions (9.0+)
- Paid media (7.6+)
- Star reactions on messages (by users, not bots)
- Paid broadcasts (7.11+, bot-side)

Physical goods still use fiat via provider tokens — outside the scope of Stars.

## sendInvoice — basics

```python
from aiogram.types import LabeledPrice

await bot.send_invoice(
    chat_id=user_id,
    title="Premium feature access",
    description="30 days of access to X",
    payload="unique-order-id-123",   # 1–128 bytes; echoed back in successful_payment
    currency="XTR",
    prices=[LabeledPrice(label="Access", amount=50)],  # 50 Stars
    provider_token="",                # empty for Stars
    # ... many other optional params (need_name, shipping, etc.) — IGNORED for XTR
    reply_parameters=None,
    reply_markup=None,
    message_thread_id=None,
    business_connection_id=None,
    message_effect_id=None,
    allow_paid_broadcast=False,
    protect_content=False,
    disable_notification=False,
    start_parameter=None,             # for invoices posted as messages users share
    photo_url=None,                   # invoice splash photo
    photo_size=None, photo_width=None, photo_height=None,
)
```

Key points:
- `payload` — your server-side order ID. You'll receive it back on `successful_payment`.
- `prices` is a list but typically has one item for digital goods.
- For XTR, many `sendInvoice` params (`need_name`, `need_email`, `need_shipping_address`, `provider_data`) are ignored.

## createInvoiceLink — shareable

```python
link = await bot.create_invoice_link(
    title="Weekly subscription",
    description="Access to X for 7 days",
    payload="sub-user-123",
    currency="XTR",
    prices=[LabeledPrice(label="Subscription", amount=500)],
    subscription_period=604800,       # 7 days in seconds — XTR-only, Bot API 8.0+
    provider_token="",
    # ... other optional params
)
# link is a str URL — share via inline button or message
```

`subscription_period` options (recurring XTR payments):
- 2592000 (30 days) — most common
- 604800 (7 days)
- Any value the spec allows; verify current constraints in Bot API docs

## Invoice lifecycle — updates

### pre_checkout_query (MUST answer within 10 seconds)

```python
@router.pre_checkout_query()
async def on_pre_checkout(query: PreCheckoutQuery) -> None:
    # Validate: is the payload still valid? Is the product available?
    if await is_sold_out(query.invoice_payload):
        await query.answer(ok=False, error_message="Sorry, sold out")
        return
    await query.answer(ok=True)
```

10-second window or Telegram auto-rejects the payment.

### successful_payment

```python
@router.message(F.successful_payment)
async def on_paid(message: Message) -> None:
    pay = message.successful_payment
    # pay.currency              — "XTR"
    # pay.total_amount          — int stars
    # pay.invoice_payload       — the payload you set on sendInvoice
    # pay.telegram_payment_charge_id  — Telegram's ID (for refund/cancel)
    # pay.provider_payment_charge_id  — typically empty for XTR
    # pay.subscription_expiration_date  — if this was a subscription
    # pay.is_recurring           — True for subscriptions
    # pay.is_first_recurring     — True on the first payment of a subscription
    await grant_access(message.from_user.id, pay.invoice_payload)
    await message.answer("Thank you! Access granted.")
```

### refunded_payment (7.7+)

```python
@router.message(F.refunded_payment)
async def on_refund(message: Message) -> None:
    refund = message.refunded_payment
    # refund.currency, refund.total_amount, refund.invoice_payload
    # refund.telegram_payment_charge_id, refund.provider_payment_charge_id
    await revoke_access(message.from_user.id, refund.invoice_payload)
```

## Refunds and subscription control

```python
# Refund a one-time payment (7.4+):
await bot.refund_star_payment(
    user_id=user_id,
    telegram_payment_charge_id=charge_id,
)

# Cancel/resume a subscription (8.0+):
await bot.edit_user_star_subscription(
    user_id=user_id,
    telegram_payment_charge_id=charge_id,   # from the FIRST payment
    is_canceled=True,
)
# Set is_canceled=False later to re-enable (only within grace period).
```

## Star balance (bot-owned)

```python
balance = await bot.get_my_star_balance()   # Bot API 9.1+, aiogram 3.21+
# balance.amount: int — stars in the bot's account
# balance.nanostar_amount: int — sub-star units (1/1_000_000_000 of a star, 8.1+)
```

Bot earns stars from:
- Digital goods sales (invoices)
- Subscriptions
- Paid media
- Paid broadcasts (but also SPENDS stars on broadcast overages)

Bots can't spend their own star balance arbitrarily — it must be withdrawn via @BotFather flow to a Telegram Wallet.

## Star transactions history (7.5+)

```python
txs = await bot.get_star_transactions(offset=0, limit=100)
# txs.transactions: list[StarTransaction]
# each: {id, amount, nanostar_amount, date, source, receiver}
```

Source/receiver are `TransactionPartner*` union types — user, chat, fragment, telegram_ads, telegram_api, affiliate_program, gift, etc.
