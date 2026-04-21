"""Selection providers — auto-discovered by main.py."""

from dishka import Provider

from selection.providers.candidate_events import CandidateEventsProvider
from selection.providers.contact_selection import ContactSelectionProvider
from selection.providers.potential_session import PotentialSessionProvider
from selection.providers.topic_service import TopicServiceProvider


def get_all_providers() -> tuple[Provider, ...]:
    return (
        PotentialSessionProvider(),
        CandidateEventsProvider(),
        ContactSelectionProvider(),
        TopicServiceProvider(),
    )
