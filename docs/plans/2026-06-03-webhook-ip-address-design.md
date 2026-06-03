# Webhook IP-pin — remove DuckDNS-resolution dependency from setWebhook — design (2026-06-03)

Self-contained design for ONE phase. **Scope:** Telegram's `setWebhook` resolves
the webhook host (`bots-prod.duckdns.org`) via DNS on Telegram's side. DuckDNS's
authoritative nameservers flap (intermittent timeouts), so Telegram periodically
fails to resolve the host and the webhook never registers — the bot silently stops
receiving updates. This phase lets us pass a **fixed `ip_address`** to `setWebhook`
from settings, so Telegram talks straight to the EC2 IP and skips DuckDNS resolution
entirely. TLS is still validated by hostname via SNI (Caddy serves the cert), so the
URL stays the same — only resolution is bypassed.

**INTERNAL infra fix.** No manager-facing or trainee-facing behaviour change (the
bot just reliably receives updates). **No `docs/<project>` manager/system spec pair
is created** — there is no on-screen surface. Precedent: the QA-assistant infra
phase (`docs/plans/2026-06-03-qa-assistant-stream-timeout-design.md`) likewise ships
with only design + plan and no `docs/<project>` spec.

---

## Problem (evidence)

Prod incident **2026-06-03 ~17:51 UTC**, right after the 55-commit deploy recreated
the `api` container.

| Time (UTC) | Event |
|---|---|
| 17:51:21 | `telegram_webhook_deferred` — inline `set_webhook` failed at startup |
| 17:51:21–17:56:37 | `telegram_webhook_retry` attempts 1-7, capped backoff 5s→300s |
| 17:52:36 | `telegram_webhook_still_failing attempt=5` → **ERROR in error topic** |
| (checked live) | `getWebhookInfo.url == ""` — webhook NOT set, **bot received zero updates** |

`getWebhookInfo` from inside the container worked, so outbound to `api.telegram.org`
was fine. Manual `setWebhook` returned:

```
{"ok":false,"error_code":400,
 "description":"Bad Request: bad webhook: Failed to resolve host: Temporary failure in name resolution"}
```

10/10 consecutive manual retries failed the same way. `dig @nsN.duckdns.org
bots-prod.duckdns.org` timed out on most of the 9 DuckDNS nameservers (ns3/ns4/ns7/ns8
= 0/5 success; others 1-2/5). When a NS *did* answer it returned the correct
`3.66.137.254`. So the A-record is correct — the failure is purely DuckDNS NS
reachability, and Telegram's resolver hit dead NS and cached the negative result.

**This is the 2nd DuckDNS incident in 2 days.** The 1st (2026-06-02,
`project_deploy_dns_crashloop_incident` / commit b761748a) made `set_webhook`
non-fatal so it no longer crash-loops — that worked (api stayed `healthy`). But
non-fatal only means "the bot stays up"; it still **does not receive updates** until
DuckDNS happens to answer Telegram. We need resolution off the critical path.

**Immediate remediation already applied (manual, by hand, NOT in code):** set the
webhook with explicit `ip_address=3.66.137.254` → `{"ok":true,"Webhook was set"}`,
`getWebhookInfo` then showed `ip_address:3.66.137.254`, `pending=0`. The bot is
receiving updates again. This phase makes that bypass permanent and automatic.

## Root cause

`setWebhook` (Telegram side) does a DNS lookup of the URL host. DuckDNS authoritative
NS are unreliable → `Failed to resolve host`. Both code paths in `main.py` call
`bot.set_webhook(url, secret_token=secret)` **without** `ip_address`, so every
startup, restart, deploy, and the background retry loop are all hostage to DuckDNS
resolution at that instant.

## Decision (LOCKED by the user)

**Variant 1 — pass `ip_address` from settings.** Cheap, ~1 phase, no DNS migration.
`aiogram.Bot.set_webhook` already accepts `ip_address: str | None` natively — no
workaround, just thread one new optional setting through the two webhook functions.

Rejected (for now): Variant 2 — migrate DNS to Cloudflare/Route53. Strictly more
robust (stable NS) but bigger: domain migration + Caddy/ACME re-issue. Left as a
possible future phase. The two are **not mutually exclusive** — Variant 1 stops the
bleeding today and stays useful even after a future DNS migration.

**Trade-off accepted:** if the EC2 public IP changes, `TELEGRAM_WEBHOOK_IP` must be
updated and the bot redeployed, otherwise the webhook points at a dead IP. Mitigated
by: (a) the IP is the long-lived EC2 address DuckDNS already points at; (b) an empty
setting falls straight back to today's DNS-based behaviour, so the pin is opt-in and
removable without a code change. Document the operational note in the spec/runbook.

## Approach

Add one optional top-level setting `telegram_webhook_ip` (env `TELEGRAM_WEBHOOK_IP`,
default `""`) — symmetric with the existing `domain` / `telegram_webhook_secret`.
Thread it into both webhook functions and pass `ip_address=ip or None` to
`set_webhook`. Empty → `None` → unchanged DNS behaviour.

**Dev/ngrok path is excluded.** In dev the webhook host is the ngrok domain
(`use_ngrok` branch, `main.py:281-282`); its IP is dynamic and irrelevant. The caller
passes the IP **only on the prod (non-ngrok) path**:
`webhook_ip = None if use_ngrok else (settings.telegram_webhook_ip or None)`.

## File map

| File | Change |
|---|---|
| `libs/config.py` | Add `telegram_webhook_ip: str = ""` to `Settings` (top-level, next to `domain` / `telegram_webhook_secret`). NOT added to the prod-required validator — it is optional (empty = DNS fallback). |
| `main.py` `_setup_webhook` | New param `ip: str \| None = None`; pass `ip_address=ip` to the inline `bot.set_webhook(...)`; forward `ip` into `_set_webhook_forever(...)`. |
| `main.py` `_set_webhook_forever` | New param `ip: str \| None`; pass `ip_address=ip` to `bot.set_webhook(...)` in the retry loop. Backoff / logging / cancellation logic unchanged. |
| `main.py` lifespan (~line 280-283) | Compute `webhook_ip = None if use_ngrok else (settings.telegram_webhook_ip or None)`; pass it as the new arg to `_setup_webhook(...)`. |
| `tests/test_main_webhook.py` | Extend (see Tests). |
| `.env` (prod, NOT in git) | Operator adds `TELEGRAM_WEBHOOK_IP=3.66.137.254`. Document in handoff; not a code change. |

No DB migration. No new dependency. No DI change. No manager/trainee surface. No
`docs/<project>` spec. ~3 source files + 1 test file.

## Behaviour matrix (every outcome)

| Env | `telegram_webhook_ip` | `set_webhook` call | Result |
|---|---|---|---|
| prod | set (e.g. `3.66.137.254`) | `ip_address="3.66.137.254"` | Telegram skips DNS → registers even while DuckDNS NS flap |
| prod | empty | `ip_address=None` | exactly today's behaviour (DNS-based, DuckDNS-dependent) — safe fallback |
| dev (ngrok) | set or empty | `ip_address=None` (forced) | ngrok domain unaffected; IP pin never applied in dev |
| any | — | inline attempt fails | unchanged: `telegram_webhook_deferred` → `_set_webhook_forever` retries, now also carrying the IP |

## Edge cases / pre-mortem

1. **Stale IP after EC2 IP change** — webhook would point at a dead IP and silently
   stop. Mitigation: empty-setting fallback + operational note; consider an Elastic IP
   so the address is pinned at the infra level too. (Out of code scope; document it.)
2. **`ip_address` without TLS still validates host** — confirmed by the manual fix:
   Telegram used `3.66.137.254` for connection but the cert for
   `bots-prod.duckdns.org` (via SNI through Caddy) still validated; `getWebhookInfo`
   reported both `url` and `ip_address`. No cert change needed.
3. **`allowed_updates` preservation** — current code omits `allowed_updates`; Telegram
   keeps the previous setting when it is omitted. Out of scope — do NOT start passing
   it in this phase (avoid scope creep / accidental reset).
4. **Background retry loop overwrites the manual hand-fix** — once this ships, the
   loop itself carries the IP, so there is no "overwrite to a worse state" window. The
   one-off manual `ip_address` set we did by hand is superseded by the deployed code.
5. **Dev must not break** — covered by forcing `None` on the ngrok path; add/keep a
   test that the ngrok branch passes no IP.
6. **IPv6 / multiple A-records** — single IPv4 string only (Telegram accepts one
   `ip_address`). DuckDNS A-record is a single IPv4. Fine.

## Specs to sync

None of the `docs/<project>/` manager/system pairs. The only living references to
touch are operational, in the FINAL task:
- `docs/plans/2026-06-03-webhook-ip-address-design.md` (this file).
- The phase plan `docs/plans/2026-06-03-webhook-ip-address.md` (written in the Plan step).
- Memory `project_deploy_dns_crashloop_incident` already records the recurrence +
  the `ip_address` remediation; update its "Open/permanent fix" line when shipped.

## Tests (drafted, finalized in Plan/Execute)

Extend `tests/test_main_webhook.py`:
- `set_webhook` is awaited with `ip_address="1.2.3.4"` when `_setup_webhook(..., ip="1.2.3.4")`.
- `set_webhook` is awaited with `ip_address=None` when `_setup_webhook(...)` called with no IP.
- `_set_webhook_forever(..., ip="1.2.3.4")` passes `ip_address="1.2.3.4"` on each retry.
- Lifespan/caller: ngrok (dev) path passes `ip=None` even when the setting is set
  (assert via the computed `webhook_ip` expression — unit-test the branch).
- Keep all existing resilience tests green (non-fatal defer, retry-then-succeed,
  cancellable). Backoff/logging/cancellation behaviour is unchanged.

## Out of scope

- DNS migration to Cloudflare/Route53 (possible future phase).
- Elastic IP provisioning (infra/ops, not code).
- `allowed_updates` handling.
- Any change to the inbound webhook route (`libs/api/routes/telegram.py`) — unaffected.

## Open questions

- None blocking. The prod IP to put in `.env` is `3.66.137.254` (current EC2 address);
  operator confirms/updates if the instance IP differs at deploy time.
