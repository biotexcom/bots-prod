"""Manager /start feature — launches the manager dialog."""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from call_bot.states.manager import ManagerSG


def setup() -> Router:
    """Create router with /start handler."""
    router = Router(name="manager_start")

    @router.message(CommandStart())
    async def cmd_start(message: Message, dialog_manager: DialogManager) -> None:
        """Launch the manager dialog on /start."""
        await dialog_manager.start(ManagerSG.batch_list, mode=StartMode.RESET_STACK)

    return router
