from __future__ import annotations

from aiogram.types import BufferedInputFile

from tests.mock_server import MockBot


async def test_send_document_roundtrip() -> None:
    async with MockBot() as mock:
        await mock.bot.send_document(
            chat_id=1,
            document=BufferedInputFile(
                b"xlsx-bytes", filename="Потенциальные_2026-06.xlsx"
            ),
            caption="📊 Отчёт за этот месяц готов",
        )
        sent = mock.get_sent_documents(chat_id=1)
        assert sent[-1].filename == "Потенциальные_2026-06.xlsx"
        assert sent[-1].caption is not None
        assert "Отчёт" in sent[-1].caption
