"""The lab ✅-press handler's injected services in ONE Dishka key (fix-2 T5).

`on_lab_confirm` sat at the 8-argument house cap (`pyproject.toml` max-args), so
the `callback_answer` its toast needs (handlers.md §12) had nowhere to go — and
suppressing the arg-count lint is ratchet-blocked (`tooling/dry/size_ratchet.py`
is shrink-only). Same motive as `_RelayPress` in the handlers module: bundle,
never suppress.

Auto-discovered by `get_all_providers()` — zero edits elsewhere (DI §6).
"""

from __future__ import annotations

from dataclasses import dataclass

from dishka import Provider, Scope, provide

from apps.lab.config import LabConfig
from apps.lab.providers.dialog import LabDialogProcessManager
from apps.lab.repositories.lab_repo import LabRepository
from libs.flows.topic_turns import TopicTurnConductor
from libs.lab_link import CandidateLabSink
from libs.telegram.group_sender import GroupSender


@dataclass(frozen=True, slots=True)
class LabConfirmDeps:
    """Everything the ✅ press commits with — one key, six services.

    `repo` rides this bundle rather than a sixth `FromDishka` on the handler
    (lab-one §4.1): the handler is at the 5-dep cap and its `container.get`
    count is a pinned ratchet, so the activity touch enters through the key
    that already exists.
    """

    registry: dict[int, LabConfig]
    sink: CandidateLabSink
    manager: LabDialogProcessManager
    conductor: TopicTurnConductor
    sender: GroupSender
    repo: LabRepository


class LabConfirmDepsProvider(Provider):
    @provide(scope=Scope.REQUEST)
    def confirm_deps(
        self,
        registry: dict[int, LabConfig],
        sink: CandidateLabSink,
        manager: LabDialogProcessManager,
        conductor: TopicTurnConductor,
        sender: GroupSender,
        repo: LabRepository,
    ) -> LabConfirmDeps:
        return LabConfirmDeps(
            registry=registry,
            sink=sink,
            manager=manager,
            conductor=conductor,
            sender=sender,
            repo=repo,
        )
