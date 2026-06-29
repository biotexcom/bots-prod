# Phase S62 — Three bugfixes: draft retry, donor button color, draft bubble lingering

## Bugfix 1 — Draft cleanup TelegramRetryAfter

## Problem
`stream_to_draft` finally-block sends empty draft to clear typing indicator. `TelegramRetryAfter` not caught there — exception propagates, `send_message` (final answer) never fires. Manager sees streaming text, then draft disappears, no permanent message arrives.

Error from production logs (2026-05-28):
```
aiogram.exceptions.TelegramRetryAfter: Flood control exceeded on method 'SendMessageDraft' in chat 7172139170. Retry in 3 seconds.
```

## Root cause
`libs/services/claude_streaming.py:106` — `contextlib.suppress(TelegramBadRequest)` does not include `TelegramRetryAfter`. Inside the streaming loop (line 99) it IS handled — sleep + continue. But the finally-block cleanup was missed.

## Fix
Single file: `libs/services/claude_streaming.py`, lines 103-111.

Replace `contextlib.suppress(TelegramBadRequest)` in finally with try/except:
1. First attempt — send empty draft
2. `TelegramBadRequest` — pass (as before)
3. `TelegramRetryAfter` — `await asyncio.sleep(e.retry_after)` → retry once → suppress both exceptions on second attempt

After the sleep, rate limit is lifted. `stream_to_draft` returns normally → handler's `send_message` delivers the permanent message.

## Consumers affected
- `qa/features/qa_assistant/handlers/handler.py` — QA assistant
- `libs/flows/text_input_cli.py` — potential pipeline text input flows

Both benefit from the fix automatically (shared libs code).

## Files changed
| File | Change |
|---|---|
| `libs/services/claude_streaming.py` | finally-block: suppress → try/except with sleep+retry |

## Test plan
- Unit test: mock `bot.send_message_draft` to raise `TelegramRetryAfter(retry_after=3)` on first call in finally, verify function returns normally and `send_message_draft` called twice
- Verify existing `test_claude_streaming.py` still passes

---

## Bugfix 2 — Donor button loses red color after cancel

### Problem
"Сурмама+Донор" button should be red (`danger`) when contact age > 31. It IS red on first entry, but turns normal (`primary`) after: select "Сурмама" → calendar → Cancel → back to program choice.

### Root cause
`analyses_picker.py:238` — cancel handler calls `enter_program_choice` **without `contact_age`**:
```python
await enter_program_choice(
    cb, state, entity_id,
    card_fetcher=card_fetcher,
    program_type=card.contact.program_type,
    settings=settings,
    # contact_age missing → defaults to None → donor_blocked=False
)
```
The other two callers (`dispatcher.py:130`, `submenu_handler.py:157`) pass `contact_age=contact.age` correctly.

### Fix
`enter_program_choice` already fetches the card via `card_fetcher.fetch_card` internally. Change it to read age from the fetched card instead of relying on the caller parameter. This eliminates the class of bugs where a caller forgets to pass `contact_age`.

Concrete change in `program_choice.py:110`:
```python
# Before:
donor_blocked = contact_age is not None and contact_age > DONOR_AGE_MAX_INCLUSIVE

# After:
donor_blocked = card.contact.age is not None and card.contact.age > DONOR_AGE_MAX_INCLUSIVE
```
Remove `contact_age` parameter from function signature. Remove `contact_age=` from all three callers.

### Files changed
| File | Change |
|---|---|
| `potential/.../handlers/track_b/program_choice.py` | Use `card.contact.age` instead of parameter; remove `contact_age` param |
| `potential/.../handlers/track_b/dispatcher.py` | Remove `contact_age=contact.age` from call |
| `potential/.../handlers/track_b/submenu_handler.py` | Remove `contact_age=contact.age` from call |
| `potential/.../handlers/track_b/analyses_picker.py` | No change needed (already has no `contact_age`) |

### Test plan
- Unit test: call `enter_program_choice` without `contact_age`, verify button is `danger` when card has age > 31
- Verify existing `test_program_choice.py` and `test_program_choice_s39.py` still pass
- Verify `test_track_b_submenu_colors.py` still passes

---

## Bugfix 3 — Draft bubble "🔍 Ищу в документации..." lingers after confirm

### Problem
After confirming LLM normalization (coke extend, analyses, treatment, any flow with Uzbek translation), the draft bubble with a waiting phrase ("🔍 Ищу в документации...") stays in the chat for ~10 seconds until the card re-renders via fire-and-forget.

### Root cause
`handle_confirm_callback` in `libs/flows/text_input_cli.py:293-296` runs `waiting_animation` during Uzbek translation. The finally-block sends `send_message_draft(text="​")` to clear it. Per Telegram Bot API: **empty draft does NOT dismiss the preview** — it shows a "Thinking..." placeholder. Only `sendMessage` (a real message) clears the draft preview. The subsequent card render uses `edit_message` which also does not clear drafts.

### Fix
Replace `send_message_draft` with `send_message` + append to `cli_msg_ids` for cleanup.

`libs/flows/text_input_cli.py:293-296`:
```python
# Before:
finally:
    translate_wait.cancel()
    with contextlib.suppress(TelegramBadRequest):
        await bot.send_message_draft(chat_id=tid, draft_id=draft_id, text="​")

# After:
finally:
    translate_wait.cancel()
    try:
        tmp = await bot.send_message(chat_id=tid, text="​")
        cli_msg_ids.append(tmp.message_id)
    except (TelegramBadRequest, TelegramRetryAfter):
        pass
```

`send_message` clears the draft preview. `tmp.message_id` is appended to `cli_msg_ids` which are deleted by the consumer (line 190-192 in coke_extend_flow and equivalent in other flows).

### Edge cases
| Case | Outcome |
|---|---|
| `send_message` succeeds | Draft cleared. `tmp` added to `cli_msg_ids` → deleted by consumer |
| `send_message` hits rate limit | Suppressed. Draft stays as current behavior — not worse |
| Translation fails (`translate_error=True`) | `cli_msg_ids` deleted on error path (line 300) — `tmp` included |
| Normal save path | `CliSaveContext.cli_msg_ids` includes `tmp` → consumer deletes at line 190 |

### Consumers affected
All flows using `handle_confirm_callback`: coke extend, analyses, treatment, doctor entries, other — any flow with Uzbek translation step.

### Files changed
| File | Change |
|---|---|
| `libs/flows/text_input_cli.py` | finally-block: `send_message_draft` → `send_message` + append to `cli_msg_ids` |

### Test plan
- Unit test: verify `send_message` called in finally (not `send_message_draft`), verify `cli_msg_ids` contains the tmp message_id
- Verify existing `test_text_input_cli.py` still passes

---

## Bugfix 4 — Reorder priority: 🥼🥼 → 🥼 → 🤒 → 🧪

### Problem
Current order: 🤒(3) → 🥼(4) → 🥼🥼(5) → 🧪(6). Business wants doctors higher than treatment, 2nd doctor above 1st.

### New order
| # | Current | New |
|---|---|---|
| 3 | 🤒 Treatment | 🥼🥼 Doctor 2nd |
| 4 | 🥼 Doctor 1st | 🥼 Doctor 1st |
| 5 | 🥼🥼 Doctor 2nd | 🤒 Treatment |

### What changes
1. **List** — doctor contacts show higher than treatment
2. **Filter sorting** — inside 🤒🥼🧪, doctors before treatment (automatic via enum values)
3. **Sub-filter buttons** — `[🥼🥼] [🥼] [🤒] [🧪]` instead of `[🤒] [🥼] [🧪] [🥼🥼]`

### Treatment yielding — NOT affected
Code compares by name (`PriorityGroup.TREATMENT`), not by number:
- `priority.py:75` — `g != PriorityGroup.TREATMENT`
- `sort_key.py:30` — `g == int(PriorityGroup.TREATMENT)`
- `priority.py:77` — `min(non_treatment)` uses IntEnum ordering

### Code before/after

**File 1: `potential/models/enums.py:165-170`**
```python
# Before:
TREATMENT = 3
DOCTOR_1ST = 4
DOCTOR_2ND = 5

# After:
DOCTOR_2ND = 3
DOCTOR_1ST = 4
TREATMENT = 5
```

**File 2: `potential/services/track_state/filter_predicates.py:44-49`**
```python
# Before:
FilterCategory.TRACK_B: (
    SubFilterKind.TREATMENT,
    SubFilterKind.DOCTOR,
    SubFilterKind.ANALYSES,
    SubFilterKind.DONOR,
),

# After:
FilterCategory.TRACK_B: (
    SubFilterKind.DONOR,
    SubFilterKind.DOCTOR,
    SubFilterKind.TREATMENT,
    SubFilterKind.ANALYSES,
),
```

### Spec updated
- `docs/potential/list.md` §2.1 — priority table
- `docs/potential/list.md` §3.1 — filter priority table
- `docs/potential/list.md` §3.7 — filter-dependent sorting

### Test plan
- Verify priority/sort/filter tests still pass
- Verify treatment yielding tests still pass
