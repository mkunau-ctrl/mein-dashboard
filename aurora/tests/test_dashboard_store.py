"""Postgres-Remote des Dashboard-Syncs (E16-T3).

Läuft nur mit ``AURORA_TEST_DB_URL`` gegen das lokale Test-Postgres. Das
Schema kommt aus ``tests/fixtures/aurora_dashboard_schema.sql`` (Kopie der
Dashboard-Migration ohne ``auth.uid()``, RLS und Realtime). Der Worker führt
diese Tests nie aus; ohne die Variable werden sie übersprungen.
"""

from __future__ import annotations

import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from core.dashboard_sync import (
    AgentZeile,
    AufgabenZeile,
    DashboardStoreError,
    EreignisZeile,
    PostgresRemoteStore,
    StatusZeile,
)

DB_URL = os.environ.get("AURORA_TEST_DB_URL")
USER = "df0b24a6-6a74-4830-995c-84015161dcc3"
JETZT = datetime(2026, 11, 21, 12, 0, tzinfo=UTC)

pytestmark = [
    pytest.mark.db,
    pytest.mark.skipif(not DB_URL, reason="AURORA_TEST_DB_URL nicht gesetzt"),
]


def _sql(datei: Path) -> str:
    return datei.read_text(encoding="utf-8")


@pytest.fixture
def store() -> PostgresRemoteStore:
    import psycopg

    schema = Path(__file__).parent / "fixtures" / "aurora_dashboard_schema.sql"
    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute(_sql(schema))
    speicher = PostgresRemoteStore(DB_URL)
    try:
        yield speicher
    finally:
        speicher.close()


def _anzahl(sql: str, params: tuple = ()) -> int:
    import psycopg

    with psycopg.connect(DB_URL, autocommit=True) as conn:
        return conn.execute(sql, params).fetchone()[0]


def _einfuegen(sql: str, params: tuple) -> None:
    import psycopg

    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute(sql, params)


def _status() -> StatusZeile:
    return StatusZeile(
        budget_limit_eur=25.0,
        budget_verbraucht_eur=1.2345,
        budget_reserviert_eur=0.5,
        budget_stufe="OK",
        kill_switch=False,
        gesundheit={"worker": "ok", "sandbox": "aus", "modell": "ok"},
        agenten_aktiv=True,
    )


def test_upsert_zweimal_ergibt_eine_zeile(store: PostgresRemoteStore) -> None:
    store.upsert_status(USER, _status())
    store.upsert_status(USER, _status())
    assert _anzahl("SELECT count(*) FROM aurora_status WHERE user_id = %s", (USER,)) == 1

    agent = AgentZeile(
        name="ceo",
        titel="CEO",
        beschreibung="Strategie",
        status="bereit",
        aufgabenklasse="architektur",
        aktuelle_aufgabe_id=None,
        aktuelle_aufgabe="",
        offene_aufgaben=0,
        heute_aufrufe=0,
        heute_kosten_eur=0.0,
        zuletzt_aktiv=None,
    )
    store.upsert_agenten(USER, [agent])
    store.upsert_agenten(USER, [agent])
    assert _anzahl("SELECT count(*) FROM aurora_agenten WHERE user_id = %s", (USER,)) == 1

    task_id = str(uuid.uuid4())
    aufgabe = AufgabenZeile(
        id=task_id,
        eltern_id=None,
        agent="ceo",
        status="QUEUED",
        quelle="dashboard",
        eingabe="Hallo",
        erfolgskriterium="Kurz",
        ergebnis="",
        kosten_eur=0.0,
        created_at=JETZT,
        updated_at=JETZT,
    )
    store.upsert_aufgaben(USER, [aufgabe])
    store.upsert_aufgaben(USER, [aufgabe])
    assert (
        _anzahl("SELECT count(*) FROM aurora_aufgaben WHERE user_id = %s", (USER,))
        == 1
    )

    ereignis = EreignisZeile(
        aurora_id=1,
        aufgabe_id=task_id,
        art="created",
        von_status=None,
        zu_status="CREATED",
        akteur="system",
        detail="angelegt",
        created_at=JETZT,
    )
    store.upsert_ereignisse(USER, [ereignis])
    store.upsert_ereignisse(USER, [ereignis])
    assert (
        _anzahl("SELECT count(*) FROM aurora_ereignisse WHERE user_id = %s", (USER,))
        == 1
    )


def test_check_verstoss_wird_kontrolliert_behandelt(store: PostgresRemoteStore) -> None:
    chat_id = str(uuid.uuid4())
    _einfuegen(
        "INSERT INTO aurora_chat (user_id, id, agent, rolle, text, status) "
        "VALUES (%s, %s, 'ceo', 'nutzer', 'Hallo', 'neu')",
        (USER, chat_id),
    )

    with pytest.raises(DashboardStoreError) as fehler:
        store.chat_status_setzen(USER, chat_id, "voellig-falsch")

    assert "voellig-falsch" not in str(fehler.value)
    assert USER not in str(fehler.value)


def test_verbindungsfehler_ohne_url_im_text() -> None:
    geheim = "SuperGeheim123"
    speicher = PostgresRemoteStore(
        f"postgresql://aurora_sync:{geheim}@127.0.0.1:1/dashboard"
    )
    try:
        with pytest.raises(DashboardStoreError) as fehler:
            speicher.upsert_status(USER, _status())
        text = str(fehler.value)
        assert geheim not in text
        assert "127.0.0.1" not in text
        assert "postgresql://" not in text
    finally:
        speicher.close()


def test_chat_rundlauf(store: PostgresRemoteStore) -> None:
    aeltere = str(uuid.uuid4())
    neu = str(uuid.uuid4())
    _einfuegen(
        "INSERT INTO aurora_chat (user_id, id, agent, rolle, text, status, erstellt_am) "
        "VALUES (%s, %s, 'ceo', 'nutzer', 'Erste', 'neu', %s)",
        (USER, aeltere, JETZT),
    )
    _einfuegen(
        "INSERT INTO aurora_chat (user_id, id, agent, rolle, text, status, erstellt_am) "
        "VALUES (%s, %s, 'ceo', 'nutzer', 'Zweite', 'neu', %s)",
        (USER, neu, JETZT + timedelta(seconds=1)),
    )

    offen = store.chat_neu(USER)
    assert [zeile.text for zeile in offen] == ["Erste", "Zweite"]

    aufgabe_id = str(uuid.uuid4())
    store.chat_status_setzen(USER, aeltere, "angenommen", aufgabe_id)
    wartend = store.chat_wartend(USER)
    assert [zeile.id for zeile in wartend] == [aeltere]

    from core.dashboard_sync import ChatZeile

    antwort_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"aurora:chat-antwort:{aufgabe_id}"))
    antwort = ChatZeile(
        id=antwort_id,
        agent="ceo",
        rolle="agent",
        text="Antwort",
        status="fertig",
        aufgabe_id=aufgabe_id,
        created_at=JETZT + timedelta(seconds=2),
    )
    store.chat_antwort_einfuegen(USER, antwort)
    store.chat_antwort_einfuegen(USER, antwort)
    assert (
        _anzahl(
            "SELECT count(*) FROM aurora_chat WHERE user_id = %s AND id = %s",
            (USER, antwort_id),
        )
        == 1
    )

    verlauf = store.chat_verlauf(USER, "ceo", neu)
    assert [zeile.id for zeile in verlauf] == [aeltere]


def test_auftraege_lesen_und_status_setzen(store: PostgresRemoteStore) -> None:
    auftrag_id = str(uuid.uuid4())
    _einfuegen(
        "INSERT INTO aurora_auftraege (user_id, id, agent, ziel, status) "
        "VALUES (%s, %s, 'orchestrator', 'Recherche', 'neu')",
        (USER, auftrag_id),
    )
    neu = store.auftraege_neu(USER)
    assert [zeile.id for zeile in neu] == [auftrag_id]
    assert neu[0].ziel == "Recherche"

    task_id = str(uuid.uuid4())
    store.auftrag_status_setzen(USER, auftrag_id, "angenommen", task_id)
    assert store.auftraege_neu(USER) == []

    with pytest.raises(DashboardStoreError):
        store.auftrag_status_setzen(USER, auftrag_id, "unbekannt")


def test_delete_aelter_entfernt_alte_zeilen(store: PostgresRemoteStore) -> None:
    alt = JETZT - timedelta(days=20)
    neu = JETZT
    for nummer, zeit in ((1, alt), (2, neu)):
        _einfuegen(
            "INSERT INTO aurora_aufgaben (user_id, id, status, aktualisiert_am) "
            "VALUES (%s, %s, 'QUEUED', %s)",
            (USER, str(uuid.uuid4()), zeit),
        )
        _einfuegen(
            "INSERT INTO aurora_ereignisse (user_id, aurora_id, zeitpunkt) "
            "VALUES (%s, %s, %s)",
            (USER, nummer, zeit),
        )

    geloescht = store.delete_aelter(USER, JETZT - timedelta(days=14))

    assert geloescht == 2
    assert _anzahl("SELECT count(*) FROM aurora_aufgaben") == 1
    assert _anzahl("SELECT count(*) FROM aurora_ereignisse") == 1
