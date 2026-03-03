"""Manager dialog — two-window flow for contact calling."""

from aiogram_dialog import Dialog, Window
from aiogram_dialog.widgets.text import Format

from call_bot.features.trainee.dialog.windows.batch_list import (
    NEW_BATCH_BUTTON,
    batch_list_getter,
    batch_list_select,
)
from call_bot.features.trainee.dialog.windows.contact_card import (
    BACK_BUTTON,
    CALL_BUTTON,
    NOT_REACHED_BUTTON,
    REACHED_BUTTON,
    contact_card_getter,
)
from call_bot.features.trainee.states import ManagerSG


def create_dialog() -> Dialog:
    """Create the trainee dialog with 2 windows."""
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
            Format("\n{result_text}", when="has_result"),
            CALL_BUTTON,
            REACHED_BUTTON,
            NOT_REACHED_BUTTON,
            BACK_BUTTON,
            getter=contact_card_getter,
            state=ManagerSG.contact_card,
        ),
        name="manager_dialog",
    )
