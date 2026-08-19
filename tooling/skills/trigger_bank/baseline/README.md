# Pre-move trigger baseline — haiku COMPLETE · sonnet PARTIAL · opus ABSENT

What this measures: given a real question, does a session open the skill that
should answer it? These numbers were taken as f7b's comparison basis; the
comparison itself was later CUT (see Status) — they stand as the historical
record of the pre-move estate, and the bank questions remain live material
for skill-creator's per-description evals.

**Estate measured:** the 27 home skills at `~/.claude/skills`, before any f7b
move. **Harness commit:** `552fafd92` (`tooling/skills/trigger_bank/`), resume
fix `f0a862a28`; the Post-work top-up also carries the runner's fail-loud
fixes (group kill on timeout, stderr tail on the error field, `96347e130`).
**Windows:** 2026-08-18 22:49–23:15 UTC (Execute, stopped on the failure
rate) and 2026-08-18 23:29 – 2026-08-19 00:45 UTC (Post-work top-up).

## Status — CLOSED by the owner, 2026-08-19

The Execute run was stopped part-way on a transient-failure rate growing with
the tier (haiku 20 %, sonnet 66 % `error_during_execution`; a standalone
retry succeeds — shared Max 20x load, `.claude/rules/claude-budget.md`). The
owner assigned the top-up to Post-work (2026-08-18: «пусть это сделает пост
ворк … не боится за токены»). Post-work filled haiku to a FULL 80 and pushed
sonnet 14 → 37 across repeated append-only passes, each pass re-losing most
retries to the same transient failures; ~80 minutes in, the owner CLOSED the
remaining work (2026-08-19, in chat: «давай удалим вообще эту работу и
закончим пост ворк») — this supersedes the 2026-08-18 assignment. Opus was
never started (one model at a time; sonnet never finished).

Later the same day the owner ALSO CUT f7b's post-move comparison re-run
(«давай удалим чтобы 7b не делал это тоже … это бесполезная работа»): the
move rewrites descriptions anyway (skill-creator), so each NEW group
description is evaluated FORWARD at authoring time with skill-creator's own
eval, fed from these bank questions — no 240-session re-run.

## The numbers

| Model | Scored (of 80) | Correct | Accuracy (scored only) |
|---|---|---|---|
| haiku | 80 | 48 | **60.0 %** — the full baseline |
| sonnet | 37 | 33 | 89.2 % — a PARTIAL subset, see below |
| claude-opus-5 | 0 | — | **NOT RUN** |

Per bank (correct / scored):

| Bank | haiku | sonnet |
|---|---|---|
| docker-patterns | 13/20 | 13/13 |
| dry | 10/20 | 6/10 |
| python-layered-architecture | 13/20 | 12/12 |
| redis-patterns | 12/20 | 2/2 |

**Every miss on BOTH models is the same kind:** a question whose skill SHOULD
have opened and did not — zero false fires anywhere. Under-triggering, not
over-triggering, is what f7b has to avoid making worse.

Reproducible from the JSONL, not from this table (a query may carry earlier
errored rows from stalled passes — count error-free rows only):

```bash
jq -s '[.[] | select(.error == null)] | length' baseline/haiku.jsonl            # 80
jq -s '[.[] | select(.error == null and .correct)] | length' baseline/haiku.jsonl  # 48
```

## What each row is worth now

- **haiku — the complete pre-move record.** All 80 questions scored; 60.0 %
  with every miss an under-trigger.
- **sonnet — a fixed 37-query subset** (`jq -s '[.[] | select(.error == null)
  | .query]' baseline/sonnet.jsonl`). Survivors of transient load — close to
  random, not a designed sample.
- **opus — absent.**

No comparison consumes these numbers (the f7b re-run is cut, owner
2026-08-19); they are the historical answer to "how well did the OLD estate
route" if that question ever returns. Re-running the banks after the move
measures a different estate; reopening ANY of this is the owner's word alone.
