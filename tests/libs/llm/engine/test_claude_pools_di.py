import pytest
from dishka import make_async_container

from libs.llm.engine.claude_pool import ClaudePool, LabOperatorPool, LabPool
from libs.providers.claude_pools import ClaudePoolProvider


@pytest.mark.asyncio
async def test_reader_and_operator_pools_are_distinct_semaphores():
    container = make_async_container(ClaudePoolProvider())
    reader = await container.get(LabPool)
    operator = await container.get(LabOperatorPool)
    default = await container.get(ClaudePool)
    assert reader.slot() is not operator.slot()  # no nesting deadlock
    assert reader.slot() is not default.slot()
    await container.close()
