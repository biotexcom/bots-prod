"""ф5 §4.18-A1: every line the brain reads is attributed — `[HH:MM] Имя (роль)`.

The role comes from the registry, never from the text: the brain must know that
a nurse's «можно брать» is not a verdict, and that the owner writing here is a
manager (a legal writer with no right to decide).
"""

from __future__ import annotations

from datetime import UTC, datetime
from unittest.mock import AsyncMock, patch

import pytest

from apps.doctor.config import DoctorGroupConfig, DoctorRegistry, DutyRow
from apps.doctor.models.enums import DoctorDutyKind, DoctorGroupLabel
from apps.doctor.services.speakers import Speaker, resolve_speaker, speaker_prefix
from libs.core.timezone import TASHKENT
from libs.models.enums import ManagerRole
from libs.models.manager import Manager

_TG_GROUP = -100_1
_GROUP_DB = 1
_DOCTOR_TG = 500
_CHIEF_TG = 700
_NURSE_TG = 800
_OWNER_TG = 900
_STRANGER_TG = 999


def _registry() -> DoctorRegistry:
    def _row(
        duty_id: int, doctor_id: int, duty: DoctorDutyKind, tg: int, name: str
    ) -> DutyRow:
        return DutyRow(
            duty_id=duty_id,
            doctor_id=doctor_id,
            doctor_telegram_id=tg,
            doctor_full_name=name,
            duty=duty,
            group_db_id=_GROUP_DB,
            tg_group_id=_TG_GROUP,
            is_primary=True,
        )

    return DoctorRegistry(
        groups=(
            DoctorGroupConfig(
                group_db_id=_GROUP_DB,
                tg_group_id=_TG_GROUP,
                label=DoctorGroupLabel.DOCTOR_1,
            ),
        ),
        duties=(
            _row(
                1, 10, DoctorDutyKind.SURROGATE_VERDICT, _DOCTOR_TG, "Иванова Наталья"
            ),
            _row(2, 30, DoctorDutyKind.VERDICT_OVERRIDE, _CHIEF_TG, "Петров Пётр"),
        ),
    )


def _manager(pseudonym: str = "Айнура") -> Manager:
    return Manager(
        id=1,
        telegram_id=_OWNER_TG,
        pseudonym=pseudonym,
        role=ManagerRole.MANAGER,
        is_active=True,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )


async def _resolve(
    telegram_id: int, *, nurse_name: str | None = None, manager: Manager | None = None
) -> Speaker | None:
    repo = AsyncMock()
    repo.nurse_name.return_value = nurse_name
    checker = AsyncMock()
    checker.get_by_telegram_id.return_value = manager
    return await resolve_speaker(
        _registry(),
        repo,
        checker,
        tg_group_id=_TG_GROUP,
        group_db_id=_GROUP_DB,
        telegram_id=telegram_id,
    )


async def test_duty_doctor_is_vrach() -> None:
    assert await _resolve(_DOCTOR_TG) == Speaker(name="Иванова Наталья", role_ru="врач")


async def test_override_duty_is_glavvrach() -> None:
    assert await _resolve(_CHIEF_TG) == Speaker(name="Петров Пётр", role_ru="главврач")


async def test_nurse_is_medsestra() -> None:
    speaker = await _resolve(_NURSE_TG, nurse_name="Сидорова Анна")
    assert speaker == Speaker(name="Сидорова Анна", role_ru="медсестра")


async def test_active_manager_is_a_named_writer() -> None:
    # The owner writes in both doctor groups (LOCKED): he is a legal speaker with
    # the «менеджер» label — the rights layer still refuses him a verdict.
    speaker = await _resolve(_OWNER_TG, manager=_manager())
    assert speaker == Speaker(name="Айнура", role_ru="менеджер")


async def test_stranger_resolves_to_nobody() -> None:
    assert await _resolve(_STRANGER_TG) is None


def test_prefix_carries_the_tashkent_time() -> None:
    # The clock is patched where it is USED (timezone.md §Tests) — the business
    # clock is Tashkent, so a 09:05 UTC line reads 14:05 to the doctor.
    with patch(
        "apps.doctor.services.speakers.now_tashkent",
        return_value=datetime(2026, 7, 14, 14, 5, tzinfo=TASHKENT),
    ):
        line = speaker_prefix(Speaker(name="Иванова Наталья", role_ru="врач"), "Ок")
    assert line == "[14:05] Иванова Наталья (врач): Ок"


@pytest.mark.parametrize("text", ["Ок", "многострочный\nответ"])
def test_prefix_never_loses_the_text(text: str) -> None:
    assert speaker_prefix(Speaker(name="X", role_ru="врач"), text).endswith(text)


def test_prefix_carries_the_message_id_and_the_enqueue_stamp() -> None:
    # ф5а §4.5: the batched form tags the #id (so the brain can cite the
    # authorizing line) and stamps each line's OWN enqueue time, not run time.
    line = speaker_prefix(
        Speaker(name="Иванова Наталья", role_ru="врач"),
        "текст",
        message_id=12345,
        stamp="2026-07-14T10:32:00+05:00",
    )
    assert line == "[10:32 #12345] Иванова Наталья (врач): текст"


def test_prefix_without_a_message_id_keeps_the_f5_shape() -> None:
    with patch(
        "apps.doctor.services.speakers.now_tashkent",
        return_value=datetime(2026, 7, 14, 14, 5, tzinfo=TASHKENT),
    ):
        line = speaker_prefix(Speaker(name="X", role_ru="врач"), "Ок")
    assert line == "[14:05] X (врач): Ок"
