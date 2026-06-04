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

---

# SEPARATE BUGFIX — UZ phone validation too strict (`is_valid` → `is_possible`) (2026-06-04)

Unrelated to the webhook IP work above — bundled here only as a second small fix.
**INTERNAL bugfix.** No new manager/trainee surface; one popup is REMOVED.

## Problem (evidence)

Prod, contact **7805**, single phone `+998966941920` (operator code `96`). Trainee
opens the обзвон card, taps 📞 → popup **«Звонить можно только на узбекский номер /
Faqat o'zbek raqamiga qo'ng'iroq qilish mumkin»**, call blocked. The number IS a real
`+998` number, correct length (9 digits) → the block is wrong.

## Root cause

`libs/common/phone.py::parse_uz_phone` rejects via `phonenumbers.is_valid_number()`,
which checks length **and** the operator prefix against libphonenumber 9.0.25 metadata.
Code `96` is not in that metadata (known UZ codes: 20/33/50/55/77/88/90/91/93/94/95/97/98/99),
so a right-length `+998 96…` number returns `None` → "not Uzbek".

`parse_uz_phone` is the single judge called in **3** places, so the strict check breaks
all three:
1. **Call guard** — `card.py::handle_on_call` (`:78`) → popup, call blocked (the screenshot).
2. **`has_uz_phone`** — `contact_form_service.py:248` → a `96` number computes `false` →
   contact never enters обзвон (or falls out when its phone is re-saved via the form).
3. **⭐-on-Uzbek placement** — same service → ⭐ wouldn't land on a `96` number.

Why 7805 is in the list despite the strict judge: it was bulk-**imported** 2026-04-07,
then migration 013's **loose backfill** (`^\+?998[0-9]{9}$` — `998` + 9 digits, no
prefix check) set `has_uz_phone=true`. Import/backfill judge loosely; form/guard judge
strictly — that mismatch is the bug.

## Decision (LOCKED by the user)

1. **Fix the root:** in `parse_uz_phone`, swap `is_valid_number` → `is_possible_number`
   (keep the `country_code == 998` check). Result: "dialable UZ" = `998` + plausible
   length (9 digits) — exactly the loose-backfill definition. New/unknown UZ codes
   (`96` and future) pass everywhere; foreign numbers (code ≠ 998) and wrong-length
   garbage still rejected. Telephony stays the final arbiter (`Wrong phone` →
   `WrongPhoneError`, already handled).
2. **Remove the call guard popup** in `card.py::handle_on_call` entirely. It is
   redundant: обзвон membership already requires `has_uz_phone=true`, and ⭐ is forced
   onto a UZ number, so the dialed primary is always UZ. The only case it ever fired is
   a stale card after a phone edit (re-render is best-effort) — user accepts that edge;
   telephony handles it.

## File map

| File | Change |
|---|---|
| `libs/common/phone.py` | `parse_uz_phone`: `is_valid_number` → `is_possible_number`. Update docstring (the strict-prefix rationale no longer applies). |
| `call_bot/features/trainee/handlers/card.py` | Remove the `if parse_uz_phone(primary) is None: … dial_not_uz() … return` block (`~:77-84`). Call proceeds straight to `contact_caller.call`. |
| `call_bot/features/trainee/templates/contact_card.py` | Remove now-orphan `dial_not_uz()` (`:66-71`) + its UZ-branch test reference. Verify no other caller. |
| tests | Update `parse_uz_phone` tests: `+998966941920` now valid; foreign + short-garbage still rejected. Update card handler test: no popup, call always attempted. Remove `dial_not_uz` template test. |

No DB migration. No DI change. No `docs/<project>` spec (the manager spec only loses a
popup; refresh the relevant call spec line if it mentions the «только узбекский» popup).

## Behaviour matrix

| Number | Before | After |
|---|---|---|
| `+998966941920` (code 96) | ❌ popup, blocked + not dialable in form | ✅ dials; accepted by form; in обзвон |
| `+998901234567` (normal) | ✅ | ✅ |
| `+99890123` (short garbage) | ❌ | ❌ (wrong length) |
| `+79991234567` (foreign) | ❌ | ❌ (code ≠ 998) |

## Edge cases / pre-mortem

1. **Stale card → foreign dial** — with the guard gone, a card whose ⭐ was edited to a
   foreign number after assignment could dial it once. Accepted: contact entry already
   gates on `has_uz_phone`, ⭐ forced onto UZ, re-render normally refreshes the button;
   telephony + the «мёртвый/неправильный номер» trash buttons (`enums.TrashReason`)
   resolve it. Low-frequency, recoverable.
2. **`is_possible` still length-checks** — `998` + wrong length is still rejected, so
   the form/телефония never see length-garbage.
3. **No retroactive backfill needed** — migration 013's loose backfill already matches
   the new `is_possible` semantics; no data migration in this fix. The single prod `96`
   record is already `has_uz_phone=true`.
4. **Orphan strings** — ensure `dial_not_uz` removal doesn't leave a dangling
   import/test; grep before delete.

## Out of scope

- Migration 014 (phone de-dup) deploy — separate, already merged on master.
- Tightening which UZ codes are "real" (we deliberately defer to telephony).
- Any change to import or migration-013 backfill (already loose, already correct).

---

# SEPARATE BUGFIX — remove the broken streak-5 auto-archive (girl stays in обзвон) (2026-06-05)

Unrelated to the webhook IP work and to the UZ-phone fix above — a third small,
self-contained fix bundled here. **INTERNAL bugfix.** No new manager/trainee
surface; one piece of dead behaviour is REMOVED.

## Problem (evidence)

The system was supposed to do: "5 неответов подряд → девушка уходит в архив на
2 месяца". In reality this **never worked** — and the side effect is that girls
who never answer are re-called forever. Prod evidence (2026-06-05):

- `noanswer_streak` maxes out at **1** for the whole base (1172 contacts at
  streak 1, **zero** at 2/3/4/5) — the counter never climbs to the threshold.
- `status='archived'` count = **0** — nobody is actually parked.
- The no-answer family (`phone_off` 546 + `no_answer` 287 + `busy` 226 +
  `unavailable` 113 = **1172**) recycles back into calling every 3 days endlessly.

## Root cause (two faults — the feature is 100% dead)

1. **Counter resets on every recycle.** `assign_batch` (mig 013) sets
   `noanswer_streak = 0` whenever it re-offers a contact. So a no-answer contact
   is re-assigned every 3 days with the streak wiped — it can never accumulate to
   5. (That is why prod shows every recycling contact stuck at exactly 1.)
2. **The "archive" status is ignored by the recall predicate even if reached.**
   `assign_batch` selects by `disposition` (`no_answer`/`busy`/… `AND
   disposition_at < now()-3d`), not by `status`; `status='archived'` is nowhere
   excluded. The streak-archive path (`apply_disposition`) sets `status='archived'`
   but writes **no `contact_archived` event**, so the predicate's
   `NOT EXISTS(contact_archived)` guard does not protect it either → a parked
   girl returns in 3 days.

Net: the "5 → archive" branch is unreachable, and even when it briefly fires the
contact bounces straight back. The intended "stop calling her" never happens.

## Decision (LOCKED by the user 2026-06-05)

**Do NOT pause/archive on misses at all. Remove the auto-archive entirely.** A
girl who does not answer simply STAYS in the обзвон rotation and keeps recycling
by disposition as today. No new status, no timer, no pause, no change to the
streak/recycle behaviour. Simplest possible fix — "не морочить голову".

(Rejected: a real pause status that the recall predicate excludes + a non-reset
counter. Correct but more code; the user explicitly does not want a pause.)

## File map

| File | Change |
|---|---|
| `db/migrations/call_bot/015_remove_streak_archive.sql` (NEW) | `CREATE OR REPLACE FUNCTION call_bot.apply_disposition(...)` — copy of the 001 body with the status `CASE` reduced to `status = p_status` (drop the `WHEN p_increment_streak AND noanswer_streak + 1 >= 5 THEN 'archived'` arm). Everything else (streak increment, disposition fields, `NOT FOUND` guard) UNCHANGED. `apply_disposition` is defined ONLY in 001 (never redefined later), so a single `CREATE OR REPLACE` is the whole change. |
| Python | **None.** Callers still pass `increment_streak`; `noanswer_streak` simply becomes harmless metadata (never triggers archive). Dropping the column / the `p_increment_streak` param is a separate cleanup — OUT of scope to keep blast radius minimal. |
| tests | `tests/call_bot/repositories/` — assert `apply_disposition` keeps `status = p_status` even when `noanswer_streak` would cross 5 (proves the auto-archive is gone). Update/remove any existing test that asserted the old "≥5 → archived" behaviour. |

No DI change. No spec change for the потенциальные pipeline. (Refresh the обзвон
call/disposition spec line if it mentions "5 промахов → архив".)

## Data (prod) — revival

`status='archived'` is currently **0** (verified 2026-06-05) → **nobody to
revive**; the bug never parked anyone (they all bounced back already, which is
exactly where the new behaviour wants them). If any rows appear in `archived`
between now and deploy, a one-off `UPDATE call_bot.contacts SET status='new',
assigned_to=NULL, … WHERE status='archived' AND NOT EXISTS(contact_archived
event)` brings them back — currently a no-op, listed only for completeness.

## Edge cases / pre-mortem

1. **Manual archive UNAFFECTED.** The потенциальные "вне программы" archive goes
   through `move_to_trash` + a `contact_archived` event (lands in `contacts_trash`),
   a different path. `status='archived'` in the LIVE `contacts` table was ONLY ever
   the streak path — so removing it does not touch the manual-archive feature.
2. **"archived from обзвон" read surfaces** (`render_card_trash.py`,
   `archive_history.py`, `contact_phone_repo.py` read `status='archived'` rows that
   carry no event) — harmless: no NEW such rows will appear; the readers stay and
   simply never match. No need to delete them in this fix.
3. **`noanswer_streak` becomes dead metadata** — acceptable; still readable for
   future analytics. Removing it is deliberately deferred.

## Out of scope

- Dropping the `noanswer_streak` column / the `p_increment_streak` parameter
  (separate cleanup, no behavioural value once archive is gone).
- The потенциальные manual-archive ("вне программы") flow — unchanged.
- Any "pause then return after N days" behaviour — explicitly rejected by the user.
