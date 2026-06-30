---
name: harden-skill
description: Use when an existing skill or slash-command is unreliable — its steps get silently skipped, its content is stale or wrong, or it is not invoked when it should be. Manual-invoke only.
disable-model-invocation: true
allowed-tools: Read Edit Write Grep Bash(git *) Bash(jq *) Bash(chmod *) Bash(cp *) Bash(printf *) Bash(echo *) Bash(cat *) Task WebSearch WebFetch
---

# harden-skill

Take ANY skill (content-agnostic — its instructions don't matter) and perfect it so the
model cannot SILENTLY skip a step, and so its content is actually correct/current.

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
versions, "current/latest" assertions.

## 2. Reality audit — make its content actually correct
Verify every reference against reality; fix what is stale/wrong and cite the source in the report:
- **in-repo** (files / functions / commands / paths) → `grep` the repo; confirm they exist & match.
- **external** (library APIs, SDK signatures, service behaviour, version / "current" claims) →
  research via `context7` / `WebSearch` / `WebFetch` — never trust model memory.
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
frontmatter valid (`name` letters/digits/hyphens; ≤1024 chars) · body <500 lines · no
ASCII-art / persona padding · `description` = "Use when…" CONDITIONS only, no workflow paraphrase ·
references one level deep.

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
