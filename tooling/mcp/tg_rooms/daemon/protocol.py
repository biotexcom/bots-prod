"""The socket wire format: one JSON object per line, in and out.

Deliberately boring. A line is a `Command`; the answer is a `Reply`. Nothing
streams, nothing is stateful, and a malformed line costs the caller one error
reply — never the daemon's life.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, Literal, get_args

type CommandName = Literal[
    "create_room_pair",
    "set_permissions",
    "promote_bot",
    "pin_general",
    "rename_room",
    "set_room_photo",
    "list_members",
    "ping",
]

# `CommandName` is a PEP 695 alias, so the Literal members live behind
# `__value__` — `get_args` on the alias itself returns an empty tuple.
COMMAND_NAMES: Final[frozenset[str]] = frozenset(get_args(CommandName.__value__))


class ProtocolError(Exception):
    """A line that is not a command this daemon knows how to read."""


@dataclass(frozen=True, slots=True)
class Command:
    """One request: the verb and its arguments."""

    name: CommandName
    args: Mapping[str, object]

    def encode(self) -> str:
        """The single JSON line this command travels as."""
        return json.dumps({"name": self.name, "args": dict(self.args)})


@dataclass(frozen=True, slots=True)
class Reply:
    """One answer: `ok` plus exactly one of `result` / `error`."""

    ok: bool
    result: Mapping[str, object] | None = None
    error: str | None = None

    @staticmethod
    def success(result: Mapping[str, object] | None = None) -> Reply:
        """The command ran."""
        return Reply(ok=True, result=result, error=None)

    @staticmethod
    def failure(error: str) -> Reply:
        """The command did not run, and this is why."""
        return Reply(ok=False, result=None, error=error)

    def encode(self) -> str:
        """The single JSON line this reply travels as."""
        return json.dumps(
            {
                "ok": self.ok,
                "result": dict(self.result) if self.result is not None else None,
                "error": self.error,
            }
        )


def decode_command(line: str | bytes) -> Command:
    """Read one wire line as a `Command`, or raise `ProtocolError`.

    Every rejection names what was wrong, because the only reader is a human
    debugging a socket by hand.
    """
    text = line.decode() if isinstance(line, bytes) else line
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProtocolError(f"not JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise ProtocolError(f"expected a JSON object, got {type(payload).__name__}")
    name = payload.get("name")
    if not isinstance(name, str):
        raise ProtocolError("missing command name")
    if name not in COMMAND_NAMES:
        raise ProtocolError(f"unknown command: {name}")
    args = payload.get("args", {})
    if not isinstance(args, dict):
        raise ProtocolError(f"args must be an object, got {type(args).__name__}")
    return Command(name=name, args=args)  # type: ignore[arg-type]


def decode_reply(line: str | bytes) -> Reply:
    """Read one wire line as a `Reply` (the MCP side of the socket)."""
    text = line.decode() if isinstance(line, bytes) else line
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProtocolError(f"not JSON: {exc}") from exc
    if not isinstance(payload, dict) or "ok" not in payload:
        raise ProtocolError("not a reply object")
    return Reply(
        ok=bool(payload["ok"]),
        result=payload.get("result"),
        error=payload.get("error"),
    )
