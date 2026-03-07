"""Tests for add_trainee get_email step — email validation."""

import pytest
from email_validator import EmailNotValidError, validate_email


class TestEmailValidation:
    def test_valid_email(self) -> None:
        result = validate_email("test@example.com", check_deliverability=False)
        assert result.normalized == "test@example.com"

    def test_invalid_email(self) -> None:
        with pytest.raises(EmailNotValidError):
            validate_email("not-an-email", check_deliverability=False)

    def test_empty_email(self) -> None:
        with pytest.raises(EmailNotValidError):
            validate_email("", check_deliverability=False)

    def test_email_with_spaces(self) -> None:
        with pytest.raises(EmailNotValidError):
            validate_email("test @example.com", check_deliverability=False)

    def test_valid_email_normalized(self) -> None:
        result = validate_email("Test@Example.COM", check_deliverability=False)
        assert result.normalized == "Test@example.com"
