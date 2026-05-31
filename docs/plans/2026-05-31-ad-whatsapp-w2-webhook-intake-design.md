# Design — W2: WhatsApp webhook intake (chakrahq → обзвон)

> Phase 2 of 4. Umbrella: `docs/plans/2026-05-31-ad-whatsapp-intake-design.md`.
> **The heart of the feature** — real-time intake. Depends on: **W1**.
> Blocks: W3.

## 1. Goal

A person who messages a manager's WhatsApp number (ad OR organic) lands in the
trainee обзвон identically to Telegram ad leads — **if the number is a valid
Uzbek mobile**; foreign numbers are saved `parked` (not called). Real-time via a
chakrahq inbound webhook. No reply is sent to the woman.

## 2. Scope

**In:**
- **Migration `011_whatsapp_ad_pool.sql`** (umbrella §4):
  - `managers += receives_whatsapp_ad_leads bool NOT NULL DEFAULT false`.
  - `managers += receives_telegram_ad_leads bool NOT NULL DEFAULT false`,
    backfill from `receives_ad_leads`; **keep** old column (backward-read safe,
    `database.md` §19).
  - extend `contacts_status_check` (+ trash) to allow `'parked'`.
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
    create `parked` if absent) → 200/500.
  - `models/webhook.py` — lenient Pydantic chakrahq payload (`extra="allow"`).
  - `repositories/redis_idempotency.py` — webhook `messageId` set (TTL ~48h).
  - `providers/` — own Dishka provider.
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
+ `referral` → new заявка else no-op. Foreign → `parked` (dedup by phone, no
pile-up). Silent ingestion (umbrella §2.7).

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
