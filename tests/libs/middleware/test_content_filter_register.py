"""Tests for ContentFilterMiddleware.register() — Phase S9."""

import pytest

from libs.middleware import ContentFilterMiddleware, ContentRule


@pytest.mark.asyncio(loop_scope="session")
class TestRegister:
    """register(state, rule) populates the rules dict with conflict detection."""

    async def test_register_adds_rule(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "default")
        rule = ContentRule(frozenset({"text"}), lambda: "send text")

        # Act
        mw.register("SomeSG:waiting_input", rule)

        # Assert
        assert mw._rules == {"SomeSG:waiting_input": rule}

    async def test_register_idempotent_on_identical_rule(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "default")
        rule = ContentRule(frozenset({"text"}), lambda: "send text")

        # Act — register the identical rule twice.
        mw.register("SomeSG:waiting_input", rule)
        mw.register("SomeSG:waiting_input", rule)

        # Assert — single entry, no exception.
        assert mw._rules == {"SomeSG:waiting_input": rule}

    async def test_register_raises_on_conflicting_rule(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "default")
        first = ContentRule(frozenset({"text"}), lambda: "send text")
        second = ContentRule(frozenset({"photo"}), lambda: "send photo")

        # Act + Assert
        mw.register("SomeSG:waiting_input", first)
        with pytest.raises(ValueError, match="conflicting rule"):
            mw.register("SomeSG:waiting_input", second)

    async def test_register_accumulates_distinct_states(self) -> None:
        # Arrange
        mw = ContentFilterMiddleware(default_msg=lambda: "default")
        rule_a = ContentRule(frozenset({"text"}), lambda: "msg a")
        rule_b = ContentRule(frozenset({"photo"}), lambda: "msg b")

        # Act
        mw.register("StateA", rule_a)
        mw.register("StateB", rule_b)

        # Assert
        assert mw._rules == {"StateA": rule_a, "StateB": rule_b}
