"""Zerlegung, Abhängigkeiten und Zyklus-Erkennung (Etappe E6, T1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from core.orchestrator import (
    DependencyReport,
    Orchestrator,
    TaskCycleError,
    TaskTemplate,
    TemplateStep,
    UnknownTemplateError,
    find_cycles,
)
from core.repository import TaskRepository
from core.states import TaskStatus
from core.task_manager import TaskManager


class FakeClock:
    """Feste, steuerbare Zeit (keine echten Wartezeiten in Tests)."""

    def __init__(self) -> None:
        self._now = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)


def _orchestrator(repo: TaskRepository) -> Orchestrator:
    clock = FakeClock()
    manager = TaskManager(repo, clock=clock)
    return Orchestrator(repo, manager, clock=clock)


def test_standardvorlage_zerlegt_in_drei_abhaengige_aufgaben(
    repo: TaskRepository,
) -> None:
    orchestrator = _orchestrator(repo)

    aufgaben = orchestrator.decompose("Bericht schreiben", template="standard")

    assert len(aufgaben) == 3
    assert [task.status for task in aufgaben] == [TaskStatus.QUEUED] * 3
    assert len(repo.list_tasks()) == 3
    assert repo.list_dependencies(aufgaben[0].id) == []
    assert repo.list_dependencies(aufgaben[1].id) == [aufgaben[0].id]
    assert repo.list_dependencies(aufgaben[2].id) == [aufgaben[1].id]
    assert "Bericht schreiben" in aufgaben[0].input_text


def test_nur_die_erste_aufgabe_ist_zunaechst_frei(repo: TaskRepository) -> None:
    orchestrator = _orchestrator(repo)
    aufgaben = orchestrator.decompose("Bericht schreiben")
    manager = TaskManager(repo)

    erste = manager.claim_next("worker")
    assert erste is not None
    assert erste.id == aufgaben[0].id
    assert manager.claim_next("worker2") is None

    manager.complete(erste.id, actor="worker")
    zweite = manager.claim_next("worker")
    assert zweite is not None
    assert zweite.id == aufgaben[1].id


def test_zweite_zerlegung_ist_idempotent(repo: TaskRepository) -> None:
    orchestrator = _orchestrator(repo)

    erste = orchestrator.decompose("Derselbe Auftrag")
    zweite = orchestrator.decompose("Derselbe Auftrag")

    assert [task.id for task in erste] == [task.id for task in zweite]
    assert len(repo.list_tasks()) == 3


def test_unbekannte_vorlage_wird_abgelehnt(repo: TaskRepository) -> None:
    orchestrator = _orchestrator(repo)

    with pytest.raises(UnknownTemplateError):
        orchestrator.decompose("Auftrag", template="gibt-es-nicht")
    assert repo.list_tasks() == []


def test_zyklische_vorlage_wird_vor_dem_anlegen_abgelehnt(repo: TaskRepository) -> None:
    schleife = TaskTemplate(
        name="schleife",
        steps=(
            TemplateStep(key="a", title="A", input_template="{goal}", depends_on=("b",)),
            TemplateStep(key="b", title="B", input_template="{goal}", depends_on=("a",)),
        ),
    )
    manager = TaskManager(repo)
    orchestrator = Orchestrator(repo, manager, templates={"schleife": schleife})

    with pytest.raises(TaskCycleError):
        orchestrator.decompose("Auftrag", template="schleife")
    assert repo.list_tasks() == []


def test_find_cycles_erkennt_kreis_und_ignoriert_dag() -> None:
    assert find_cycles(["a", "b", "c"], {"a": {"b"}, "b": {"c"}}) == []
    assert find_cycles(["a", "b"], {"a": {"b"}, "b": {"a"}}) == [("a", "b")]
    assert find_cycles(
        ["a", "b", "c"], {"a": {"b"}, "b": {"c"}, "c": {"a"}}
    ) == [("a", "b", "c")]


def test_abhaengigkeitsbericht_erkennt_blockierte_aufgabe(
    repo: TaskRepository,
) -> None:
    orchestrator = _orchestrator(repo)
    manager = TaskManager(repo)
    aufgaben = orchestrator.decompose("Auftrag")
    manager.cancel(aufgaben[0].id, reason="nicht mehr nötig")

    bericht = orchestrator.dependency_report()

    assert isinstance(bericht, DependencyReport)
    assert bericht.cycles == ()
    assert aufgaben[1].id in bericht.deadlocked
    assert aufgaben[0].id not in bericht.deadlocked


def test_leerer_bericht_ohne_aufgaben(repo: TaskRepository) -> None:
    bericht = _orchestrator(repo).dependency_report()

    assert bericht == DependencyReport(cycles=(), deadlocked=())


def test_leere_ziele_werden_abgelehnt(repo: TaskRepository) -> None:
    with pytest.raises(ValueError):
        _orchestrator(repo).decompose("   ")
