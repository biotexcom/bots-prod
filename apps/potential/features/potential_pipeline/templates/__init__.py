"""Potential pipeline templates."""

from apps.potential.features.potential_pipeline.templates.list import (
    EmptyListTemplates,
    ListTemplates,
)
from apps.potential.features.potential_pipeline.templates.main_card import (
    MainCardTemplates,
)

__all__ = ["EmptyListTemplates", "ListTemplates", "MainCardTemplates"]
