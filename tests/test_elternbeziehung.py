"""Elternbeziehung im Aufgaben-Repository (Etappe E14, T3).

Derselbe Vertrag läuft gegen In-Memory und – mit ``AURORA_TEST_DB_URL`` –
gegen PostgreSQL (Migration ``007_task_eltern.sql`` muss angewendet sein).
Die db-Variante führt der Chef aus, nie der Worker.
"""

from __future__ import annotations

from core.repository import TaskRepository
from core.task_manager import TaskManager


def test_teilaufgabe_merkt_sich_die_elternaufgabe(repo: TaskRepository) -> None:
    manager = TaskManager(repo)
    eltern = manager.create_task(creator="user:test", input_text="Ziel")
    kind = manager.create_task(
        creator="user:test",
        input_text="Schritt",
        assignee="research",
        parent_id=eltern.id,
        idempotency_key=f"plan:{eltern.id}:s1",
    )

    gespeichert = repo.get_task(kind.id)
    assert gespeichert is not None
    assert gespeichert.parent_id == eltern.id
    assert gespeichert.assignee == "research"

    erneut = manager.create_task(
        creator="user:test",
        input_text="Schritt",
        assignee="research",
        parent_id=eltern.id,
        idempotency_key=f"plan:{eltern.id}:s1",
    )
    assert erneut.id == kind.id
    assert erneut.parent_id == eltern.id


def test_aufgabenliste_liefert_die_elternbeziehung(repo: TaskRepository) -> None:
    manager = TaskManager(repo)
    eltern = manager.create_task(creator="user:test", input_text="Ziel")
    kind = manager.create_task(
        creator="user:test", input_text="Schritt", parent_id=eltern.id
    )

    kinder = [task for task in repo.list_tasks() if task.parent_id == eltern.id]

    assert [task.id for task in kinder] == [kind.id]
    assert repo.get_task(eltern.id).parent_id is None  # type: ignore[union-attr]


def test_wurzelaufgabe_hat_keine_eltern(repo: TaskRepository) -> None:
    """Die Spalte ist optional; eine Wurzelaufgabe hat ``parent_id = None``."""
    manager = TaskManager(repo)
    wurzel = manager.create_task(creator="user:test", input_text="Wurzel")

    assert wurzel.parent_id is None
