# Ledger — WhatsApp intake WA1 (Design)

## Step ledger
- [x] Step 1: DONE — Triage: NON-TRIVIAL (new app, external API, multi-phase) → full chain.
- [x] Step 2: DONE — Appetite: multi-session design pass; discovery timeboxed to targeted web + code reads.
- [x] Step 3: DONE — Discover: web research (WhatsApp Cloud API pricing/Flows/providers; CTWA `referral` fields; donor/surrogate recruitment copy; entity-resolution) + read in full `libs/ad_intake/*`, `libs/core/phone.py`, `assign_batch` (mig 016), `contact_phones` (001/014), `ad_telegram` intake validation/templates, `contacts.program_type`.
- [x] Step 4: DONE — Define: problem/drivers/success/out-of-scope in design §1.
- [x] Step 5: DONE — Clarify: extensive owner Q&A across the session (provider, form fields, program-from-ad, obzvon reuse, copy, phone/primary/whatsapp, capture, edit gate, phasing).
- [x] Step 6: DONE — Brainstorm options: Meta-direct vs chakra; static vs dynamic Flow; human-chat A(Telegram bridge)/B(chakra inbox); token-invalidation vs reply-button edit gate.
- [x] Step 7: DONE — Decide: Meta Cloud API direct; static Flows; bridge-A; reply-button edit gate; reuse `ad_intake` — reasons stated inline (2-option calls, no matrix needed).
- [x] Step 8: DONE — Grill: pre-mortem/red-team in design §5 (referral absent, foreign number, registration prereqs, ad-policy, free-window, wamid at-least-once).
- [x] Step 9: DONE — Wrote `docs/development/plans/2026-07-01-whatsapp-intake-design.md` (WA1 detailed + roadmap §7).
- [x] Step 10: DONE — Self-review (§6) against real code; verified reuse. [skip] Gemini review — SKIPPED (advisory/optional; owner iterated copy + architecture live).
- [x] Step 11: DONE — Deleted old W2/W3 (2 design files); backlog reseeded WA1–WA4 + identity; hand-off `whatsapp-intake.md` (NEXT: Plan); committing (pre-authorized).
