# Hand-off — conveyor-2-fix (fix-1 rails & belts)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-1".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (READ FIRST — the
full spec: 5-phase map, standards layer §4.0, fix-1 detail §4.1, riders §4.7).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `668a45bc`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-1 «rails & belts» — the first of FIVE phases turning the conveyor-2 acceptance fix
ledger (`others/acceptance/conveyor-2/conveyor-2-fix.md`, every entry owner-decided) into
code. fix-1 ships the repo-wide standards every later phase rides: transient Telegram
retry, idempotent multi-step posting, file_id-type discipline, the single formatting
boundary, marker hygiene, group-send routing, the ClaimGuard trigger extensions, the
composed-text belt, the belt-coverage map. Design §4.1 items 1–12 are the scope, verbatim.

## LOCKED decisions
- 5 phases, order rails → group dialog → lab board → doctor delivery → manager+four-cases
  (owner «5 давай», 2026-07-24) — never re-litigate the slicing.
- ONE design serves all phases; later phases go straight to Plan referencing design +
  ledger; a new Design session only on a genuine decision hole.
- Belt escalation contract (owner confirmed «верно»): silent in-turn retry (the model's
  second look) → still unbacked → exactly ONE error-topic page. Never page-first, never
  a stream.
- F2-29 watchman window = 10 minutes (owner «да», 2026-07-24).
- F2-59 belt enforces at the MCP-tool boundary (tool rejects empty composed text), NOT a
  Stop hook — args are invisible to Stop hooks (grill §5.5).
- Groups get NO thinking placeholder at all (F2-47 supersedes F2-21's placeholder half).
- Riders R1–R3 (§4.7): Plans carry FULL verbatim tests + brain/rule texts (Plan model =
  Fable 5, Execute may be Opus 4.8 — Execute never authors wording); contradiction-first
  editing of any brain/rule/spec; the belt-coverage map is a living table.
- Standing rule: brains change ONLY at the Conveyor-5 polygon; fix phases write contract
  texts into `docs/development/conveyor-5-brain-case-bank.md`, never into `ai/**`.

## SCOPE of next step (Plan, fix-1 only)
Design §4.1 items 1–12 → a zero-context TDD plan. Main code homes: new
`libs/telegram/` retry layer (aiogram session middleware) · `dispatch_case`/topic-recreate
idempotency (`apps/doctor/services/doctor_dispatch.py`, `board_service.py`) · lab
`create_send` half-send (`apps/lab/`) · `libs/telegram/media_albums.py` (kind-safe
re-upload + caption-last) · passport intake normalization (`link_by_passport` path) ·
`libs/flows/brain_dialog.py` (marker parse-first reorder at :716-718, display-strip,
CONFIRM tolerance) · `libs/llm/engine/claude_runner.py` (route-aware placeholder) ·
`libs/llm/hooks/claim_guard.py` (narration + excuse triggers) · MCP recording tools
(composed-text validation) · `run_sweep_once` 0→1 paging · `LoggingContextMiddleware`
chat_id bind · `classify_error` «timed out» · one docstring (F2-03) · mock-server media
validator + `/mock-sync` · one rules line in `.claude/rules/architecture.md`
(idempotency invariant — rules-gate applies: green guard test required) · the
belt-coverage map table + drift test.

## READ-FIRST
1. Design §§2–4.1 + §4.6 (reconciliation) + §4.7 (riders) — the spec for this phase.
2. Ledger entries F2-01/03/04/10/13/16/18/21/22/27/28/38/46/47/55/59/63 in
   `others/acceptance/conveyor-2/conveyor-2-fix.md` — the owner's decisions verbatim, with
   file:line diagnoses from the live campaign.
3. `libs/llm/hooks/claim_guard.py` — the belt to extend (read in full; its docstring names
   the collapse-form boundary the map must respect).
4. `libs/telegram/group_sender.py` — RetryAfter handling to NOT duplicate (`:496-510`).
5. dry cards: `cards-libs.md` (`group_sender`, `media_albums`, `dm_files`, `board_card`) +
   `cards-libs-llm.md` (`claim_guard`) — extension points and NOT-for boundaries.

## GOTCHAS
- Ledger is LIVE (owner still testing): Plan opens with a delta sweep — any F2 entry newer
  than 2026-07-24 gets an explicit assign-or-defer line (design §4.6 intake rule).
- Retry double-send hazard: only edit-class calls retry freely (all four live 2026-07-22
  failures were edits); sends retry ONLY behind a posted-state re-check or where a
  duplicate is harmless. A retried confirm screen must NEVER duplicate.
- `TelegramRetryAfter` stays GroupSender's alone — the new retry layer must not touch it.
- Marker stripping is DISPLAY-path only, AFTER parsing — one central marker grammar shared
  by parser and stripper, else over-stripping eats future markers (grill §5.3).
- ClaimGuard trigger patterns must NAME a real tool (false-positive risk, grill §5.4);
  keep per-shape `alert_event` keys; `stop_hook_active` already caps at one retry.
- Photo re-upload fallback: gs_uri may be NULL (backfill window) → separate photo album,
  dispatch never dies (F2-18 owner decision).
- Mock server currently accepts kind-mismatched media — that false-green let TWO bugs
  reach live groups; the validator + mock-feature test + `/mock-sync` are mandatory, not
  optional polish (testing.md Mock parity).
- The architecture.md line goes through the rules-gate: promise-adding edit needs a green
  guard test in the same commit, journal row, own commit.
- English-only artifacts; ledger IDs (`F2-55-доп-2`) and «…»-quoted owner words stay
  verbatim as grep anchors.

## NOT DONE / residual (mandatory)
- No Plan, no code — this session produced Design only (its deliverable).
- Affected app modules NOT re-read in full at Design (deliberate: ledger diagnoses carry
  live file:line evidence; each phase's Plan re-reads its own area in full — design step-3
  look-back names the accepted risk).
- The full reuse-probe output lives only in gitignored
  `others/acceptance/conveyor-2/reuse-probe-2026-07-24.txt` (essentials quoted in the
  design §New components).
- `can_delete_messages` bot right in the three groups (needed at fix-2, F2-61) — owner
  click, not yet requested.
- selfheal observations journaled this session: 0 (honest zero — no estate defect tripped).

## Self-review (mandatory)
- Fresh-eyes pass on the owner's «всё чётко?» question found and fixed: (1) send-retry
  wording overreach (evidence: all four live failures were edit-class — §4.1 item 1
  sharpened); (2) the one unnamed owner constant (F2-29 N minutes → asked → 10). Time
  leak noted: first phase-map message to the owner was jargon-dense and had to be re-told
  simply — plain-language-first next time (matches memory `feedback_no_invented_shorthand_terms`).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-24-conveyor-2-fix-1-plan.md`.
Per rider R1: the plan carries EVERY test and every contract text IN FULL, verbatim —
Execute implements, never authors.

## OUT of scope
- Phases fix-2..fix-5 (their rows sit in the backlog; each starts at its own Plan).
- Any `ai/**` brain edit (polygon-only; case bank is the carrier).
- The Sonnet→Opus builder switch (F2-17 — Conveyor-5 bake-off validates it).
- F2-69's six deferred topics; Conveyor-3/4 mechanics.
