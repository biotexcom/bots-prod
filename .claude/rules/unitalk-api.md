# Unitalk API
## Endpoints
### POST `phones/directCall`
Initiates outbound call from SIP line to phone number.
- Params: `sip`, `number`, `meta` (opaque string returned in webhook)
- Success: 200
- Errors: `Sip not found`, `Sip not ready`, `Wrong phone`
### POST `api/history/get`
Returns call history. Used by poller as webhook fallback.
- Body: `{"dateFrom": "YYYY-MM-DD HH:MM:SS", "dateTo": "YYYY-MM-DD HH:MM:SS", "limit": N, "exactPhone": [phone]}`
- `exactPhone` accepts both string and array, use array `[phone]` for consistency
- Response: `{"count": N, "calls": [HistoryCallEntry, ...]}`
### POST webhook `CALL_END`
Unitalk sends webhook when call ends. Primary delivery method, polling is fallback.
- Payload: `CallEndPayload` in `webhook/models.py`
- Header: `X-Webhook-Secret` for verification
## Call states in `api/history/get`
Tested 2026-03-08 with real API calls:

| `state` | `cause` | `secondsFullTime` | `secondsTalk` | Meaning | Final? |
|---|---|---|---|---|---|
| `null` | - | `0` | `0` | Ringing (gudki) | No |
| `"ANSWER"` | `16` | `0` | `0` | Call in progress (talking) | No |
| `"ANSWER"` | `16` | `>0` | `>0` | Answered, call finished | Yes |
| `"NOANSWER"` | `16` | `>0` | `0` | No answer, call finished | Yes |
| `"BUSY"` | `17` | `>0` | `0` | Line busy (from webhook) | Yes |
| `"FAIL"` | `41` | `>0` | `0` | Temporary network failure | Yes |
| `"FAIL"` | `1` | `>0` | `0` | Number doesn't exist | Yes |
| `"NOMONEY"` | `16` | `>0` | `0` | No money on account | Yes |
| `"BUSYOUT"` | `16` | `>0` | `0` | Unknown (ask Unitalk) | Yes |
**Final status rule:** `state is not None AND seconds_full_time > 0`
Unknown states treated as final if `seconds_full_time > 0` — parsed as `CallResult.UNKNOWN`, shows "⚠️ Неизвестная ошибка".
## HistoryCallEntry fields (relevant)
- `id: int` — unique call ID
- `dbid: int` — sequential ID within account
- `from: str` — SIP line (e.g. "10884")
- `to: list[str]` — phone numbers (array, not string)
- `state: str | None` — call state (null during ringing/in-progress)
- `secondsFullTime: int` — total duration including ringing
- `secondsTalk: int` — talk duration only
- `date: str` — "YYYY-MM-DD HH:MM:SS" format
- `meta: str | None` — opaque string from `directCall` (null for manual calls)
- `link: str | None` — recording URL (only for ANSWER)
- `direction: str` — "OUT" for outbound
- `cause: int` — SIP cause code
## Open question (asked Unitalk devs)
`direct_call` succeeded, Unitalk started calling, but call broke on their side. Will there be a record in `api/history/get` with FAIL/CANCEL status? Or can the call disappear from history entirely?
