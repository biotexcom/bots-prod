"""The doctor's topic talks — the doctor-side `brain_dialog` adapter (ф5 §4.4;
f7 observer §4.5).

A text line in a girl's personal topic enters the dialog: the message IS the
entry, there is no screen to open. Handlers are ENQUEUE-ONLY (§4.18-A6): resolve
the case, retire live keyboards (A4 — stale pre-rework buttons die on new
input), submit the line to the per-topic conductor. The batch runner
(`runner.py`) composes prompts and drives the engine; FSM state is topic-shared
(CHAT_TOPIC, D1), so many writers drive ONE dialog.

The ✅ confirm-press machinery is DELETED (2026-08-17, the no-button rework):
the brain records a rights holder's pronounced decision through its tools in
the same turn — there is no proposal screen, no press gate, no relay execution.
"""

from __future__ import annotations

import structlog
from aiogram import F, Router
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from dishka.integrations.aiogram import FromDishka, inject

from apps.doctor.features.board.render import force_ru
from apps.doctor.features.dialog.media import (
    DoctorMediaSeam,
    _retire_live_keyboards,
    handle_media,
)
from apps.doctor.services.dialog_service import DoctorDialogService
from libs.core.timezone import now_tashkent
from libs.files.capture import FileCaptureService
from libs.flows.brain_dialog import BrainDialogSG
from libs.flows.topic_turns import TopicKey, TopicLine, TopicTurnConductor
from libs.models.enums import Surface
from libs.telegram.direct_address import is_direct_address
from libs.telegram.group_sender import GroupSender
from libs.vision.transcribe import (
    AudioTranscriber,
)

logger = structlog.get_logger(__name__)


def create_doctor_dialog_router() -> Router:
    """Build the doctor topic-dialog router (name='doctor_dialog')."""
    router = Router(name="doctor_dialog")

    @router.message(F.text, StateFilter(None, BrainDialogSG))
    @inject
    async def on_doctor_dialog_text(
        msg: Message,
        state: FSMContext,
        dialog: FromDishka[DoctorDialogService],
        conductor: FromDishka[TopicTurnConductor],
        sender: FromDishka[GroupSender],
    ) -> None:
        # Enqueue-only (§4.18-A6): the widened StateFilter (None + ALL brain
        # states) means a line arriving during `normalizing` queues instead of
        # falling through to the media catch-all (the §1 silent-drop, now dead).
        assert msg.from_user is not None
        assert msg.bot is not None
        topic = await dialog.case_for_topic(
            chat_id=msg.chat.id, thread_id=msg.message_thread_id
        )
        if topic is None:
            # The General thread (C26) or plain chatter in a dead topic.
            return
        force_ru()
        await _retire_live_keyboards(msg, state, sender)
        line = TopicLine(
            message_id=msg.message_id,
            from_id=msg.from_user.id,
            text=msg.text or "",
            surface=Surface.DOCTOR_OPERATOR.value,
            ts=now_tashkent().isoformat(),
            reply_to_message_id=(
                msg.reply_to_message.message_id
                if msg.reply_to_message is not None
                else None
            ),
            reply_quote=(
                msg.reply_to_message.text
                if msg.reply_to_message is not None and msg.reply_to_message.text
                else None
            ),
        )
        await conductor.submit(
            TopicKey(chat_id=msg.chat.id, thread_id=msg.message_thread_id),
            line,
            urgent=await is_direct_address(msg),
        )

    @router.message()
    @inject
    async def on_doctor_dialog_media(
        msg: Message,
        state: FSMContext,
        dialog: FromDishka[DoctorDialogService],
        conductor: FromDishka[TopicTurnConductor],
        transcriber: FromDishka[AudioTranscriber],
        capture: FromDishka[FileCaptureService],
        sender: FromDishka[GroupSender],
    ) -> None:
        # The media seam's deps are all APP-scoped singletons — the same
        # instances whether injected or resolved, so the fire-and-forget
        # capture/transcribe tasks stay safe (F2-21: the lift rides the sender).
        seam = DoctorMediaSeam(
            dialog=dialog,
            conductor=conductor,
            transcriber=transcriber,
            capture=capture,
            sender=sender,
        )
        await handle_media(msg, state, seam)

    return router
