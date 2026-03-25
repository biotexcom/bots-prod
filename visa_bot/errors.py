"""Exception hierarchy for visa-bot domain."""

from uuid import UUID

from libs.errors import BaseAppError

VisaBotError = BaseAppError


class GirlNotFoundError(VisaBotError):
    """Girl not found in database."""

    def __init__(self, *, girl_id: UUID) -> None:
        self.girl_id = girl_id
        super().__init__(f"Girl not found: {girl_id}")
