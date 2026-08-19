# Pre-move trigger baseline — haiku COMPLETE · sonnet PARTIAL · opus ABSENT

What this measures: given a real question, does a session open the skill that
should answer it? f7b's DoD 3 compares its post-move re-run against these
numbers, on the same harness, so "no worse than before" has a meaning.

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

## What each row is worth to f7b

- **haiku — the real baseline.** All 80 questions scored; compare the
  post-move re-run against the same 80.
- **sonnet — usable as a fixed SUBSET.** Compare against the SAME 37 queries
  only (`jq -s '[.[] | select(.error == null) | .query]' baseline/sonnet.jsonl`).
  The survivors of transient load are close to a random subset (the failures
  were load-shaped, not question-shaped), but they are not a designed sample —
  treat a small delta on 37 as noise.
- **opus — no basis.** f7b's "no worse than before" cannot bind on opus.

Re-running these banks AFTER the move measures a DIFFERENT estate and answers
nothing about it — the pre-move numbers above are final. Reopening the
sonnet/opus top-up would need the owner's word and only makes sense BEFORE
f7b's first commit moves a skill.
