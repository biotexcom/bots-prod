# Agent model tiers — owner policy (2026-07-18)

NOTE: `CLAUDE.md` carries a duplicate of these tiers until the ф5 rewrite drops it
(design block C). While both exist, THIS file is the one that gets edited.

- DEFAULT every subagent dispatch to `model: "sonnet"` (Sonnet 5): searches, doc fetches,
  routine probes, mechanical checks, file sweeps — the bulk of all dispatches.
- Escalate to `opus` (Opus 4.8) ONLY for genuinely heavy reasoning: multi-step analysis over
  large context, design-level review dimensions.
- The session model (Fable) is for the hardest calls only: adversarial verification,
  subtle-bug hunts, judgment a cheaper tier has DEMONSTRABLY failed at.
- When unsure → sonnet first; escalate on demonstrated failure, never preemptively.
- VISIBILITY (hook-enforced by `require-agent-model-tag.sh`): every Agent dispatch ends its
  `description` with its tier tag — `[sonnet]` / `[opus]` / `[haiku]` / `[fable]` — so the
  live agent line always shows the model.
- **Repair-machine ladder (selfheal D26):** attempt 1 = Sonnet fixer, hard repairs launched
  with `--advisor claude-opus-4-8` (consult BEFORE committing to an approach — two equal
  options, an ambiguous rule, an unfamiliar area — never before-declaring-done, since
  completion belongs to the verifier); routine mechanical repairs consult nobody. Attempt 2,
  after a verifier rejection, switches the MAIN model to Fable with no advisor; a third
  failure is a forced demotion to the DB queue. **The verifier never gets an advisor** — it
  must stay simple and one-shot.
