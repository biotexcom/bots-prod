# WA2 — обзвон for WhatsApp leads — design

> **Phase WA2 of the WhatsApp-intake series.** Siblings: **WA1** intake (design DONE —
> `2026-07-01-whatsapp-intake-design.md`, the foundation this phase builds on; Execute order:
> WA1 first, then WA2) · **WA-chat** Telegram bridge (roadmap) · **WA3** LLM concierge (roadmap)
> · **WA4** Conversions API (roadmap). Roadmap lives in WA1 design §7.

## 1. Problem

WA1 delivers form-submitting WhatsApp leads into обзвон and stops there. Three gaps remain:
(a) a woman who wrote from an **Uzbek** WhatsApp number but never submitted the form is callable
(her wa_id IS a phone) yet никогда не попадает в обзвон; (b) a **fresh ad lead that wasn't reached
on the first call** waits 3 days and then falls to the general queue — too slow for a hot ad lead
who was promised a call; (c) **foreign** wa_id women with no Uzbek number can't be called at all
and today just vanish.

**Drivers.** Every ad lead gets a call or an explicit "write to her later" mark · hot leads get a
fast second attempt · zero change to the non-ad обзвон behaviour · reuse WA1/AD machinery
(`IntakeService`, priority batch, `whatsapp_messages`, `card_first_opened_at` gate) · strict DRY
(enums / frozensets / Literal / shared icon constants — no duplicated definitions).

**Success.** Uzbek-no-form leads appear in обзвон next morning with profile name + program badge;
a not-reached ad lead (TG **and** WA) re-enters the ad pool exactly once next day with a 🔁 badge;
list always renders 10; foreign no-form women are countable/queryable for WA-chat; nothing else
about обзвон changes.

**Out of scope → later phases:** writing to foreign leads / any «Написать» UI (WA-chat); LLM
dialog (WA3); conversions (WA4); `not_talked`/`no_audio` recycling (unchanged, 1 day → general
queue); potential-pipeline escalation (untouched — verified `_apply_pipeline_disposition` path
stays as is).

## 2. Decision (all locked with owner 2026-07-02)

1. **🔁 repeat = ALL ad leads (telegram_ad + whatsapp), ONE priority replay EVER.** Current итог is
   a real недозвон (`no_answer` / `busy` / `phone_off` / `unavailable` = `STREAK_DISPOSITIONS`) AND
   the replay is still unused → after ≥1 day the lead re-enters `assign_priority_batch` for the
   channel's pool, badged 🔁. Usually that is the day after the FIRST call; if the pool never picked
   it up and the general queue called her later with another недозвон, the unused replay may fire
   after that call instead — by design, the marker stamps once and never resets, so ≤1 replay per
   lead lifetime. Consumed atomically when it lands in a list; the next недозвон then ages normally
   (1–3 d) into the general queue. `not_talked`/`no_audio` (she answered) are NOT replayed.
2. **List buttons: numbers → icons.** 📞 ordinary · 📞📣 fresh TG ad · 📞💬🥚|🤰 fresh WA ad
   (📞💬 when program unknown) · 🔁📣 / 🔁💬🥚|🤰 repeat (🔁 replaces 📞 — max 3 emoji per button,
   fits 5-per-row; if a real-device check at Execute shows clipping, drop 📞 from combined badges —
   one-line change). Colours/callbacks/counters unchanged.
3. **No-form lead identity:** name = WhatsApp profile name **as-is** (no «без анкеты» marker),
   age empty, program from the ad referral.
4. **Foreign no-form women — collect only, no UI.** The «Написать» list is a documented QUERY over
   WA1's `whatsapp_messages` (non-UZ wa_id + no submit → wa_id, profile name, program, first-seen
   date) + a daily count in logs. WA-chat builds the UI on top.
5. **Daily scheduler 10:00 Tashkent** turns yesterday-or-older Uzbek-wa_id-no-form women into
   обзвон leads via the same `IntakeService.submit`. Form submitted later still updates the lead
   **until the first card open** (WA1 gate); after that — «заявка уже в работе».

No weighted matrix: each fork was a 2-option call decided with the owner in-session (recorded
above); no ≥3-option decision remained.

## 3. Changes — overview

| № | What changes | Files |
|---|---|---|
| 1 | Migration **019**: `contacts.ad_repeat_assigned_at timestamptz NULL` (replay consumed-marker; partial index for the candidate scan — shape at Plan). NOT mirrored to `contacts_trash` (`move_to_trash` copies an explicit column list; resurrection deliberately restarts the ad lifecycle) | db/migrations/call_bot/019 |
| 2 | **`assign_priority_batch` v2** (same migration, DROP+CREATE per the 016 lesson): adds `p_repeat_dispositions text[] DEFAULT NULL` (NULL = branch off — rollback-safe for an old image); WHERE gains the repeat branch; ORDER fresh-first; UPDATE stamps `ad_repeat_assigned_at = now()` for repeat rows only (CASE on `ad_first_called_at IS NOT NULL`) | db/migrations/call_bot/019 |
| 3 | Repo passes `STREAK_DISPOSITIONS` (single source, `apps/call_bot/models/enums.py`) as the new SQL param — mirror of the `AD_SOURCES` pattern | contact_repo.py |
| 4 | **BatchService**: `repeat_ad_ids()` beside `fresh_ad_ids()` (predicate: ad source + `ad_repeat_assigned_at == assigned_at` — both set by the same SQL `now()`, so a later general reassignment/release breaks the equality by design). Float/cursor logic derives from these Contact-field predicates at build/resume — NOT from Redis. Resume float order = fresh → repeat → rest; **cursor excludes repeats** (like fresh — else a high-id repeat inflates the keyset and skips unvisited normal range) | batch_service.py |
| 5 | **List render**: position numbers → badge. The SINGLE Redis render artifact is a per-batch **id→badge map** (supersedes the `save_batch_ad_fresh` id-set — render works from ids+states and can't see Contact rows), built at build/resume where Contact rows ARE in hand, saved atomically with the batch; render falls back to `CALL_ICON` for any id missing from the map. Constants `CALL_ICON="📞"`, `REPEAT_ICON="🔁"` join `TELEGRAM_ICON`/`WHATSAPP_ICON` in `libs/templates/channel_icons.py`; ONE pure helper `lead_badge(source, program_type, *, repeat)` (program emoji keyed by the WA1 `program_type` Literal) used by list AND card — no per-surface duplicates. Coordination: WA1 Plan builds the badge-map plumbing for 💬+🥚|🤰 (hand-off carries the note); WA2 adds 📞 default + 🔁 | render_batch.py, redis_session.py, channel_icons.py |
| 6 | Contact model (`libs/models/contact.py`): add `ad_repeat_assigned_at` — the ONLY new field (`name`, `assigned_at`, `program_type`, `ad_first_called_at` already exposed — verified) | libs/models/contact.py |
| 7 | **No-form scheduler**: one `ScheduledJob` in `scheduled_jobs.py` (CronTrigger 10:00, engine already Tashkent-tz) → service in `apps/ad_whatsapp/`: pick wa_ids with inbound messages, first message **before today** (Tashkent, date passed in from `business_today()` — testable), NO `submitted` attempt, NO linked contact; Python-filter `parse_uz_phone(wa_id)`; per candidate: `IntakeService.submit(channel=WA, name=profile_name_as_is, age=None, phone_e164=wa_id, has_ad=True)` → set `program_type` → link `contact_id` on her `whatsapp_messages` rows (the idempotency guard; submit's phone-dedup is the second net). Foreign candidates are counted + logged, never submitted | scheduled_jobs.py, apps/ad_whatsapp services+repo |
| 8 | **Form after обзвон entry**: reuse the WA1 edit-gate path unchanged — the wa_id session already resolves to the linked contact, so a later submit UPDATEs name/age/phones (latest wins) until `card_first_opened_at`, then sends «уже в работе». WA2 adds: the by-wa_id link (item 7) guarantees no duplicate contact even when the form number ≠ wa_id; tests cover the scheduler-created variant | apps/ad_whatsapp (tests; path is WA1's) |
| 9 | **Logging**: `noform_sweep_started/completed` (created / already_linked / foreign_pending counts), repeat offers visible via existing `ad_priority_picked` + a `repeat=<n>` field; events registry updated | services, docs logging-events |
| 10 | **Tests + spec sync**: SQL unit (repeat branch: eligibility, 1-day timing, one-shot consume — incl. no re-offer on a same-day second build, fresh-before-repeat order, non-pool manager never gets repeats, SKIP LOCKED race); batch service (float order, cursor exclusion, Redis sets, release-burns-replay edge); render grid (all **9** badge shapes: 📞 · 📞📣 · 📞💬🥚|🤰|— · 🔁📣 · 🔁💬🥚|🤰|—, UZ branch); scheduler (window, idempotent re-run, catch-up, UZ filter, foreign counter, 100-char name clamp); edit-gate-after-scheduler; E2E happy (no-form → 10:00 job → list 📞💬🥚 → недозвон → next day 🔁💬🥚 → general queue) + failure path. System spec (обзвон + ad_whatsapp), manager skill (managers will ask what 🔁/📞 mean), and a timezone.md-table check (row covering scheduled jobs — add if missing) — final Execute task | tests, docs, ai/surfaces |

## 4. Detail

### 4.1 Repeat branch (SQL, migration 019)
Eligibility (added as an OR-branch inside `assign_priority_batch`, active only when
`p_repeat_dispositions IS NOT NULL`):
```
source = ANY(p_sources)
AND ad_first_called_at IS NOT NULL          -- already called (first touch happened)
AND ad_repeat_assigned_at IS NULL           -- replay not yet consumed
AND disposition = ANY(p_repeat_dispositions) -- the 4 недозвон dispositions
AND disposition_at < now() - interval '1 day'
```
plus the existing finalized-events `NOT EXISTS`. The fresh branch keeps its
`assigned_to IS NULL` guard; the repeat branch does NOT gate on `assigned_to` (после итога the row
keeps the old manager id but `status='called'` — same reassignment semantics as `assign_batch`).
`ORDER BY (ad_first_called_at IS NULL) DESC, id DESC` — fresh first, newest first within each
group. The UPDATE stamps `ad_repeat_assigned_at` for repeat rows in the same statement, so
`ad_repeat_assigned_at == assigned_at` (transaction-stable `now()`), which is exactly the
"this assignment IS the replay" predicate Python uses. Consumed-on-assignment ⇒ leftover repeats
(more than fit into 10) stay eligible for the next build; nothing burns while waiting.
`assign_batch` (general queue), 1/3/30-day ageing, hot/warm, blocked — untouched.

### 4.2 Batch build / resume invariants
- Build: priority step (fresh+repeat, cap 10, pool managers only) → normal keyset fill to exactly
  10. Cursor semantics unchanged (max id of the NORMAL portion only).
- Resume: float order fresh → repeat → rest; top-up; render cap 10 (pocket overflow reshuffles
  next list — unchanged); cursor from REST only (repeats excluded — see §3 row 4 rationale).
- Redis session: the id→badge map (§3 row 5) is saved atomically with the batch (a stale map would
  mis-badge the next batch — same reasoning that today couples `save_batch` with
  `save_batch_ad_fresh`).
- «Новый список» is still blocked until every rendered contact has an итог, so a rendered repeat
  can't be silently dropped by the manager.
- **Release burns the replay — accepted edge (one class, two triggers):** any
  `release_assigned` on an assigned-but-uncalled repeat (a) manager deactivation, or (b) the
  repeat was trimmed below the render cap of 10 by direct-assigned fresh overflow and «Новый
  список» released the unrendered pocket — sets `status='new'` with the replay already consumed.
  She is NOT lost: `status='new'` sorts FIRST in `assign_batch`, so the general queue picks her up
  quickly. Rare, mild, no extra branch; covered by a test.

### 4.3 Icons (final grid)
| Lead | Button |
|---|---|
| ordinary | 📞 |
| fresh TG ad | 📞📣 |
| fresh WA ad | 📞💬🥚 / 📞💬🤰 / 📞💬 (no program) |
| repeat (any ad) | 🔁📣 / 🔁💬🥚 / 🔁💬🤰 / 🔁💬 |
One helper builds the string; card render reuses it (WA1's card badge = same helper without the
📞/🔁 prefix). Buttons stay ≤3 emoji; colours (`button_style`) and the processed-counter are
untouched. Profile-name display on the card is HTML-escaped at the embedding boundary (name is
user-controlled text; card renders with parse_mode HTML — verify escape helper at Plan).

### 4.4 No-form scheduler
Window rule: `first_inbound_date(Tashkent) < business_today()` — «вчера и раньше», so a
morning-of writer is left to WA1's ~3h reminder and picked up tomorrow if still silent. The job is
idempotent and self-catching-up: candidates are "no linked contact yet", not "yesterday exactly";
a missed/failed run is fully absorbed by the next one (`misfire_grace_time` default + `coalesce`
already in the engine). Profile name comes from the latest inbound message's `contacts[].profile.name`
(raw payload already stored by WA1); program from the WA1 Redis `{wa_id→program}` with fallback to
the first message's referral payload in `whatsapp_messages` (durable). The shared name/age form
validator is deliberately NOT applied to profile names (not form input; stored as-is, escaped on
render) — with ONE clamp: `contacts.name` carries a `CHECK ≤100 chars` (001 schema), so the
profile name is truncated to 100 chars before the write (else the whole submit transaction
fails). After submit the service writes `program_type` via the EXISTING
`call_bot.set_program_type` RPC (SQL-level reuse — potential's repo calls the same function; no
cross-project Python import) and back-links `contact_id` onto the wa_id's message rows — the
durable wa_id↔contact thread WA-chat will also use. Per-outcome semantics: `created` /
`refreshed` → program written; `already_assigned` (in-work) → source only, program untouched
(mirrors the service's own in-work rule). ⚠️ Constraint on WA1's schema (flag to WA1 Plan via
hand-off): `whatsapp_messages.contact_id` must stay a SOFT link — no `ON DELETE SET NULL` /
`CASCADE` — else a trashed contact would null the link and the woman re-enters the scheduler
next morning.
Existing-contact collisions (her wa_id number already lives in обзвон from the cold base):
`IntakeService.submit` dedup handles it exactly like a Telegram re-application (in-work → source
only; obzvon-stage → refresh to ad pool; archived → new заявка) — no new logic; the link still gets
written so she leaves the candidate set.

### 4.5 «Написать» collection (foreign)
Criterion (documented + one repo query, consumed by WA-chat later): wa_id fails `parse_uz_phone`
AND no `submitted` attempt → (wa_id, profile name, program via referral→`source_id→program` map,
first message date). No new table — `whatsapp_messages` already holds every field durably keyed by
wa_id. The daily job logs `foreign_pending=<count>` so volume is visible before WA-chat ships.

## 5. Grill (pre-mortem / red-team)
- **Repeats crowd out fresh leads** → fresh-first ORDER; repeats only fill the remainder; general
  queue still catches everything at 3 d. Accepted.
- **24h-interval vs business day**: called 18:00 → replay eligible 18:00 next day, i.e. shows in
  the NEXT list rebuild, not necessarily the 10:00 one. Owner's «через день» is satisfied; keeping
  plain `now()` intervals matches every existing recycle predicate (no TZ math in SQL). Accepted.
- **Deploy order / rollback**: new SQL param has `DEFAULT NULL` ⇒ old image's 3-arg call runs with
  the repeat branch off (016 precedent); new image + old SQL fails loudly at first build (same
  class as 016 — migration runs first at startup, per `run_migrations` boot order).
- **Cursor skip via floated repeat** — found during design (§3 row 4); fixed by excluding repeats
  from the resume cursor exactly like fresh ads.
- **Redis badge map lost** (restart between build and render) → render falls back to 📞 for ids
  missing from the map; no crash, self-heals on next rebuild.
- **Garbage profile name** («Gul🌸», RTL, 200 chars, HTML) → stored as-is (owner decision),
  escaped at render, no validator (it's not form input). Empty profile name → NULL name (card
  already renders nameless contacts — manually-added path).
- **Scheduler double-run / crash mid-run** → per-candidate link written in the same flow as
  submit; re-run skips linked wa_ids; submit phone-dedup is the second net. At-most-one contact
  per woman.
- **Race: she submits the form at 10:00 while the job runs** → both paths funnel through
  `IntakeService.submit`'s advisory lock + phone dedup; the form path then updates fields (latest
  wins). No duplicate.
- **wamid replay / Meta at-least-once** — unchanged WA1 territory; the scheduler reads derived
  state only.
- **Release of an assigned-but-uncalled repeat** (manager deactivated, or repeat trimmed below the
  render cap and released by «Новый список») → general queue with replay consumed; `status='new'`
  sorts first there, so she is picked up quickly — accepted, documented in §4.2, test in §3 row 10.
- **Profile name longer than the `contacts.name` CHECK (≤100)** → clamp before write, else the
  submit transaction fails and the candidate would retry daily while erroring — clamp + test.

## 6. Self-review
Two passes. Second (fresh-eyes, against code) added: the 100-char name clamp (`contacts.name`
CHECK would fail the submit txn); the generalized release-burns-replay edge (deactivation + render-
cap trim, both accepted + tested); the "replay may fire after a later general-queue недозвон"
clarification (≤1 replay ever still holds — marker never resets); `set_program_type` RPC reuse with
per-outcome semantics; the soft-link constraint on `whatsapp_messages.contact_id` (flag to WA1
Plan); resolved the Contact-model question (only `ad_repeat_assigned_at` is new — verified); badge
shape count corrected to 9. First pass: added the resume-cursor exclusion for repeats (was a real keyset-skip bug);
pinned the repeat-disposition set to the existing `STREAK_DISPOSITIONS` frozenset instead of a new
list (DRY; `not_talked`/`no_audio` stay out — she answered); confirmed `apply_disposition` keeps
`assigned_to` ⇒ repeat branch must not gate on it; confirmed `move_to_trash` explicit column list ⇒
no trash mirror needed; confirmed scheduler engine is already Tashkent-tz with error-topic listener
(zero new infra). Reuse verified against real code: `assign_priority_batch` (mig 010) /
`assign_batch` (mig 016) / `BatchService` / `render_batch` / `STREAK_DISPOSITIONS` /
`libs/scheduler` + `scheduled_jobs.py` / `IntakeService.submit` (accepts `name=None`, `age=None`;
dedup + advisory lock) / `channel_icons.py` / WA1 artifacts (`whatsapp_messages`,
`card_first_opened_at`, `source_id→program`, program-type Literal extraction).

## 7. Out of scope
«Написать» UI + actually writing to anyone (WA-chat) · changing `not_talked`/`no_audio` or any
general-queue timing · potential escalation · identity layer · AWS→Hetzner · WA3/WA4.
