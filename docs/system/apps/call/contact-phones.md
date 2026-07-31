# Contact Phones
## Table: call_bot.contact_phones
| Column | Type | Default | Description |
|--------|------|---------|-------------|
| id | bigint (identity) | auto | Primary key |
| contact_id | bigint | — | FK → contacts(id) ON DELETE CASCADE |
| phone | text | — | Full international format: +998901234567 |
| country_code | text | 'UZ' | ISO 3166 alpha-2: UZ, KZ, UA, MD, RU, TR, KG, GE |
| is_primary | boolean | false | Primary phone used for Unitalk directCall |
| has_telegram | boolean | false | Phone has Telegram account |
| telegram_username | text | null | Without @, 5-32 chars |
| has_whatsapp | boolean | false | Phone has WhatsApp |
| created_at | timestamptz | now() | Row creation time |
## Rules
- Max 10 phones per contact (trigger `check_phone_limit`, raised from 5 by migration `024_phone_limit_10.sql`). The cap is mirrored in FOUR more places, all of which must move together: `contact_form_service.MAX_PHONES` (the single Python source, imported by both request schemas), `ContactCreateRequest.phones` / `FormUpdateRequest.phones` `max_length`, `webapp/src/phone-manager.js::MAX_PHONES`, and the user-facing `PHONE_ERRORS.too_many_phones` text.
- Exactly one is_primary=true per contact (app-level validation)
- phone stored in full international format with country code prefix
- country_code is ISO 3166 alpha-2 (not phone prefix) to disambiguate +7 (RU vs KZ)
- **Uniqueness — one number (by DIGITS) per contact.** Enforced two ways (migration `014_contact_phones_unique.sql`): a UNIQUE index `uq_contact_phones_contact_digits` on `(contact_id, (regexp_replace(phone,'\D','','g')))`, and digit de-dup inside the sole writer `replace_contact_phones` (merges array entries sharing the same digits before insert: OR the booleans `is_primary`/`has_telegram`/`has_whatsapp`, keep the first non-null `telegram_username`, keep the first-seen phone text + country, preserve input order). The key is DIGITS, not raw text, because storage is mixed-format (`+998…` from the form, `998…` from ad-intake) — so `+998…` and `998…` count as the same number. De-dup happens BEFORE insert, so the constraint is never reached on the production path; a card save never fails on a duplicate array. Distinct numbers (up to the max-10 limit) are unaffected — only repeats of the same number collapse.
- **Uniqueness is per-CONTACT, not global.** Two different LIVE cards may still hold one number at the database level; what forbids it is the SERVICE-side guard below. A global unique index is a separate, independently revertible change and is deliberately NOT shipped here.
## Indexes
- `idx_contact_phones_contact_id` on contact_id (FK queries)
- `idx_contact_phones_phone` on phone (duplicate checking during import)
- `idx_contact_phones_trash_phone` on `contact_phones_trash(phone)` — migration 011; the archive-history card (AD3) joins a live contact's phones to `contact_phones_trash` by phone, this index avoids a full scan per card open.
- `uq_contact_phones_contact_digits` UNIQUE on `(contact_id, (regexp_replace(phone,'\D','','g')))` (migration 014) — one number per contact, digit-keyed (format-agnostic).
- `idx_contact_phones_digits` on `(regexp_replace(phone,'\D','','g'))` and `idx_contact_phones_trash_digits` on the trash twin (migration 025) — the expression indexes behind every digit-keyed lookup (`find_live_cards_by_digits`, `find_trashed_by_digits_on_conn`, `get_phone_history`, and both ad-intake lookups). NON-unique on purpose.
## Trash (append-only)
`contact_phones_trash` — same schema, FK `contact_trash_id` → `contacts_trash(trash_id)` ON DELETE CASCADE. Populated by `move_to_trash` RPC. Trash is append-only: a contact is removed from `contacts` and inserted into `contacts_trash` atomically; the same contact can be trashed more than once.

Migration 012 (`012_trash_surrogate_key.sql`, shipped) gave `contacts_trash` a surrogate primary key `trash_id` (generated identity) and kept `id` as the now NON-UNIQUE original contact number — this fixed the PK collision where re-trashing a previously-trashed contact id raised a unique violation. The `contact_phones_trash` FK was re-pointed from `contacts_trash(id)` to `contacts_trash(trash_id)`. Idempotent (guarded on the `trash_id` column existing).
## Migration history
Phase 75a copied `contacts.phone` → primary row in `contact_phones`.
Phase 75b completed — `contacts.phone` and `contacts_trash.phone` columns dropped. All phone data lives exclusively in `contact_phones` / `contact_phones_trash`. Bot code updated: Contact model has no `phone` field, CardData includes `phones: list[ContactPhone]`, rendering uses `primary_phone()` helper, import inserts into `contact_phones`.

Migration 014 (`014_contact_phones_unique.sql`, shipped) made "one number per contact" a guarantee: it cleaned existing duplicate rows (digit-group merge), added the digit-keyed UNIQUE index `uq_contact_phones_contact_digits`, and re-created `replace_contact_phones` to de-dup its input array by digits before insert. Fixed cards showing the same number 2–3 times (the form let a manager add the same number as a second entry to tick a messenger flag; nothing merged them). Idempotent (`CREATE UNIQUE INDEX IF NOT EXISTS` + `CREATE OR REPLACE`).
## The three writers — all guarded

Every phone write funnels through the RPC `replace_contact_phones` (drift-locked by
`tests/apps/call_bot/repositories/test_phone_write_path_drift.py`, which sweeps
`apps/call_bot`, `apps/potential` and `libs`). There are exactly THREE writers, and each
one now takes the per-number advisory lock `libs/repositories/phone_guard.py::lock_phone_digits`
before it decides:

| Writer | Entry point | Semantics on an existing number |
|---|---|---|
| manual add | `ManualAddService.create_contact` (`POST /api/webapp/contact`) | ADOPT + MERGE — existing numbers are never lost, entered ones are appended by digit key, surplus over the cap is dropped silently |
| form edit | `ContactFormService.update_form` (`PUT /api/webapp/form/{id}`) | REPLACE — the form is prefilled, so a removed number was deliberately deleted. A number living on ANOTHER live card is refused (409 `two_cards`, `form_edit_phone_conflict` at ERROR) |
| ad intake | `IntakeService.submit` | its own dedup, now under the same lock, in the pinned order: the ad-assignment lock FIRST, then the digit locks sorted |

The invariant they enforce together — **no digit key lives on two LIVE contacts** — is proven
end-to-end by `tests/apps/call_bot/services/test_phone_guard_invariant.py`, which drives all
three writers plus a manual-add/ad-intake race.

## Card rendering (shared block — `libs/templates/phone_block.py`)
The phone block is rendered identically on the call card and the potential card (one shared module). Per phone:
- `format_phone_markers(phone, *, show_star=True)` assembles, in order, with no separators: `⭐` if `is_primary and show_star`; `<a href="https://wa.me/{digits}">💬</a>` if `has_whatsapp`; `<a href="{telegram_href}">📣</a>` if `has_telegram`. The icon literals come from `libs/common/channel_icons.py` (`TELEGRAM_ICON="📣"`, `WHATSAPP_ICON="💬"`) — one icon per channel, the SAME glyphs the call list uses for an ad lead ("reachable on this channel" here = "came from this channel's ad" there). Custom `<tg-emoji>` is gone (`libs/telegram/custom_emoji.py` **deleted**): a custom emoji cannot nest in `<a href>`, and plain unicode renders identically for everyone.
- `telegram_href` = `https://t.me/{username}` when a username is set, else `https://t.me/+{digits}`.
- When the phone has a Telegram username, the `@username` is rendered on its own indented line below the number (both 📣 and `@username` link to the same target). Leading `@` is stripped before building the link; values are HTML-escaped.
- The number itself is plain text shown with a leading `+` (full international format) so Telegram auto-links "Copy / Add"; the primary is always the first line and prefixed with 📞.
- ⭐ display on the **potential** card is gated on dialability: `_format_phone_row(p, i, show_star=contact.has_uz_phone)` in `potential/.../render/formatting.py` — a foreign-only contact (`has_uz_phone=false`) shows no ⭐. `formatting.py` no longer duplicates the marker logic: it calls the shared `format_phone_markers(p, show_star=…)`, so the main-card marks are now **clickable** and ordered ⭐→💬→📣 (previously a non-clickable `<tg-emoji>` ordered ⭐→📱→💬). The call card block is unchanged in structure; a non-dialable contact never reaches the call list anyway.

The ad-channel descriptor field `Channel.icon_emoji_id` (a custom-emoji id) is renamed to `Channel.icon` holding a plain unicode badge (`TELEGRAM_ICON`); no production renderer consumed it yet (W2 not shipped), so the rename is internal. A drift-lock (`tests/libs/test_channel_icons_drift.py`) forbids `TELEGRAM_EMOJI_ID` / `WHATSAPP_EMOJI_ID` / `custom_emoji_tag` / `libs.telegram.custom_emoji` anywhere in production, and a raw `📱` in the marker/badge paths (the phone-input prompt in `batch_list.py` — RU «📱 Введите номер телефона» / UZ «📱 Telefon raqamini kiriting» — is NOT a channel marker and stays).

## Dialability — `has_uz_phone` (Phase B)
`contacts.has_uz_phone boolean NOT NULL DEFAULT false` — a DERIVED flag (migration `013_has_uz_phone.sql`), never a status. A contact is dialable ONLY if it has ≥1 Uzbek number (mobile OR city/regional landline — both are dialable).

- **Recomputed on every phone write**, three entry points, all routed through one helper:
  - form create + update → `contact_form_service.normalize_phones(phones) -> (corrected_phones, has_uz_phone)` (replaced `_validate_phones`); `has_uz_phone` persisted by `create_contact_on_conn(..., has_uz_phone=...)` / the field updater.
  - ad intake → `intake_service` computes `has_uz_number([phone])` (`libs/core/phone.py`) and passes it to `create_ad_contact_on_conn(..., has_uz_phone=...)`.
  - manual ADOPT → `adopt.merge_phones` returns `has_uz_phone` computed from the MERGED, trimmed set, so a girl who keeps an Uzbek number cannot lose call-queue eligibility by being adopted with a foreign one.
- **Per-number parsing AND the 8-country whitelist** (the `UNSUPPORTED_COUNTRY` decision) live in `libs/core/phone.py::parse_phone_for_form` (single source; `SUPPORTED_COUNTRIES` = UZ · KZ · UA · MD · RU · TR · KG · GE); only the cross-phone business rules (⭐ placement, `has_uz_phone` aggregation) live in the service. Georgia (+995, 9 national digits) is supported in the manual flow across five sites: the Python whitelist + flag run, `COUNTRY_CODES`, `PHONE_LENGTHS.GE`, `FORMAT_MASKS.GE` and the circle-masked `webapp/assets/flags/ge.svg`. A Georgian-only card is dialable by nobody — `has_uz_phone=false` keeps it out of the queue, which is the existing rule for every foreign number.
- **Dialable = any plausible Uzbek number (country code 998), not merely ISO=UZ.** `parse_uz_phone` keys on `country_code == 998` and `is_possible_number` only (5-bugfixes phase: changed from `is_valid_number`) — it does NOT filter by number type NOR by strict operator-prefix validity, so UZ *mobile* AND *city/regional landline* (e.g. `+99866…` Samarkand, `+99871…` Tashkent) AND newer/unknown operator codes absent from libphonenumber UZ metadata (e.g. `96` — prod contact 7805) all count as dialable; only wrong-length garbage and foreign numbers are rejected. `normalize_phones` keys both `has_uz_phone` and the ⭐ target on `parse_uz_phone(e164)` — the SAME definition ad-intake (`has_uz_number`) uses. (Historical note: the type filter that used to reject landlines, and then `is_valid_number` rejecting code-96, both surfaced as a false "not Uzbek" popup on valid UZ numbers; telephony is now the final arbiter.)
- **⭐-on-Uzbek invariant** (enforced in `normalize_phones`, replaces the rejected `primary_must_be_uz`): if any phone is a Uzbek number and the ⭐ is missing or on a foreign number → move ⭐ to the first Uzbek number; a ⭐ already on a Uzbek number is respected (manager's choice among several UZ numbers); a list with no Uzbek number keeps its ⭐ untouched (never dialed). The form (`phone-edit.js`) no longer blocks a foreign primary client-side — the server fixes it.
- **Backfill** (in migration 013): `has_uz_phone = EXISTS (… cp.phone ~ '^\+?998[0-9]{9}$')`. The regex tolerates BOTH storage formats — the form keeps the `+` (`assemblePhone` → `+998…`), ad-intake strips it (`normalize_phone` → `998…`). The backfill is a one-time LEXICAL approximation (digit pattern, not full validation — SQL cannot call `phonenumbers`): an invalid-but-998 number may backfill `true`. This is intentional and self-correcting — the authoritative runtime recompute fixes the flag on the next phone write. The lexical pattern now MATCHES runtime semantics for UZ landlines (both treat any valid 998 number as dialable). Existing data is overwhelmingly valid UZ numbers, so practically all backfill to true.
- **Queue filter**: `has_uz_phone = true` is ANDed into BOTH `assign_batch` (recycle path, migration 006) AND `assign_priority_batch` (fresh ad-lead path, migration 010) by migration 013 — a foreign-only contact never enters a call batch.
- **No dial guard** (5-bugfixes phase): the former pre-dial `parse_uz_phone(primary) is None` guard + `dial_not_uz()` toast in `card.handle_on_call` were REMOVED. The call is always placed to the starred number; the assign filter (`has_uz_phone = true`) + the ⭐-on-Uzbek invariant already guarantee a UZ primary, and telephony is the final arbiter (`WRONG_PHONE` → auto-trash) for the only edge (a stale card after a phone edit).
- **No index** on `has_uz_phone`: low-selectivity boolean on a ~1.4k-row table; Postgres would not use a standalone boolean index, and the `assign_*` predicate is already complex. Deliberate skip.
- **`+7` is RU or KZ** (range-picked by `region_code_for_number`); both are supported, the manager can switch the country on the form.

Cross-link: `ai/surfaces/qa-assistant/call/skills/call-phones/SKILL.md` (manager view), `system/calling.md` (dial guard), `system/batch-list.md` / `system/batch-distribution.md` (queue filter), `docs/potential` card (same block).
