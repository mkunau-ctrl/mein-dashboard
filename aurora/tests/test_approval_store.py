"""Gemeinsame Store-Tests für Freigaben (Etappe E4, T2).

Läuft gegen In-Memory und – nur mit ``AURORA_TEST_DB_URL`` – gegen Postgres.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from core.approvals import Approval, ApprovalRepository, ApprovalStatus

JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


def _freigabe(**abweichungen: object) -> Approval:
    daten: dict[str, object] = {
        "id": str(uuid.uuid4()),
        "requested_by": "agent:beispiel_research",
        "action_class": "external",
        "task_id": "11111111-1111-1111-1111-111111111111",
        "expires_at": JETZT + timedelta(hours=1),
        "created_at": JETZT,
    }
    daten.update(abweichungen)
    return Approval(**daten)  # type: ignore[arg-type]


def test_freigabe_anlegen_und_lesen(approval_store: ApprovalRepository) -> None:
    freigabe = _freigabe()
    gespeichert = approval_store.add(freigabe)
    assert gespeichert.id == freigabe.id

    gelesen = approval_store.get(freigabe.id)
    assert gelesen is not None
    assert gelesen.requested_by == "agent:beispiel_research"
    assert gelesen.action_class == "external"
    assert gelesen.status is ApprovalStatus.PENDING
    assert gelesen.task_id == freigabe.task_id
    assert gelesen.expires_at == freigabe.expires_at


def test_freigabe_aktualisieren(approval_store: ApprovalRepository) -> None:
    freigabe = approval_store.add(_freigabe())
    from dataclasses import replace

    aktualisiert = approval_store.update(
        replace(
            freigabe,
            status=ApprovalStatus.APPROVED,
            decided_by="user:chef",
            decision_reason="ok",
            decided_at=JETZT,
        )
    )
    assert aktualisiert.status is ApprovalStatus.APPROVED
    assert aktualisiert.decided_by == "user:chef"
    assert approval_store.get(freigabe.id).status is ApprovalStatus.APPROVED


def test_doppelte_id_wird_abgelehnt(approval_store: ApprovalRepository) -> None:
    freigabe = approval_store.add(_freigabe())
    with pytest.raises(ValueError):
        approval_store.add(freigabe)


def test_unbekannte_freigabe_aktualisieren(approval_store: ApprovalRepository) -> None:
    with pytest.raises(KeyError):
        approval_store.update(_freigabe())


def test_liste_filtert_nach_status_und_aufgabe(approval_store: ApprovalRepository) -> None:
    eine = approval_store.add(_freigabe())
    approval_store.add(_freigabe(task_id=None))
    from dataclasses import replace

    approval_store.update(replace(eine, status=ApprovalStatus.DENIED))

    assert len(approval_store.list_approvals()) == 2
    assert [f.id for f in approval_store.list_approvals(status=ApprovalStatus.DENIED)] == [eine.id]
    assert len(approval_store.list_approvals(task_id=eine.task_id)) == 1
