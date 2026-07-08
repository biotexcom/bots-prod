# Hand-off — WhatsApp intake (WA1)

**NEXT: Plan** (phase WA1) — **session order per owner decision (2026-07-02, HYBRID):**
1. **WA2 Design** ← immediate next session (backlog WA2 row; seed decisions in memory
   `project_whatsapp_intake_redesign`);
2. WA1 Plan → Execute (build intake);
3. WA2 Plan → Execute (build обзвон part);
4. WA-chat / WA3 / WA4 designs LATER, on built code + real lead data (full picture stays in
   WA1 design §7 roadmap — not lost).
**Owner parallel track:** Meta/number setup runbook — DELETED from the tree (owner 2026-07-08),
archive is `git log`: `git show 0ccdf97d:docs/development/plans/2026-07-02-whatsapp-meta-setup-owner-checklist.md`.
Start Business Verification NOW — longest lead time; blocks WA1 go-live, not WA1 coding.
Design: `docs/development/plans/2026-07-01-whatsapp-intake-design.md`
Memory: `project_whatsapp_intake_redesign.md` (full decision log)

## Where we are
WA1 **Design is DONE** (owner Ruslan signed off copy + architecture block-by-block over a long
session). Replaces the deleted old W2/W3 (chakrahq passive-intake + poller — dropped). Next stage =
**Plan**. Each later phase (WA2, WA-chat, WA3, WA4, identity) gets its OWN design doc later — this
doc is WA1 only; §7 is the roadmap.

## What WA1 is (one line)
New app `apps/ad_whatsapp/` (Meta Cloud API direct): CTWA lead → Uzbek greeting + static WhatsApp
Flows form (имя/возраст/узбекский номер) → validated lead via the shipped `libs/ad_intake.IntakeService`
→ обзвон with a 💬 + program badge. Uzbek-only. No manual chat in WA1.

## Locked decisions (all in the design §2–§4)
- **Provider:** Meta Cloud API direct (not chakrahq). Owner prereqs: Business Verification, fresh
  number, display-name, populate `source_id→program` per ad.
- **Program from ad:** `referral.source_id` → `source_id→program` table → reuse existing
  `contacts.program_type` (donor/surrogate/surrogate_donor). `referral` is FIRST-message-only →
  persist `{wa_id→program, ctwa_clid}` in Redis, then send Flow; correlate submit via `flow_token`.
- **Form fields:** имя (letters+spaces 2–60), возраст (18–40), узбекский номер (`parse_uz_phone` —
  mobile+landline; foreign rejected). Prefill phone if wa_id is Uzbek. Static Flow; deep validation
  server-side on submit; latest-wins on edit.
- **Reuse:** `libs/ad_intake` (submit/dedup/round-robin/park/re-application), `libs/core/phone`.
  **Extract to `libs/`:** name/age validator, error texts (`err_name`/`err_age_not_number`/
  `age_rejected`/`err_phone`), `already_in_work` (new text, with `{имя}`), constants MIN_AGE=18/
  MAX_AGE=40 + name 2–60, `program_type` Literal, shared confirmation snippets.
- **Unify in Telegram too:** age 18→40, working hours 13–20 → **10:00–19:00 Asia/Tashkent**.
- **Phone storage:** existing `contact_phones.is_primary` (form Uzbek # = dialable) + `has_whatsapp`
  (on wa_id = WhatsApp icon); RPC `replace_contact_phones` already accepts both flags (mig 014).
- **Capture:** `whatsapp_messages` (append-only jsonb) — all messages + form attempts
  (submitted/rejected/abandoned). **Durable key = `wa_id`** (+ soft `contact_id`) → history survives
  archive/trash/resurrection.
- **Edit button:** `[Изменить данные]` = reply button; gate on **first card open by a manager**
  (single trigger, also = "handled"): before → prefilled Flow updates lead; after → «заявка уже в
  работе» message, no change.
- **Greeting:** sent ONCE (Redis greet-flag TTL 7d; after 7d she can re-enter). Webhook dedup by
  **wamid** (Meta at-least-once).
- **Abandon reminder (in WA1):** ONE universal text (no program name, RU+UZ in design §4.1) ~3h
  after Flow send if no submit; night slot defers to 10:00 Tashkent; suppressed after submit or
  age-reject; carries the form button; restart-safe state in Redis.
- **Obzvon badge:** 💬 + 🥚 donor / 🤰 surrogate. No extra filled/not smiley.
- **Migration 018:** `managers.receives_whatsapp_ad_leads`, `source_id→program` table,
  `whatsapp_messages`. No new program column.

## Final copy (RU reference; UZ authored in templates, managers verify)
In design §4.1 — Message 1 (donor/surrogate), Message 2, form + helper, confirmation (with data +
bold `*по мобильной связи*` + number-check reminder + edit button), parked variant, `already_in_work`,
age-reject terminal, error texts. All Uzbek-only in production.

## For Plan (things to verify/lock at Plan)
- Meta Flows exact mechanics: `flow_action_payload.data` prefill, `flow_token` round-trip in
  `nfm_reply.response_json`, reply-button-vs-Flow-CTA for `[Изменить данные]`, Flows field
  validation limits (confirm against Meta docs / context7).
- Webhook: HMAC `X-Hub-Signature-256`, wamid idempotency store (Redis TTL), free-window assumptions.
- Extraction repoint: `grep` every `ad_telegram` reference to the moved validator/texts/constants;
  repoint + keep Telegram green (age→40, hours→10–19 change its tests/templates).
- Mock parity: any new Telegram-API surface? (WhatsApp webhook is FastAPI, not aiogram — likely none.)
- migration 018 shape; `whatsapp_messages` indexes on (wa_id), (contact_id).
- **Persisted "first card open" marker** for the edit gate — обзвон keeps card state only in the
  manager's Redis session today; add a column (`card_first_opened_at`) or event.
- Reminder scheduling mechanism (restart-safe, Redis-backed; ~3h delay + defer-to-10:00 clamp).
- Telegram hours snippet: keep or drop the «Пн–Пт» prefix when unifying to 10:00–19:00.
- Generic greeting (program unknown) is a DRAFT in design §4.1 — owner/managers verify with the UZ copy.
- `abandoned` is DERIVED (Flow-send logged, no submit row) — not a stored status.
- **From WA2 design (2026-07-02, `2026-07-02-wa2-obzvon-design.md` §3 row 5 + §4.4) — two
  constraints WA1 Plan must build in:**
  1. Obzvon badge plumbing = a per-batch **id→badge map** in the Redis session (saved atomically
     with the batch; render falls back to plain number/📞 for missing ids) — NOT another boolean
     id-set: WA2 extends the same map with 📞-default + 🔁 badges. Badge string built by ONE pure
     helper (`lead_badge`-style) in `libs/templates/channel_icons.py`, shared list+card.
  2. `whatsapp_messages.contact_id` = SOFT link: plain nullable bigint, NO FK `ON DELETE SET
     NULL`/`CASCADE` semantics that null it when the contact is trashed — WA2's no-form scheduler
     uses "link IS NULL" as its idempotency guard; a nulled link would re-create a trashed woman.

## ⚠️ Owner — proposals
None flagged this stage. (Identity-layer and AWS→Hetzner are captured as separate future work, not
rule/skill issues.)

## NOT DONE / residual (mandatory)
- Design only — Plan / Execute / Post-work NOT started; nothing built.
- Go-LIVE (not coding) BLOCKED on the owner's Meta track: Business Verification + fresh number +
  display-name + `source_id→program` populated (runbook deleted — `git show 0ccdf97d:docs/development/plans/2026-07-02-whatsapp-meta-setup-owner-checklist.md`).
- Plan must still lock the «For Plan» list above (Meta Flows mechanics, webhook HMAC/wamid idempotency,
  extraction repoint keeping Telegram green, mig 018 shape, first-card-open marker, reminder scheduler).
