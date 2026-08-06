"""Room membership — who gets into a lab's rooms, and with what tag.

The invite link is a join-REQUEST link, so nobody walks in: every arrival lands
here first, is checked against the roster, and is either approved and tagged or
declined. That is why the link can be handed out freely.
"""

from __future__ import annotations

from aiogram import Router

from apps.lab.features.rooms.join import create_rooms_router

__all__ = ["create_rooms_router", "setup"]


async def setup(container: object) -> Router:
    """Feature entrypoint (`auto_discover`) — the join-request router."""
    return create_rooms_router()
