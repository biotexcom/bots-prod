# Track D — ДИФ (DIF Injection)

Track D handles DIF injection scheduling, rescheduling, completion, and cancellation for the surrogate program pipeline.

## Entry point

Button `[💉 ДИФ]` on the main card. Always visible (no preconditions since S23a).

## Dispatcher logic (S29)

| DIF state | Action on [💉 ДИФ] click |
|---|---|
| Not assigned (dif_phase=None) | Calendar directly (no sub-card, no LLM) |
| Injected (dif_phase=injected) | Calendar directly (new cycle) |
| Skipped (dif_phase=skipped) | Calendar directly (new cycle) |
| Rescheduled (dif_phase=rescheduled) | Sub-card with action buttons |

## Creating DIF (entry flow — calendar only)

When DIF is not assigned or was closed (injected/skipped), clicking [💉 ДИФ] opens a calendar directly.

**Calendar screen (no track line — DIF not active or closed):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

«Выбери дату»
📅 ...
[◀ Отмена]
```
Selects date → `dif_rescheduled` event → main card with DIF rescheduled (yellow, pending).

**S30 fix:** entry path now correctly creates `DIF_RESCHEDULED` (pending), not `DIF_INJECTED` (done). Uses `dif_entry_picker.py` (separate from `dif_ok_picker.py` used for `[🟢 Уколола]`).

After closing (injected/skipped), pressing [💉 ДИФ] starts a new cycle. Old state is replaced.

## Sub-card ДИФ (rescheduled)

When DIF is rescheduled, pressing [💉 ДИФ] opens the sub-card:

**Without accordion (first assignment, no reschedule text):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

💉 20 мая через 6 дн.

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```

**With accordion (after reschedule):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

[🟢 Уколола]   [📅 Перенести]
[◀ Назад]      [❌ Отменить]
```

## Main card with DIF

```
🟡 💉 20 мая через 6 дн.
```
Or with accordion after reschedule:
```
🟡 💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>
```

## [🟢 Уколола] — calendar only

Mark DIF as injected with a specific date.

**Calendar screen (with track line + accordion if present):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 27 мая через 13 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
Selects date → `dif_injected(date=<selected>)` event → main card. Accordion preserved from prior state.

**Main card after injection:**
```
🟢 💉 25 мая
<blockquote expandable>перенесли на следующую неделю</blockquote>
```

## [📅 Перенести] — compound 2-stage flow

Reschedule DIF with a new reason text and date.

**Stage 1 — LLM text input (with track line, accordion if present):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 20 мая через 6 дн.

«Введите текст…»
[◀ Отмена]
```

**Stage 2 — Calendar (with track line + NEW accordion from LLM):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 20 мая через 6 дн.
<blockquote expandable>перенесли на следующую неделю</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
Selects date → `dif_rescheduled(new_date, short_*, full_*)` event → main card.

## [❌ Отменить / Не уколола] — compound 2-stage flow (S29)

Skip DIF with a reason text and specific skip date.

**Stage 1 — LLM text input (with track line + accordion if present):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 20 мая через 6 дн.

«Введите текст…»
[◀ Отмена]
```

**Stage 2 — Calendar (with track line + NEW accordion from LLM):**
```
👩 Зулфия
27 лет  📍 Самаркандская

🎯 Сурмама

🟡 💉 20 мая через 6 дн.
<blockquote expandable>отказалась от укола</blockquote>

«Выбери дату»
📅 ...
[◀ Отмена]
```
Selects date → `dif_skipped(skip_date=<selected>, short_*, full_*)` event → main card.

**Main card after skip:**
```
❌ 💉 12 мая
<blockquote expandable>отказалась от укола</blockquote>
```

## Fold rules (S29)
- **DIF_RESCHEDULED**: reads `new_date`, `short_*`, `full_*` from payload
- **DIF_INJECTED**: carries forward `short_*`, `full_*` from prior rescheduled state (does NOT zero them)
- **DIF_SKIPPED**: reads `skip_date` from payload (fallback to `ev.created_at.date()` for old events); reads `short_*`, `full_*` from payload
- Last-event-wins: new DIF_RESCHEDULED after injected/skipped replaces old state

## Flow screen rules (S29)
- All flow screens (LLM + calendar) show track line with accordion when DIF is rescheduled
- On stage-2 calendar after LLM: the accordion shows the NEW text from LLM
- Cancel handlers: `[◀ Отмена]` returns to sub-card
- Save handlers: `state.clear()` before business logic

## Events in DB

**dif_rescheduled (assign/reschedule):**
```json
{"new_date": "2026-05-20", "short_ru": "...", "short_uz": "...", "full_ru": "...", "full_uz": "..."}
```

**dif_injected (done):**
```json
{"date": "2026-05-18"}
```

**dif_skipped (cancel):**
```json
{"short_ru": "...", "short_uz": "...", "full_ru": "...", "full_uz": "...", "skip_date": "2026-05-12"}
```

---

## Phase S31: Unique index dropped + popup fixes

### Repeated DIF/Flight
`idx_unique_dif_injected` and `idx_unique_flown` unique indexes removed (migration 007). Trainee can mark DIF_INJECTED and FLOWN multiple times per contact (new cycles).

### Popup after calendar save
`dif_ok_picker::on_date_selected` uses `@flags.callback_answer(pre=False)` + `callback_answer: CallbackAnswer` to show toast `💉 Укол записан` after DIF save.
`fly_ok_picker::on_date_selected` uses same pattern to show `✈️ Улетела на программу` after flight save.
