"""compose_delivery — the pure УЗИ/analyses/анкета packing (ф4 T9, §4.9).

Controlled label_ru / parameters so the owner-approved caption shapes are pinned
exactly. The composer never invents text — captions are code-composed from the
stored slot data.
"""

from __future__ import annotations

from typing import Literal

from apps.doctor.services.delivery import (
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


# ---- the silent pack (owner 2026-08-17) ------------------------------------
# ONE continuous file list (analyses → УЗИ conclusions → video), every unique
# file exactly once, and the ONLY text anywhere is the per-file «⚠️ + fact»
# caption on files that carry findings. No pack headers, no summaries; the
# анкета rides as its own bare album.


def _dev(name: str, value: str, ref: str = "") -> CollectedParameter:
    return CollectedParameter(
        name=name, value=value, unit="", reference=ref, flag="above"
    )


def test_an_all_normal_pack_is_files_only_no_text_anywhere() -> None:
    msgs = compose_delivery(
        _set(
            _analysis(
                "hiv", "ВИЧ (HIV)", files=[_file("a1")], parameters=(_norm("x"),)
            ),
            _us("us_abdomen", "УЗИ брюшной полости", files=[_file("b1")]),
            _us("us_breast", "УЗИ молочных желёз", files=[_file("v1", "video")]),
            _anketa([_file("p1", "photo")]),
        )
    )
    assert [m.caption for m in msgs] == ["", ""]  # main pack + анкета — silent
    assert all(i.caption == "" for m in msgs for i in m.items)


def test_the_pack_is_one_list_analyses_then_conclusions_then_video() -> None:
    msgs = compose_delivery(
        _set(
            _us("us_abdomen", "УЗИ брюшной полости", files=[_file("b1")]),
            _us("us_breast", "УЗИ молочных желёз", files=[_file("v1", "video")]),
            _analysis("hiv", "ВИЧ (HIV)", files=[_file("a1")]),
        )
    )
    assert len(msgs) == 1
    assert [i.file_id for i in msgs[0].items] == ["a1", "b1", "v1"]
    assert msgs[0].carries_video is True


def test_a_file_filling_many_cells_rides_exactly_once() -> None:
    # The live 2026-08-10 duplication: one биохимия PDF filled 6 cells and rode
    # 6 times; one video filled 5 video cells and rode 5 times.
    shared = _file("biox")
    vid = _file("v1", "video")
    msgs = compose_delivery(
        _set(
            _analysis("alt", "АЛТ", files=[shared]),
            _analysis("ast", "АСТ", files=[shared]),
            _analysis("hba1c", "HbA1c", files=[shared]),
            _us("us_video_pelvis", "Видео УЗИ малого таза", files=[vid]),
            _us("us_video_abdomen", "Видео УЗИ брюшной полости", files=[vid]),
        )
    )
    fids = [i.file_id for i in msgs[0].items]
    assert fids == ["biox", "v1"]


def test_a_deviation_rides_its_own_files_caption_only() -> None:
    msgs = compose_delivery(
        _set(
            _analysis(
                "alt",
                "АЛТ",
                files=[_file("biox")],
                parameters=(_dev("АЛТ", "66", "до 40"),),
            ),
            _analysis("hiv", "ВИЧ (HIV)", files=[_file("hiv1")]),
        )
    )
    m = msgs[0]
    assert m.caption == ""  # never a pack-level text
    by_fid = {i.file_id: i.caption for i in m.items}
    assert "⚠️" in by_fid["biox"] and "АЛТ" in by_fid["biox"]
    assert "норма" in by_fid["biox"] and "до 40" in by_fid["biox"]
    assert by_fid["hiv1"] == ""  # clean file — silent


def test_a_shared_file_merges_deviations_of_all_its_cells() -> None:
    shared = _file("biox")
    msgs = compose_delivery(
        _set(
            _analysis(
                "alt", "АЛТ", files=[shared], parameters=(_dev("АЛТ", "66", "до 40"),)
            ),
            _analysis(
                "hba1c",
                "HbA1c",
                files=[shared],
                parameters=(_dev("HbA1c", "8.1", "до 6.0"),),
            ),
        )
    )
    (item,) = msgs[0].items
    assert item.caption.count("⚠️") == 2
    assert "АЛТ" in item.caption and "HbA1c" in item.caption


def test_a_deviation_without_a_reference_prints_no_norm_tail() -> None:
    msgs = compose_delivery(
        _set(
            _analysis(
                "alt", "АЛТ", files=[_file("f1")], parameters=(_dev("АЛТ", "66"),)
            )
        )
    )
    (item,) = msgs[0].items
    assert "⚠️" in item.caption
    assert "норма" not in item.caption


def test_a_free_text_parameter_is_escaped_into_the_caption() -> None:
    msgs = compose_delivery(
        _set(
            _analysis(
                "alt",
                "АЛТ",
                files=[_file("f1")],
                parameters=(_dev("<b>АЛТ</b>", "6 < 7"),),
            )
        )
    )
    (item,) = msgs[0].items
    assert "&lt;b&gt;" in item.caption and "6 &lt; 7" in item.caption


def test_an_uzi_finding_rides_its_conclusion_verbatim_no_zone_name() -> None:
    msgs = compose_delivery(
        _set(
            _us(
                "us_pelvis",
                "УЗИ малого таза",
                files=[_file("pelvis1")],
                has_finding=True,
                conclusion="Миома 2 см",
                recommendation="Контроль через 3 мес",
                parameters=(
                    CollectedParameter(
                        name="Эндометрий",
                        value="8",
                        unit="мм",
                        reference="",
                        flag="normal",
                    ),
                    CollectedParameter(
                        name="Фолликулы",
                        value="6",
                        unit="",
                        reference="",
                        flag="normal",
                    ),
                ),
            ),
            _us("us_abdomen", "УЗИ брюшной полости", files=[_file("abd1")]),
            _us("us_video_pelvis", "Видео", files=[_file("v1", "video")]),
        )
    )
    by_fid = {i.file_id: i.caption for i in msgs[0].items}
    assert by_fid["pelvis1"].startswith("⚠️ Миома 2 см")
    assert "Малый таз" not in by_fid["pelvis1"]  # the file IS the context
    assert "Контроль через 3 мес" in by_fid["pelvis1"]
    assert by_fid["abd1"] == ""  # clean zone — silent
    assert by_fid["v1"] == ""  # a video NEVER carries text


def test_one_video_is_named_plain_uzi_video() -> None:
    # Owner 2026-08-17: a single video covers the whole УЗИ — a zone name on it
    # would lie about its scope, so it ships as just «Видео УЗИ.mp4».
    msgs = compose_delivery(
        _set(
            _us("us_pelvis", "УЗИ малого таза", files=[_file("b1")]),
            _us(
                "us_video_pelvis",
                "Видео УЗИ малого таза",
                files=[_file("v1", "video")],
            ),
        )
    )
    video = next(i for i in msgs[0].items if i.kind == "video")
    assert video.display_filename == "Видео УЗИ.mp4"
    assert video.label_ru == "Видео УЗИ"


def test_several_videos_keep_their_zone_names() -> None:
    msgs = compose_delivery(
        _set(
            _us("us_pelvis", "УЗИ малого таза", files=[_file("b1")]),
            _us(
                "us_video_pelvis",
                "Видео УЗИ малого таза",
                files=[_file("v1", "video")],
            ),
            _us(
                "us_video_thyroid",
                "Видео УЗИ щитовидной железы",
                files=[_file("v2", "video")],
            ),
        )
    )
    names = [i.display_filename for i in msgs[0].items if i.kind == "video"]
    assert names == [
        "Видео УЗИ малого таза.mp4",
        "Видео УЗИ щитовидной железы.mp4",
    ]


def test_the_pack_never_comments_on_what_a_protocol_omits() -> None:
    # Owner 2026-08-17: the F2-58 «Эндометрий в заключении не указан /
    # Фолликулы не указаны» belts are DELETED — a clean pelvic blank stays
    # BARE whatever its numbers table names or omits, and a conclusion with a
    # finding rides verbatim with no «не указан» lines appended.
    uterus = CollectedParameter(
        name="Матка", value="50", unit="мм", reference="", flag="normal"
    )
    clean = compose_delivery(
        _set(
            _us(
                "us_pelvis",
                "УЗИ малого таза",
                files=[_file("pelvis1")],
                parameters=(uterus,),  # names neither endometrium nor follicles
            ),
            _us("us_video_pelvis", "Видео", files=[_file("v1", "video")]),
        )
    )
    assert all(i.caption == "" for i in clean[0].items)

    text_only = compose_delivery(
        _set(
            _us(
                "us_pelvis",
                "УЗИ малого таза",
                files=[_file("pelvis1")],
                has_finding=True,
                conclusion="Гиперплазия эндометрия",
            ),
            _us("us_video_pelvis", "Видео", files=[_file("v1", "video")]),
        )
    )
    by_fid = {i.file_id: i.caption for i in text_only[0].items}
    assert by_fid["pelvis1"] == "⚠️ Гиперплазия эндометрия"
    assert "не указан" not in by_fid["pelvis1"]


def test_ultrasound_without_a_video_pages_loud() -> None:
    import structlog.testing

    with structlog.testing.capture_logs() as logs:
        compose_delivery(_set(_us("us_pelvis", "УЗИ малого таза", files=[_file("b1")])))
    assert any(
        e["event"] == "doctor_delivery_missing_video" and e["log_level"] == "error"
        for e in logs
    )


def test_anketa_rides_as_its_own_bare_album_last() -> None:
    msgs = compose_delivery(
        _set(
            _anketa([_file("p1", "photo"), _file("p2", "photo")]),
            _analysis("hiv", "ВИЧ (HIV)", files=[_file("a1")]),
        )
    )
    assert len(msgs) == 2
    assert msgs[1].caption == ""  # no header, no sheet count
    assert [i.file_id for i in msgs[1].items] == ["p1", "p2"]
    names = [i.display_filename for i in msgs[1].items]
    assert names == ["Анкета — лист 1.jpg", "Анкета — лист 2.jpg"]


def test_secondary_round_skips_anketa() -> None:
    msgs = compose_delivery(
        _set(
            _anketa([_file("p1", "photo")]),
            _analysis("hiv", "ВИЧ (HIV)", files=[_file("a1")]),
        ),
        round_kind="secondary",
    )
    assert len(msgs) == 1
    assert all(i.kind != "photo" for i in msgs[0].items)


def test_supplement_appends_a_text_only_message() -> None:
    msgs = compose_delivery(
        _set(_analysis("hiv", "ВИЧ (HIV)", files=[_file("a1")])),
        supplement="Заключение 1-го врача: годна.",
    )
    assert msgs[-1].items == ()
    assert msgs[-1].caption == "Заключение 1-го врача: годна."


def test_empty_set_produces_nothing() -> None:
    assert compose_delivery(_set()) == ()


def test_two_files_in_one_slot_wear_the_suffixed_names_end_to_end() -> None:
    msgs = compose_delivery(
        _set(_analysis("hormones", "Гормоны", files=[_file("h1"), _file("h2")]))
    )
    names = [i.display_filename for i in msgs[0].items]
    assert names == ["Гормоны.pdf", "Гормоны (2).pdf"]
