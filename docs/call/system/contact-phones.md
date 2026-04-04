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
## Trash
`contact_phones_trash` — same schema, FK → contacts_trash. Populated by `move_to_trash` RPC.
## Migration
Phase 75a copied `contacts.phone` → primary row in `contact_phones`.
Phase 75b completed — `contacts.phone` and `contacts_trash.phone` columns dropped. All phone data lives exclusively in `contact_phones` / `contact_phones_trash`. Bot code updated: Contact model has no `phone` field, CardData includes `phones: list[ContactPhone]`, rendering uses `primary_phone()` helper, import inserts into `contact_phones`, sheets report receives `primary_phone` parameter.
