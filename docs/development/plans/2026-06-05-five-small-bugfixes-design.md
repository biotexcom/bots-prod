# Design — FIVE small bugfixes, one phase (2026-06-05)

> **For the next session (Plan step):** this is ONE phase that ships **5
> independent, self-contained bugfixes**. There is no shared code and no ordering
> between them — each can be implemented and tested on its own; they are bundled
> only to travel through the cycle together. Next step per the project cycle is
> **Plan** (`superpowers:writing-plans`) → `docs/plans/2026-06-05-five-small-bugfixes.md`
> with TDD steps. All five are **INTERNAL** fixes: no new manager/trainee screen
> is added (two of them REMOVE a popup / a preview). No `docs/<project>`
> manager/system spec PAIR is created; only existing spec lines are touched at the
> final spec-sync task. Obzvon and Потенциальные are both touched (see per-bug
> scope); webhook/link-preview are global/infra.

The five bugs:
1. **Webhook IP-pin** — bot periodically stops receiving updates (DuckDNS NS flap). [infra / `main.py`]
2. **UZ phone too strict** — valid `+998 96…` numbers wrongly blocked from calling. [call_bot]
3. **Link-preview plashka** — a `wa.me`/`t.me` card link auto-expands into a web-preview that clutters the card. [libs global]
4. **List resilience** — one corrupt-date contact bricks the WHOLE Потенциальные list. [potential]
5. **Idle tie-break** — 💤 idle line can show the wrong stage icon on a same-day double-close. [potential]

Bugs 1-3 supersede the webhook + UZ-phone sections of
`docs/plans/2026-06-03-webhook-ip-address-design.md` (that older doc also holds
the streak-archive fix, already DEPLOYED — out of scope here). Bugs 4-5 were the
two findings deferred from the «list = card / unify track B» post-work
([[project_potential_list_unify_track_b_executed]]).

---

# Bug 1 — Webhook IP-pin (remove DuckDNS-resolution dependency from setWebhook)

## Problem (evidence)
Telegram's `setWebhook` resolves the webhook host (`bots-prod.duckdns.org`) via
DNS on Telegram's side. DuckDNS authoritative nameservers flap, so Telegram
periodically fails to resolve the host and the webhook never registers — the bot
silently stops receiving updates. Prod incident 2026-06-03 ~17:51 UTC after a
deploy recreated the `api` container: `getWebhookInfo.url == ""`, manual
`setWebhook` returned `400 Bad Request: bad webhook: Failed to resolve host` on
10/10 retries; `dig` against the DuckDNS NS timed out on most of the 9
nameservers. 2nd DuckDNS incident in 2 days. Manual remediation already applied
by hand (NOT in code): `setWebhook` with explicit `ip_address=3.66.137.254` →
`{"ok":true}`, bot receiving updates again — but it slips on the next deploy.

## Root cause
Both webhook code paths in `main.py` call `bot.set_webhook(url,
secret_token=secret)` **without** `ip_address`, so every startup, restart,
deploy, and the background retry loop are hostage to DuckDNS resolution.

## Decision (LOCKED by user)
Pass a fixed `ip_address` from settings. `aiogram.Bot.set_webhook` natively
accepts `ip_address: str | None`. Telegram talks straight to the EC2 IP and skips
DuckDNS; TLS still validated by hostname via SNI (Caddy serves the cert), URL
unchanged — only resolution bypassed. (Rejected for now: DNS migration to
Cloudflare/Route53 — bigger, future phase, not mutually exclusive.) Trade-off: if
the EC2 IP changes, `TELEGRAM_WEBHOOK_IP` must be updated + redeployed; mitigated
by empty-setting → DNS fallback (opt-in, removable without code change).

## Approach
Add one optional top-level setting `telegram_webhook_ip` (env
`TELEGRAM_WEBHOOK_IP`, default `""`). Thread into both webhook functions; pass
`ip_address=ip or None`. Empty → `None` → unchanged DNS behaviour. **Dev/ngrok
path excluded** — caller forces `None`:
`webhook_ip = None if use_ngrok else (settings.telegram_webhook_ip or None)`.

## File map
| File | Change |
|---|---|
| `libs/config.py` | Add `telegram_webhook_ip: str = ""` to `Settings` (next to `domain`/`telegram_webhook_secret`). NOT in the prod-required validator — optional. |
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

## Edge cases
1. Stale IP after EC2 change → dead webhook. Mitigation: empty-fallback + ops note + consider Elastic IP.
2. `ip_address` without TLS still validates host via SNI — confirmed by the manual fix.
3. Keep omitting `allowed_updates` (Telegram preserves previous) — do NOT start passing it.
4. Background retry loop now carries the IP → no "overwrite to worse state" window.
5. Dev must not break — keep a test asserting ngrok path passes `ip=None`.
6. Single IPv4 only.

## Tests
`tests/test_main_webhook.py`: `set_webhook` awaited with `ip_address="1.2.3.4"`
when `_setup_webhook(..., ip="1.2.3.4")`; `None` when no IP; `_set_webhook_forever`
passes it each retry; ngrok path forces `None`; existing resilience tests green.

---

# Bug 2 — UZ phone validation too strict (`is_valid` → `is_possible`)

## Problem (evidence)
Prod contact 7805, single phone `+998966941920` (operator code `96`). Trainee
opens the обзвон card, taps 📞 → popup «Звонить можно только на узбекский номер /
Faqat o'zbek raqamiga qo'ng'iroq qilish mumkin», call blocked. The number IS a
real `+998` number, correct length → the block is wrong.

## Root cause
`libs/common/phone.py::parse_uz_phone` rejects via
`phonenumbers.is_valid_number()`, which checks length AND operator prefix against
libphonenumber metadata. Code `96` is not in that metadata (known codes:
20/33/50/55/77/88/90/91/93/94/95/97/98/99), so `+998 96…` returns `None`. The
single judge is used in 3 places: (1) call guard `card.py::handle_on_call` →
popup; (2) `has_uz_phone` compute → `false`; (3) ⭐-on-UZ placement. (Note: the
2026-06-04 landline-dialability fix `c4fa580d` removed the number-TYPE filter — a
DIFFERENT issue; it does NOT fix the operator-code-`96` rejection.)

## Decision (LOCKED by user)
1. `is_valid_number` → `is_possible_number` (keep `country_code == 998`). "Dialable
   UZ" = `998` + plausible length. New/unknown codes (`96` and future) pass;
   foreign numbers + wrong-length garbage still rejected; telephony stays final
   arbiter.
2. **Remove the call-guard popup** in `card.py::handle_on_call` — redundant:
   обзвон membership requires `has_uz_phone=true`, ⭐ forced onto UZ, so the dialed
   primary is always UZ; only firing case is a stale card after a phone edit —
   telephony handles it.

## File map
| File | Change |
|---|---|
| `libs/common/phone.py` | `parse_uz_phone`: `is_valid_number` → `is_possible_number`; update docstring. |
| `call_bot/features/trainee/handlers/card.py` | Remove the `if parse_uz_phone(primary) is None: … dial_not_uz() … return` block. Call proceeds to `contact_caller.call`. |
| `call_bot/features/trainee/templates/contact_card.py` | Remove orphan `dial_not_uz()` + its UZ-branch test reference. Grep no other caller. |
| tests | `+998966941920` valid; foreign + short rejected; card handler no popup, call attempted; remove `dial_not_uz` test. |

No DB migration. No DI change.

## Behaviour matrix
| Number | Before | After |
|---|---|---|
| `+998966941920` (code 96) | ❌ popup, blocked | ✅ dials; in обзвон |
| `+998901234567` (normal) | ✅ | ✅ |
| `+99890123` (short) | ❌ | ❌ |
| `+79991234567` (foreign) | ❌ | ❌ |

## Edge cases
1. Stale card → foreign dial once (guard gone). Accepted: entry gates on
   `has_uz_phone`, ⭐ forced UZ, re-render refreshes, telephony + trash buttons
   resolve. Recoverable.
2. `is_possible` still length-checks.
3. No retroactive backfill — migration 013's loose backfill already matches.
4. Grep before deleting `dial_not_uz`.

---

# Bug 3 — link-preview plashka clutters cards (disable web preview globally)

## Problem (evidence)
On a Потенциальная (and equally обзвон) card whose contact has a WhatsApp phone,
Telegram renders a large web-preview plashka inside the card — "WhatsApp.com /
Share on WhatsApp / WhatsApp Messenger: More than 2 billion people…". Screenshot
2026-06-05. Auto-generated, clutters every card with a WhatsApp/Telegram phone
link.

## Root cause
`libs/templates/phone_block.py::_markers` emits real links:
`<a href="https://wa.me/{digits}">💬</a>` and `<a href="{t.me/…}">📱</a>`. The bot
has NO global link-preview suppression: `libs/providers/infra.py:62` builds the
Bot with `DefaultBotProperties(parse_mode=ParseMode.HTML)` only. So Telegram
auto-previews the first applicable link (the `wa.me` link → the generic
WhatsApp.com share page). Pre-existing; affects BOTH cards (shared phone block).

## Decision
Disable link previews **globally**:
`DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True)`.
**Verified the field exists in aiogram 3.27.0.** Cleanest one-line fix; covers
every send/edit (cards, lists, all messages). The 💬/📱 emoji STAY clickable
links — only the auto-preview plashka is removed. Same behaviour, no plashka.
(Rejected: per-render `link_preview_options` on each card — more code, easy to
miss a new render path. Global default is the standard aiogram approach.)
Trade-off accepted: previews vanish for ALL bot messages — none rely on a preview
(business cards/lists/prompts only).

## File map
| File | Change |
|---|---|
| `libs/providers/infra.py` | `DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True)`. |
| tests | Drift-lock / unit: assert the Bot default `link_preview_is_disabled is True`; phone block still emits the `<a href>` markers. |

No DB / DI / manager-surface change beyond the removed plashka.

## Behaviour matrix
| Card has | Before | After |
|---|---|---|
| WhatsApp phone (💬 wa.me) | big WhatsApp.com preview plashka | no plashka; 💬 still clickable → opens WhatsApp |
| Telegram phone (📱 t.me) | t.me preview possible | no plashka; 📱 still clickable → opens Telegram |
| no link | no preview | no preview (unchanged) |

## Edge cases
1. A future message wanting a preview — none today; set per-message override if ever needed.
2. Emoji links stay clickable — disabling preview only suppresses the fetched web-card.
3. Both cards covered by the one global fix.

---

# Bug 4 — one corrupt-date contact bricks the WHOLE Потенциальные list

## Problem (evidence)
When a trainee opens the Потенциальные **list**, ONE contact whose stored
stage-date is malformed makes the **entire list fail to render** — the trainee
sees nothing, not just a missing row. The same shared fold also backs the filter
counts and the card.

**Verified currently NOT firing (2026-06-05):** checked both DBs across all
date-bearing payload keys — prod 459 events / **0** malformed / **0** missing
required key; dev 942 events / **0** / **0**. So the `analysis.py` docstring claim
("corrupt payloads are still in production DB") is stale. This is a **latent /
defensive** fix (LOW prio), justified because the failure mode is catastrophic
(a trainee's whole list goes dark) and the trigger is plausible in the future.

## Root cause
`list_service.py::fetch_page` folds every contact in one all-or-nothing
comprehension (`_build_candidate_row` → `fold_card_states` → the per-stage
`compute_*`). The folds read dates unsafely:
`parse_iso_date(str(p["appointment_date"]))`
(`analysis.py::parse_iso_date` → `date.fromisoformat`) raises **`ValueError`** on
a bad string, and direct `p["end_date"]` / `p["appointment_date"]` /
`p["scheduled_date"]` raises **`KeyError`** when a required key is absent. Neither
is caught at the per-contact boundary → the exception escapes the comprehension →
the whole `fetch_page` fails. Shared by `filter_counts_service` and `card_service`
(why the blast radius is wide).

## Decision (LOCKED by user)
**Skip the broken contact + send the error to the Telegram error topic; the owner
repairs the data by hand.** Concretely: wrap the single per-contact build in a
narrow `except (ValueError, KeyError)`; on failure **skip that one row** and
`logger.exception("candidate_fold_failed", contact_id=...)` at ERROR. The existing
`TelegramErrorHandler` already forwards ERROR logs to the error topic (with
duplicate-suppression, so a repeating bad contact does not spam the topic) — no
extra plumbing. One bad contact can no longer hide the other 199. Mirror the same
guard in `filter_counts_service` so list and counts stay consistent.

Rejected: (B) tolerant `parse_iso_date` returning None — would render a contact
silently with a wrong/empty date (hides corruption). (C) degraded ⚠️ visible row —
the card would also fail to fold, so a visible-but-unopenable row is more
confusing; the loud topic error (carrying `contact_id`) drives a targeted repair
instead.

## Chosen behaviour
- **List:** a contact whose fold raises `ValueError`/`KeyError` is **skipped**;
  everyone else renders.
- **Counts:** same contact skipped (list ↔ counts consistent).
- **Topic:** ERROR with `contact_id` → forwarded to the error topic → owner fixes
  the data by hand → the contact reappears.
- **Card:** out of scope (a skipped contact is unreachable from the list).
- **`except` is narrow** (`ValueError`, `KeyError` only) — never `except
  Exception` (would hide real bugs).
- **Data:** NOT changed (both DBs already clean).

## File map
| File | Change |
|---|---|
| `potential/services/list_service.py` | Per-contact `_safe_build` helper: narrow `except (ValueError, KeyError)` → `logger.exception(..., contact_id=...)` → skip (drop the row). |
| `potential/services/filter_counts_service.py` | Same per-contact guard so counts match the list. |
| `potential/services/track_state/analysis.py` | Fix the stale docstring ("corrupt payloads still in prod" → defensive guard; data verified clean). Decide in Plan whether to keep `ValueError` or raise a context-carrying `InvalidPayloadDateError` (default: keep simple, catch at boundary). |
| tests | A contact with a malformed date AND one with a missing key → list still renders the others, bad one skipped, ERROR logged with the right `contact_id`. Same for counts. Assert a real bug (`TypeError`) still propagates (guard must NOT swallow it). |

No DB migration.

## Edge cases
1. Narrow except mandatory — a broad `except Exception` would hide genuine fold bugs.
2. Skipped contact is invisible → mitigated by the loud topic error naming `contact_id` (repaired, not lost). Acceptable: data is currently clean.
3. Topic dedup prevents spam on repeated renders of the same bad contact.

---

# Bug 5 — 💤 idle line can show the wrong stage on a same-day tie

## Problem (manager-facing)
On a contact whose stages are all finished (the **💤 idle line**), the line shows
the most recently closed stage as `💤 <status> <icon> <date>`. If **two stages
closed on the very same day**, the line may show the **wrong stage's icon** (and
its expandable note). The **date is always correct** (both tied stages share it);
only the icon/note can be wrong. Cosmetic, rare, pre-existing.

## Root cause
`idle_line.py::build_idle_line` sorts candidates by
`(close_date, event_id)` desc. The tie-break `event_id` is drawn
**inconsistently**: coke / period / track_c (other) / track_d (dif, flight) feed
the **closing** event id, but the 4 Track-B stages feed the **opening** event id
(`appointment_event_id` / `scheduled_event_id`) — because those state types only
store the opening id. Comparing one stage's closing id against another's opening
id on a same-date tie is apples-to-oranges → "last closed wins" is not honored.

## Why it's not a one-liner
The Track-B state types store only the opening id:
`analyses_state.py` `appointment_event_id`, `treatment_state.py` /
`doctor_1st_state.py` / `doctor_2nd_state.py` `scheduled_event_id`. (coke/period/
other/dif already carry a non-null close-time id.) An honest fix adds a closing id
to the 4 Track-B states and sets it in the 4 folds at the close transition.

## Decision (LOCKED by user — FIX it)
Add `closed_event_id` to the 4 Track-B states; set it in the 4 folds at the close
transition (CLOSED_SUCCESS / CLOSED_NEGATIVE); sort the idle line by it uniformly
for every stage. Makes the tie-break an honest "last actually-closed wins" and
drops the inconsistent `or 0` coalescing at the idle call sites.
(Rejected: same-date tie by a fixed stage-priority order — different semantics.)

## File map
| File | Change |
|---|---|
| `potential/models/{analyses_state,treatment_state,doctor_1st_state,doctor_2nd_state}.py` | Add `closed_event_id: int = 0`. |
| `potential/services/track_state/{compute_analyses,compute_treatment,compute_doctor_1st,compute_doctor_2nd}.py` | Set `closed_event_id=ev.id` on each stage's close transition. |
| `potential/features/potential_pipeline/render/idle_line.py` | Feed `<stage>.closed_event_id` (not the opening id) into `_IdleCandidate.event_id` for the 4 Track-B stages; drop the `or 0`. |
| tests | Two stages closed on the SAME date with known ids → the higher CLOSING id wins the 💤 line (icon + note); per Track-B stage. Mutation-check: flip the sort id source → test fails. |

## Edge cases
1. doctor_2nd close is the donor verdict whose `previous_event_id` must match the
   doctor_2nd SCHEDULE id (prior-phase gotcha) — set `closed_event_id` to the
   verdict event id, not the schedule id.
2. Many tests construct these 4 states — default `int = 0` keeps existing
   constructions valid; expect mechanical test updates.
3. No visible change in the common case (single most-recent close).

---

# Cross-cutting

## Specs to sync (FINAL task of Execute)
No `docs/<project>` manager/system pairs created. Touch only existing lines:
- обзвон call/disposition spec — drop any mention of the «только узбекский»
  call-guard popup (Bug 2).
- `docs/potential/list.md` (manager) — plain prose: a contact with damaged data is
  temporarily hidden and flagged for the owner to fix (Bug 4); the 💤 "finished"
  line always shows the most recently completed step (Bug 5). NO field/DB names.
- `docs/potential/system/list.md` (system) — record the per-contact fold guard
  (skip + ERROR topic + `contact_id`) and the uniform `closed_event_id` idle
  tie-break, with the file maps + invariants.
- If any spec mentions a card showing a link preview, note it no longer does (Bug 3).
- Update memory `project_deploy_dns_crashloop_incident` "permanent fix" line when Bug 1 ships.
- Confirm at finalize: NO new on-screen strings are added across the 5 bugs → the
  assistant Skill regeneration needs only refreshed prose, no RU/UZ table churn.

## Testing strategy
Per-bug tests above. Full gate `pytest tests/call_bot tests/libs tests/potential`
green before deploy.

## Out of scope
- DNS migration to Cloudflare/Route53; Elastic IP (infra/ops).
- Dropping the `noanswer_streak` column; the streak-archive removal (already deployed).
- Tightening which UZ codes are "real" (defer to telephony).
- Removing the `wa.me`/`t.me` links themselves (keep clickable; only suppress preview).
- Card-level resilience for a corrupt contact (Bug 4 skips it from the list, so the card is unreachable).
- Data cleanup of corrupt rows (none exist; the topic error drives any future targeted repair).

## Open questions
- Bug 1: prod IP `3.66.137.254` (operator confirms at deploy if the instance IP differs).
- Bug 4: keep `ValueError` + boundary catch, or introduce `InvalidPayloadDateError`
  with context? Default: keep simple.
- None blocking on Bugs 2 / 3 / 5.
