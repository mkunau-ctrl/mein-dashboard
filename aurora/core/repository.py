"""Aufgaben-Repository: Schnittstelle und In-Memory-Implementierung (E2, T3).

Die Schnittstelle wird in Etappe E2 zusätzlich gegen Postgres implementiert
(``core/postgres_repository.py``). Alle Zustandsänderungen laufen über
``update_task`` und schreiben ein Ereignis; ``claim_next`` ist atomar.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Protocol, runtime_checkable

from core.states import TaskStatus, require_transition


def utc_now() -> datetime:
    """Zeitstempel in UTC (alle gespeicherten Zeiten sind zeitzonenbehaftet)."""
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class Task:
    """Eine Aufgabe. Entspricht der Tabelle ``tasks`` (Master-Prompt 7)."""

    id: str
    creator: str
    input_text: str
    success_criteria: str = ""
    project_id: str | None = None
    assignee: str | None = None
    #: Elternaufgabe, wenn diese Aufgabe ein Schritt eines Plans ist (E14).
    parent_id: str | None = None
    priority: int = 0
    status: TaskStatus = TaskStatus.CREATED
    model_profile: str | None = None
    #: Optionale Aufgabenklasse aus ``routing.aufgabenklassen``; überschreibt
    #: für diesen Lauf die Standardklasse des Agenten.
    task_class: str | None = None
    retry_count: int = 0
    max_retries: int = 2
    cost_eur: float = 0.0
    budget_reference: str | None = None
    approval_status: str = "none"
    result_ref: str | None = None
    idempotency_key: str | None = None
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)


@dataclass(frozen=True, slots=True)
class TaskEvent:
    """Ein Eintrag in ``task_events`` (nur anhängen)."""

    task_id: str
    event_type: str
    from_status: str | None = None
    to_status: str | None = None
    actor: str | None = None
    detail: str | None = None
    created_at: datetime = field(default_factory=utc_now)
    id: int | None = None


@runtime_checkable
class TaskRepository(Protocol):
    """Speicher-Schnittstelle für Aufgaben (Port)."""

    def add_task(self, task: Task, event: TaskEvent | None = None) -> Task:
        """Legt eine Aufgabe an. Existiert der Idempotency Key schon, wird die
        vorhandene Aufgabe zurückgegeben (kein Duplikat, kein Ereignis)."""

    def get_task(self, task_id: str) -> Task | None: ...

    def find_by_idempotency_key(self, key: str) -> Task | None: ...

    def list_tasks(self, status: TaskStatus | str | None = None) -> list[Task]: ...

    def update_task(self, task: Task, event: TaskEvent | None = None) -> Task:
        """Schreibt Aufgabe und Ereignis atomar (gleiche Transaktion)."""

    def add_dependency(self, task_id: str, depends_on_task_id: str) -> None: ...

    def list_dependencies(self, task_id: str) -> list[str]: ...

    def add_event(self, event: TaskEvent) -> TaskEvent: ...

    def list_events(self, task_id: str) -> list[TaskEvent]: ...

    def claim_next(self, agent: str, now: datetime) -> Task | None:
        """Reserviert exklusiv die nächste freie Aufgabe und schreibt das
        Ereignis in derselben Transaktion."""


class InMemoryTaskRepository:
    """Threadsichere In-Memory-Variante für Tests und kleine Läufe."""

    def __init__(self) -> None:
        self._tasks: dict[str, Task] = {}
        self._events: dict[str, list[TaskEvent]] = {}
        self._deps: dict[str, set[str]] = {}
        self._lock = threading.RLock()
        self._event_seq = 0

    # -- Lesen ---------------------------------------------------------
    def get_task(self, task_id: str) -> Task | None:
        with self._lock:
            return self._tasks.get(task_id)

    def find_by_idempotency_key(self, key: str) -> Task | None:
        with self._lock:
            for task in self._tasks.values():
                if task.idempotency_key == key:
                    return task
            return None

    def list_tasks(self, status: TaskStatus | str | None = None) -> list[Task]:
        with self._lock:
            aufgaben = list(self._tasks.values())
        if status is None:
            return aufgaben
        gesucht = TaskStatus(status)
        return [task for task in aufgaben if task.status is gesucht]

    def list_dependencies(self, task_id: str) -> list[str]:
        with self._lock:
            return sorted(self._deps.get(task_id, set()))

    def list_events(self, task_id: str) -> list[TaskEvent]:
        with self._lock:
            return list(self._events.get(task_id, []))

    # -- Schreiben -----------------------------------------------------
    def add_task(self, task: Task, event: TaskEvent | None = None) -> Task:
        with self._lock:
            if task.idempotency_key is not None:
                vorhanden = self.find_by_idempotency_key(task.idempotency_key)
                if vorhanden is not None:
                    return vorhanden
            self._tasks[task.id] = task
            if event is not None:
                self._store_event(event)
            return task

    def update_task(self, task: Task, event: TaskEvent | None = None) -> Task:
        with self._lock:
            if task.id not in self._tasks:
                raise KeyError(f"Unbekannte Aufgabe: {task.id}")
            if event is not None:
                if event.from_status and event.to_status:
                    require_transition(event.from_status, event.to_status)
                self._store_event(event)
            self._tasks[task.id] = task
            return task

    def add_dependency(self, task_id: str, depends_on_task_id: str) -> None:
        if task_id == depends_on_task_id:
            raise ValueError("Eine Aufgabe darf nicht von sich selbst abhängen")
        with self._lock:
            if task_id not in self._tasks or depends_on_task_id not in self._tasks:
                raise KeyError("Beide Aufgaben müssen existieren")
            self._deps.setdefault(task_id, set()).add(depends_on_task_id)

    def add_event(self, event: TaskEvent) -> TaskEvent:
        with self._lock:
            if event.task_id not in self._tasks:
                raise KeyError(f"Unbekannte Aufgabe: {event.task_id}")
            return self._store_event(event)

    def _store_event(self, event: TaskEvent) -> TaskEvent:
        self._event_seq += 1
        gespeichert = replace(event, id=self._event_seq)
        self._events.setdefault(event.task_id, []).append(gespeichert)
        return gespeichert

    # -- Reservation ---------------------------------------------------
    def claim_next(self, agent: str, now: datetime) -> Task | None:
        with self._lock:
            kandidaten = [
                task
                for task in self._tasks.values()
                if task.status in (TaskStatus.QUEUED, TaskStatus.RETRY_PENDING)
            ]
            kandidaten.sort(key=lambda task: (-task.priority, task.created_at))
            for task in kandidaten:
                if not self._dependencies_erfuellt(task.id):
                    continue
                alt = task.status
                # Eine bereits gewählte Agentenzuordnung bleibt erhalten; nur
                # ohne Zuordnung wird der reservierende Worker eingetragen.
                task = replace(
                    task,
                    status=TaskStatus.ASSIGNED,
                    assignee=task.assignee or agent,
                    updated_at=now,
                )
                self._tasks[task.id] = task
                self._store_event(
                    TaskEvent(
                        task_id=task.id,
                        event_type="status_change",
                        from_status=alt.value,
                        to_status=TaskStatus.ASSIGNED.value,
                        actor=agent,
                        detail="claimed",
                        created_at=now,
                    )
                )
                return task
            return None

    def _dependencies_erfuellt(self, task_id: str) -> bool:
        for dep_id in self._deps.get(task_id, set()):
            dep = self._tasks.get(dep_id)
            if dep is None or dep.status is not TaskStatus.COMPLETED:
                return False
        return True


def new_task_id() -> str:
    """Eindeutige Aufgaben-ID (UUID4 als Text, passend zur UUID-Spalte)."""
    return str(uuid.uuid4())
