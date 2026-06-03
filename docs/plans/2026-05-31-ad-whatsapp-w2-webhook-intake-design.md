# Design — W2: WhatsApp webhook intake (chakrahq → обзвон)

> Phase 2 of 4. Umbrella: `docs/plans/2026-05-31-ad-whatsapp-intake-design.md`.
> **The heart of the feature** — real-time intake. Depends on: **W1**.
> Blocks: W3.

> ⚠️ **SUPERSEDED (2026-06-02) — no `parked` status.** The "foreign → `parked`"
> branch and the migration-011 `contacts_status_check += 'parked'` item below are
> REPLACED by the project-wide `has_uz_phone` model. WhatsApp phones must be
> written through the SAME shared `normalize_phones` / `has_uz_phone` path as
> forms + Telegram ad intake: an Uzbek number → dialable (обзвон), a foreign
> number → `has_uz_phone=false` → simply not in обзвон (no `parked` status, no new
> status value). See `docs/plans/2026-06-02-trainee-fixes-design.md`. The rest of
> W2 (webhook, idempotency, WA badge, pool columns, reconciliation seam) stands.
> Lines marked **❌ parked** below are dead — kept only as history.

## 1. Goal

A person who messages a manager's WhatsApp number (ad OR organic) lands in the
trainee обзвон identically to Telegram ad leads — **if the number is a valid
Uzbek mobile**; foreign numbers are saved `parked` (not called). Real-time via a
chakrahq inbound webhook. No reply is sent to the woman.
> ❌ parked — foreign numbers are NOT a separate status; they save normally with
> `has_uz_phone=false` and just don't appear in обзвон. See SUPERSEDED banner.

## 2. Scope

**In:**
- **Migration `011_whatsapp_ad_pool.sql`** (umbrella §4):
  - `managers += receives_whatsapp_ad_leads bool NOT NULL DEFAULT false`.
  - `managers += receives_telegram_ad_leads bool NOT NULL DEFAULT false`,
    backfill from `receives_ad_leads`; **keep** old column (backward-read safe,
    `database.md` §19).
  - ❌ parked — ~~extend **`contacts_status_check`** to allow `'parked'`~~ DROPPED:
    no `parked` status. Instead add `contacts.has_uz_phone bool` (see the trainee-
    fixes design) and filter обзвон on it. The `contacts_trash` note still holds.
  - **then flip the Telegram `Channel` pool column** from `receives_ad_leads`
    (set in W1) to the new `receives_telegram_ad_leads` (E1). This is the seam: W1
    left Telegram on the old column precisely so W2's migration can introduce the
    new one without a dangling reference.
- `libs/common/ad_sources.py` — add `WHATSAPP = "whatsapp"` to `AD_SOURCES`
  (umbrella §4) → auto-enrols WhatsApp обзвон leads in priority/recycle/badge/
  archive-history.
- **`libs/.../hmac_verify.py`** — small `verify_sha256(body, secret, header)`
  helper (umbrella §8a #3).
- New project **`ad_whatsapp/`** (umbrella §3):
  - `api/routes/whatsapp.py` — `POST /webhook/whatsapp` (DishkaRoute) — webhook
    flow umbrella §6: HMAC verify → event filter → `messageId` idempotency →
    `parse_uz_phone` routing (UZ → `IntakeService.submit(channel=WHATSAPP,
    has_ad=referral?ad, name=profile.name|None)`; foreign → dedup-by-phone then
    create if absent — ❌ parked: NOT a `parked` status, just `has_uz_phone=false`
    via the shared `normalize_phones`; the contact saves normally and is excluded
    from обзвон by the `has_uz_phone` filter) → 200/500.
  - `models/webhook.py` — lenient Pydantic chakrahq payload (`extra="allow"`).
  - `repositories/redis_idempotency.py` — webhook `messageId` set (TTL ~48h).
  - `providers/` — own Dishka provider for `ad_whatsapp`'s OWN deps only
    (webhook service, idempotency repo). **Does NOT provide `IntakeService`/
    `AdIntakeRepo`** — those come from the shared `libs/providers/ad_intake.py`
    (W1, E2). Just inject them.
  - WhatsApp `Channel` = `(whatsapp, receives_whatsapp_ad_leads, WHATSAPP_EMOJI_ID)`.
  - register router + (no poller yet) in `main.py`; `module` tag `ad_whatsapp` in
    `libs/logging_config.py`.
- **Icon-per-source BADGE** in `call_bot` batch render (umbrella §7): fresh ad
  badge picks emoji by contact source (`telegram_ad`→TG, `whatsapp`→WA). This is
  the list-button custom-emoji badge (NOT the card markers — those are W4).
- Settings: `CALL__CHAKRA_WEBHOOK_SECRET` (HMAC).

**Out:** reconciliation poller (W3), card phone-links/plain-emoji (W4), full
backfill, woman-facing replies, pool-management UI, dropping old column.

## 3. Behaviour (umbrella §2.5–2.6 — the agreed table)

UZ-mobile inbound: new phone → обзвон; existing обзвон + `referral` → refresh
(rise); existing обзвон + no `referral` → no-op; in-work → source only; archived
+ `referral` → new заявка else no-op. Foreign → not dialable (`has_uz_phone=false`,
not `parked`; dedup by phone, no pile-up). Silent ingestion (umbrella §2.7).

**Dedup MUST also look in the trash, not only live `contacts` (decided
2026-06-03).** A contact archived by a manager / Потенциальные is MOVED to
`contacts_trash` and DELETED from `contacts`, so `find_live_contact_by_phone`
returns None — indistinguishable from a brand-new phone. Without a trash-by-phone
lookup, a rejected woman who just chats (no `referral`) would be wrongly created
as a NEW заявка. So: trash match + `referral` → new заявка; trash match + no
`referral` → **no-op** (do not reopen a declined woman on plain chat). Telegram
never hits this (a form submit is always a deliberate signal, `has_ad=True`); only
WhatsApp has the "just chatting" case. The trash lookup lives in the shared libs
core (W1) and is gated by `has_ad`, so Telegram behaviour is unchanged.

**Archive reason needs NO carry-over.** The обзвон trainee card already surfaces
the prior archive reason BY PHONE (`contact_phone_repo.get_archive_history`:
`contact_phones → contact_phones_trash → contacts_trash`), independent of
`contact_id`. So a fresh заявка with the same phone shows "archived N times,
reason X" for free — same shared card for form / Telegram / WhatsApp. Do NOT copy
the reason into the new row (it would go stale on the next archive).

**A foreign-only contact is DORMANT, not surfaced (verified in code 2026-06-03).**
Intake still creates it (`status='assigned'`, round-robin `assigned_to`,
`has_uz_phone=false`) for dedup + possible future manual promotion. But BOTH batch
functions (`assign_batch`, `assign_priority_batch`, migration 013) filter
`has_uz_phone = true`, so it **never appears in the trainee's обзвон list** — even
though it is "assigned". A foreign number is shown to a human only: (a) in the
Потенциальные card if the contact reaches that pipeline (phone rendered WITHOUT
⭐, gated by `has_uz_phone`), or (b) the stale-open-обзвон-card edge where the dial
guard (`card.handle_on_call`) pops "not dialable". There is NO "foreign / parked
list" surface — promoting a dormant foreign contact into обзвон is a manual flow,
out of scope (§13/umbrella). W2 must NOT invent one.

## 4. Reuse (umbrella §8/§8a — do NOT rebuild)

- HMAC verify pattern → `call_bot/api/routes/__init__.py::_verify_secret`
  (`Depends`+`hmac.compare_digest`); chakra signs the body → use the new libs
  `verify_sha256`.
- Webhook 500-on-failure + idempotency conventions (`error-handling.md` §6).
- Redis repo → mirror `redis_call_state.py`.
- Intake core, round-robin, archive-history card, `assign_priority_batch`,
  `mark_called`/`ad_first_called_at`, `move_to_trash` — all reused unchanged.
- `parse_uz_phone`/`normalize_phone` (`libs/common/phone.py`).

## 5. Security / logging / errors

- HMAC mandatory before processing; secret in `.env`; rate-limit the endpoint;
  parameterised SQL; pool-flag column from whitelist (umbrella §11).
- 500 on Redis/DB failure (retryable); no silent failure.
- Events: `wa_lead_received` (+ analytics: dest number, `source_id`/`ctwa_clid`),
  `wa_lead_parked_foreign`, `wa_lead_duplicate_ignored`, `wa_lead_noop_chat`,
  reuse `ad_lead_created`/`ad_lead_refreshed`; `flow_run_id`; full untruncated.

## 6. Tests

- HMAC verify (valid/invalid/missing). Payload parse (lenient).
- UZ-mobile routing (UZ→обзвон, foreign→parked + no pile-up on repeat).
- `submit(has_ad=…)` matrix end-to-end via the webhook (new/обзвон±ad/archived±ad
  /in-work). Idempotency (exact redelivery). Icon-per-source badge render
  (`/mock-sync` + WhatsApp emoji assertion).
- Route integration; E2E happy (ad webhook → обзвон, WA badge) + no-op (chat
  webhook on existing) + failure (500 on DB down). `ad_telegram` stays green.

## 6a. Edge cases (umbrella §15)

Must cover: **E1** (flip Telegram column in the migration), **E2** (don't
re-provide IntakeService), **E3** (`source_type=="post"` → not ad by default;
confirm with owner), **E4** (TWO archive stores — `status='archived'` still in
`contacts` (auto-archive after 5 no-answers) is found by `find_live_contact_by_
phone`; a manager/Потенциальные archive is in `contacts_trash` and NOT found.
The dedup MUST also look up the phone in TRASH: trash + ad → new заявка; trash +
no ad → **no-op** (don't reopen a declined woman on plain chat). The earlier
"trashed → treated as new → create" was WRONG for the no-ad case — superseded by
§3), **E5** (malformed payload → 200 + log, never 500; missing `messageId` → skip
idempotency), **E6** (store `normalize_phone(wa_id)` for foreign too), **E7**
(multiple rows per phone → newest wins), **E8** (webhook↔future-poller create race
→ advisory lock on normalized phone around find-or-create; preferred even though
the poller is W3).

## 7. Spec sync (final task)

`docs/ad_whatsapp/whatsapp-intake.md` — non-technical RU/UZ: who lands in обзвон
(UZ-mobile), foreign→saved-not-called, silent ingestion, WhatsApp badge,
new/ad-reclick/chat/archived behaviour. Update `docs/call/trainee/batch-list.md`
for the per-source badge. Touch `docs/<project>/` only.

## 8. Open items (umbrella §12)

1. Real chakrahq webhook payload via webhook.site (field paths: `wa_id`,
   `profile.name`, `referral.source_type`, `source_id`/`ctwa_clid`,
   `display_phone_number`/`phone_number_id`). Owner runs.
2. chakrahq retry behaviour → idempotency TTL (48h default).
3. `normalize_phone` on `wa_id` (intl digits) for UZ + foreign.
4. `country_code` to store for the WhatsApp phone (default `UZ`; revisit if test
   shows otherwise).
