from pathlib import Path


def test_both_cards_delegate_to_format_anketa_block() -> None:
    obzvon = Path(
        "apps/call_bot/features/trainee/templates/contact_card.py"
    ).read_text()
    pot = Path("apps/potential/features/potential_pipeline/render/header.py").read_text()  # noqa: E501
    assert "format_anketa_block" in obzvon
    assert "format_anketa_block" in pot


def test_potential_bmi_module_deleted() -> None:
    assert not Path("apps/potential/features/potential_pipeline/render/bmi.py").exists(), (  # noqa: E501
        "potential bmi.py moved to libs/templates/anketa_block.py"
    )
