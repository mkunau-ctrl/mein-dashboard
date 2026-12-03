"""Postgres-Speicher der Brücke (B2-T4).

Läuft nur mit ``AURORA_TEST_DB_URL`` gegen das lokale Test-Postgres. Das
Schema kommt aus ``tests/fixtures/bruecke_schema.sql`` (Kopie der Migration
ohne ``auth.uid()``, Rollen, RLS und Realtime). Der Worker führt diese Tests
nie aus; ohne die Variable werden sie übersprungen.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from bruecke.store import (
    BrueckeStoreFehler,
    Nachricht,
    PostgresBrueckeStore,
    Sitzung,
)

DB_URL = os.environ.get("AURORA_TEST_DB_URL")
USER = "11111111-1111-1111-1111-111111111111"
ANDERER = "22222222-2222-2222-2222-222222222222"
SITZUNG = "33333333-3333-3333-3333-333333333333"
ANDERE_SITZUNG = "44444444-4444-4444-4444-444444444444"
BASIS = datetime(2026, 11, 22, 10, 0, tzinfo=UTC)

pytestmark = [
    pytest.mark.db,
    pytest.mark.skipif(not DB_URL, reason="AURORA_TEST_DB_URL nicht gesetzt"),
]


@pytest.fixture
def store() -> PostgresBrueckeStore:
    import psycopg

    schema = Path(__file__).parent / "fixtures" / "bruecke_schema.sql"
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute(schema.read_text(encoding="utf-8"))
    speicher = PostgresBrueckeStore(DB_URL)
    try:
        yield speicher
    finally:
        speicher.close()


def _id(nummer: int) -> str:
    return f"aaaaaaaa-0000-0000-0000-{nummer:012d}"


def _zeile(
    nummer: int,
    *,
    rolle: str = "roh",
    status: str = "neu",
    sekunde: int = 0,
    user: str = USER,
    sitzung: str = SITZUNG,
    text: str = "Text",
    ref_id: str | None = None,
) -> Nachricht:
    return Nachricht(
        user_id=user,
        id=_id(nummer),
        sitzung_id=sitzung,
        rolle=rolle,
        text=text,
        status=status,
        ref_id=ref_id,
        erstellt_am=BASIS + timedelta(seconds=sekunde),
    )


def _sitzung(store: PostgresBrueckeStore) -> None:
    import psycopg

    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute(
            "insert into bruecke_sitzungen "
            "(user_id, id, titel, projekt, auto_senden) values (%s, %s, %s, %s, %s)",
            (USER, SITZUNG, "Test", "projekt", True),
        )


def test_offene_nutzerzeilen_alteste_zuerst_und_begrenzt(
    store: PostgresBrueckeStore,
) -> None:
    store.einfuegen(_zeile(1, sekunde=2))
    store.einfuegen(_zeile(2, rolle="steuer", sekunde=1, text="senden"))
    store.einfuegen(_zeile(3, rolle="prompt", sekunde=0))
    store.einfuegen(_zeile(4, status="fertig", sekunde=0))
    store.einfuegen(_zeile(5, user=ANDERER, sekunde=0))
    store.einfuegen(_zeile(6, sekunde=3))

    offen = store.offene_nutzerzeilen(USER, limit=2)
    assert [zeile.id for zeile in offen] == [_id(2), _id(1)]
    assert offen[0].ref_id is None
    assert store.offene_nutzerzeilen(USER, limit=100)[-1].id == _id(6)


def test_einfuegen_ist_idempotent(store: PostgresBrueckeStore) -> None:
    store.einfuegen(_zeile(1, text="erster"))
    store.einfuegen(_zeile(1, text="zweiter", sekunde=9))
    zeile = store.nachricht(USER, _id(1))
    assert zeile.text == "erster"
    assert len(store.verlauf(USER, SITZUNG, limit=100)) == 1


def test_status_setzen_mit_und_ohne_text(store: PostgresBrueckeStore) -> None:
    store.einfuegen(_zeile(1))
    store.status_setzen(USER, _id(1), "fertig", text="neu")
    zeile = store.nachricht(USER, _id(1))
    assert zeile.status == "fertig" and zeile.text == "neu"
    # Fremder Nutzer ändert nichts.
    store.status_setzen(ANDERER, _id(1), "gesendet")
    assert store.nachricht(USER, _id(1)).status == "fertig"


def test_verlauf_liefert_letzte_zeilen_aufsteigend(
    store: PostgresBrueckeStore,
) -> None:
    for nummer in range(1, 6):
        store.einfuegen(_zeile(nummer, sekunde=nummer))
    store.einfuegen(_zeile(9, sekunde=0, sitzung=ANDERE_SITZUNG))
    verlauf = store.verlauf(USER, SITZUNG, limit=3)
    assert [zeile.id for zeile in verlauf] == [_id(3), _id(4), _id(5)]
    assert store.verlauf(USER, SITZUNG, limit=0) == []


def test_sitzung_lesen_und_claude_sitzung_speichern(
    store: PostgresBrueckeStore,
) -> None:
    assert store.sitzung(USER, SITZUNG) is None
    _sitzung(store)
    sitzung = store.sitzung(USER, SITZUNG)
    assert isinstance(sitzung, Sitzung)
    assert sitzung.projekt == "projekt" and sitzung.auto_senden is True
    store.claude_sitzung_speichern(USER, SITZUNG, "session-1")
    assert store.sitzung(USER, SITZUNG).claude_sitzung == "session-1"
    assert store.sitzung(ANDERER, SITZUNG) is None


def test_laufende_zeilen(store: PostgresBrueckeStore) -> None:
    store.einfuegen(_zeile(1, rolle="prompt", status="laeuft"))
    store.einfuegen(_zeile(2, rolle="prompt", status="fertig"))
    assert [zeile.id for zeile in store.laufende(USER)] == [_id(1)]
    store.status_setzen(USER, _id(1), "fehler")
    assert store.laufende(USER) == []


def test_ref_id_und_zeit_bleiben_erhalten(store: PostgresBrueckeStore) -> None:
    store.einfuegen(_zeile(1, rolle="prompt", status="entwurf", ref_id=_id(7)))
    zeile = store.nachricht(USER, _id(1))
    assert zeile.ref_id == _id(7)
    assert zeile.erstellt_am == BASIS
    assert zeile.rolle == "prompt" and zeile.status == "entwurf"


def test_fehler_nennen_keine_url() -> None:
    speicher = PostgresBrueckeStore("postgresql://fake:fake@127.0.0.1:1/fake")
    try:
        with pytest.raises(BrueckeStoreFehler) as fehler:
            speicher.laufende(USER)
        assert "postgresql://" not in str(fehler.value)
        assert "fake" not in str(fehler.value)
    finally:
        speicher.close()
