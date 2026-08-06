"""The prod guardrails (queue §15 c1).

Four Bot API methods are one-way on a production token: `logOut` and `close`
detach the bot from Telegram's servers for ~10 minutes, `setWebhook` silently
redirects every live update away from production, and `getUpdates` fights the
running webhook for them. Any of the four, aimed at prod by mistake, takes the
clinic's bot down while people are using it.

So they are refused IN CODE, not by remembering. Dev is untouched — the one-time
`logOut` on the dev token is a documented setup step.
"""

from __future__ import annotations

from typing import Final

import structlog

from tooling.mcp.tg_rooms.profiles import ProfileName

logger = structlog.get_logger(__name__)

FORBIDDEN_PROD_BOT_METHODS: Final[frozenset[str]] = frozenset(
    {"logOut", "close", "setWebhook", "getUpdates"}
)


class ForbiddenProdCall(Exception):
    """A one-way Bot API call was aimed at the production token."""


def ensure_bot_call_allowed(profile: ProfileName, method: str) -> None:
    """Refuse the four one-way calls on prod. Raises `ForbiddenProdCall`."""
    if profile == "prod" and method in FORBIDDEN_PROD_BOT_METHODS:
        raise ForbiddenProdCall(
            method + " is forbidden on the production bot token — it would take "
            "the live bot down"
        )


def record_prod_call(profile: ProfileName, tool: str, **fields: object) -> None:
    """Leave a trail for every prod-targeted action, so none is invisible later."""
    if profile == "prod":
        logger.info("tg_rooms_prod_call", tool=tool, **fields)
