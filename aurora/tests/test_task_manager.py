"""Vertragstests für TaskRepository + TaskManager (Etappe E2, T3).

Diese Tests laufen gegen jede Repository-Implementierung (siehe ``repo``
Fixture); ab T4 zusätzlich gegen Postgres, sofern ``AURORA_TEST_DB_URL``
gesetzt ist.
"""

from __future__ import annotations

import threading
from datetime import UTC, datetime, timedelta

import pytest

from core.repository import InMemoryTaskRepository, TaskRepository
from core.states import InvalidTransitionError, TaskStatus
from core.task_manager import TaskManager


class FakeClock:
    """Liefert bei jedem Aufruf eine um eine Sekunde spätere Zeit."""

    def __init__(self) -> None:
        self._now = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        aktuell = self._now
        self._now += timedelta(seconds=1)
        return aktuell


def _manager(repo: TaskRepository, clock: FakeClock | None = None) -> TaskManager:
    return TaskManager(repo, clock=clock or FakeClock())


def test_implementierungen_erfuellen_das_protokoll(repo: TaskRepository) -> None:
    assert isinstance(repo, TaskRepository)


def test_create_task_reiht_automatisch_ein(repo: TaskRepository) -> None:
    manager = _manager(repo)
    task = manager.create_task(
        creator="ceo", input_text="Bericht schreiben", success_criteria="Datei liegt vor"
    )
    assert task.status is TaskStatus.QUEUED
    assert task.id
    assert repo.get_task(task.id) == task
    ereignisse = repo.list_events(task.id)
    assert [e.event_type for e in ereignisse] == ["created", "status_change"]
    assert ereignisse[0].to_status == "CREATED"
    assert ereignisse[1].from_status == "CREATED"
    assert ereignisse[1].to_status == "QUEUED"


def test_idempotency_key_liefert_dieselbe_aufgabe(repo: TaskRepository) -> None:
    manager = _manager(repo)
    erste = manager.create_task(creator="ceo", input_text="a", idempotency_key="job-1")
    zweite = manager.create_task(creator="ceo", input_text="b", idempotency_key="job-1")
    assert zweite.id == erste.id
    assert zweite.input_text == "a"
    assert len(repo.list_tasks()) == 1
    assert len(repo.list_events(erste.id)) == 2


def test_claim_bevorzugt_hoehere_prioritaet(repo: TaskRepository) -> None:
    manager = _manager(repo)
    manager.create_task(creator="ceo", input_text="klein", priority=1)
    wichtig = manager.create_task(creator="ceo", input_text="wichtig", priority=9)
    assert manager.claim_next("developer").id == wichtig.id


def test_claim_bevorzugt_bei_gleicher_prioritaet_das_alter(repo: TaskRepository) -> None:
    manager = _manager(repo)
    alt = manager.create_task(creator="ceo", input_text="alt")
    manager.create_task(creator="ceo", input_text="neu")
    assert manager.claim_next("developer").id == alt.id


def test_claim_ist_exklusiv(repo: TaskRepository) -> None:
    manager = _manager(repo)
    aufgabe = manager.create_task(creator="ceo", input_text="einmalig")
    erster = manager.claim_next("developer")
    assert erster is not None and erster.id == aufgabe.id
    assert erster.status is TaskStatus.ASSIGNED
    assert erster.assignee == "developer"
    assert manager.claim_next("qa") is None
    assert repo.list_events(aufgabe.id)[-1].to_status == "ASSIGNED"


def test_abhaengigkeit_blockiert_bis_erledigt(repo: TaskRepository) -> None:
    manager = _manager(repo)
    a = manager.create_task(creator="ceo", input_text="A")
    b = manager.create_task(creator="ceo", input_text="B", depends_on=[a.id])

    assert repo.list_dependencies(b.id) == [a.id]
    assert manager.claim_next("developer").id == a.id
    assert manager.claim_next("developer") is None  # A noch nicht COMPLETED
    manager.complete(a.id, result_ref="a.md")
    assert manager.claim_next("developer").id == b.id


def test_complete_setzt_ergebnis_und_ereignis(repo: TaskRepository) -> None:
    manager = _manager(repo)
    task = manager.create_task(creator="ceo", input_text="fertig machen")
    manager.claim_next("developer")
    fertig = manager.complete(task.id, result_ref="output.md")
    assert fertig.status is TaskStatus.COMPLETED
    assert fertig.result_ref == "output.md"
    letztes = repo.list_events(task.id)[-1]
    assert letztes.from_status == "ASSIGNED"
    assert letztes.to_status == "COMPLETED"


def test_fail_zaehlt_retries_und_endet_in_failed(repo: TaskRepository) -> None:
    manager = _manager(repo)
    task = manager.create_task(creator="ceo", input_text="scheitert", max_retries=1)
    manager.claim_next("developer")
    erster = manager.fail(task.id, reason="Zeitüberschreitung")
    assert erster.status is TaskStatus.RETRY_PENDING
    assert erster.retry_count == 1

    erneut = manager.claim_next("developer")
    assert erneut is not None and erneut.id == task.id
    zweiter = manager.fail(task.id, reason="wieder")
    assert zweiter.status is TaskStatus.FAILED
    assert zweiter.retry_count == 2
    assert manager.claim_next("developer") is None

    ereignisse = repo.list_events(task.id)
    assert [e.to_status for e in ereignisse].count("RETRY_PENDING") == 1
    assert ereignisse[-1].detail == "wieder"


def test_block_und_cancel(repo: TaskRepository) -> None:
    manager = _manager(repo)
    blockiert = manager.create_task(creator="ceo", input_text="wartet")
    manager.block(blockiert.id, reason="fehlendes Modell")
    assert repo.get_task(blockiert.id).status is TaskStatus.BLOCKED

    abgebrochen = manager.create_task(creator="ceo", input_text="abbrechen")
    manager.cancel(abgebrochen.id, reason="nicht mehr nötig")
    assert repo.get_task(abgebrochen.id).status is TaskStatus.CANCELLED
    assert repo.list_events(abgebrochen.id)[-1].detail == "nicht mehr nötig"


def test_verbotener_uebergang_wird_abgelehnt(repo: TaskRepository) -> None:
    manager = _manager(repo)
    task = manager.create_task(creator="ceo", input_text="queued")
    with pytest.raises(InvalidTransitionError):
        manager.complete(task.id)
    with pytest.raises(InvalidTransitionError):
        manager.fail(task.id, reason="x")  # QUEUED -> RETRY_PENDING ist verboten


def test_unbekannte_aufgabe_loest_fehler_aus(repo: TaskRepository) -> None:
    manager = _manager(repo)
    with pytest.raises(KeyError):
        manager.complete("00000000-0000-0000-0000-000000000000")


def test_doppelclaim_mit_threads_hat_genau_einen_gewinner(repo: TaskRepository) -> None:
    manager = TaskManager(repo)  # echte Uhr, threadsicher genug für diesen Test
    aufgabe = manager.create_task(creator="ceo", input_text="konkurrierend")
    anzahl = 8
    start = threading.Barrier(anzahl)
    ergebnisse: list[object] = []
    ergebnis_lock = threading.Lock()

    def arbeiter(nummer: int) -> None:
        start.wait()
        gewonnen = manager.claim_next(f"agent-{nummer}")
        with ergebnis_lock:
            ergebnisse.append(gewonnen)

    threads = [threading.Thread(target=arbeiter, args=(i,)) for i in range(anzahl)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    gewinner = [e for e in ergebnisse if e is not None]
    assert len(gewinner) == 1
    assert gewinner[0].id == aufgabe.id
    assert [e.to_status for e in repo.list_events(aufgabe.id)].count("ASSIGNED") == 1


def test_inmemory_claim_next_ueberspringt_nicht_wartende(repo: TaskRepository) -> None:
    if not isinstance(repo, InMemoryTaskRepository):
        pytest.skip("nur für die In-Memory-Implementierung")
    manager = _manager(repo)
    assert manager.claim_next("developer") is None
