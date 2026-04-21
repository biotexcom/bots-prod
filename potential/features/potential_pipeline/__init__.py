"""Potential pipeline feature — registers handlers for '⭐ Потенциальные' topic."""

from aiogram import Router

from potential.features.potential_pipeline.handlers import register_all


def setup() -> Router:
    """Create the potential-pipeline router.

    Phase S1b: only /start handler (empty-list placeholder). Access control
    is handled upstream by call_bot's trainee router middleware. Topic isolation
    (TopicFilter) will land in a later phase when container access to setup() is
    wired through the feature-discovery chain.
    """
    router = Router(name="potential_pipeline")
    register_all(router)
    return router
