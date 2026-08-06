"""Redis Hash storage for trainee UI state in the Потенциальные tab.

Key schema: pot:session:{tid}
Fields: page, filter, opened_contact_id, search_query, sub_filter
TTL: 30 days, refreshed on every write (architecture §6.10).

Phase S5b: thread_id and msg_id fields removed (single main message lives in
RedisTraineeSession.main_msg_id).

No @stamina.retry — per `.claude/rules/error-handling.md #4`, local Docker
Redis uses redis-py's built-in reconnection.
"""

from __future__ import annotations

from typing import Final, Literal, TypedDict, cast

from redis.asyncio import Redis

from libs.core.i18n import _lang_var

_PREFIX: Final[str] = "pot:session"
_TTL_SECONDS: Final[int] = 30 * 86400


# Every screen a manager can stand on, by its OWN name (fix-3, owner
# 2026-07-30: «надо всё уметь различать — список, главная карточка, суб-меню и
# так далее»). One value per screen is what lets the instant mirror repaint the
# right thing — and, just as important, KEEP OUT of the brain dialog: repainting
# a card over a live conversation would be worse than not repainting at all.
# The closed screen vocabulary (fix-3 Post-work, type-design finding): a writer
# with a stray name is now a mypy error at the WRITE site, not a runtime skip.
type Screen = Literal["list", "card", "submenu_a", "submenu_b", "dialog"]

SCREEN_LIST: Final[Screen] = "list"
SCREEN_CARD: Final[Screen] = "card"
SCREEN_SUBMENU_A: Final[Screen] = "submenu_a"
SCREEN_SUBMENU_B: Final[Screen] = "submenu_b"
SCREEN_DIALOG: Final[Screen] = "dialog"


class PotentialUIState(TypedDict):
    page: int
    filter: str | None
    opened_contact_id: int | None
    search_query: str | None
    sub_filter: str | None
    current_screen: Screen | None
    # The owner's UI language, stamped at HER OWN screen writes — the mirror
    # repaints with THIS, never with the ambient context it runs inside
    # (a lab-room press renders in that room's language; live 2026-08-01 it
    # repainted a Russian
    # manager's card in Uzbek).
    lang: str


def _key(tid: int) -> str:
    return f"{_PREFIX}:{tid}"


def _thread_key(tid: int, contact_id: int) -> str:
    """fix-2 C15: one hash per (manager, girl); field = performer."""
    return f"pot:thread:{tid}:{contact_id}"


class RedisPotentialSession:
    __slots__ = ("_redis",)

    def __init__(self, redis: Redis) -> None:
        self._redis = redis

    async def save_ui_state(
        self,
        tid: int,
        *,
        page: int,
        filter_key: str | None,
        opened_contact_id: int | None,
        search_query: str | None = None,
        sub_filter: str | None = None,
        current_screen: str | None = None,
    ) -> None:
        mapping = {
            "page": str(page),
            "filter": filter_key or "",
            "opened_contact_id": (
                str(opened_contact_id) if opened_contact_id is not None else ""
            ),
            "search_query": search_query or "",
            "sub_filter": sub_filter or "",
            "current_screen": current_screen or "",
            # Stamped from the ambient var: every save_ui_state call is the
            # owner's own update, where LangMiddleware has already set it.
            "lang": _lang_var.get(),
        }
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(_key(tid), mapping=mapping)
            pipe.expire(_key(tid), _TTL_SECONDS)
            await pipe.execute()

    @staticmethod
    def _parse_raw(raw: dict[str, str]) -> PotentialUIState:
        opened = raw.get("opened_contact_id") or None
        return PotentialUIState(
            page=int(raw.get("page") or 0),
            filter=raw.get("filter") or None,
            opened_contact_id=int(opened) if opened else None,
            search_query=raw.get("search_query") or None,
            sub_filter=raw.get("sub_filter") or None,
            # Boundary cast: Redis only ever receives the constants above.
            current_screen=cast("Screen | None", raw.get("current_screen") or None),
            lang=raw.get("lang") or "ru",
        )

    async def get_ui_state(self, tid: int) -> PotentialUIState:
        raw: dict[str, str] = await self._redis.hgetall(_key(tid))  # type: ignore[misc]
        return self._parse_raw(raw)

    _TRAINEE_PREFIX: Final[str] = "call:session"

    async def get_handler_state(
        self,
        tid: int,
    ) -> tuple[int | None, PotentialUIState]:
        """Read main_msg_id + UI state in one Redis round-trip (S22d §19)."""
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hget(f"{self._TRAINEE_PREFIX}:{tid}", "main_msg_id")
            pipe.hgetall(_key(tid))
            results = await pipe.execute()
        msg_raw: str | None = results[0]
        raw: dict[str, str] = results[1] or {}
        msg_id = int(msg_raw) if msg_raw else None
        return msg_id, self._parse_raw(raw)

    async def save_main_msg_id(self, tid: int, msg_id: int) -> None:
        """Write THE main message id into the trainee key shared by both tabs.

        Mirrors `RedisTraineeSession.save_main_msg_id` (call_bot). Written here —
        not imported — to keep the potential→call_bot boundary intact; the key is
        the very same one `get_handler_state` already reads.
        """
        await self._redis.hset(  # type: ignore[misc]
            f"{self._TRAINEE_PREFIX}:{tid}", "main_msg_id", str(msg_id)
        )

    async def track_cleanup_msg_id(self, tid: int, msg_id: int) -> None:
        """Append a bot-sent message id to the /start batch-delete cleanup list.

        Mirrors `RedisTraineeSession.track_cleanup_msg_id` — same
        `call:session:{tid}:cleanup` LIST drained on /start.
        """
        await self._redis.rpush(f"{self._TRAINEE_PREFIX}:{tid}:cleanup", msg_id)  # type: ignore[misc]

    # -- fix-2 §4.5: the on-screen thread message, per (manager, girl, performer)
    # C15: a hash keyed by girl, field = performer, so one HDEL closes one
    # thread without touching the others. Ephemeral by design — the truth is
    # the event fold; this only remembers WHICH message is on screen.

    async def save_thread_msg_id(
        self, tid: int, contact_id: int, performer: str, msg_id: int
    ) -> None:
        """Remember the thread message now on screen for this performer."""
        key = _thread_key(tid, contact_id)
        async with self._redis.pipeline(transaction=False) as pipe:
            pipe.hset(key, performer, str(msg_id))
            pipe.expire(key, _TTL_SECONDS)
            await pipe.execute()

    async def get_thread_msg_id(
        self, tid: int, contact_id: int, performer: str
    ) -> int | None:
        """The thread message id on screen, or None when none is."""
        raw = await self._redis.hget(_thread_key(tid, contact_id), performer)  # type: ignore[misc]
        return int(raw) if raw else None

    async def clear_thread_msg_id(
        self, tid: int, contact_id: int, performer: str
    ) -> None:
        """Forget one performer's thread — the message is gone from screen."""
        await self._redis.hdel(_thread_key(tid, contact_id), performer)  # type: ignore[misc]

    async def set_current_screen(self, tid: int, screen: Screen | None) -> None:
        # Screen moves are owner updates too — re-stamp the language with them.
        await self._redis.hset(  # type: ignore[misc]
            _key(tid),
            mapping={"current_screen": screen or "", "lang": _lang_var.get()},
        )

    async def unlink(self, tid: int) -> None:
        """Full cleanup for deactivation procedure (architecture §18)."""
        await self._redis.unlink(_key(tid))
