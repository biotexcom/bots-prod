---
name: harden-skill
description: Use when an existing skill or slash-command is unreliable — its steps get skipped, a gate or checklist is ignored, or Claude fails to invoke it when it should. Manual-invoke only.
disable-model-invocation: true
allowed-tools: Read Edit Write Grep Bash(git *) Bash(jq *) Bash(chmod *) Bash(printf *) Bash(echo *) Task
---

# harden-skill

Take an EXISTING skill or command and make it reliably do its job. Two failure
modes are fixed together:
- **Under-trigger** — Claude never invokes it (weak `description`).
- **Step-skip** — it triggers but a gate/checklist step is silently dropped.

This skill is itself written in gate-form and eats its own dogfood. **Violating
the letter of a step is violating its spirit** — no "I did it in my head".

## STEP 0 — make a todo per step (MANDATORY, before anything)
Create ONE todo for each Core step (1–9) below. Do not start step 1 until the
todos exist. The unchecked todos are your visible proof that nothing was skipped.
If `--deep` was passed, add the deep todos too.

## Why this works (so you don't shortcut it)
A gate gets skipped for three documented reasons, and each Core step kills one:
recency (gate buried at the end) · passive framing (a heading reads as
description, not an action) · no artifact (skipping is invisible and costless).
The only DETERMINISTIC fix is a hook; everything else lowers probability. So a
true gate gets BOTH a gate-form rewrite AND a hook.

---

## Inputs
`$1` = path or name of the target skill/command. Flags:
- `--deep` — add measured eval + trigger-optimization (heavy; reuses skill-creator).
- `--no-baseline` — skip the baseline micro-test ONLY when the failure was already
  observed; you MUST state that observation in the report.
- `--hook=global|frontmatter|none` — enforcement placement (default: auto per gate).

## Guardrails (read before editing anything)
- Apply edits, then SHOW the diff. Never edit silently.
- Project skills only. NEVER edit a global `~/.claude/skills/*` file (shared across
  projects) — for those, output a proposed rewrite for the owner instead.
- `.claude/settings.json`: ADD to existing hook arrays, never clobber.
- Scope strictly to the target. Do not bundle unrelated fixes.
- `.claude/skills/*`, `.claude/hooks/*`, `.claude/settings.json`, `CLAUDE.md` are
  owner-governed — this skill is the owner-sanctioned tool to edit them; still show diffs.

---

# Core pipeline (always)

## 1. Intake
Read the target file in full. Detect: skill (`.claude/skills/<n>/SKILL.md`) vs
command (`.claude/commands/<n>.md`); line count; frontmatter validity. Capture the
operator's stated failure if given (e.g. "§6 self-verify is skipped").

## 2. Classify the failure — pick the RIGHT form (do NOT default to prohibition)
Prohibition + rationalization tables fix ONE failure type and BACKFIRE on others.
Classify, then choose the form. Record the verdict in the report.

| Baseline failure | Right form | Wrong form |
|---|---|---|
| Knows the rule, skips it under pressure (discipline-skip) | Prohibition + rationalization table + red-flags | soft "prefer/consider" |
| Complies but output has wrong shape (bloated, buried verdict) | Positive recipe/contract: state what the output IS, in order | prohibition list |
| Omits a required element it already produces | Structural: a REQUIRED field/slot in the template | prose reminder |
| Behavior should depend on a condition | Conditional keyed to an observable predicate | unconditional rule + exemptions |

No nuance clauses ("don't X unless…") — they reopen negotiation. Express a real
exception as its own conditional on an observable predicate.

## 3. Baseline micro-test — RED (skippable only with `--no-baseline` + justification)
Prove the failure exists before "fixing" it. Cheap proxy for full scenarios:
- Spawn **5+ single-shot subagents** (Task) whose system prompt = the realistic
  context the guidance lives in (the actual skill body), user message = a task that
  TEMPTS the failure. Include **one no-guidance control** (no skill).
- If the control does NOT exhibit the failure → there is nothing to fix; STOP.
- Read EVERY flagged output by hand (template echoes masquerade as hits).
- Record: skip-rate, and the verbatim rationalizations agents used.
Variance is a metric — 5 different interpretations means the wording isn't binding.
**Artifact:** baseline numbers + rationalizations, written into the report.

## 4. Rewrite the gate(s) to the chosen form
For a discipline-skip gate, the gate-form is:
- Open with "Create one todo per item below before doing anything else."
- Require an **artifact / evidence** the gate produces (e.g. a filled PASS block
  written to a file) — so skipping is detectable.
- Put it on the **critical path**: "<next action> is FORBIDDEN until every item is
  PASS or N/A-with-reason."
- ONE clear BLOCKING marker + the WHY (one sentence). Do not shout elsewhere.
- A small rationalization table (the excuses harvested in step 3 → reality).
- A red-flags list of "you're about to skip" thoughts.
- A 4-node flowchart ONLY at the decision point (produce → gate → all PASS? →
  no: fix & re-run / yes: proceed). Never a flowchart for reference material.
Strip `MANDATORY/ALWAYS/NEVER` inflation elsewhere — emphasis everywhere = emphasis
nowhere. Explain the WHY instead of shouting.
**Artifact:** the edited body (shown in the diff).

## 5. Description audit (fixes under-trigger AND a skip cause)
Only the `description` loads at session start — it is the sole basis for "invoke or
not". Rewrite it:
- "Use when …", third person, triggering CONDITIONS only.
- **Remove any workflow summary** — a description that paraphrases the steps makes
  Claude follow the description INSTEAD of reading the body, and skip the rest.
- Cover keywords/symptoms an agent would search for.
- Calibrate pushiness (Claude under-triggers): make it clearly applicable, without lying.
**Artifact:** before/after description in the report.

## 6. Standard alignment (agentskills.io)
Check and fix: frontmatter valid (two required fields, ≤1024 chars), `name` is
letters/digits/hyphens, no ASCII-art / persona padding, body <500 lines, references
one level deep with a pointer on when to read them.
**Artifact:** pass/fix checklist.

## 7. Enforcement hook — the deterministic backstop
ONLY for a gate whose artifact is mechanically checkable. Pick the mechanism:
- **commit-gate** (artifact must exist before a commit) → **global**
  `.claude/settings.json`, `PreToolUse` matcher `Bash`. Use `exit 2` — it is the only
  path immune to the allow-list bypass (a `permissionDecision:"deny"` is silently
  ignored when the tool is allow-listed, and `git commit:*` is allow-listed here).
- **skill-run-scoped** (don't let the skill finish without the artifact) →
  frontmatter `hooks: { Stop: [...] }` on the target (active only while it runs).
- `--hook=none` → skip (text-only hardening; say so in the report).

Hook script rules (stdin JSON, NOT `$TOOL_INPUT`):
```bash
#!/bin/bash
INPUT=$(cat)
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
printf '%s' "$CMD" | grep -qE '<trigger>' || exit 0     # fast-exit, silent
# ... resolve repo root from .cwd; read the STAGED artifact via `git show :file`;
#     scope any unchecked-box scan to the gate's section only (awk) ...
[ -z "$PROBLEMS" ] && exit 0                              # satisfied → silent
{ echo "BLOCKED — <what + why>:"; echo "$PROBLEMS"; echo
  echo "This is an AUTOMATED QUALITY GATE, not a user denial. Continue autonomously:"
  echo "1. <run the gate>  2. <write the artifact>  3. re-run the same command"; } >&2
exit 2
```
Register in `settings.json` by APPENDING to the existing `PreToolUse>Bash>hooks`
array: `{ "type":"command", "command":"\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/<n>.sh", "timeout":5 }`.
`chmod +x` the script.

**AUTO-TEST both branches before claiming done** (pipe fake JSON):
```bash
echo '{"tool_input":{"command":"<matching cmd>"}}' | .claude/hooks/<n>.sh; echo "exit=$?"  # expect 2 when artifact missing
echo '{"tool_input":{"command":"<non-matching>"}}' | .claude/hooks/<n>.sh; echo "exit=$?"  # expect 0
```
**Artifact:** hook script + registration + the two test outputs in the report.

## 8. Verification micro-test — GREEN
Rerun the step-3 scenario WITH the rewrite (same 5+ reps). Show the skip-rate
dropped. If it didn't, the wording isn't binding — return to step 4, do not ship.
**Artifact:** after-numbers vs baseline.

## 9. Report + diff
Output: failure classification · baseline→after skip-rate · hook test results ·
the full diff of every file touched, for owner review. State anything skipped and why.

---

# `--deep` (only when asked; reuses skill-creator, never reinvents)
Locate skill-creator first; if absent, say so and skip `--deep`:
```bash
SC=~/.claude/plugins/marketplaces/anthropic-agent-skills/skills/skill-creator
[ -d "$SC" ] || echo "skill-creator not installed — --deep unavailable"
```
All `python -m scripts.*` runs execute FROM `$SC` (that's where the `scripts/` package lives).

- **Full eval/benchmark:** with-skill vs baseline subagent runs (Task) → `grader` agent
  (`$SC/agents/grader.md`) writes `grading.json` per run → aggregate + human review:
  ```bash
  ( cd "$SC" && python -m scripts.aggregate_benchmark <workspace>/iteration-N --skill-name <name> )
  ( cd "$SC" && nohup python eval-viewer/generate_review.py <workspace>/iteration-N \
      --skill-name <name> --benchmark <workspace>/iteration-N/benchmark.json --static <out.html> )
  ```
- **Measured trigger-optimization** (ONLY for model-triggered skills — SKIP for process-route
  skills like `dev-*`, invoked explicitly, nothing to optimize):
  ```bash
  ( cd "$SC" && python -m scripts.run_loop --eval-set <20-trigger-evals.json> \
      --skill-path <target> --model <session-model-id> --max-iterations 5 --verbose )
  ```
  20 queries (should / should-not, tricky near-misses), 3× each, 60/40 train/held-out,
  picks `best_description` by held-out (anti-overfit). Apply it; show before/after + scores.
- **Compaction resilience:** optional `PreCompact`/`PostCompact` hook re-injecting the
  target after a compaction (skills lose influence post-compact in long sessions).

---

# Done means
All step 1–9 todos checked · the hook (if any) passed BOTH test branches with shown
output · the verification micro-test shows a real skip-rate drop · the diff is shown.
No "should pass" — claim done only on the evidence you just produced.
