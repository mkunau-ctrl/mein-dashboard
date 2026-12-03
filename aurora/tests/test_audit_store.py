"""Gemeinsame Store-Tests für Audit-Ereignisse (Etappe E4, T3).

Läuft gegen In-Memory und – nur mit ``AURORA_TEST_DB_URL`` – gegen Postgres.
"""

from __future__ import annotations

from datetime import UTC, datetime

from core.audit import AuditEvent, AuditStore

JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


def test_ereignis_anhaengen_und_lesen(audit_store: AuditStore) -> None:
    gespeichert = audit_store.append(
        AuditEvent(
            actor="agent:a",
            action="file.read",
            target="projects/beispiel/a.txt",
            result="OK",
            detail={"zeilen": 3},
            created_at=JETZT,
        )
    )
    assert gespeichert.id is not None

    gelesen = audit_store.list_events()
    assert len(gelesen) == 1
    assert gelesen[0].id == gespeichert.id
    assert gelesen[0].actor == "agent:a"
    assert gelesen[0].detail == {"zeilen": 3}
    assert gelesen[0].created_at == JETZT


def test_ereignisse_bleiben_in_reihenfolge(audit_store: AuditStore) -> None:
    eins = audit_store.append(AuditEvent(actor="agent:a", action="eins", created_at=JETZT))
    zwei = audit_store.append(AuditEvent(actor="agent:a", action="zwei", created_at=JETZT))
    assert [event.id for event in audit_store.list_events(limit=1)] == [zwei.id]
    assert [event.id for event in audit_store.list_events(limit=5)] == [zwei.id, eins.id]


def test_filter_nach_akteur(audit_store: AuditStore) -> None:
    audit_store.append(AuditEvent(actor="agent:a", action="x", created_at=JETZT))
    audit_store.append(AuditEvent(actor="agent:b", action="y", created_at=JETZT))
    assert [event.actor for event in audit_store.list_events(actor="agent:b")] == ["agent:b"]


def test_store_bietet_keine_aenderung(audit_store: AuditStore) -> None:
    for verboten in ("update", "delete", "clear", "remove"):
        assert not hasattr(audit_store, verboten)
