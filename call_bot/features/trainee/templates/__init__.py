"""Trainee feature templates — re-exports all template classes."""

from call_bot.features.trainee.templates.access import AccessTemplates
from call_bot.features.trainee.templates.batch_list import BatchListTemplates
from call_bot.features.trainee.templates.contact_card import ContactCardTemplates
from call_bot.features.trainee.templates.disposition import DispositionTemplates
from call_bot.features.trainee.templates.onboarding import OnboardingTemplates

__all__ = [
    "AccessTemplates",
    "BatchListTemplates",
    "ContactCardTemplates",
    "DispositionTemplates",
    "OnboardingTemplates",
]
