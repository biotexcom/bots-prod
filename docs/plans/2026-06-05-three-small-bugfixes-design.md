# Design — three small internal bugfixes (webhook IP-pin · UZ phone · link-preview) (2026-06-05)

One phase, three independent, self-contained internal fixes bundled together
(all small, no shared code, no ordering between them). **INTERNAL fixes** — no
new manager/trainee surface (one popup is REMOVED, one auto-preview plashka is
REMOVED). Supersedes the webhook + UZ-phone sections of
`docs/plans/2026-06-03-webhook-ip-address-design.md` (that older doc also holds
the streak-archive fix, which is already DEPLOYED — out of scope here).

Bugs:
1. **Webhook IP-pin** — bot periodically stops receiving updates (DuckDNS NS flap).
2. **UZ phone too strict** — valid `+998 96…` numbers wrongly blocked from calling.
3. **Link-preview plashka** — a `wa.me`/`t.me` link in a card auto-expands into a
   large WhatsApp/Telegram web-preview that clutters the card.

None creates a `docs/<project>` manager/system spec pair (no on-screen surface
added; #2 removes a popup, #3 removes a preview). Refresh only the relevant
existing spec lines if they mention the removed popup/preview.

---

# Bug 1 — Webhook IP-pin (remove DuckDNS-resolution dependency from setWebhook)

## Problem (evidence)
Telegram's `setWebhook` resolves the webhook host (`bots-prod.duckdns.org`) via
DNS on Telegram's side. DuckDNS authoritative nameservers flap (intermittent
timeouts), so Telegram periodically fails to resolve the host and the webhook
never registers — the bot silently stops receiving updates. Prod incident
2026-06-03 ~17:51 UTC after a deploy recreated the `api` container:
`getWebhookInfo.url == ""`, manual `setWebhook` returned
`400 Bad Request: bad webhook: Failed to resolve host: Temporary failure in name
resolution` on 10/10 retries; `dig` against the DuckDNS NS timed out on most of
the 9 nameservers. 2nd DuckDNS incident in 2 days. Manual remediation already
applied by hand (NOT in code): `setWebhook` with explicit
`ip_address=3.66.137.254` → `{"ok":true}`, bot receiving updates again — but this
slips on the next deploy.

## Root cause
Both webhook code paths in `main.py` call `bot.set_webhook(url,
secret_token=secret)` **without** `ip_address`, so every startup, restart,
deploy, and the background retry loop are hostage to DuckDNS resolution at that
instant.

## Decision (LOCKED by user)
Variant 1 — pass a fixed `ip_address` from settings. `aiogram.Bot.set_webhook`
natively accepts `ip_address: str | None`. Telegram talks straight to the EC2 IP
and skips DuckDNS; TLS still validated by hostname via SNI (Caddy serves the
cert), so the URL is unchanged — only resolution is bypassed. (Rejected for now:
Variant 2 — migrate DNS to Cloudflare/Route53; bigger, future phase, not
mutually exclusive.)

Trade-off: if the EC2 public IP changes, `TELEGRAM_WEBHOOK_IP` must be updated +
redeployed; mitigated by empty-setting → DNS fallback (opt-in, removable without
code change). Consider an Elastic IP at the infra level (out of code scope).

## Approach
Add one optional top-level setting `telegram_webhook_ip` (env
`TELEGRAM_WEBHOOK_IP`, default `""`). Thread it into both webhook functions; pass
`ip_address=ip or None`. Empty → `None` → unchanged DNS behaviour. **Dev/ngrok
path excluded** — caller forces `None` on the ngrok branch
(`webhook_ip = None if use_ngrok else (settings.telegram_webhook_ip or None)`).

## File map
| File | Change |
|---|---|
| `libs/config.py` | Add `telegram_webhook_ip: str = ""` to `Settings` (next to `domain` / `telegram_webhook_secret`). NOT in the prod-required validator — optional. |
| `main.py` `_setup_webhook` | New param `ip: str \| None = None`; pass `ip_address=ip` to inline `set_webhook`; forward into `_set_webhook_forever`. |
| `main.py` `_set_webhook_forever` | New param `ip`; pass `ip_address=ip` in the retry loop. Backoff/logging/cancellation unchanged. |
| `main.py` lifespan (~280-283) | `webhook_ip = None if use_ngrok else (settings.telegram_webhook_ip or None)`; pass to `_setup_webhook`. |
| `.env` (prod, not in git) | Operator adds `TELEGRAM_WEBHOOK_IP=3.66.137.254`. Doc in handoff, not code. |

No DB / DI / dependency / manager surface change.

## Behaviour matrix
| Env | `telegram_webhook_ip` | `set_webhook` call | Result |
|---|---|---|---|
| prod | set | `ip_address="3.66.137.254"` | skips DNS → registers even while DuckDNS flaps |
| prod | empty | `ip_address=None` | exactly today's DNS behaviour (safe fallback) |
| dev (ngrok) | set or empty | `ip_address=None` (forced) | ngrok unaffected; pin never applied in dev |
| any | — | inline attempt fails | unchanged: defer → `_set_webhook_forever` retries, now carrying the IP |

## Edge cases / pre-mortem
1. Stale IP after EC2 change → dead webhook. Mitigation: empty-fallback + ops note + consider Elastic IP.
2. `ip_address` without TLS still validates host via SNI — confirmed by the manual fix.
3. `allowed_updates` — keep omitting it (Telegram preserves previous); do NOT start passing it (scope creep).
4. Background retry loop now carries the IP → no "overwrite to worse state" window.
5. Dev must not break — covered by forcing `None` on ngrok; keep a test asserting it.
6. Single IPv4 only (Telegram accepts one `ip_address`; DuckDNS A-record is single IPv4).

## Tests
Extend `tests/test_main_webhook.py`: `set_webhook` awaited with
`ip_address="1.2.3.4"` when `_setup_webhook(..., ip="1.2.3.4")`; with
`ip_address=None` when no IP; `_set_webhook_forever(..., ip=...)` passes it on
each retry; ngrok path passes `ip=None` even when the setting is set; existing
resilience tests (defer, retry-then-succeed, cancellable) stay green.

---

# Bug 2 — UZ phone validation too strict (`is_valid` → `is_possible`)

## Problem (evidence)
Prod contact 7805, single phone `+998966941920` (operator code `96`). Trainee
opens the обзвон card, taps 📞 → popup «Звонить можно только на узбекский номер /
Faqat o'zbek raqamiga qo'ng'iroq qilish mumkin», call blocked. The number IS a
real `+998` number, correct length (9 digits) → the block is wrong.

## Root cause
`libs/common/phone.py::parse_uz_phone` rejects via
`phonenumbers.is_valid_number()`, which checks length AND the operator prefix
against libphonenumber metadata. Code `96` is not in that metadata (known UZ
codes: 20/33/50/55/77/88/90/91/93/94/95/97/98/99), so a right-length `+998 96…`
returns `None` → "not Uzbek". `parse_uz_phone` is the single judge in 3 places,
so the strict check breaks all three: (1) call guard `card.py::handle_on_call`
→ popup; (2) `has_uz_phone` compute in `contact_form_service.py` → a `96` number
computes `false`; (3) ⭐-on-Uzbek placement. (Note: the 2026-06-04 landline-
dialability fix `c4fa580d` removed the number-TYPE filter — a DIFFERENT issue;
it does NOT fix the operator-code-`96` rejection, which still hits
`is_valid_number`.)

## Decision (LOCKED by user)
1. **Fix the root:** `is_valid_number` → `is_possible_number` (keep
   `country_code == 998`). "Dialable UZ" = `998` + plausible length (9 digits).
   New/unknown UZ codes (`96` and future) pass everywhere; foreign numbers
   (code ≠ 998) and wrong-length garbage still rejected. Telephony stays the
   final arbiter (`WrongPhoneError`, already handled).
2. **Remove the call-guard popup** in `card.py::handle_on_call` entirely —
   redundant: обзвон membership requires `has_uz_phone=true` and ⭐ is forced
   onto a UZ number, so the dialed primary is always UZ; the only firing case is
   a stale card after a phone edit (re-render is best-effort) — telephony
   handles it.

## File map
| File | Change |
|---|---|
| `libs/common/phone.py` | `parse_uz_phone`: `is_valid_number` → `is_possible_number`; update docstring. |
| `call_bot/features/trainee/handlers/card.py` | Remove the `if parse_uz_phone(primary) is None: … dial_not_uz() … return` block. Call proceeds to `contact_caller.call`. |
| `call_bot/features/trainee/templates/contact_card.py` | Remove orphan `dial_not_uz()` + its UZ-branch test reference. Grep no other caller. |
| tests | `+998966941920` now valid; foreign + short-garbage still rejected; card handler: no popup, call always attempted; remove `dial_not_uz` template test. |

No DB migration. No DI change.

## Behaviour matrix
| Number | Before | After |
|---|---|---|
| `+998966941920` (code 96) | ❌ popup, blocked | ✅ dials; in обзвон |
| `+998901234567` (normal) | ✅ | ✅ |
| `+99890123` (short) | ❌ | ❌ (wrong length) |
| `+79991234567` (foreign) | ❌ | ❌ (code ≠ 998) |

## Edge cases / pre-mortem
1. Stale card → foreign dial once (guard gone). Accepted: entry gates on
   `has_uz_phone`, ⭐ forced UZ, re-render refreshes, telephony + trash buttons
   resolve. Low-frequency, recoverable.
2. `is_possible` still length-checks → `998` + wrong length still rejected.
3. No retroactive backfill — migration 013's loose backfill already matches
   `is_possible`; the single prod `96` record is already `has_uz_phone=true`.
4. Grep before deleting `dial_not_uz` (no dangling import/test).

---

# Bug 3 — link-preview plashka clutters cards (disable web preview globally)

## Problem (evidence)
On a Потенциальная (and equally an обзвон) card whose contact has a WhatsApp
phone, Telegram renders a large web-preview plashka inside the card —
"WhatsApp.com / Share on WhatsApp / WhatsApp Messenger: More than 2 billion
people in over 180 countries…". Screenshot 2026-06-05 (Потенциальные card,
period-waiting line followed by the plashka). It is auto-generated, not a real
message, and clutters every card with a WhatsApp/Telegram phone link.

## Root cause
`libs/templates/phone_block.py::_markers` emits real links for phone markers:
`<a href="https://wa.me/{digits}">💬</a>` (whatsapp) and
`<a href="{t.me/…}">📱</a>` (telegram). The bot has **no global link-preview
suppression**: `libs/providers/infra.py:62` builds the Bot with
`DefaultBotProperties(parse_mode=ParseMode.HTML)` only — no
`link_preview_is_disabled`. So Telegram auto-previews the first applicable link
in the message (the `wa.me` link → the generic WhatsApp.com share page).
Pre-existing since the phone block started emitting `wa.me`/`t.me` links; affects
BOTH cards (shared phone block).

## Decision
Disable link previews **globally** on the bot:
`DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True)`.
Cleanest one-line fix; covers every send/edit (cards, lists, all messages) with
no per-render plumbing. The 💬/📱 emoji STAY clickable links — only the
auto-preview plashka is removed. Same behaviour, no plashka.

Rejected: per-render `link_preview_options=LinkPreviewOptions(is_disabled=True)`
on each card render — more code, must be repeated on every render path, easy to
miss a new one. Global default is the standard aiogram approach.

Trade-off accepted: previews vanish for ALL bot messages. This bot sends only
business cards/lists/prompts — none rely on a link preview. Confirmed no message
wants one (grep: no feature depends on link previews). Safe.

## File map
| File | Change |
|---|---|
| `libs/providers/infra.py` | `DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True)`. |
| tests | Drift-lock / unit: assert the Bot's default `link_preview_is_disabled is True` (so it can't silently regress). The 💬/📱 `<a href>` links remain present in the phone block (unchanged); only the preview is suppressed at the Bot level. |

No DB / DI / manager-surface change beyond the removed plashka.

## Behaviour matrix
| Card has | Before | After |
|---|---|---|
| WhatsApp phone (💬 wa.me) | big WhatsApp.com preview plashka under the card | no plashka; 💬 still clickable → opens WhatsApp |
| Telegram phone (📱 t.me) | t.me preview possible | no plashka; 📱 still clickable → opens Telegram |
| no link | no preview | no preview (unchanged) |

## Edge cases / pre-mortem
1. Some future message might want a preview — none today; if ever needed, set
   per-message `link_preview_options(is_disabled=False)` there. Global default
   off is the right baseline for a business bot.
2. Emoji links must stay clickable — they do; disabling preview only suppresses
   the fetched web-card, not the inline `<a href>`.
3. Both cards affected (shared `phone_block`) — the global fix covers both at
   once; no per-card change.

---

# Cross-cutting

## Specs to sync (FINAL task of Execute)
No `docs/<project>` manager/system pairs created. Touch only existing lines:
- обзвон call/disposition spec — drop any mention of the «только узбекский»
  call-guard popup (Bug 2 removes it).
- If any spec mentions a card showing a link preview, note it no longer does
  (Bug 3) — likely none.
- Update memory `project_deploy_dns_crashloop_incident` "permanent fix" line when
  Bug 1 ships.

## Testing strategy
- Bug 1: `tests/test_main_webhook.py` (ip threaded prod path, None on ngrok,
  retries carry ip, existing resilience green).
- Bug 2: `parse_uz_phone` (`+998 96…` valid, foreign/short rejected); card
  handler (no popup, call attempted); remove `dial_not_uz` test.
- Bug 3: assert Bot default `link_preview_is_disabled is True`; phone block still
  emits the `<a href>` markers.
- Full gate `pytest tests/call_bot tests/libs tests/potential` green before deploy.

## Out of scope
- DNS migration to Cloudflare/Route53; Elastic IP (infra/ops).
- Dropping the `noanswer_streak` column; the streak-archive removal (already
  deployed, separate doc).
- Tightening which UZ codes are "real" (defer to telephony).
- Removing the `wa.me`/`t.me` links themselves (we keep them clickable; we only
  suppress the preview).

## Open questions
- Bug 1: prod IP `3.66.137.254` (operator confirms at deploy if the instance IP
  differs).
- None blocking on Bug 2 / Bug 3.
