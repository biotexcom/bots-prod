# Agent model tiers — owner policy (2026-07-18)

- DEFAULT every subagent dispatch to `model: "sonnet"` (Sonnet 5): searches, doc fetches,
  routine probes, mechanical checks, file sweeps — the bulk of all dispatches.
- Escalate to `opus` (Opus 5 since 2026-07-25 — the CLI alias floats to the newest Opus)
  ONLY for genuinely heavy reasoning: multi-step analysis over
  large context, design-level review dimensions.
- The session model (Fable) is for the hardest IN-SESSION dispatches only: adversarial
  verification, subtle-bug hunts, judgment a cheaper tier has DEMONSTRABLY failed at.
  (The repair machine's own models are fixed by its ladder below, not by this line.)
- When unsure → sonnet first; escalate on demonstrated failure, never preemptively.
- VISIBILITY (hook-enforced by `require-agent-model-tag.sh`): every Agent dispatch ends its
  `description` with its tier tag — `[sonnet]` / `[opus]` / `[haiku]` / `[fable]` — so the
  live agent line always shows the model.
- **Repair-machine ladder (selfheal D26):** attempt 1 = Sonnet fixer, hard repairs launched
  with `--advisor claude-opus-5` (owner 2026-07-25; consult BEFORE committing to an approach — two equal
  options, an ambiguous rule, an unfamiliar area — never before-declaring-done, since
  completion belongs to the verifier); routine mechanical repairs consult nobody; hardness
  comes from the repair row in the DB. Attempt 2, after a verifier rejection, runs the FIXER
  on `claude-opus-5` and NEVER carries an advisor — hard or routine alike (the advisor clause
  above is attempt-1-only); a third failure is a forced demotion to the DB queue (owner
  2026-08-01: Fable leaves the machine — Opus 5 matches it on code work at half the token
  draw). **The verifier runs `claude-opus-5` and never gets an advisor** (owner 2026-08-01:
  the judge must not be weaker than the worker whose diff it judges) — it must stay simple
  and one-shot. Model ids in this ladder are LITERAL PINS, hand-bumped only by the owner's
  word — never the floating `opus` alias.

## Session model · effort — per cycle stage (owner 2026-07-27)

Complements the subagent tiers above: this table is about the MAIN session's own model.
It refines the 2026-07-25 stage split (D/P/E on Opus, Post-work on Fable) with the
effort knob and two PRINCIPLED escalations to Fable — by the stage's actual work,
never by phase name (phase names rot; principles don't).

| Stage's actual work | Model + mode |
|---|---|
| Design of a NEW system (no existing design doc is being extended — a fresh design file is born) | Fable + ultracode |
| Phase-scoped design (extending an already-decided design doc) | Opus 5 + ultracode |
| Any stage that authors BRAIN / rule wording that LANDS IN the file verbatim (exploratory drafts don't count) | Fable + ultracode |
| Plan / Execute (code against ready decisions) | Opus 5 + xhigh |
| Post-work (writer ≠ reviewer) | Fable + ultracode (review fan-out) |

- Row precedence: the brain-wording row WINS over any other matching row — a
  phase-scoped design session that also writes brain text runs on Fable.
- Ultracode only where agents may WORK (research at Design, review fan-out at Post-work);
  at Plan/Execute it adds nothing over plain xhigh (subagents are forbidden for their
  work; ultracode = xhigh + orchestration permission, identical reasoning depth) — use
  xhigh there.
- At session START (the `process.md` start sequence, before invoking the stage skill)
  the session compares its model against this table; on a mismatch it says so to the
  owner in ONE line before working — the owner decides, the session never
  self-switches. (Behavioural guidance, chat-output class — no mechanical guard
  possible, same honest ceiling as `owner-report.md`.)
