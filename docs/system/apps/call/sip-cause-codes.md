# SIP cause codes — call-result behaviour

> Business logic, not code: what to show the trainee, the button colour, whether the contact counts as processed. Implementation: `render_card.py`, `contact_card.py`, `api/routes/unitalk.py`.

> **Done-by-disposition (read first).** «Готово», the batch-list **button colour**, and the **processed?** column are decided by the chosen outcome, **not** by the raw call result: `_is_processed = disposition is not None` and `contact_button_style` reads `disposition` (see `system/batch-list.md`). The `called?` column still reflects the call result, but the **Button colour / processed?** columns below show the state **after the natural outcome for that result is chosen** — until an outcome is chosen the button is **blue / not processed**, even after ANSWER/NOANSWER. The one exception is `WRONG_PHONE`, where the bot itself sets the `wrong_number` outcome (auto-trash), so it is processed/red immediately.

## Call results (state + cause → behaviour)

| # | state | cause | Text RU | Text UZ | 📞 | Button colour | called? | processed? |
|---|-------|-------|---------|---------|-----|---------------|---------|------------|
Since obzvon-1 the result text is **state-aware** (`contact_card.py::call_result_text`): a 4-entry special-combo dict (`_RESULT_BY_COMBO`) + a fallback keyed on `state` (`_NOT_REACHED_STATES = {NOANSWER, BUSY, FAIL}`). Any `NOANSWER`/`BUSY`/`FAIL` **except `FAIL/1`** — regardless of cause, incl. `cause=None` — reads «Не дозвонилась»; `FAIL/1` alone is the dead-number text (the only auto-trash). `ANSWER` → reached; everything else → «Неизвестная ошибка».

| # | state | cause | Text RU | Text UZ | 📞 | Button colour | called? | processed? |
|---|-------|-------|---------|---------|-----|---------------|---------|------------|
| 1 | ANSWER | any | ✅ Дозвонилась ({sec} сек) | ✅ Javob berdi ({sec} sek) | No | Green | Yes | Yes |
| 2 | NOANSWER | any | 📞 Не дозвонилась | 📞 Bog'lana olmadi | Yes | Red | Yes | Yes |
| 3 | BUSY | any | 📞 Не дозвонилась | 📞 Bog'lana olmadi | Yes | Red | Yes | Yes |
| 4 | FAIL | any except 1 | 📞 Не дозвонилась | 📞 Bog'lana olmadi | No (41 in `_NO_CALL_COMBOS`) | Red | Yes | Yes |
| 5 | FAIL | 1 | ❌ Номер не существует или не обслуживается | ❌ Raqam mavjud emas yoki xizmat ko'rsatilmaydi | No | Red | Yes | Yes |
| 6 | NOMONEY | 16 | 🛑 Деньги закончились, пополните баланс | 🛑 Pul tugadi, balansni to'ldiring | Yes | **Blue** | **No** | **No** |
| 7 | BUSYOUT | 16 | ⚠️ Все линии заняты, попробуйте позже | ⚠️ Barcha liniyalar band, keyinroq urinib ko'ring | Yes | **Blue** | **No** | **No** |
| 8 | other | * | ⚠️ Неизвестная ошибка, попробуйте ещё раз | ⚠️ Noma'lum xato, qaytadan urinib ko'ring | Yes | Red | Yes | Yes |

Note: in the **buttons state** (result set, no outcome yet) a bold state header replaces this plain line — «📞 Не дозвонилась — выберите причину» / «✅ Дозвонилась (N сек)» (`header_not_reached`/`header_answered`); the combo text above is the State-2 «Результат звонка:» wording.

## Before-call errors (before_call_error)

| Error | Source | Text RU | Text UZ | 📞 | Button colour | called? | processed? |
|-------|--------|---------|---------|-----|---------------|---------|------------|
| WRONG_PHONE | Unitalk rejected the number | ⚠️ Номер неверный, обзванивайте следующих | ⚠️ Raqam noto'g'ri, keyingilarni qo'ng'iroq qiling | No | Red | **Yes** | Yes |
| SIP_NOT_FOUND | SIP line not found | 🛑 Ваш SIP номер не работает | 🛑 Sizning SIP raqamingiz ishlamayapti | Yes | **Blue** | **No** | No |
| SIP_BUSY | SIP line offline | 🛑 Линия не в сети — проверьте, что в софтфоне выбрана ваша линия и стоит статус «В сети» | 🛑 Liniya tarmoqda yo'q — softfonda o'z liniyangiz tanlangani va «Tarmoqda» holati turganini tekshiring | Yes | **Blue** | **No** | No |
| API_DOWN | Unitalk API down | ⚠️ Проблемы с телефонией, попробуйте через полчаса | ⚠️ Telefoniya muammosi, yarim soatdan keyin urinib ko'ring | Yes | **Blue** | **No** | No |

(`SIP_BUSY` text verified against `templates/contact_card.py::call_error_sip_busy` — the earlier «Линия занята, попробуйте через пару минут» wording was stale and is gone from the code.)

## Definitions

- **📞** — the 📞 Call button is visible on the contact card.
- **Button colour** — the colour of the numbered button (1–10) in the batch list, decided by the chosen outcome (not the raw result): blue (no outcome yet), green (outcome chosen, reached + kept), red (outcome chosen → trash, or marks not-reached). The column below shows the colour **once the natural outcome for that result is chosen**.
- **called?** — the contact is marked `status=called` in the database → no longer handed to other trainees.
- **processed?** — counts toward «Новый список»: **only after an outcome is chosen** for the contact (all 10 with an outcome → a new batch can be requested). The column shows the value once the natural outcome is chosen.

## Key rules

1. **NOMONEY = system error** — the Unitalk account ran out of money, the call did not happen through our fault. The contact stays `assigned`, the button is blue, the trainee calls again once the balance is topped up.
2. **WRONG_PHONE = contact error** — the number in the base is bad. The bot itself sets the `wrong_number` outcome and moves her to trash (a short toast is shown); the button is red and she counts as processed immediately. This is the only call path where the bot sets an outcome on its own.
3. **SIP_NOT_FOUND / SIP_BUSY / API_DOWN = system errors** — the call did not even start. The contact stays `assigned`, the button is blue.
4. **«Новый список»** appears only when an outcome is chosen for all 10 contacts. A contact that was called but has no outcome yet (incl. NOMONEY/BUSYOUT/SIP errors, which carry no outcome) is NOT processed → stays blue → the button will not appear until an outcome is chosen for everyone.
5. **BUSYOUT = system error** — all external lines are busy on Unitalk's side. Like NOMONEY: the contact stays `assigned`, the button is blue.
6. **FAIL/41 = not-reached** — temporary network failure (Temporary Failure); since obzvon-1 it reads «📞 Не дозвонилась» (state-aware), not the old «Звонок оборвался». The 📞 button is still not shown (it is in `_NO_CALL_COMBOS`). Only `FAIL/1` remains the dead-number text + the sole auto-trash.

## Alerts in the error topic

| Event | Level | When | Meaning |
|-------|-------|------|---------|
| `unitalk_nomoney` | ERROR | Webhook: NOMONEY | Unitalk balance empty, top up |
| `unitalk_busyout` | WARNING | Webhook: BUSYOUT | Lines busy, resolves on its own |
| `dead_number_detected` | ERROR | Webhook: FAIL/1 or FAIL/41 | Bad number in the base |
| `call_error_wrong_phone` | ERROR | on_call: Unitalk rejected | Bad number in the base |
| `unknown_call_combo` | ERROR | Webhook: unknown (state, cause) | New Unitalk status |

## Real data (March 2026, 866 outbound calls)

| state | cause | count | % | What it is |
|-------|-------|-------|---|------------|
| NOANSWER | 16 | 565 | 65% | Did not pick up |
| ANSWER | 16 | 254 | 29% | Got through |
| BUSY | 17 | 22 | 2.5% | Busy |
| FAIL | 41 | 14 | 1.6% | Dead number / network unavailable |
| FAIL | 1 | 5 | 0.6% | Number does not exist |
| NOMONEY | 16 | 3 | 0.3% | No money |
| BUSYOUT | 16 | 3 | 0.3% | All external lines busy (confirmed by Unitalk docs) |

cause=16 ("Normal Clearing") — 95% of calls.

## SIP cause codes — Q.850 reference

### Working number — call result
| Code | Meaning | Q.850 |
|------|---------|-------|
| 16 | Normal completion | Normal Clearing |
| 17 | Busy | User Busy |
| 18 | No response (ringing) | No User Responding |
| 19 | No answer (no reaction) | No Answer From User |
| 21 | Call rejected | Call Rejected |

### Number problems
| Code | Meaning | Q.850 |
|------|---------|-------|
| 1 | Number does not exist | Unallocated Number |
| 27 | Out of service / out of range | Destination Out Of Order |
| 28 | Invalid number format | Invalid Number Format |

### Network / carrier problems
| Code | Meaning | Q.850 |
|------|---------|-------|
| 34 | No free channels | No Circuit/Channel Available |
| 38 | Network out of order | Network Out Of Order |
| 41 | Temporary failure | Temporary Failure |
| 42 | Network congestion | Switching Equipment Congestion |
| 127 | Unknown gateway error | Interworking, Unspecified |

## Seen FAIL causes (shipped obzvon-1)

`_KNOWN_COMBOS` (`api/routes/call_end.py`) now lists `FAIL 18/27/28/31/65` alongside the original combos, so those seen-in-production causes no longer fire `unknown_call_combo`. Their card text is «📞 Не дозвонилась» via the state-aware fallback (they are `FAIL`, not `FAIL/1`). A **genuinely novel** `(state, cause)` still logs `unknown_call_combo` (the visibility belt is intact) and renders «Неизвестная ошибка» only if its state is outside `{NOANSWER, BUSY, FAIL, ANSWER}`. (This supersedes the former "Phase 83" placeholder.)

Log levels confirmed against code: `unitalk_busyout` = WARNING, `dead_number_detected` = ERROR, `unitalk_nomoney` = ERROR, `call_error_wrong_phone` = ERROR, `unknown_call_combo` = ERROR.

---

## ⚠️ Unitalk answer on cause-code reliability (2026-04-03)

> Confirmed by the Unitalk developers. This affects the whole call-classification logic.

### What Unitalk said

1. **Cause codes are passed through as-is from the carrier** — Unitalk does not normalise or aggregate. Whatever the Uzbek carrier sent is what lands in the API.
2. **cause=16 is unreliable for classification.** When the trainee hears "the subscriber is unavailable" and hangs up herself, cause=16 (Normal Clearing) arrives — the exact same code as when nobody picked up. The carrier does not distinguish these cases.
3. **Q.850 codes are NOT uniform across carriers.** Uzbek carriers may: use one cause for different situations; substitute causes by internal routing rules; interpret the standard their own way.
4. **It is impossible to tell a "dead number" from "did not answer" programmatically** for NOANSWER/cause=16 (65% of calls). Only the trainee can tell from the carrier voice prompt → the disposition buttons.
5. **FAIL/1 and FAIL/41 are also not 100% reliable.** The carrier may misclassify.
6. **There are no hidden API fields** — everything available is already in the JSON.

### What this means for the bot

- **The disposition buttons are the only reliable way** to classify. The trainee decides by ear: "no answer", "switched off", "does not exist".
- **`last_call_cause` in the database** is useful for statistics (which cause codes arrive) but not for automatic classification.
- **Do not build logic on cause codes** — only on `state` (ANSWER/NOANSWER/BUSY/FAIL) + the trainee's disposition.
