# tooling-dry-2 — plan (the gates; concept part ⑤)

> **For the executor:** run via `dev-execute` (house rules: inline, main context, subagents
> FORBIDDEN — except the Skill invocations of `skill-creator` / `harden-skill` named below, which
> are the LOCKED rollout pipeline, not research subagents). Steps use checkbox syntax.

**Goal:** wire the dev cycle INTO the dry-1 mechanism — apply the owner-authorized design §4.8
texts to the four `dev-*` skills + one word to `require-selfverify.sh`, roll each edited skill
through `skill-creator → /harden-skill`, and prove with a live gate-canary that the new gates fire.

**Architecture:** doc/hook-only phase. Five text edits (verbatim texts embedded below, already
re-validated against the CURRENT skills on 2026-07-09), one new drift-lock test file, four rollout
passes, one acceptance task. No bot code, no DB, no Redis, no i18n, no deploy.

**Tech stack:** markdown skills · bash hooks (jq) · pytest drift-locks (pathlib source-greps) ·
skill-creator plugin scripts · `tooling/dry/check.sh` (dry-1, untouched).

## Global constraints

- **Working tree:** ALL work in `/root/clinic-bot-dry-2` (worktree, branch `dry-2`, base
  `648abe37`). NEVER touch `/root/clinic-bot` / `master`. NO merge — owner-gated.
- **Owner-governance boundary (HARD):** the ONLY authorized `dev-*`/hook edits are the §4.8 final
  texts in Tasks 1–5 + the applied-syncs listed in the Clarify log (C1–C3) + edits produced by the
  LOCKED `/harden-skill` spine (C6). ANY other improvement idea → hand-off «⚠️ Owner — proposals»,
  never applied. `CLAUDE.md` is untouchable.
- **Verbatim mandate:** Execute copies the final texts FROM THIS PLAN (single source, anchors
  validated 2026-07-09) — no re-paraphrasing from the design.
- **Hook gotcha (#80):** stage (`git add`) and commit in SEPARATE Bash calls, explicit pathspecs.
- **Probe hygiene:** acceptance probe files (`apps/_dry2_canary_probe.py`, scratch repo under
  `others/dry2-acceptance/`) are NEVER staged; after acceptance `git status --short` must be clean.
- **Test scope:** `uv run pytest tests/tooling/` per task (fast); full `pytest tests/` belongs to
  Post-work step 0.
- **Logging:** dev-side scripts/docs exemption (design §4.10) — no structlog; the drift-locks are
  the observability. No prod-reachable error path exists in this phase.

## Context briefing — read FIRST (in this order)

1. `docs/development/plans/2026-07-08-tooling-dry-design.md` **§3 Phasing + §4.8** (the authorized
   texts; §4.8.6 rollout; §5.6 plugin-missing fallback).
2. `docs/development/handoff/tooling-dry-2.md` (LOCKED decisions, gotchas).
3. The four target skills + the hook (current state, anchors quoted per task below).
4. `tooling/dry/check.sh` + `tests/tooling/dry/test_dry_skill.py` (the drift-lock pattern reused).

### Skill audit trail (dev-plan §2)

- `python-idioms` — READ 2026-07-09 (the one Python artifact — the drift-lock test — follows it:
  pathlib, no manual counters, EAFP not needed for asserts).
- `python-testing-strategies` — READ 2026-07-09 (one concept per test fn; source-grep drift-locks
  are sync tests, no async/fixtures needed; AAA trivially satisfied).
- `error-handling-patterns` — SKIP: the test file has zero error paths / I/O beyond
  `Path.read_text` on committed files; no handler/except code is written this phase.
- `structured-logging` — SKIP: design §4.10 exempts dev-side tooling; no bot code path changes.
- File-Map skills (`python-layered-architecture`, `python-design-patterns`,
  `async-python-patterns`, `telegram-features`, `postgres-patterns`, `redis-patterns`,
  `fastapi-patterns`, `python-performance`, `docker-patterns`, `docker-networking-images`) — SKIP:
  no module/abstraction/async/bot/SQL/Redis/api/perf/deploy surface is touched (diff = 4 skill
  .md + 1 hook line + 1 test file). `test-quality` — SKIP: its own "when NOT" excludes trivial
  greps.
- `harden-skill` — READ 2026-07-09 (spine §1–§7; commit-gate already installed; §5 pipe-test).
- `dry` — READ 2026-07-09 (catalog check below).
- `skill-creator` SKILL.md — READ 2026-07-09 (description-optimization §Steps 1–3;
  `quick_validate` proven live).
- `superpowers:writing-plans` — INVOKED at Plan (this doc).
- `context7` — N/A: no library API is coded against (bash + markdown + pathlib-pytest only).

### External-API verification ledger (dev-plan §3)

| Dep | Surface proven | Source (live, 2026-07-09) |
|---|---|---|
| skill-creator plugin | installed; scripts `quick_validate.py` / `improve_description.py` / `run_eval.py` / `run_loop.py` present; `python3 -m scripts.quick_validate <skill>` → `Skill is valid!` (run on dev-plan) | live run this session; plugin dir `/root/.claude/plugins/cache/claude-plugins-official/skill-creator/38ae35f99f21/skills/skill-creator` |
| `require-selfverify.sh` | full exit matrix proven by pipe-probe: 7-gate hook passes a plan missing REUSE-CATALOG (exit 0 = RED fixture); patched 8-gate copy blocks it (exit 2, message names `REUSE-CATALOG`); with the line → exit 0 | live probe, scratch repo `others/dry2-plan-probe/` |
| `tooling/dry/check.sh` + ast-grep/jscpd/grimp/ratchets | full green run in THIS worktree: canary hit, 3 rule-tests pass, jscpd self-test OK, 86 pairs / 0 new, registry 118 rows, size ratchets OK, exit 0, `git status` clean after | live run this session |
| `dev-ledger-gate.sh` → `commit-ledger-gate.sh` | completeness-based (no `- [ ]` under `## Step ledger`), step-count-agnostic — renumber-safe | read in full this session |
| retry/errors/limits | N/A — no SDK/network calls are written; all tools above are local CLIs already pinned by dry-1 (jscpd `5.0.12` inside check.sh; ast-grep via `uv run`) | files read |

Nothing is deferred to Execute as unverifiable.

### Catalog check (REUSE-CATALOG)

каталог проверен: ближайшие — `tests/tooling/dry/test_dry_skill.py` (its `.claude/skills` path
pattern is REUSED for the new drift-lock), `.claude/hooks/commit-ledger-gate.sh` +
`dev-ledger-gate.sh` (reused as-is — already enforce the ledgers), skill-creator scripts (reused);
почему не переиспользованы иначе: this phase builds NO new component — nothing to extract; the one
new file is a test mirroring the existing lock pattern.

## Norms & safeguards

- Naming: test fns `test_<target>_<invariant>`; commits `feat(dry-2): …` / `chore(dry-2): …`.
- Invariants that must never break: every commit leaves `uv run pytest tests/tooling/` green; the
  four skills stay <500 lines; `check.sh` stays untouched (dry-1 CLOSED); no cross-project code.
- Rollback: every task is one commit — `git revert <sha>` restores the previous state (the hook
  one-liner revert restores the 7-gate hook).

## Clarify log (NOTHING left open)

- **C1 «SEVEN»→«EIGHT» in dev-plan §6/§8-refs:** the §4.8.2 verbatim text adds the 8th gate; the
  two count-words citing the hook's gate list would become false. Sync them in the same edit —
  applied-sync under CLAUDE.md exception 2 (citation whose target THIS change moves). Listed in
  the hand-off «applied-sync» block.
- **C2 step-3 enumeration vs shipped check.sh:** §4.8.5's arrow-chain predates dry-1 Post-work
  `f441a2af` (check.sh gained the jscpd harness self-test + SIZE ratchet). The final text below
  adds those two items to the enumeration so the step describes the real gate — applied-sync;
  process-observation logged 2026-07-09.
- **C3 `dev-ledger-gate.sh` messages cite «dev-post-work §8» / «Step 8 ledger line»:** the
  renumber moves close-phase to §9 → sync the two message lines + the header comment (comments/
  echo text only, zero logic) — applied-sync under exception 2.
- **C4 §4.8.5 abbreviates step 6 as «review-pr»:** keep the CURRENT fuller step name
  (`/pr-review-toolkit:review-pr + receiving-code-review`) in the renumbered list — faithful
  renumber, not a rewording.
- **C5 rollout description pass — expected verdict «no change»:** dev-* triggering is
  deterministic (process.md stage table; descriptions say «Invoke when the hand-off's NEXT says
  X»); the §4.8 texts change what happens INSIDE a stage, not WHEN it fires. The mandate is the
  PASS, not churn: record the verdict per skill; run the 20-query `run_loop` eval ONLY if a
  description actually changes (skill-creator §Description Optimization).
- **C6 harden-skill edit scope:** design §4.8.6 (LOCKED, owner 2026-07-08) authorizes the harden
  runs — edits limited to the harden SPINE (reality-audit fixes, ledger/enforcement, static
  checks), diffs shown, all listed in the hand-off. Judgment «improvements» → owner-proposal only.
- **C7 gates go LIVE only at merge:** sessions load skills/hooks from `/root/clinic-bot`
  (master). The acceptance exercises the WORKTREE copies by explicit path — valid because the
  script LOGIC (not its settings.json registration) changed. State this in the hand-off.
- **C8 hook probes use a scratch git repo** under `others/dry2-acceptance/` — the hook resolves
  repo root from the JSON `cwd` (proven at Plan), so probes never touch the real index.
- **C9 no new external dependency:** ast-grep/jscpd/grimp are dry-1 scope, untouched, re-proven
  green via the live check.sh run.
- **C10 Russian example inside §4.8.2 stays verbatim** — owner-fixed text; the English-only rule
  governs the artifacts we author, and the quoted ledger-line example is the owner's wording.
- **C11 the drift-lock test file is new code beyond §4.8 — allowed:** tests are not
  owner-governed; precedent `test_dry_skill.py` (dry-1 T11); it is the phase's «rules without
  tests rot» insurance.
- **C12 sibling-worktree commits bypass the plan-gate hooks** (hook root resolves from session
  cwd = `/root/clinic-bot`): mitigated by the manual pipe-test in Task 10(a) and the honest
  Self-verify block in this plan; process-observation logged 2026-07-09.

## Task graph (strictly sequential — shared files + LOCKED order: edits → rollout → acceptance)

T1 dev-design → T2 dev-plan → T3 hook → T4 dev-execute → T5 dev-post-work →
T6–T9 rollout (one skill each) → T10 gate-canary acceptance → T11 final verify.

---

### Task 1: dev-design reuse gate (§4.8.1) + drift-lock file born

**Files:**
- Create: `tests/tooling/dry/test_gate_wiring_drift.py`
- Modify: `.claude/skills/dev-design/SKILL.md` (§3 «Our codebase (local)» bullet, lines 36–40)

**Interfaces:** produces `_read(rel: str) -> str` helper + `_ROOT` used by every later test fn.

- [ ] **Step 1: write the failing test file**

```python
"""Gate-wiring locks: the dry-2 §4.8 texts + the hook keyword stay wired (dry-2)."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]


def _read(rel: str) -> str:
    return (_ROOT / rel).read_text()


def test_dev_design_has_reuse_gate() -> None:
    text = _read(".claude/skills/dev-design/SKILL.md")
    assert "Reuse gate" in text
    assert "docs/system/dry-registry.md" in text
```

- [ ] **Step 2: run — expect FAIL**

Run: `cd /root/clinic-bot-dry-2 && uv run pytest tests/tooling/dry/test_gate_wiring_drift.py -v`
Expected: `test_dev_design_has_reuse_gate FAILED` — `AssertionError` (string absent; proven absent
at Plan 2026-07-09).

- [ ] **Step 3: apply the §4.8.1 text**

Anchor — dev-design §3, the «Our codebase (local)» bullet currently ends:
`(\`libs/\` when 2+ projects use it; rule of three).`
Extend the SAME bullet so it ends (final text, VERBATIM):

```markdown
   - Our codebase (local): READ the related code + prior designs IN FULL — understand 100% how
     it works, never skim (misreading existing behaviour is the top cause of wrong designs).
     Find existing patterns to REUSE and duplication to EXTRACT to a shared module
     (`libs/` when 2+ projects use it; rule of three). **Reuse gate: invoke the `dry` skill
     (catalog cards + ladder) and open `docs/system/dry-registry.md` BEFORE proposing any new
     module/helper; the design's §2 states the reuse verdict — extend existing component X /
     compose X+Y / build new (with the ladder rung that justified it).**
```

- [ ] **Step 4: run — expect PASS** (same command). Also `uv run pytest tests/tooling/ -q` → all green.
- [ ] **Step 5: commit (stage and commit in SEPARATE calls)**

```bash
cd /root/clinic-bot-dry-2 && git add tests/tooling/dry/test_gate_wiring_drift.py .claude/skills/dev-design/SKILL.md
cd /root/clinic-bot-dry-2 && git commit -m "feat(dry-2): dev-design reuse gate (§4.8.1) + gate-wiring drift-lock"
```

**DoD:** dev-design §3 carries the bolded Reuse-gate sentence; test green; commit exists.
**Risk/rollback:** `git revert` the commit.

---

### Task 2: dev-plan catalog check + REUSE-CATALOG gate (§4.8.2)

**Files:**
- Modify: `tests/tooling/dry/test_gate_wiring_drift.py` (append fn)
- Modify: `.claude/skills/dev-plan/SKILL.md` (3 sites: §3 line ~74; §6 checklist line ~174; §6
  block-template lines ~176–184)

- [ ] **Step 1: append the failing test**

```python
def test_dev_plan_has_catalog_check_and_gate() -> None:
    text = _read(".claude/skills/dev-plan/SKILL.md")
    assert "Catalog check (MANDATORY)" in text
    assert text.count("REUSE-CATALOG") >= 3  # §3 bullet + §6 item + block template
    assert "SEVEN named" not in text  # stale count would desync skill vs hook
    assert "all seven" not in text
```

- [ ] **Step 2: run — expect FAIL** (`Catalog check` absent — proven at Plan).
- [ ] **Step 3: apply the three edits**

(a) §3 — insert AFTER the `- **Reuse our own code:** …` bullet (final text, VERBATIM):

```markdown
- **Catalog check (MANDATORY):** read the `dry` skill cards + `docs/system/dry-registry.md`; the
  plan carries a ledger line «каталог проверен: ближайшие X, Y; почему не переиспользованы» (or
  «reused: X»). A plan without it fails the REUSE-CATALOG gate.
```

(b) §6 — insert AFTER the `- BLAST-GREP: …` checklist item (final text, VERBATIM):

```markdown
- REUSE-CATALOG: the §3 catalog-check line exists and names the nearest components (or states
  the reuse).
```

(c) §6 block template — the closing paragraph becomes (changes: `REUSE-CATALOG` added to BOTH
enumerations; `SEVEN`→`EIGHT`; `all seven`→`all eight` — C1 applied-sync):

```markdown
Fix every finding. Then append to the plan a `## Self-verify (gate — Plan)` block, one line per
item (ALL of the above — including OBSERVABILITY, ERROR-SURFACING, GROUND-TRUTH, CROSS-REFS,
RED-FIXTURES, PATH-PIN, BLAST-GREP, REUSE-CATALOG):
`- [x] CONSISTENCY: PASS — <proof>` or `- [N/A] CONSISTENCY: N/A — <reason>` (no item left
`- [ ]`). That block is the evidence the gate ran; without it — or missing any of the EIGHT named
gates (OBSERVABILITY / ERROR-SURFACING / GROUND-TRUTH / CROSS-REFS /
RED-FIXTURES / PATH-PIN / BLAST-GREP / REUSE-CATALOG) — the plan is incomplete and
§8 must not start (a commit hook — `.claude/hooks/require-selfverify.sh` — enforces BOTH that the
block is complete AND that all eight are present).
```

- [ ] **Step 4: run — expect PASS**; `uv run pytest tests/tooling/ -q` green.
- [ ] **Step 5: commit** — `git add` then
  `git commit -m "feat(dry-2): dev-plan catalog check + REUSE-CATALOG gate (§4.8.2)"`.

**DoD:** three sites edited; `grep -c REUSE-CATALOG .claude/skills/dev-plan/SKILL.md` ≥ 3.
**Risk/rollback:** revert.

---

### Task 3: hook one-worder (§4.8.3)

**Files:**
- Modify: `tests/tooling/dry/test_gate_wiring_drift.py` (append fn)
- Modify: `.claude/hooks/require-selfverify.sh` (line 10 + header-comment applied-sync)

- [ ] **Step 1: append the failing test**

```python
def test_hook_requires_reuse_catalog_gate() -> None:
    hook = _read(".claude/hooks/require-selfverify.sh")
    gates_line = next(
        line for line in hook.splitlines() if line.startswith("REQUIRED_GATES=")
    )
    assert "REUSE-CATALOG" in gates_line
```

- [ ] **Step 2: run — expect FAIL** (proven: `REUSE-CATALOG` absent from the hook).
- [ ] **Step 3: apply the diff** (line 10, exactly the design §4.8.3 one-worder):

```diff
-REQUIRED_GATES="OBSERVABILITY ERROR-SURFACING GROUND-TRUTH CROSS-REFS RED-FIXTURES PATH-PIN BLAST-GREP"
+REQUIRED_GATES="OBSERVABILITY ERROR-SURFACING GROUND-TRUTH CROSS-REFS RED-FIXTURES PATH-PIN BLAST-GREP REUSE-CATALOG"
```

Plus (C3-style applied-sync, header comment after the PATH-PIN/BLAST-GREP sentence, before the
`# exit 2` line):

```markdown
# plus REUSE-CATALOG, owner-authorized 2026-07-08 (dry design §4.8 — Plan catalog-check gate).
```

- [ ] **Step 4: run — expect PASS**; then the behavioural probe (RED→GREEN proof, scratch repo):

```bash
P=/root/clinic-bot-dry-2/others/dry2-acceptance/scratch-repo
rm -rf "$P" && mkdir -p "$P/docs/development/plans" && cd "$P" && git init -q && git config user.email t@t && git config user.name t
printf '# probe\n## Self-verify (gate — Plan)\n- [x] OBSERVABILITY: PASS\n- [x] ERROR-SURFACING: PASS\n- [x] GROUND-TRUTH: PASS\n- [x] CROSS-REFS: PASS\n- [x] RED-FIXTURES: PASS\n- [x] PATH-PIN: PASS\n- [x] BLAST-GREP: PASS\n' > docs/development/plans/2026-01-01-probe.md
git add -A
printf '{"cwd":"%s","tool_input":{"command":"git commit -m x"}}' "$P" | bash /root/clinic-bot-dry-2/.claude/hooks/require-selfverify.sh; echo "exit=$?"
```

Expected: `BLOCKED … missing required gate 'REUSE-CATALOG'`, `exit=2`. Then append
`- [x] REUSE-CATALOG: PASS` to the probe plan, `git add -A`, re-pipe → expected `exit=0`.

- [ ] **Step 5: commit** — `git add .claude/hooks/require-selfverify.sh tests/tooling/dry/test_gate_wiring_drift.py`
  then `git commit -m "feat(dry-2): REUSE-CATALOG added to require-selfverify REQUIRED_GATES (§4.8.3)"`.

**DoD:** pipe-probe exit matrix `2 / 0` as above; drift-lock green.
**Risk/rollback:** revert restores the 7-gate hook (no other consumer of the keyword list —
grep-verified at Plan: only docs/backlog mention it).

---

### Task 4: dev-execute DRY in-flow (§4.8.4)

**Files:**
- Modify: `tests/tooling/dry/test_gate_wiring_drift.py` (append fn)
- Modify: `.claude/skills/dev-execute/SKILL.md` (§2, after the REFACTOR line, line ~30)

- [ ] **Step 1: append the failing test**

```python
def test_dev_execute_has_dry_in_flow() -> None:
    text = _read(".claude/skills/dev-execute/SKILL.md")
    assert "NEVER write the 3rd duplicate" in text
```

- [ ] **Step 2: run — expect FAIL** (proven absent).
- [ ] **Step 3: insert AFTER `- REFACTOR: clean up while green; no new behaviour.`** (final text,
  VERBATIM):

```markdown
- DRY in-flow: NEVER write the 3rd duplicate — extract on the spot in its OWN commit (separate
  from feature commits), add the ast-grep rule + rule-test in the SAME commit (`tooling/dry/
  ast-grep/RULE_TEMPLATE.md`), and update/add the component's `dry`-skill card in that commit
  (autonomous per CLAUDE.md exception 3).
```

- [ ] **Step 4: run — expect PASS**; suite subset green.
- [ ] **Step 5: commit** — `feat(dry-2): dev-execute DRY in-flow rule (§4.8.4)`.

**DoD/rollback:** as pattern above.

---

### Task 5: dev-post-work step 3 «dry gate» + renumber 0–9 (§4.8.5)

**Files:**
- Modify: `tests/tooling/dry/test_gate_wiring_drift.py` (append fn)
- Modify: `.claude/skills/dev-post-work/SKILL.md` (step list line ~16–17; new §3; headings 3→4 …
  8→9; cross-refs lines 9, 57, 62, 70, 81)
- Modify: `.claude/hooks/dev-ledger-gate.sh` (C3 applied-sync — lines 6, 21, 22 message text)

- [ ] **Step 1: append the failing test**

```python
def test_dev_post_work_has_dry_gate_step() -> None:
    text = _read(".claude/skills/dev-post-work/SKILL.md")
    assert "3 dry gate" in text  # the step list
    assert "## 3. Dry gate" in text  # the section
    assert "tooling/dry/check.sh" in text  # names the ONE entry point
    assert "9 close phase" in text  # renumber landed
    assert "steps 1-5" not in text  # stale cross-refs would misdirect fixes
    assert "EXCEPT step 5" not in text
    assert "Step 8 ledger line" not in text
    assert "0–8" not in text
```

- [ ] **Step 2: run — expect FAIL** (proven: no `dry gate` / `check.sh` in the skill today).
- [ ] **Step 3: apply the edits**

(a) Step list (line ~16–17) becomes (C4 — step 6 keeps its current fuller name):

```markdown
`0 verify-gate → 1 /lint → 2 conditional gates → 3 dry gate → 4 /test-quality → 5 /audit →
6 /pr-review-toolkit:review-pr + receiving-code-review → 7 final verify → 8 /commit → 9 close phase`
```

(b) INSERT the new section between §2 and the current §3 (final text — §4.8.5 verbatim with the
C2 applied-sync enumeration matching shipped check.sh):

```markdown
## 3. Dry gate — BLOCKING
Run `tooling/dry/check.sh` (CWD-pinned wrapper): ast-grep scan (canary must hit) → ast-grep
rule-tests (`--skip-snapshot-tests`) → jscpd harness self-test → jscpd gate vs
`tooling/dry/baseline.json` (new-debt-only red; ratchet auto-shrink staged) → registry regen
(staged like `uv.lock`) → SIZE ratchet (`--shrink` then `--check`) → do-or-drop sweep of backlog
`### dry` rows older than 1 month (execute as a dedicated small change or DELETE with «not worth
it»). Unmigrated-site hits → fix before phase end or a `### dry` row; cheap pure moves right here
via `/prove-pure-move` (own commit).
```

(c) Renumber the section headings that follow: `## 3. /test-quality` → `## 4.`,
`## 4. /audit` → `## 5.`, `## 5. /pr-review-toolkit:review-pr` → `## 6.`,
`## 6. Final verify` → `## 7.`, `## 7. /commit` → `## 8.`, `## 8. Close the phase` → `## 9.`.

(d) Cross-ref syncs INSIDE dev-post-work (all part of the authorized renumber):
- line 9: `EXCEPT step 5.` → `EXCEPT step 6.`
- Final-verify body: `After ALL fixes from steps 1-5` → `After ALL fixes from steps 1-6`
- /commit body: `(the changes from steps 1-6)` → `(the changes from steps 1-7)`
- close-phase body: `Record the evidence in the Step 8 ledger line` → `Step 9 ledger line`
- ledger bullet: `one line per step 0–8` → `one line per step 0–9`

(e) `dev-ledger-gate.sh` C3 applied-sync (message/comment text ONLY, zero logic):
- line 6 comment: `dev-post-work §8 greps` → `dev-post-work §9 greps`
- line 21 echo: `dev-post-work §8: grep each doomed filename` → `dev-post-work §9: …`
- line 22 echo: `record it in the Step 8 ledger line` → `record it in the Step 9 ledger line`

- [ ] **Step 4: run — expect PASS**; `uv run pytest tests/tooling/ -q` green. Also verify no other
  stale numeric refs: `grep -n "step 5\|steps 1-5\|0–8\|Step 8" .claude/skills/dev-post-work/SKILL.md .claude/hooks/dev-ledger-gate.sh` → no hits.
- [ ] **Step 5: commit** — `feat(dry-2): dev-post-work step 3 dry gate + renumber 0-9 (§4.8.5)`.

**DoD:** step list has 10 entries 0–9; §3 names check.sh; zero stale refs.
**Risk/rollback:** revert; the ledger hook is completeness-based (step-count-agnostic — verified),
so a half-applied renumber cannot brick commits.

---

### Tasks 6–9: rollout pipeline per edited skill (LOCKED: skill-creator → /harden-skill)

One task per skill, in this order: **T6 dev-design · T7 dev-plan · T8 dev-execute ·
T9 dev-post-work.** Identical steps; run each to completion (own commit) before the next.

**Fallback (design §5.6):** if the skill-creator plugin is missing at Execute, STOP the rollout
tasks only — note it in the hand-off; Tasks 1–5 and 10–11 stand.

- [ ] **Step 1: structure validation**

```bash
cd /root/.claude/plugins/cache/claude-plugins-official/skill-creator/38ae35f99f21/skills/skill-creator && python3 -m scripts.quick_validate /root/clinic-bot-dry-2/.claude/skills/<skill>
```

Expected: `Skill is valid!` (proven live on dev-plan at Plan time).

- [ ] **Step 2: description/trigger pass** (skill-creator §Description Optimization, applied with
  C5): re-read the skill's `description` against its NEW body content and answer in writing (goes
  into the ledger): «does any new step change WHEN this skill must fire?» Expected for all four:
  NO — triggering is stage-routed by `process.md`; verdict recorded, description unchanged. IF a
  description change is genuinely warranted: draft it, generate the 20-query trigger eval set
  (8–10 should-trigger / 8–10 tricky should-not), run
  `python -m scripts.run_loop --eval-set <json> --skill-path <worktree skill> --model <session model> --max-iterations 5 --verbose`
  from the plugin dir, adopt `best_description`, and show the diff.
- [ ] **Step 3: /harden-skill run** — invoke the `harden-skill` Skill with the explicit worktree
  target `/root/clinic-bot-dry-2/.claude/skills/<skill>`. Scope per C6 (spine only):
  - §1 intake: enumerate steps incl. the NEW ones (T1–T5 texts).
  - §2 reality audit: verify every path/command the skill cites — incl. the new refs
    `tooling/dry/check.sh`, `tooling/dry/ast-grep/RULE_TEMPLATE.md`, `docs/system/dry-registry.md`,
    the `dry` skill (all exist — PATH-PIN verified at Plan). Fix stale refs; cite sources.
  - §3 ledger: already present in all four (`## Step ledger` mandates) — confirm the NEW steps are
    covered: dev-post-work's dry gate = a required `Step 3` ledger line for free (one line per
    step 0–9); dev-plan's catalog check = hook-enforced (T3); dev-design's reuse gate → harden may
    extend §11's Step-3 evidence requirement to name the reuse verdict (within the authorized
    enforcement mandate — show the diff); dev-execute's DRY in-flow = covered by §2's TDD ledger
    line.
  - §4/§5: choke-point = commit-gate, ALREADY installed (`dev-ledger-gate.sh` registered in
    settings.json) — do NOT copy/clobber hooks into the MAIN worktree (`$CLAUDE_PROJECT_DIR`
    points at `/root/clinic-bot`!); run the §5 deterministic pipe-test as evidence.
  - §6 static checks: frontmatter valid; <500 lines (largest is dev-plan ~210 post-edit — fine).
  - §7 report: findings + diffs into the session transcript AND the Execute ledger line.
- [ ] **Step 4: re-run the drift-locks** — `uv run pytest tests/tooling/dry/test_gate_wiring_drift.py -q`
  green (harden must not have broken the §4.8 texts).
- [ ] **Step 5: commit** — `chore(dry-2): rollout <skill> — skill-creator pass + harden (§4.8.6)`
  (a no-change pass still commits nothing — record «no diff» in the ledger instead).

**DoD per skill:** validation output + written trigger verdict + harden §7 report + green locks.
**Risk/rollback:** each skill's harden edits are one commit — revert restores the post-T5 state.

---

### Task 10: gate-canary acceptance — the gates actually FIRE

**Files:** none committed. Artifacts (transcripts) under `others/dry2-acceptance/` (gitignored);
evidence lines go into the Execute ledger + hand-off.

- [ ] **Step (a): hook canary against the REAL edited hook** — re-run the Task 3 Step 4 probe
  matrix and additionally the two negative controls:
  - staged plan WITHOUT `REUSE-CATALOG` → `exit=2`, stderr names `REUSE-CATALOG`;
  - same plan WITH the line → `exit=0`;
  - non-plan commit (stage only a `src.txt` in the scratch repo) → `exit=0`;
  - `*-design.md` staged instead → `exit=0` (design exclusion regex).
- [ ] **Step (b): dry-gate green baseline** — `cd /root/clinic-bot-dry-2 && bash tooling/dry/check.sh`
  → exit 0, output contains `ast-grep scan: OK (canary hit)` and `== dry gate: GREEN ==`
  (baseline proven at Plan 2026-07-09).
- [ ] **Step (c): dry-gate violation canary — prove step 3 trips on real debt:**

```bash
cd /root/clinic-bot-dry-2 && printf 'import importlib\n\nimportlib.import_module("apps.lab")\n' > apps/_dry2_canary_probe.py
bash tooling/dry/check.sh; echo "EXIT=$?"          # expected: EXIT=1, output names ban-dynamic-internal-import + "dry gate: RED"
rm apps/_dry2_canary_probe.py
bash tooling/dry/check.sh; echo "EXIT=$?"          # expected: EXIT=0, GREEN again
git status --short                                  # expected: EMPTY (probe gone, regen idempotent)
```

- [ ] **Step (d): record** all outputs verbatim in the Execute ledger (this is the phase's
  acceptance evidence — hand-off gotcha: string-grep ≠ behaviour; these probes ARE the behaviour).

**DoD:** all six probe outcomes match expectations; working tree clean.
**Risk/rollback:** probes are unstaged throwaway files; nothing to roll back. If (c)'s FIRST run
is RED for a reason OTHER than the probe (real new debt) → that is a genuine gate finding: handle
per the gate rules (fix or `### dry` backlog row) before closing the task.

---

### Task 11: final verify + phase close

- [ ] **Step 1:** `cd /root/clinic-bot-dry-2 && uv run pytest tests/tooling/ -q` → all green
  (expected: the 8 dry-1 test files + the new drift-lock, 0 failures).
- [ ] **Step 2:** lint the one Python file:
  `uv run ruff check tests/tooling/dry/test_gate_wiring_drift.py && uv run ruff format --check tests/tooling/dry/test_gate_wiring_drift.py && uv run mypy tests/tooling/dry/test_gate_wiring_drift.py` → clean.
- [ ] **Step 3:** close per `dev-execute` §7 — Execute step-ledger to `docs/development/ledger.md`
  (evidence per task incl. the T10 probe outputs), hand-off update via `dev-hand-off`
  (`NEXT: Post-work`; «⚠️ Owner — proposals» carries the applied-sync list C1/C2/C3 + any harden
  diffs + C7 «gates live only at merge»), backlog row update, separate `git add` / `git commit`.

---

## Spec-coverage map

| Requirement (hand-off SCOPE / design) | Task(s) |
|---|---|
| §4.8.1 dev-design reuse gate | T1 |
| §4.8.2 dev-plan catalog check + REUSE-CATALOG | T2 |
| §4.8.3 hook one-worder | T3 |
| §4.8.4 dev-execute 3rd-duplicate rule | T4 |
| §4.8.5 dev-post-work step 3 + renumber 0–9 | T5 |
| §4.8.6 rollout skill-creator → /harden-skill ×4 | T6–T9 |
| Gate-canary acceptance (hook RED/GREEN + check.sh fires) | T10 (+T3 step 4) |
| «rules without tests rot» insurance (drift-locks) | T1–T5 test fns |
| Suite green + lint | T11 |

No orphan requirement; no orphan task.

## Suggested skill/rule improvements (owner — propose only)

- Logged to `docs/development/process-observations.md` 2026-07-09: (1) multi-phase design texts
  rot between phases (§4.8.5's enumeration predated check.sh `f441a2af`); (2) plan-gate hooks
  resolve repo root from the session cwd — commits into a SIBLING worktree bypass
  `require-selfverify.sh` (inverse of observation #80).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every §4.8 sub-item (1–6) + the hand-off's 3 SCOPE points map to tasks
  (coverage table); terminology (`dry gate`, `REUSE-CATALOG`, ladder) matches design + dry skill.
- [x] COMPLETENESS: PASS — coverage map has no orphans; the two failure branches (plugin missing
  → §5.6 fallback in T6–T9; acceptance RED-for-real-debt → T10 rollback note) are handled; Clarify
  log C1–C12 closes every ambiguity, nothing open, zero owner questions.
- [x] GRANULARITY: PASS — 11 tasks, each one commit + one provable outcome; no placeholder text
  (every edit carries its final verbatim text; every probe its command + expected output).
- [x] DEPENDENCY: PASS — strictly sequential T1→T11 (shared test file; LOCKED edits→rollout→
  acceptance order); no `[P]` claims; no migrations.
- [x] TESTABILITY: PASS — every task states the exact pytest/bash command + expected output
  (FAIL reason, exit codes, output substrings).
- [x] FRESH-EXECUTOR: PASS — anchors quoted, final texts embedded, commands absolute-pathed to
  the worktree; no knowledge outside this plan + the named read-first docs needed.
- [x] SAFETY: PASS — per-task revert lines; probes unstaged; no merge/deploy (owner-gated); the
  ledger hook is renumber-safe (verified completeness-based).
- [N/A] RELOCATIONS: N/A — no file is moved or renamed this phase.
- [x] OBSERVABILITY: PASS — dev-side exemption (design §4.10); the observable surface is the
  drift-lock test + check.sh one-line verdicts + the T10 probe outputs recorded in the ledger; no
  bot code path is touched, so no structlog events apply.
- [N/A] ERROR-SURFACING: N/A — no prod-reachable error path is created (skills/hook/test only);
  the bot process is untouched.
- [x] GROUND-TRUTH: PASS — External-API ledger filled; every external fact proven LIVE this
  session (quick_validate run, hook pipe-probe exit matrix, check.sh full green run, ledger-gate
  read); zero facts deferred to Execute.
- [x] CROSS-REFS: PASS — final grep of this doc: task pointers T1–T11 and C1–C12 verified against
  their targets; the renumber's blast radius grepped repo-wide (dev-post-work internal refs +
  dev-ledger-gate messages — all tasked in T5; obzvon-1 hand-off's «0–8» is a historic record,
  deliberately untouched).
- [x] RED-FIXTURES: PASS — all 7 drift-lock target strings proven ABSENT by live grep 2026-07-09;
  the hook RED fixture proven by live pipe-probe (7-gate hook passes the gate-less plan, exit 0;
  patched copy blocks, exit 2).
- [x] PATH-PIN: PASS — every cited path verified to exist (`ls`/grep this session):
  4 skill files, both hooks, check.sh, test_dry_skill.py, plugin dir, dry-registry.md;
  `tests/tooling/dry/test_gate_wiring_drift.py` + `others/dry2-acceptance/` marked «created by
  Task 1 / Task 3».
- [N/A] BLAST-GREP: N/A — no DI dependency or container graph is touched; the analogous blast
  radius for THIS change (gate-keyword + step-number reference sites) was grepped repo-wide and
  enumerated in T2/T3/T5.
- [x] REUSE-CATALOG: PASS — the §Catalog-check section above names the nearest components
  (test_dry_skill.py pattern · ledger-gate hooks · skill-creator scripts — all reused; no new
  component built).
