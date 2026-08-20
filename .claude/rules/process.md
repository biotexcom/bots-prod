# Development Process — route (read FIRST, every session)

Thin, always-loaded spine of the dev cycle. Per-stage detail lives in a Skill,
loaded only when that stage runs — invoke it.

## Cycle (MANDATORY)
Every feature moves through four stages, each in a FRESH `/clear`'d session:
**Design → Plan → Execute → Post-work.**

## At session START (MANDATORY, in order)
0. **Are the hooks even registered?** Every session here opens with `selfheal: doors=… open=…
   unreported-fixed=…` (the `SessionStart` hook; it has no silent branch). Line ABSENT = the
   repo's hooks are NOT registered — `claude` was launched from the wrong directory (`/root`,
   not `/root/clinic-bot` or a worktree under it), so `$CLAUDE_PROJECT_DIR` never resolved here
   and the write-gate, rules-gate, ledger gates and this line are ALL silently off; nothing
   looks broken — gated edits just succeed unchecked. STOP: no gated work — exit, relaunch from
   `/root/clinic-bot` (or its worktree), restart this sequence. Cost of walking past it once: a
   whole Execute stage ran with every gate absent (repair 258).
1. Open the phase hand-off `docs/development/handoff/<phase>.md` (unsure which? list that dir).
   No hand-off yet → it's a NEW, un-seeded phase: read `docs/development/backlog.md`, then
   invoke `dev-design`. The hand-off is created WHEN Design completes (not before).
2. Read its `NEXT:` line → that is your stage.
3. Invoke the matching Skill below and follow it EXACTLY before acting.

## Stage → Skill
| Your stage | Invoke |
|---|---|
| Design | `dev-design` |
| Plan | `dev-plan` |
| Execute | `dev-execute` |
| Post-work | `dev-post-work` |

## At session END (MANDATORY)
Update the phase hand-off and its backlog row — at Post-work, DELETE them + seed the next phase
instead — then commit (pre-authorized — never ask) and `/clear`. For the exact create / update /
delete + integrity rules, invoke `dev-hand-off`.
Also surface to the owner any rule/skill improvement you noticed this stage (unused / stale /
contradictory / would-help-adherence) — PROPOSE it, never apply (the doors table: `.claude/rules/selfheal.md`).
The proposal's FORM: a selfheal journal row (`tooling/selfheal/journal.py`) plus its matching
🔵 saturday-category line in the session's chat findings table (`owner-report.md`) — a chat-only
decision row is reserved for choices only the owner himself can make, never for an improvement
the machine's own queue can already carry.
- **Knowledge-sync gate (before hand-off).** If this session created or changed a feature's
  behaviour, sync its docs to the shipped code before the hand-off — sync via the
  harden-skill templates: `spec-template.md` · `user-template.md` · `brain-template.md`
  (Read in full + run its self-review gate). Draft @Design · re-review @Plan · finalize
  @Execute.

## Where things live
- Backlog (pending work ONLY): `docs/development/backlog.md`
- Active designs + plans: `docs/development/plans/`
- Active hand-offs: `docs/development/handoff/`
- Lifecycle: design / plan / hand-off / the ledger (`docs/development/ledger.md`) are
  EPHEMERAL — at a phase's Post-work, its plan + hand-off + backlog row are deleted; a
  design is deleted at its LAST phase's Post-work (multi-phase designs survive until
  every phase is done). The ledger's one distinguishing clause: it is deleted in a
  SEPARATE commit right after the gated docs commit (the ledger gate must still read it
  while that commit lands). Completed work = `git log` — no files kept.
- **Orphan sweep (keep the tree clean):** every file in `docs/development/plans/` +
  `docs/development/handoff/` MUST be reachable from a `backlog.md` row. A design / plan /
  hand-off with NO backlog row referencing it is an ORPHAN (its phase finished but the file
  was not deleted) → DELETE it; `git log` is the archive. A `docs/development/ledger.md`
  left on disk with no active phase is an orphan the same way — a fresh session may delete
  it. Post-work runs this sweep; a fresh session may also delete any orphan it spots.

## Pre-deploy gate — MANDATORY
Before `git merge master → main`, run code-quality audits via the slash commands. Fix every finding. No deploy without a clean audit.

## Git workflow
- `master` = dev (all work here). `main` = prod (deploy via `git merge master` → push).
- Direct commits to `main` FORBIDDEN. No feature branches. Rollback via `git revert` / `git reset`.
- **Commits & deploys:** only the dev cycle's OWN commits are pre-authorized (Execute checkpoint, Post-work fix, every stage's hand-off/backlog). Any OTHER commit, any PUSH, any DEPLOY → owner's explicit ask.

## Hard boundaries (MANDATORY)
- `.claude/settings.json` is READ-ONLY — owner's button, always. `.claude/hooks/*` are OPEN
  behind their battery (battery-gated; the doors table in `.claude/rules/selfheal.md`).
- **LIVE-FIRE probe — hooks that read their own process context.** A hook inspecting the process it runs INSIDE — `$PPID`, `/proc/*/cmdline`, the ancestor tree, its own path/`$0` — is NOT proven repaired by a green scenario battery: the battery feeds fake stdin to a shell the real event never spawns, so the process context THE HOOK reads is the very thing the battery fakes. Such a repair needs, in the SAME COMMIT, ≥1 LIVE-FIRE probe — trigger the real event yourself, in a live session on the real topology, and read the real outcome. Green battery + no live-fire probe = NOT DONE. This ADDS a requirement to `harden-skill`'s hook reference (`hooks.md` § RED definitions): for this hook class THAT HOOK'S OWN battery stays NECESSARY, never SUFFICIENT. Evidence: the `checkout-claim` gate passed 27 green battery scenarios and failed live TWICE — `$PPID` was an ephemeral wrapper, and a cmdline substring false-matched the hook's own `.claude/hooks` path (repair 258).
  When the MACHINE repairs a hook (the Saturday engine, never a live session) the shadow ladder IS that probe, mechanized: the candidate runs beside the still-enforcing live hook on every real firing, on the real topology, and its evidence is the events log `.git/hook-shadow/events.jsonl`. The scenario battery is unchanged for a HAND repair. Guard: `test_selfheal_guards.py::test_the_live_fire_rule_names_the_shadow_ladder_for_machine_repairs`.
- `.claude/rules/*` and root `CLAUDE.md` are OPEN to the cycle (selfheal ф2/ф5 opened them;
  the `state` table in the selfheal DB holds the live door values; the doors table in
  `.claude/rules/selfheal.md` mirrors them and is drift-locked to its keys).
  A stage that needs such an edit SHIPS it — no sign-off, no asking — through the door
  contract: harden marker · a green guard test the promise line cites · its OWN commit · a
  selfheal journal row. Owner veto is post-hoc. The `doors` breaker does NOT gate this: it
  binds the self-repair machine, never a cycle stage's own approved deliverable
  (`selfheal.md` §Circuit breaker → SCOPE). Corrected 2026-07-24 after fix-1 Execute stopped
  on a permitted one-line edit and cost an owner hour (`repair 146`).
- Every cycle DELIVERABLE — what the next session reads: designs, plans, hand-offs, the
  backlog row, the ledger — lives in `docs/development/**` (pre-authorized). Throwaway
  scratch that dies with this session lives in `others/**` (gitignored, `CLAUDE.md`);
  this bullet does not narrow that.
- Subagents FORBIDDEN for the WORK of Design / Plan / Execute (they summarize + lose detail) —
  author and self-review in main context. A PROCESS NORM, not hook-gated: no mechanical signal
  can tell stage work from a sanctioned dispatch, so enforcement IS the EXCEPTIONS list below —
  fixed, enumerated; a dispatch not named there is forbidden by omission — and the wording
  reader below is named WIDE on purpose, so a skill or command edit's wording read is never
  forbidden by omission. EXCEPTIONS: read-only RESEARCH agents at Design (`dev-design §3`
  Discover) · `/pr-review-toolkit:review-pr` at Post-work · the zero-context WORDING READER,
  dispatchable for ANY estate-text edit — a `.claude/rules/*` rule, root `CLAUDE.md`, a skill
  or a command file — and MANDATORY exactly where the doors table in `.claude/rules/selfheal.md`
  says so (rules + root `CLAUDE.md`, the typo-class edit included); for a skill or command file
  it is PERMITTED, never required (door contract: `.claude/rules/selfheal.md`); the reader only
  asks «что двусмысленно?» and never edits. Guard:
  `tests/test_selfheal_guards.py::test_the_wording_reader_exception_covers_skill_and_command_edits`.
