"""Ergebnis-Speicherung der Agenten (Etappe E13, T4, Regel 5).

Der Antworttext landet dauerhaft als Ereignis ``agent_output``: redigiert auf
höchstens 20 000 Zeichen. Eine Aufgabe kann die Standardklasse ihres Agenten
über ``task_class`` überschreiben.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from agents.base import MAX_ERGEBNIS_ZEICHEN
from agents.ceo.agent import CEOAgent
from core.model_router import STATUS_OK, ModelRequest, ModelResult
from core.repository import InMemoryTaskRepository
from core.task_manager import TaskManager

JETZT = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[1]


class FakeRouter:
    def __init__(self, inhalt: str) -> None:
        self.inhalt = inhalt
        self.klassen: list[str] = []

    def _ergebnis(self) -> ModelResult:
        return ModelResult(
            provider="fake",
            model_id="fake-modell",
            content=self.inhalt,
            tokens_in=3,
            tokens_out=2,
            tokens_cache=0,
            cost_cents=1,
            fallback_reason=None,
            attempts=1,
            duration_ms=1,
            status=STATUS_OK,
        )

    def complete_class(self, task_class: str, request: ModelRequest) -> ModelResult:
        self.klassen.append(task_class)
        return self._ergebnis()

    def complete(self, profile_name: str, request: ModelRequest) -> ModelResult:
        self.klassen.append(profile_name)
        return self._ergebnis()


def _aufbau(inhalt: str):
    repository = InMemoryTaskRepository()
    manager = TaskManager(repository, clock=lambda: JETZT)
    router = FakeRouter(inhalt)
    agent = CEOAgent.from_directory(
        ROOT / "agents/ceo",
        router=router,
        repository=repository,
        permissions_base_dir=ROOT,
        clock=lambda: JETZT,
    )
    return repository, manager, router, agent


def _outputs(repository: InMemoryTaskRepository, task_id: str) -> list[str]:
    return [
        event.detail or ""
        for event in repository.list_events(task_id)
        if event.event_type == "agent_output"
    ]


def test_antworttext_wird_redigiert_gespeichert() -> None:
    repository, manager, _, agent = _aufbau(
        "Ergebnis mit api_key=sk-geheim-1234 im Text"
    )
    aufgabe = manager.create_task(
        creator="user:test", input_text="Frage", assignee="ceo"
    )

    ergebnis = agent.execute(aufgabe)

    assert ergebnis.success is True
    outputs = _outputs(repository, aufgabe.id)
    assert len(outputs) == 1
    assert "Ergebnis mit" in outputs[0]
    assert "sk-geheim" not in outputs[0]
    assert "[REDACTED]" in outputs[0]


def test_antworttext_wird_auf_20000_zeichen_gekuerzt() -> None:
    repository, manager, _, agent = _aufbau("x" * 25_000)
    aufgabe = manager.create_task(
        creator="user:test", input_text="Frage", assignee="ceo"
    )

    agent.execute(aufgabe)

    outputs = _outputs(repository, aufgabe.id)
    assert len(outputs) == 1
    assert len(outputs[0]) == MAX_ERGEBNIS_ZEICHEN == 20_000


def test_aufgabe_ueberschreibt_klasse_des_agenten() -> None:
    repository, manager, router, agent = _aufbau("ok")
    aufgabe = manager.create_task(
        creator="user:test",
        input_text="Klassifizieren",
        assignee="ceo",
        task_class="klassifizierung",
    )

    agent.execute(aufgabe)

    assert router.klassen == ["klassifizierung"]


def test_ohne_task_class_gilt_die_agentenklasse() -> None:
    repository, manager, router, agent = _aufbau("ok")
    aufgabe = manager.create_task(
        creator="user:test", input_text="Planen", assignee="ceo"
    )

    agent.execute(aufgabe)

    assert router.klassen == ["architektur"]
