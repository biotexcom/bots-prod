# Design — W3: Reconciliation poller (chakrahq API safety net)

> Phase 3 of 4. Umbrella: `docs/plans/2026-05-31-ad-whatsapp-intake-design.md`
> (§6b is the authority). Depends on: **W2**. Blocks: nothing.

## 1. Goal

So a bot/host outage never loses leads and no manual CSV is needed: a background
job periodically pulls recent chats from the chakrahq **External REST API** and
ingests any NEW lead the webhook missed — via the **same** libs intake core,
deduped so it never doubles a webhook-created contact.

## 2. Scope

**In (`ad_whatsapp/`):**
- `services/chakra_api_client.py` — httpx client for `POST /v1/ext/chat`
  (ordered `updatedAt` desc, paginate ≤100) and (if needed) `List chat messages`;
  Bearer token from Settings; `@stamina.retry(on=(httpx.HTTPStatusError,
  httpx.ConnectError))` — mirror `UnitalkService` (umbrella §8).
- `repositories/redis_checkpoint.py` — last-processed `updatedAt` cursor (Redis,
  survives restart).
- `services/reconciliation.py` — the poller (umbrella §6b):
  1. read checkpoint (first run = now − bootstrap window);
  2. page chats until `updatedAt < checkpoint`;
  3. for each chat updated since the checkpoint: phone (`primaryContactHandle`) +
     name (`primaryContact`) → route via libs core; **dedup by phone-existence**
     (only creates phones not already in DB); **default `has_ad=False`**.
     Direction does not gate (E11).
  4. advance checkpoint.
- Supervised lifespan background task (strong-ref set + `add_done_callback`),
  startup run + interval **~couple times/day (every 6–8h, configurable)**; clean
  shutdown. Reuse ONE `httpx.AsyncClient` (APP scope). (umbrella §6b, §11 Async.)
- Settings: `CALL__CHAKRA_API_KEY`, base URL (`api.chakrahq.com/v1/ext`),
  poll-interval.

**Out:** full historical backfill (umbrella §13); raising existing contacts when
the API lacks `referral` (see §3).

## 3. `has_ad` policy — depends on the token test (umbrella §12.4)

- **API does NOT expose `referral`** (default) → poller calls `submit(has_ad=
  False)` ⇒ new phone → обзвон; existing/archived → no-op. So the poller catches
  only brand-new missed leads; it does NOT raise an existing contact. **This is
  the single accepted webhook-vs-poller difference** (owner-confirmed).
- **API DOES expose `referral`** → poller reads it per chat → passes real
  `has_ad` ⇒ also raises existing/archived on ad re-clicks; poller = webhook,
  gap closed. Verify with a real Bearer token BEFORE sizing this branch.

## 4. Reuse

- Same `IntakeService.submit` + `Channel(WHATSAPP)` from W1/W2 (no new routing).
- httpx client + retry shape from `UnitalkService`/`unitalk.py`.
- Redis repo pattern from `redis_call_state.py`.
- Dedup-by-phone via the libs `find_live_contact_by_phone` (no new dedup).

## 5. Errors / safety

- chakra API failures retried (`@stamina.retry`); a failed poll cycle logs and
  retries next interval — never crashes the bot.
- Poller submit racing a webhook submit for the same phone is safe (DB
  transaction + `events_isolation` + phone-existence dedup).
- Events: `wa_reconcile_started`/`wa_reconcile_completed` (with counts).

## 6. Tests

- Mock chakra API client (httpx via TestProvider): checkpoint advance, pagination
  stop at checkpoint, phone-existence dedup vs a webhook-created contact,
  UZ→обзвон vs foreign→parked, `has_ad=False` ⇒ existing→no-op (and, if the
  token test enables it, the `has_ad=True` raise path).
- Background task lifecycle (starts on lifespan, cancels on shutdown).

## 6a. Edge cases (umbrella §15)

Must cover: **E8** (webhook↔poller create race → advisory lock on normalized
phone around find-or-create, OR accept rare dup), **E9** (first-run bootstrap
window `now − 48h` + page cap so it can't walk all history), **E10** (checkpoint
stores chakra's `updatedAt` verbatim, compared in chakra's terms — never mix with
`now_tashkent`/`business_today`; confirm the field's unit), **E11** (chat with
OUTBOUND latest message still processed — dedup by phone-existence, direction does
not gate). Confirm `updatedAt` unit on the §12.4 token test.

## 7. Spec sync (final task)

Add a short "auto-recovery after downtime" subsection to
`docs/ad_whatsapp/whatsapp-intake.md` (non-technical: missed leads are picked up
automatically a couple times a day; an existing contact may not be re-raised by
the recovery, only by a live message). Touch `docs/<project>/` only.

## 8. Open items

- §12.4 token test result (referral in API?) — gates §3 branch. Run first.
- Exact `List chats` response fields + rate limits — pull real responses into the
  plan with a token.
- Poll interval default (start 6–8h; tune).
