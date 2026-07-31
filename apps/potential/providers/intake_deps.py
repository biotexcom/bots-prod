"""The producer dialog's FILE-intake services in ONE Dishka key (vision-speed T9).

`on_dialog_input` captures the dropped file and then starts the eye on it. Those
two always travel together — a capture with no read is a file nobody looks at,
and a read with no capture has no `gs://` object to read — so they ride one key,
the same answer `ProducerConfirmDeps` gave the ✅ press.

It is also what keeps the handler inside its argument budget: the design
(§4.6) named this bundle as the move if the handler needed one dep more, and it
did — five `FromDishka` deps is the `handlers.md` §2 cap, but the linter counts
every parameter, and the handler already carries four framework ones.

Auto-discovered by `get_all_providers()` — zero edits elsewhere (DI §6).
"""

from __future__ import annotations

from dataclasses import dataclass

from dishka import Provider, Scope, provide

from libs.files.capture import FileCaptureService
from libs.vision.prefetch import VisionPrefetchService


@dataclass(frozen=True, slots=True)
class ProducerIntakeDeps:
    """Capture the file, then start reading it — one key, two services."""

    capture: FileCaptureService
    prefetcher: VisionPrefetchService


class ProducerIntakeDepsProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def intake_deps(
        self,
        capture: FileCaptureService,
        prefetcher: VisionPrefetchService,
    ) -> ProducerIntakeDeps:
        return ProducerIntakeDeps(capture=capture, prefetcher=prefetcher)
