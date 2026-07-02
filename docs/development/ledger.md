# Ledger — WhatsApp intake WA2 (Design)

## Step ledger
- [x] Step 1: DONE — Triage: NON-TRIVIAL (scheduler + SQL branch + 3 card types + new list semantics) → full chain.
- [x] Step 2: DONE — Appetite: ~1 day, single design session; held.
- [x] Step 3: DONE — Discover: web agents deliberately NOT launched (owner confirmed the plan first — WA2 touches no external API; Meta mechanics verified in WA1). Read IN FULL: mig 010/016 (assign SQL), `batch_service.py`, `render_batch.py`, `call_state_view.py`, `batch_list.py`, `contact_repo.py`, mig 009/012/015 (`mark_called`/`move_to_trash`/`apply_disposition`), `disposition_service.py`, enums (STREAK/ANSWER sets), `libs/ad_intake/service.py` + `channel.py` + protocols, `libs/scheduler/scheduler.py` + `scheduled_jobs.py`, `channel_icons.py`, `libs/models/contact.py`, 001 schema (name CHECK).
- [x] Step 4: DONE — Define: problem/drivers/success/out-of-scope in design §1.
- [x] Step 5: DONE — Clarify: owner Q&A one-at-a-time (repeat cascade + scope TG+WA; icon grid incl. 📞-default; profile name as-is no marker; «Написать» variant A no-UI; scheduler window; card-open gate on late form).
- [skip] Step 6: SKIPPED — formal brainstorming pass: every fork was a 2-option call resolved live with the owner during Clarify (recorded in design §2); no open solution space remained.
- [skip] Step 7: SKIPPED — weighted matrix: no ≥3-option decision (noted in design §2).
- [x] Step 8: DONE — Grill: pre-mortem/red-team in design §5 (10 causes: crowd-out, 24h vs 10:00, deploy/rollback, cursor skip, Redis loss, garbage/oversize name, double-run, submit race, wamid, release-burns-replay).
- [x] Step 9: DONE — Wrote `docs/development/plans/2026-07-02-wa2-obzvon-design.md` (numbered §3 overview approved by owner before detail).
- [x] Step 10: DONE — Self-review TWO passes (2nd found: 100-char name clamp, release-trim edge, Redis artifact dedup, replay-after-general-call precision, set_program_type RPC reuse, soft-link constraint) + Gemini review ran (approved_with_comments; both findings verified against code and REFUTED — dispositions are English snake_case; «уже в работе» is WA1's `_t` template).
- [x] Step 11: DONE — Owner approved (2026-07-02); also owner-authorized edit applied: `dev-execute` §6 += free `/code-review` diff pass. Hand-off `wa2-obzvon.md` created + WA1 hand-off got 2 For-Plan notes (badge-map, soft-link) + backlog row synced + memory updated; commits pre-authorized.
