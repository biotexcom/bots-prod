# Hand-off — lab-two-rooms (the two-rooms concept + tg_rooms MCP)

**Backlog row:** `docs/development/backlog.md` → «lab — acceptance queue» → the concept half of
the single row.
**Design:** `docs/development/plans/2026-08-06-lab-two-rooms-design.md` (READ FIRST — the full
spec) + its decisions source `docs/development/plans/2026-08-05-lab-acceptance-queue.md`
§11–§16 (the owner's verbatim rulings — the design cites, never restates them all).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `653ab36cd` — APPROVED by the owner 2026-08-06 («да» in chat, same
  session; covers the design incl. §2.1 Gemini translation and §2.3 room-by-link — member tags
  §16 (6) remain their own open yes/no, see NOT DONE)
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Each lab becomes TWO mirrored single-language Telegram rooms (UZ: lab workers + managers; RU:
doctor/head doctor/nurses). The bot mirrors everything both ways (messages translated via
Gemini Flash, files by file_id, replies, edits, reactions; deletions via the userbot observer);
one append-only DB feed records both rooms; the relay machinery + its belt + confirm screens +
the topic sweep die; a reschedule reuses one card+topic; Claude does exactly two things (answer
about an unaccepted file as a reply to it; one second look per file on request). The SAME phase
builds the owner-invoked `tooling/mcp/tg_rooms/` on one per-environment PyroTGFork userbot
(room bootstrap, roster tools, join-by-link approval, the 16-switch permission constant + 7
bot admin rights with drift-locks).

## LOCKED decisions
- Everything queue §11–§16 marks decided — never re-ask (the §15 (6) trap list: rights matrix
  impossible · prod-token guardrail answered · library = PyroTGFork · join-by-link).
- Design §2.1–§2.6 (this phase's own calls): Gemini 3.5 Flash translation behind
  `RoomTranslator` · rooms TABLE + FK from the feed · roster does not pin a role to a room ·
  the userbot deletes the twin itself · per-environment daemon (dev on LAB, prod on prod;
  session secrets never ride ssh) · ONE cycle phase, staged S0–S6.
- Owner approval LANDED 2026-08-06 («да»): the design as a whole, incl. Gemini translation
  (§2.1) and role-not-pinned-to-room (§2.3). Still open: member tags §16 (6) — a bare «да» to
  the design was NOT stretched to cover that build-or-skip sub-question
  (`feedback_launch_word_is_single_use` discipline); Plan carries it as a conditional task.

## SCOPE of next step
Plan the S0–S6 stages into TDD tasks over design §3's numbered changes 1–16 — migrations
`call_bot/024–026` (rooms · room_messages · room_send_surfaces), `libs/rooms/` (repo · feed ·
mirror · translator), `apps/lab/features/rooms/` wiring, access §12 rework, repaint-all-copies
seam, reschedule reuse, sweep removal, relay teardown (§13 order C→B), narrowed brain path,
daemon + `tooling/mcp/tg_rooms/`, permission constants + drift-locks, mock-server parity for
`message_reaction` + `chat_join_request`.

## READ-FIRST
1. `docs/development/plans/2026-08-06-lab-two-rooms-design.md` — the whole spec, incl. §5 grill.
2. `docs/development/plans/2026-08-05-lab-acceptance-queue.md` §11–§16 — the owner's rulings;
   §13's component fate lists (re-verify by grep at execution time, never delete by name).
3. `docs/system/apps/lab/general-board.md` + `intake.md` — the live surface being reshaped.
4. `.claude/skills/dry/cards-libs-telegram.md` + `cards-libs.md` — the composed components'
   contracts (group_sender pacing, file_send kind rules, speech composer, uzbek_latin seam).

## GOTCHAS
- **The phase must not START before fixes №1–№10 are closed** and live traffic is calm (queue
  «Order»). Plan may be written, Execute may not begin.
- `main.py::set_webhook` passes NO `allowed_updates` → setting any list REPLACES Telegram's
  default set; build it from `dp.resolve_used_update_types()` + additions and drift-lock it,
  or an unnamed update type silently kills its surface (design grill №4).
- Queue §15's fix-shape line «what it leaves is ONE question (prod-DB write path)» contradicts
  its own §5 (c2), which closes that question (ssh + fixed parameterised ops). The design's
  §2.5/§4.7 is the resolution — do not re-open from the stale line.
- Fix №7/№10 land on the ONE-room world first; this phase generalizes their repaint seam to
  N copies (`room_send_surfaces`) — build the drift-lock against N from day one (grill №6).
- `channels.updatePinnedForumTopic` on General (topic 1) is UNPROVEN — the daemon's first task
  is one live probe on a dev room; failure = cosmetic skip, never a bootstrap abort.
- The lab-dob mix-up belt survives the relay teardown but its answer seam
  (`FateHookSeams.mixup_answer` via observer proposals) must be re-wired onto the direct-post
  path — same `resolve_mixup_answer` contract (design §4.6).
- §13 (C→B) order is load-bearing: unwire lab call sites FIRST, re-run the consumer sweep,
  delete only what THEN shows zero consumers — a parallel phase can add a consumer.
- The guard's `is_bot` drop is what makes the mirror echo-proof — do not «fix» it.
- PyroTGFork pins EXACTLY `2.2.24` + its own smoke test (2.2.19/2.2.20 were yanked); re-check
  the release live before writing the dependency line (the queue's standing rule).
- Owner-supplied prerequisites at Execute start: two service numbers + two my.telegram.org api
  pairs + prod secret placement (design grill №11) — surface as 🔴 then, not before.

## NOT DONE / residual (mandatory)
- Member tags (§16 (6)) — the owner's own yes/no NOT yet given; the design builds them only on
  his yes. Plan tasks them CONDITIONALLY; ask in one line at the next live touchpoint.
- Spec drafting via harden templates (spec-template/user-template/brain-template) — NOT done:
  paper-only session, no behaviour changed; design §4 carries the draft content; templates are
  applied at Execute per the knowledge-sync gate.
- No spike ran — every unproven external bet needs the service number that only exists at
  Execute; the one unproven Telegram fact (pin-General) is tasked as the daemon's first live
  probe (design §4.7).
- The design commit lives on branch `worktree-lab-two-rooms-design` (base `97683d567`), NOT on
  master — the main checkout was claimed by live session `7d319aa8`. Merge (fast-forward
  preferred) is pending the owner's word / the claim clearing.
- Selfheal observations journaled this session: 0 (honest zero) — the one estate wrinkle found
  (the queue file's §15-vs-§5(c2) internal contradiction) lives in an EPHEMERAL cycle doc and
  is resolved by this design; recorded in GOTCHAS instead of the DB.

## Self-review (mandatory)
- MISSED, then caught: the first draft said «add message_reaction to allowed_updates» — the
  replacement semantics would have silently dropped every unnamed update type; rewritten as
  build-from-dispatcher + drift-lock (design grill №4). Actionable habit: any «add X to a
  Telegram list param» claim must state the param's replace-vs-merge semantics.
- TIME leak: reading all 11 dry card shards via one persisted Bash cat cost a re-read through
  the persisted-output file; two targeted Reads would have been cheaper. Habit: prefer Read
  with explicit paths for reference material.
- SIMPLER: the design references the queue instead of restating it — kept the doc at 373 lines
  where a restatement would have doubled it; verified no queue-closed point is re-opened.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-08-06-lab-two-rooms-plan.md`.
The design is owner-approved (2026-08-06) — Plan may run any time. Execute (not Plan) stays
gated on fixes №1–№10 closed with calm live traffic.

## OUT of scope
Fixes №1–№10 (their own execution track) · the doctor branch (untouched, owner's word) · deploy
/ transport migration · member tags without the owner's §16 (6) yes · uz-translation glossary
QA (roadmap) · identity-layer.
