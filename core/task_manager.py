"""Fachlogik rund um Aufgaben (Etappe E2, T3).

Der Task-Manager kennt nur das ``TaskRepository``; er prüft Übergänge,
setzt Retry-Zähler und schreibt zu jeder Änderung ein Ereignis.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from dataclasses import replace
from datetime import datetime

from core.repository import Task, TaskEvent, TaskRepository, new_task_id, utc_now
from core.states import TaskStatus, require_transition

EventHook = Callable[[TaskEvent], None]
_log = logging.getLogger(__name__)


class TaskManager:
    """Erzeugt, reserviert und beendet Aufgaben.

    ``on_event`` meldet jedes geschriebene Ereignis zusätzlich im Prozess
    (z. B. an den ``EventBus``); gespeichert wird weiterhin nur einmal.
    """

    def __init__(
        self,
        repository: TaskRepository,
        clock: Callable[[], datetime] = utc_now,
        *,
        on_event: EventHook | None = None,
    ) -> None:
        self._repo = repository
        self._clock = clock
        self._on_event = on_event

    # -- Anlegen -------------------------------------------------------
    def create_task(
        self,
        *,
        creator: str,
        input_text: str,
        success_criteria: str = "",
        priority: int = 0,
        project_id: str | None = None,
        assignee: str | None = None,
        parent_id: str | None = None,
        model_profile: str | None = None,
        task_class: str | None = None,
        max_retries: int = 2,
        idempotency_key: str | None = None,
        depends_on: Sequence[str] = (),
        actor: str = "system",
    ) -> Task:
        """Legt eine Aufgabe an und reiht sie ein.

        Ein zweiter Aufruf mit demselben ``idempotency_key`` liefert dieselbe
        Aufgabe zurück und erzeugt weder Duplikat noch Ereignis.
        """
        if idempotency_key is not None:
            vorhanden = self._repo.find_by_idempotency_key(idempotency_key)
            if vorhanden is not None:
                return vorhanden

        now = self._clock()
        task = Task(
            id=new_task_id(),
            creator=creator,
            input_text=input_text,
            success_criteria=success_criteria,
            project_id=project_id,
            assignee=assignee.strip() if isinstance(assignee, str) and assignee.strip() else None,
            parent_id=parent_id,
            priority=priority,
            status=TaskStatus.CREATED,
            model_profile=model_profile,
            task_class=task_class.strip()
            if isinstance(task_class, str) and task_class.strip()
            else None,
            max_retries=max_retries,
            idempotency_key=idempotency_key,
            created_at=now,
            updated_at=now,
        )
        ereignis = TaskEvent(
            task_id=task.id,
            event_type="created",
            to_status=TaskStatus.CREATED.value,
            actor=creator,
            created_at=now,
        )
        angelegt = self._repo.add_task(task, ereignis)
        # Ein paralleler Aufruf mit gleichem Key kann schneller gewesen sein.
        if angelegt.id != task.id:
            return angelegt
        self._emit(ereignis)

        for dep_id in depends_on:
            self._repo.add_dependency(angelegt.id, dep_id)

        return self._transition(
            angelegt,
            TaskStatus.QUEUED,
            actor=actor,
            detail="automatisch eingereiht",
            now=now,
        )

    # -- Reservation ---------------------------------------------------
    def claim_next(self, agent: str) -> Task | None:
        """Reserviert exklusiv die nächste freie Aufgabe für ``agent``.

        Reihenfolge: Priorität absteigend, danach Alter aufsteigend.
        Aufgaben mit unerledigten Abhängigkeiten werden übersprungen.
        """
        task = self._repo.claim_next(agent, self._clock())
        if task is not None:
            self._emit(
                TaskEvent(
                    task_id=task.id,
                    event_type="status_change",
                    to_status=TaskStatus.ASSIGNED.value,
                    actor=agent,
                    detail="claimed",
                    created_at=task.updated_at,
                )
            )
        return task

    # -- Lauf ----------------------------------------------------------
    def start(self, task_id: str, *, actor: str | None = None) -> Task:
        """Markiert eine reservierte Aufgabe als laufend."""
        task = self._require(task_id)
        return self._transition(
            task,
            TaskStatus.RUNNING,
            actor=actor or task.assignee or "system",
            detail="gestartet",
        )

    def retry_pending(
        self,
        task_id: str,
        *,
        reason: str = "",
        actor: str | None = None,
        now: datetime | None = None,
    ) -> Task:
        """Stellt eine Aufgabe zurück in die Warteschlange, ohne Retry zu zählen."""
        task = self._require(task_id)
        return self._transition(
            task,
            TaskStatus.RETRY_PENDING,
            actor=actor or task.assignee or "system",
            detail=reason or "zurück in die Warteschlange",
            now=now,
        )

    def to_review(self, task_id: str, *, actor: str | None = None) -> Task:
        """Übergibt eine laufende Aufgabe an die Prüfung."""
        task = self._require(task_id)
        return self._transition(
            task,
            TaskStatus.REVIEW,
            actor=actor or task.assignee or "system",
            detail="zur Prüfung",
        )

    def add_cost(
        self, task_id: str, cost_eur: float, *, actor: str | None = None
    ) -> Task:
        """Addiert verbrauchte Kosten und protokolliert sie als Ereignis."""
        if cost_eur < 0:
            raise ValueError("Kosten dürfen nicht negativ sein")
        task = self._require(task_id)
        zeit = self._clock()
        geaendert = replace(
            task, cost_eur=task.cost_eur + cost_eur, updated_at=zeit
        )
        ereignis = TaskEvent(
            task_id=task.id,
            event_type="cost_update",
            actor=actor or task.assignee or "system",
            detail=f"Kosten +{cost_eur:.4f} EUR, gesamt {geaendert.cost_eur:.4f} EUR",
            created_at=zeit,
        )
        gespeichert = self._repo.update_task(geaendert, ereignis)
        self._emit(ereignis)
        return gespeichert

    # -- Abschluss -----------------------------------------------------
    def complete(
        self,
        task_id: str,
        *,
        result_ref: str | None = None,
        actor: str | None = None,
    ) -> Task:
        task = self._require(task_id)
        if result_ref is not None:
            task = replace(task, result_ref=result_ref)
        return self._transition(
            task,
            TaskStatus.COMPLETED,
            actor=actor or task.assignee or "system",
            detail="abgeschlossen",
        )

    def fail(
        self,
        task_id: str,
        *,
        reason: str,
        actor: str | None = None,
    ) -> Task:
        """Zählt einen Fehlversuch; bis ``max_retries`` geht es nach
        ``RETRY_PENDING``, danach endgültig nach ``FAILED``."""
        task = self._require(task_id)
        neuer_stand = replace(task, retry_count=task.retry_count + 1)
        ziel = (
            TaskStatus.FAILED
            if neuer_stand.retry_count > task.max_retries
            else TaskStatus.RETRY_PENDING
        )
        return self._transition(
            neuer_stand,
            ziel,
            actor=actor or task.assignee or "system",
            detail=reason,
        )

    def fail_final(
        self, task_id: str, *, reason: str, actor: str | None = None
    ) -> Task:
        """Beendet eine Aufgabe sofort endgültig als ``FAILED`` (ohne Retry).

        Für Kettenfehler: die Elternaufgabe ist fachlich gescheitert, ein
        erneuter Orchestratorlauf würde denselben Plan nur wiederholen.
        """
        task = self._require(task_id)
        return self._transition(
            task,
            TaskStatus.FAILED,
            actor=actor or task.assignee or "system",
            detail=reason,
        )

    def block(self, task_id: str, *, reason: str, actor: str | None = None) -> Task:
        task = self._require(task_id)
        return self._transition(
            task,
            TaskStatus.BLOCKED,
            actor=actor or task.assignee or "system",
            detail=reason,
        )

    def cancel(self, task_id: str, *, reason: str = "", actor: str | None = None) -> Task:
        task = self._require(task_id)
        return self._transition(
            task,
            TaskStatus.CANCELLED,
            actor=actor or "system",
            detail=reason or None,
        )

    # -- intern --------------------------------------------------------
    def _require(self, task_id: str) -> Task:
        task = self._repo.get_task(task_id)
        if task is None:
            raise KeyError(f"Unbekannte Aufgabe: {task_id}")
        return task

    def _transition(
        self,
        task: Task,
        ziel: TaskStatus,
        *,
        actor: str,
        detail: str | None = None,
        now: datetime | None = None,
    ) -> Task:
        require_transition(task.status, ziel)
        zeit = now or self._clock()
        geaendert = replace(task, status=ziel, updated_at=zeit)
        ereignis = TaskEvent(
            task_id=task.id,
            event_type="status_change",
            from_status=task.status.value,
            to_status=ziel.value,
            actor=actor,
            detail=detail,
            created_at=zeit,
        )
        gespeichert = self._repo.update_task(geaendert, ereignis)
        self._emit(ereignis)
        return gespeichert

    def _emit(self, event: TaskEvent) -> None:
        """Meldet ein bereits gespeichertes Ereignis; Fehler bleiben lokal."""
        if self._on_event is None:
            return
        try:
            self._on_event(event)
        except Exception as exc:  # noqa: BLE001 – Haken darf den Task nicht kippen
            _log.warning("Ereignis-Haken gescheitert: %s", type(exc).__name__)
