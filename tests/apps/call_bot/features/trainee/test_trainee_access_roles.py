"""The dialing (trainee) surface must admit ONLY the TRAINEE role.

Regression for the MED0 #1 leak: without `allowed_roles`, a `laboratory`
operator would be admitted to the trainee dialing surface.
"""

from apps.call_bot.features.trainee import setup
from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.models.enums import ManagerRole


def test_trainee_router_restricts_to_trainee_role() -> None:
    router = setup()
    access = next(
        m
        for m in router.message.outer_middleware
        if isinstance(m, ManagerAccessMiddleware)
    )
    assert access._allowed_roles == frozenset({ManagerRole.TRAINEE})
