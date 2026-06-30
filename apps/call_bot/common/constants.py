from typing import Final

from libs.core.constants import BATCH_SIZE  # re-export — single source

DB_SCHEMA: Final[str] = "call_bot"

__all__ = ["BATCH_SIZE", "DB_SCHEMA"]
