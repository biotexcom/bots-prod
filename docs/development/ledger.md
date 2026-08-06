# Ledger — lab-acceptance-queue · DESIGN (2026-08-06, reopened phase)

Session model **Fable 5** — matches the stage table (`agent-models.md`: Design of a NEW system
= Fable + ultracode); noted to the owner in chat that no ultracode confirmation was visible.
Owner reopened the phase at Design (the hand-off's `NEXT: Execute` was stale): ONE design now
covers the WHOLE backlog row — nine remaining fixes + the two-rooms concept + the tg_rooms MCP.

## Step ledger

- [x] Step 1 (Triage): DONE — NON-TRIVIAL, full chain. Nine fixes across two apps + a
  room-mirroring concept + an MTProto userbot/MCP is the opposite of a one-way obvious change.
  look-back: re-checked whether any single fix alone was trivial — several are, but the owner
  ordered ONE design for the row, so the triage binds the row, not the fix.
- [x] Step 2 (Appetite): DONE — one session. The concept half's research/decisions already
  existed (approved design `653ab36cd`, plan `635e7f0ef`, reconcile `f244feba3`); the budget
  went to reading everything in full and folding, not to re-research.
  look-back: the risk was under-budgeting the FIXES half; it held because the queue carries
  per-fix file:line evidence verified live 2026-08-04/05.
- [x] Step 3 (Discover): DONE — local, by hand, no research agents (owner's standing
  no-fan-out discipline for this phase, queue §15 (5a)(iv); every external question was already
  answered at source). READ IN FULL: the queue (258 lines, §1–§16) · the cancelled design (377
  lines) · the cancelled plan part 1 §0–§6 + T0/T1–T4 + the appended T0 reconcile · part 2's
  task map · the prior hand-off. Re-verified at source THIS session (command + file:line):
  `db/migrate.py:21-30` namespace order call_bot→potential→lab→conduit→doctor (the owner's
  flagged defect) · `brain_reply_send.py:166,175` raw send sites · pending-identity render
  pair (`main_card.py:96`, `sub_track_b_menu.py:99`) + `compute_pending_identity`
  (`fold.py:140,224`) · `soft_age_warning` non-UI consumers (`mcp_producer_tools.py:455`,
  `advisor_context.py:411`) · ladder + `_LIMIT` (`identity_search.py:186,25`) ·
  `reason_important` gate (`track_b_analyses_line.py:51-52`) · `_edit_board_card` ×4
  (`send_service.py:258,283,458,528`) · `_sync_card` (`lab_intake_service.py:2018`) ·
  `board_service._post:212-226` · 📅 glyph sites · aiogram pin `>=3.29.1`
  (`pyproject.toml:11`). External-dependency checks: NO new external fact was introduced;
  every carried fact cites its verified source — PyroTGFork 2.2.24/yanks + Hydrogram staleness
  + toggleForum users-only + setChatPermissions/member-tags (queue §15–§16, verified at source
  2026-08-05 with URLs in the queue) · aiogram field sets, `SetChatMemberTag`,
  `allowed_updates` REPLACE semantics, google-genai surface (cancelled plan §2 ledger,
  2026-08-06, `635e7f0ef`). The design orders the Plan to re-verify aiogram 3.30 + PyroTGFork
  LIVE before pinning (the queue's own snapshot rule). Spike: none run — the one load-bearing
  unproven behaviour (rich-message edit survivability) is DESIGNED as the phase-4 blocking
  probe per the owner's «verify BEFORE building» ruling (queue §10); it needs a live dev chat,
  not a design-session read. Reuse: `dry` invoked; probe run
  (`tooling.dry.probe.reuse_probe`, 15 concepts) and pasted under `## New
  components/concepts`; `Reuse verdict:` line in §2.3 — compose 11 catalog components + build
  new (no catalog neighbour: rooms/mirror/userbot/MCP + two feature-local rich builders).
  look-back: I almost carried «migrations 027/028/029, call_bot» from the plan's C1 — the T0
  reconcile's D2 had already corrected two of the three paths (conduit/012, lab/012); reading
  the APPENDED reconcile block, not just the plan body, is what caught it.
- [x] Step 4 (Define): DONE — design §1 (context · drivers · success criteria · out of scope),
  MADR shape. look-back: the fix half and concept half share drivers (code owns mechanics,
  both copies tell one truth) — stating them once exposed that №7 and row 20 are one rule.
- [x] Step 5 (Clarify): DONE — nothing left to ask: the owner's reopening message pre-answered
  scope, order, split policy, Uzbek policy, namespace trap, and deferred the two credential
  questions to the END of the design (asked in the session report, not before). No
  AskUserQuestion used — every candidate question was already decided in the queue.
  look-back: checked the queue's own «open for Design» list (§11 fix shape) — all three items
  (RU-manager room, 48 h ceiling, deleted-reply shape) were settled in the approved design and
  are carried in §2.3/§4.6.
- [skip] Step 6 (Brainstorm): SKIPPED — the concept half's options were generated and decided
  in the APPROVED design (`653ab36cd`, owner «да» 2026-08-06); re-brainstorming would
  re-litigate approved decisions. The fixes half's WHAT is owner-ruled per fix in the queue;
  the residual open calls were two-option calls, decided in §2.2 with reasons.
  look-back: verified each §2.2 call really had ≤2 live options (fallback: none-vs-dual;
  helpers: shared-vs-local; probe: gate-vs-skip) — none warranted an options workshop.
- [skip] Step 7 (Decide/matrix): SKIPPED — no decision had ≥3 options AND ≥4 criteria; every
  call is stated with its dominant reason (dev-design §7 short path).
  look-back: the translation-engine choice looks matrix-worthy but was decided (and
  owner-approved) in the cancelled design; carried, not re-scored.
- [x] Step 8 (Grill): DONE — design §5: 17 risks (pre-mortem framing + red-team + inversion +
  prerequisite feasibility), each mitigate/accept/defer. New fix-half risks: old clients,
  edit-survivability gate, bump ripples, №5 brain-coverage widening, sweep-miss (cured by the
  drift-lock, not the enumeration), fixes→concept seam churn.
  look-back: inversion caught the subtlest one — trusting the 2026-08-05 library snapshot at
  Plan; the design now orders a live re-check before the dependency line is written.
- [x] Step 9 (Write): DONE — `docs/development/plans/2026-08-06-lab-acceptance-queue-design.md`:
  §1 problem · §2 decisions (2.1 seven phases; 2.2 fix calls; 2.3 carried+corrected concept
  calls; Reuse verdict) · probe section · §3 numbered 25-row overview mapped to phases · §4
  detail per phase · §5 grill · §6 self-review · §7 out of scope. The three cancelled files
  deleted in the same commit (readable at `653ab36cd`/`635e7f0ef`/`f244feba3`).
  citation-sweep: `2026-08-06-lab-two-rooms-design.md` + `-plan.md` + `-part2-plan.md` +
  `handoff/lab-two-rooms.md` greped across docs/ .claude/ ai/ apps/ libs/ → hits ONLY in
  `docs/development/backlog.md` (row rewritten → new design + new hand-off, 0 hits remain),
  `docs/development/handoff/lab-two-rooms.md` (itself deleted, replaced by
  `lab-acceptance-queue.md`), and the new design + this ledger, where the names appear
  deliberately as sha-anchored archive pointers, never as live citations.
  look-back: kept phases 5–7 aligned to the cancelled plan's S0–S6 on purpose, so the next
  Plan lifts 33 recorded task bodies instead of re-deriving them.
- [x] Step 10 (Self-review): DONE — design §6; two inline fixes recorded (№2's fold deletion
  made conditional on a Plan re-grep; №7's seam made render-agnostic so №10 does not rewrite
  it). look-back: swept for fix↔concept contradictions specifically — the known ones (seam
  churn, №7→row 20) are stated in both places they bind.
- [x] Step 11 (Finish): DONE — this ledger · owner-ordered repair shipped
  (queue phrase `af907bd2f`, selfheal repair 644) · hand-off recreated as
  `docs/development/handoff/lab-acceptance-queue.md` (old `lab-two-rooms.md` deleted — same
  phase, new stem per the design slug) · backlog row re-aimed (NEXT: Plan) · design presented
  to the owner in the session report with the two deferred questions (service numbers + api
  pairs) — approval is HIS word; the checklist marks it awaited.
  look-back: commit order kept honest — work commit first, its hash into the hand-off
  checklist, hand-off commit second.
