from apps.lab.features.board.intake_render import file_reply
from apps.lab.features.board.templates import BoardTemplates
from apps.lab.models.enums import FileVerdict
from libs.core.i18n import _lang_var


def test_file_reply_two_lines_uz() -> None:
    _lang_var.set("uz")
    out = file_reply(FileVerdict.ACCEPTED, "AMH, gormonlar")
    assert "AMH, gormonlar" in out
    assert out.splitlines()[0] == BoardTemplates.status_line(FileVerdict.ACCEPTED)


def test_status_line_has_uz_for_every_verdict() -> None:
    _lang_var.set("uz")
    for v in FileVerdict:
        assert BoardTemplates.status_line(v)  # non-empty, no KeyError


def test_status_line_has_ru_for_every_verdict() -> None:
    _lang_var.set("ru")
    for v in FileVerdict:
        assert BoardTemplates.status_line(v)
