"""A recording `UserbotPort` — the seam that lets T17 be tested without an account."""

from __future__ import annotations

from tooling.mcp.tg_rooms.daemon.observer import TwinRef


class FakeUserbot:
    """Records every call in order; each room gets the next synthetic chat id."""

    def __init__(
        self,
        *,
        pin_succeeds: bool = True,
        members: dict[int, tuple[int, ...]] | None = None,
    ) -> None:
        self.calls: list[tuple[str, object]] = []
        self.pin_succeeds = pin_succeeds
        self.members = members or {}
        self._next_chat_id = -1_000_000_000_001

    async def create_supergroup(self, title: str) -> int:
        self.calls.append(("create_supergroup", title))
        chat_id = self._next_chat_id
        self._next_chat_id -= 1
        return chat_id

    async def toggle_forum(self, chat_id: int) -> None:
        self.calls.append(("toggle_forum", chat_id))

    async def promote_bot(self, chat_id: int, bot_username: str) -> None:
        self.calls.append(("promote_bot", (chat_id, bot_username)))

    async def set_permissions(self, chat_id: int) -> None:
        self.calls.append(("set_permissions", chat_id))

    async def pin_general(self, chat_id: int) -> bool:
        self.calls.append(("pin_general", chat_id))
        return self.pin_succeeds

    async def set_title(self, chat_id: int, title: str) -> None:
        self.calls.append(("set_title", (chat_id, title)))

    async def set_photo(self, chat_id: int, path: str) -> None:
        self.calls.append(("set_photo", (chat_id, path)))

    async def list_members(self, chat_id: int) -> tuple[int, ...]:
        self.calls.append(("list_members", chat_id))
        return self.members.get(chat_id, ())

    @property
    def verbs(self) -> list[str]:
        """Just the call names, in order — what the ordering assertions read."""
        return [name for name, _ in self.calls]


class ExplodingUserbot(FakeUserbot):
    """Raises on `set_permissions`, standing in for any Telegram-side refusal."""

    async def set_permissions(self, chat_id: int) -> None:
        raise RuntimeError("CHAT_ADMIN_REQUIRED")


class StubFeed:
    """A `DeletionFeed` over two dicts — no database, no migration needed."""

    def __init__(
        self,
        *,
        room_for_group: dict[int, int] | None = None,
        twins: dict[tuple[int, int], TwinRef] | None = None,
        known: set[tuple[int, int]] | None = None,
    ) -> None:
        self.room_for_group = room_for_group or {}
        self.twins = twins or {}
        self.known = known if known is not None else set(self.twins)
        self.marked: list[tuple[int, int]] = []

    async def room_id_for_group(self, group_id: int) -> int | None:
        return self.room_for_group.get(group_id)

    async def mark_deleted(self, room_id: int, message_id: int) -> bool:
        if (room_id, message_id) not in self.known:
            return False
        self.marked.append((room_id, message_id))
        return True

    async def twin_ref(self, room_id: int, message_id: int) -> TwinRef | None:
        return self.twins.get((room_id, message_id))


class SpyDeleter:
    """A `TwinDeleter` that only remembers what it was asked to delete."""

    def __init__(self) -> None:
        self.deleted: list[tuple[int, int]] = []

    async def delete_message(self, group_id: int, message_id: int) -> None:
        self.deleted.append((group_id, message_id))
