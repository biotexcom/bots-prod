# Prod brains repair reference (`ai/surfaces/*/CLAUDE.md` + their rules)

**Door status: CLOSED today.** Prod brains are NOT repaired in this construction (D30) — this
file records the future mechanics so the door has somewhere to open INTO once it does. Today
every finding here is journal + propose, never an autonomous edit.

Loaded from harden-skill when the TARGET is a prod brain: the monorepo's five surfaces
(normalizer, lab, doctor, assistant, document-reader) each have `CLAUDE.md` + `.claude/rules/*`
under `ai/surfaces/<proj>/`, plus shared `ai/common/rules/`. Same kind as the dev brain (this
repo's own `CLAUDE.md`), different world: proof and landing differ (below).

## How a prod brain is repaired (D16) — same spine, behavioural proof
RED = the brain misbehaved: a failed probe, a prod incident, an owner complaint. Minimal text
fix in a worktree. GREEN = rerun of the surface's FROZEN probe bank, 2–3 runs (LLM output is
non-deterministic) — the judge AND the bank live OUTSIDE the fixing session's reach; any diff
that touches either one is an automatic reject (that reach is exactly what "fixing your own
exam" would mean). Journal → own commit. **Reaches prod only via the owner's normal deploy** —
a dev-world repair lands next session; a prod-brain fix lands only after the owner ships it.

## The door — opens PER SURFACE, by probe-bank readiness (D16)
A surface with a frozen probe bank → its door is open; until then, journal + propose only. The
guard IS the probe bank itself — no bank, no door, no exception. Bank readiness today: the
normalizer has partial probes; no surface has a complete frozen bank — so every surface's door
reads CLOSED right now, uniformly (D30). Bank construction happens in the conveyor-2 brain-polish
polygon (a different project's own phase, not part of this machine).

## Brain lifecycle engine (D17) — mirrors the skills engine
No official Anthropic "brain-creator" exists (`skill-creator` evals are skills-only; `/init` is
one-shot generation; `claude-md-management` audits without evals) — this engine is assembled
from official bricks:
- **Create** (new surface) → authoring checklist: [brain-template.md](brain-template.md). Thin
  conductor CLAUDE.md + rule parts; shared `ai/common/rules/` referenced, never copied.
  **HARD RULE: the probe bank is born WITH the brain** — minimum scenarios covering each duty,
  same phase. A brain without a bank is not created, it is hoped for.
- **Extend** (a phase adds behaviour) → knowledge-sync in the SAME phase: minimal text insert +
  NEW probes for the new behaviour + a full-bank rerun (old behaviour must stay intact).
- **Rewrite/polish** (structure, diet, tone) → worktree → edit → frozen bank 2–3 runs → judge
  out of reach → journal → owner deploy. A brain may SHRINK if the bank still holds.
- **Repair** = same path as rewrite, entered via a RED incident (above).
- **Probe-bank format**: steal the skill-creator evals pattern (`evals.json` scenarios → fresh
  subagent run per scenario → grading → benchmark: pass rate / time / tokens) — applied to
  brains, not reinvented.
- **Detector + door in one rule:** the Saturday checker flags a brain with no bank as RED; the
  door for that surface opens only once a FROZEN bank exists.
- Homes: creation/extension procedure → [brain-template.md](brain-template.md); repair/rewrite
  → this file. The banks themselves live outside the fixing session's reach — their exact
  storage home is NOT settled (dropped per D30; settles if/when the door actually opens).

## Prod-brain rules
A prod-brain rule (`ai/common/rules/*` or a per-surface `.claude/rules/*`) is a BRAIN PART —
repaired by this same spine, not by [rules.md](rules.md)'s dev-rule mechanics (rules.md carries
the pointer; the proof is behavioural here, not a guard test).

## Roadmap (owner, not this phase)
Prod brains later move to "no rules — skills instead": a thin CLAUDE.md conductor + skills
loaded by description, mirroring the progressive-disclosure design being built for the dev
world — less context per bot turn, cheaper and faster. Not scheduled; waits on the conveyor-2
brain-polish polygon to provide the measuring stick.

## Routing reminders
- Repairing harden-skill itself → finish with [self-check.md](self-check.md).
- Dev brain (this repo's own `CLAUDE.md`) → [claude-md.md](claude-md.md), not this file.
