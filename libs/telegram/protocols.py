"""Protocols for domain-agnostic Telegram topic management.

Split by use-case (ISP) so implementations don't have to raise NotImplementedError
for methods they don't own. Each consumer depends only on the slice it needs:
- call_bot disposition service needs PotentialTopicEnsurer.
- webapp contact endpoint needs PotentialTopicEnsurer.
- call_bot trainee /start needs CallTopicEnsurer + PotentialTopicEnsurer +
  ContactSelectionReader.
- selection /start needs PotentialTopicRefresher (+ PotentialTopicHider
  when S6 wires final flows).

Also exports `TopicApi` — a Protocol over the four Bot API wrapper coroutines
in `libs.telegram.topics`. Services depend on the Protocol (not the module)
so tests can swap in `AsyncMock()` adhering to the same contract.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from aiogram import Bot


@runtime_checkable
class CallTopicEnsurer(Protocol):
    async def ensure_call_topic(self, telegram_id: int) -> int: ...


@runtime_checkable
class PotentialTopicEnsurer(Protocol):
    async def ensure_potential_topic(self, telegram_id: int) -> int: ...


@runtime_checkable
class PotentialTopicHider(Protocol):
    async def hide_potential_if_empty(self, telegram_id: int) -> None: ...


@runtime_checkable
class PotentialTopicRefresher(Protocol):
    async def refresh_potential_work_message(self, telegram_id: int) -> None: ...


@runtime_checkable
class TopicApi(Protocol):
    """Interface for `libs.telegram.topics` — lets services swap implementations."""

    async def create_topic(
        self,
        bot: Bot,
        *,
        chat_id: int,
        name: str,
        icon_color: int = ...,
    ) -> int: ...

    async def hide_topic(
        self,
        bot: Bot,
        *,
        chat_id: int,
        thread_id: int,
    ) -> None: ...

    async def unhide_topic(
        self,
        bot: Bot,
        *,
        chat_id: int,
        thread_id: int,
    ) -> None: ...

    async def delete_topic(
        self,
        bot: Bot,
        *,
        chat_id: int,
        thread_id: int,
    ) -> None: ...
