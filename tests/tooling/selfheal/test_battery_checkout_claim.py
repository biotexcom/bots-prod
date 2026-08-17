"""Durable evidence that `battery-checkout-claim.sh` runs green end-to-end
with scenarios 12 and 13 present (repair 1163, "Part 2 of 2" of the order
repair 1064 left unmet).

Repair 974 already landed both scenarios — 12: a `$HOME/.claude/projects/**`
write under a foreign home claim is neither blocked nor claim-taking; 13: the
sibling `$HOME/.claude/skills/**` write stays guarded — plus the `claim_dir()`
carve-out they exercise. What was still missing was durable proof: a shell
script's exit code and printed PASS lines vanish with the terminal the moment
the session ends, so nothing in the repo mechanically re-showed the battery
stays green. This test runs the REAL battery as a subprocess (the same
`run_battery()` the engine's own sweep uses) and asserts on its actual
output — not a stub, not a string search of the script's source.

Pinned to the battery's real `check()` format on purpose: an earlier attempt
asserted `^PASS 12` / `^PASS 13`, but `check()` prints `PASS  12 ...` with
TWO spaces after PASS, so that assertion never matched a real run and the
attempt demonstrated no green run at all. The regex below matches what the
battery actually emits.
"""

from __future__ import annotations

import re

from tests.boundary_helpers import _REPO_ROOT
from tooling.selfheal.engine.batteries import (
    battery_for_hook,
    load_manifest,
    run_battery,
)

_HOOK_PATH = ".claude/hooks/lib-checkout-claim.sh"


def test_battery_checkout_claim_runs_green_with_scenarios_12_and_13() -> None:
    manifest = load_manifest(_REPO_ROOT)
    entry = battery_for_hook(manifest, _HOOK_PATH)
    assert entry is not None, f"{_HOOK_PATH} has no manifest entry"

    result = run_battery(
        repo_root=_REPO_ROOT, entry=entry, hooks_dir=_REPO_ROOT / ".claude/hooks"
    )

    assert result.status == "green", result.output
    assert result.exit_code == 0
    assert "battery-checkout-claim: ALL PASS" in result.output
    assert "FAIL" not in result.output
    for scenario in (12, 13):
        assert re.search(rf"^PASS  {scenario} ", result.output, re.MULTILINE), (
            f"scenario {scenario}'s PASS line is missing from the real run:\n"
            f"{result.output}"
        )
