"""popup_if -- returns True and mutates callback_answer.text when condition."""

from unittest.mock import Mock

from potential.common.popup import popup_if


def test_popup_if_condition_true_sets_text_and_returns_true() -> None:
    ca = Mock()
    ca.text = None
    assert popup_if(ca, condition=True, text="⚠️ WARNING") is True
    assert ca.text == "⚠️ WARNING"


def test_popup_if_condition_false_returns_false() -> None:
    ca = Mock()
    ca.text = None
    assert popup_if(ca, condition=False, text="⚠️ WARNING") is False
    assert ca.text is None
