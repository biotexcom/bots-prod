# Unitalk API
## Endpoints
### POST `phones/directCall`
Initiates outbound call from SIP line to phone number.
- Params: `sip`, `number`, `meta` (opaque string returned in webhook)
- Success: 200
- Errors: `Sip not found`, `Sip not ready`, `Wrong phone`
### POST `api/history/get`
Returns call history. Used by refresh button (🔄) as webhook fallback.
- Body: `{"dateFrom": "YYYY-MM-DD HH:MM:SS", "dateTo": "YYYY-MM-DD HH:MM:SS", "limit": N}`
- `dateFrom` inclusive, `dateTo` **exclusive** — from Unitalk official docs
- **Timezone: Europe/Kyiv (UTC+2 winter / UTC+3 summer).** Confirmed 2026-03-30: UTC 14:31 → Unitalk `date` 17:31 (UTC+3 EEST). Format `"yyyy-MM-dd HH:mm:ss"` without TZ indicator
- **`exactPhone` does NOT filter** — API accepts the parameter without error but ignores it. Returns ALL calls for the period. Confirmed by testing 2026-03-29. `filter.phone` also does not work. Phone filtering must be done **in code** (check `phone in entry.to`)
- Records returned in **descending** order by `id` (newest first)
- `limit` range: 1–1000
- Response: `{"count": N, "calls": [...], "warning": null}`. Empty: `{"count": 0, "calls": [], "warning": null}` — confirmed by testing
- `meta` field: set in `directCall`, returned in webhook and history. **Not persisted between calls** — only within a single call (confirmed by Unitalk dev, 2026-03-24)
- `id` (unique call identifier): created after call initiation, cannot be passed in directCall
### POST webhook (all events)
Single endpoint `POST /webhook/unitalk`, dispatch by `payload.event` in `call_bot/api/routes/__init__.py`.
- Payload: `CallEndPayload` in `call_bot/models/unitalk.py` (shared model, `extra="allow"`)
- Header: `X-Webhook-Secret` for verification
- `CallData` has `extra="allow"` — unknown fields preserved in `model_dump()`
#### Webhook events
| Event | When | Handler |
|-------|------|---------|
| `CALL_END` | Call finished | `call_end.py` — store result, mark called, render card |
| `CALL_NEW` | Call initiated (Unitalk calls contact) | `call_start.py` — log lifecycle, publish for recorder |
| `CALL_START` | Alias for CALL_NEW (docs say CALL_START, real webhook sends CALL_NEW) | Same as CALL_NEW |
| `CALL_TRANSFER` | Call transferred | Logging only |
| `CALL_ANSWER` | Call answered | `call_answer.py` — set answered flag, render edit button |
## Call states in `api/history/get`
Tested 2026-03-08 with real API calls:

| `state` | `cause` | `secondsFullTime` | `secondsTalk` | Meaning | Final? |
|---|---|---|---|---|---|
| `null` | - | `0` | `0` | Ringing | No |
| `"ANSWER"` | `16` | `0` | `0` | Call in progress (talking) | No |
| `"ANSWER"` | `16` | `>0` | `>0` | Answered, call finished | Yes |
| `"NOANSWER"` | `16` | `>0` | `0` | No answer, call finished | Yes |
| `"BUSY"` | `17` | `>0` | `0` | Line busy (from webhook) | Yes |
| `"FAIL"` | `41` | `>0` | `0` | Temporary network failure | Yes |
| `"FAIL"` | `1` | `>0` | `0` | Number doesn't exist | Yes |
| `"NOMONEY"` | `16` | `>0` | `0` | No money on account | Yes |
| `"BUSYOUT"` | `16` | `>0` | `0` | All external lines busy (confirmed by docs) | Yes |
**Final status rule:** `state is not None AND seconds_full_time > 0`
Unknown states treated as final if `seconds_full_time > 0` — parsed as `CallResult.UNKNOWN`, shows warning icon.
## HistoryCallEntry fields (relevant)
- `id: int` — unique call ID
- `dbid: int` — sequential ID within account
- `from: str` — SIP line (e.g. "10884")
- `to: list[str]` — phone numbers (array, not string)
- `state: str | None` — call state (null during ringing/in-progress)
- `secondsFullTime: int` — total duration including ringing
- `secondsTalk: int` — talk duration only
- `date: str` — "YYYY-MM-DD HH:MM:SS" format, timezone Europe/Kyiv (confirmed 2026-03-30)
- `meta: str | None` — opaque string from `directCall` (null for manual/incoming calls)
- `link: str | None` — recording URL (only for ANSWER)
- `direction: str` — "OUT" for outbound
- `cause: int` — SIP cause code (Q.850 standard)
## All `state` values (from Unitalk docs, 2026-03-30)
Relevant to directCall (our use case):
| state | Docs description | Seen in production? |
|-------|-----------------|---------------------|
| ANSWER | Call answered | Yes (29%) |
| NOANSWER | Call not answered | Yes (65%) |
| BUSY | Line busy or call rejected | Yes (2.5%) |
| FAIL | Connection failure | Yes (2.2%) |
| NOMONEY | Insufficient funds | Yes (0.3%) |
| BUSYOUT | All external lines busy | Yes (0.3%) |
| CHANUNAVAIL | Called number unavailable | No |
| WRONGDIR | Wrong call direction | No |
| BLOCKED | Blocked by project settings | No |
| UNREACHABLE | Subscriber unreachable / out of coverage | No |
| NOT_EXIST | Called number does not exist | No |
| DIALING | Call in progress (not final) | No |
States not seen in production fall through to `CallResult.UNKNOWN` → `logger.error("unknown_call_combo")`. We'll know when they appear.
## Cause code reliability (confirmed by Unitalk devs, 2026-04-03)
- **Unitalk passes original Q.850 cause codes from the carrier — no normalization, no aggregation**
- **CRITICAL: cause=16 is unreliable for classification.** When trainee hears "абонент недоступен" voice prompt and hangs up herself, cause=16 (Normal Clearing) — same as "nobody answered". The carrier doesn't distinguish these cases in the cause code
- **Q.850 codes are NOT uniform across carriers.** Uzbek carriers may use the same cause for different situations, or different causes for the same situation. Unitalk recommends relying on `state` field, not `cause`
- **No way to programmatically distinguish "dead number" from "didn't answer"** for NOANSWER/cause=16 (65% of all calls). Only the trainee can tell by listening to the carrier voice prompt — this is why disposition buttons exist
- **FAIL/1 and FAIL/41** — not 100% reliable either. Carrier may misroute or misclassify
- **No hidden API fields** for better classification — all available data is in the JSON we already receive
## Open questions (asked Unitalk devs)
- `directCall` succeeded (200 OK), Unitalk started calling, but call broke on their side. Will there be a record in `api/history/get` with FAIL/CANCEL status? Or can the call disappear from history entirely?
- ~~What timezone does `dateFrom`/`dateTo` use?~~ **Resolved:** Europe/Kyiv (confirmed 2026-03-30 by comparing UTC clock vs `date` field)
