"""Drift-lock: the mock server is a 100% replacement for the Telegram API surface
the bot actually uses (`.claude/rules/testing.md` §Mock parity).

The rule's preferred enforcement is exactly this: grep production for `bot.<method>`
calls, assert every one of them is routed in `server.py::_route_method`. Doing it by
hand (a `/mock-sync` read-through) is what this replaces — a handler whose API surface
the mock cannot serve is a rejected change, and an unrouted method makes E2E tests pass
against a mock that would 404 in production.
"""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[3]
_PROD_DIRS = (_ROOT / "apps", _ROOT / "libs", _ROOT / "tooling")
_SERVER = _ROOT / "tests" / "mock_server" / "server.py"

# A Bot call site: the receiver is `bot` / `_bot`, optionally reached through a dotted
# chain (`self._bot`, `msg.bot`), followed by a snake_case method. Aiogram's Bot is the
# ONLY object that reaches Telegram; every façade (GroupSender, fire-and-forget renders)
# calls through it. The leading `(?:^|[^\w.])` guard is what keeps the DB schema
# `call_bot.assign_batch(...)` — a SQL string, not a Bot call — out of the match.
_CALL = re.compile(
    r"(?:^|[^\w.])(?:[A-Za-z_][\w.]*\.)?_?bot\.([a-z][a-z_0-9]*)\(", flags=re.MULTILINE
)

# Attributes of Bot that are not Telegram API methods (no mock route is owed).
_NOT_API = frozenset({"session", "id", "token", "me", "download", "download_file"})


def _snake_to_camel(name: str) -> str:
    head, *rest = name.split("_")
    return head + "".join(word.capitalize() for word in rest)


def _production_methods() -> set[str]:
    found: set[str] = set()
    for base in _PROD_DIRS:
        for path in base.rglob("*.py"):
            for method in _CALL.findall(path.read_text(encoding="utf-8")):
                if method not in _NOT_API:
                    found.add(method)
    return found


def _routed_methods() -> set[str]:
    """The camelCase keys of both handler maps in `_route_method`."""
    source = _SERVER.read_text(encoding="utf-8")
    return set(re.findall(r'^\s{12}"([a-zA-Z]+)":', source, flags=re.MULTILINE))


def test_every_production_bot_method_is_routed_in_the_mock() -> None:
    routed = _routed_methods()
    assert "sendMessage" in routed, "route map not parsed — the regex drifted"

    missing = {
        method
        for method in _production_methods()
        if _snake_to_camel(method) not in routed
    }
    assert not missing, (
        "production calls Telegram methods the mock does not route: "
        f"{sorted(missing)}. Add a handler in tests/mock_server/methods/, register it "
        "in server.py::_route_method, and cover it in tests/mock_server/tests/ "
        "(.claude/rules/testing.md §Mock parity)."
    )
