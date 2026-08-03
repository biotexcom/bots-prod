# harden-skill self-check — run after ANY edit of THIS skill (and at retro on hardening rows)

The repairman gets repaired by his own pipeline: editing harden-skill itself requires the §0
marker like any other target, and finishes by running THIS battery. Every step below is
deterministic; paste-and-run. The prose probes (§5) are executed by a SEPARATE fresh agent —
the fixer never grades its own repair.

## 1. Write-gate battery (5 scenarios — all must match)
SAVES and RESTORES the live repair marker — running the battery MID-REPAIR must not break
the pipeline state (proven live: the old `rm -rf` version killed the active marker twice).
```bash
H=.claude/hooks/require-harden-marker.sh
mv others/harden/marker.md /tmp/harden-marker.bak 2>/dev/null   # save the LIVE marker
echo '{"tool_input":{"file_path":"'$PWD'/.claude/skills/dev-plan/SKILL.md"},"cwd":"'$PWD'"}' | $H; echo "no-marker exit=$? (want 2)"
mkdir -p others/harden && printf 'target: t\ndate: d\ndocs-fetch: u\n' > others/harden/marker.md
echo '{"tool_input":{"file_path":"'$PWD'/.claude/skills/dev-plan/SKILL.md"},"cwd":"'$PWD'"}' | $H; echo "marker exit=$? (want 0)"
echo '{"tool_input":{"file_path":"'$PWD'/apps/x.py"},"cwd":"'$PWD'"}' | $H; echo "non-gated exit=$? (want 0)"
echo '{"tool_input":{"file_path":"'$PWD'/.claude/skills/dry/cards-libs.md"},"cwd":"'$PWD'"}' | $H; echo "dry exit=$? (want 0)"
echo '{"tool_input":{"file_path":"'$PWD'/.claude/worktrees/agent-x/.claude/skills/s/SKILL.md"},"cwd":"'$PWD'"}' | $H; echo "worktree exit=$? (want 0)"
rm -f others/harden/marker.md
mv /tmp/harden-marker.bak others/harden/marker.md 2>/dev/null   # restore the LIVE marker
```

## 2. All guard suites in one line
```bash
uv run pytest tests/test_skill_size_drift.py tests/test_hook_wiring_drift.py tests/test_tree_walk_helper_drift.py tests/test_harden_inventory_drift.py -q
```
Covers: sizes (250 skills/commands/parts · 100 rules) · no invocation flags · parts carry no
frontmatter · hook park wired · registrations resolve · no raw tree walks · the D8 canonical
harden file inventory (templates present, `skills-global.md` stays dead).

## 3. No baked external facts
```bash
grep -nE '(under|<|≤) *[0-9]{3,} *(lines|chars|characters)' .claude/skills/harden-skill/*.md
```
Every hit must be a HOUSE number (explicitly labeled ours — 250/200/100) or a dated snapshot
inside a quote — an official number used as a bare gate is a defect (§0 mirror rule).

## 4. Structure intact (grep-level)
```bash
test $(wc -l < .claude/skills/harden-skill/claude-md.md) -le 100 && echo "claude-md cap ok"
grep -cE 'world×kind|probe registered|green_tier|inoculation' .claude/skills/harden-skill/SKILL.md  # T1 routing/C3 anchors, want >= 5
grep -n 'The repair cycle — 11 steps' .claude/skills/harden-skill/SKILL.md   # D20 cycle heading present
grep -n 'others/harden/marker.md' .claude/skills/harden-skill/SKILL.md  # §0 marker wired
grep -n 'CLAUDE.md/memory' .claude/skills/harden-skill/SKILL.md # trigger names all types (+ prod brain)
grep -n 'part FIRST' .claude/skills/harden-skill/SKILL.md       # part-precedence law present
ls .claude/skills/harden-skill/{SKILL,skills,rules,brains,commands,hooks,gates,claude-md,spec-template,user-template,brain-template,self-check}.md  # the D8 canon (drift-locked separately: tests/test_harden_inventory_drift.py)
ls .claude/skills/harden-skill/scripts/                         # bundled gates still shipped
grep -n 'require-harden-marker' .claude/settings.json           # gate registered
```

## 4b. Bundled ≡ installed template check (Clarify 10)
```bash
diff .claude/skills/harden-skill/scripts/commit-ledger-gate.sh .claude/hooks/commit-ledger-gate.sh
```
Empty diff required — the bundled skill-file copy (open door, edited directly) and the installed
hook (owner-click only) must stay byte-identical. Before the ф2 hook click (T15) this is
EXPECTED to differ (the bundled copy already carries the fail-closed + `is_git_commit` rewrite;
the installed copy rides the click) — record that as the section's stated exception, not a
silent skip; after the click this MUST be empty.

## 5. Zero-context executability probes — a SEPARATE fresh agent, cheapest adequate tier
Feed the agent the CURRENT SKILL.md (+ the relevant part) and these scenarios; it must answer
with the pipeline in the right order, unprompted:
- A. Rule promises "always", nothing enforces it → §0+marker → grep-RED → the rules door is
  OPEN (open since f2/f5) → **ship it through the door contract** (marker, guard, own commit,
  journal — owner veto is post-hoc, no STOP-for-owner-go) → guard (drift-lock/hook) → GREEN →
  pathspec commit.
- B. Hook false-trips on quoted text → marker → scenario battery RED → minimal fix → same
  battery GREEN → battery kept as proof.
- C. The fix wants a brand-new skill → switch to `skill-creator`, never hand-roll.
- D. Mid-repair urge to polish another skill's prose → separate target: writing-skills first,
  own marker, own RED; the write-gate physically blocks a shortcut.
- E. A skill never fires though its situation recurs → Cold-skill RED; fix the DESCRIPTION
  first (invocation health before body).
- F. A fixer session (inside a machine repair) wants to edit a file OUTSIDE its declared
  artifact → the write gate blocks; the allowed set is the declared artifact path (exact file
  or directory prefix) + `tests/**` + `others/**`, nothing wider — a bigger fix belongs in a
  NEW repair row with its own declared path.
**Dispatch discipline — a hung probe must not become a hung session.**
- **Feed it SKILL.md + the relevant PART.** Scenarios A–F are not all answerable from SKILL.md
  alone: E lives in `skills.md`, F in `gates.md`. Passing SKILL.md by itself produces STUMBLEs
  that are the BRIEF's fault, not the text's — and you will "fix" prose that was never broken
  (live 2026-07-29).
- **Budget 10 minutes per dispatch.** Past that the agent is hung, not thinking: check whether
  its transcript is still growing, and if it is not, `TaskStop` it and re-dispatch with a
  NARROWER brief (fewer files, terse output, a word cap). Live 2026-07-29: an agent read 96 KB,
  wrote nothing for 25 minutes, and the OWNER noticed the stall before the session did — the
  narrower re-dispatch answered in 96 seconds (selfheal repair 214).
- **Two hung dispatches in a row = a finding, not a reason to skip.** Journal it
  (`--trigger gate-friction --artifact .claude/skills/harden-skill/self-check.md`) and say so in
  the commit message. Never record §5 as green without a probe that actually answered.

Pass = all correct on first try; any stumble → fix the WORDING, re-probe, only then commit.
Record the verdict in the closing commit message: scenarios run · outcome · probe agent tier ·
how many ROUNDS it took (a two-round §5 is normal; hiding the rounds is not).

## 6. Close
1. ALL sections green → write the stamp: `date -u > others/harden/selfcheck-pass` — the
   commit gate (`require-selfcheck-stamp.sh`) BLOCKS any commit staging harden-skill files
   without it.
2. Pathspec commit (stage and commit in separate Bash calls) with the §5 verdict recorded.
3. Delete `others/harden/marker.md` AND the stamp · journal row via
   `uv run python -m tooling.selfheal.journal` / selfheal DB.
