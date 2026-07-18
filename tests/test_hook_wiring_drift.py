"""Drift-lock: the hook park stays wired (harden-skill hooks.md §Placement & speed laws).

Two invariants, both proven by today's manual sweep and locked here:
- every registration in `.claude/settings.json` resolves to an EXISTING, EXECUTABLE file;
- every file in `.claude/hooks/` is WIRED — registered in settings, or called by another
  hook / a skill (the thin-wrapper pattern: dev-ledger-gate.sh delegates to
  commit-ledger-gate.sh). An unwired hook is dead code — the orphan law, hooks edition.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from tests.boundary_helpers import iter_repo_files

_REPO_ROOT = Path(__file__).resolve().parent.parent
_HOOK_REF = re.compile(r"\.claude/hooks/([\w.-]+\.sh)")


def _registered_hook_names() -> set[str]:
    settings = json.loads((_REPO_ROOT / ".claude/settings.json").read_text(encoding="utf-8"))
    names: set[str] = set()
    for matchers in settings.get("hooks", {}).values():
        for matcher in matchers:
            for hook in matcher.get("hooks", []):
                names.update(_HOOK_REF.findall(hook.get("command", "")))
    return names


def test_every_registration_resolves_to_an_executable_file() -> None:
    broken = [
        name
        for name in sorted(_registered_hook_names())
        if not (path := _REPO_ROOT / ".claude/hooks" / name).is_file()
        or not os.access(path, os.X_OK)
    ]
    assert broken == [], (
        "settings.json registers a hook that is missing or not executable:\n"
        + "\n".join(broken)
    )


def test_every_hook_file_is_wired() -> None:
    registered = _registered_hook_names()
    hook_files = list(iter_repo_files(suffix=".sh", under=".claude/hooks"))
    corpus_files = [
        p
        for p in iter_repo_files(under=".claude")
        if p.suffix in {".sh", ".md", ".json"}
    ]
    orphans: list[str] = []
    for hook in hook_files:
        if hook.name in registered:
            continue
        called_by_other = any(
            hook.name in p.read_text(encoding="utf-8", errors="ignore")
            for p in corpus_files
            if p != hook
        )
        if not called_by_other:
            orphans.append(hook.name)
    assert orphans == [], (
        "hook file with no wiring (not in settings, not called by any hook/skill) — wire it "
        "or retire it with a citation sweep:\n" + "\n".join(orphans)
    )
