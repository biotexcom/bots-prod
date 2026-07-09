# Hand-off — tooling-dry-2 (the GATES; concept part ⑤)

**Backlog row:** `docs/development/backlog.md` → `### infra` → "tooling-dry-2".
**Design:** `docs/development/plans/2026-07-08-tooling-dry-design.md` (§3 Phasing + §4.8). Shared
multi-phase design (dry-1 + dry-2), commit `2ddabc65`.
**Seed concept (owner-LOCKED):** `docs/development/plans/2026-07-08-dry-tooling-design.md`.
**Plan:** `docs/development/plans/2026-07-08-tooling-dry-2.md` (the executed plan — T1→T11).

## Working setup (owner 2026-07-09)
This phase runs in its OWN worktree **`/root/clinic-bot-dry-2`** on branch **`dry-2`** (off master
`34ceefb8`). `.env.test` provisioned. Merge `dry-2 → master` only on the owner's explicit go
(fast-forward if master hasn't moved; else a trivial `ledger.md`/`backlog.md` conflict).

## Checklist
- [x] Design · commit `2ddabc65` (shared with dry-1 — §3 Phasing splits the two phases)
- [x] Plan · commit `8f9d815b`
- [x] Execute · commits `a684c6b7`→`dd85ecf1` (T1–T5; T6–T9 no-diff, T10 probes unstaged)
  + follow-up `47829548` (reuse-verdict gate, owner-authorized 2026-07-09)
- [ ] Post-work · commit ``

## WHAT this phase is
Concept **part ⑤ — the gates**. dry-1 built the mechanism; dry-2 wires the dev cycle INTO it:
apply the §4.8 texts to the four `dev-*` skills + one word to `require-selfverify.sh`, add a
gate-wiring drift-lock test, roll each edited skill through `skill-creator → /harden-skill`, and
prove with live canaries that the gates actually fire.

## LOCKED decisions
- **Owner AUTHORIZED the §4.8 dev-skill edits 2026-07-08 (standing, no per-edit re-ask)** — scoped
  to the §4.8 texts + the plan's applied-syncs (C1–C3) + the LOCKED harden spine (C6). Anything
  else in those files still needs the owner.
- **Order HARD: edits (T1–T5) → rollout (T6–T9) → acceptance (T10)** — done in that order.
- The five text edits shipped verbatim (Execute): dev-design reuse-gate (§4.8.1) · dev-plan
  catalog-check + `REUSE-CATALOG` gate (§4.8.2, SEVEN→EIGHT) · hook one-worder (§4.8.3) ·
  dev-execute «3rd duplicate» (§4.8.4) · dev-post-work step 3 «dry gate» + renumber 0–9 (§4.8.5).
- Rollout verdict: all four descriptions gate on the STAGE (`NEXT says X`); the §4.8 edits are
  intra-stage → NO description change → no run_loop eval (plan C5, now VERIFIED not just predicted).
- **Reuse-verdict ENFORCEMENT (owner-authorized 2026-07-09, post-Execute follow-up, commit
  `47829548`):** the dev-design reuse gate now has teeth — `require-selfverify.sh` blocks the
  finish commit of a NEWLY ADDED `*-design.md` without a literal `Reuse verdict:` line
  (`--diff-filter=A`; modified older designs exempt); the bypass guard also covers untracked
  design docs in combined `add && commit`; dev-design §11 Step-3 ledger line must name the
  verdict. Proven live: matrix **2/0/0/2** (no-verdict→2 · with→0 · modified-old→0 ·
  combined-with-untracked→2); plan-gate regression re-proven (2/0); 7 drift-locks green.

## SCOPE of next step (Post-work)
Run `dev-post-work` steps 0→9 in a FRESH `/clear`'d session, IN `/root/clinic-bot-dry-2`.
Step 0 = full `pytest tests/` (NOT run this phase — only `tests/tooling/` was touched); the new
**step 3 dry gate** = `bash tooling/dry/check.sh` (this phase's own gate now applies to itself);
step 5 `/pr-review-toolkit:review-pr` fan-out on `main..HEAD` (here `dry-2` vs its base `648abe37`).
The diff is 4 skill `.md` + 2 hook `.sh` (message text) + 1 test `.py` — no bot code, no migration.

## READ-FIRST (Post-work session)
1. This hand-off + `docs/development/ledger.md` (the Execute step-ledger — per-task evidence + the
   T10 acceptance probe outputs).
2. The plan `2026-07-08-tooling-dry-2.md` (coverage map + Clarify log; nothing left open).
3. The diff itself: `git -C /root/clinic-bot-dry-2 diff 648abe37..HEAD`.

## GOTCHAS
- **Worktree hook bypass (plan C12):** the plan/ledger gates resolve repo root from the SESSION
  cwd (`/root/clinic-bot`), so commits into this worktree are NOT inspected by the hooks — the
  discipline (separate add/commit, complete ledgers) is on you. Proven again this session: the
  Execute commits succeeded without the hook firing on the worktree index.
- **Gates go LIVE only at merge (plan C7)** — sessions load skills/hooks from `/root/clinic-bot`
  master; the acceptance proved the worktree copies by explicit path. So until `dry-2 → master`
  merges, the running session still uses the 7-gate hook + pre-renumber post-work skill. Post-work's
  own step 3 dry gate must be run by explicit path (`bash tooling/dry/check.sh` from the worktree).
- **`check.sh` is idempotent on a clean tree** — its baseline run leaves `git status` clean; the
  T10(c) violation canary confirmed RED-on-debt then GREEN-on-removal, tree clean after.
- dry-1 lesson stands: string-grep ≠ behaviour — T10's live probes ARE the acceptance; the
  drift-locks (`tests/tooling/dry/test_gate_wiring_drift.py`, 5 fns) are only regression insurance.
- The §4.8.5 renumber touched `dev-ledger-gate.sh` MESSAGE text only (§8→§9); the gate logic is
  completeness-based and renumber-safe — the §5 pipe-test matrix (2/0/0/0) reconfirmed it.

## NOT DONE / residual (mandatory)
- Full `pytest tests/` WAS run in the follow-up (owner ask): **6071 passed, 1 xfailed, 26s** in
  this worktree 2026-07-09 — Post-work step 0 still re-runs it fresh (its own gate discipline).
- T6–T9 harden rollout produced NO edits (reality audit clean, ledgers present, hook installed,
  static OK) → four no-diff passes; nothing committed. The `/harden-skill` §5 deterministic hook
  test was run against the SHARED `commit-ledger-gate.sh` (the enforcement all four skills use),
  not four separate hook installs (correct — one commit-gate serves all; C6 forbids clobbering
  a hook into the main worktree).
- Gates are NOT yet live in interactive sessions (load from master until merge — C7). Merge is
  owner-gated; not done.
- process-observations: **0 rows appended this Execute session** (the 2 relevant rows — design-text
  rot between phases; sibling-worktree hook bypass — were filed at Plan; nothing new surfaced).

## ⚠️ Owner — proposals (review after the fact)
- Reuse-verdict gate (`47829548`) — NOT an applied-sync: applied on the owner's EXPLICIT chat
  authorization 2026-07-09 («можешь все 4 сделать по порядку… reuse-gate тоже»). Diff shown in
  session; scope = hook design-gate + bypass-guard extension + dev-design §3 sentence + §11
  ledger tie-in + 2 drift-lock tests.
- applied-sync (APPLIED this Execute, per CLAUDE.md exception 2): dev-plan «SEVEN»→«EIGHT» +
  «all seven»→«all eight» gate count (C1, commit `a5d15492`) · dev-post-work step-3 enumeration
  written to match shipped check.sh (jscpd self-test + SIZE ratchet, C2, commit `dd85ecf1`) ·
  `dev-ledger-gate.sh` §8→§9 message/comment text (C3, commit `dd85ecf1`) ·
  `require-selfverify.sh` header-comment line naming REUSE-CATALOG (commit `636e1bcf`).
- C7 «gates live only at merge»: the edited skills/hooks take effect for real sessions only after
  `dry-2 → master`; until then the acceptance is by explicit worktree path.
- Process candidates (already filed at Plan, for retro): hooks derive repo root from session cwd →
  sibling-worktree commits bypass the plan/ledger gates; multi-phase design texts rot between
  phases (§4.8.5's enumeration predated check.sh `f441a2af`).

## NEXT
Post-work — invoke `dev-post-work` → steps 0→9 in `/root/clinic-bot-dry-2`; tick this checklist +
delete plan/hand-off/backlog row + seed nothing (last phase of this design's dry-2 slice) at close.

## OUT of scope
`tooling/dry/**` (dry-1 CLOSED — check.sh untouched); anything in the dev-* skills / hooks beyond
the shipped Tasks 1–5 texts + C1–C3 syncs; ANY `CLAUDE.md` edit; merge to master; deploy; the
deferred dry-1 review hardening (git log `f441a2af`).
