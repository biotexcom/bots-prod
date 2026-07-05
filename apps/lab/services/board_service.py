"""BoardService — personal-topic open / rebuild, jump-link, and list toggle.

The personal topic is created on the first `📂 Топик` press. The DB is the truth:
if Telegram/Redis lost the topic (a sweep), the next press rebuilds it 1:1 from
`file_id`. A topic that is already live is just touched (no re-post). All renders
run hard-UZ.
"""

from __future__ import annotations

from dataclasses import replace
from uuid import uuid4

import structlog
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup
from structlog.contextvars import bound_contextvars

from apps.lab.config import LabConfig
from apps.lab.features.board.render import (
    base_caption,
    caption,
    force_uz,
    keyboard,
    topic_title,
)
from apps.lab.models.enums import LabEventType, LabSendStatus
from apps.lab.repositories.lab_partners_repo import LabPartnersRepository
from apps.lab.repositories.lab_repo import LabRepository
from libs.topics.topic_service import TopicService

logger = structlog.get_logger(__name__)

# Telegram private-supergroup deep-link offset: a `-100…` chat id maps to the
# public c/<internal> form by stripping the -100 prefix (= abs(id) - 10**12).
_SUPERGROUP_OFFSET = 10**12


class BoardService:
    __slots__ = ("_bot", "_partners", "_registry", "_repo", "_topics")

    def __init__(
        self,
        *,
        repo: LabRepository,
        topic_service: TopicService,
        bot: Bot,
        registry: dict[int, LabConfig],
        partners: LabPartnersRepository | None = None,
    ) -> None:
        self._repo = repo
        self._topics = topic_service
        self._bot = bot
        self._registry = registry
        # 1d C3: persists the on-demand general topic; optional so the 1c
        # fixtures stay valid (deliver to a general topic then requires it).
        self._partners = partners

    async def deliver_message(
        self,
        *,
        lab_id: int,
        send_id: int | None,
        text_uz: str,
        files: list[tuple[str, str]],
    ) -> int:
        """1d №6b: post a manager message (already name-prefixed by the
        caller) into the girl's topic (`send_id` set) or the lab's general
        «❓ Общие вопросы» topic. Media ride by their captured KIND — a photo
        file_id cannot ride sendDocument. Returns the TEXT message id (the
        C12 Q↔A pairing anchor)."""
        logger.info(
            "lab_deliver_started", lab_id=lab_id, send_id=send_id
        )
        cfg = self._registry[lab_id]
        if send_id is not None:
            thread_id = await self.open_topic(send_id, operator_id=0)
        else:
            thread_id = await self._ensure_general_topic(cfg)
        for file_id, kind in files:
            if kind == "photo":
                await self._bot.send_photo(
                    chat_id=cfg.group_id,
                    photo=file_id,
                    message_thread_id=thread_id,
                )
            else:
                await self._bot.send_document(
                    chat_id=cfg.group_id,
                    document=file_id,
                    message_thread_id=thread_id,
                )
        msg = await self._bot.send_message(
            chat_id=cfg.group_id,
            message_thread_id=thread_id,
            text=text_uz,
            parse_mode=None,
        )
        logger.info(
            "lab_deliver_completed",
            lab_id=lab_id,
            send_id=send_id,
            message_id=msg.message_id,
        )
        return int(msg.message_id)

    async def _ensure_general_topic(self, cfg: LabConfig) -> int:
        if cfg.general_topic_id is not None:
            return cfg.general_topic_id
        thread_id = await self._topics.ensure_personal_topic(
            group_id=cfg.group_id,
            key=f"lab_general:{cfg.lab_id}",
            name="❓ Общие вопросы",
        )
        if self._partners is not None:
            # Persisted so a message in this thread reverse-resolves as
            # "general" after a Redis flush (C3); the frozen registry keeps
            # None until restart — the Redis key serves the same run.
            await self._partners.set_general_topic_id(cfg.lab_id, thread_id)
        return thread_id

    async def open_topic(self, send_id: int, *, operator_id: int) -> int:
        """Ensure the personal topic exists (create / rebuild) and return its id."""
        with bound_contextvars(flow_run_id=str(uuid4())):
            logger.info("lab_topic_opened_started", send_id=send_id)
            prior = await self._repo.has_event(send_id, LabEventType.TOPIC_CREATED)
            send = await self._repo.get(send_id)
            assert send is not None
            cfg = self._registry[send.lab_id]
            force_uz()
            thread_id = await self._topics.ensure_personal_topic(
                group_id=cfg.group_id, key=f"send:{send_id}", name=topic_title(send)
            )
            if send.topic_thread_id == thread_id:
                # Already live and known — no re-post, just keep it warm.
                await self._repo.touch_activity(send_id)
                logger.info(
                    "lab_topic_opened_completed", send_id=send_id, action="touch"
                )
                return thread_id

            if prior:
                # Rebuild 1:1 from file_id (Telegram/Redis lost the topic via a sweep).
                files = [
                    replace(f, caption=base_caption(send))
                    for f in await self._repo.passport_files(send_id)
                ]
                await self._topics.rebuild_from_files(
                    group_id=cfg.group_id, thread_id=thread_id, files=files
                )
            else:
                # First create — post + pin the passport as the topic anchor.
                msg = await self._bot.send_photo(
                    chat_id=cfg.group_id,
                    message_thread_id=thread_id,
                    photo=send.passport_file_id,
                    caption=base_caption(send),
                    parse_mode=None,
                )
                await self._bot.pin_chat_message(
                    chat_id=cfg.group_id, message_id=msg.message_id
                )
            await self._repo.set_topic_thread(
                send_id, thread_id, restored=prior, created_by=operator_id
            )
            logger.info(
                "lab_topic_opened_completed",
                send_id=send_id,
                action="rebuild" if prior else "create",
            )
            return thread_id

    def jump_link(self, group_id: int, thread_id: int) -> str:
        internal = abs(group_id) - _SUPERGROUP_OFFSET
        return f"https://t.me/c/{internal}/{thread_id}"

    async def toggle_list(
        self, send_id: int, *, show: bool
    ) -> tuple[str, InlineKeyboardMarkup]:
        """Recompute the board caption + keyboard with the panel shown/hidden."""
        send = await self._repo.get(send_id)
        assert send is not None
        force_uz()
        has_topic = send.status is LabSendStatus.NO_SHOW and await self._repo.has_event(
            send_id, LabEventType.TOPIC_CREATED
        )
        return (
            caption(send, show_panel=show),
            keyboard(send, show_panel=show, has_topic=has_topic),
        )
