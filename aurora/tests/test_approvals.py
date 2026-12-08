"""Tests für Freigabeanfragen (Etappe E4, T2).

Negative Sicherheitsfälle: Agenten dürfen nie entscheiden, abgelaufene
Freigaben gelten nie, doppelte Entscheidungen sind verboten.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from core.approvals import (
    Approval,
    ApprovalError,
    ApprovalExpiredError,
    ApprovalManager,
    ApprovalNotAllowedError,
    ApprovalStatus,
    InMemoryApprovalRepository,
)


class Uhr:
    """Einstellbare Uhr für Ablauftests."""

    def __init__(self, jetzt: datetime) -> None:
        self.jetzt = jetzt

    def __call__(self) -> datetime:
        return self.jetzt


JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


@pytest.fixture
def uhr() -> Uhr:
    return Uhr(JETZT)


@pytest.fixture
def manager(uhr: Uhr) -> ApprovalManager:
    return ApprovalManager(InMemoryApprovalRepository(), clock=uhr)


def _anfrage(manager: ApprovalManager) -> Approval:
    return manager.request(
        "agent:beispiel_research",
        "external",
        task_id=None,
        ttl=timedelta(hours=1),
    )


def test_anfrage_ist_zunaechst_pending(manager: ApprovalManager) -> None:
    freigabe = _anfrage(manager)
    assert freigabe.id
    assert freigabe.status is ApprovalStatus.PENDING
    assert freigabe.requested_by == "agent:beispiel_research"
    assert freigabe.action_class == "external"
    assert freigabe.created_at == JETZT
    assert freigabe.expires_at == JETZT + timedelta(hours=1)


def test_nutzer_genehmigt(manager: ApprovalManager) -> None:
    freigabe = _anfrage(manager)
    entschieden = manager.decide(freigabe.id, decided_by="user:chef", approve=True)
    assert entschieden.status is ApprovalStatus.APPROVED
    assert entschieden.decided_by == "user:chef"
    assert entschieden.decided_at == JETZT


def test_nutzer_lehnt_mit_grund_ab(manager: ApprovalManager) -> None:
    freigabe = _anfrage(manager)
    entschieden = manager.decide(
        freigabe.id, decided_by="user:chef", approve=False, reason="zu teuer"
    )
    assert entschieden.status is ApprovalStatus.DENIED
    assert entschieden.decision_reason == "zu teuer"


@pytest.mark.parametrize("entscheider", ["agent:beispiel_developer", "chef", "agent:"])
def test_agent_darf_nie_entscheiden(manager: ApprovalManager, entscheider: str) -> None:
    freigabe = _anfrage(manager)
    with pytest.raises(ApprovalNotAllowedError):
        manager.decide(freigabe.id, decided_by=entscheider, approve=True)
    # Die Freigabe bleibt unangetastet.
    gespeichert = manager.get(freigabe.id)
    assert gespeichert.status is ApprovalStatus.PENDING
    assert gespeichert.decided_by is None


def test_abgelaufene_freigabe_kann_nicht_entschieden_werden(
    manager: ApprovalManager, uhr: Uhr
) -> None:
    freigabe = _anfrage(manager)
    uhr.jetzt = JETZT + timedelta(hours=2)
    with pytest.raises(ApprovalExpiredError):
        manager.decide(freigabe.id, decided_by="user:chef", approve=True)
    assert manager.get(freigabe.id).status is ApprovalStatus.EXPIRED


def test_doppelte_entscheidung_wird_abgelehnt(manager: ApprovalManager) -> None:
    freigabe = _anfrage(manager)
    manager.decide(freigabe.id, decided_by="user:chef", approve=True)
    with pytest.raises(ApprovalError):
        manager.decide(freigabe.id, decided_by="user:chef", approve=False)


def test_unbekannte_freigabe(manager: ApprovalManager) -> None:
    with pytest.raises(KeyError):
        manager.get("gibt-es-nicht")


def test_anfrage_nur_durch_agenten(manager: ApprovalManager) -> None:
    with pytest.raises(ApprovalNotAllowedError):
        manager.request("user:chef", "external")
    with pytest.raises(ApprovalNotAllowedError):
        manager.request("chef", "external")


def test_unbekannte_aktionsklasse_wird_abgelehnt(manager: ApprovalManager) -> None:
    with pytest.raises(ValueError):
        manager.request("agent:a", "alles")
    with pytest.raises(ValueError):
        manager.request("agent:a", "external", ttl=timedelta(0))


def test_find_valid_nur_fuer_passende_genehmigte_freigabe(manager: ApprovalManager) -> None:
    freigabe = _anfrage(manager)
    assert (
        manager.find_valid(
            freigabe.id,
            requested_by="agent:beispiel_research",
            action_class="external",
        )
        is None
    )

    manager.decide(freigabe.id, decided_by="user:chef", approve=True)
    gueltig = manager.find_valid(
        freigabe.id,
        requested_by="agent:beispiel_research",
        action_class="external",
    )
    assert gueltig is not None and gueltig.status is ApprovalStatus.APPROVED

    assert (
        manager.find_valid(
            freigabe.id,
            requested_by="agent:beispiel_developer",
            action_class="external",
        )
        is None
    )
    assert (
        manager.find_valid(
            freigabe.id,
            requested_by="agent:beispiel_research",
            action_class="irreversible",
        )
        is None
    )


def test_find_valid_nach_ablauf_ist_none(manager: ApprovalManager, uhr: Uhr) -> None:
    freigabe = _anfrage(manager)
    manager.decide(freigabe.id, decided_by="user:chef", approve=True)
    uhr.jetzt = JETZT + timedelta(hours=2)
    assert (
        manager.find_valid(
            freigabe.id,
            requested_by="agent:beispiel_research",
            action_class="external",
        )
        is None
    )


def test_abgelaufene_anfragen_werden_gesammelt_abgelaufen(
    manager: ApprovalManager, uhr: Uhr
) -> None:
    freigabe = _anfrage(manager)
    uhr.jetzt = JETZT + timedelta(hours=2)
    assert manager.expire_stale() == 1
    assert manager.get(freigabe.id).status is ApprovalStatus.EXPIRED
    assert manager.expire_stale() == 0
