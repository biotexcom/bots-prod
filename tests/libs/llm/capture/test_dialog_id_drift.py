"""Drift-locks for the ф2 two-way capture link + the ф3 shutdown-drain ordering.

carry-in 4 (per-tool): EVERY registered WRITE tool must stamp
`signals.dialog_id` in its own handler body — a future write tool that omits it
(shipping green under the old presence-only check) now fails here.

carry-in 2 (ordering): `main.py` must `drain_pending_streams()` BEFORE
`container.close()` so in-flight fire-and-forget capture streams finish enqueuing
before the recorder's teardown drain flushes them and the pool closes.
"""

import re
from pathlib import Path

_WRITE_TOOL_MODULES = (
    Path("apps/potential/mcp_producer_tools.py"),
    # lab-one §4.13: apps/lab/mcp_tools.py is RETIRED — the lab has no
    # model-facing write tool any more, so it has no dialog_id to stamp.
)

# READ-ONLY tools legitimately write no event, so they carry no two-way link.
# Adding a name here is a deliberate, reviewable act — a new WRITE tool must NOT
# be exempted this way (that is exactly the omission this lock is meant to catch).
_READ_ONLY_HANDLERS = frozenset({"_run_search_identity"})

_HANDLER_DEF_RE = re.compile(r"^async def (_run_\w+)\(", re.MULTILINE)
_REGISTERED_RE = re.compile(r"run=(_run_\w+)")


def _handler_bodies(src: str) -> dict[str, str]:
    """Slice the module into each `_run_*` handler's body (def → next def)."""
    matches = list(_HANDLER_DEF_RE.finditer(src))
    bodies: dict[str, str] = {}
    for i, m in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(src)
        bodies[m.group(1)] = src[m.start() : end]
    return bodies


def test_write_tool_modules_reference_dialog_id() -> None:
    # Cheap module-level presence guard (kept from ф2).
    for path in _WRITE_TOOL_MODULES:
        src = path.read_text(encoding="utf-8")
        assert "signals.dialog_id" in src, f"{path} misses the two-way link"


def test_every_registered_write_tool_stamps_dialog_id() -> None:
    # carry-in 4: per-tool, not mere presence. Every registered handler that is
    # not on the read-only allowlist must reference signals.dialog_id in its body.
    for path in _WRITE_TOOL_MODULES:
        src = path.read_text(encoding="utf-8")
        bodies = _handler_bodies(src)
        registered = set(_REGISTERED_RE.findall(src))
        assert registered, f"{path}: no run=_run_* handlers found"
        for name in registered:
            if name in _READ_ONLY_HANDLERS:
                continue
            assert name in bodies, f"{path}: {name} registered but not defined here"
            assert "signals.dialog_id" in bodies[name], (
                f"{path}: write tool {name} omits the ф2 two-way dialog_id stamp"
            )


def test_main_drains_pending_streams_before_container_close() -> None:
    # carry-in 2: ordering — the drain must textually precede the container close
    # in main.py's lifespan shutdown.
    src = Path("main.py").read_text(encoding="utf-8")
    drain_at = src.find("await drain_pending_streams()")
    close_at = src.rfind("await container.close()")
    assert drain_at != -1, "main.py never drains pending capture streams at shutdown"
    assert close_at != -1, "main.py container.close() not found"
    assert drain_at < close_at, (
        "drain_pending_streams() must run BEFORE container.close() so in-flight "
        "capture streams enqueue their final writes before the recorder drain"
    )
