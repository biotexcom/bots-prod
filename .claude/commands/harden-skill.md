---
name: harden-skill
description: Use when an existing skill or slash-command is unreliable — its steps get silently skipped, its content is stale or wrong, or it is not invoked when it should be. Manual-invoke only.
disable-model-invocation: true
allowed-tools: Read Edit Write Grep Bash(git *) Bash(jq *) Bash(chmod *) Bash(printf *) Bash(echo *) Bash(cat *) Task WebSearch WebFetch
---

# harden-skill

Take ANY skill (content-agnostic — its instructions don't matter) and perfect it so the
model cannot SILENTLY skip a step, and so its content is actually correct/current.

**The honest guarantee:** every step is accounted for at the end — `DONE + evidence` or
`SKIP + reason` — and a hook forbids finishing until that ledger is complete. So a skip is
never silent; it is explicit and carries a reason.

**The ceiling (state it; never oversell):** the hook enforces that the ledger is PRESENT and
COMPLETE, not that each entry is TRUE — a model can still write a false `DONE`. No mechanism
verifies "did you really do it" (an A/B proved text alone cannot force genuine execution). So:
**no silent skip; NOT "guaranteed genuine".**

Spine = what is deterministically verifiable. Appendix = unverified best-effort.
Create one todo per spine step; show every diff (Guardrails).

## Guardrails
- Apply edits, then SHOW the diff — never silently.
- Project files only; NEVER edit a global `~/.claude/skills/*` (shared) — propose a rewrite instead.
- `.claude/settings.json`: APPEND to existing hook arrays, never clobber.
- Scope to the target. `.claude/{skills,hooks,settings.json}` + `CLAUDE.md` are owner-governed —
  this is the sanctioned tool, but still show diffs.

---

# Spine (verifiable — always)

## 1. Intake — enumerate steps + claims
Read the target in full. Extract: (a) its STEPS (numbered or implied — whatever they are);
(b) everything it CLAIMS or REFERENCES — files, commands, tools, library/API/service names,
version numbers, "current/latest" assertions.

## 2. Reality audit — make its content actually correct
Verify every reference against reality; fix what is stale/wrong and cite the source in the report:
- **in-repo** (files / functions / commands / paths) → `grep` the repo; confirm they exist & match.
- **external** (library APIs, SDK signatures, service behaviour, version / "current" claims) →
  research via `context7` / `WebSearch` / `WebFetch` — never trust model memory (it lags releases).
- **executability** — is each instruction runnable as written? (paths resolve, commands valid).

## 3. Per-step ledger — the accountability artifact
Rewrite the skill so its FINAL step REQUIRES emitting a ledger, one line per step:
`- [x] Step N: DONE — <evidence>` OR `- [skip] Step N: SKIPPED — <reason>`. No item left `- [ ]`;
forbid finishing until the ledger covers every step. Keep it concise: "create one todo per step"
+ the ledger requirement. No red-flags table / flowchart / why-prose (those are Appendix).

## 4. Choke-point + enforcement hook
**No interceptable choke-point AND no artifact** (a pure style/judgment skill — no steps, no file
output, no commit) → **STOP: not deterministically enforceable.** Do the reality audit (§2) +
static checks (§6) only, create NO hook, report "best-effort only". Never fake a gate.
Otherwise pick where "finishing" is interceptable, then install the matching hook (templates below):
- **Skill ends in a `git commit`** (`dev-*` and most workflow skills) → **commit-gate**
  (PreToolUse/Bash; ledger lives in the committed file). ROBUST, proven. ← prefer this.
- **No commit** (arbitrary skill) → **Stop-gate** (ledger in a known file
  `.harden/ledger-<skill>.md`; the hook reads that FILE — never the transcript, which is
  undocumented/fragile). Loop-guard = `stop_hook_active` (community-confirmed, NOT in official
  docs — do not depend on it alone) AND a counter file capped at 2. The live Stop-block is
  doc-confirmed but not locally testable — verify on first real non-commit use.

Register by APPENDING to `PreToolUse>Bash>hooks` (commit) or the target's frontmatter
`hooks:{Stop:[...]}` (Stop); `chmod +x`. Read stdin JSON, NOT `$TOOL_INPUT`.

## 5. Verify the hook deterministically — THIS is the proof (never a subagent A/B)
Pipe fake JSON, read exit/output; ALL branches must match before claiming done:
- commit-gate: ledger MISSING → exit 2 · PRESENT & complete → exit 0 · non-commit/no-ledger-file commit → exit 0.
- Stop-gate: no/incomplete ledger → `{"decision":"block"}` · complete → empty/allow · loop-guard (counter≥2 or `stop_hook_active`) → allow.

## 6. Static checks (cheap, verifiable)
frontmatter valid (`name` letters/digits/hyphens; ≤1024 chars) · body <500 lines · no
ASCII-art / persona padding · `description` = "Use when…" CONDITIONS only, no workflow paraphrase
(a workflow summary makes Claude follow the description and skip the body) · references one level deep.

## 7. Report — state plainly what you did
steps enumerated · reality-audit findings + fixes (with sources) · the ledger requirement added ·
the hook installed (script path · choke-point · where registered) · the §5 test outputs · the full
diff. Verification = this deterministic test + the static checks; do NOT run a subagent A/B (null
for skip-failures — Appendix-only). State anything skipped and why.

---

# Hook templates (fill `<…>`; both proven deterministically)

**commit-gate** — ledger in the committed doc (`exit 2` is immune to the git-commit allow-list bypass):
```bash
#!/bin/bash
INPUT=$(cat)
CMD=$(printf '%s' "$INPUT" | jq -r '.tool_input.command // empty')
printf '%s' "$CMD" | grep -qE 'git[[:space:]]+commit' || exit 0          # only commits
ROOT=$(git -C "$(printf '%s' "$INPUT" | jq -r '.cwd // "."')" rev-parse --show-toplevel 2>/dev/null) || exit 0
FILES=$(git -C "$ROOT" diff --cached --name-only 2>/dev/null | grep -E '<ledger-path-glob>' || true)
[ -z "$FILES" ] && exit 0                                                 # not a gated commit
probs=""
while IFS= read -r f; do [ -z "$f" ] && continue
  blob=$(git -C "$ROOT" show ":$f" 2>/dev/null) || continue
  printf '%s' "$blob" | grep -q '^## <Ledger-Heading>' || { probs="$probs $f:no-ledger"; continue; }
  sec=$(printf '%s\n' "$blob" | awk '/^## <Ledger-Heading>/{i=1;print;next} i&&/^## /{i=0} i{print}')
  printf '%s' "$sec" | grep -qE '^[[:space:]]*- \[ \]' && probs="$probs $f:unchecked"
done <<EOF
$FILES
EOF
[ -z "$probs" ] && exit 0
{ echo "BLOCKED — incomplete ledger: $probs"; echo "Fill every step (DONE+evidence / SKIP+reason), git add, re-run."; } >&2
exit 2
```
**Stop-gate** — ledger in a known file; counter loop-guard (verified 4/4 + counter):
```bash
#!/bin/bash
INPUT=$(cat)
ROOT=$(printf '%s' "$INPUT" | jq -r '.cwd // empty'); [ -z "$ROOT" ] && ROOT="${CLAUDE_PROJECT_DIR:-.}"
LEDGER="$ROOT/.harden/ledger-<skill>.md"; CNT="$ROOT/.harden/.stopcount"
[ "$(printf '%s' "$INPUT" | jq -r '.stop_hook_active // false')" = "true" ] && { rm -f "$CNT"; exit 0; }
incomplete(){ [ ! -f "$LEDGER" ] || grep -qE '^[[:space:]]*- \[ \]' "$LEDGER"; }
if incomplete; then
  n=$(cat "$CNT" 2>/dev/null || echo 0)
  [ "$n" -ge 2 ] && { rm -f "$CNT"; exit 0; }                            # gave 2 chances; never loop forever
  echo $((n+1)) > "$CNT"
  jq -n '{decision:"block", reason:"Step ledger .harden/ledger-<skill>.md missing/incomplete — one line per step (DONE+evidence or SKIP+reason), then finish."}'
  exit 0
fi
rm -f "$CNT"; exit 0
```
**AUTO-TEST both branches** (commit) / all-three (Stop) with fake stdin before claiming done — see §5.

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

**`--deep`** — ONLY for a *model-triggered* skill whose failure reproduces in a subagent
(under-trigger / wrong-shaped output). Pointless for process-invoked gate skills — null at high
cost; the §5 hook test is the real verification. Reuses skill-creator (never reinvent):
```bash
SC=~/.claude/plugins/marketplaces/anthropic-agent-skills/skills/skill-creator
[ -d "$SC" ] || echo "skill-creator not installed — --deep unavailable"
( cd "$SC" && python -m scripts.run_loop --eval-set <20-trigger-evals.json> \
    --skill-path <target> --model <session-model-id> --max-iterations 5 --verbose )  # 60/40 → best_description
( cd "$SC" && python -m scripts.aggregate_benchmark <workspace>/iter-N --skill-name <name> )  # with-skill vs baseline + grader
```
