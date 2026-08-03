from libs.core.i18n import _lang_var
from libs.templates.topic_group import TopicGroupTemplates


def test_ru_branch() -> None:
    _lang_var.set("ru")
    assert TopicGroupTemplates.no_access() == "🔴 У вас нет доступа"
    assert TopicGroupTemplates.use_buttons() == "Пользуйтесь кнопками 👇"
    assert TopicGroupTemplates.no_writing_here() == "🔴 Здесь писать запрещено"


def test_uz_branch() -> None:
    _lang_var.set("uz")
    assert TopicGroupTemplates.no_access() == "🔴 Sizda ruxsat yo'q"
    assert TopicGroupTemplates.use_buttons() == "Tugmalardan foydalaning 👇"
    assert TopicGroupTemplates.no_writing_here() == "🔴 Bu yerda yozish taqiqlanadi"
    _lang_var.set("ru")  # restore default for other tests


def test_the_retired_hint_is_gone() -> None:
    """lab-one §4.7: `write_in_girl_topic` told people where to go instead; the
    owner's rule-stating line replaced it."""
    assert not hasattr(TopicGroupTemplates, "write_in_girl_topic")


def test_file_unavailable_shows_both_languages_regardless_of_lang() -> None:
    # System rebuild has no per-user lang context → both languages, always.
    _lang_var.set("ru")
    assert (
        TopicGroupTemplates.file_unavailable() == "⚠️ файл недоступен / fayl mavjud emas"
    )
    _lang_var.set("uz")
    assert (
        TopicGroupTemplates.file_unavailable() == "⚠️ файл недоступен / fayl mavjud emas"
    )
    _lang_var.set("ru")


def test_topic_opened_and_flood_wait_uz_branch() -> None:
    _lang_var.set("uz")
    assert TopicGroupTemplates.topic_opened() == "Mavzu ochildi"
    assert "17" in TopicGroupTemplates.flood_wait(17)
    _lang_var.set("ru")
    assert TopicGroupTemplates.topic_opened() == "Топик открыт"
    assert "17" in TopicGroupTemplates.flood_wait(17)
