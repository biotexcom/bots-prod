"""Handler: /start — launches the trainee dialog with call protection."""

import time

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from aiogram_dialog import DialogManager, StartMode

from call_bot.features.trainee.states import ManagerSG
from call_bot.features.trainee.templates import ManagerTemplates

_START_BLOCK_TIMEOUT = 120


def create_start_router() -> Router:
    """Create a fresh start router. Must be a factory for re-entrant setup()."""
    router = Router(name="manager_start_handler")

    @router.message(CommandStart())
    async def cmd_start(
        message: Message,
        dialog_manager: DialogManager,
        state: FSMContext,
    ) -> None:
        """Launch the trainee dialog on /start.

        Protections:
        - Active call < 120s: block /start, reply with wait message
        - Active call >= 120s: clear stale call, proceed
        - Batch persistence: save batch to FSM before RESET_STACK;
          batch_list_getter restores it on next render
        """
        fsm_data = await state.get_data()

        # Guard: active call protection
        call_initiated_at: float | None = fsm_data.get("call_initiated_at")
        if call_initiated_at is not None:
            elapsed = time.monotonic() - call_initiated_at
            if elapsed < _START_BLOCK_TIMEOUT:
                await message.answer(ManagerTemplates.start_blocked())
                return
            # Timeout expired -- clear stale call
            await state.update_data(call_initiated_at=None)

        # Save batch from dialog_data to FSM before RESET_STACK destroys it
        if dialog_manager.has_context():
            batch = dialog_manager.dialog_data.get("batch")
            if batch is not None:
                await state.update_data(
                    saved_batch=batch,
                    saved_last_contact_id=dialog_manager.dialog_data.get(
                        "last_contact_id"
                    ),
                    saved_sip_line=dialog_manager.dialog_data.get("sip_line"),
                )

        await dialog_manager.start(ManagerSG.onboarding, mode=StartMode.RESET_STACK)

    return router
