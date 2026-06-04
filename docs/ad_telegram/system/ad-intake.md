# System — ad-intake (public Telegram lead form)

Technical twin of `docs/ad_telegram/ad-intake.md`. Source of truth: `ad_telegram/` code. Cross-project rule: `ad_telegram` never imports `call_bot`; shared primitives live in `libs/`.

## Screens ↔ files

| Surface | File |
|---|---|
| Public router + handlers (welcome, 3 questions, confirm) | `ad_telegram/features/intake/handlers.py` |
| Validators (`_validate_name`, `_validate_phone`, age) | `ad_telegram/features/intake/handlers.py` |
| Intake orchestration (dedup, round-robin, create) | `ad_telegram/services/intake_service.py` (`submit`) |
| Repo (find/create/refresh/phone) | `ad_telegram/repositories/ad_intake_repo.py` |
| Repo protocol | `ad_telegram/services/protocols.py` |

## Submit flow — `IntakeService.submit(telegram_id, name, age, phone_e164)`

`phone = normalize_phone(phone_e164)` (digits, no `+`). One transaction:
1. `find_live_contact_by_phone_on_conn` → dedup:
   - match in `_IN_WORK` → `set_source_on_conn`, return `already_assigned`.
   - match in `_OBZVON_STAGE` → `refresh_ad_contact_on_conn`, return `refreshed`.
2. else round-robin `_pick_seat` (ad-receiver seats, else active seats) → `assigned_to`.
3. `create_ad_contact_on_conn(name, age, source='telegram_ad', assigned_to, has_uz_phone=…)` → `replace_primary_phone_on_conn(phone)`; return `created`.

## Dialability — `has_uz_phone` (Phase B)

The public form only accepts a valid Uzbek number — mobile OR city/regional landline (`parse_uz_phone`, which filters on country code 998 only, not number type), so an ad lead is **always** dialable. For uniformity it still routes through the shared dialability primitive instead of hard-coding `true`:

- `intake_service` computes `dialable = has_uz_number([phone])` (`libs/common/phone.py`) and passes `has_uz_phone=dialable` to `create_ad_contact_on_conn`, which writes the column on the same INSERT.
- This is the SAME `has_uz_phone` model used by the manual add-contact path and the обзвон queue filter — one rule for the whole project. See `docs/call/system/contact-phones.md`.
- A dialable ad lead is picked up by `assign_priority_batch` (which now also carries the `has_uz_phone = true` gate, migration 013); a hypothetical foreign lead would be created but excluded from the queue — no special-casing.

## W2 (WhatsApp) — `parked` status DROPPED

The earlier W2 design (`docs/plans/2026-05-31-ad-whatsapp-w2-webhook-intake-design.md`) drafted a separate `parked` STATUS + migration 011 for foreign WhatsApp leads. **Phase B supersedes it.** Do NOT add a `parked` status anywhere. WhatsApp intake MUST write phones through the SAME `has_uz_phone` path: an Uzbek WhatsApp number → dialable (in обзвон); a foreign WhatsApp number → `has_uz_phone=false` → not in обзвон, the contact still lands in Потенциальные via its normal pipeline entry. When W2 is planned, update its design doc to point here.

## Cross-links

`docs/ad_telegram/ad-intake.md` (manager view), `docs/call/system/contact-phones.md` (dialability model + queue filter), `docs/call/system/batch-distribution.md` (`assign_priority_batch`).
