# Design — W3: Reconciliation poller (chakrahq API safety net)

> Phase 3 of 4. Umbrella: `docs/plans/2026-05-31-ad-whatsapp-intake-design.md`
> (§6b is the authority). Depends on: **W2**. Blocks: nothing.

> ✅ **AD4 note (2026-06-10):** the poller routes through the same shared intake
> core, so it inherits the AD4 pool-only assignment rule (ads only to flagged
> managers, cap ignored, park-and-wait when the pool is empty) with ZERO changes
> in this doc. See `docs/plans/2026-06-10-ad-leads-pool-only-design.md`.

> ✅ **TOKEN TEST DONE (2026-06-03).** The chakra External API was live-tested with
> a real Bearer token. Result resolves the old §12.4 open item and REWROTE §3
> below. Key facts (see memory `project_chakra_api_token_test`):
> - `referral` IS exposed — at `latestMessage.body.referral` and per-message
>   `body.referral`, `source_type=="ad"` (same shape as the webhook). It is NOT in
>   `campaign`/`source` (always null).
> - Message-history endpoint EXISTS: `POST /v1/ext/chat/{id}/message` (GET 404s).
> - Chat list pagination is via `page` (NOT offset/cursor); root key `_data`.
> - `updatedAt` / message `timestamp` = Unix epoch in **milliseconds**.
> - Phone (`primaryContactHandle.value`) comes WITH `+`.
> - Full-base scan (8514 chats): ad re-clicks are REAL and common — 722 chats have
>   2+ ad-referral messages (333 with a gap > 24 h), each re-click a separate
>   message with its own timestamp. So the poller CAN raise existing/archived
>   contacts on a re-click — **the §6b accepted webhook↔poller gap is CLOSED.**

## 1. Goal

So a bot/host outage never loses leads and no manual CSV is needed: a background
job periodically pulls recent chats from the chakrahq **External REST API**,
reads each changed chat's message history, and ingests via the **same** libs
intake core — creating brand-new missed leads AND raising an existing/archived
contact when she re-clicked the ad since the last run, deduped so it never doubles
a webhook-created contact.

## 2. Scope

**In (`ad_whatsapp/`):**
- `services/chakra_api_client.py` — httpx client for two confirmed endpoints:
  `POST /v1/ext/chat` (list; paginate via `page`, `orderBy updatedAt` desc) and
  `POST /v1/ext/chat/{id}/message` (full message history of one chat; POST only,
  GET 404s). Bearer token from Settings; `@stamina.retry(on=(httpx.HTTPStatusError,
  httpx.ConnectError))` — mirror `UnitalkService` (umbrella §8).
- `repositories/redis_checkpoint.py` — last-processed `updatedAt` cursor in Redis
  (ms epoch). **ONE key, OVERWRITTEN each run** (a single scalar — never a list /
  growing set, so Redis does not accumulate). **Survives bot restart**, so nothing
  is lost on a reboot; if the key is somehow absent (fresh Redis), the first run
  falls back to the bootstrap window (E9) — never a crash, never a full-history
  walk. **Checkpoint-to-checkpoint** window — never a fixed "today" slice (covers
  any downtime length; no gaps/overlaps on uneven intervals).
- `services/reconciliation.py` — the poller (umbrella §6b):
  1. read checkpoint (first run = now − bootstrap window);
  2. list chats, page until `updatedAt < checkpoint`;
  3. for each chat changed since the checkpoint: fetch its message history; take
     phone (`primaryContactHandle.value`, with `+`) + name (`primaryContact`);
     compute **`has_ad` = a message with a `referral` (source_type `ad` OR `post`
     — both count, E3) AND `timestamp > checkpoint`** (i.e. a NEW click since the
     last run — an old click from her original entry does NOT count, else she'd be
     raised every run); route via the libs core with that `has_ad`. Direction does
     not gate (E11).
  4. advance checkpoint to the newest `updatedAt` processed.
- Supervised lifespan background task (strong-ref set + `add_done_callback`),
  startup run + interval **~couple times/day (every 6–8h, configurable)**; clean
  shutdown. Reuse ONE `httpx.AsyncClient` (APP scope). (umbrella §6b, §11 Async.)
- Settings: `CALL__CHAKRA_API_KEY`, base URL (`api.chakrahq.com/v1/ext`),
  poll-interval.

**Out:** full historical backfill (umbrella §13).

## 3. `has_ad` policy — RESOLVED (token test done, §12.4)

The API exposes `referral` in message history, so the poller passes a **real
`has_ad`** and is behaviourally **identical to the webhook** (same libs core, same
§2.6 decision table) — only the detection differs (webhook: the live message;
poller: history + `timestamp > checkpoint`).

- New phone → create (обзвон), ad or organic.
- Existing in обзвон + new ad click → raise; + no new ad click → no-op.
- In-work (hot/warm/in_program) → set source only.
- Archived/trashed + new ad click → new заявка; + no new ad click → no-op (needs
  the trash-by-phone lookup, same as W2 — see W2 §3/E4).

The old "API may not expose referral ⇒ poller is new-only ⇒ accepted gap" branch
is DELETED — it was disproved by the token test.

## 4. Reuse

- Same `IntakeService.submit` + `Channel(WHATSAPP)` from W1/W2 (no new routing).
- httpx client + retry shape from `UnitalkService`/`unitalk.py`.
- Redis repo pattern from `redis_call_state.py`.
- Dedup-by-phone via the libs core (live `find_live_contact_by_phone` + the
  trash-by-phone lookup added in W2 — both reused, no new dedup).
- Archive reason on a raised contact is shown by the обзвон card automatically
  (by phone), reused — nothing to copy or build (see W2 §3).

## 5. Errors / safety / reliability

The poller is **our own supervised code** (a lifespan `asyncio` task), NOT a
third-party "poller library" — `httpx` (requests) and `stamina` (retry) are just
building blocks; the loop/checkpoint/raise logic is ours and fully controlled.
Reliability (the owner's "100%" goal) comes from:
- **Dual independent paths** — webhook (real-time) + poller (safety net). If one
  misses, the other catches up. This redundancy is the core guarantee.
- **Redis checkpoint survives restart** — after a reboot the poller resumes from
  the exact last-processed point; nothing is lost.
- **Retries + non-advancing checkpoint** — chakra API failures retried
  (`@stamina.retry`); a failed cycle logs and retries next interval, and the
  checkpoint is NOT advanced past unprocessed chats → no silent gaps.
- **Idempotent re-runs** — safe to run again (checkpoint + live/trash phone dedup
  + advisory lock E8) → never a duplicate contact.
- A poller submit racing a webhook submit for the same phone is safe (DB
  transaction + `events_isolation` + phone dedup + advisory lock).
- Events: `wa_reconcile_started`/`wa_reconcile_completed` (with counts).

## 6. Tests

- Mock chakra API client (httpx via TestProvider): checkpoint advance, pagination
  stop at checkpoint, phone-existence dedup vs a webhook-created contact, UZ→обзвон
  vs foreign→`has_uz_phone=false` (not called), **new ad click since checkpoint ⇒
  raise existing/archived**, old-click-only ⇒ no-op, no-referral chat ⇒ no-op,
  brand-new phone ⇒ create.
- Background task lifecycle (starts on lifespan, cancels on shutdown).

## 6a. Edge cases (umbrella §15)

Must cover: **E8** (webhook↔poller create race → advisory lock on normalized
phone around find-or-create, OR accept rare dup), **E9** (first-run bootstrap
window `now − 48h` + page cap so it can't walk all history), **E10** (checkpoint
stores chakra's `updatedAt` verbatim — **confirmed unit = ms epoch** — compared in
chakra's terms; never mix with `now_tashkent`/`business_today`), **E11** (chat with
OUTBOUND latest message still processed — direction does not gate; we read history
anyway). Plus the trash-by-phone lookup (W2/E4) so a trashed girl with no new ad
click is a no-op, not a wrongful new заявка.

## 7. Spec sync (final task)

Add a short "auto-recovery after downtime" subsection to
`docs/ad_whatsapp/whatsapp-intake.md` (non-technical: missed leads are picked up
automatically a couple times a day; if she clicked the ad again, she rises just
like a live message — recovery is equivalent to the live path). Touch
`docs/<project>/` only.

## 8. Open items

- Poll interval default (start 6–8h; tune).
- chakra API rate limits under the per-chat history fetch (N+1 over the changed-
  chat window) — the full-base scan hit ~10% transient fetch errors at 12-way
  concurrency, so cap concurrency + retry; size in the plan.
