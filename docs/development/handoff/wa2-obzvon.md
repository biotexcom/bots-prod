# Hand-off — WA2 (обзвон for WhatsApp leads)

**Backlog row:** `docs/development/backlog.md` → WhatsApp intake → "WA2".
**Design:** `docs/development/plans/2026-07-02-wa2-obzvon-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet
**Session order (owner-locked HYBRID, 2026-07-02):** next session = **WA1 Plan** (hand-off
`whatsapp-intake.md`) → WA1 Execute → THEN this phase's Plan → Execute. Do NOT start WA2 Plan
before WA1 Execute is done — WA2 builds on WA1 artifacts (`whatsapp_messages`,
`card_first_opened_at`, `source_id→program`, `apps/ad_whatsapp/`, badge-map plumbing).

## Checklist
- [x] Design · commit `efe5a432`
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Every WhatsApp ad lead ends in a call or an explicit write-later mark: (1) 🔁 one-shot next-day
priority replay for ALL not-reached ad leads (TG + WA); (2) list buttons numbers→icons
(📞 / 📞📣 / 📞💬🥚|🤰 / 🔁…); (3) daily 10:00 Tashkent scheduler turns Uzbek-wa_id-no-form women
into обзвон leads (profile name as-is, age empty); (4) foreign no-form women = collect-only query
for WA-chat. Non-ad обзвон behaviour changes ZERO.

## LOCKED decisions
- 🔁 replay: ALL ad sources, the 4 `STREAK_DISPOSITIONS`, ≥1 day, ONE replay per lead lifetime,
  consumed on assignment (`ad_repeat_assigned_at == assigned_at` predicate), fresh-before-repeat.
  `not_talked`/`no_audio` NOT replayed — owner locked.
- Icon grid + 🔁-replaces-📞 (≤3 emoji/button); fallback if real device clips: drop 📞 from
  combined badges — owner locked.
- No-form name = WhatsApp profile name AS-IS, no «без анкеты» marker, age empty — owner locked.
- «Написать» = variant A: NO UI, query over `whatsapp_messages` + daily `foreign_pending` log —
  owner locked.
- Scheduler: 10:00 Tashkent, «вчера и раньше», `IntakeService.submit(has_ad=True)`, form-after
  updates gated by first card open (WA1 gate) — owner locked.
- Release-burns-replay (deactivation + render-cap trim) accepted as-is — owner locked.

## SCOPE of next step (WA2 Plan — AFTER WA1 Execute)
Design §3 rows 1–10: migration 019 (column + `assign_priority_batch` v2 DROP+CREATE), repo param
from `STREAK_DISPOSITIONS`, BatchService predicates/float/cursor, badge map + `lead_badge` helper +
icon constants, Contact model field, scheduler job + ad_whatsapp service/repo, logging events,
tests incl. E2E. Plan-level opens (tagged in design): partial-index shape · card-name HTML-escape
helper · exact file/method names · timezone.md table row for scheduled jobs.

## READ-FIRST
1. `docs/development/plans/2026-07-02-wa2-obzvon-design.md` — the spec (exact SQL predicate §4.1,
   invariants §4.2, per-outcome scheduler semantics §4.4).
2. `docs/development/plans/2026-07-01-whatsapp-intake-design.md` — WA1 foundation (esp. §4.6 gate,
   §3 items 9/11/13).
3. `apps/call_bot/services/batch_service.py` + mig `010`/`016` — the machinery being extended.
4. `scheduled_jobs.py` + `libs/scheduler/scheduler.py` — the job registry pattern to copy.

## GOTCHAS
- **Resume cursor MUST exclude repeats** (like fresh) — else a high-id floated repeat inflates the
  keyset and silently skips unvisited normal range. Found at Design; test it.
- Repeat SQL branch must NOT gate on `assigned_to` (`apply_disposition` keeps the old manager id);
  fresh branch keeps its `assigned_to IS NULL`.
- `contacts.name` CHECK ≤100 — clamp the profile name or the whole submit txn fails and the
  candidate errors daily.
- The Redis render artifact is ONE id→badge map (supersedes `save_batch_ad_fresh` set) — do not
  keep two parallel mechanisms.
- `whatsapp_messages.contact_id` must stay a SOFT link (no ON DELETE action) — trashed contact
  must NOT null it, else she re-enters the scheduler (note also added to WA1 hand-off).
- Program write = existing `call_bot.set_program_type` RPC (SQL-level reuse, no cross-project
  import); created/refreshed → write, already_assigned → skip.
- Deploy order safe by `DEFAULT NULL` on the new SQL param (016 precedent); dispositions pass to
  SQL as English snake_case values (verified — the earlier "Russian enums" review finding refuted).
- 24h interval, not business-day: a replay may surface in a later rebuild than the 10:00 list —
  owner-accepted; do not "fix" to Tashkent dates in SQL.
- Scheduler idempotency = contact_id back-link (primary) + submit phone-dedup (secondary); the
  10:00 form-submit race is covered by the intake advisory lock.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/<date>-wa2-obzvon-plan.md`. ONLY after WA1
Execute (see session order above); if you are reading this and WA1 is not executed yet, switch to
`whatsapp-intake.md`.

## OUT of scope
«Написать» UI / sending WhatsApp messages (WA-chat) · `not_talked`/`no_audio` or general-queue
timing changes · potential escalation · identity layer · WA3/WA4 · AWS→Hetzner.

## NOT DONE / residual (mandatory)
- Design only — Plan BLOCKED on WA1 Execute (owner-locked session order); nothing built. Do NOT start
  WA2 Plan until `whatsapp-intake` (WA1) is executed — WA2 builds on its artifacts.
- Plan-level opens still unresolved (design-tagged): partial-index shape · card-name HTML-escape
  helper · exact file/method names · timezone.md row for scheduled jobs.
