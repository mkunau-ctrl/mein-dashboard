"""CEO-Agent: Ziele, Prioritäten und Übergabe an den Orchestrator (E7)."""

from __future__ import annotations

from dataclasses import replace

from agents.base import AgentResult, BaseAgent, ProductionChangeDenied
from agents.ceo.tools import request_right_change, require_no_change
from core.permission_manager import PermissionDenied, PermissionManager
from core.repository import Task


class CEOAgent(BaseAgent):
    """Der CEO darf planen und zusammenfassen, aber nichts verändern."""

    def require_no_change(self, action: str) -> None:
        """Technische Sperre gegen Produktions- und Rechtsänderungen."""
        try:
            require_no_change(action)
        except PermissionDenied as fehler:
            raise ProductionChangeDenied(str(fehler)) from fehler

    def request_right_change(self, *, kind: str, target_agent: str | None = None) -> None:
        """Rechts- oder Budgetänderung: wird für Agenten immer abgelehnt."""
        permissions: PermissionManager | None = self.permissions
        if permissions is None:
            raise ProductionChangeDenied(
                "Ohne geladene Rechte ist keine Änderung möglich"
            )
        request_right_change(
            permissions,
            actor=self.identity,
            kind=kind,
            target_agent=target_agent or self.name,
        )

    def _ergebnis_anreichern(self, ergebnis: AgentResult, task: Task) -> AgentResult:
        if not ergebnis.success:
            return ergebnis
        return replace(
            ergebnis,
            data={**ergebnis.data, "ziel": task.input_text.strip()},
        )
