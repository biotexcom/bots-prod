# Design — WhatsApp Ad Intake (chakrahq → обзвон) — UMBRELLA

> **Umbrella design** (full rationale + cross-cutting model). Implementation is
> split into **4 phase designs** — plan/execute each separately:
> - W1 — `docs/plans/2026-05-31-ad-whatsapp-w1-libs-core-design.md`
> - W2 — `docs/plans/2026-05-31-ad-whatsapp-w2-webhook-intake-design.md`
> - W3 — `docs/plans/2026-05-31-ad-whatsapp-w3-poller-design.md`
> - W4 — card links (§14) — **design doc not yet written** (independent, ships
>   last/any time; draft it when W4 is scheduled).
>
> Status: approved (brainstorming 2026-05-31). Each phase doc cites this umbrella
> (by §) for shared rationale; the umbrella is the single source of truth.

> ⚠️ **CORRECTIONS — READ FIRST (2026-06-03). These override any stale wording
> still left in older sections below:**
> 1. **NO `parked` status.** A foreign number is saved with `has_uz_phone=false`
>    (Phase B model, already SHIPPED in migration 013) and is simply excluded from
>    обзвон by the `has_uz_phone` filter. Ignore every "status='parked'" /
>    "`contacts_status_check += 'parked'`" / `wa_lead_parked_foreign` mention below.
> 2. **WhatsApp migration is `014`, not `011`.** 011/012/013 are already taken
>    (trash index / trash surrogate key / has_uz_phone). The W2 migration is SLIM:
>    pool columns only (`receives_whatsapp_ad_leads` + `receives_telegram_ad_leads`
>    + flip) — NO parked, NO has_uz_phone (both done in 013).
> 3. **Webhook field paths (chakra docs):** sender phone = `payload.message.from`
>    (not `contacts[0].wa_id`); ad attribution = `payload.message.referral`.
> 4. **`has_ad` = any `referral`** (`source_type` `ad` OR `post` — both count).
> 5. **Poller raises existing/archived** on a new click since the checkpoint
>    (referral IS exposed — token test done). The old "poller new-only / accepted
>    gap" is dead.
> 6. **Dedup also checks TRASH by phone** (trash+click → new заявка; trash+no-click
>    → no-op). The canonical current behaviour lives in **W2 §3 + §15 E3/E4** and
>    **W3 §3**; where this umbrella's older prose disagrees, the phase docs win.
> 7. **(2026-06-10) AD4 pool-only assignment supersedes every fallback mention.**
>    An ad lead is ALWAYS assigned to a pool manager of its channel (cap ignored,
>    delivered with her next batch, ads first); the "falls back to all active
>    managers" tier is DELETED; pool empty → lead PARKS and WAITS (never goes to a
>    non-pool manager); fresh ad leads flow only through the pool-gated priority
>    step. Authority: `docs/plans/2026-06-10-ad-leads-pool-only-design.md` —
>    implement AD4 BEFORE W2. Foreign (undialable) leads are created UNASSIGNED.
> 8. **(2026-06-10) Custom emoji is DELETED from the codebase.** Ignore every
>    `TELEGRAM_EMOJI_ID` / `WHATSAPP_EMOJI_ID` / `libs/telegram/custom_emoji.py` /
>    `icon_custom_emoji_id` mention below — badges are plain unicode from
>    `libs/common/channel_icons.py` (📣 Telegram, 💬 WhatsApp), carried by
>    `Channel.icon` (field name is `icon`, not `icon_emoji_id`).

## 1. Goal (one paragraph)

**Anyone who messages a manager's WhatsApp number** (Meta "Click-to-WhatsApp" ad
OR organic, e.g. a friend referral) must land in the trainee calling queue
(обзвон) **identically** to Telegram ad leads — **provided the number is a valid
Uzbek mobile**; foreign numbers are stored with `has_uz_phone=false` (not called,
no `parked` status). A fresh lead
jumps to the top of the batch with a **WhatsApp icon**, follows the exact same
lifecycle (priority, 3-day recycle, becomes a plain numbered contact after the
first real call), and reuses the same trainee card (incl. the "previously
archived" note). Differences vs Telegram: the **entry channel** (inbound webhook
from chakrahq + a reconciliation poller, not a bot form), a **separate
round-robin pool**, **no woman-facing replies**, and **no-op on repeat messages**
(chat flood, §2.6). A new phone always enters; an existing/archived contact is
only moved up by a fresh ad click (`referral`), and ad attribution is also logged.

## 2. Locked decisions (from the brainstorming Q&A)

1. **Source of leads** — **two paths, both in this phase**: (a) chakrahq
   **inbound webhook** (real-time, primary); (b) a **reconciliation poller** that
   periodically pulls recent chats via the chakrahq **External REST API** to
   recover anything missed during bot downtime — so no manual CSV is needed for
   gaps (see §6b). chakrahq DOES expose a REST API (`List chats` / `List chat
   messages`, Bearer token) — an earlier note that it had none was WRONG.
   Reliability = webhook + sender retries + idempotency + poller catch-up.
2. **Assignment** — **round-robin**, same algorithm as Telegram, but over a
   **separate pool** of managers (new flag `receives_whatsapp_ad_leads`).
3. **Rename** — existing `managers.receives_ad_leads` → semantically "Telegram".
   Done backward-read-safely (add new column + backfill, keep old; drop later).
4. **Lead data** — **phone + name**. Store `payload.contacts[0].profile.name`
   when present (trimmed, ≤100 chars per `contacts_name_length`) so the
   trainee/manager can find her in WhatsApp by name. `age`/`city` stay NULL
   (trainee fills on the call). If chakrahq sends no profile name, `name` stays
   NULL. **Store as-is: trim + cap at 100 chars; do NOT title-case** (WhatsApp
   profile names may carry emoji / intentional casing — title-casing would
   mangle them; differs from the Telegram form which validates letters-only).
   → libs core `create_ad_contact_on_conn` / `IntakeService.submit` must accept
   **optional** `name: str | None` and `age: int | None` (today both required;
   columns are already nullable, so the INSERT tolerates NULL).
5. **Core rule (owner-confirmed): move a woman into / up the queue ONLY on a
   real signal — she is brand-new OR she clicked the ad again. Plain chatting
   (no `referral`) never moves her.** First, the phone filter:
   - `parse_uz_phone(wa_id) != None` (valid UZ mobile) → eligible for обзвон.
   - else (foreign — landlines can't occur on WhatsApp) → save normally with
     `has_uz_phone=false` (phone `has_whatsapp=true`), **never** in обзвон (no
     `parked` status); repeat messages from a foreign number → no-op.
   So both `referral` AND new-vs-existing matter (see §6 for the exact branches).
6. **Per-state behaviour (the agreed table).** For a UZ-mobile inbound:
   - **New phone (not in DB)** → create + into обзвон (badge, round-robin,
     `has_whatsapp=true`). Ad or organic — irrelevant; she is new.
   - **Existing at обзвон stage** (new/assigned/called/blocked):
     - message **has `referral`** (ad re-click) → **refresh** (rise to top).
     - message **no `referral`** (plain chat) → **no-op** (ensure
       `has_whatsapp=true` only; do NOT rise, do NOT reassign).
   - **In work** (hot/warm/in_program) → set source only (nothing visible).
   - **Archived**:
     - **has `referral`** → **new заявка** at the top (genuine renewed interest).
     - **no `referral`** → **no-op** (a declined woman's casual "привет" must not
       reopen calls).
   So `referral` IS used — as the "raise an EXISTING/archived contact" signal —
   not merely analytics. (Earlier "analytics-only" note was wrong.) `messageId`
   idempotency (§6.4) still absorbs exact redeliveries.
7. **Silent ingestion** — we do **NOT** send any WhatsApp reply to the woman (no
   send channel in scope; the manager answers her in WhatsApp). All Telegram
   `ad-intake` reply texts / 24h-limit / form / "исправить" are **N/A**.
8. **Icon per source** — the batch render currently hardcodes the Telegram emoji
   for every fresh ad lead; it must pick the emoji **by contact source**
   (`telegram_ad` → `TELEGRAM_EMOJI_ID`, `whatsapp` → `WHATSAPP_EMOJI_ID`,
   both already in `libs/telegram/custom_emoji.py`).
9. **Logging for attribution** — every accepted webhook logs (INFO, untruncated):
   destination business number (`display_phone_number` / `phone_number_id`), ad
   `source_id` + `ctwa_clid`, sender phone, `messageId`, gate decision, dedup
   outcome, assigned manager. Lets the owner count "new leads/day per number /
   per manager".
10. **Reconciliation poller — IN THIS PHASE.** A background job calls the
    chakrahq External API on an interval (and on startup, to cover the just-ended
    downtime), walks recent chats, and ingests any ad lead the webhook missed —
    deduped by `messageId`/phone so it never doubles a webhook-created contact.
    This is the "webhook + polling for reliability" originally requested. See §6b.
11. **Bulk history backfill — OUT OF SCOPE this phase** (owner deferred it). The
    poller covers only the recent window for downtime recovery; a full historical
    import (page through all chats) is a later, easy add on the same API.

## 3. Architecture (Variant A — shared core in libs)

- **`libs/ad_intake/`** — extract the channel-agnostic intake core OUT of
  `ad_telegram/` (mechanical move, behaviour identical):
  - `service.py` — `IntakeService` (the dedup state machine; today in
    `ad_telegram/services/intake_service.py`).
  - `round_robin.py` — `pick_least_recently_assigned` (today in
    `ad_telegram/services/round_robin.py`).
  - `models.py` — `ManagerSeat`, `AdDedupMatch`, `IntakeOutcome`, `IntakeKind`
    (today in `ad_telegram/models/intake.py`).
  - `repo.py` — `AdIntakeRepository` + `AdIntakeRepo` Protocol (today in
    `ad_telegram/repositories/ad_intake_repo.py` + `services/protocols.py`).
  - `channel.py` — **new** `Channel` descriptor (see §5).
- **`ad_telegram/`** — becomes a thin adapter: bot + form FSM call the libs core
  with the Telegram `Channel`. Two call-site changes only: (1) update import
  paths; (2) pass `has_ad=True` to `submit()` (a form submit is always a
  deliberate signal → today's refresh/new-заявка behaviour preserved). Its tests
  stay green.
- **DI — provide the libs core ONCE (CRITICAL).** Today
  `ad_telegram/providers/ad_intake.py` provides `IntakeService` + `AdIntakeRepo`.
  Two adapters must NOT both provide the same type (Dishka = duplicate-provider
  error). Move that provider to **`libs/providers/ad_intake.py`**, registered once
  via `get_libs_providers()`. `ad_telegram` and `ad_whatsapp` only INJECT
  `IntakeService` (the `Channel` is a call-site arg, so one shared instance serves
  both). `ad_whatsapp`'s own provider supplies only its extras (idempotency repo,
  chakra client, checkpoint, poller).
- **`ad_whatsapp/`** — new top-level project, webhook-only (no bot, no UI):
  - `api/routes/whatsapp.py` — `POST /webhook/whatsapp` (HMAC + gate + idempotency
    → libs core).
  - `services/` — `WhatsAppIntakeService` thin wrapper if needed (parse payload →
    call libs `IntakeService` with WhatsApp `Channel`), or call libs core
    directly from the route via `FromDishka`.
  - `repositories/redis_idempotency.py` — Redis processed-`messageId` set (TTL),
    **webhook only** (exact-redelivery dedup). The poller dedups by phone-
    existence instead (§6b), so it does not need this set.
  - `models/webhook.py` — Pydantic models for the chakrahq payload (lenient,
    `extra="allow"`, like `call_bot/models/unitalk.py`).
  - `services/chakra_api_client.py` — **new** httpx-based client for the chakrahq
    External API (`List chats`, `List chat messages`); Bearer token from Settings;
    `@stamina.retry` on chakra API errors.
  - `services/reconciliation.py` — **new** poller: walk recent chats since the
    Redis checkpoint, ingest missed ad leads via the libs core (see §6b).
  - `repositories/redis_checkpoint.py` — **new** last-processed `updatedAt`
    cursor in Redis (survives restart).
  - `providers/` — own Dishka provider file (zero edits elsewhere except `main.py`
    router include + lifespan task start).
- **Monorepo boundaries** — `ad_whatsapp` and `ad_telegram` both depend only on
  `libs/`; no cross-project import (drift-lock test stays green).

## 4. Database migration (`db/migrations/call_bot/014_whatsapp_ad_pool.sql`)

> Renumbered **014** (011/012/013 taken) and SLIM — pool columns ONLY. The old
> `parked` status / `contacts_status_check` change is GONE: foreign numbers are
> excluded from обзвон by the `has_uz_phone=false` filter already shipped in
> migration 013 (Phase B). See the top CORRECTIONS banner.

- `ALTER TABLE call_bot.managers ADD COLUMN IF NOT EXISTS receives_whatsapp_ad_leads boolean NOT NULL DEFAULT false;`
- `ALTER TABLE call_bot.managers ADD COLUMN IF NOT EXISTS receives_telegram_ad_leads boolean NOT NULL DEFAULT false;`
  then `UPDATE call_bot.managers SET receives_telegram_ad_leads = receives_ad_leads;`
  (backfill). **Keep** `receives_ad_leads` for now (backward-read safe per
  `database.md` §19); a later cleanup migration drops it once code no longer reads it.
- **Foreign numbers — NO status change in this migration.** A non-UZ-mobile
  contact is saved normally with `has_uz_phone=false` (shared `normalize_phones`);
  both batch functions already filter `has_uz_phone = true` (migration 013), so it
  never enters обзвон. NO `parked` status, NO `contacts_status_check` edit.
- No new contact columns — `source` + `ad_first_called_at` + `has_uz_phone` (013)
  already exist (migrations 007 / 009 / 013 + `contact_phones`).
- `libs/common/ad_sources.py` — add `WHATSAPP = "whatsapp"` and include it in
  `AD_SOURCES` (one line). (`AD_SOURCES` is really the "priority/badge origins"
  set; the name stays for compat. WhatsApp leads are not all literally ads — ad
  vs organic lives only in logs via `referral` — but they all get the same
  priority + WhatsApp badge.) This auto-enrols WhatsApp обзвон leads into
  `assign_priority_batch` (priority + recycle + numbering), the archive-history
  card (by phone), and `is_ad_source` badge logic — no other lifecycle code.
  Note: a foreign-only `source=whatsapp` contact also carries the badge set but
  never reaches the batch (`has_uz_phone` filter), so the badge is harmless.
- Who toggles the pool flags is out of scope: the owner sets them manually in the
  DB (no UI). Until set, WhatsApp leads PARK and wait for the first flagged
  manager (AD4 rule, correction #7 — no fallback to all active managers).

## 5. Channel abstraction (`libs/ad_intake/channel.py`)

```
@dataclass(frozen=True, slots=True)
class Channel:
    source: str            # "telegram_ad" | "whatsapp"
    pool_flag_column: str   # "receives_telegram_ad_leads" | "receives_whatsapp_ad_leads"
    icon_emoji_id: str      # TELEGRAM_EMOJI_ID | WHATSAPP_EMOJI_ID
```
Re-application behaviour is driven by a `has_ad: bool` arg to `submit()` (NOT a
channel field): Telegram always `True` (form submit = deliberate signal →
refresh/new заявка as today); WhatsApp passes `has_ad` from the message's
`referral` (webhook) or the poller policy (§6b).

- `IntakeService.submit(...)` takes a `Channel` and threads `channel.source` into
  create/refresh/set-source.
- Round-robin seat query (`AdIntakeRepository._seats`) is parameterised:
  - **pool filter** — bind the pool flag column safely. The column name is a
    fixed whitelist (the two known columns); validate against a `frozenset`
    before use, OR expose two explicit repo methods. **No string interpolation
    of arbitrary input** (`security.md` §5 / `database.md` dynamic-SQL rule).
  - **recency source filter** — measure `last_assigned_at` over contacts of
    **this channel's source only** (`source = $whatsapp`), so Telegram
    assignments don't skew the WhatsApp queue and vice-versa. (Today it scans all
    `AD_SOURCES`; per-channel scan is the change.)
- Telegram `Channel` pool column: **`receives_ad_leads` in W1** (the column that
  exists today — W1 ships no migration), **flipped to `receives_telegram_ad_leads`
  in W2** (when migration 014 adds + backfills it). Do NOT reference
  `receives_telegram_ad_leads` in W1 — it does not exist yet (ordering bug).
- WhatsApp `Channel` = `(whatsapp, receives_whatsapp_ad_leads, WHATSAPP_EMOJI_ID)`
  — exists only from W2.

## 6. Webhook flow (`ad_whatsapp/api/routes/whatsapp.py`)

`POST /webhook/whatsapp` — recommended `DishkaRoute` + `FromDishka[...]` (matches
`call_bot` unitalk routes); `_verify_secret`-style dependency or inline HMAC.

1. **HMAC verify** — read the **raw body bytes**; compute HMAC-SHA256 with the
   chakrahq team secret (`.env`, e.g. `CALL__CHAKRA_WEBHOOK_SECRET`); compare to
   header `X-Chakra-Signature-256` (no `sha256=` prefix) via
   `hmac.compare_digest`. Mismatch → **401**, log `wa_webhook_invalid_signature`.
2. **Parse** — lenient Pydantic model. Read `event`; only `event == "message"` is
   processed (✅ confirmed via chakra docs `apidocs.chakrahq.com/doc-919167`: event
   ∈ `message | status | message_echo | smb_message_echo`; ignore everything but
   `message`, esp. the two `*_echo` OUTBOUND echoes). Field paths (chakra docs):
   sender phone = **`payload.message.from`** (e.g. `"919911223344"`; the earlier
   `payload.contacts[0].wa_id` is the WhatsApp-Cloud alias — prefer `message.from`
   per chakra), name = `payload.contacts[0].profile.name`, chakra id =
   `payload.messageId`, WhatsApp id = `payload.externalId` (= `message.id`),
   ad attribution = **`payload.message.referral`** (full WhatsApp message object;
   `source_type=="ad"`, `source_id`, `headline`, `ctwa_clid`).
3. **Event filter** — process `event=="message"`; else **200** ignore. Compute
   `has_ad = payload.message.referral is present` — i.e. **`source_type` is `ad`
   OR `post`** (owner decision 2026-06-03: a paid ad and an organic FB/IG post
   click count the SAME; both are a deliberate FB/IG click → raise signal §2.6).
   Effectively: any referral on the message ⇒ `has_ad=True`. Log
   `source_type`/`source_id`/`ctwa_clid` if present.
4. **Idempotency** — Redis set key per `messageId`, TTL ~48h. If already present
   → **200** + `wa_lead_duplicate_ignored`. Else add it, continue. (Redis per
   project rule — survives restart; TTL = Meta retry window.)
5. **Submit** — `parsed = parse_uz_phone(wa_id)`:
   - **Not a UZ mobile** (`None`) → **dedup by phone first** (reuse the libs
     `find_live_contact_by_phone` already in the dedup machine): if a contact with
     this phone already exists → **no-op** (do not create a second row); only if
     absent → create one contact `source=whatsapp`, `has_uz_phone=false`, phone
     `has_whatsapp=true`, **not** in обзвон (NO `parked` status — the
     `has_uz_phone` filter excludes it). So repeated foreign messages never pile
     up rows. Log `wa_lead_foreign_saved`. Done.
   - **UZ mobile** → `normalize_phone(...)` → libs `IntakeService.submit(
     channel=WHATSAPP, phone=..., name=profile.name|None, has_ad=has_ad)`. The
     dedup machine applies the §2.6 table:
     - no match → create (обзвон, `source=whatsapp`, name=profile.name|NULL, age
       NULL, phone `has_whatsapp=true`, round-robin over WhatsApp pool).
     - обзвон-stage match → **refresh** (rise to top) **only if `has_ad`**; else
       **no-op** (ensure `has_whatsapp=true`, log `wa_lead_noop_chat`).
     - in-work (hot/warm/in_program) → set source only.
     - archived → **new заявка** **only if `has_ad`**; else **no-op**.
   - (`IntakeService.submit` gains a `has_ad: bool` parameter driving the
     existing/archived branches; Telegram always passes `has_ad=True` — a form
     submit is always a deliberate signal, so its behaviour is unchanged.)
6. **Respond** — success → **200**. Redis/DB failure → **500** so chakrahq/Meta
   **retry** (`error-handling.md` §6); never 200-on-failure (lost lead).
7. **Logging** — see §2.9; emit `wa_lead_received` (with all attribution fields)
   and the dedup outcome event. Bind a `flow_run_id` at entry.

Notes: the route must `set has_whatsapp=true` on the stored phone. The libs
`replace_primary_phone_on_conn` currently writes `country_code=UZ`; for WhatsApp
keep the same (Uzbek pool) unless the test payload shows non-UZ — decide in plan.
Whether `has_whatsapp` is set inside the libs repo (channel-driven) or by the
WhatsApp adapter is a plan-level detail; keep the libs core channel-agnostic.

## 6b. Reconciliation poller (`ad_whatsapp/services/reconciliation.py`)

Safety net so a bot/host outage does not lose leads and needs no manual export.

- **When it runs** — a supervised background `asyncio` task started in the
  lifespan (strong-ref set + `add_done_callback` for error logging, per
  `async-python-patterns`): once on **startup** (covers the downtime that just
  ended) and then on an **interval**, **owner-chosen ~a couple times a day
  (every 6–8 h)** (configurable). It is a safety net; the webhook is the
  real-time path.
- **How** (chakrahq External API, Bearer token):
  1. Read the Redis **checkpoint** (last processed `updatedAt`; first run = now
     minus a bootstrap window).
  2. `POST /v1/ext/chat` ordered by `updatedAt` desc, paginate (≤100/page) and
     stop once `chat.updatedAt < checkpoint`.
  3. For each chat changed since the checkpoint: fetch its message history
     (`POST /v1/ext/chat/{id}/message`), take phone (`primaryContactHandle.value`,
     with `+`) + name (`primaryContact`), compute the real `has_ad`, and route via
     the same libs core.
  4. Advance the checkpoint to the newest `updatedAt` processed.
- **Window = checkpoint-to-checkpoint, never a fixed "today" slice.** The
  checkpoint is the last `updatedAt` fully processed (Redis, ms epoch). The next
  run takes everything newer — so a 2-day outage is fully covered, and uneven
  intervals never drop or double a chat. The poll interval (~2×/day) only sets how
  often it wakes, not the window.
- **`has_ad` is REAL (token test done, §12.4 resolved).** The API exposes
  `referral` in message history, so the poller is behaviourally **identical to the
  webhook** (same libs core + §2.6 table). `has_ad` = there is a message with
  `referral.source_type=="ad"` AND `timestamp > checkpoint` (a NEW click since the
  last run; an old click from her original entry does NOT count — else she'd be
  raised every run). Result:
  - new phone → обзвон (ad or organic);
  - existing in обзвон + new ad click → raise; else no-op;
  - in-work → source only;
  - archived/trashed + new ad click → new заявка; else no-op.
  The old "API may not expose referral ⇒ poller is new-only ⇒ single accepted
  webhook↔poller gap" is **DELETED** — disproved by the token test. The gap is
  CLOSED.
- **Poller dedup = phone (live + trash), NOT `messageId`.** The webhook uses the
  Redis `messageId` set for exact-redelivery dedup; the poller works at chat level
  and dedups by phone via the libs core (live `find_live_contact_by_phone` + the
  trash-by-phone lookup, §15 E4). A phone the webhook already created → poller
  finds it → refresh/no-op per the table, never a double-create. (The `messageId`
  set stays webhook-only.)
- **Full history backfill — NOT in this phase** (owner: "выгрузку всех контактов
  пока не реализовывай"). The same API could later page through ALL chats for a
  one-time import, but it is out of scope now. The poller only covers the
  **recent window** (since the checkpoint) for downtime recovery.
- **Errors** — chakra API failures are retried (`@stamina.retry`); a failed poll
  cycle logs and is retried next interval (never crashes the bot). Reuses the
  `events_isolation` / DB transaction so a poller submit racing a webhook submit
  for the same phone is safe.
- **Tests** — mock the chakra API client (httpx via TestProvider); assert
  checkpoint advance, pagination stop, dedup vs a webhook-created contact,
  UZ→обзвон vs foreign→not-dialable, new-ad-click-since-checkpoint → raise,
  old-click-only / no-referral → no-op.

## 7. Trainee batch icon-per-source (`call_bot`)

- `BatchService.fresh_ad_ids` returns ids; `build_batch_keyboard` /
  `render_batch.py` hardcode `TELEGRAM_EMOJI_ID`. Change the contract so the
  render knows each fresh lead's **source** → pick emoji per source.
  - Suggested: replace the flat `fresh_ad_ids: frozenset[int]` carried into the
    keyboard with `fresh_ad_icons: dict[int, str]` (contact_id → emoji_id), built
    once in `BatchService` from each contact's `source`. Persist alongside the
    batch in Redis (`save_batch_ad_fresh` becomes id→icon, or store source).
  - Everything else (priority placement, numbering, disappearance after
    `ad_first_called_at`) is unchanged.
- `mock_server` parity: `icon_custom_emoji_id` on inline buttons is already
  exercised by Telegram-badge tests; adding a second emoji id needs no new mock
  route, but run `/mock-sync` and extend badge tests to assert the WhatsApp emoji.
- **Do not confuse the two emoji surfaces:** (1) the **fresh-lead BADGE on the
  list button** here stays a **custom emoji** (`icon_custom_emoji_id`, a button
  field — cannot be a link, stays custom); (2) the **💬/📱 markers inside the
  card** (§7a) become **plain** emoji so they can be links. Different surfaces,
  different rules.

### 7a. Clickable WhatsApp/Telegram links per phone (BOTH cards — flag-driven)

Owner decision: the **icon is the link, the phone number stays plain text
(copyable)**. Driven by the phone's flags, NOT by contact source — so it applies
to every contact, in **both** обзвон and Потенциальные cards.

- Per phone, in the phone block:
  - if `has_whatsapp` → render a clickable **💬** linking to `https://wa.me/{digits}`.
  - if `has_telegram`:
    - when `telegram_username` is set → just show `@{username}` — **Telegram
      auto-links @usernames**, so it is already tappable (opens the user); no
      explicit `<a>` needed. (Owner: "если юзернейм в телеграме он сам становится
      ссылкой".)
    - else → a clickable **📱** linking to `https://t.me/+{digits}` (phone deep
      link; opens the chat if she is on Telegram and privacy allows).
  - the phone number text itself is NOT a link (stays selectable / copyable).
- **Re-render on toggle**: when the trainee sets WhatsApp/Telegram on a phone via
  the webapp (обзвон or Потенциальные), the card re-renders and the link appears
  (the webapp save already triggers a card re-render — reuse that path).
- **Replace custom emoji with PLAIN emoji in both cards (owner-confirmed).**
  Today Потенциальные uses `custom_emoji_tag` (`<tg-emoji>`) for `💬`/`📱`; the
  обзвон card has its own phone render. Switch both to **plain** `💬`/`📱` and
  extract/reuse ONE shared phone-block formatter (libs) so both cards stay
  identical — DRY (rule of three).
- **HTML rule (CONFIRMED, why plain emoji):** Telegram does **NOT** allow a custom
  emoji (`<tg-emoji>`) nested inside a link (`<a href>`) — entities can't be
  nested that way. Plain emoji inside `<a href=…>` IS clickable. Hence the switch
  to plain emoji. `parse_mode="HTML"` already in use.

## 8. What is reused unchanged (no new logic)

- Dedup state machine, round-robin algorithm, `IntakeOutcome` (moved to libs).
- `assign_priority_batch` (010): priority placement, 3-day/1-day/30-day recycle,
  numbering after first real call — works for WhatsApp via `AD_SOURCES`.
- `mark_called` setting `ad_first_called_at` once (009); "no money"/"all lines
  busy" do not count as a call (existing rule, spec §11.2).
- Trainee обзвон card + archive-history note (`get_archive_history_by_contact`,
  keyed **by phone** across trash) — surfaces the prior archive reason for a new
  WhatsApp contact sharing the phone. No move to libs (call_bot owns the card;
  ad_whatsapp has no UI).
- Contact/phone storage, `has_whatsapp` column, `move_to_trash` (copies source).
- Webhook signature pattern, full structured logging, `TelegramErrorHandler`
  error topic, retry/idempotency conventions.

**Concrete reuse map (verified — do NOT rebuild these):**
- **HTTP client + retry** → mirror `call_bot/services/unitalk_service.py` +
  `call_bot/providers/unitalk.py`: APP-scope `httpx.AsyncClient` (yield+close) and
  `@stamina.retry(on=(httpx.HTTPStatusError, httpx.ConnectError))`. The chakra API
  client copies this shape.
- **Webhook secret/HMAC** → mirror `call_bot/api/routes/__init__.py::_verify_secret`
  (`Depends` + `hmac.compare_digest`). chakra needs HMAC-**SHA256-of-body** (a tad
  more than compare) → see §8a (extract a tiny shared verifier).
- **Webapp re-render + phone flags ALREADY EXIST** → `call_bot/api/routes/webapp/
  form.py` PUT already re-renders BOTH cards (`render_card` +
  `try_rerender_potential_card`); `webapp/src/ui/screens/phone-edit-messaging.js`
  already toggles `has_whatsapp`/`has_telegram`/`telegram_username` per phone;
  `schemas.py`/`form.py` persist them. So §7a "set flag → link appears" is **pure
  reuse — no new webapp code**.
- **`ContactPhone`** model is already in `libs/models/contact_phone.py` (shared).
- **`parse_uz_phone` / `normalize_phone`** already in `libs/common/phone.py`.
- **Redis repo pattern** → mirror `redis_call_state.py` / `redis_potential_session.py`
  for the idempotency set + checkpoint (don't invent a new abstraction).

## 8a. What to EXTRACT into `libs/` (shared by 2+ projects — DRY rule)

1. **Intake core** → `libs/ad_intake/` (already §3): used by `ad_telegram` +
   `ad_whatsapp`.
2. **Phone-block formatter** → `libs/.../phone_block.py`: ONE formatter that emits
   `📞 number` + clickable plain 💬/📱 per flag. Today Потенциальные has its own
   (`potential/.../render/phone_format.py`, custom-emoji) and обзвон has a simpler
   one with **no markers** (`contact_card.py`). Unify into one libs helper used by
   BOTH cards (rule of three — третий потребитель появился).
3. **HMAC-SHA256 body verifier** → `libs/.../hmac_verify.py`: `verify_sha256(body,
   secret, header) -> bool`. Small, reusable, testable; the chakra webhook uses it.
   (Telegram/Unitalk keep their simpler `compare_digest` of a static secret.)
4. **(optional) shared httpx provider** → if both Unitalk and chakra want one
   pooled client, lift the provider to `libs/providers/`; otherwise `ad_whatsapp`
   gets its own provider mirroring `unitalk.py`. Decide in the plan (YAGNI — own
   provider is fine if only chakra uses it).

## 9. What is new

- `libs/ad_intake/` (extracted core) + `Channel` descriptor + per-channel pool/
  recency in the seat query.
- `ad_whatsapp/` project: webhook route, payload models, Redis idempotency repo,
  provider; `main.py` includes the router (one line) — `main.py` is editable
  (only `CLAUDE.md`/`.claude/*` are forbidden).
- Migration **014** (pool flags + backfill only) + `WHATSAPP` in `AD_SOURCES`.
  (No `parked` / `has_uz_phone` — already in 013.)
- UZ-mobile routing (`parse_uz_phone`) + foreign → `has_uz_phone=false` (saved,
  not in обзвон).
- `has_ad: bool` arg on `submit()` driving existing/archived branches (Telegram
  always `True`; WhatsApp from `referral`). NOT a per-channel refresh/noop policy.
- Icon-per-source in the batch render.
- Store `profile.name` (optional name/age in libs core).
- Clickable WhatsApp/Telegram icon-links per phone in BOTH cards (обзвон +
  Потенциальные), flag-driven, re-render on webapp toggle (§7a).
- **Reconciliation poller** (recent-window only; no full backfill) + chakra API
  client + Redis checkpoint + lifespan background task (§6b).
- `.env` / Settings: `CALL__CHAKRA_WEBHOOK_SECRET` (HMAC) +
  `CALL__CHAKRA_API_KEY` (Bearer for the External API) + base URL +
  poll-interval.
- Tests + business spec (`docs/ad_whatsapp/whatsapp-intake.md`) + trainee-spec
  update for the per-source icon.

## 10. Role of `referral` and the destination number

- **`referral` (ad stamp)** has TWO uses: (1) the **raise-existing signal** —
  whether to refresh an EXISTING обзвон contact or create a NEW заявка from an
  archived one (§2.6); a NEW phone enters обзвон regardless. (2) analytics
  (`source_id`/`ctwa_clid` = which ad). The webhook reliably carries it on the
  first ad message (Meta). The poller may lack it → poller default treats
  existing contacts as no-op (§6b).
- **`display_phone_number`** = analytics only (which manager number was written
  to → "leads/day per number"). Absent → log `phone_number_id`/`wabaId`;
  optionally a `phone_number_id → manager` reference map.
- Assignment is always round-robin over the WhatsApp pool.

## 11. Cross-cutting requirements (apply in the plan)

- **DI** — `ad_whatsapp` provider in its own file; APP-scope stateless services;
  `IntakeService`/repo provided from `libs.ad_intake`; never `container.get()` in
  business code.
- **Security** — HMAC mandatory before processing; secret in `.env`; rate-limit
  the webhook endpoint (middleware); parameterised SQL only; pool-flag column
  name from a whitelist, never interpolated raw input.
- **Error handling** — webhook returns 500 on Redis/DB failure (retryable);
  narrow excepts; no silent failure (every prod-reachable error → `logger.*` so
  it reaches the error topic). chakra External API calls (poller) wrapped in
  `@stamina.retry` on chakra/HTTP errors; a failed poll cycle never crashes the
  bot (logs + retries next interval).
- **Async** — the poller is a supervised lifespan background task (strong-ref set
  + `add_done_callback`), not a bare `create_task`; shut down cleanly in lifespan
  shutdown. Reuse one `httpx.AsyncClient` (APP scope). See `async-python-patterns`.
- **Logging** — `module` tag (new top-level project → add `ad_whatsapp`→ a
  module label in `libs/logging_config.py::_add_module`); `flow_run_id`;
  `wa_lead_received` (with analytics: dest number, ad `source_id`/`ctwa_clid`) /
  `wa_lead_foreign_saved` / `wa_lead_duplicate_ignored` / `wa_lead_noop_chat`
  (existing contact, no ad) / reuse `ad_lead_created` / `ad_lead_refreshed`;
  full untruncated payload fields;
  `*_started`/`*_completed` drift-lock. Poller: `wa_reconcile_started/completed`
  with counts.
- **Bilingual UI** — none needed (no woman-facing text; trainee card already
  bilingual). No new templates beyond possibly an icon constant reference.
- **Tests** — unit: `submit(has_ad=…)` branch matrix (new→обзвон always; existing
  обзвон → refresh iff has_ad else no-op; archived → new заявка iff has_ad else
  no-op; in-work → source only), round-robin per pool, channel parameterisation;
  HMAC verify; UZ-mobile routing (UZ → обзвон, foreign → not dialable); idempotency;
  no-op-on-chat (existing, no `referral`); trash-by-phone (trash+ad→new заявка,
  trash+no-ad→no-op); payload parse; icon-per-source badge render; clickable
  WhatsApp/Telegram links (plain emoji, flag-driven, both cards); route
  integration; E2E happy (ad webhook → обзвон + wa.me link) + no-op (chat webhook
  on existing) + failure (500 on DB down); poller tests (mocked chakra API:
  new→обзвон, new ad click since checkpoint → raise existing/archived,
  old-click-only / no-referral → no-op). Keep `ad_telegram` tests green (Telegram
  passes has_ad=True → behaviour unchanged).

## 12. Open items to verify during the plan / before code

1. **Real chakrahq webhook payload** — 🟡 MOSTLY RESOLVED from chakra's official
   docs (`apidocs.chakrahq.com/doc-919167`, 2026-06-03): envelope (`event` +
   `payload`), event types (`message | status | message_echo | smb_message_echo`),
   HMAC (`X-Chakra-Signature-256`, HMAC-SHA256 of raw body, no `sha256=` prefix),
   and field paths (`message.from`, `contacts[0].profile.name`, `messageId`,
   `externalId`, `message.referral`) are all confirmed. The ONLY thing a live
   capture would add: a real CTWA-ad webhook to eyeball that chakra relays
   `message.referral` verbatim (the docs' text sample had no ad example, but
   `message` is the "full whatsapp message object" and the REST API already shows
   `body.referral`, so this is near-certain). Optional dev capture: point the
   chakra webhook at `https://{ngrok}/webhook/whatsapp`, click a test ad.
2. **chakrahq retry behaviour** on non-2xx / unreachable (this decides downtime
   recovery). If chakrahq propagates Meta Cloud API retries (backoff over hours),
   leads that arrive while the bot is **down** are **redelivered automatically**
   when it is back (idempotency dedupes). Even if chakrahq drops on failure, the
   **reconciliation poller** (§6b) recovers missed NEW leads from the API on its
   next run — so manual CSV is not the only recovery. Confirm chakrahq retry to
   set the idempotency TTL (48h default for the Meta window).
   **Dev verification**: dev already exposes the bot via ngrok (`dev-setup.md`);
   point chakrahq's webhook URL at `https://{ngrok-domain}/webhook/whatsapp`,
   put the HMAC secret in `.env.test`, and click a real CTWA ad — webhooks land
   in dev and every field/decision shows in the console logs (dev =
   ConsoleRenderer, DEBUG). Note chakrahq has one webhook URL field, so pointing
   it at dev diverts prod during the test (use a test number/workspace if prod
   is live).
3. **`normalize_phone` on `wa_id`** — `wa_id` is full international digits without
   `+`; confirm the normaliser keeps it correct for UZ and foreign numbers. NOTE:
   the External API returns the phone WITH `+` (`primaryContactHandle.value`),
   while the webhook `wa_id` has none — `normalize_phone` must yield the same
   result for both forms.
4. ✅ **RESOLVED (token test, 2026-06-03).** chakra External API: Bearer auth, base
   `api.chakrahq.com/v1/ext`. `POST /v1/ext/chat` (list, paginate via `page`,
   `orderBy updatedAt` desc, root `_data`) + `POST /v1/ext/chat/{id}/message`
   (full history, POST only). `referral` IS exposed (`body.referral`,
   `source_type=="ad"`, on the FIRST inbound message of an ad click; NOT in
   `campaign`/`source`). `updatedAt`/`timestamp` = **ms epoch**. So the poller
   passes real `has_ad` and raises existing/archived on a re-click — poller =
   webhook, gap closed (§6b). Re-clicks are real & common (full scan: 722/8514
   chats have 2+ ad referrals). See memory `project_chakra_api_token_test`.
5. **`profile.name` / destination number presence** in the real chakrahq webhook
   payload — confirm via the webhook.site capture (analytics fields).

## 13. Out of scope

- Sending any WhatsApp message back to the woman.
- Full historical contact backfill from chakra (owner deferred; easy later add
  on the same API — see §6b).
- Promoting a foreign-only (`has_uz_phone=false`) contact into обзвон. Such a
  contact is created but DORMANT — saved + assigned for dedup, yet filtered out of
  both batch functions (migration 013), so it never appears in the обзвон list and
  has no dedicated "foreign/parked" surface. Surfacing or manually promoting it is
  a later manual flow (no `parked` status — `has_uz_phone` replaced it).
- A UI to manage the WhatsApp manager pool (same mechanism as the Telegram pool).
- Dropping the old `receives_ad_leads` column (separate later cleanup migration).

## 14. Phase split (4 phases — each shippable, own spec-sync)

Seams chosen by dependency + risk. Each phase = its own design-cut, plan, execute,
post-work, deploy.

- **W1 — Extract intake core to `libs/ad_intake/` + `Channel` + `has_ad`
  (pure refactor).** Move `IntakeService`/`round_robin`/models/repo out of
  `ad_telegram`; add `Channel` and the `has_ad: bool` arg (Telegram call-site
  passes `True`). Behaviour-preserving; `ad_telegram` tests stay green. Ships
  nothing user-visible but **de-risks W2/W3**. Also lift the **phone-block
  formatter** (§8a #2) and **HMAC verifier** (§8a #3) into libs here, OR fold the
  formatter into W4 — decide in W1's plan. Depends on: nothing.
- **W2 — WhatsApp webhook intake (the heart).** Migration **014** (pool columns
  only — `parked`/`has_uz_phone` already shipped in 013) + `WHATSAPP` in
  `AD_SOURCES`; `ad_whatsapp/` project (route, HMAC verify, `messageId`
  idempotency, payload models, UZ-mobile routing, foreign → `has_uz_phone=false`
  (no `parked`), trash-by-phone dedup, `submit(has_ad)`); round-robin WhatsApp
  pool; icon-per-source **badge** (§7);
  logging; tests; business spec `docs/ad_whatsapp/`. Delivers working real-time
  intake → обзвон. Depends on: **W1**.
- **W3 — Reconciliation poller.** chakra API client (mirror UnitalkService),
  Redis checkpoint, supervised lifespan task, `has_ad`-conditional per §12.4,
  phone-existence dedup. Needs the token test (§12.4). Depends on: **W2**.
- **W4 — Clickable WhatsApp/Telegram links in cards (§7a).** Plain emoji + links
  per phone, BOTH обзвон and Потенциальные, via the shared libs phone-block
  formatter; re-render path + webapp flags already exist (reuse). **Independent
  of WhatsApp intake** — touches only render; can ship in ANY order (even first
  or in parallel). Depends on: nothing (or the formatter from W1 if lifted there).

Dependency graph: **W1 → W2 → W3**; **W4 independent**. Recommended order:
W1, W2, W3, then W4 (or slot W4 whenever convenient).

## 15. Edge cases (each phase plan MUST cover these)

**Ordering / architecture (the two real bugs found in review):**
- **E1 — column ordering.** W1 Telegram `Channel` uses `receives_ad_leads`
  (existing); the rename to `receives_telegram_ad_leads` + the WhatsApp pool column
  arrive in **W2's migration 014**, and W2 flips the Telegram channel to the new
  column. Never reference the new columns in W1.
- **E2 — single Dishka provider.** Provide the libs `IntakeService`/`AdIntakeRepo`
  ONCE from `libs/providers/ad_intake.py` (W1). `ad_whatsapp` injects, never
  re-provides (else duplicate-provider error). §3.

**Routing / dedup:**
- **E3 — `referral.source_type == "post"`** — ✅ RESOLVED (owner, 2026-06-03):
  treat `post` the SAME as `ad`. Both are a deliberate FB/IG click and a real
  WhatsApp message, so `has_ad=True` for either. The rule is simply "is there a
  `referral` on the message" — a `post` re-engagement raises an existing/archived
  contact exactly like an `ad` re-click. (Plain chat with NO referral is still the
  only no-raise case.)
- **E4 — archived-in-`contacts` vs trashed-in-`contacts_trash`.** Two stores:
  `status='archived'` rows still live in `contacts` (auto-archive after 5
  no-answers) → found by `find_live_contact_by_phone` → §2.6 archived branch (new
  заявка iff `has_ad`). A **trashed** contact (manager / Потенциальные archive →
  moved to `contacts_trash`, DELETED from `contacts`) is NOT found by the live
  lookup. The dedup MUST therefore ALSO look up the phone in TRASH: trash +
  `has_ad` → new заявка; trash + no `has_ad` → **no-op** (don't reopen a declined
  woman on plain chat). The earlier "trashed → treated as new → create" was WRONG
  for the no-ad case (it would resurrect a rejected woman from a plain message) —
  superseded 2026-06-03. The trash lookup lives in the shared libs core (W1),
  gated by `has_ad`, so Telegram (always `has_ad=True`) is unchanged. Archive
  reason needs no carry-over — the обзвон card shows it by phone (W2 §3).
- **E5 — malformed payload** (no `wa_id`, or no `messageId`): reply **200** + log
  (`wa_lead_malformed`), do NOT 500 (not retryable, not our bug). Missing
  `messageId` → skip idempotency for that one (process once).
- **E6 — foreign phone storage form**: store `normalize_phone(wa_id)` (digits, no
  `+`) for the foreign (`has_uz_phone=false`) contact too (same as UZ), so re-dedup
  by phone matches.
- **E7 — multiple rows for one phone** (e.g. old archived + newer): the dedup
  `ORDER BY id DESC LIMIT 1` picks the newest — keep that behaviour.

**Concurrency:**
- **E8 — webhook ↔ poller create race.** No UNIQUE constraint on phone, so a
  webhook and a poll cycle could both create the same new contact in the same
  instant. Guard with a Postgres **advisory lock on the normalized phone**
  (`pg_advisory_xact_lock(hashtext(phone))`) around the find-or-create, OR accept
  the rare dup (poller runs ~2×/day; overlap window is tiny). Plan picks one;
  advisory lock preferred.

**Poller specifics (W3):**
- **E9 — first-run bootstrap window**: no checkpoint → start from `now − N`
  (default e.g. 48h), with a page cap so the first run can't walk the entire
  history (full backfill is out of scope, §13).
- **E10 — `updatedAt` scale/timezone**: the checkpoint stores chakra's own
  `updatedAt` value verbatim and compares in chakra's terms — never mix with
  `business_today`/`now_tashkent`. ✅ Unit CONFIRMED = **ms epoch** (token test,
  13-digit values). The per-message `referral` `timestamp` is also ms.
- **E11 — chat whose latest message is OUTBOUND**: the poller still takes the
  phone and dedups by existence; direction does not gate (an earlier inbound from
  a new phone must still be caught).

**Cards (W4):**
- **E12 — `telegram_username` leading `@`**: strip before `t.me/{username}`
  (reuse `phone_format.py`'s `lstrip("@")`). HTML-escape username + number inside
  `<a href>`.
