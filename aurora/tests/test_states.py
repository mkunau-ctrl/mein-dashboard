"""Statusmodell und Übergänge (Etappe E2, T2)."""

import pytest

from core.states import (
    InvalidTransitionError,
    TaskStatus,
    allowed_transitions,
    can_transition,
    is_terminal,
)

ALLE_STATUS = [
    "CREATED",
    "QUEUED",
    "ASSIGNED",
    "RUNNING",
    "REVIEW",
    "COMPLETED",
    "FAILED",
    "RETRY_PENDING",
    "BLOCKED",
    "CANCELLED",
]

ERLAUBT = [
    (TaskStatus.CREATED, TaskStatus.QUEUED),
    (TaskStatus.CREATED, TaskStatus.CANCELLED),
    (TaskStatus.QUEUED, TaskStatus.ASSIGNED),
    (TaskStatus.QUEUED, TaskStatus.BLOCKED),
    (TaskStatus.QUEUED, TaskStatus.CANCELLED),
    (TaskStatus.ASSIGNED, TaskStatus.RUNNING),
    (TaskStatus.ASSIGNED, TaskStatus.COMPLETED),
    (TaskStatus.ASSIGNED, TaskStatus.FAILED),
    (TaskStatus.ASSIGNED, TaskStatus.RETRY_PENDING),
    (TaskStatus.RUNNING, TaskStatus.REVIEW),
    (TaskStatus.RUNNING, TaskStatus.RETRY_PENDING),
    (TaskStatus.RUNNING, TaskStatus.FAILED),
    (TaskStatus.RUNNING, TaskStatus.BLOCKED),
    (TaskStatus.RUNNING, TaskStatus.CANCELLED),
    (TaskStatus.REVIEW, TaskStatus.COMPLETED),
    (TaskStatus.REVIEW, TaskStatus.RUNNING),
    (TaskStatus.REVIEW, TaskStatus.FAILED),
    (TaskStatus.FAILED, TaskStatus.RETRY_PENDING),
    (TaskStatus.RETRY_PENDING, TaskStatus.ASSIGNED),
    (TaskStatus.RETRY_PENDING, TaskStatus.FAILED),
    (TaskStatus.RETRY_PENDING, TaskStatus.CANCELLED),
    (TaskStatus.BLOCKED, TaskStatus.QUEUED),
    (TaskStatus.BLOCKED, TaskStatus.CANCELLED),
]

VERBOTEN = [
    (TaskStatus.CREATED, TaskStatus.RUNNING),
    (TaskStatus.QUEUED, TaskStatus.COMPLETED),
    (TaskStatus.COMPLETED, TaskStatus.QUEUED),
    (TaskStatus.COMPLETED, TaskStatus.FAILED),
    (TaskStatus.CANCELLED, TaskStatus.QUEUED),
    (TaskStatus.FAILED, TaskStatus.QUEUED),
    (TaskStatus.FAILED, TaskStatus.COMPLETED),
    (TaskStatus.RUNNING, TaskStatus.COMPLETED),
]


def test_alle_status_werte_vorhanden() -> None:
    assert [status.value for status in TaskStatus] == ALLE_STATUS


@pytest.mark.parametrize(("von", "nach"), ERLAUBT)
def test_erlaubte_uebergaenge(von: TaskStatus, nach: TaskStatus) -> None:
    assert can_transition(von, nach)


@pytest.mark.parametrize(("von", "nach"), VERBOTEN)
def test_verbotene_uebergaenge(von: TaskStatus, nach: TaskStatus) -> None:
    assert not can_transition(von, nach)


def test_endzustaende_ohne_ausgaenge_ausser_retry() -> None:
    for status in (TaskStatus.COMPLETED, TaskStatus.CANCELLED):
        assert allowed_transitions(status) == frozenset()
        assert is_terminal(status)
    # FAILED ist kein harter Endzustand: nur der Retry ist ausdrücklich erlaubt.
    assert allowed_transitions(TaskStatus.FAILED) == frozenset({TaskStatus.RETRY_PENDING})
    assert not is_terminal(TaskStatus.FAILED)


def test_unbekannter_status_wird_abgelehnt() -> None:
    with pytest.raises(ValueError):
        can_transition("GIBT_ES_NICHT", TaskStatus.QUEUED)  # type: ignore[arg-type]


def test_fehler_klasse_ist_value_error() -> None:
    assert issubclass(InvalidTransitionError, ValueError)
