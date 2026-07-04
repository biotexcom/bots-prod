"""The dialing (trainee) surface admits only TRAINEE and OWNER.

OWNER is admitted because this router owns the only /start handler, which
delegates a role='owner' user to the qa assistant (handlers/start.py). It never
sees the dialing UI — the handler short-circuits to `qa_handler.enter()`.

Regression for the MED0 #1 leak: without `allowed_roles`, every authorized
role would be admitted to the trainee dialing surface. MANAGER / ACCOUNTANT
must stay out (lab operators have no managers row at all since 1c §4.9).
"""

from apps.call_bot.features.trainee import setup
from libs.middleware.feature.manager_access import ManagerAccessMiddleware
from libs.models.enums import ManagerRole


def test_trainee_router_restricts_to_trainee_and_owner_roles() -> None:
    router = setup()
    access = next(
        m
        for m in router.message.outer_middleware
        if isinstance(m, ManagerAccessMiddleware)
    )
    assert access._allowed_roles == frozenset({ManagerRole.TRAINEE, ManagerRole.OWNER})
    # MED0 #1 leak guard: non-dialing roles are NOT admitted.
    assert ManagerRole.MANAGER not in access._allowed_roles
    assert ManagerRole.ACCOUNTANT not in access._allowed_roles
