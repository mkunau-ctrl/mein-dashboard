"""Aufgaben-Dispatcher: wählt den Agenten nach ``task.assignee`` (E13, T1).

Der Dispatcher ist der ``AgentRunner`` der Worker-Schleife. Er entscheidet
**vor** jedem Aufruf, welcher Agent die Aufgabe bearbeitet:

* ``developer`` und ``agent:developer`` sind gleichwertig.
* Unbekannte oder leere Zuordnungen schlagen kontrolliert fehl; es gibt
  keinen Standard-Agenten im Hintergrund.
* Der Monitor-Agent arbeitet deterministisch und ruft nie ein Modell auf.
* Eine Ausnahme im Agenten wird zum Fehlergebnis, die Schleife läuft weiter.
* Überschreitet die geschätzte Obergrenze je Aufgabe die Einstellung
  ``AURORA_TASK_MAX_COST_EUR``, wird der Agent nicht aufgerufen; das Ergebnis
  ist ``blocked`` mit Grund ``COST_LIMIT``.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any, Protocol

from core.logging import redact
from core.main import AgentOutcome
from core.repository import Task

AGENT_PREFIX = "agent:"
MODEL_FREE_AGENTS = frozenset({"monitor"})
DEFAULT_TASK_MAX_COST_EUR = 0.50

_log = logging.getLogger("aurora.dispatcher")


class AgentLike(Protocol):
    """Mindestens ein Agent mit ``run(task) -> AgentOutcome``."""

    def run(self, task: Task) -> Any: ...


def normalize_assignee(assignee: str | None) -> str | None:
    """Agentenname ohne ``agent:``-Präfix und ohne Leerraum (oder ``None``)."""
    if not isinstance(assignee, str):
        return None
    text = assignee.strip()
    if text.lower().startswith(AGENT_PREFIX):
        text = text[len(AGENT_PREFIX) :].strip()
    return text or None


def _als_outcome(ergebnis: Any) -> AgentOutcome:
    """``AgentResult`` per ``to_outcome``; ein ``AgentOutcome`` bleibt unverändert."""
    if isinstance(ergebnis, AgentOutcome):
        return ergebnis
    wandeln = getattr(ergebnis, "to_outcome", None)
    if callable(wandeln):
        return wandeln()
    return AgentOutcome(
        success=False,
        detail="Agent lieferte kein gültiges Ergebnis",
    )


class AgentDispatcher:
    """Führt genau eine reservierte Aufgabe mit dem zugeordneten Agenten aus."""

    def __init__(
        self,
        agents: Mapping[str, AgentLike],
        *,
        model_free: frozenset[str] = MODEL_FREE_AGENTS,
        max_task_cost_eur: float | None = DEFAULT_TASK_MAX_COST_EUR,
        estimate_cost: Any = None,
        chain: Any = None,
    ) -> None:
        self._agents: dict[str, AgentLike] = {}
        for name, agent in agents.items():
            schluessel = normalize_assignee(name)
            if schluessel is None:
                raise ValueError("Agentenname darf nicht leer sein")
            self._agents[schluessel] = agent
        if max_task_cost_eur is not None and max_task_cost_eur < 0:
            raise ValueError("max_task_cost_eur darf nicht negativ sein")
        self._model_free = frozenset(model_free)
        self._max_task_cost_eur = max_task_cost_eur
        self._estimate_cost = estimate_cost
        self._chain = chain

    @property
    def agents(self) -> tuple[str, ...]:
        return tuple(sorted(self._agents))

    def attach_chain(self, chain: Any) -> None:
        """Hängt die E14-Kette ein (nach dem Bau wegen Zyklus run_agent)."""
        self._chain = chain

    # -- AgentRunner ---------------------------------------------------
    def run(self, task: Task) -> AgentOutcome:
        """Führt die Aufgabe aus; die Kette darf Plan und Ergebnisse verwalten."""
        if self._chain is not None:
            return self._chain.run(task)
        return self.run_agent(task)

    def run_agent(self, task: Task) -> AgentOutcome:
        """Wählt den Agenten, führt ihn aus und meldet ein ``AgentOutcome``."""
        name = normalize_assignee(task.assignee)
        if name is None:
            return AgentOutcome(
                success=False,
                detail="Kein Agent zugewiesen (assignee fehlt)",
            )
        agent = self._agents.get(name)
        if agent is None:
            return AgentOutcome(
                success=False,
                detail=redact(f"Unbekannter Agent: {name!r}"),
            )

        if name not in self._model_free:
            sperre = self._kosten_sperre(task)
            if sperre is not None:
                return sperre

        try:
            ergebnis = agent.run(task)
        except Exception as fehler:  # noqa: BLE001 – Dienst darf nicht sterben
            _log.warning("Agent %s gescheitert: %s", name, type(fehler).__name__)
            return AgentOutcome(
                success=False,
                detail=f"Agentenfehler: {type(fehler).__name__}",
            )
        return _als_outcome(ergebnis)

    # -- Kosten --------------------------------------------------------
    def _kosten_sperre(self, task: Task) -> AgentOutcome | None:
        """Blockiert, wenn die Schätzung die harte Obergrenze überschreitet."""
        if self._estimate_cost is None or self._max_task_cost_eur is None:
            return None
        try:
            geschaetzt = self._estimate_cost(task)
        except Exception as fehler:  # noqa: BLE001 – ohne Schätzung kein Aufruf
            # Kostenschutz geht vor: nicht schätzbare Aufgaben werden gesperrt.
            _log.warning("Kostenschätzung gescheitert: %s", type(fehler).__name__)
            geschaetzt = None
        if geschaetzt is None:
            return AgentOutcome(
                success=False,
                blocked=True,
                detail="COST_LIMIT: Kostenschätzung nicht möglich",
            )
        if float(geschaetzt) > self._max_task_cost_eur:
            return AgentOutcome(
                success=False,
                blocked=True,
                detail=(
                    "COST_LIMIT: Schätzung "
                    f"{float(geschaetzt):.2f} EUR über Grenze "
                    f"{self._max_task_cost_eur:.2f} EUR"
                ),
            )
        return None


__all__ = [
    "AgentDispatcher",
    "AgentLike",
    "DEFAULT_TASK_MAX_COST_EUR",
    "MODEL_FREE_AGENTS",
    "normalize_assignee",
]
