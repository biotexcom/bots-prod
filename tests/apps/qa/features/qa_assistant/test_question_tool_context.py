from __future__ import annotations

from apps.qa.features.qa_assistant import setup
from libs.models.enums import ManagerRole


def test_qa_allows_owner_trainee_and_manager() -> None:
    router = setup()
    mws = list(router.message.outer_middleware)
    found = [m for m in mws if hasattr(m, "_allowed_roles")]
    assert found, "ManagerAccessMiddleware not registered"
    roles = found[0]._allowed_roles
    assert ManagerRole.OWNER in roles
    assert ManagerRole.TRAINEE in roles
    assert ManagerRole.MANAGER in roles
