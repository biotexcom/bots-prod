"""Pool-flag-column → ad-source registry — the ONE mapping both AD4 gates share.

Consumed by (a) `libs/ad_intake/repo.py::_POOL_FLAG_COLUMNS` (dynamic-SQL
whitelist) and (b) `ManagerRepository.get_ad_pool_sources` (the batch priority
gate). W2 adds WhatsApp by appending ONE entry here — intake and batch build
cannot drift apart.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from libs.common.ad_sources import TELEGRAM_AD

POOL_FLAG_SOURCES: Final[Mapping[str, frozenset[str]]] = MappingProxyType(
    {"receives_ad_leads": frozenset({TELEGRAM_AD})}
)
