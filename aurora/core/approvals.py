"""Freigabeanfragen und Entscheidungen (Etappe E4, T2).

Regeln:

* Agenten dürfen Anfragen stellen, aber **nie** entscheiden.
* Nur ``user:``-Identitäten entscheiden; die Identität wird technisch geprüft.
* Freigaben laufen ab (Standard 24 Stunden) und gelten danach nie mehr.
* Jede Freigabe ist genau einmal entscheidbar.

Die In-Memory-Implementierung dient Tests und kleinen Läufen; die
Postgres-Variante steht in ``core/postgres_approval_repository.py``.
"""

from __future__ import annotations

import threading
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Protocol, runtime_checkable

from core.identity import is_agent, is_user


def utc_now() -> datetime:
    return datetime.now(UTC)


class ApprovalStatus(StrEnum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    DENIED = "DENIED"
    EXPIRED = "EXPIRED"


class ApprovalError(Exception):
    """Oberklasse aller Freigabefehler."""


class ApprovalNotAllowedError(ApprovalError):
    """Identität darf diese Freigabe nicht stellen oder entscheiden."""


class ApprovalExpiredError(ApprovalError):
    """Freigabe ist abgelaufen."""


@dataclass(frozen=True, slots=True)
class Approval:
    """Eine Freigabeanfrage (Tabelle ``approvals``)."""

    id: str
    requested_by: str
    action_class: str
    status: ApprovalStatus = ApprovalStatus.PENDING
    task_id: str | None = None
    decided_by: str | None = None
    decision_reason: str | None = None
    expires_at: datetime | None = None
    decided_at: datetime | None = None
    created_at: datetime = field(default_factory=utc_now)


@runtime_checkable
class ApprovalRepository(Protocol):
    def add(self, approval: Approval) -> Approval: ...

    def get(self, approval_id: str) -> Approval | None: ...

    def update(self, approval: Approval) -> Approval: ...

    def list_approvals(
        self,
        *,
        status: ApprovalStatus | None = None,
        task_id: str | None = None,
    ) -> list[Approval]: ...


class InMemoryApprovalRepository:
    """Threadsichere In-Memory-Variante (Tests, kleine Läufe)."""

    def __init__(self) -> None:
        self._freigaben: dict[str, Approval] = {}
        self._lock = threading.RLock()

    def add(self, approval: Approval) -> Approval:
        with self._lock:
            if approval.id in self._freigaben:
                raise ValueError(f"Freigabe existiert bereits: {approval.id}")
            self._freigaben[approval.id] = approval
            return approval

    def get(self, approval_id: str) -> Approval | None:
        with self._lock:
            return self._freigaben.get(approval_id)

    def update(self, approval: Approval) -> Approval:
        with self._lock:
            if approval.id not in self._freigaben:
                raise KeyError(f"Unbekannte Freigabe: {approval.id}")
            self._freigaben[approval.id] = approval
            return approval

    def list_approvals(
        self,
        *,
        status: ApprovalStatus | None = None,
        task_id: str | None = None,
    ) -> list[Approval]:
        with self._lock:
            freigaben = list(self._freigaben.values())
        if status is not None:
            freigaben = [freigabe for freigabe in freigaben if freigabe.status is status]
        if task_id is not None:
            freigaben = [freigabe for freigabe in freigaben if freigabe.task_id == task_id]
        return sorted(freigaben, key=lambda freigabe: (freigabe.created_at, freigabe.id))


class ApprovalManager:
    """Stellt Freigaben aus und setzt Entscheidungsregeln durch."""

    def __init__(
        self,
        store: ApprovalRepository,
        *,
        clock: Callable[[], datetime] = utc_now,
        default_ttl: timedelta = timedelta(hours=24),
    ) -> None:
        if default_ttl <= timedelta(0):
            raise ValueError("default_ttl muss positiv sein")
        self._store = store
        self._clock = clock
        self._default_ttl = default_ttl

    def _jetzt(self, now: datetime | None) -> datetime:
        return now or self._clock()

    def request(
        self,
        requested_by: str,
        action_class: str,
        *,
        task_id: str | None = None,
        ttl: timedelta | None = None,
        now: datetime | None = None,
    ) -> Approval:
        """Legt eine Anfrage an; nur Agenten dürfen sie stellen."""
        if not is_agent(requested_by):
            raise ApprovalNotAllowedError(
                f"Freigabeanfrage nur für agent:-Identitäten, nicht {requested_by!r}"
            )
        # Lokaler Import vermeidet einen Zyklus mit dem Berechtigungswerk.
        from core.permission_manager import ActionClass

        try:
            ActionClass(action_class)
        except ValueError as fehler:
            raise ValueError(f"Unbekannte Aktionsklasse: {action_class!r}") from fehler

        dauer = ttl if ttl is not None else self._default_ttl
        if dauer <= timedelta(0):
            raise ValueError("ttl muss positiv sein")

        zeit = self._jetzt(now)
        freigabe = Approval(
            id=str(uuid.uuid4()),
            requested_by=requested_by,
            action_class=action_class,
            task_id=task_id,
            expires_at=zeit + dauer,
            created_at=zeit,
        )
        return self._store.add(freigabe)

    def get(self, approval_id: str, *, now: datetime | None = None) -> Approval:
        """Liefert die Freigabe; abgelaufene werden dabei als ``EXPIRED`` markiert."""
        return self._load_expired(approval_id, self._jetzt(now))

    def decide(
        self,
        approval_id: str,
        *,
        decided_by: str,
        approve: bool,
        reason: str | None = None,
        now: datetime | None = None,
    ) -> Approval:
        """Entscheidet eine offene Freigabe; nur ``user:``-Identitäten."""
        if not is_user(decided_by):
            raise ApprovalNotAllowedError(
                f"Freigabe {approval_id} darf nur von user:-Identität entschieden werden, "
                f"nicht von {decided_by!r}"
            )
        zeit = self._jetzt(now)
        freigabe = self._load_expired(approval_id, zeit)
        if freigabe.status is ApprovalStatus.EXPIRED:
            raise ApprovalExpiredError(f"Freigabe {approval_id} ist abgelaufen")
        if freigabe.status is not ApprovalStatus.PENDING:
            raise ApprovalError(
                f"Freigabe {approval_id} ist bereits {freigabe.status.value}"
            )

        entschieden = replace(
            freigabe,
            status=ApprovalStatus.APPROVED if approve else ApprovalStatus.DENIED,
            decided_by=decided_by,
            decision_reason=reason,
            decided_at=zeit,
        )
        return self._store.update(entschieden)

    def find_valid(
        self,
        approval_id: str,
        *,
        requested_by: str,
        action_class: str,
        now: datetime | None = None,
    ) -> Approval | None:
        """Liefert die Freigabe nur, wenn sie für genau diesen Fall gilt."""
        freigabe = self._load_expired(approval_id, self._jetzt(now))
        if freigabe.status is not ApprovalStatus.APPROVED:
            return None
        if freigabe.requested_by not in (requested_by, f"agent:{requested_by}"):
            return None
        if freigabe.action_class != action_class:
            return None
        return freigabe

    def expire_stale(self, *, now: datetime | None = None) -> int:
        """Markiert alle abgelaufenen offenen Anfragen und liefert die Anzahl."""
        zeit = self._jetzt(now)
        abgelaufen = 0
        for status in (ApprovalStatus.PENDING, ApprovalStatus.APPROVED):
            for freigabe in self._store.list_approvals(status=status):
                if self._ist_abgelaufen(freigabe, zeit):
                    self._store.update(replace(freigabe, status=ApprovalStatus.EXPIRED))
                    abgelaufen += 1
        return abgelaufen

    def _load_expired(self, approval_id: str, now: datetime) -> Approval:
        freigabe = self._store.get(approval_id)
        if freigabe is None:
            raise KeyError(f"Unbekannte Freigabe: {approval_id}")
        if freigabe.status in (ApprovalStatus.PENDING, ApprovalStatus.APPROVED) and (
            self._ist_abgelaufen(freigabe, now)
        ):
            freigabe = self._store.update(replace(freigabe, status=ApprovalStatus.EXPIRED))
        return freigabe

    @staticmethod
    def _ist_abgelaufen(freigabe: Approval, now: datetime) -> bool:
        if freigabe.expires_at is None:
            return False
        ablauf = freigabe.expires_at
        if ablauf.tzinfo is None:
            ablauf = ablauf.replace(tzinfo=UTC)
        return ablauf <= now
