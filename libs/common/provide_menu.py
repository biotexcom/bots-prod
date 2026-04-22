"""Topic menu lifecycle — send at startup, delete at shutdown.

Stores menu message_id in Redis so that after crash/SIGKILL the old menu
can be deleted on next startup (prevents duplicate menus in topic).
"""

import structlog
from aiogram import Bot, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardMarkup
from redis.asyncio import Redis

logger = structlog.get_logger(__name__)

_REDIS_KEY_PREFIX = "menu"


def _redis_key(log_prefix: str) -> str:
    return f"{_REDIS_KEY_PREFIX}:{log_prefix}"


async def provide_menu(
    bot: Bot,
    *,
    group_id: int | None,
    thread_id: int | None,
    header: str,
    keyboard: InlineKeyboardMarkup,
    log_prefix: str,
) -> int | None:
    """Send menu to forum topic. Returns sent message_id or None if not configured."""
    if group_id is None or thread_id is None:
        logger.info(
            "topic_menu_skipped",
            domain=log_prefix,
            reason="topic not configured",
        )
        return None
    sent = await bot.send_message(
        chat_id=group_id,
        text=header,
        reply_markup=keyboard,
        message_thread_id=thread_id,
    )
    logger.info(
        "topic_menu_sent",
        domain=log_prefix,
        group_id=group_id,
        thread_id=thread_id,
        message_id=sent.message_id,
    )
    return sent.message_id


async def _delete_old_menu(
    bot: Bot,
    *,
    group_id: int,
    msg_id: int,
    log_prefix: str,
) -> None:
    """Delete a menu message. Safe — never raises."""
    try:
        await bot.delete_message(group_id, msg_id)
        logger.info("topic_menu_deleted", domain=log_prefix, msg_id=msg_id)
    except TelegramAPIError:
        logger.debug("topic_menu_delete_failed", domain=log_prefix, msg_id=msg_id)
    except Exception:
        logger.exception("topic_menu_shutdown_error", domain=log_prefix)


def register_menu_hooks(
    router: Router,
    *,
    group_id: int | None,
    thread_id: int | None,
    header: str,
    keyboard: InlineKeyboardMarkup,
    log_prefix: str,
) -> None:
    """Register startup/shutdown hooks for topic menu on a router."""

    @router.startup()
    async def on_startup(bot: Bot, **kwargs: object) -> None:
        if group_id is None or thread_id is None:
            return
        try:
            container = kwargs["dispatcher"]["dishka_container"]  # type: ignore[index]
            redis: Redis = await container.get(Redis)
            key = _redis_key(log_prefix)

            # Delete old menu left after crash/SIGKILL
            old_raw: str | None = await redis.get(key)
            if old_raw is not None:
                await _delete_old_menu(
                    bot,
                    group_id=group_id,
                    msg_id=int(old_raw),
                    log_prefix=log_prefix,
                )
                logger.info(
                    "topic_old_menu_cleaned", domain=log_prefix, old_msg_id=old_raw
                )

            # Send new menu
            menu_msg_id = await provide_menu(
                bot,
                group_id=group_id,
                thread_id=thread_id,
                header=header,
                keyboard=keyboard,
                log_prefix=log_prefix,
            )
            if menu_msg_id is not None:
                await redis.set(key, str(menu_msg_id))
            logger.info(
                "topic_startup_complete",
                domain=log_prefix,
                menu_msg_id=menu_msg_id,
            )
        except Exception:
            logger.exception("topic_startup_failed", domain=log_prefix)

    @router.shutdown()
    async def on_shutdown(bot: Bot, **kwargs: object) -> None:
        if group_id is None:
            return
        container = kwargs["dispatcher"]["dishka_container"]  # type: ignore[index]
        redis: Redis = await container.get(Redis)
        key = _redis_key(log_prefix)

        raw: str | None = await redis.get(key)
        if raw is not None:
            await _delete_old_menu(
                bot,
                group_id=group_id,
                msg_id=int(raw),
                log_prefix=log_prefix,
            )
            await redis.delete(key)
