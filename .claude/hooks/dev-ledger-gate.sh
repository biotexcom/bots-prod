#!/bin/bash
# Dev-cycle ledger gate. Each dev-* stage (design/execute/post-work) writes its per-step
# ledger to `docs/development/ledger.md` (heading `## Step ledger`) and stages it in the stage's
# finish commit; this blocks that commit until the ledger is complete (no `- [ ]` left).
# Thin wrapper: set the dev defaults, delegate to the generic pre-tested commit-ledger-gate.sh
# (stdin flows through `exec`). No per-registration env needed → plain settings.json entry.
export LEDGER_GLOB='^docs/development/ledger\.md$'
export LEDGER_HEADING='Step ledger'
exec "$(dirname "$0")/commit-ledger-gate.sh"
