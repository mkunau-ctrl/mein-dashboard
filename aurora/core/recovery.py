"""Recovery und Aufgabenlimits (Etappe E6, T2).

- Hängende ``RUNNING``-Aufgaben werden nach dem Zeitlimit als Fehlversuch
  gezählt (``RETRY_PENDING``, nach erschöpften Retries ``FAILED``).
- Aufgaben mit erschöpftem Retry-, Token- oder Kostenlimit werden beendet.
- Beim Herunterfahren werden ``RUNNING``/``ASSIGNED`` sicher in die
  Warteschlange zurückgestellt, ohne einen Retry zu zählen.

Der Token-Zähler lebt im Prozess (die Tabelle ``tasks`` hat kein Token-Feld);
nach einem Neustart beginnt er bei null. Zeit und Kosten stehen dauerhaft in
Aufgabe und Ereignissen.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from core.repository import Task, TaskRepository, utc_now
from core.states import TaskStatus
from core.task_manager import TaskManager


class LimitKind(StrEnum):
    """Art einer Limitverletzung."""

    TIME = "time"
    TOKENS = "tokens"
    RETRY = "retry"
    COST = "cost"


@dataclass(frozen=True, slots=True)
class TaskLimits:
    """Obergrenzen je Aufgabe."""

    time_limit_s: float = 1800.0
    max_tokens: int = 200_000
    max_cost_eur: float = 0.50

    def __post_init__(self) -> None:
        if self.time_limit_s <= 0:
            raise ValueError("Zeitlimit muss positiv sein")
        if self.max_tokens <= 0:
            raise ValueError("Tokenlimit muss positiv sein")
        if self.max_cost_eur <= 0:
            raise ValueError("Kostenlimit muss positiv sein")


@dataclass(frozen=True, slots=True)
class LimitBreach:
    """Eine erkannte Limitverletzung."""

    kind: LimitKind
    detail: str


class RecoveryManager:
    """Prüft Aufgabenlimits und räumt hängende Aufgaben auf."""

    def __init__(
        self,
        repository: TaskRepository,
        task_manager: TaskManager,
        *,
        limits: TaskLimits | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._repo = repository
        self._tasks = task_manager
        self._limits = limits or TaskLimits()
        self._clock = clock
        self._tokens: dict[str, int] = {}

    # -- Zähler --------------------------------------------------------
    def record_tokens(self, task_id: str, tokens: int) -> None:
        """Addiert verbrauchte Token (nur im Prozess, siehe Modul-Doku)."""
        if tokens < 0:
            raise ValueError("Token dürfen nicht negativ sein")
        self._tokens[task_id] = self._tokens.get(task_id, 0) + tokens

    def tokens_used(self, task_id: str) -> int:
        return self._tokens.get(task_id, 0)

    # -- Prüfung -------------------------------------------------------
    def running_since(self, task_id: str) -> datetime | None:
        """Zeitpunkt des letzten Wechsels nach ``RUNNING`` (aus den Ereignissen)."""
        for event in reversed(self._repo.list_events(task_id)):
            if event.to_status == TaskStatus.RUNNING.value:
                return event.created_at
        return None

    def check(
        self,
        task: Task,
        *,
        now: datetime | None = None,
        tokens: int | None = None,
    ) -> LimitBreach | None:
        """Liefert die erste verletzte Grenze oder ``None``."""
        verbraucht = self.tokens_used(task.id) if tokens is None else tokens
        if verbraucht > self._limits.max_tokens:
            return LimitBreach(
                LimitKind.TOKENS,
                f"{verbraucht} Token überschreiten {self._limits.max_tokens}",
            )
        if task.cost_eur > self._limits.max_cost_eur:
            return LimitBreach(
                LimitKind.COST,
                f"{task.cost_eur:.4f} EUR überschreiten {self._limits.max_cost_eur:.4f} EUR",
            )
        if task.retry_count > task.max_retries:
            return LimitBreach(
                LimitKind.RETRY,
                f"{task.retry_count} Versuche überschreiten {task.max_retries}",
            )
        if task.status is TaskStatus.RUNNING:
            seit = self.running_since(task.id)
            jetzt = now if now is not None else self._clock()
            if seit is not None and (jetzt - seit).total_seconds() > self._limits.time_limit_s:
                return LimitBreach(
                    LimitKind.TIME,
                    f"läuft länger als {self._limits.time_limit_s:.0f} s",
                )
        return None

    # -- Durchsetzen ---------------------------------------------------
    def recover_stuck(self, now: datetime | None = None) -> list[Task]:
        """Zählt hängende Aufgaben als Fehlversuch bzw. beendet sie endgültig."""
        jetzt = now if now is not None else self._clock()
        geaendert: list[Task] = []
        for task in self._repo.list_tasks():
            if task.status not in (TaskStatus.RUNNING, TaskStatus.RETRY_PENDING):
                continue
            breach = self.check(task, now=jetzt)
            if breach is None:
                continue
            geaendert.append(
                self._tasks.fail(
                    task.id,
                    reason=f"Limit {breach.kind.value}: {breach.detail}",
                    actor="recovery",
                )
            )
        return geaendert

    def enforce(self, task_id: str, *, now: datetime | None = None) -> Task | None:
        """Prüft eine einzelne Aufgabe und beendet sie bei Limitverletzung."""
        task = self._repo.get_task(task_id)
        if task is None:
            raise KeyError(f"Unbekannte Aufgabe: {task_id}")
        breach = self.check(task, now=now)
        if breach is None:
            return None
        return self._tasks.fail(
            task_id,
            reason=f"Limit {breach.kind.value}: {breach.detail}",
            actor="recovery",
        )

    def mark_shutdown(self, now: datetime | None = None) -> list[Task]:
        """Stellt laufende und reservierte Aufgaben sicher zurück."""
        jetzt = now if now is not None else self._clock()
        geaendert: list[Task] = []
        for task in self._repo.list_tasks():
            if task.status not in (TaskStatus.RUNNING, TaskStatus.ASSIGNED):
                continue
            geaendert.append(
                self._tasks.retry_pending(
                    task.id, reason="shutdown", actor="recovery", now=jetzt
                )
            )
        return geaendert
