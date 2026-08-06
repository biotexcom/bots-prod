"""Prod database writes: a FIXED set of parameterised statements, nothing composed.

Queue §15 c2. Every statement this module can run is written out below, in full,
at import time. There is no builder, no format call, no f-string: the only thing
a caller supplies is the PARAMETER LIST, which travels as JSON and reaches
Postgres through real `$1` binds on the far side.

That is the whole point. An MCP tool the owner drives in chat must not be able to
turn a typo into arbitrary SQL against production.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import Mapping, Sequence
from typing import Final, Literal

import structlog

logger = structlog.get_logger(__name__)

type OpName = Literal[
    "create_room",
    "set_invite_link",
    "rooms_for_lab",
    "add_manager",
    "deactivate_manager",
    "add_lab_operator",
    "remove_lab_operator",
    "roster_of_lab",
]

OPS: Final[Mapping[str, str]] = {
    "create_room": (
        "INSERT INTO call_bot.rooms (owner_kind, owner_id, language, group_id) "
        "VALUES ($1, $2, $3, $4) RETURNING id"
    ),
    "set_invite_link": (
        "UPDATE call_bot.rooms SET invite_link = $2 WHERE id = $1 RETURNING id"
    ),
    "rooms_for_lab": (
        "SELECT id, language, group_id, invite_link FROM call_bot.rooms "
        "WHERE owner_kind = 'lab' AND owner_id = $1 AND is_active ORDER BY language"
    ),
    "add_manager": (
        "INSERT INTO call_bot.managers (telegram_id, pseudonym, role) "
        "VALUES ($1, $2, $3) "
        "ON CONFLICT (telegram_id) DO UPDATE SET is_active = true, role = $3 "
        "RETURNING id"
    ),
    "deactivate_manager": (
        "UPDATE call_bot.managers SET is_active = false WHERE telegram_id = $1 "
        "RETURNING id"
    ),
    "add_lab_operator": (
        "INSERT INTO call_bot.lab_partner_operators (lab_id, telegram_id) "
        "VALUES ($1, $2) ON CONFLICT DO NOTHING RETURNING lab_id"
    ),
    "remove_lab_operator": (
        "DELETE FROM call_bot.lab_partner_operators "
        "WHERE lab_id = $1 AND telegram_id = $2 RETURNING lab_id"
    ),
    "roster_of_lab": (
        "SELECT o.telegram_id FROM call_bot.lab_partner_operators o "
        "WHERE o.lab_id = $1 "
        "UNION ALL "
        "SELECT m.telegram_id FROM call_bot.managers m "
        "WHERE m.is_active AND m.role IN ('manager', 'trainee', 'owner')"
    ),
}


class ProdOpError(Exception):
    """The remote statement did not run."""


class ProdOpsRunner:
    """Runs one of `OPS` on the production database over a FIXED remote command.

    The command line is configuration (`TG_ROOMS_PROD_REMOTE_CMD`), never built
    from a tool argument, and the payload rides stdin as JSON — so no caller
    input is ever concatenated into a shell word or into SQL.
    """

    __slots__ = ("_argv",)

    def __init__(self, remote_argv: Sequence[str]) -> None:
        if not remote_argv:
            raise ProdOpError(
                "no prod remote command configured — set TG_ROOMS_PROD_REMOTE_CMD"
            )
        self._argv = tuple(remote_argv)

    async def run(self, op: str, params: Sequence[object]) -> list[dict[str, object]]:
        """Run one named op and return its rows."""
        sql = OPS.get(op)
        if sql is None:
            raise ProdOpError("unknown prod op: " + op)
        payload = json.dumps({"sql": sql, "params": list(params)})
        process = await asyncio.create_subprocess_exec(
            *self._argv,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        out, err = await process.communicate(payload.encode())
        if process.returncode != 0:
            logger.error("tg_rooms_prod_op_failed", op=op, code=process.returncode)
            raise ProdOpError(op + " failed: " + err.decode().strip())
        answer = json.loads(out.decode() or "[]")
        # A remote that answered something other than a row LIST is a remote we
        # do not understand — `list()` on a dict would quietly hand back its KEYS
        # and the caller would read them as data.
        if not isinstance(answer, list):
            raise ProdOpError(
                op + " answered " + type(answer).__name__ + ", expected a row list"
            )
        logger.info("tg_rooms_prod_op_completed", op=op)
        return [dict(row) for row in answer]
