"""Shared helpers for batch_list and contact_card windows."""

import structlog
from redis.exceptions import RedisError

from call_bot.features.trainee.types import BatchEntry
from call_bot.services.protocols import WebhookResultConsumer

logger = structlog.get_logger(__name__)


def find_batch_entry(batch: list[BatchEntry], contact_id: int) -> BatchEntry | None:
    """Find batch entry by contact_id. Returns None if not found."""
    return next((e for e in batch if e["contact_id"] == contact_id), None)


async def merge_webhook_results(
    batch: list[BatchEntry],
    result_store: WebhookResultConsumer,
    telegram_id: int,
) -> None:
    """Consume pending webhook results from Redis and merge into batch entries."""
    try:
        results = await result_store.consume_results(telegram_id)
    except (ConnectionError, TimeoutError, RedisError):
        logger.warning("consume_results_failed", telegram_id=telegram_id)
        return
    for entry in batch:
        cid = entry["contact_id"]
        if (r := results.get(cid)) is not None:
            entry["unitalk_state"] = r.unitalk_state
            entry["seconds_talk"] = r.seconds_talk
