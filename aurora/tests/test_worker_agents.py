"""Agentenmodus des Worker-Dienstes (Etappe E13, T3).

Der Schalter ``AURORA_AGENTS_ENABLED`` entscheidet, ob die Worker-Schleife
zusätzlich zu den Aufräumzyklen Aufgaben wirklich bearbeitet. Alle Tests
nutzen Fakes; es gibt keinen Modellaufruf und keine Datenbank.
"""

from __future__ import annotations

import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

from core.approvals import ApprovalManager, InMemoryApprovalRepository
from core.budget_manager import BudgetManager
from core.budget_repository import InMemoryBudgetRepository
from core.main import AgentOutcome
from core.recovery import RecoveryManager
from core.repository import InMemoryTaskRepository, Task
from core.task_manager import TaskManager
from scripts.worker_runtime import (
    WorkerDependencies,
    agenten_aktiv,
    agenten_parallel,
    build_agent_loop,
    run_service,
)

JETZT = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)


def _deps(tmp_path: Path) -> WorkerDependencies:
    repository = InMemoryTaskRepository()
    manager = TaskManager(repository, clock=lambda: JETZT)
    return WorkerDependencies(
        repository=repository,
        manager=manager,
        recovery=RecoveryManager(repository, manager, clock=lambda: JETZT),
        approvals=ApprovalManager(InMemoryApprovalRepository(), clock=lambda: JETZT),
        budget=BudgetManager(InMemoryBudgetRepository(), clock=lambda: JETZT),
        heartbeat=tmp_path / "worker.heartbeat",
        clock=lambda: JETZT,
    )


def _warten(bedingung, timeout: float = 5.0) -> None:  # type: ignore[no-untyped-def]
    ende = time.monotonic() + timeout
    while time.monotonic() < ende:
        if bedingung():
            return
        time.sleep(0.01)
    raise AssertionError("Bedingung nicht rechtzeitig erfüllt")


class FakeDispatcher:
    """Agenten-Attrappe, die Aufrufe zählt und optional scheitert."""

    def __init__(self, *, fehler: Exception | None = None) -> None:
        self.calls: list[Task] = []
        self.fehler = fehler

    def run(self, task: Task) -> AgentOutcome:
        self.calls.append(task)
        if self.fehler is not None:
            raise self.fehler
        return AgentOutcome(success=True, detail="bearbeitet")


def _loop(deps: WorkerDependencies, dispatcher: FakeDispatcher):
    return build_agent_loop(
        deps,
        env={"AURORA_AGENTS_ENABLED": "1", "AURORA_AGENTS_MAX_PARALLEL": "1"},
        settings=SimpleNamespace(),
        runtime_factory=lambda settings, env, **kwargs: SimpleNamespace(
            dispatcher=dispatcher
        ),
    )


def test_schalter_aus_baut_keine_laufzeit_und_ruft_nichts(tmp_path: Path) -> None:
    deps = _deps(tmp_path)
    aufgerufen: list[object] = []

    def fabrik(*args, **kwargs):  # type: ignore[no-untyped-def]
        aufgerufen.append(args)
        raise AssertionError("Ohne Schalter darf keine Laufzeit entstehen")

    assert agenten_aktiv({}) is False
    assert agenten_aktiv({"AURORA_AGENTS_ENABLED": "0"}) is False
    assert agenten_aktiv({"AURORA_AGENTS_ENABLED": "false"}) is False
    assert agenten_aktiv({"AURORA_AGENTS_ENABLED": "1"}) is True
    assert agenten_aktiv({"AURORA_AGENTS_ENABLED": "TRUE"}) is True

    loop = build_agent_loop(
        deps,
        env={"AURORA_AGENTS_ENABLED": "0"},
        settings=SimpleNamespace(),
        runtime_factory=fabrik,
    )
    stoppen = threading.Event()
    stoppen.set()
    run_service(deps, loop=loop, stop=stoppen, interval=0.01, max_cycles=1)

    assert loop is None
    assert aufgerufen == []
    assert deps.repository.list_tasks() == []


def test_parallelitaet_wird_aus_der_umgebung_gelesen() -> None:
    assert agenten_parallel({}) == 1
    assert agenten_parallel({"AURORA_AGENTS_MAX_PARALLEL": "3"}) == 3
    assert agenten_parallel({"AURORA_AGENTS_MAX_PARALLEL": "0"}) == 1
    assert agenten_parallel({"AURORA_AGENTS_MAX_PARALLEL": "kaputt"}) == 1


def test_schalter_an_bearbeitet_eine_aufgabe(tmp_path: Path) -> None:
    deps = _deps(tmp_path)
    dispatcher = FakeDispatcher()
    loop = _loop(deps, dispatcher)
    assert loop is not None
    aufgabe = deps.manager.create_task(
        creator="user:test", input_text="Auftrag", assignee="ceo"
    )
    stoppen = threading.Event()
    dienst = threading.Thread(
        target=run_service,
        kwargs={
            "deps": deps,
            "loop": loop,
            "stop": stoppen,
            "interval": 0.01,
            "max_cycles": 200,
        },
        daemon=True,
    )
    dienst.start()
    try:
        _warten(
            lambda: deps.repository.get_task(aufgabe.id).status.value == "COMPLETED"
        )
    finally:
        stoppen.set()
        dienst.join(10)

    assert not dienst.is_alive()
    assert len(dispatcher.calls) == 1
    assert deps.heartbeat is not None and deps.heartbeat.is_file()
    # Die Cleanup-Zyklen liefen zusätzlich weiter.
    assert deps.budget.status().level.value == "OK"


def test_fehler_im_agenten_stoppt_den_dienst_nicht(tmp_path: Path) -> None:
    deps = _deps(tmp_path)
    dispatcher = FakeDispatcher(fehler=RuntimeError("kaputt"))
    loop = _loop(deps, dispatcher)
    assert loop is not None
    aufgabe = deps.manager.create_task(
        creator="user:test", input_text="Auftrag", assignee="qa"
    )
    stoppen = threading.Event()
    dienst = threading.Thread(
        target=run_service,
        kwargs={
            "deps": deps,
            "loop": loop,
            "stop": stoppen,
            "interval": 0.01,
            "max_cycles": 20,
        },
        daemon=True,
    )
    dienst.start()
    try:
        _warten(
            lambda: deps.repository.get_task(aufgabe.id).status.value
            in {"RETRY_PENDING", "FAILED"}
        )
    finally:
        stoppen.set()
        dienst.join(10)

    assert not dienst.is_alive()
    assert deps.repository.get_task(aufgabe.id).status.value in {
        "RETRY_PENDING",
        "FAILED",
    }
    assert loop.errors, "Der Dienst muss den Fehler protokollieren"
