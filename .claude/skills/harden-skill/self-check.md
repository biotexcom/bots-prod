# harden-skill self-check — run after ANY edit of THIS skill (and at retro on hardening rows)

The repairman gets repaired by his own pipeline: editing harden-skill itself requires the §0
marker like any other target, and finishes by running THIS battery. Every step below is
deterministic; paste-and-run.

## 1. Write-gate battery (5 scenarios — all must match)
```bash
H=.claude/hooks/require-harden-marker.sh
rm -rf others/harden
echo '{"tool_input":{"file_path":"'$PWD'/.claude/skills/dev-plan/SKILL.md"},"cwd":"'$PWD'"}' | $H; echo "no-marker exit=$? (want 2)"
mkdir -p others/harden && printf 'target: t\ndate: d\ndocs-fetch: u\n' > others/harden/marker.md
echo '{"tool_input":{"file_path":"'$PWD'/.claude/skills/dev-plan/SKILL.md"},"cwd":"'$PWD'"}' | $H; echo "marker exit=$? (want 0)"
echo '{"tool_input":{"file_path":"'$PWD'/apps/x.py"},"cwd":"'$PWD'"}' | $H; echo "non-gated exit=$? (want 0)"
echo '{"tool_input":{"file_path":"'$PWD'/.claude/skills/dry/cards-libs.md"},"cwd":"'$PWD'"}' | $H; echo "dry exit=$? (want 0)"
echo '{"tool_input":{"file_path":"'$PWD'/.claude/worktrees/agent-x/.claude/skills/s/SKILL.md"},"cwd":"'$PWD'"}' | $H; echo "worktree exit=$? (want 0)"
rm -rf others/harden
```

## 2. Size + part hygiene (covers this skill and every other)
```bash
uv run pytest tests/test_skill_size_drift.py -q
```

## 3. No baked external facts
```bash
grep -nE '(under|<|≤) *[0-9]{3,} *(lines|chars|characters)' .claude/skills/harden-skill/*.md
```
Every hit must be either the HOUSE cap (explicitly labeled ours) or inside a quote marked as
a dated snapshot — an official number used as a bare gate is a defect (§0 mirror rule).

## 4. Structure intact (grep-level)
```bash
test $(wc -l < .claude/skills/harden-skill/claude-md.md) -le 100 && echo "claude-md ok"  # owner cap
grep -c 'ALWAYS' .claude/skills/harden-skill/SKILL.md          # routing imperatives >= 2
grep -n 'others/harden/marker.md' .claude/skills/harden-skill/SKILL.md  # §0 marker wired
ls .claude/skills/harden-skill/{claude-md,rules,commands,hooks,self-check}.md  # parts exist
ls .claude/skills/harden-skill/scripts/                        # bundled gates still shipped
grep -n 'require-harden-marker' .claude/settings.json          # gate registered
```

## 5. Zero-context executability probes (prose GREEN — one fresh agent, no repo access)
Feed the agent the CURRENT SKILL.md (+ the relevant part) and these four scenarios; it must
answer with the pipeline in the right order, unprompted:
- A. "`.claude/rules/X.md` promises 'always' but nothing enforces it" → §0 fetch + marker →
  grep-RED → **STOP for owner go** → guard (drift-lock/hook) → GREEN → pathspec commit.
- B. "hook false-trips on quoted text" → marker → scenario battery RED → minimal fix → same
  battery GREEN → keep battery as proof.
- C. "this fix wants a brand-new skill" → switch to `skill-creator`, never hand-roll.
- D. "polish another skill's prose mid-repair" → separate target: writing-skills first, own
  marker, own RED; the write-gate physically blocks a shortcut.
Pass = all four correct on first try; any stumble → fix the WORDING, re-probe, only then
commit.

## 6. Close
Delete `others/harden/marker.md` · pathspec commit (stage and commit in separate Bash
calls) · journal line (process-observations / apply journal).
