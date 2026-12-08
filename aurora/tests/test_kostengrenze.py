"""Harte Kostenobergrenze je Aufgabe (Etappe E13, T4, Regel 7).

Überschreitet die reservierte Schätzung ``AURORA_TASK_MAX_COST_EUR``, wird der
Agent nicht aufgerufen; die Aufgabe endet kontrolliert als ``BLOCKED`` mit
Grund ``COST_LIMIT`` statt als Fehlversuch.
"""

from __future__ import annotations

from datetime import UTC, datetime

from core.dispatcher import AgentDispatcher
from core.main import AgentOutcome, WorkerLoop, WorkerSettings
from core.repository import InMemoryTaskRepository, Task
from core.task_manager import TaskManager

JETZT = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)


class FakeAgent:
    def __init__(self) -> None:
        self.calls: list[Task] = []

    def run(self, task: Task) -> AgentOutcome:
        self.calls.append(task)
        return AgentOutcome(success=True, detail="ok", tokens=5)


def _starte(estimate, max_kosten: float | None = 0.5):
    repository = InMemoryTaskRepository()
    manager = TaskManager(repository, clock=lambda: JETZT)
    agent = FakeAgent()
    dispatcher = AgentDispatcher(
        {"ceo": agent},
        max_task_cost_eur=max_kosten,
        estimate_cost=estimate,
    )
    aufgabe = manager.create_task(
        creator="user:test", input_text="Auftrag", assignee="ceo"
    )
    loop = WorkerLoop(
        repository,
        manager,
        dispatcher,
        settings=WorkerSettings(
            max_parallel_simple=1,
            max_parallel_complex=1,
        ),
        clock=lambda: JETZT,
    )
    loop.run_once(JETZT)
    loop.join(5)
    loop.shutdown()
    return repository, agent, aufgabe


def test_ueber_der_grenze_wird_nicht_aufgerufen() -> None:
    repository, agent, aufgabe = _starte(lambda task: 0.99)

    assert agent.calls == []
    gespeichert = repository.get_task(aufgabe.id)
    assert gespeichert is not None
    assert gespeichert.status.value == "BLOCKED"
    detail = repository.list_events(aufgabe.id)[-1].detail
    assert detail is not None and detail.startswith("COST_LIMIT")
    assert gespeichert.retry_count == 0


def test_unter_der_grenze_wird_ausgefuehrt() -> None:
    repository, agent, aufgabe = _starte(lambda task: 0.10)

    assert len(agent.calls) == 1
    gespeichert = repository.get_task(aufgabe.id)
    assert gespeichert is not None
    assert gespeichert.status.value == "COMPLETED"


def test_ohne_schaetzung_kein_aufruf() -> None:
    def kaputt(task: Task) -> float:
        raise ValueError("kein Preis für dieses Modell")

    repository, agent, aufgabe = _starte(kaputt)

    assert agent.calls == []
    # Die Aufgabe ist gesperrt, nicht als Fehlversuch gezählt.
    gespeichert = repository.get_task(aufgabe.id)
    assert gespeichert is not None
    assert gespeichert.status.value == "BLOCKED"
    assert gespeichert.retry_count == 0


def test_ohne_grenze_kein_blockieren() -> None:
    _, agent, _ = _starte(lambda task: 99.0, max_kosten=None)

    assert len(agent.calls) == 1
