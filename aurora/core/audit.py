"""Unveränderliches Audit-Protokoll (Etappe E4, T3).

Jedes sicherheitsrelevante Ereignis wird mit Akteur, Aktion, Ziel, Ergebnis
und Zeit angehängt. Es gibt bewusst **keine** Änderungs- oder Löschwege in
der Schnittstelle; Migration 003 verbietet UPDATE/DELETE zusätzlich in der
Datenbank. Alle Textwerte laufen durch die Redaction aus Etappe E1.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

from core.logging import redact, redact_value


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class AuditEvent:
    """Ein Audit-Eintrag (Tabelle ``audit_logs``)."""

    actor: str
    action: str
    target: str | None = None
    result: str | None = None
    detail: dict[str, Any] | None = None
    created_at: datetime = field(default_factory=utc_now)
    id: int | None = None


@runtime_checkable
class AuditStore(Protocol):
    def append(self, event: AuditEvent) -> AuditEvent:
        """Hängt ein Ereignis an; eine Änderung ist nicht vorgesehen."""

    def list_events(self, *, limit: int = 100, actor: str | None = None) -> list[AuditEvent]:
        """Liefert die neuesten Ereignisse zuerst."""


class InMemoryAuditStore:
    """Threadsichere, nur anhängende In-Memory-Variante (Tests)."""

    def __init__(self) -> None:
        self._ereignisse: list[AuditEvent] = []
        self._naechste_id = 1
        self._lock = threading.RLock()

    def append(self, event: AuditEvent) -> AuditEvent:
        if not event.actor or not event.action:
            raise ValueError("actor und action dürfen nicht leer sein")
        with self._lock:
            gespeichert = event if event.id is not None else _mit_id(
                event, self._naechste_id
            )
            self._naechste_id = max(self._naechste_id, int(gespeichert.id or 0)) + 1
            self._ereignisse.append(gespeichert)
            return gespeichert

    def list_events(self, *, limit: int = 100, actor: str | None = None) -> list[AuditEvent]:
        if limit <= 0:
            raise ValueError("limit muss positiv sein")
        with self._lock:
            ereignisse = list(self._ereignisse)
        if actor is not None:
            ereignisse = [event for event in ereignisse if event.actor == actor]
        ereignisse.sort(key=lambda event: (event.created_at, event.id or 0), reverse=True)
        return ereignisse[:limit]


def _mit_id(event: AuditEvent, neue_id: int) -> AuditEvent:
    from dataclasses import replace

    return replace(event, id=neue_id)


class AuditLogger:
    """Schreibt redigierte Audit-Ereignisse in einen Store."""

    def __init__(self, store: AuditStore) -> None:
        self._store = store

    def record(
        self,
        actor: str,
        action: str,
        *,
        target: str | None = None,
        result: str | None = None,
        detail: dict[str, Any] | None = None,
        now: datetime | None = None,
    ) -> AuditEvent:
        ereignis = AuditEvent(
            actor=redact(actor),
            action=redact(action),
            target=redact(target) if target is not None else None,
            result=redact(result) if result is not None else None,
            detail=redact_value(detail) if detail is not None else None,
            created_at=now or utc_now(),
        )
        return self._store.append(ereignis)
