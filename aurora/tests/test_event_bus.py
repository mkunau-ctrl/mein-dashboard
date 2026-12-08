"""Ereignis-Bus: persistierte Ereignisse und Abonnenten (Etappe E6, T1).

Die Vertragstests laufen wie die Repository-Tests gegen In-Memory und (nur
für den Chef) gegen Postgres; beide Varianten nutzen ``task_events``.
"""

from __future__ import annotations

import threading

import pytest

from core.event_bus import EventBus
from core.repository import TaskEvent, TaskRepository
from core.task_manager import TaskManager


def _aufgabe(repo: TaskRepository):
    return TaskManager(repo).create_task(creator="ceo", input_text="Bericht")


def test_publish_speichert_in_task_events(repo: TaskRepository) -> None:
    bus = EventBus(repo)
    task = _aufgabe(repo)

    gespeichert = bus.publish(
        TaskEvent(task_id=task.id, event_type="hinweis", actor="ceo", detail="hallo")
    )

    assert gespeichert.id is not None
    typen = [event.event_type for event in repo.list_events(task.id)]
    assert typen[-1] == "hinweis"
    assert typen.count("hinweis") == 1


def test_abonnent_bekommt_nur_seinen_typ(repo: TaskRepository) -> None:
    bus = EventBus(repo)
    task = _aufgabe(repo)
    status: list[TaskEvent] = []
    alle: list[TaskEvent] = []
    bus.subscribe("status_change", status.append)
    bus.subscribe(None, alle.append)

    bus.publish(TaskEvent(task_id=task.id, event_type="hinweis"))
    bus.publish(TaskEvent(task_id=task.id, event_type="status_change"))

    assert [event.event_type for event in status] == ["status_change"]
    assert [event.event_type for event in alle] == ["hinweis", "status_change"]


def test_abmelden_beendet_zustellung(repo: TaskRepository) -> None:
    bus = EventBus(repo)
    task = _aufgabe(repo)
    gesehen: list[TaskEvent] = []
    abmelden = bus.subscribe("hinweis", gesehen.append)

    abmelden()
    bus.publish(TaskEvent(task_id=task.id, event_type="hinweis"))

    assert gesehen == []
    assert bus.subscriber_count == 0


def test_fehlender_abonnent_stoert_die_anderen_nicht(repo: TaskRepository) -> None:
    bus = EventBus(repo)
    task = _aufgabe(repo)
    gesehen: list[TaskEvent] = []

    def kaputt(event: TaskEvent) -> None:
        raise RuntimeError("abonnent kaputt")

    bus.subscribe("hinweis", kaputt)
    bus.subscribe("hinweis", gesehen.append)

    bus.publish(TaskEvent(task_id=task.id, event_type="hinweis"))

    assert len(gesehen) == 1
    assert len(bus.errors) == 1
    assert isinstance(bus.errors[0], RuntimeError)


def test_notify_speichert_nicht_erneut(repo: TaskRepository) -> None:
    """Der Task-Manager schreibt selbst; der Bus darf das Ereignis nur melden."""
    bus = EventBus(repo)
    task = _aufgabe(repo)
    gesehen: list[TaskEvent] = []
    bus.subscribe("status_change", gesehen.append)
    vorher = len(repo.list_events(task.id))

    bus.notify(TaskEvent(task_id=task.id, event_type="status_change"))

    assert len(gesehen) == 1
    assert len(repo.list_events(task.id)) == vorher


def test_task_manager_meldet_ueber_haken(repo: TaskRepository) -> None:
    bus = EventBus(repo)
    manager = TaskManager(repo, on_event=bus.notify)
    gesehen: list[TaskEvent] = []
    bus.subscribe(None, gesehen.append)

    manager.create_task(creator="ceo", input_text="Bericht")

    assert [event.event_type for event in gesehen] == ["created", "status_change"]
    assert [event.to_status for event in gesehen] == ["CREATED", "QUEUED"]
    assert bus.errors == []


def test_wait_weckt_bei_ereignis(repo: TaskRepository) -> None:
    bus = EventBus(repo)
    task = _aufgabe(repo)
    ergebnis: list[bool] = []

    thread = threading.Thread(target=lambda: ergebnis.append(bus.wait(timeout=5)))
    thread.start()
    bus.publish(TaskEvent(task_id=task.id, event_type="hinweis"))
    thread.join(timeout=5)

    assert ergebnis == [True]


def test_wait_ohne_ereignis_ist_sofort_false(repo: TaskRepository) -> None:
    bus = EventBus(repo)

    assert bus.wait(timeout=0) is False


def test_wake_weckt_ohne_ereignis(repo: TaskRepository) -> None:
    bus = EventBus(repo)
    bus.wake()

    assert bus.wait(timeout=0) is True


def test_publish_auf_unbekannte_aufgabe_wird_abgelehnt(repo: TaskRepository) -> None:
    bus = EventBus(repo)

    with pytest.raises(KeyError):
        bus.publish(
            TaskEvent(task_id="11111111-1111-1111-1111-111111111111", event_type="hinweis")
        )


def test_geschlossener_bus_nimmt_nichts_mehr_an(repo: TaskRepository) -> None:
    bus = EventBus(repo)
    task = _aufgabe(repo)
    bus.close()

    with pytest.raises(RuntimeError):
        bus.publish(TaskEvent(task_id=task.id, event_type="hinweis"))
    assert bus.wait(timeout=0) is False
