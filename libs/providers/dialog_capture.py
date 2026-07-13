"""DI for the brain-dialog capture recorder (conveyor-2 ф2 §4.10)."""

from __future__ import annotations

from collections.abc import AsyncIterator

import asyncpg
from dishka import Provider, Scope, provide

from libs.llm.capture.recorder import DialogRecorder
from libs.llm.capture.repo import BrainDialogsRepo


class DialogCaptureProvider(Provider):
    scope = Scope.APP

    @provide
    async def recorder(self, pool: asyncpg.Pool) -> AsyncIterator[DialogRecorder]:
        recorder = DialogRecorder(BrainDialogsRepo(pool))
        yield recorder
        # Land the last enqueued turns of in-flight dialogs before the pool
        # closes (Dishka tears down in reverse dependency order).
        await recorder.drain()
