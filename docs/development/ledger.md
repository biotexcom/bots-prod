# Ledger — lab-two-rooms · DESIGN (2026-08-06)

Session model **Fable 5** — matches the `agent-models.md` row «Design of a NEW system → Fable +
ultracode» on the model half; ultracode was NOT enabled this session — said to the owner in one
line in the chat before working (the rule: the session says so, the owner decides, never
self-switches). Autonomous session (owner not live): the dev-design owner-touchpoints (research
plan confirmation §3.2, §3 overview pre-read, §11 approval) were adapted to the owner's own
standing research order for this phase (queue §15 (iv): NO agent fan-out — read local references
+ targeted live checks only, which is exactly what ran) and to `owner-report.md` (the owner reads
ONLY the chat) — the design is presented in the session's final report; `NEXT: Plan` is gated on
his word. Session ran in worktree `lab-two-rooms-design` (branch
`worktree-lab-two-rooms-design`, base master `97683d567`) — the main checkout was claimed by
live session `7d319aa8` (checkout-claim hook), so EnterWorktree came before the first write.
Subagents: ZERO (the owner's no-fan-out order + process.md hard boundary).

## Step ledger

- [x] Step 1 (Triage): DONE — NON-TRIVIAL (new surface architecture + MCP + daemon + DB
  family), full chain. look-back: re-checked the short-path temptation — the queue's density
  made it look «already designed», but architecture/placement/open axes were genuinely unset.
- [x] Step 2 (Appetite): DONE — one session, local-reads-first, no agent fan-out (owner's own
  cap, queue §15 (iv)). look-back: the cap held; the deepest read (dialog runner) earned its
  cost — it changed the brain-narrowing decision (§4.6).
- [x] Step 3 (Discover): DONE — LOCAL, all read by hand in full: queue file (258 lines),
  foundation design (519), `docs/system/apps/lab/intake.md` (826) + `general-board.md` (493) +
  `lab-partners.md`, migrations `call_bot/019`, `conduit/006`, `conduit/010`,
  `topic_group_guard.py`, `apps/lab/config.py`, `lab_partners_repo.py`, `track_b/thread.py`,
  `topic_service.py`, `send_service.py`, `dialog/runner.py`, `claim_guard.py:85-185`;
  targeted greps: `main.py::set_webhook` (NO `allowed_updates` today — the design's grill №4),
  `db/migrations/call_bot/023_doctor_registry.sql` exists (roster union source).
  EXTERNAL, verified live 2026-08-06 (never recalled): PyroTGFork newest release = 2.2.24
  (2026-05-16), Python ≤3.14 — pypi.org/project/pyrotgfork (the queue's own «re-check live»
  rule); aiogram newest = 3.30.0 (2026-07-17), Bot API 10.2 — pypi.org/project/aiogram.
  Facts inherited from the queue's OWN verified-at-source citations (toggleForum users-only,
  join-request/member_limit exclusivity, updatePinnedForumTopic users-only, ChatPermissions 16
  fields) were kept with their citations, not re-derived. SPIKE: none runnable — every unproven
  external bet needs the service number that only exists at Execute; the ONE unproven fact
  (pin-General on topic 1) is pinned as the daemon's FIRST live probe with a cosmetic-skip
  fallback (design §4.7, grill №7), never assumed. Reuse gate: `dry` skill invoked, all 11 card
  shards read, probe run and pasted (design «New components/concepts»); **Reuse verdict:
  compose group_sender + file_send + media_albums + speech + topic_service + uzbek_latin +
  gemini client + topic_group_guard; build new `libs/rooms/` + daemon + `tooling/mcp/tg_rooms/`
  (no catalog neighbour)**. look-back: I did not re-open aiogram's ChatPermissions field list
  locally — the queue verified it against the installed 3.29.1 a day ago and the design ships a
  drift-lock against `model_fields`, which is the durable form of that check.
- [x] Step 4 (Define): DONE — design §1 (context · drivers · success · out-of-scope).
  look-back: out-of-scope explicitly names the doctor branch and the fixes so Plan cannot
  scope-creep into either.
- [x] Step 5 (Clarify): DONE — the queue's open-for-Design list was enumerated and each point
  decided in §2.1–§2.6; the two owner-veto points (translation engine, role-not-pinned-to-room)
  are flagged 🟡 in the session report — AskUserQuestion was not used (owner not live;
  autonomous-session rule). look-back: re-swept the queue for «open/NOT settled/to decide»
  markers to confirm none was missed — the §15-fix-shape «one question left» residual is the
  known internal contradiction with §5 (c2), resolved in §2.5/§4.7 and noted in the hand-off.
- [x] Step 6 (Brainstorm): DONE in adapted form — the solution space was owner-constrained by
  the queue; option generation ran per open axis (2 options each, §2.1–§2.6), not as a
  free-form `superpowers:brainstorming` pass. look-back: no axis had a credible third option
  worth a matrix; the daemon-placement axis (§2.5) was the only one where the first idea
  (everything on LAB) lost to the alternative on the prod-secrets rule.
- [x] Step 7 (Decide): DONE — every §2 decision is a 2-option call with its stated reason
  (dev-design §7 short path; no ≥3-option axis existed). look-back: checked each decision
  names WHY, not just WHAT.
- [x] Step 8 (Grill): DONE — design §5: 11 entries (pre-mortem causes + red-team + inversion +
  prerequisite feasibility), each mitigated/accepted/deferred explicitly. look-back: the
  allowed_updates REPLACEMENT semantics (grill №4) was caught in this pass — the draft said
  «add message_reaction», which would have silently killed every unnamed update type.
- [x] Step 9 (Write the doc): DONE — `docs/development/plans/2026-08-06-lab-two-rooms-design.md`
  (§1–§7 + «New components/concepts» + `Reuse verdict:` line; changes numbered 1–16; stages
  S0–S6 as the plan's decomposition; layout `libs/rooms/` + `tooling/mcp/tg_rooms/` PROPOSED to
  the owner in the report, not scaffolded). Spec drafting via harden templates: NOT done here —
  this session changes no behaviour (paper only) and the surface's spec set is finalized
  @Execute per the knowledge-sync gate; the design §4 carries the draft-level content. Listed
  under the hand-off's NOT DONE. look-back: verified the doc never re-litigates a queue-closed
  point (the §15 (6) trap list) and never contradicts the owner's one-phase order (§2.6).
- [x] Step 10 (Self-review): DONE — design §6; the one draft defect it caught (allowed_updates
  wording) was fixed in place. look-back: also re-checked stage order S3<S4 so the
  repaint-all-copies lock exists before the mirror can create divergent copies.
- [x] Step 11 (Finish): DONE — this ledger; design committed as the work commit; hand-off
  `docs/development/handoff/lab-two-rooms.md` created with `NEXT: Plan` GATED on the owner's
  approval + the fixes queue; backlog row synced; mechanical check run (git status of plans/ +
  hand-off existence). Owner approval itself is PENDING by construction (autonomous) — recorded
  in the hand-off, the report, and the row. look-back: the commit lands on the worktree branch,
  not master — the merge is a 🟡 for the owner (main checkout is claimed by another live
  session), stated in the report.
