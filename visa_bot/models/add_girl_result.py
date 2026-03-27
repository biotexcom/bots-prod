"""Service result for girl creation."""

from dataclasses import dataclass

from visa_bot.models.girl import Girl
from visa_bot.models.passport import Passport


@dataclass(frozen=True, slots=True)
class AddGirlResult:
    """Result of creating a new girl with passport."""

    girl: Girl
    passport: Passport
