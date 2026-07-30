# Hand-off — conveyor-2-fix-3

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-3".
**Design:** `docs/development/plans/2026-07-30-conveyor-2-fix-3-design.md` (READ FIRST — the full spec).
**Plan:** — not written yet

## Checklist
- [x] Design · commit `b9fdd3cf0`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Twenty live-acceptance fixes of 2026-07-30 (items a–t): deterministic MRZ validation at read
time, the staged-code confirm (no model in the ✅ press path), a two-way instant-mirror bus,
list↔card accordion parity + date parity, the type-aware file sender, the lab-board
progress-bar redesign, General-topic lockdown, and six brain-text amendments (C32–C35 family).

## LOCKED decisions
- Item (f) mechanism = STAGED TOOL CALLS (design §2 matrix, A=460): tools validate + stage on
  the compose turn; ✅ executes staged payloads in a CODE-pinned precedence order; staging is
  OPT-IN per tool (`_stage_or_refuse` — an undeclared tool still hard-refuses); the weekday
  seatbelt reads the STAGED date, not `[[FACTS:]]` — never re-litigate toward payload-in-marker.
- Dates (owner in-session 2026-07-30): COLLECTED = collection-finished day · CANCELLED = cancel
  day · NO_SHOW = missed appointment date · ARRIVED = came day (derived from `lab_events`, no
  migration).
- No-send lab ask REFUSES until dispatched (owner in-session) — the General escape is dead.
- The lab General-DIALOG arm (general observer, `_run_general_relay`, general confirm) is
  DELETED with item (t) — owner approved this scope extension explicitly.
- `outcome_mismatch_banner` is deleted with NOTHING user-facing in its place (owner: error topic
  only; the card line is the manager's signal).
- Doctor surfaces are OUT of the mirror scope (owner: «врачей не трогай вообще»).
- One phase, no sub-phase split (fix-1..6 precedent); Plan may sequence Execute into two
  sessions.
- Brain deltas are written VERBATIM in design §4.1/4.6/4.7/4.11/4.14/4.15/4.19 — re-show them to
  the owner before Execute applies them (fix-6 precedent), do not re-draft.

## SCOPE of next step
Plan stage: read the design in full, then write the zero-context TDD plan for all 20 changes —
task sequencing (suggested spine: 4.4 sender → 4.6 staged confirm → 4.8 mirror → renders
4.9/4.10/4.12/4.17 → removals 4.2/4.5/4.18/4.19 → gates 4.3/4.14/4.16 → brain texts last as an
owner-approval batch), migrations `lab/011_drop_note_uz.sql` + `potential/005_drop_unfinished_confirms.sql`,
the per-change tests the design names, mock-parity checks for any new Telegram surface.

## READ-FIRST
1. The design doc — every §4 change carries its file:line anatomy; do not re-derive.
2. `apps/potential/mcp_producer_tools.py` — the write tools that gain stage points (4.6) and
   lose `note_uz`/`general` (4.2/4.19); `_not_confirmed:282` becomes `_stage_or_refuse`.
3. `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py::on_confirm`
   — the press handler 4.6 rewrites; note what it DELETES (outcome snapshot, FACTS cross-check,
   `unfinished_confirms` net, `confirm_turn` consumers).
4. `libs/core/mrz.py` + `libs/llm/mcp/tools/read_file.py:61-66` — the (a) seam; the validator
   exists, only the read-time wiring + auto re-read are new.
5. `apps/lab/features/dialog/handlers.py` + `runner.py` — the General arm being deleted (4.19);
   map its reachability before cutting.
6. `.claude/skills/dry/cards-libs-telegram.md` — `file_send.py` must compose
   `media_albums.input_media_for`, not copy it; the `FilePair` dry-backlog row folds in here.

## GOTCHAS
- `verify_mrz` needs the RAW MRZ line; the eye's transcription rides inside `facts.fields`
  values — reuse `passport_dates._from_mrz`'s line-scan, generalized to return the line (4.1).
- The C32 misread line is 43 chars — `verify_td3` already fails it on length; the unit fixture
  pair (43-char misread red / true 44-char green) is in case-bank §C32 verbatim.
- `LabSend.appointment_date` is NULLABLE — the (j) NO_SHOW arm needs the `closed_at` fallback.
- Multi-tool press is non-transactional BY DESIGN (same as today's CONFIRMED turn) — link may
  commit while send refuses; re-entry stages only the remainder (design 4.6 tail).
- Delivery-class tools (`ask_lab`/`deliver_to_topic`/`ask_doctor`/`deliver_to_doctor`) execute
  in a supervised BACKGROUND task post-redraw — their card line appears when the event lands and
  the 4.8 push repaints; do not make the press await the GroupSender queue.
- The mirror wrap must skip the press path's own event (`skip_push`) or the card double-renders.
- The instruction-message sweep has a PROD half at deploy — it must ride the deploy notes, not
  be forgotten (design 4.18).
- `deliver`'s native reply-to-anchor quote degrades when the background anchor has not landed
  yet (4.16) — the rebuilt-topic branch (`board_service.py:136`) is the existing precedent.
- `timezone.md` must gain rows for the new came/collected derives IN THE SAME CHANGE (its
  keep-in-sync mandate).
- Every new `waiting_*`-class state: none are added — the staged confirm reuses BrainDialogSG;
  if Plan finds otherwise, the content-filter drift-lock will demand a ContentRule.
- The 9 `note_uz` test files + `test_general_relay.py` re-shape, don't blanket-delete — some
  pin adjacent behaviour (e.g. caption budget property).

## NOT DONE / residual (mandatory)
- No Plan, no code, no tests yet — Design only; nothing verified beyond the design-level file
  reads (`pytest` not run this session — no code changed before the doc commit).
- Brain deltas not yet owner-re-approved as texts (design approval covers intent; the verbatim
  re-show happens pre-Execute per LOCKED decisions).
- The exact RU/UZ wordings for the (c) donor toast, the (t) General hint and the (r) UZ template
  pairs are AUTHORED AT PLAN (design names the slots, not the strings).
- The one-time instruction-sweep script (4.18) is sketched, not specified — Execute detail.
- selfheal journal: 0 observations this session (honest zero — no estate defect tripped).

## Self-review (mandatory)
- Fresh-eyes finding: the design's §4.6 first draft still required the 3-key `[[FACTS:]]` line
  the staged args replace — caught and fixed only at §10; the lesson (when a mechanism moves a
  contract, grep the OLD contract's every mention in the same doc) is exactly the
  decision-reversal sweep dev-design already mandates — I ran it late. Plan should re-run that
  sweep over the brain rules it touches.
- Time leak: the first reuse-probe query bundled 9 concepts and returned noise — per-concept
  focused queries found the neighbours in one pass each.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-30-conveyor-2-fix-3-plan.md`.

## OUT of scope
Doctor-surface mirroring; archive/trash/обзвон gating; conveyor-5 polygon items (bake-off,
relay-drop, latency); the per-performer question render row (own backlog row); the WAITING_*
stranded-button catch-all (pre-deploy list); the group (doctor/lab) confirm press mechanics —
already code-executed, untouched.
