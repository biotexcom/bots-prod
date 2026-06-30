---
name: harden-skill
description: Use when an existing skill or slash-command is unreliable — a gate/checklist step gets skipped, or it is not invoked when it should be. Manual-invoke only.
disable-model-invocation: true
allowed-tools: Read Edit Write Grep Bash(git *) Bash(jq *) Bash(chmod *) Bash(printf *) Bash(echo *) Task
---

# harden-skill

Make a gate in an existing skill ENFORCEABLE. The spine below is what is
deterministically provable — do it and verify it. Everything probabilistic (text
gate-form, `--deep` eval) is the Appendix: optional, labeled UNVERIFIED, applied
only on evidence — never the spine, never mandated.

Why: an A/B of gate-form text vs plain text came out null — a one-shot subagent
cannot reproduce the real long-session skip, so the text's benefit is unmeasurable.
The hook is the only part we can prove. Build for what you can verify.

Create one todo per spine step before starting; show every diff (Guardrails).

## Guardrails
- Apply edits, then SHOW the diff — never edit silently.
- Project files only; NEVER edit a global `~/.claude/skills/*` (shared) — propose a rewrite instead.
- `.claude/settings.json`: APPEND to existing hook arrays, never clobber.
- Scope to the target; no unrelated fixes. `.claude/{skills,hooks,settings.json}` + `CLAUDE.md`
  are owner-governed — this is the sanctioned tool, but still show diffs.

---

# Spine (verifiable — always)

## 1. Intake
Read the target in full. Note: skill (`.claude/skills/<n>/SKILL.md`) vs command
(`.claude/commands/<n>.md`); the exact gate-step to enforce; the operator's stated failure.

## 2. Is this gate deterministically enforceable?
Enforceable IFF the gate can emit a **checkable artifact** at an **interceptable
choke-point** (the next irreversible action — usually `git commit`).
- NO (no artifact, or no tool-call choke-point) → STOP enforcing. Say so in the report;
  offer best-effort text only (Appendix), labeled "unverified". Do not claim a guarantee.
- YES → continue.

## 3. Make the gate emit the artifact (the one load-bearing text change)
Edit the gate to REQUIRE writing a marked artifact (a `## <Name>` block or file) with a
per-item verdict, and to forbid the next action until it exists. Keep it concise: "create
one todo per item" + the checklist + "write the block". No red-flags table / flowchart /
why-prose (those are Appendix). Strip `MANDATORY/ALWAYS/NEVER` inflation.

## 4. Write the enforcement hook
Mechanism: commit-gate → global `.claude/settings.json` `PreToolUse` matcher `Bash`; or
skill-run-scoped → target frontmatter `hooks:{Stop:[...]}`. Use **`exit 2`** — the only path
immune to the allow-list bypass (`permissionDecision:"deny"` is ignored when the tool is
allow-listed). Read stdin JSON, NOT `$TOOL_INPUT`:
```bash
#!/bin/bash
INPUT=$(cat)
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
printf '%s' "$CMD" | grep -qE '<trigger>' || exit 0     # fast-exit, silent on non-target
# resolve repo root from .cwd; read the STAGED artifact via `git show :file`;
# scope any unchecked-box scan to the gate's section only (awk)
[ -z "$PROBLEMS" ] && exit 0                              # satisfied → silent
{ echo "BLOCKED — <what + why>:"; echo "$PROBLEMS"; echo
  echo "This is an AUTOMATED QUALITY GATE, not a user denial. Continue autonomously:"
  echo "1. <run the gate>  2. <write the artifact>  3. re-run the same command"; } >&2
exit 2
```
Register by APPENDING to `PreToolUse>Bash>hooks`:
`{ "type":"command", "command":"\"$CLAUDE_PROJECT_DIR\"/.claude/hooks/<n>.sh", "timeout":5 }`; then `chmod +x`.

## 5. Verify the hook deterministically — THIS is the proof (never a subagent A/B)
Pipe fake JSON, read exit codes (all three must match before claiming done). The PRESENT→0
case also proves the gate's artifact format matches what the hook checks. Include `cwd` in the
JSON — the real PreToolUse input carries it, and a hook that reads staged files needs the repo root:
```bash
echo '{"cwd":"<repo-root>","tool_input":{"command":"<target cmd>"}}' | .claude/hooks/<n>.sh; echo "exit=$?"  # artifact MISSING → want 2
# stage/point at the artifact, then re-run the same line                                                     # artifact PRESENT → want 0
echo '{"cwd":"<repo-root>","tool_input":{"command":"<unrelated cmd>"}}' | .claude/hooks/<n>.sh; echo "exit=$?"  # non-target    → want 0
```

## 6. Static checks (cheap, verifiable)
frontmatter valid (`name` = letters/digits/hyphens; ≤1024 chars) · body <500 lines · no
ASCII-art / persona padding · `description` = "Use when…" CONDITIONS only, NO workflow paraphrase
(a workflow summary makes Claude follow the description and skip the body) · references one level deep.

## 7. Report — state plainly what you did
Tell the operator concretely: the hook installed (script path · which action it gates · where
registered) · the §5 test results (the three exit codes) · the §6 static-check results · what
changed in the target gate · the full diff. Verification = this deterministic test + the static
checks; do NOT run a subagent A/B (null for skip-failures — Appendix-only). State anything skipped and why.

---

# Appendix — UNVERIFIED best-effort (apply ONLY on evidence; never mandate)

**Text gate-form** — add ONLY if a baseline actually reproduced the skip (else it is bloat):
1. Baseline: 5+ single-shot subagents (Task), skill as system prompt + a tempting task + a
   no-guidance control. Control doesn't fail → nothing to fix, STOP. (For skip-in-long-session
   failures this is usually null — the subagent harness cannot reproduce it.)
2. Match the form to the failure (wrong form backfires): discipline-skip → prohibition +
   rationalization table + red-flags; wrong-shaped output → positive recipe (state what the
   output IS); omitted element → a REQUIRED slot in the template; condition-dependent →
   a conditional on an observable predicate. No nuance clauses.
3. GREEN: rerun the baseline WITH the rewrite; keep the change only if the skip-rate drops.

**`--deep`** — ONLY for a *model-triggered* skill whose failure reproduces in a subagent
(under-trigger / wrong-shaped output). Pointless for process-invoked gate skills (e.g. `dev-*`):
null at high cost; the §5 hook test is the real verification. Reuses skill-creator (never reinvent):
```bash
SC=~/.claude/plugins/marketplaces/anthropic-agent-skills/skills/skill-creator
[ -d "$SC" ] || echo "skill-creator not installed — --deep unavailable"
( cd "$SC" && python -m scripts.run_loop --eval-set <20-trigger-evals.json> \
    --skill-path <target> --model <session-model-id> --max-iterations 5 --verbose )  # 60/40 train/held-out → best_description
( cd "$SC" && python -m scripts.aggregate_benchmark <workspace>/iter-N --skill-name <name> )  # with-skill vs baseline + grader agent
# eval-viewer/generate_review.py --static <out.html> for human review; optional PreCompact/PostCompact re-inject in long sessions
```
