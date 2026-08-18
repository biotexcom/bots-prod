# Pre-move trigger baseline — PARTIAL, and it says so

What this measures: given a real question, does a session open the skill that
should answer it? f7b's DoD 3 compares its post-move re-run against these
numbers, on the same harness, so "no worse than before" has a meaning.

**Estate measured:** today's 27 home skills at `~/.claude/skills`, before any
f7b move. **Harness commit:** `552fafd92` (`tooling/skills/trigger_bank/`),
with the resume fix `f0a862a28`. **Date:** 2026-08-18, 22:49–23:15 UTC.

## The numbers

| Model | Asked | Scored | Errored | Correct | Accuracy (scored only) |
|---|---|---|---|---|---|
| haiku | 80 | 64 | 16 | 38 | **59.4 %** |
| sonnet | 41 | 14 | 27 | 12 | 85.7 % — **NOT a baseline, see below** |
| claude-opus-5 | 0 | 0 | — | — | **NOT RUN** |

Reproducible from the JSONL, not from this table:

```bash
jq -s 'map(select(.error == null)) | length' baseline/haiku.jsonl          # 64
jq -s 'map(select(.error == null and .correct)) | length' baseline/haiku.jsonl  # 38
```

Per bank, haiku (correct / scored): docker-patterns 12/19 · dry 5/12 ·
python-layered-architecture 13/20 · redis-patterns 8/13.

**Every haiku mistake is the same kind:** 26 misses where the skill SHOULD
have opened, and **zero** false fires. Under-triggering, not over-triggering,
is what f7b has to avoid making worse.

## Why it is partial — read this before trusting any row

The run was stopped deliberately, part-way through sonnet, and opus was never
started. The failures are `error_during_execution` from the CLI, and they grew
with the tier: haiku 16/80 (20 %), sonnet 27/41 (66 %). A standalone retry of
a failed haiku question succeeds, so the failures are transient load, not bad
questions.

This work draws on the **shared Max 20x rate limit** — the same allowance the
bot's production Claude surfaces use (`.claude/rules/claude-budget.md`:
"heavy automated work can crowd out live work"; exhaustion shows managers
«Лимит запросов»). At a two-thirds failure rate on sonnet, continuing into
opus — the most expensive tier — would have spent the most and risked live
work for the least trustworthy data. The design anticipated exactly this
(grill 8) and the plan's own T13 risk line prescribes the answer: *"if a run
trips a limit — stop, record what was collected, and note the gap in the
README rather than re-running blindly. A partial baseline that says so is
worth more than a complete one nobody can trust."*

**What each row is worth:**

- **haiku — usable**, with its gap named. 64 of 80 questions scored; the 16
  unanswered are identifiable (`jq -s 'map(select(.error != null) | .query)'`)
  and f7b must compare against the SAME 64, not against 80.
- **sonnet — not usable.** 14 scored questions out of 80, and they are the
  ones that happened to survive, which is a selection bias, not a sample. The
  file is kept because it is real data about the failure mode, not because
  85.7 % means anything.
- **opus — absent.** No number to compare against at all.

## How f7b completes it

Re-run off-peak, one model at a time, `--workers 2`. The runner is
append-only and, since `f0a862a28`, an errored row does NOT count as asked —
so re-running the same command fills only the holes:

```bash
uv run python -m tooling.skills.trigger_bank.runner \
    --skills-dir ~/.claude/skills --model haiku \
    --out tooling/skills/trigger_bank/baseline/haiku.jsonl --workers 2
```

Do that for haiku, sonnet and `claude-opus-5` BEFORE the move, or f7b has
nothing to compare its own re-run against. Re-running after the move measures
a different estate and answers nothing.
