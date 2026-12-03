"""Tests für das unveränderliche Audit-Protokoll (Etappe E4, T3).

Geheimnisse dürfen auch im Audit nicht im Klartext landen; Einträge werden
nur angehängt. Die Datenbank erzwingt das zusätzlich per Trigger (Migration 003).
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

from core.audit import AuditEvent, AuditLogger, InMemoryAuditStore
from core.logging import REDACTED

JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


def test_ereignis_wird_angehaengt() -> None:
    store = InMemoryAuditStore()
    logger = AuditLogger(store)
    ereignis = logger.record(
        "agent:beispiel_developer",
        "file.write",
        target="projects/beispiel/a.txt",
        result="OK",
        detail={"bytes": 12},
        now=JETZT,
    )
    assert ereignis.id is not None
    assert ereignis.actor == "agent:beispiel_developer"
    assert ereignis.action == "file.write"
    assert ereignis.result == "OK"
    assert ereignis.created_at == JETZT
    assert store.list_events() == [ereignis]


def test_sensible_felder_werden_redigiert() -> None:
    store = InMemoryAuditStore()
    logger = AuditLogger(store)
    ereignis = logger.record(
        "agent:a",
        "api.call",
        target="https://beispiel.invalid",
        result="genehmigt",
        detail={
            "api_key": "sk-test-1234567890abcdef",
            "nested": {"password": "streng-geheim"},
            "unbedenklich": "sichtbar",
        },
        now=JETZT,
    )
    assert ereignis.detail is not None
    assert ereignis.detail["api_key"] == REDACTED
    assert ereignis.detail["nested"]["password"] == REDACTED
    assert ereignis.detail["unbedenklich"] == "sichtbar"
    assert "streng-geheim" not in str(ereignis.detail)
    assert "sk-test-1234567890abcdef" not in str(ereignis.detail)


def test_muster_in_freitext_wird_redigiert() -> None:
    store = InMemoryAuditStore()
    logger = AuditLogger(store)
    ereignis = logger.record(
        "agent:a",
        "request",
        target="Authorization: Bearer sk-test-abcdef123456",
        result="sk-test-abcdef123456",
        detail={"hinweis": "password=streng-geheim"},
        now=JETZT,
    )
    zusammen = f"{ereignis.target} {ereignis.result} {ereignis.detail}"
    assert "sk-test-abcdef123456" not in zusammen
    assert "streng-geheim" not in zusammen


def test_store_hat_keine_aenderungswege() -> None:
    store = InMemoryAuditStore()
    for verboten in ("update", "delete", "clear", "remove"):
        assert not hasattr(store, verboten)


def test_liste_ist_neueste_zuerst_und_begrenzt() -> None:
    store = InMemoryAuditStore()
    logger = AuditLogger(store)
    erst = logger.record("agent:a", "eins")
    zweit = logger.record("agent:a", "zwei")
    dritt = logger.record("agent:a", "drei")
    assert [event.id for event in store.list_events()] == [dritt.id, zweit.id, erst.id]
    assert [event.id for event in store.list_events(limit=2)] == [dritt.id, zweit.id]
    assert [event.id for event in store.list_events(actor="agent:a", limit=1)] == [dritt.id]


def test_audit_migration_erzwingt_unveraenderlichkeit() -> None:
    datei = (
        Path(__file__).resolve().parents[1]
        / "infrastructure/database/migrations/003_audit_unveraenderlich.sql"
    )
    text = datei.read_text(encoding="utf-8")
    oben = text.upper()
    assert "CREATE TRIGGER" in oben
    assert "BEFORE UPDATE OR DELETE" in oben
    assert "AUDIT_LOGS" in oben
    assert "RAISE EXCEPTION" in oben


def test_audit_event_ist_unveraenderlich() -> None:
    ereignis = AuditEvent(actor="agent:a", action="x")
    try:
        ereignis.actor = "agent:b"  # type: ignore[misc]
    except Exception as fehler:  # frozen dataclass
        assert fehler.__class__.__name__ == "FrozenInstanceError"
    else:  # pragma: no cover
        raise AssertionError("AuditEvent muss unveränderlich sein")
