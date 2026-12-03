"""Statusmodell für Aufgaben (Etappe E2, T2).

Die Statuswerte entsprechen Master-Prompt Abschnitt 7. Erlaubte Übergänge
stehen hier zentral, damit jeder Schreibpfad dieselbe Prüfung nutzt.
"""

from __future__ import annotations

from collections.abc import Mapping
from enum import StrEnum
from types import MappingProxyType


class TaskStatus(StrEnum):
    """Lebenszyklus einer Aufgabe."""

    CREATED = "CREATED"
    QUEUED = "QUEUED"
    ASSIGNED = "ASSIGNED"
    RUNNING = "RUNNING"
    REVIEW = "REVIEW"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    RETRY_PENDING = "RETRY_PENDING"
    BLOCKED = "BLOCKED"
    CANCELLED = "CANCELLED"


class InvalidTransitionError(ValueError):
    """Ein Zustandswechsel ist laut Statusmodell nicht erlaubt."""


# Nur hier werden Übergänge definiert. Endzustände sind COMPLETED und
# CANCELLED; FAILED hat ausdrücklich genau einen Ausgang (Retry).
_TRANSITIONS: Mapping[TaskStatus, frozenset[TaskStatus]] = MappingProxyType(
    {
        TaskStatus.CREATED: frozenset({TaskStatus.QUEUED, TaskStatus.CANCELLED}),
        TaskStatus.QUEUED: frozenset(
            {TaskStatus.ASSIGNED, TaskStatus.BLOCKED, TaskStatus.CANCELLED}
        ),
        # ASSIGNED darf auch direkt enden (kurze Aufgabe ohne eigenen RUNNING-
        # Schritt) bzw. in den Retry gehen, wenn der Agent sofort scheitert.
        TaskStatus.ASSIGNED: frozenset(
            {
                TaskStatus.RUNNING,
                TaskStatus.COMPLETED,
                TaskStatus.FAILED,
                TaskStatus.RETRY_PENDING,
                TaskStatus.BLOCKED,
                TaskStatus.CANCELLED,
            }
        ),
        # RUNNING -> RETRY_PENDING ist der Weg der Recovery (Zeitlimit oder
        # sauberes Herunterfahren), ohne die Aufgabe als Fehlversuch zu zählen.
        TaskStatus.RUNNING: frozenset(
            {
                TaskStatus.REVIEW,
                TaskStatus.RETRY_PENDING,
                TaskStatus.FAILED,
                TaskStatus.BLOCKED,
                TaskStatus.CANCELLED,
            }
        ),
        TaskStatus.REVIEW: frozenset(
            {TaskStatus.COMPLETED, TaskStatus.RUNNING, TaskStatus.FAILED}
        ),
        TaskStatus.COMPLETED: frozenset(),
        TaskStatus.FAILED: frozenset({TaskStatus.RETRY_PENDING}),
        TaskStatus.RETRY_PENDING: frozenset(
            {TaskStatus.ASSIGNED, TaskStatus.FAILED, TaskStatus.CANCELLED}
        ),
        TaskStatus.BLOCKED: frozenset({TaskStatus.QUEUED, TaskStatus.CANCELLED}),
        TaskStatus.CANCELLED: frozenset(),
    }
)

_TERMINAL = frozenset({TaskStatus.COMPLETED, TaskStatus.CANCELLED})


def _coerce(status: TaskStatus | str) -> TaskStatus:
    """Wandelt Text in ``TaskStatus``; unbekannte Werte lösen ``ValueError`` aus."""
    if isinstance(status, TaskStatus):
        return status
    try:
        return TaskStatus(status)
    except ValueError as exc:
        raise ValueError(f"Unbekannter Status: {status!r}") from exc


def allowed_transitions(status: TaskStatus | str) -> frozenset[TaskStatus]:
    """Erlaubte Folgezustände eines Status."""
    return _TRANSITIONS[_coerce(status)]


def can_transition(
    from_status: TaskStatus | str, to_status: TaskStatus | str
) -> bool:
    """``True``, wenn der Wechsel laut Statusmodell erlaubt ist."""
    return _coerce(to_status) in _TRANSITIONS[_coerce(from_status)]


def is_terminal(status: TaskStatus | str) -> bool:
    """``True`` für harte Endzustände ohne jeden Ausgang."""
    return _coerce(status) in _TERMINAL


def require_transition(
    from_status: TaskStatus | str, to_status: TaskStatus | str
) -> None:
    """Wirft ``InvalidTransitionError``, wenn der Wechsel verboten ist."""
    if not can_transition(from_status, to_status):
        raise InvalidTransitionError(
            f"Übergang {_coerce(from_status).value} -> {_coerce(to_status).value} "
            "ist nicht erlaubt"
        )
