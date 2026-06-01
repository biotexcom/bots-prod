# Contact Phones
## Table: call_bot.contact_phones
| Column | Type | Default | Description |
|--------|------|---------|-------------|
| id | bigint (identity) | auto | Primary key |
| contact_id | bigint | — | FK → contacts(id) ON DELETE CASCADE |
| phone | text | — | Full international format: +998901234567 |
| country_code | text | 'UZ' | ISO 3166 alpha-2: UZ, KZ, UA, MD, RU, TR, KG |
| is_primary | boolean | false | Primary phone used for Unitalk directCall |
| has_telegram | boolean | false | Phone has Telegram account |
| telegram_username | text | null | Without @, 5-32 chars |
| has_whatsapp | boolean | false | Phone has WhatsApp |
| created_at | timestamptz | now() | Row creation time |
## Rules
- Max 5 phones per contact (trigger enforced)
- Exactly one is_primary=true per contact (app-level validation)
- phone stored in full international format with country code prefix
- country_code is ISO 3166 alpha-2 (not phone prefix) to disambiguate +7 (RU vs KZ)
## Indexes
- `idx_contact_phones_contact_id` on contact_id (FK queries)
- `idx_contact_phones_phone` on phone (duplicate checking during import)
- `idx_contact_phones_trash_phone` on `contact_phones_trash(phone)` — migration 011; the archive-history card (AD3) joins a live contact's phones to `contact_phones_trash` by phone, this index avoids a full scan per card open.
## Trash (append-only)
`contact_phones_trash` — same schema, FK `contact_trash_id` → `contacts_trash(trash_id)` ON DELETE CASCADE. Populated by `move_to_trash` RPC. Trash is append-only: a contact is removed from `contacts` and inserted into `contacts_trash` atomically; the same contact can be trashed more than once.

Migration 012 (`012_trash_surrogate_key.sql`, shipped) gave `contacts_trash` a surrogate primary key `trash_id` (generated identity) and kept `id` as the now NON-UNIQUE original contact number — this fixed the PK collision where re-trashing a previously-trashed contact id raised a unique violation. The `contact_phones_trash` FK was re-pointed from `contacts_trash(id)` to `contacts_trash(trash_id)`. Idempotent (guarded on the `trash_id` column existing).
## Migration history
Phase 75a copied `contacts.phone` → primary row in `contact_phones`.
Phase 75b completed — `contacts.phone` and `contacts_trash.phone` columns dropped. All phone data lives exclusively in `contact_phones` / `contact_phones_trash`. Bot code updated: Contact model has no `phone` field, CardData includes `phones: list[ContactPhone]`, rendering uses `primary_phone()` helper, import inserts into `contact_phones`.
## Card rendering (shared block — `libs/templates/phone_block.py`)
The phone block is rendered identically on the обзвон card and the Потенциальные card (one shared module). Per phone:
- `_markers(phone)` assembles, in order, with no separators: `⭐` if `is_primary`; `<a href="https://wa.me/{digits}">💬</a>` if `has_whatsapp`; `<a href="{telegram_href}">📱</a>` if `has_telegram`.
- `telegram_href` = `https://t.me/{username}` when a username is set, else `https://t.me/+{digits}`.
- When the phone has a Telegram username, the `@username` is rendered on its own indented line below the number (both 📱 and `@username` link to the same target). Leading `@` is stripped before building the link; values are HTML-escaped.
- The number itself is plain text shown with a leading `+` (full international format) so Telegram auto-links "Copy / Add"; the primary is always the first line and prefixed with 📞.
- Only an Uzbek number (`+998`) may be primary: enforced at save by `primary_must_be_uz` in `contact_form_service._validate_phones`; обзвон dials the primary (`primary_phone()` helper).

Cross-link: `docs/call/phones.md` (manager view), `docs/potential` card (same block).
