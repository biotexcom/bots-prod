# Design — W2: WhatsApp webhook intake (chakrahq → обзвон)

> Phase 2 of 4. Umbrella: `docs/plans/2026-05-31-ad-whatsapp-intake-design.md`.
> **The heart of the feature** — real-time intake. Depends on: **W1** and **AD4**
> (`docs/plans/2026-06-10-ad-leads-pool-only-design.md` — implement AD4 FIRST).
> Blocks: W3.

> ✅ **AD4 CONSISTENCY PASS (2026-06-10).** AD4 changed the assignment rule: an ad
> lead is ALWAYS assigned to a pool manager (cap ignored), the all-active-managers
> fallback is DELETED, parking only when the channel's pool is empty, fresh ad
> leads flow ONLY through the (pool-gated) priority step. WhatsApp inherits all of
> it through the shared `_pick_seat` / `Channel.pool_flag_column`. This doc was
> updated accordingly: no fallback wording, plain-unicode badge (custom emoji is
> deleted from the codebase; `Channel.icon` carries 📣/💬), foreign leads created
> UNASSIGNED.

> ✅ **No `parked` status — `has_uz_phone` model is final and SHIPPED (migration
> 013, Phase B).** WhatsApp phones go through the SAME shared `normalize_phones` /
> `has_uz_phone` path as forms + Telegram intake: Uzbek mobile → dialable (обзвон);
> foreign → `has_uz_phone=false` → simply not in обзвон (no status value). All the
> old "foreign → `parked`" / `contacts_status_check += 'parked'` text has been
> removed from this doc. The migration below is **renumbered 014** and slimmed (the
> `has_uz_phone` column already exists from 013).

## 1. Goal

A person who messages a manager's WhatsApp number (ad OR organic) lands in the
trainee обзвон identically to Telegram ad leads — **if the number is a valid
Uzbek mobile**. A foreign number is saved normally with `has_uz_phone=false` and
just does not appear in обзвон. Real-time via a chakrahq inbound webhook. No reply
is sent to the woman.

## 2. Scope

**In:**
- **Migration `014_whatsapp_ad_pool.sql`** (umbrella §4) — NOTE: 011/012/013 are
  already taken (`011_trash_phone_index`, `012_trash_surrogate_key`,
  `013_has_uz_phone`), so this is **014**, and it is SLIM (no `parked`, no
  `has_uz_phone` — both already done in 013):
  - `managers += receives_whatsapp_ad_leads bool NOT NULL DEFAULT false`. The
    WhatsApp pool is set **manually in the DB by the owner** (no UI — by design);
    until set, WhatsApp ad leads are PARKED (`status='new'`, `assigned_to=NULL`)
    and wait — they NEVER go to non-pool managers (AD4 rule); the first manager
    the owner flags drains them newest-first via her next batch build.
  - `managers += receives_telegram_ad_leads bool NOT NULL DEFAULT false`,
    backfill from `receives_ad_leads`; **keep** old column (backward-read safe,
    `database.md` §19).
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
    routing via the shared core. `has_ad = message.referral is present`
    (source_type `ad` OR `post` — owner: both count, E3). UZ mobile →
    `IntakeService.submit(channel=WHATSAPP, has_ad=..., name=profile.name|None)`;
    foreign →
    same `submit` path, where the shared `normalize_phones` sets
    `has_uz_phone=false` so the contact saves normally and is excluded from обзвон
    by the `has_uz_phone` filter (NO `parked` status) → 200/500.
  - `models/webhook.py` — lenient Pydantic chakrahq payload (`extra="allow"`).
  - `repositories/redis_idempotency.py` — webhook `messageId` set. **One key per
    `messageId` with a TTL (~48h, the Meta retry window); the key SELF-EXPIRES, so
    Redis never accumulates — no manual cleanup.** Survives bot restart (Redis is
    the source of truth, not in-memory), so a redelivery after a restart is still
    deduped.
  - `providers/` — own Dishka provider for `ad_whatsapp`'s OWN deps only
    (webhook service, idempotency repo). **Does NOT provide `IntakeService`/
    `AdIntakeRepo`** — those come from the shared `libs/providers/ad_intake.py`
    (W1, E2). Just inject them.
  - WhatsApp `Channel` = `(source="whatsapp", pool_flag_column="receives_whatsapp_ad_leads", icon=WHATSAPP_ICON)` — `WHATSAPP_ICON` = 💬 from `libs/common/channel_icons.py` (plain unicode; the old `WHATSAPP_EMOJI_ID` / `libs/telegram/custom_emoji.py` premium-emoji mechanism is DELETED from the codebase).
  - register router + (no poller yet) in `main.py`; `module` tag `ad_whatsapp` in
    `libs/logging_config.py`.
- **Icon-per-source BADGE** in `call_bot` batch render (umbrella §7): the fresh-ad
  list button shows the channel icon instead of its number, picked by contact
  source (`telegram_ad`→📣, `whatsapp`→💬, both from `libs/common/channel_icons.py`
  — plain unicode, custom emoji is deleted). NOT the card markers — those are W4.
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

**A foreign-only contact is DORMANT, not surfaced — and UNASSIGNED (updated for
AD4, 2026-06-10).** Intake still creates it (`has_uz_phone=false`) for dedup +
possible future manual promotion, but with `status='new'`, `assigned_to=NULL` —
NOT through the round-robin (the earlier "round-robin `assigned_to`" wording is
superseded: an undialable lead must not consume the pool's least-recently-assigned
recency slot nor sit "assigned" forever). BOTH batch functions (`assign_batch`,
`assign_priority_batch`, migration 013) filter `has_uz_phone = true`, so it
**never appears in any trainee's обзвон list**. A foreign number is shown to a human only: (a) in the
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
- **Redis resilience (mandatory).** All cross-update state lives in Redis, never
  in-process — a bot restart loses nothing: a webhook redelivered after a restart
  is still deduped by the persisted `messageId` key. Idempotency keys are
  per-`messageId` with a TTL (~48h) so they **self-expire and never accumulate**
  (no manual purge). No unbounded Redis structure is introduced.
- Events: `wa_lead_received` (+ analytics: dest number, `source_id`/`ctwa_clid`),
  `wa_lead_foreign_saved` (not dialable), `wa_lead_duplicate_ignored`,
  `wa_lead_noop_chat`, `wa_lead_trash_noop` (trashed + no ad),
  reuse `ad_lead_created`/`ad_lead_refreshed`; `flow_run_id`; full untruncated.

## 6. Tests

- HMAC verify (valid/invalid/missing). Payload parse (lenient).
- UZ-mobile routing (UZ→обзвон, foreign→saved `has_uz_phone=false`, not in обзвон
  + no pile-up on repeat). Trash-by-phone (trash+ad→new заявка; trash+no-ad→no-op).
- `submit(has_ad=…)` matrix end-to-end via the webhook (new/обзвон±ad/archived±ad
  /in-work). Idempotency (exact redelivery). Icon-per-source badge render
  (`/mock-sync` + WhatsApp emoji assertion).
- Route integration; E2E happy (ad webhook → обзвон, WA badge) + no-op (chat
  webhook on existing) + failure (500 on DB down). `ad_telegram` stays green.

## 6a. Edge cases (umbrella §15)

Must cover: **E1** (flip Telegram column in the migration), **E2** (don't
re-provide IntakeService), **E3** (RESOLVED by owner: `source_type` `ad` OR
`post` BOTH count as ad — matches §2 and W3 §2), **E4** (TWO archive stores — `status='archived'` still in
`contacts` (auto-archive after 5 no-answers) is found by `find_live_contact_by_
phone`; a manager/Потенциальные archive is in `contacts_trash` and NOT found.
The dedup MUST also look up the phone in TRASH: trash + ad → new заявка; trash +
no ad → **no-op** (don't reopen a declined woman on plain chat). The earlier
"trashed → treated as new → create" was WRONG for the no-ad case — superseded by
§3. **The trash-by-phone lookup MUST use the surrogate `trash_id` (migration 012),
not the old `contacts_trash.id` PK** — `012_trash_surrogate_key` fixed a PK
collision; reuse the `get_archive_history` join shape (`contact_phones_trash →
contacts_trash` by phone) which already keys on `trash_id`), **E5** (malformed
payload → 200 + log, never 500; missing `messageId` → skip idempotency), **E6**
(store `normalize_phone(wa_id)` for foreign too), **E7** (multiple rows per phone
→ newest wins), **E8** (webhook↔poller create race → Postgres advisory lock on the
normalized phone `pg_advisory_xact_lock(hashtext(phone))` around find-or-create;
ship it in W2 even though the poller is W3, so W3 inherits the guard).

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
