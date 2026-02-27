"""Admin /upload feature — CSV import flow."""

import structlog
from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import ErrorEvent, Message
from dishka.integrations.aiogram import FromDishka, inject

from call_bot.errors import ImportValidationError
from call_bot.filters.roles import AdminFilter
from call_bot.services.import_service import ImportService
from call_bot.states.admin import AdminSG
from call_bot.templates.messages import AdminTemplates

logger = structlog.get_logger(__name__)


def setup() -> Router:
    """Create router with admin upload handlers."""
    router = Router(name="admin_upload")
    router.message.filter(AdminFilter())

    @router.message(Command("upload"))
    async def cmd_upload(message: Message, state: FSMContext) -> None:
        """Ask admin to send a CSV file."""
        await state.set_state(AdminSG.waiting_csv)
        await message.answer(AdminTemplates.request_csv_file())

    @router.message(AdminSG.waiting_csv, F.document)
    @inject
    async def handle_csv_upload(
        message: Message,
        state: FSMContext,
        import_service: FromDishka[ImportService],
    ) -> None:
        """Download CSV document and import contacts."""
        assert message.document is not None
        file_name = message.document.file_name or ""
        if not file_name.lower().endswith(".csv"):
            await message.answer(AdminTemplates.invalid_file())
            return

        assert message.bot is not None
        buf = await message.bot.download(message.document)
        assert buf is not None
        content = buf.read()

        result = await import_service.import_csv(content)
        await state.clear()

        logger.info(
            "csv_import_completed",
            total=result.total,
            imported=result.imported,
            skipped=result.skipped,
            error_count=len(result.errors),
        )

        await message.answer(
            AdminTemplates.import_result(
                total=result.total,
                imported=result.imported,
                skipped=result.skipped,
                errors=result.errors,
            ),
        )

    @router.message(AdminSG.waiting_csv)
    async def handle_non_document_in_upload(message: Message) -> None:
        """Remind admin to send a CSV file."""
        await message.answer(AdminTemplates.request_csv_file())

    @router.errors()
    async def admin_error_handler(event: ErrorEvent) -> bool:
        """Handle admin-specific errors with user-friendly messages."""
        if isinstance(event.exception, ImportValidationError):
            logger.warning(
                "import_validation_error",
                error=event.exception.message,
            )
            if event.update.message is not None:
                await event.update.message.answer(
                    AdminTemplates.import_error(event.exception.message),
                )
            return True
        return False

    return router
