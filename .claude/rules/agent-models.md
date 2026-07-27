# Agent model tiers — owner policy (2026-07-18)

- DEFAULT every subagent dispatch to `model: "sonnet"` (Sonnet 5): searches, doc fetches,
  routine probes, mechanical checks, file sweeps — the bulk of all dispatches.
- Escalate to `opus` (Opus 5 since 2026-07-25 — the CLI alias floats to the newest Opus)
  ONLY for genuinely heavy reasoning: multi-step analysis over
  large context, design-level review dimensions.
- The session model (Fable) is for the hardest calls only: adversarial verification,
  subtle-bug hunts, judgment a cheaper tier has DEMONSTRABLY failed at.
- When unsure → sonnet first; escalate on demonstrated failure, never preemptively.
- VISIBILITY (hook-enforced by `require-agent-model-tag.sh`): every Agent dispatch ends its
  `description` with its tier tag — `[sonnet]` / `[opus]` / `[haiku]` / `[fable]` — so the
  live agent line always shows the model.
- **Repair-machine ladder (selfheal D26):** attempt 1 = Sonnet fixer, hard repairs launched
  with `--advisor claude-opus-5` (owner 2026-07-25; consult BEFORE committing to an approach — two equal
  options, an ambiguous rule, an unfamiliar area — never before-declaring-done, since
  completion belongs to the verifier); routine mechanical repairs consult nobody. Attempt 2,
  after a verifier rejection, switches the MAIN model to Fable with no advisor; a third
  failure is a forced demotion to the DB queue. **The verifier never gets an advisor** — it
  must stay simple and one-shot.

## Session model · effort · fast — per cycle stage (owner 2026-07-27)

Complements the subagent tiers above: this table is about the MAIN session's own model.
It refines the 2026-07-25 stage split (D/P/E on Opus, Post-work on Fable) with the
effort/fast knobs and two PRINCIPLED escalations to Fable — by the stage's actual work,
never by phase name (phase names rot; principles don't).

| Stage's actual work | Model + mode |
|---|---|
| Design of a NEW system (decisions that live for months) | Fable + ultracode |
| Phase-scoped design (extending an already-decided picture) | Opus 5 + ultracode |
| Any stage that authors BRAIN / rule wording verbatim | Fable + ultracode |
| Plan / Execute (code against ready decisions) | Opus 5 + xhigh + fast |
| Post-work | Fable (writer ≠ reviewer) |

- Fast goes on as the FIRST command of a session — enabling it mid-conversation pays the
  double fast price for the whole accumulated context (official Anthropic guidance;
  verified 2026-07-27, code.claude.com/docs/en/fast-mode).
- Ultracode only where agents may WORK (research at Design, review fan-out at Post-work);
  at Plan/Execute it adds nothing over plain xhigh (subagents are forbidden for their
  work; ultracode = xhigh + orchestration permission, identical reasoning depth) — use
  xhigh there.
- At stage start the session compares itself against this table; launched on a different
  model → say so to the owner in one line before working. (Behavioural guidance,
  chat-output class — no mechanical guard possible, same honest ceiling as
  `owner-report.md`.)
- Limit note: fast and Fable both burn the shared Max-20x pool ~2x (`claude-budget.md`);
  when the pool runs hot, fast is the first knob to drop.
