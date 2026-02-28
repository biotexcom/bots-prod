"""Handler: /help — sends usage instructions."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from call_bot.features.manager.templates import ManagerTemplates


def create_help_router() -> Router:
    """Create a fresh help router."""
    router = Router(name="manager_help")

    @router.message(Command("help"))
    async def on_help(message: Message) -> None:
        """Send usage instructions."""
        await message.answer(ManagerTemplates.help_instruction())

    return router
