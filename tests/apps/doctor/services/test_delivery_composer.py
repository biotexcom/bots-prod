"""compose_delivery — the pure УЗИ/analyses/анкета packing (ф4 T9, §4.9).

Controlled label_ru / parameters so the owner-approved caption shapes are pinned
exactly. The composer never invents text — captions are code-composed from the
stored slot data.
"""

from __future__ import annotations

from typing import Literal

from apps.doctor.services.delivery import (
    DeliveryMessage,
    compose_delivery,
    panel_filename,
)
from libs.lab_link import (
    CollectedFile,
    CollectedParameter,
    CollectedSet,
    CollectedSlot,
)


def _file(
    fid: str, kind: Literal["photo", "document", "video"] = "document"
) -> CollectedFile:
    return CollectedFile(file_id=fid, file_kind=kind, size_bytes=None, gs_uri=None)


def _us(
    slot_id: str,
    label: str,
    *,
    files: list[CollectedFile],
    has_finding: bool = False,
    conclusion: str | None = None,
    recommendation: str | None = None,
    parameters: tuple[CollectedParameter, ...] = (),
) -> CollectedSlot:
    return CollectedSlot(
        slot_id=slot_id,
        label_ru=label,
        kind="ultrasound",
        is_document=False,
        form_date=None,
        conclusion=conclusion,
        recommendation=recommendation,
        has_finding=has_finding,
        parameters=parameters,
        files=tuple(files),
    )


def _analysis(
    slot_id: str,
    label: str,
    *,
    files: list[CollectedFile],
    parameters: tuple[CollectedParameter, ...] = (),
) -> CollectedSlot:
    return CollectedSlot(
        slot_id=slot_id,
        label_ru=label,
        kind="analysis",
        is_document=False,
        form_date=None,
        conclusion=None,
        recommendation=None,
        has_finding=False,
        parameters=parameters,
        files=tuple(files),
    )


def _anketa(files: list[CollectedFile]) -> CollectedSlot:
    return CollectedSlot(
        slot_id="anketa",
        label_ru="Анкета",
        kind="analysis",
        is_document=True,
        form_date=None,
        conclusion=None,
        recommendation=None,
        has_finding=False,
        parameters=(),
        files=tuple(files),
    )


def _set(*slots: CollectedSlot) -> CollectedSet:
    return CollectedSet(
        send_id=1,
        program="surrogate",
        passport_file_id="p",
        passport_name=None,
        slots=slots,
    )


def _norm(name: str) -> CollectedParameter:
    return CollectedParameter(
        name=name, value="ok", unit="", reference="", flag="normal"
    )


def _caps(msgs: tuple[DeliveryMessage, ...]) -> list[str]:
    return [m.caption for m in msgs]


def test_panel_filename_uses_the_checklist_label() -> None:
    # F2-55-доп-2: «файлы — названиями позиций» — ONE naming source, and it is
    # the SAME label_ru the checklist shows.
    assert (
        panel_filename("Общий анализ крови + СОЭ", "document")
        == "Общий анализ крови + СОЭ.pdf"
    )
    assert panel_filename("УЗИ малого таза", "photo") == "УЗИ малого таза.jpg"
    assert panel_filename("УЗИ видео", "video") == "УЗИ видео.mp4"


def test_panel_filename_sanitizes_unsafe_characters() -> None:
    assert panel_filename("УЗИ: малого/таза?", "photo") == "УЗИ малого таза.jpg"


def test_panel_filename_suffixes_the_second_file_of_one_slot() -> None:
    assert panel_filename("Гормоны", "document", index=1) == "Гормоны.pdf"
    assert panel_filename("Гормоны", "document", index=2) == "Гормоны (2).pdf"


def test_panel_filename_pages_a_document_slot() -> None:
    # clarify #8: the questionnaire's own form, verbatim from the ledger.
    assert (
        panel_filename("Анкета", "photo", index=1, paged=True) == "Анкета — лист 1.jpg"
    )
    assert (
        panel_filename("Анкета", "photo", index=3, paged=True) == "Анкета — лист 3.jpg"
    )


def test_delivery_items_carry_their_slot_label_and_filename() -> None:
    cs = _set(
        _analysis("cbc_esr", "Общий анализ крови + СОЭ", files=[_file("f1")]),
    )
    item = compose_delivery(cs)[0].items[0]
    assert item.label_ru == "Общий анализ крови + СОЭ"
    assert item.display_filename == "Общий анализ крови + СОЭ.pdf"


def test_anketa_pages_are_named_by_page() -> None:
    msgs = compose_delivery(_set(_anketa([_file("a1", "photo"), _file("a2", "photo")])))
    names = [i.display_filename for m in msgs for i in m.items]
    assert names == ["Анкета — лист 1.jpg", "Анкета — лист 2.jpg"]


def test_main_uzi_pack_clean_with_key_numbers() -> None:
    endo = CollectedParameter(
        name="Эндометрий", value="11", unit="мм", reference="", flag="normal"
    )
    foll = CollectedParameter(
        name="Фолликулы справа", value="8–10", unit="", reference="", flag="normal"
    )
    slot = _us(
        "us_pelvis",
        "УЗИ малого таза",
        files=[_file("v1", "video"), _file("b1")],
        parameters=(endo, foll),
    )
    msgs = compose_delivery(_set(slot))
    assert len(msgs) == 1
    m = msgs[0]
    assert m.carries_video is True
    assert [i.file_id for i in m.items] == ["v1", "b1"]  # video first
    assert m.caption == (
        "<b>УЗИ:</b> УЗИ малого таза — без отклонений.\n"
        "Эндометрий 11 мм. Фолликулы: 8–10."
    )


def test_finding_uzi_blank_is_its_own_message() -> None:
    clean = _us(
        "us_abdomen",
        "УЗИ брюшной полости",
        files=[_file("v1", "video"), _file("bclean")],
    )
    finding = _us(
        "us_pelvis",
        "УЗИ малого таза",
        files=[_file("bfind")],
        has_finding=True,
        conclusion="Аденомиоз матки.",
        recommendation="УЗИ в динамике.",
    )
    msgs = compose_delivery(_set(clean, finding))
    # main pack (video + clean бланк), then the finding message
    assert len(msgs) == 2
    assert msgs[1].caption == (
        "<b>УЗИ малого таза:</b>\n⚠️ Аденомиоз матки.\nРекомендовано: УЗИ в динамике."
    )
    assert [i.file_id for i in msgs[1].items] == ["bfind"]
    assert msgs[1].carries_video is False


def test_all_normal_summary_lists_categories() -> None:
    """F2-55-доп-2, the «ВСЁ В НОРМЕ» variant: one summary, headings in the
    owner's reading order, space separators and no dots in the head line."""
    a1 = _analysis("cbc_esr", "ОАК+СОЭ", files=[_file("a1")], parameters=(_norm("Hb"),))
    a2 = _analysis(
        "urinalysis",
        "Общий анализ мочи",
        files=[_file("a2")],
        parameters=(_norm("Белок"),),
    )
    a3 = _analysis("tsh", "ТТГ", files=[_file("a3")], parameters=(_norm("ТТГ"),))
    msgs = compose_delivery(_set(a1, a2, a3))
    assert len(msgs) == 1
    assert [i.file_id for i in msgs[0].items] == ["a1", "a2", "a3"]
    assert msgs[0].caption == (
        "🩸 <b>Анализы</b> — 3 позиции ✅ все в норме\n"
        "<b>Кровь и моча:</b> ОАК+СОЭ, Общий анализ мочи\n"
        "<b>Гормоны:</b> ТТГ"
    )


def test_deviations_come_first_and_are_not_repeated() -> None:
    """«отклонившийся анализ в группе нормы НЕ повторяется (один анализ — одно
    место в сводке)» — and the ⚠️ lines lead, with value, unit and reference."""
    clean = _analysis(
        "cbc_esr", "ОАК+СОЭ", files=[_file("a1")], parameters=(_norm("Hb"),)
    )
    high = _analysis(
        "fasting_glucose",
        "Глюкоза натощак",
        files=[_file("a2")],
        parameters=(
            CollectedParameter(
                name="Глюкоза",
                value="14.9",
                unit="ммоль/л",
                reference="3.9–5.6",
                flag="above",
            ),
        ),
    )
    msgs = compose_delivery(_set(clean, high))
    lines = msgs[0].caption.split("\n")
    assert lines[0] == "🩸 <b>Анализы</b> — 2 позиции ⚠️ 1 отклонение"
    assert lines[1] == "⚠️ <b>Глюкоза: 14.9 ммоль/л</b> — норма 3.9–5.6"
    assert lines[2] == "<b>Кровь и моча:</b> ОАК+СОЭ"
    assert "Глюкоза натощак" not in "\n".join(lines[2:])


def test_a_deviation_without_a_reference_prints_no_norm_tail() -> None:
    slot = _analysis(
        "pcr_trichomonas",
        "ПЦР: трихомонада",
        files=[_file("p1")],
        parameters=(
            CollectedParameter(
                name="Трихомониаз",
                value="положительно",
                unit="",
                reference="",
                flag="above",
            ),
        ),
    )
    msgs = compose_delivery(_set(slot))
    assert msgs[0].caption.split("\n")[1] == "⚠️ <b>Трихомониаз: положительно</b>"


def test_an_uncategorized_slot_lands_under_other() -> None:
    slot = _analysis(
        "brand_new_2027", "Новый анализ", files=[_file("n1")], parameters=(_norm("X"),)
    )
    msgs = compose_delivery(_set(slot))
    assert msgs[0].caption.endswith("<b>Прочее:</b> Новый анализ")


def test_a_free_text_parameter_is_escaped_into_the_caption() -> None:
    slot = _analysis(
        "tsh",
        "ТТГ",
        files=[_file("a1")],
        parameters=(
            CollectedParameter(
                name="ТТГ <b>", value="8.2", unit="", reference="", flag="above"
            ),
        ),
    )
    caption = compose_delivery(_set(slot))[0].caption
    assert "ТТГ &lt;b&gt;" in caption


def test_anketa_pack_always_last() -> None:
    a = _analysis("cbc", "Кровь", files=[_file("a1")], parameters=(_norm("Hb"),))
    anketa = _anketa([_file("pg1"), _file("pg2")])
    msgs = compose_delivery(_set(a, anketa))
    assert msgs[-1].caption == "<b>Анкета</b>"
    assert [i.file_id for i in msgs[-1].items] == ["pg1", "pg2"]


def test_video_without_blank_warns() -> None:
    slot = _us("us_pelvis", "УЗИ малого таза", files=[_file("v1", "video")])
    msgs = compose_delivery(_set(slot))
    assert len(msgs) == 1
    assert "⚠️ Заключение узиста не приложено" in msgs[0].caption


def test_ultrasound_without_a_video_pages_loud() -> None:
    """F2-56 delivery half — a BELT, not a gate (clarify #10): fix-3's intake
    gate makes «собрано» impossible without the video, so this state is
    unreachable by construction. If it ever happens, the belt is what catches
    the gate's regression instead of shipping an incomplete pack to the doctor.
    Delivery still proceeds — an unreachable state must not crash a dispatch."""
    import structlog

    slot = _us("us_pelvis", "УЗИ малого таза", files=[_file("b1")])
    with structlog.testing.capture_logs() as logs:
        msgs = compose_delivery(_set(slot))
    pages = [e for e in logs if e["event"] == "doctor_delivery_missing_video"]
    assert pages and pages[0]["log_level"] == "error"
    assert pages[0]["slot_ids"] == ["us_pelvis"]
    assert msgs  # …and the pack still ships


def test_an_ultrasound_pack_with_its_video_stays_quiet() -> None:
    import structlog

    slot = _us("us_pelvis", "УЗИ малого таза", files=[_file("v1", "video")])
    with structlog.testing.capture_logs() as logs:
        compose_delivery(_set(slot))
    assert not [e for e in logs if e["event"] == "doctor_delivery_missing_video"]


def test_missing_endometrium_warns() -> None:
    slot = _us(
        "us_pelvis", "УЗИ малого таза", files=[_file("v1", "video"), _file("b1")]
    )  # no эндометрий param
    msgs = compose_delivery(_set(slot))
    assert "⚠️ Эндометрий в заключении не указан" in msgs[0].caption


def test_eleven_analyses_are_ONE_message_batched_by_the_post_seam() -> None:
    """fix-4 F2-55-доп-2 moved the batching: the composer emits ONE analyses
    message and `post_to_topic` splits it into albums of ten, hanging the
    summary under the LAST one («Пачка №3 (последняя) — альбом, СВОДКА снизу»).
    Until fix-4 the composer chunked and captioned the FIRST pack — the summary
    then sat mid-delivery. The album placement itself is pinned by
    `test_the_summary_rides_the_last_album_not_the_first`."""
    slots = [
        _analysis(
            f"a{i}", f"Анализ {i}", files=[_file(f"f{i}")], parameters=(_norm("x"),)
        )
        for i in range(11)
    ]
    msgs = compose_delivery(_set(*slots))
    assert len(msgs) == 1
    assert len(msgs[0].items) == 11
    assert msgs[0].caption.startswith("🩸 <b>Анализы</b> — 11 позиций")


def test_empty_set_produces_nothing() -> None:
    assert compose_delivery(_set()) == ()


def test_supplement_appends_a_text_only_message() -> None:
    # ф6 T8: the C13 hole closes — the doctor-1 supplement rides last (text-only).
    a = _analysis("cbc", "Кровь", files=[_file("a1")], parameters=(_norm("Hb"),))
    with_supp = compose_delivery(_set(a), supplement="doctor 1 verdict")
    without = compose_delivery(_set(a))
    assert len(with_supp) == len(without) + 1
    assert with_supp[-1].caption == "doctor 1 verdict"
    assert with_supp[-1].items == ()


def test_anketa_rides_a_primary_round_as_numbered_files() -> None:
    """F2-64: the questionnaire is EVIDENCE — it must reach the doctor on a
    primary round, as files that `record_round` numbers like any other, so a
    verdict can cite it. The live failure was the round-kind mislabel guarded in
    `test_round_kind_is_primary_for_a_normal_first_send`."""
    msgs = compose_delivery(
        _set(_anketa([_file("a1"), _file("a2")])), round_kind="primary"
    )
    assert [len(m.items) for m in msgs] == [2]


def test_secondary_round_skips_anketa() -> None:
    a = _analysis("cbc", "Кровь", files=[_file("a1")], parameters=(_norm("Hb"),))
    anketa = _anketa([_file("an1")])
    primary = compose_delivery(_set(a, anketa))
    secondary = compose_delivery(_set(a, anketa), round_kind="secondary")
    assert any("Анкета" in m.caption for m in primary)
    assert not any("Анкета" in m.caption for m in secondary)
