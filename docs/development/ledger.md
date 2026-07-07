# Ledger — obzvon-1 Design (2026-07-07)

Design of phase **Обзвон-1** (seed parts A+E+G). Deliverable:
`docs/development/plans/2026-07-07-obzvon-1-design.md`. No code changed this session.
The prior ledger (Конвейер-1-fix-2 Execute) is recoverable from `git log`.

## Step ledger
- [x] Step 1: DONE — Triage: NON-TRIVIAL (multi-file card/disposition redesign), well-seeded.
- [x] Step 2: DONE — Appetite: a few hours; owner decisions closed in seed → work = verify + formalize.
- [x] Step 3: DONE — Discover: NO external dependency (no LLM / migration / external API) → no web research and no spike needed; every angle was the local-codebase read. Read IN FULL: `contact_card.py`, `call_end.py`, `render_card.py`, `call_state_view.py`, `enums.py` (call_bot + libs), `templates/disposition.py`, `handlers/disposition.py`, `disposition_service.py`, `render_flags.py`, `handlers/card.py`, `callbacks.py`, `card_data.py`, `call_state.py`, `redis_call_state.py`, `handlers/__init__.py`, `tests/.../test_render_disposition.py`, `docs/system/apps/call/disposition.md`. Verified against code: `parse_mode=HTML` bot default (`infra.py:93`, `edit_message.py:31`); Redis-blob restart-safety (`redis_call_state.py:54-81`, rebuilt each render via `get_state`/`get_batch_states`); the sole emitter of `action="disposition"` is `build_disposition_keyboard`; callback ≤64-byte budget for `disp_ask`; `libs/flows/preconfirm.py` is an aiogram-FSM flow (rejected — trainee is callback-only).
- [x] Step 4: DONE — Define: design §1 (context, drivers D1–D6, success criteria, out-of-scope).
- [x] Step 5: DONE — Clarify: seed closed all owner questions; the one real fork (confirm mechanism) was resolved WITH the owner this session → blob-pending.
- [x] Step 6: DONE — Brainstorm: 3 confirm options enumerated (round-trip / blob / new-key-or-FSM) — §2.4.
- [x] Step 7: DONE — Decide: §2.4 driver matrix → Option B (pending итог on `ContactState` blob); slices A/E/F single-approach with stated reasons.
- [x] Step 8: DONE — Grill: §5 pre-mortem + red-team + inversion + prerequisite feasibility (duplicate/late webhook, stale cached keyboard, corrupt blob, pipeline итог, show_call/streak drift).
- [x] Step 9: DONE — Wrote `docs/development/plans/2026-07-07-obzvon-1-design.md`.
- [x] Step 10: DONE — Self-review (author, main context, no subagent) recorded in §6; fixed round-trip→blob-field inline while drafting.
- [x] Step 11: DONE — Owner approved the doc this session; ledger + hand-off `obzvon-1.md` (NEXT: Plan) + backlog row written; committing (pre-authorized). Seed `…-DRAFT.md` renamed to `…-archive.md` (hook-exempt frozen reference for Обзвон-2/3). citation-sweep: doomed `docs/development/plans/2026-05-05-phase-83-design.md` (deleted, superseded) grepped across docs/ .claude/ ai/ apps/ libs/ → 1 live pointer repointed (`…-archive.md:17` → obzvon-1 design §4.1–4.2); 2 hits in `docs/development/handoff/conveyor-1-fix-2.md` are narrative in the PARALLEL session's hand-off describing this deletion (not target-citations; not edited — foreign active file).
