"""Deterministische Zuordnung von Vorlagenstufen zu Rollen (E7)."""

from __future__ import annotations

from core.repository import Task

STUFE_ZU_ROLLE = {
    "analyse": "research",
    "sammeln": "research",
    "zusammenfassen": "research",
    "umsetzung": "developer",
    "pruefung": "qa",
}


class UnknownStepError(ValueError):
    """Die Aufgabe stammt aus keiner bekannten Vorlagenstufe."""


def step_from_task(task: Task) -> str:
    """Liest die Stufe aus dem Idempotency Key (``…:umsetzung``)."""
    schluessel = task.idempotency_key or ""
    if ":" not in schluessel:
        raise UnknownStepError(f"Aufgabe {task.id} hat keine Vorlagenstufe")
    return schluessel.rsplit(":", 1)[-1]


def role_for_task(task: Task) -> str:
    """Wählt die Rolle deterministisch aus der Vorlagenstufe."""
    stufe = step_from_task(task)
    rolle = STUFE_ZU_ROLLE.get(stufe)
    if rolle is None:
        raise UnknownStepError(f"Unbekannte Stufe: {stufe!r}")
    return rolle


def agent_identity_for_task(task: Task) -> str:
    return f"agent:{role_for_task(task)}"
