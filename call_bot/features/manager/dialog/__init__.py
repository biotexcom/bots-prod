"""Manager dialog — three-window flow for contact calling."""

from aiogram_dialog import Dialog, Window
from aiogram_dialog.widgets.text import Format

from call_bot.features.manager.dialog.windows.batch_list import (
    NEW_BATCH_BUTTON,
    batch_list_getter,
    batch_list_select,
)
from call_bot.features.manager.dialog.windows.call_result import (
    NOT_REACHED_BUTTON,
    REACHED_BUTTON,
    RESULT_HEADER,
)
from call_bot.features.manager.dialog.windows.contact_card import (
    BACK_BUTTON,
    CALL_BUTTON,
    RESULT_BUTTON,
    contact_card_getter,
)
from call_bot.features.manager.states import ManagerSG


def create_dialog() -> Dialog:
    """Create the manager dialog with 3 windows."""
    return Dialog(
        Window(
            Format("{batch_header}", when="contacts"),
            Format("{batch_empty}", when="is_empty"),
            batch_list_select,
            NEW_BATCH_BUTTON,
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
