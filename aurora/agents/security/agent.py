"""Security-Agent: ergänzende Gutachten, der Core entscheidet (E8).

Sicherheitsgrenzen werden technisch im Core erzwungen. ``einschaetzen`` ist
nur ein Hinweis; ``durchsetzen`` ruft ausschließlich den
``PermissionManager`` auf. Ein zustimmendes Gutachten kann eine Core-Sperre
nie aufheben.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from agents.base import AgentRuleViolation, BaseAgent
from agents.security.tools import audit_funde, pfad_funde, secret_funde
from core.permission_manager import ActionClass
from core.repository import Task


@dataclass(frozen=True, slots=True)
class SecurityVerdict:
    """Unverbindliches Sicherheitsgutachten (keine Freigabe)."""

    erlaubt: bool
    findings: tuple[str, ...] = ()
    aktion: str = ""

    @property
    def hinweis(self) -> str:
        return "Gutachten ersetzt keine Core-Prüfung"


class SecurityAgent(BaseAgent):
    """Analysiert Risiken, ersetzt aber niemals die technische Grenze."""

    def einschaetzen(
        self,
        *,
        aktion: str,
        resource: str | None = None,
        text: str = "",
        audit_ereignisse: Sequence[Mapping[str, object]] = (),
    ) -> SecurityVerdict:
        """Bewertet eine Aktion ergänzend – ohne Rechte zu erteilen."""
        funde: list[str] = list(secret_funde(text))
        if resource is not None:
            funde.extend(pfad_funde(resource))
        funde.extend(audit_funde(audit_ereignisse))
        return SecurityVerdict(
            erlaubt=not funde,
            findings=tuple(funde),
            aktion=str(aktion),
        )

    def durchsetzen(
        self,
        identity: str,
        action: ActionClass | str,
        *,
        resource: str | None = None,
        tool: str | None = None,
    ):
        """Fragt **nur** den Core; das eigene Gutachten wird nicht befragt."""
        if self.permissions is None:
            raise AgentRuleViolation("Für den Security-Agenten sind keine Rechte geladen")
        return self.permissions.check(
            identity, action, resource=resource, tool=tool
        )

    def _pruefe_aufgabe(self, task: Task) -> None:
        # Sicherheitsprüfungen sind ergänzend; sie blockieren keinen Leselauf.
        return None
