"""Speicher für Berechtigungsregeln (Etappe E4, T1).

Die Tabelle ``permissions`` hält dynamische Ausnahmen zur YAML-Grundregel:
je Agent, Aktionsklasse und Ressource (``*`` = alle Ressourcen). Die
In-Memory-Variante ist threadsicher; die Postgres-Variante steht in
``core/postgres_permission_repository.py`` und erfüllt denselben Vertrag.
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class PermissionRule:
    agent_name: str
    action_class: str
    resource: str
    allowed: bool = True
    id: str | None = None
    created_at: datetime | None = None


@runtime_checkable
class PermissionRepository(Protocol):
    def set_rule(self, rule: PermissionRule, *, now: datetime) -> PermissionRule:
        """Legt eine Regel an oder überschreibt sie (Upsert)."""

    def get_rule(self, agent_name: str, action_class: str, resource: str) -> PermissionRule | None: ...

    def list_rules(self, agent_name: str | None = None) -> list[PermissionRule]: ...

    def delete_rule(self, agent_name: str, action_class: str, resource: str) -> bool: ...


def _validate(rule: PermissionRule) -> None:
    for feld, wert in (
        ("agent_name", rule.agent_name),
        ("action_class", rule.action_class),
        ("resource", rule.resource),
    ):
        if not isinstance(wert, str) or not wert.strip():
            raise ValueError(f"{feld} darf nicht leer sein")
    if not isinstance(rule.allowed, bool):
        raise ValueError("allowed muss ein bool sein")


class InMemoryPermissionRepository:
    """Threadsichere In-Memory-Variante (Tests, kleine Läufe)."""

    def __init__(self) -> None:
        self._regeln: dict[tuple[str, str, str], PermissionRule] = {}
        self._lock = threading.RLock()

    def set_rule(self, rule: PermissionRule, *, now: datetime) -> PermissionRule:
        _validate(rule)
        schluessel = (rule.agent_name, rule.action_class, rule.resource)
        with self._lock:
            vorhanden = self._regeln.get(schluessel)
            gespeichert = replace(
                rule,
                id=vorhanden.id if vorhanden and vorhanden.id else str(uuid.uuid4()),
                created_at=(
                    vorhanden.created_at
                    if vorhanden and vorhanden.created_at is not None
                    else now
                ),
            )
            self._regeln[schluessel] = gespeichert
            return gespeichert

    def get_rule(
        self, agent_name: str, action_class: str, resource: str
    ) -> PermissionRule | None:
        with self._lock:
            return self._regeln.get((agent_name, action_class, resource))

    def list_rules(self, agent_name: str | None = None) -> list[PermissionRule]:
        with self._lock:
            regeln = list(self._regeln.values())
        if agent_name is not None:
            regeln = [regel for regel in regeln if regel.agent_name == agent_name]
        return sorted(
            regeln,
            key=lambda regel: (regel.agent_name, regel.action_class, regel.resource),
        )

    def delete_rule(self, agent_name: str, action_class: str, resource: str) -> bool:
        with self._lock:
            return self._regeln.pop((agent_name, action_class, resource), None) is not None
