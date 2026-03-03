"""Handler: /start — launches the trainee dialog."""

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from call_bot.features.trainee.states import ManagerSG


def create_start_router() -> Router:
    """Create a fresh start router. Must be a factory for re-entrant setup()."""
    router = Router(name="manager_start_handler")

    @router.message(CommandStart())
    async def cmd_start(message: Message, dialog_manager: DialogManager) -> None:
        """Launch the trainee dialog on /start."""
        await dialog_manager.start(ManagerSG.batch_list, mode=StartMode.RESET_STACK)

    return router
