from datetime import datetime

from libs.core.lab_registry import LabConfig, lab_surface_allowed
from libs.models.enums import ManagerRole
from libs.models.manager import Manager


def _mgr(role: ManagerRole, lab_id: int | None = None) -> Manager:
    return Manager.model_validate(
        {
            "id": 1,
            "telegram_id": 10,
            "pseudonym": "X",
            "role": role,
            "is_active": True,
            "lab_id": lab_id,
            "created_at": datetime(2026, 1, 1),
        }
    )


def test_lab_config_shape() -> None:
    cfg = LabConfig(
        lab_id=1, name="Lab One", group_id=-100123, board_topic_id=2, panel="default"
    )
    assert cfg.lab_id == 1 and cfg.group_id == -100123


def test_bound_lab_operator_allowed_for_its_lab() -> None:
    assert lab_surface_allowed(_mgr(ManagerRole.LABORATORY, lab_id=1), lab_id=1) is True


def test_lab_operator_denied_for_other_lab() -> None:
    mgr = _mgr(ManagerRole.LABORATORY, lab_id=1)
    assert lab_surface_allowed(mgr, lab_id=2) is False


def test_manager_role_denied_lab_surface() -> None:
    assert lab_surface_allowed(_mgr(ManagerRole.MANAGER), lab_id=1) is False


def test_non_lab_role_with_matching_lab_id_still_denied() -> None:
    # A non-laboratory manager that happens to carry a lab_id equal to the
    # queried lab must STILL be denied — the role check is conjunctive, not a
    # lab_id match alone (guards against the role gate degrading to `or`).
    mgr = _mgr(ManagerRole.MANAGER, lab_id=1)
    assert lab_surface_allowed(mgr, lab_id=1) is False


def test_owner_bypasses() -> None:
    assert lab_surface_allowed(_mgr(ManagerRole.OWNER), lab_id=1) is True
