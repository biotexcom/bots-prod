"""The write-gate's lease presence check — repair 380.

`selfheal-write-gate.sh` decides in its first two lines whether the session
holds a machine lease at all. The old single `-z "${VAR:-}"` test conflated
"no fixer session" with "fixer session whose id was lost", so an EMPTY
`SELFHEAL_REPAIR_ID` exited 0 and every gated write went through unlicensed
(recorded RED: battery-c, 2026-07-28 — the want-0 scenarios passed VACUOUSLY).

Both legs are pinned here because they must never collapse back into one:
an empty id is fail-CLOSED, a truly unset one stays inert (the hook is wired
on Edit|Write for every ordinary session in the repo — blocking there would
freeze the whole estate; battery-c scenario 9 is its other pin).
"""

from __future__ import annotations

import os
import subprocess

from tests.boundary_helpers import _REPO_ROOT

_GATE = _REPO_ROOT / ".claude/hooks/selfheal-write-gate.sh"


def _run(
    env_extra: dict[str, str], *, drop_id: bool
) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    if drop_id:
        env.pop("SELFHEAL_REPAIR_ID", None)
    env.update(env_extra)
    return subprocess.run(
        ["bash", str(_GATE)],
        input="{}",
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )


def test_empty_repair_id_is_blocked_fail_closed() -> None:
    result = _run({"SELFHEAL_REPAIR_ID": ""}, drop_id=False)
    assert result.returncode == 2, (
        "an EMPTY SELFHEAL_REPAIR_ID means a fixer session that holds no "
        f"lease - it must be blocked, not waved through (got {result.returncode})"
    )
    assert "EMPTY" in result.stderr


def test_unset_repair_id_stays_inert() -> None:
    result = _run({}, drop_id=True)
    assert result.returncode == 0, (
        "no SELFHEAL_REPAIR_ID at all = an ordinary session; the gate must "
        "stay inert or every session in the repo loses Edit/Write"
    )
