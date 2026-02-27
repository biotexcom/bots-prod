"""Manager dialog feature — three-window flow for contact calling."""

from aiogram_dialog import Dialog, Window
from aiogram_dialog.widgets.text import Const, Format

from call_bot.features.manager_dialog.windows.batch_list import (
    batch_list_getter,
    batch_list_select,
)
from call_bot.features.manager_dialog.windows.call_result import (
    NOT_REACHED_BUTTON,
    REACHED_BUTTON,
    RESULT_HEADER,
)
from call_bot.features.manager_dialog.windows.contact_card import (
    BACK_BUTTON,
    CALL_BUTTON,
    RESULT_BUTTON,
    contact_card_getter,
)
from call_bot.states.manager import ManagerSG
from call_bot.templates.messages import ManagerTemplates


def setup() -> Dialog:
    """Create the manager dialog with 3 windows."""
    return Dialog(
        Window(
            Format(
                "\U0001f4cb Контакты для обзвона ({count}):",
                when="contacts",
            ),
            Const(
                ManagerTemplates.batch_empty(),
                when="is_empty",
            ),
            batch_list_select,
            getter=batch_list_getter,
            state=ManagerSG.batch_list,
        ),
        Window(
            Format("{card_text}"),
            CALL_BUTTON,
            RESULT_BUTTON,
            BACK_BUTTON,
            getter=contact_card_getter,
            state=ManagerSG.contact_card,
        ),
        Window(
            RESULT_HEADER,
            REACHED_BUTTON,
            NOT_REACHED_BUTTON,
            state=ManagerSG.call_result,
        ),
        name="manager_dialog",
    )
