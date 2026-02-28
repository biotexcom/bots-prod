"""Topic feature — owner menu in forum topic."""

from aiogram import Router

from call_bot.features.topic.handlers import register_handlers
from call_bot.features.topic.middleware.topic_access import TopicAccessMiddleware


def setup() -> Router:
    """Create router with topic handlers and access middleware."""
    router = Router(name="topic")
    router.message.outer_middleware(TopicAccessMiddleware())
    router.callback_query.outer_middleware(TopicAccessMiddleware())
    register_handlers(router)
    return router
