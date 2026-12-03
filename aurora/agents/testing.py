"""Gemeinsame Testhilfen für Agententests (kein Produktionscode).

Kein Netzwerk, kein echter Modellaufruf: ``FakeRouter`` liefert eine feste,
bereits als untrusted gehüllte Antwort.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agents.base import AgentConfig, AgentLimits, RouterLike
from core.model_router import ModelResult
from core.repository import InMemoryTaskRepository
from core.task_manager import TaskManager
from core.untrusted import wrap_untrusted

JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


class FakeRouter:
    """Minimaler Router: merkt sich Aufrufe und liefert eine feste Antwort."""

    def __init__(self, *, inhalt: str = "Antwort", fehler: Exception | None = None) -> None:
        self.inhalt = inhalt
        self.fehler = fehler
        self.calls: list[tuple[str, object]] = []

    def complete_class(self, task_class: str, request: object) -> ModelResult:
        return self._aufruf(task_class, request)

    def complete(self, profile_name: str, request: object) -> ModelResult:
        return self._aufruf(profile_name, request)

    def _aufruf(self, name: str, request: object) -> ModelResult:
        self.calls.append((name, request))
        if self.fehler is not None:
            raise self.fehler
        return ModelResult(
            provider="fake",
            model_id="fake-modell",
            content=wrap_untrusted(self.inhalt, "fake"),
            tokens_in=3,
            tokens_out=2,
            tokens_cache=0,
            cost_cents=0,
            fallback_reason="free_primary",
            attempts=1,
            duration_ms=1,
            leer=not self.inhalt.strip(),
        )


def als_router(router: FakeRouter) -> RouterLike:
    return router


def manager_und_repo() -> tuple[TaskManager, InMemoryTaskRepository]:
    repository = InMemoryTaskRepository()
    return TaskManager(repository, clock=lambda: JETZT), repository


def einfache_config(
    agent: str,
    *,
    profil: str = "free_general",
    max_input_chars: int = 20000,
    max_output_tokens: int = 512,
) -> AgentConfig:
    return AgentConfig(
        agent=agent,
        model_profile=profil,
        limits=AgentLimits(
            max_output_tokens=max_output_tokens,
            max_input_chars=max_input_chars,
        ),
    )


def agent_verzeichnis(name: str) -> Path:
    return Path(__file__).resolve().parent / name
