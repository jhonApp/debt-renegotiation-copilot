"""The dependency bundle of the app and its accessor. No module-level state (spec Section 3)."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

from starlette.requests import Request

from app.config import Settings
from app.http.auth import LinkChecker
from app.observability import InMemoryRunStore, Observer
from app.workflow import WorkflowRunner

if TYPE_CHECKING:
    from app.composition import KnowledgeBootstrap


class Lifecycle(Protocol):
    async def open(self) -> None: ...

    async def close(self) -> None: ...


@dataclass(frozen=True)
class Deps:
    settings: Settings
    runner: WorkflowRunner
    links: LinkChecker
    store: InMemoryRunStore
    bootstrap: KnowledgeBootstrap | None
    lifecycle: Sequence[Lifecycle]  # objects with open() and close(), opened in order
    llm_configured: bool
    observer: Observer  # where the HTTP layer emits `authz.check` (the store plus the log)
    shutdown: Sequence[Callable[[], None]] = ()  # run once at shutdown (RF-10 adapters flush)


def get_deps(request: Request) -> Deps:
    deps: Deps = request.app.state.deps
    return deps
