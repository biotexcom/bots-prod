# CallbackData — 64-byte Limit

## Contents

- [Basic use](#basic-use)
- [Supported field types](#supported-field-types)
- [Separator rules](#separator-rules)
- [The 64-byte budget — how to fight it](#the-64-byte-budget-how-to-fight-it)
- [Filtering on subsets of fields](#filtering-on-subsets-of-fields)
- [Raw (unstructured) callback_data](#raw-unstructured-callback-data)
- [Hybrid: partial CallbackData, rest in FSM](#hybrid-partial-callbackdata-rest-in-fsm)
- [Common errors](#common-errors)
- [Validation tests](#validation-tests)

The single hardest constraint in Telegram bot design. Every inline button's `callback_data` field is limited to **64 UTF-8 bytes**. Exceed it, and Telegram returns `BUTTON_DATA_INVALID`.

aiogram's `CallbackData` class provides structured packing/unpacking — and will raise `ValueError` if the packed string exceeds 64 bytes.

## Basic use

```python
from aiogram.filters.callback_data import CallbackData

class ItemAction(CallbackData, prefix="item", sep=":"):
    action: str
    item_id: int | None = None
```

Pack and unpack:
```python
ItemAction(action="buy", item_id=42).pack()  # → "item:buy:42"
ItemAction.unpack("item:buy:42")              # → ItemAction(action="buy", item_id=42)
```

Use as filter:
```python
@router.callback_query(ItemAction.filter(F.action == "buy"))
async def on_buy(cb: CallbackQuery, callback_data: ItemAction) -> None:
    # callback_data.item_id is auto-parsed
    ...
```

## Supported field types

From `aiogram/filters/callback_data.py`:

| Type | Encoded as | Bytes |
|---|---|---|
| `str` | raw string | len(utf-8) |
| `int` | decimal string | ~len(str(n)) |
| `float` | decimal string | varies |
| `Decimal` | decimal string | varies |
| `Fraction` | `"num/den"` | varies |
| `bool` | `"0"` or `"1"` | 1 byte |
| `UUID` | hex (no dashes) | 32 bytes |
| `Enum` subclass | the enum's `.value` | varies |
| `None` | empty string | 0 bytes |

Anything else raises `ValueError` in `_encode_value`.

## Separator rules

- Default `sep=":"`.
- The separator character **cannot appear** in the prefix or in any encoded value (raises `ValueError` at pack time).
- If your string values contain colons, change the separator: `prefix="item", sep="|"`.

## The 64-byte budget — how to fight it

The prefix and separators eat budget too. Example:

```python
class UserCallback(CallbackData, prefix="user_action", sep=":"):
    action_name: str
    target_user_id: int
```

`UserCallback(action_name="delete_all_posts", target_user_id=123456789).pack()`
= `"user_action:delete_all_posts:123456789"` = 40 bytes. Fine.

But:

```python
class LongCallback(CallbackData, prefix="very_descriptive_feature_prefix", sep=":"):
    verbose_action_name: str
    contact_identifier: str  # stores a UUID as string: 36 bytes with dashes
```

`.pack()` = `"very_descriptive_feature_prefix:delete_contact_and_cleanup:550e8400-e29b-41d4-a716-446655440000"` — already 90+ bytes. **Fails.**

### Techniques

1. **Short prefixes.** Single letter if you can. `prefix="i"` instead of `prefix="item_action"`.
2. **Short action enum values.** Use an `Enum` with short `.value`:
   ```python
   class Action(StrEnum):
       BUY = "b"
       INFO = "i"
       DELETE = "d"
   ```
   Then `action: Action` — packs as `"i:b:42"` instead of `"item_action:buy:42"`.
3. **UUID as `UUID` type, not string.** `UUID` type packs as hex (no dashes) — 32 bytes instead of 36.
4. **Store payload in FSM / Redis.** Keep only a small reference in callback_data:
   ```python
   # Store the full item spec in FSM data under a short key:
   await state.update_data(draft_order={"sku": "...", "qty": 5, "options": {...}})
   # Pass only a trivial identifier:
   class ConfirmOrder(CallbackData, prefix="o"):
       draft_id: int   # points into user's FSM data
   ```
5. **Use `bool` fields**. `bool` packs to `"0"` / `"1"` (1 byte), not `"true"` / `"false"` (5 bytes).
6. **Don't embed human-readable text.** Never put a name, email, or URL into callback_data. Those go in the FSM or a DB; callback_data points at them by ID.

### Enum example

```python
from enum import StrEnum

class BuyAction(StrEnum):
    ADD_TO_CART = "a"
    REMOVE_FROM_CART = "r"
    CHECKOUT = "c"

class CartCallback(CallbackData, prefix="c", sep="|"):
    action: BuyAction
    product_id: int

btn = InlineKeyboardButton(
    text="Add",
    callback_data=CartCallback(action=BuyAction.ADD_TO_CART, product_id=42).pack(),
)
# → "c|a|42" — 6 bytes. Plenty of headroom.
```

## Filtering on subsets of fields

Magic filter integration lets you filter by any field:

```python
# Only BUY action:
@router.callback_query(ItemAction.filter(F.action == "buy"))

# All actions for item 42:
@router.callback_query(ItemAction.filter(F.item_id == 42))

# Any action with item_id set:
@router.callback_query(ItemAction.filter(F.item_id.is_not(None)))

# Combine:
@router.callback_query(ItemAction.filter((F.action == "buy") & (F.item_id > 10)))
```

The handler receives a properly-typed instance in `callback_data: ItemAction`.

## Raw (unstructured) callback_data

You can skip `CallbackData` and use raw strings:

```python
btn = InlineKeyboardButton(text="OK", callback_data="ok")

@router.callback_query(F.data == "ok")
async def on_ok(cb: CallbackQuery) -> None: ...
```

This is fine for simple no-argument actions. For anything with parameters, `CallbackData` prevents bugs (typo-safe field names, typed unpacking).

## Hybrid: partial CallbackData, rest in FSM

When you have a large structured payload:

```python
class Wizard(CallbackData, prefix="w"):
    step: int   # 0, 1, 2, 3

# On entry: store full payload in state
await state.update_data(order_draft={"sku": "X", "qty": 3, "extras": {...}})

# Button to advance:
kb.button(text="Next", callback_data=Wizard(step=1).pack())

@router.callback_query(Wizard.filter())
async def on_wizard(cb: CallbackQuery, callback_data: Wizard, state: FSMContext) -> None:
    data = await state.get_data()
    order = data["order_draft"]
    # ... process step ...
```

## Common errors

| Error | Cause | Fix |
|---|---|---|
| `ValueError: Resulting encoded data is too long` | Packed string >64 bytes | Shorten prefix, use enums, move payload to state |
| `ValueError: Separator character ':' is not allowed in ...` | Value contains separator | Change sep, or sanitize the value |
| `TelegramBadRequest: BUTTON_DATA_INVALID` | Raw callback_data (no CallbackData) exceeded 64 bytes | Validate length before building button |
| `TypeError: ... is not a supported type` | Custom type in CallbackData field | Cast to str/int, or store externally |

## Validation tests

Write a test that exercises the worst-case pack:

```python
def test_item_action_fits_in_limit():
    max_length = 64
    packed = ItemAction(
        action="longest_possible_action_name",
        item_id=9_999_999_999_999_999,  # worst-case int
    ).pack()
    assert len(packed.encode("utf-8")) <= max_length, packed
```

For every `CallbackData` subclass, test at the boundary with realistic maximum values. Production code that silently packs 65 bytes is a time bomb — it works until the first item with a longer name.
