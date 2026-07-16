"""ф5 §4.5: the STATE block the doctor brain reads on its first turn — composed
by CODE, so the brain never computes an age, never guesses a file id, and can
point at a deviation by the same NUMBER the doctor sees under the file."""

from __future__ import annotations

from datetime import date
from unittest.mock import patch

import structlog

from apps.doctor.models.case import DoctorCase
from apps.doctor.models.enums import ChosenKind
from apps.doctor.models.snapshot import (
    CaseHeader,
    CaseRound,
    DoctorCaseSnapshot,
    FileRefEntry,
)
from apps.doctor.services.verdict_context import build_verdict_state
from libs.doctor_link import CaseBrainFacts
from libs.lab_link import (
    CollectedFile,
    CollectedParameter,
    CollectedSet,
    CollectedSlot,
)

_TODAY = date(2026, 7, 14)


def _facts() -> CaseBrainFacts:
    return CaseBrainFacts(
        history="HISTORY:\n…",
        donor_age_gate_open=True,
        age_line_ru="донор по возрасту: открыт (24)",
    )


def _case() -> DoctorCase:
    return DoctorCase(
        id=11,
        contact_id=77,
        doctor_id=10,
        topic_thread_id=42,
        pending_question=False,
        last_activity_at=None,  # type: ignore[arg-type]
    )


def _collected() -> CollectedSet:
    return CollectedSet(
        send_id=5,
        program="surrogate",
        passport_file_id="pp",
        passport_name="Каримова Камила",
        slots=(
            CollectedSlot(
                slot_id="cbc",
                label_ru="ОАК",
                kind="analysis",
                is_document=False,
                form_date=date(2026, 6, 8),
                conclusion=None,
                recommendation=None,
                has_finding=False,
                parameters=(
                    CollectedParameter(
                        name="Гемоглобин",
                        value="90",
                        unit="г/л",
                        reference="120–150",
                        flag="below",
                    ),
                    CollectedParameter(
                        name="Лейкоциты",
                        value="6.1",
                        unit="10^9/л",
                        reference="4–9",
                        flag="normal",
                    ),
                ),
                files=(
                    CollectedFile(
                        file_id="f-oak",
                        file_kind="photo",
                        size_bytes=None,
                        gs_uri=None,
                    ),
                ),
            ),
            CollectedSlot(
                slot_id="us_pelvis",
                label_ru="УЗИ малого таза",
                kind="ultrasound",
                is_document=False,
                form_date=date(2026, 6, 20),
                conclusion="Аденомиоз",
                recommendation="контроль через 3 месяца",
                has_finding=True,
                parameters=(),
                files=(
                    CollectedFile(
                        file_id="f-uzi",
                        file_kind="document",
                        size_bytes=None,
                        gs_uri=None,
                    ),
                ),
            ),
        ),
    )


def _snapshot(chosen: ChosenKind | None = None) -> DoctorCaseSnapshot:
    return DoctorCaseSnapshot(
        header=CaseHeader(
            passport_file_id="pp",
            program="surrogate",
            girl_name="Каримова Камила",
            passport_name="Каримова Камила",
            manager="Айнура",
            checklist=["ОАК", "УЗИ малого таза"],
        ),
        rounds=[
            CaseRound(
                no=1,
                kind="primary",
                send_id=5,
                chosen_kind=chosen,
                file_refs=[
                    FileRefEntry(file_no=3, file_id="f-oak", kind="photo"),
                    FileRefEntry(file_no=7, file_id="f-uzi", kind="document"),
                ],
            )
        ],
    )


def _build(snapshot: DoctorCaseSnapshot) -> str:
    with patch(
        "apps.doctor.services.verdict_context.business_today", return_value=_TODAY
    ):
        return build_verdict_state(
            case=_case(),
            snapshot=snapshot,
            cs=_collected(),
            facts=_facts(),
            duty="surrogate_verdict",
        )


def test_golden_state_block() -> None:
    assert _build(_snapshot()) == (
        "программа: суррогатное материнство (сурмама)\n"
        "раунд 1 (primary)\n"
        "панель: ОАК, УЗИ малого таза\n"
        "отклонения:\n"
        "ОАК от 2026-06-08: Гемоглобин 90 г/л ↓ (норма 120–150) — файл 3\n"
        "УЗИ малого таза: Аденомиоз — файл 7 (рекомендовано: контроль через 3 месяца)\n"
        "файлы:\n"
        "файл 3: ОАК\n"
        "файл 7: УЗИ малого таза\n"
        "донор по возрасту: открыт (24)\n"
        "ОЖИДАЕТСЯ: раунд 1 (primary) · ждём вердикт\n"
        "сегодня 2026-07-14\n"
        "менеджер: Айнура"
    )


def test_legacy_chosen_kind_no_longer_rides_into_state() -> None:
    # f7 §4.9: the buttons died — a persisted chosen_kind renders NO state line.
    state = _build(_snapshot(ChosenKind.CURE_FIRST))
    assert "выбранный тип" not in state


def test_a_file_never_delivered_renders_a_dash_and_warns() -> None:
    snapshot = _snapshot()
    # The УЗИ file was collected but never posted into the topic — the doctor
    # cannot see a number for it, so the brain must not invent one.
    snapshot = snapshot.model_copy(
        update={
            "rounds": [
                snapshot.rounds[0].model_copy(
                    update={
                        "file_refs": [
                            FileRefEntry(file_no=3, file_id="f-oak", kind="photo")
                        ]
                    }
                )
            ]
        }
    )
    with structlog.testing.capture_logs() as logs:
        state = _build(snapshot)
    assert "Аденомиоз — файл —" in state
    assert any(e["event"] == "doctor_state_file_unmatched" for e in logs)
