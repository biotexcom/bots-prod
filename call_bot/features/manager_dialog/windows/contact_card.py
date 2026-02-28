"""Contact card window -- shows contact details with call link."""

from aiogram_dialog import DialogManager
from aiogram_dialog.widgets.kbd import SwitchTo, Url
from aiogram_dialog.widgets.text import Const, Format
from dishka.integrations.aiogram_dialog import FromDishka, inject

from call_bot.features.manager_dialog.templates import ManagerDialogTemplates
from call_bot.services.protocols import ContactReader
from call_bot.states.manager import ManagerSG


async def contact_card_getter_impl(
    *,
    contact_id: int,
    reader: ContactReader,
) -> dict[str, object]:
    """Load contact by id (pure logic)."""
    contact = await reader.get_by_id(contact_id)
    card_text = ManagerDialogTemplates.contact_card(
        phone=contact.phone,
        name=contact.name,
        city=contact.city,
        age=contact.age,
        height=contact.height,
        weight=contact.weight,
        children_count=contact.children_count,
        cesarean_count=contact.cesarean_count,
        blood_type=contact.blood_type,
    )
    return {
        "contact_id": contact.id,
        "phone": contact.phone,
        "name": contact.name or contact.phone,
        "city": contact.city,
        "age": contact.age,
        "card_text": card_text,
    }


@inject
async def contact_card_getter(
    dialog_manager: DialogManager,
    reader: FromDishka[ContactReader],
    **_kwargs: object,
) -> dict[str, object]:
    """DI-wired getter for aiogram-dialog Window."""
    contact_id: int = dialog_manager.dialog_data["contact_id"]
    return await contact_card_getter_impl(
        contact_id=contact_id,
        reader=reader,
    )


CALL_BUTTON = Url(
    text=Const(ManagerDialogTemplates.btn_call()),
    url=Format("tel:{phone}"),
)

RESULT_BUTTON = SwitchTo(
    text=Const(ManagerDialogTemplates.btn_result()),
    id="to_result",
    state=ManagerSG.call_result,
)

BACK_BUTTON = SwitchTo(
    text=Const(ManagerDialogTemplates.btn_back()),
    id="to_batch_list",
    state=ManagerSG.batch_list,
)
