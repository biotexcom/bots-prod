---
name: harden-skill
description: Use when an existing skill, slash-command, .claude/rules/* rule, or hook is unreliable — its steps get silently skipped, its content is stale or wrong, a rule's promise has no enforcement, a hook false-fires or misses, or it is not invoked when it should be.
allowed-tools: Read Edit Write Grep Bash(git *) Bash(jq *) Bash(chmod *) Bash(cp *) Bash(printf *) Bash(echo *) Bash(cat *) Task WebSearch WebFetch
---

# harden-skill

Take ANY skill, slash-command, `.claude/rules/*` rule, or hook (content-agnostic — its
instructions don't matter) and perfect it so the model cannot SILENTLY skip a step, and so its
content is actually correct/current. Per-type mechanics: §Artifact types.

**The honest guarantee:** every step is accounted for at the end — `DONE + evidence` or
`SKIP + reason` — and a hook forbids finishing until that ledger is complete. A skip is never
silent; it is explicit and carries a reason.

**The ceiling (state it; never oversell):** the hook enforces that the ledger is PRESENT and
COMPLETE, not that each entry is TRUE — a model can still write a false `DONE`. No mechanism
verifies "did you really do it". So: **no silent skip; NOT "guaranteed genuine".**

Enforcement uses the **bundled, pre-tested hook scripts** in `${CLAUDE_SKILL_DIR}/scripts/` —
copy them VERBATIM and configure by env; never hand-write hook bash (that is the one class of
bug — a mis-transcribed template — this design removes).

Spine = what is deterministically verifiable. Appendix = unverified best-effort.
Create one todo per spine step; show every diff (Guardrails).

## Routing — this skill vs its neighbours (each is MANDATORY, not advisory)
- CREATE a new skill → ALWAYS via `skill-creator` (structure + description-triggering
  optimization + evals). A hand-rolled new skill is a defect.
- WRITE/edit skill prose → ALWAYS read `superpowers:writing-skills` first (style +
  pressure-testing the wording; it is a plugin — read-only, never edit it). Where it disagrees
  with the official docs fetched in §0, the docs win.
- REPAIR an unreliable / stale / skipped skill, command, rule, or hook → THIS skill, full spine.

## Guardrails
- Apply edits, then SHOW the diff — never silently.
- Project files only; NEVER edit a global `~/.claude/skills/*` (shared) — propose a rewrite instead.
- `.claude/settings.json`: APPEND to existing hook arrays, never clobber.
- Scope to the target. `.claude/{skills,hooks,settings.json}` + `CLAUDE.md` are owner-governed —
  this is the sanctioned tool, but still show diffs.
- `.claude/rules/*` and `CLAUDE.md` repairs: apply ONLY after the owner's explicit go for that
  specific change — propose first, never land them in the same breath as the diagnosis.

---

# Spine (verifiable — always)

## 0. Live sources — every invocation (MANDATORY, first)
Fetch TODAY's guidance before touching the target; model memory is never a source:
- Claude Code / skill / hook / plugin mechanics → live official docs via a `claude-code-guide` agent.
- External-world claims → WebSearch, verified at the primary source. Community patterns →
  optional input; re-verify each against a primary source before adopting. (Library-API claims
  inside the target → `context7`, conditional — see §2.)
Mirror rule: NO fetched fact (a limit, a version, a "current" number) is hardcoded into the repaired
artifact — numbers rot when the docs change; write a live-lookup instruction into the artifact
instead. Dated snapshots belong in reports/journals only.
Then write the work marker `others/harden/marker.md` — three lines: `target: <path>` ·
`date: <today>` · `docs-fetch: <source url>`. The write-gate hook
(`require-harden-marker.sh`) BLOCKS every Edit/Write into `.claude/{skills,commands,rules,hooks}/`
while this marker is absent — repairs cannot bypass this pipeline silently. Delete the marker at §7.

## Artifact types — what RED and enforcement mean per type

| Target | Defect proof (RED, BEFORE editing) | Enforcement shape |
|---|---|---|
| skill / slash-command | zero-context executability probe fails on the old wording | full spine: ledger (§3) + choke-point hook (§4) |
| `.claude/rules/*` rule | an absolute promise with no guard (grep: no test/hook enforces it) | a deterministic guard (drift-lock test or hook) — or reword the promise into guidance |
| hook script | scenario battery REDs: fires when it must · silent when it must not · quoted/heredoc text does not false-trip · post-fix run passes | fix + keep the battery as the §5-style proof (fake stdin JSON, expected exit codes) |

Per-type deep references (open ONLY the one matching the target; each ≤500 lines — house cap,
enforced by `tests/test_skill_size_drift.py`; split by topic keeping the name prefix, e.g.
`claude-md-*`; parts carry no frontmatter):
- A skill / its parts → [skills.md](skills.md) (triggering mechanics, frontmatter map,
  invocation-health-first recipe — the most common target).
- CLAUDE.md / memory file → [claude-md.md](claude-md.md) (loading chain, imports, tool map,
  content routing tree, RED set; recipe routes through the `claude-md-management` plugin).
- `.claude/rules/*` rule → [rules.md](rules.md) (paths-scoping mechanics, promise-without-guard
  RED set, InstructionsLoaded debugging).
- Slash command → [commands.md](commands.md) (merged-with-skills mechanics, when to migrate to
  skill form).
- Hook script / registration → [hooks.md](hooks.md) (stdin contract, exit-code traps, matcher
  rules, the scenario-battery standard).
- Editing THIS skill → finish with [self-check.md](self-check.md) (deterministic re-verification
  battery; the repairman repairs himself by his own pipeline).

**Repair pipeline (every repair, any type):** §0 sources → §1 intake → §2 reality audit → prove the
defect BEFORE editing (RED above; a defect you cannot demonstrate is a proposal, not a repair) →
edit → the SAME experiment goes GREEN. Probe cost scales with the edit: a 3-line insertion gets a
single-agent simulated-state probe, never a full stage simulation. GREEN probes run in a SEPARATE
fresh zero-context agent (cheapest adequate tier) — the fixer never grades its own repair. Commit
with an explicit pathspec, stage and commit in SEPARATE Bash calls; journal the repair
(process-observations / apply journal).

## 1. Intake — enumerate steps + claims
Read the target in full. Extract: (a) its STEPS (numbered or implied — whatever they are);
(b) everything it CLAIMS or REFERENCES — files, commands, tools, library/API/service names,
versions, "current/latest" assertions.

## 2. Reality audit — make its content actually correct
Verify every reference against reality; fix what is stale/wrong and cite the source in the report:
- **in-repo** (files / functions / commands / paths) → `grep` the repo; confirm they exist & match.
- **external** (library APIs, SDK signatures, service behaviour, version / "current" claims) →
  research via `context7` (MANDATORY for every library-API claim the target teaches — e.g. an
  aiogram/asyncpg skill) / `WebSearch` / `WebFetch` — never trust model memory.
- **executability** — is each instruction runnable as written? (paths resolve, commands valid).

## 3. Per-step ledger — the accountability artifact
Rewrite the skill so its FINAL step REQUIRES emitting a ledger, one line per step:
`- [x] Step N: DONE — <evidence>` OR `- [skip] Step N: SKIPPED — <reason>`. No item left `- [ ]`;
forbid finishing until the ledger covers every step. Concise: "create one todo per step" + the
ledger requirement. No red-flags table / flowchart / why-prose (Appendix).

## 4. Choke-point + install the bundled hook
**No interceptable choke-point AND no artifact** (a pure style/judgment skill — no steps, no file
output, no commit) → **STOP: not deterministically enforceable.** Do §2 + §6 only, create NO hook,
report "best-effort only". Never fake a gate.

Otherwise pick the choke-point and INSTALL the matching bundled script (copy verbatim, configure by env):
- **Skill ends in a `git commit`** (`dev-*`, most workflow skills) → **commit-gate**. ROBUST, proven. ← prefer.
  ```bash
  cp "${CLAUDE_SKILL_DIR}/scripts/commit-ledger-gate.sh" "$CLAUDE_PROJECT_DIR/.claude/hooks/"
  chmod +x "$CLAUDE_PROJECT_DIR/.claude/hooks/commit-ledger-gate.sh"
  ```
  APPEND to `.claude/settings.json` `PreToolUse>Bash>hooks` (env carries the per-skill config):
  ```json
  { "type":"command",
    "command":"LEDGER_GLOB='^docs/<area>/.*\\.md$' LEDGER_HEADING='Step ledger' \"$CLAUDE_PROJECT_DIR\"/.claude/hooks/commit-ledger-gate.sh",
    "timeout":5 }
  ```
- **No commit** (arbitrary skill) → **Stop-gate** (ledger in a known FILE; never the transcript).
  ```bash
  cp "${CLAUDE_SKILL_DIR}/scripts/stop-ledger-gate.sh" "$CLAUDE_PROJECT_DIR/.claude/hooks/"
  chmod +x "$CLAUDE_PROJECT_DIR/.claude/hooks/stop-ledger-gate.sh"
  ```
  Register in the TARGET skill's frontmatter (env carries the ledger path):
  ```yaml
  hooks:
    Stop:
      - hooks:
          - type: command
            command: "LEDGER_FILE='.harden/ledger-<skill>.md' ${CLAUDE_PROJECT_DIR}/.claude/hooks/stop-ledger-gate.sh"
  ```
  Loop-guard (counter capped at 2) is built into the script — it does NOT depend on the
  undocumented `stop_hook_active`. The live Stop-block is doc-confirmed but not locally testable —
  verify on first real non-commit use.

Both scripts read stdin JSON (NOT `$TOOL_INPUT`), block via `exit 2` (commit) / `{"decision":"block"}` (Stop).

## 5. Verify the hook deterministically — THIS is the proof (never a subagent A/B)
Pipe fake JSON (set the SAME env you registered) and read exit/output; ALL must match before "done":
```bash
# commit-gate (export LEDGER_GLOB / LEDGER_HEADING first; stage a matching file):
echo '{"cwd":"<root>","tool_input":{"command":"git commit -m x"}}' | .claude/hooks/commit-ledger-gate.sh; echo $?
#   ledger MISSING → 2 · COMPLETE → 0 · no-matching-file commit → 0 · non-commit → 0
# stop-gate (export LEDGER_FILE):
echo '{"cwd":"<root>"}' | .claude/hooks/stop-ledger-gate.sh
#   ledger MISSING/incomplete → {"decision":"block"} · COMPLETE → empty · 3rd consecutive block → empty (loop cap)
```

## 6. Static checks (cheap, verifiable)
frontmatter valid (`name` letters/digits/hyphens; `description` within the CURRENT official limits —
numbers come from the §0 fetch, never from memory) · body under the CURRENT official SKILL.md
ceiling (§0) · no ASCII-art / persona padding · `description` = "Use when…" CONDITIONS only, no
workflow paraphrase · references one level deep.
Oversized target → split DATA into one-level reference files (the `dry` cards pattern): each part
serves ONE lookup purpose, is linked from SKILL.md with what-it-contains + when-to-load, and carries
NO frontmatter (one skill = one frontmatter, in SKILL.md). House cap — ours to own, not a doc fact:
≤500 lines per part (a loaded part costs context exactly like a SKILL.md). PROSE is shortened,
never sharded.

## 7. Report — state plainly what you did
steps enumerated · reality-audit findings + fixes (with sources) · the ledger requirement added ·
which bundled hook installed (commit/stop · its env config · where registered) · the §5 test
outputs · the full diff. Verification = this deterministic test + the static checks; NO subagent A/B.
State anything skipped and why.

---

# Appendix — UNVERIFIED best-effort (apply ONLY on evidence; never mandate)

**Text gate-form** — add ONLY if a baseline reproduced the skip (else it is bloat):
1. Baseline: 5+ single-shot subagents (Task), skill as system prompt + a tempting task + a
   no-guidance control. Control doesn't fail → nothing to fix, STOP. (For skip-in-long-session
   failures this is usually null — the subagent harness cannot reproduce it.)
2. Match the form to the failure (wrong form backfires): discipline-skip → prohibition +
   rationalization table + red-flags; wrong-shaped output → positive recipe; omitted element →
   a REQUIRED slot in the template; condition-dependent → a conditional on an observable predicate.
3. GREEN: rerun the baseline WITH the rewrite; keep only if the skip-rate drops.

**`--deep`** — ONLY for a *model-triggered* skill whose failure reproduces in a subagent.
Pointless for process-invoked gate skills — null at high cost; the §5 hook test is the real
verification. Reuses skill-creator (never reinvent):
```bash
SC=~/.claude/plugins/marketplaces/anthropic-agent-skills/skills/skill-creator
[ -d "$SC" ] || echo "skill-creator not installed — --deep unavailable"
( cd "$SC" && python -m scripts.run_loop --eval-set <20-trigger-evals.json> \
    --skill-path <target> --model <session-model-id> --max-iterations 5 --verbose )
( cd "$SC" && python -m scripts.aggregate_benchmark <workspace>/iter-N --skill-name <name> )
```
