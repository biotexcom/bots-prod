"""Per-pool Claude concurrency (design §2 / reuse §1.2).

A bounded `asyncio.Semaphore` is the right primitive to cap the CLI fleet (each
question spawns a ~200-400 MB process inside a 2 GiB cgroup). Lifting it out of
module scope into an INJECTED value object — one pool per surface group — stops
the lab/doctor bulk `read_file` reads from starving the manager-facing
normalizer, and makes serialization unit-testable without touching module state
(async-python-patterns: per-instance dependency, not a global).
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

# Fleet cap PER POOL: the 3rd simultaneous question on a pool queues behind the
# waiting animation for a few seconds (design §9.1/§11). Was the old module
# global `_QUERY_CONCURRENCY`.
DEFAULT_CONCURRENCY: int = 2


@dataclass(frozen=True, slots=True)
class ClaudePool:
    """A named concurrency pool. `name` is a log field + DI key discriminator;
    `_sem` is the one bounded semaphore shared by every manager on this pool."""

    name: str
    _sem: asyncio.Semaphore

    def slot(self) -> asyncio.Semaphore:
        """The bounded semaphore to hold for one CLI call:
        `async with pool.slot(): ...`. Keeps `_sem` private to the value object
        instead of consumers reaching into the underscore field."""
        return self._sem


# The single shared "default" pool. EVERY direct `ClaudeProcessManager(...)`
# construction (qa, normalizer providers, tests) defaults to THIS instance, so
# they keep one shared cap — behaviour identical to the old module global.
DEFAULT_POOL: ClaudePool = ClaudePool("default", asyncio.Semaphore(DEFAULT_CONCURRENCY))


class LabPool(ClaudePool):
    """The read_file / document-reader spawn pool (Sonnet 5 vision). Distinct DI key
    so Dishka can provide it separately from the default + operator pools."""


class LabOperatorPool(ClaudePool):
    """The lab-operator pool (Sonnet 5). MUST be a different semaphore than LabPool:
    the operator calls read_file inside its agentic loop; one shared semaphore
    would deadlock when both operator slots are held."""


class DoctorOperatorPool(ClaudePool):
    """The doctor-operator pool (ф5). Own semaphore so a doctor's interrogation
    turn never queues behind the lab's bulk reads or the manager normalizer."""
