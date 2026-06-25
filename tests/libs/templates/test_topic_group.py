from libs.i18n import _lang_var
from libs.templates.topic_group import TopicGroupTemplates


def test_ru_branch():
    _lang_var.set("ru")
    assert TopicGroupTemplates.no_access() == "🔴 У вас нет доступа"
    assert TopicGroupTemplates.use_buttons() == "Пользуйтесь кнопками 👇"


def test_uz_branch():
    _lang_var.set("uz")
    assert TopicGroupTemplates.no_access() == "🔴 Sizda ruxsat yo'q"
    assert TopicGroupTemplates.use_buttons() == "Tugmalardan foydalaning 👇"
    _lang_var.set("ru")  # restore default for other tests
