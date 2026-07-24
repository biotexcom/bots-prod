# Ledger — conveyor-2-fix · Design session (2026-07-24)

Stage: Design over the acceptance fix ledger `others/acceptance/conveyor-2/conveyor-2-fix.md`
→ deliverable `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (5 phases).

## Step ledger
- [x] Step 1: DONE — Triage: NON-TRIVIAL (umbrella over ~47 owner-decided code findings;
  the core design decision is the phase slicing) → full chain ran. look-back: re-checked
  the trivial-path temptation — the ledger's per-finding decisions exist, but slicing,
  standards, belts and reconciliation are real design decisions; full chain was right.
- [x] Step 2: DONE — Appetite: one Design session; Discover capped to hand-reading the
  campaign's own artifacts (no web fan-out). look-back: the cap held — zero agents, no
  balloon; nothing under-researched surfaced later in the session.
- [x] Step 3: DONE — Discover, all by hand in main context: fix ledger read IN FULL
  (1922 lines, 3 pages) · Conveyor-5 case bank IN FULL (513 lines) ·
  `libs/llm/hooks/claim_guard.py` IN FULL · all 4 dry card shards · backlog IN FULL ·
  spot-verifications at source: `md_to_telegram_html` exists (`markdown_html.py:57`),
  GroupSender handles ONLY RetryAfter (`group_sender.py:496-510`), speaker-map validation
  precedent (`mcp_tools*.py` grep). External-dependency checks: NO fact taken from memory —
  every Telegram-API fact reused from the campaign's live probes recorded in the ledger
  itself («ПРОБЫ 1–7» Test Lab msg 528–554: album+button impossibility, caption-on-last,
  video-as-document; Bot API 10.2 service-message deletion agent check in F2-61); no new
  spike needed — the failures are live-reproduced campaign artifacts. Research plan (zero
  web agents + rationale) shown to the owner in chat BEFORE proceeding; approved by
  proceeding to the slicing fork. Reuse gate: `dry` skill invoked, all card shards read,
  probe run + report pasted (`## New components/concepts`; full output archived at
  `others/acceptance/conveyor-2/reuse-probe-2026-07-24.txt`). Reuse verdict: extend
  `libs.llm.hooks.claim_guard` / `libs.telegram.group_sender` / `libs.telegram.media_albums`
  / `libs.telegram.board_card` / `libs.flows.observer_proposals`, wire existing
  `md_to_telegram_html`; build new ONLY the transient-retry layer + idempotent-posting
  helper (no catalog neighbour). look-back: I did NOT re-read every affected app module in
  full — deliberately: per-finding diagnoses in the ledger carry file:line evidence from
  the live campaign, and each phase's Plan re-reads its own area in full; the three
  load-bearing shared-code facts were verified at source. Miss risk accepted and named.
- [x] Step 4: DONE — Define: doc §1 (context, 4 owner drivers, success criteria, out of
  scope). look-back: drivers map 1:1 to the owner's four spoken asks — nothing invented.
- [x] Step 5: DONE — Clarify, one question per message in owner chat: slicing granularity
  (2/4/5/6 → owner chose 5) · design mode (one design for all phases — approved) · F2-29
  watchman window (owner: «да» to 10 min) · belts-everywhere + escalation contract
  (retry-then-ONE-page — owner confirmed «верно») · three approval riders (R1/R2/R3,
  doc §4.7). look-back: the F2-29 «N minutes» was the only unnamed owner constant found by
  the fresh-eyes pass; his «что за фоновая отправка?» proved the re-explain-first habit is
  load-bearing.
- [x] Step 6: DONE — Brainstorm ran live in owner chat: the option space was
  one-dimensional (phase granularity: 2/4/5/6 + the mode fork one-design-vs-per-phase);
  options presented with costs, owner decided. `superpowers:brainstorming` not separately
  invoked — its solution-options + approval discipline happened in the dialog itself.
  look-back: honest — a ritual skill pass would have re-generated the same forks; the
  merge argument (F2-68 rewrites F2-65 parts) came from the ledger, not from more options.
- [x] Step 7: DONE — Decide: no weighted matrix (one-dominant-dimension call, owner decided
  directly); reason recorded in doc §2. look-back: matrix criteria would all have proxied
  «risk vs overhead» — nothing lost.
- [x] Step 8: DONE — Grill: `pre-mortem` skill invoked in design-grill mode (I/O ritual
  skipped per dev-design §8); 10 failure causes + mitigations in doc §5; two materially
  changed the design (retry co-designed with the idempotency memory — no double-sent
  confirm screens; F2-59 belt moved from Stop-hook to the MCP-tool boundary where args are
  visible). Inversion + prerequisite feasibility recorded (only owner setup:
  `can_delete_messages` in 3 groups). look-back: the grill caught my own §4.1 wording
  overreach on send-retry; evidence (all four 2026-07-22 failures were edit-class) is now
  in the doc.
- [x] Step 9: DONE — doc written at
  `docs/development/plans/2026-07-24-conveyor-2-fix-design.md`: numbered sections, §3
  overview table presented to the owner in chat BEFORE detailing («чего не хватает?»),
  every ledger entry dispositioned (phases 1–5 / polygon / closed / deploy-note), standards
  table §4.0, reconciliation table §4.6, owner riders §4.7, brain-text protocol §4.8. No
  new packages proposed beyond named libs modules; no folder scaffolded (Design proposes
  only). Spec drafting: fix phases sync EXISTING specs (named per phase); brain texts go to
  the case bank per the standing polygon rule — no new brain drafted here by design.
  look-back: after the owner's «всё чётко?» question a second fresh pass found + fixed the
  send-retry wording and surfaced the N-minutes question — the pass earned its keep.
- [x] Step 10: DONE — Self-review recorded in doc §6 (duplication / contradictions /
  ambiguity / scope / edge cases / unproven assumptions — all checked, evidence cited).
  look-back: the bare-Cyrillic sweep before commit caught ~25 English-only violations in
  my own prose (fixed); ledger-anchor IDs (F2-55-доп-2 etc.) kept verbatim as grep targets.
- [x] Step 11: DONE — owner approval received («утверждаю», with riders R1–R3 folded into
  §4.7); this ledger written + staged; hand-off `docs/development/handoff/conveyor-2-fix.md`
  created (NEXT: Plan for fix-1); backlog: 5 phase rows added to the medtrack section +
  F2-23 deploy-order line in the Pre-big-bang-deploy block; committed (pre-authorized).
  look-back: hand-off hash rule honored — design commit first, hash into the checklist,
  then the hand-off commit.

## Session findings (chat report is the owner channel)
- selfheal observations journaled this session: **0** (honest zero — no estate defect
  tripped; the design work consumed existing, correct instructions).
