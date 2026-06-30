"""One-shot mechanical rewrite for the apps/ move: `<proj>.` -> `apps.<proj>.`
in Python import statements and quoted module-path strings.

Keyed on real submodule names so the Postgres schema `call_bot` (SQL
`FROM call_bot.contacts`) and the xdist group `call_bot_db` are NEVER touched.
Temporary — deleted at the end of the phase.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

_SUBMODULES = (
    "api",
    "common",
    "errors",
    "features",
    "models",
    "providers",
    "repositories",
    "services",
    "templates",
    "flows",
    "mcp_tools",
    "middleware",
    "config",
    "channel",
)
_SUB = "|".join(_SUBMODULES)


def rewrite_text(proj: str, text: str) -> str:
    # from <proj>.x ...  /  from <proj> import ...
    text = re.sub(
        rf"(?m)^(\s*from\s+){proj}(\.|\s+import\b)", rf"\1apps.{proj}\2", text
    )
    # import <proj>.x [as y]
    text = re.sub(rf"(?m)^(\s*import\s+){proj}(\.)", rf"\1apps.{proj}\2", text)
    # bare `import <proj>` [as y]  ->  `from apps import <proj>` [as y]
    text = re.sub(
        rf"(?m)^(\s*)import\s+{proj}(\s+as\s+\w+)?\s*$",
        rf"\1from apps import {proj}\2",
        text,
    )
    # quoted module-path strings (mock.patch / setattr), scoped to real
    # submodules so SQL identifiers and `call_bot_db` are never matched
    text = re.sub(rf"([\"']){proj}\.(?=(?:{_SUB})\b)", rf"\1apps.{proj}.", text)
    return text


def main() -> None:
    proj = sys.argv[1]
    root = Path(sys.argv[2]) if len(sys.argv) > 2 else Path.cwd()
    for path in root.rglob("*.py"):
        s = str(path)
        if "/.venv/" in s or "/__pycache__/" in s:
            continue
        old = path.read_text(encoding="utf-8")
        new = rewrite_text(proj, old)
        if new != old:
            path.write_text(new, encoding="utf-8")


if __name__ == "__main__":
    main()
