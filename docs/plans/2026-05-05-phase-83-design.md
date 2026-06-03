# Phase 83 — SIP cause codes: retry card for FAIL/18, FAIL/31, FAIL/41 + auto-trash for FAIL/65

## Context
Current code treats `(FAIL, 41)` as "💔 Звонок оборвался" in `_NO_CALL_COMBOS` — no retry button. The Uzbek carrier's auto-response is "номер временно не может быть вызван" (temporary, may come back). Manager Sevinch (telegram_id=8494534813) repeatedly hit this on phone +998771032392 and asked for a retry. Code needs alignment with actual carrier semantics.

## FAIL/18 evidence (added 2026-05-05)
Trainee telegram_id=8542208463 hit `unknown_call_combo state=FAIL cause=18` three times within ~90 seconds and dispositioned all three as `no_answer`:
- contact_id=8142, phone=+998505706055, 09:56:25Z, unitalk_id=1064293270
- contact_id=8144, phone=+998905293929, 09:57:11Z, unitalk_id=1064317546
- contact_id=8145, phone=+998770391732, 09:57:52Z, unitalk_id=1064465507

Q.850 cause 18 = "No user responding" — the carrier returned FAIL because the called party did not respond within the alerting window. Same retry semantics as FAIL/41 (temporary, retryable) but distinct surface — the call DID get through to the carrier; the subscriber simply didn't pick up. Trainee disposition (`no_answer`) confirms the user-facing intent.

## Production evidence — full incident table
Extracted 2026-05-05 from `docker logs bots-prod-api-1` + `call_bot.contacts*` DB.

| timestamp (UTC)        | state | cause | contact_id | phone           | manager (tg_id)        | disposition (enum)   | what manager saw on button |
|------------------------|-------|-------|-----------:|-----------------|------------------------|----------------------|----------------------------|
| 2026-04-16T09:58:34Z   | FAIL  | 31    | 102        | +998906731333   | Sabina (8542208463)*   | _(rotated)_          | _(rotated)_                |
| 2026-04-17T08:49:52Z   | FAIL  | 31    | 1778       | +998881486566   | _(rotated)_            | _(rotated)_          | _(rotated)_                |
| 2026-04-17T11:13:55Z   | FAIL  | 31    | 2656       | +998914827001   | Onora (8654437024)     | `no_answer`          | 🔔 Гудки, не берёт         |
| 2026-04-17T11:16:16Z   | FAIL  | 31    | 2692       | +998919626373   | Nigora (8600100901)    | `wrong_number`       | ❌ Неправильно набранный номер |
| 2026-04-20T08:50:18Z   | FAIL  | **65**| 4336       | +998909157788   | Nigora (8600100901)    | `wrong_number`       | ❌ Неправильно набранный номер |
| 2026-04-21T12:24:06Z   | FAIL  | 31    | 5657       | +998974800511   | Nigora (8600100901)    | `wrong_number`       | ❌ Неправильно набранный номер |
| 2026-04-21T12:51:52Z   | FAIL  | **65**| 5827       | +998971234521   | Nigora (8600100901)    | `wrong_number`       | ❌ Неправильно набранный номер |
| 2026-04-27T10:03:25Z   | FAIL  | 31    | 5469       | +998909809030   | Zaynab (8777684640)    | `phone_off`          | 📴 Абонент выключен         |
| 2026-04-28T07:31:05Z   | FAIL  | 31    | 5705       | +998918281969   | Zaynab (8777684640)    | `busy`               | ☎️ Занято                   |
| 2026-05-01T08:33:37Z   | FAIL  | 31    | 2529       | +998911321333   | Sabina (8542208463)    | `busy`               | ☎️ Занято                   |
| 2026-05-05T09:56:25Z   | FAIL  | **18**| 8142       | +998505706055   | Sabina (8542208463)    | `no_answer`          | 🔔 Гудки, не берёт         |
| 2026-05-05T09:57:11Z   | FAIL  | **18**| 8144       | +998905293929   | Sabina (8542208463)    | `no_answer`          | 🔔 Гудки, не берёт         |
| 2026-05-05T09:57:52Z   | FAIL  | **18**| 8145       | +998770391732   | Sabina (8542208463)    | `no_answer`          | 🔔 Гудки, не берёт         |
| 2026-06-02T08:22:20Z   | FAIL  | **27**| 4800       | +998500019151   | Nigora (8600100901)    | `busy`               | ☎️ Занято                   |
| 2026-06-02T10:34:21Z   | FAIL  | **28**| 23         | +998907832373   | Nigora (8600100901)    | `not_exists`         | (generic not-reached — manual) |

\*contact_id=102 / 1778 had their `webhook_call_end` rotated out of the active container log; phones recovered from `contact_phones_trash`.

## FAIL/27 evidence (added 2026-06-02 — NOT yet in scope)
New cause code seen in production, not covered by the four codes above (18/31/41/65). One incident so far:
- contact_id=4800, phone=+998500019151, 2026-06-02T08:22:20Z, unitalk_id=1126852644, manager Nigora (telegram_id=8600100901).
- Q.850 cause 27 = "Destination out of order" — the destination node failed to respond to signalling (carrier-side equipment down / network-level no-response). Semantically closest to FAIL/31/41 (temporary, number may return) → a retry card is the likely right surface, NOT auto-trash. To be decided in the planning step.
- Because `("FAIL", 27)` is absent from `_KNOWN_COMBOS`, it logged `unknown_call_combo` (ERROR) at `call_end.py:40`, the card showed the generic not-reached disposition buttons, and the manager **manually picked `busy` («☎️ Занято»)** — a guess, since no FAIL/27-specific surface exists yet.

### Dev re-test of +998500019151 (2026-06-02, trainee Trainee 7172139170, SIP 10884)
Called the SAME number that returned FAIL/27 in prod, to try to reproduce it.
- Result: **NOANSWER / cause=16, seconds_talk=0** (unitalk_id=1127617305) — FAIL/27 did NOT reproduce; the carrier returned a different code on retry.
- Operator voice prompt was Uzbek + Russian **«абонент занят»**, yet the code came back **16 (NOANSWER)**, not 17 (BUSY) and not 27. Direct confirmation of the `unitalk-api.md` rule that **cause=16 is unreliable** — the carrier's "занят"/"недоступен" voice does NOT map to a stable cause code.
- Takeaway: Q.850 codes are not stable per call for the same number (FAIL/27 → NOANSWER/16 across two attempts). Reinforces routing FAIL/27 (like FAIL/31/41) to a **retry card**, never auto-trash — the number is reachable, the code is just volatile.

## FAIL/28 evidence (added 2026-06-02 — NOT yet in scope)
Second new cause code seen the same day as FAIL/27, also uncovered by the four scoped codes (18/31/41/65). One incident so far:
- contact_id=23, name "Nilufar Maxkamova", phone=+998907832373, 2026-06-02T10:34:21Z, unitalk_id=1130058261, manager Nigora (telegram_id=8600100901, SIP 11365).
- Q.850 cause 28 = "Invalid number format / address incomplete" — the carrier reports the dialed number as malformed/incomplete. Naively reads as a permanently-dead number (→ auto-trash like FAIL/65).
- Because `("FAIL", 28)` is absent from `_KNOWN_COMBOS`, it logged `unknown_call_combo` (ERROR) at `call_end.py:40`, the card showed the generic not-reached disposition buttons, and the manager **manually picked `not_exists` («Номер не существует»)** 5 seconds later → the contact was moved to trash (`trash_reason=not_exists`, trash_id=6767). A guess, since no FAIL/28-specific surface exists yet.

### Dev re-test of +998907832373 (2026-06-02, trainee Trainee 7172139170)
Recovered the phone from `contact_phones_trash` (trash_id=6767) — it is NOT lost on trash — re-inserted as a dev contact and dialed it.
- Result: the number **RINGS** (живые гудки) — it is a real, reachable subscriber, NOT an invalid/incomplete number.
- Takeaway: FAIL/28 is yet another **volatile** carrier code, exactly like FAIL/27 (which re-tested as NOANSWER/16). The carrier returned "invalid number format" for a number that demonstrably rings on retry. Routing FAIL/28 to **auto-trash would permanently lose a live lead** (as nearly happened to contact 23). → FAIL/28 belongs on a **retry card with 📞**, never auto-trash.

## What the table tells us
- **FAIL/31** dominates (8 of 13 incidents) — managers split between `no_answer`/`wrong_number`/`busy`/`phone_off`, no consensus → confirms the right surface is a generic «⚠️ Ошибка сети, попробуйте позже» retry card, not auto-trash.
- **FAIL/65** (2 of 13) — both dispositioned as `wrong_number`, both phones (4336, 5827) ended up in trash. Confirms auto-trash decision: carrier permanently rejects routing, no point asking the manager.
- **FAIL/18** (3 of 13, all 2026-05-05 same trainee/batch) — all dispositioned as `no_answer`. Trainee semantic = "didn't pick up", which matches Q.850-18 «No user responding». Confirms retry card with the «📵 Абонент не отвечает» text.
- 5 distinct managers across 12 unique phones (one phone repeats across days because contacts can resurface). Spread across 3 weeks of normal operation → these aren't a one-off batch glitch, they're steady-state carrier behaviour.

## Decisions

1. **Add new SIP cause codes to `_KNOWN_COMBOS`** in `call_bot/api/routes/call_end.py` — add `("FAIL", 18)` (`no_user_responding`), `("FAIL", 31)` (`normal_unspecified`) and `("FAIL", 65)` (`reject_unimplemented`) seen in production. Currently trigger `unknown_call_combo` error log. Add to known combos to stop error spam.
2. **FAIL/65 → auto-trash without disposition** — carrier rejected, unreachable via Unitalk. Card text: "🚫 Номер заблокирован оператором" / "🚫 Raqam bloklangan". Auto `move_to_trash(contact_id, trash_reason="blocked_by_carrier")` in webhook handler (same pattern as WRONG_PHONE in `call_service.py`). No disposition buttons shown.
3. **FAIL/18, FAIL/31, FAIL/41 → show retry card** — temporary errors, number may come back. **Remove `("FAIL", 41)` from `_NO_CALL_COMBOS` in `render_card.py`** (currently hides the 📞 button). In `_RESULT_BY_COMBO` (`contact_card.py`) add separate entries with different texts:
   - **`("FAIL", 41)`** → exact carrier voice text: "📵 Номер временно не может быть вызван" / "📵 Raqam vaqtincha chaqirib bo'lmaydi" (new template `call_result_temporarily_unreachable`). Matches what the Uzbek mobile operator tells the caller.
   - **`("FAIL", 31)`** → generic temporary error text: "⚠️ Ошибка сети, попробуйте позже" / "⚠️ Tarmoq xatosi, keyinroq qayta urining" (new template `call_result_network_error`). Normal-unspecified cause, no specific operator message.
   - **`("FAIL", 18)`** → "📵 Абонент не отвечает" / "📵 Abonent javob bermayapti" (new template `call_result_no_user_responding`). Q.850 "no user responding" — call reached the carrier but the subscriber didn't pick up within the alerting window. Distinct from FAIL/41 (carrier-level "temporarily unreachable"); here the carrier got through, the user just didn't answer.

   All three show 📞 Call button to retry. No auto-trash. Replace the existing `call_result_dropped` usage for `(FAIL, 41)` (current text "💔 Звонок оборвался" is misleading — the call didn't drop, the carrier refused routing because the subscriber is temporarily unreachable).
4. **Update `dead_number_detected` warning log** in `call_end.py:68` — narrow to `(FAIL, 1)` only. Remove `(FAIL, 41)` from the set since it's no longer "dead number"-class. FAIL/18 was never on this list.
5. **FAIL/1 → already handled** — `call_service.py` moves to trash as `dead_number` on WRONG_PHONE error.

## Tests (MANDATORY)
Add test cases in `tests/call_bot/api/routes/test_call_end.py` covering all five combos: FAIL/18 renders retry card + 📞 with "не отвечает" text, FAIL/31 renders retry card + 📞, FAIL/41 renders retry card + 📞 with new text, FAIL/65 auto-trashes the contact, unknown cause still logs `unknown_call_combo`. Add render tests in `tests/call_bot/features/trainee/test_render.py` verifying `_NO_CALL_COMBOS` and `_RESULT_BY_COMBO` entries.

## Spec sync (MANDATORY — final task of plan)
- `docs/call/trainee/call.md` — update the call-result-state table: (FAIL, 41) text changes from "💔 Звонок оборвался" to "📵 Номер временно не может быть вызван" + note that 📞 retry button is now shown. Add (FAIL, 18) with "📵 Абонент не отвечает" + retry. Add (FAIL, 31) with same behavior. Add (FAIL, 65) with auto-trash "🚫 Номер заблокирован оператором".
- `docs/call/rules.md` — update error-handling section if it enumerates cause codes.
- `call_bot/.claude/rules/unitalk-api.md` — update the "Call states in `api/history/get`" table with the new FAIL/18, FAIL/31, FAIL/65 rows. Revise the note on "Cause code reliability" since FAIL/41 is NOT a dead number — document correct carrier semantics (temporary unroutable vs no-answer-by-subscriber vs permanent rejection).
