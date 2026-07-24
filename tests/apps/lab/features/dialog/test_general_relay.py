"""f8c row 29 — the lab General relay commit: recipient resolution/refusal and
delivery/bookkeeping. Tests the two core functions directly (they carry the real
logic); the handler wiring is covered by the lab-dialog handler suite."""

from unittest.mock import AsyncMock, patch

import pytest

from apps.lab.config import LabConfig
from apps.lab.features.dialog.handlers import (
    _DoctorTarget,
    _general_relay_body,
    _ManagerTarget,
    _RelayPress,
    _resolve_relay_target,
)
from libs.flows.delivered_refs import DeliveredKind, DeliveredRef, DeliveredRefsRepo
from libs.flows.observer_proposals import (
    ObserverProposalKind,
    PressClass,
    ProposalConfidence,
    ProposalPressSide,
    ProposalRow,
    RelayOutPayload,
)
from libs.lab_link import RelayOrigin
from libs.models.enums import SpeakerRole

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_CHAT = -100
_CFG = LabConfig(lab_id=7, name="Лаборатория", group_id=_CHAT)


def _payload(recipient: str, *, files: bool = False) -> RelayOutPayload:
    return RelayOutPayload(
        recipient=recipient,
        text="javob",
        text_ru="ответ",
        press_class=PressClass.QA,
        file_ids=["G1"] if files else [],
        file_kinds=["document"] if files else [],
    )


def _row() -> ProposalRow:
    return ProposalRow(
        id=42,
        contact_id=None,
        surface="lab",
        chat_id=_CHAT,
        thread_id=None,
        kind=ObserverProposalKind.RELAY_OUT,
        confidence=ProposalConfidence.CONFIDENT,
        summary="s",
        payload={},
        trigger_span=None,
        brain_version="abc",
        model="sonnet",
        proposal_msg_id=610,
        fate=None,
        fate_at=None,
        fate_actor_id=None,
        fate_actor_role=None,
        edit_diff=None,
        superseded_by=None,
        wrong_role_presses=0,
        effect_event_id=None,
        relay=None,
        created_at=None,
    )


def _manager_ref(sender_id: int) -> DeliveredRef:
    return DeliveredRef(
        chat_id=_CHAT,
        message_id=500,
        thread_id=None,
        kind=DeliveredKind.MANAGER_MSG,
        ref={"sender_id": sender_id, "event_id": None},
    )


def _origin_ref(**origin: object) -> DeliveredRef:
    return DeliveredRef(
        chat_id=_CHAT,
        message_id=500,
        thread_id=None,
        kind=DeliveredKind.MANAGER_MSG,
        ref={"sender_id": 9, "event_id": None, "origin": origin},
    )


# ------------------------------------------------------------------ resolution


async def test_resolve_manager_via_recent_senders() -> None:
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    delivered.recent_manager_senders.return_value = [4001]
    target = await _resolve_relay_target(_payload("manager"), {}, delivered, _CHAT)
    assert target == _ManagerTarget(manager_id=4001)


async def test_resolve_manager_via_reply_target_ref() -> None:
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    delivered.get_many.return_value = {555: _manager_ref(7007)}
    target = await _resolve_relay_target(
        _payload("manager"), {"reply_target": 555}, delivered, _CHAT
    )
    assert target == _ManagerTarget(manager_id=7007)  # the reply-target wins
    delivered.recent_manager_senders.assert_not_called()


async def test_resolve_manager_refuses_when_no_sender() -> None:
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    delivered.recent_manager_senders.return_value = []
    got = await _resolve_relay_target(_payload("manager"), {}, delivered, _CHAT)
    assert got is None


async def test_resolve_doctor_via_latest_with_origin() -> None:
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    delivered.latest_with_origin.return_value = _origin_ref(
        pid=7, contact_id=99, case_id=3, duty="donor_verdict", doctor_group_id=-555
    )
    target = await _resolve_relay_target(_payload("doctor"), {}, delivered, _CHAT)
    assert isinstance(target, _DoctorTarget)
    assert target.origin.pid == 7 and target.origin.duty == "donor_verdict"


async def test_resolve_doctor_refuses_when_no_origin() -> None:
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    delivered.latest_with_origin.return_value = None
    got = await _resolve_relay_target(_payload("doctor"), {}, delivered, _CHAT)
    assert got is None


async def test_resolve_lab_recipient_refuses_defensively() -> None:
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    got = await _resolve_relay_target(_payload("lab"), {}, delivered, _CHAT)
    assert got is None


# ------------------------------------------------------------------ delivery


def _container(**deps: object) -> AsyncMock:
    from libs.doctor_link import DoctorDispatcher
    from libs.telegram.group_sender import GroupSender

    real_map: dict[object, object] = {
        DeliveredRefsRepo: deps.get("delivered"),
        DoctorDispatcher: deps.get("dispatcher"),
        GroupSender: deps.get("sender"),
    }
    c = AsyncMock()
    c.get = AsyncMock(side_effect=lambda t: real_map[t])
    return c


async def test_general_relay_body_manager_dm_delivers_and_records() -> None:
    bot = AsyncMock()
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    proposals = AsyncMock(spec=ProposalPressSide)
    container = _container(delivered=delivered)
    with (
        patch(
            "apps.lab.features.dialog.handlers.send_named_dm",
            AsyncMock(return_value=[900, 901]),
        ) as dm,
        patch(
            "apps.lab.features.dialog.handlers.write_confirmed_fate",
            AsyncMock(return_value=False),
        ) as wcf,
    ):
        await _general_relay_body(
            _RelayPress(cfg=_CFG, proposals=proposals, row=_row()),
            bot,
            presser_id=500,
            payload=_payload("manager", files=True),
            target=_ManagerTarget(manager_id=4001),
            container=container,
            sender=AsyncMock(),
        )
    dm.assert_awaited_once()
    assert dm.await_args is not None
    assert dm.await_args.args[1] == 4001  # the manager DM chat
    # F2-45: lab answer to a manager = 🔬 + bold lab name + blank line + text.
    assert dm.await_args.args[2] == "🔬 <b>Лаборатория</b>\n\nответ"
    assert dm.await_args.args[3] == [("G1", "document")]  # the stashed file
    proposals.record_relay_sent.assert_awaited_once()
    relay = proposals.record_relay_sent.await_args.args[1]
    assert relay["recipient"] == "manager" and relay["sent_msg_ids"] == [900, 901]
    assert delivered.record.await_count == 2  # one LAB_ANSWER ref per posted msg
    ref_kw = delivered.record.await_args_list[0].kwargs
    assert ref_kw["kind"] is DeliveredKind.LAB_ANSWER
    assert ref_kw["chat_id"] == 4001 and ref_kw["ref"] == {"event_id": None, "pid": 42}
    proposals.record_relay_answered.assert_not_called()  # no origin for a manager
    wcf.assert_awaited_once()


async def test_general_relay_body_doctor_girl_bound_calls_dispatcher() -> None:
    from libs.doctor_link import DoctorDispatcher

    bot = AsyncMock()
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    proposals = AsyncMock(spec=ProposalPressSide)
    dispatcher = AsyncMock(spec=DoctorDispatcher)
    dispatcher.deliver_manager_message.return_value = 7777
    container = _container(delivered=delivered, dispatcher=dispatcher)
    with patch(
        "apps.lab.features.dialog.handlers.write_confirmed_fate",
        AsyncMock(return_value=False),
    ):
        await _general_relay_body(
            _RelayPress(cfg=_CFG, proposals=proposals, row=_row()),
            bot,
            presser_id=500,
            payload=_payload("doctor", files=True),
            target=_DoctorTarget(
                origin=RelayOrigin(
                    pid=7,
                    contact_id=99,
                    case_id=3,
                    duty="donor_verdict",
                    doctor_group_id=-555,
                )
            ),
            container=container,
            sender=AsyncMock(),
        )
    kw = dispatcher.deliver_manager_message.await_args.kwargs
    assert kw["contact_id"] == 99 and kw["duty"] == "donor_verdict"
    assert kw["files"] == [("G1", "document")] and kw["sender_name"] == "Лаборатория"
    # F2-45: the doctor topic must render the 🔬 lab voice, not the 👩‍💼 default.
    assert kw["sender_role"] is SpeakerRole.LAB_OPERATOR
    # the doctor's open-question line closes on the delivered answer
    proposals.record_relay_answered.assert_awaited_once_with(7, 7777)


async def test_general_relay_body_doctor_girl_less_posts_to_group_general() -> None:
    from libs.telegram.group_sender import GroupSender

    bot = AsyncMock()
    delivered = AsyncMock(spec=DeliveredRefsRepo)
    proposals = AsyncMock(spec=ProposalPressSide)
    sender = AsyncMock(spec=GroupSender)
    sender.send_message.return_value = AsyncMock(message_id=8000)
    sender.send_document.return_value = AsyncMock(message_id=8001)
    container = _container(delivered=delivered, sender=sender)
    with patch(
        "apps.lab.features.dialog.handlers.write_confirmed_fate",
        AsyncMock(return_value=False),
    ):
        await _general_relay_body(
            _RelayPress(cfg=_CFG, proposals=proposals, row=_row()),
            bot,
            presser_id=500,
            payload=_payload("doctor", files=True),
            target=_DoctorTarget(
                origin=RelayOrigin(
                    pid=7,
                    contact_id=None,
                    case_id=None,
                    duty=None,
                    doctor_group_id=-555,
                )
            ),
            container=container,
            sender=sender,
        )
    sender.send_message.assert_awaited_once()
    assert sender.send_message.await_args.args[0] == -555  # the doctor group
    # F2-45: the girl-less doctor-General post carries the composed speech, so
    # the send flips from plain to HTML.
    assert sender.send_message.await_args.kwargs["text"] == (
        "🔬 <b>Лаборатория</b>\n\nответ"
    )
    assert sender.send_message.await_args.kwargs["parse_mode"] == "HTML"
    # coverage review #6: the attached file rides the kind dispatch — a document
    # goes via send_document into the same group General (photo would use
    # send_photo; the twin kind is covered by the manager-DM files test).
    sender.send_document.assert_awaited_once()
    assert sender.send_document.await_args.args[:2] == (-555, "G1")
    sender.send_photo.assert_not_awaited()
    proposals.record_relay_answered.assert_awaited_once_with(7, 8000)
