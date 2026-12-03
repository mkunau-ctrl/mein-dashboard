"""Fake-Speicher der Brücke (B2-T1): Regeln wie der Postgres-Speicher."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from bruecke.store import FakeBrueckeStore, Nachricht, Sitzung

USER = "00000000-0000-0000-0000-000000000001"
ANDERER = "00000000-0000-0000-0000-000000000002"
SITZUNG = "00000000-0000-0000-0000-0000000000aa"
BASIS = datetime(2026, 11, 22, 10, 0, tzinfo=UTC)


def _zeile(
    name: str,
    *,
    rolle: str = "roh",
    status: str = "neu",
    sekunde: int = 0,
    user: str = USER,
    sitzung: str = SITZUNG,
) -> Nachricht:
    return Nachricht(
        user_id=user,
        id=name,
        sitzung_id=sitzung,
        rolle=rolle,
        text=f"text-{name}",
        status=status,
        erstellt_am=BASIS + timedelta(seconds=sekunde),
    )


def test_offene_nutzerzeilen_alteste_zuerst_und_begrenzt() -> None:
    speicher = FakeBrueckeStore()
    speicher.einfuegen(_zeile("spaet", sekunde=5))
    speicher.einfuegen(_zeile("frueh", sekunde=1))
    speicher.einfuegen(_zeile("steuer", rolle="steuer", sekunde=2))
    speicher.einfuegen(_zeile("prompt", rolle="prompt", sekunde=0))
    speicher.einfuegen(_zeile("fertig", status="fertig", sekunde=0))
    speicher.einfuegen(_zeile("fremd", user=ANDERER, sekunde=0))

    offen = speicher.offene_nutzerzeilen(USER, limit=2)
    assert [zeile.id for zeile in offen] == ["frueh", "steuer"]


def test_einfuegen_mit_gleicher_id_ist_idempotent() -> None:
    speicher = FakeBrueckeStore()
    speicher.einfuegen(_zeile("a"))
    speicher.einfuegen(_zeile("a", sekunde=9))
    assert len(speicher.zeilen(USER)) == 1
    assert speicher.nachricht(USER, "a").erstellt_am == BASIS


def test_status_setzen_aendert_optional_text() -> None:
    speicher = FakeBrueckeStore()
    speicher.einfuegen(_zeile("a"))
    speicher.status_setzen(USER, "a", "fertig", text="neu")
    zeile = speicher.nachricht(USER, "a")
    assert zeile.status == "fertig" and zeile.text == "neu"
    speicher.status_setzen(USER, "a", "fehler")
    assert speicher.nachricht(USER, "a").text == "neu"
    # Fremder Nutzer und unbekannte ID bleiben wirkungslos.
    speicher.status_setzen(ANDERER, "a", "gesendet")
    assert speicher.nachricht(USER, "a").status == "fehler"


def test_nachricht_ist_nutzergebunden() -> None:
    speicher = FakeBrueckeStore()
    speicher.einfuegen(_zeile("a"))
    assert speicher.nachricht(ANDERER, "a") is None


def test_verlauf_liefert_letzte_zeilen_in_reihenfolge() -> None:
    speicher = FakeBrueckeStore()
    for nummer in range(5):
        speicher.einfuegen(_zeile(f"z{nummer}", sekunde=nummer))
    speicher.einfuegen(_zeile("andere-sitzung", sekunde=4, sitzung="fremd"))
    verlauf = speicher.verlauf(USER, SITZUNG, limit=3)
    assert [zeile.id for zeile in verlauf] == ["z2", "z3", "z4"]


def test_sitzung_und_claude_sitzung() -> None:
    speicher = FakeBrueckeStore()
    assert speicher.sitzung(USER, SITZUNG) is None
    speicher.sitzung_anlegen(
        Sitzung(user_id=USER, id=SITZUNG, titel="T", projekt="p", auto_senden=True)
    )
    speicher.claude_sitzung_speichern(USER, SITZUNG, "session-1")
    sitzung = speicher.sitzung(USER, SITZUNG)
    assert sitzung.claude_sitzung == "session-1"
    assert sitzung.auto_senden is True and sitzung.projekt == "p"
    assert speicher.sitzung(ANDERER, SITZUNG) is None


def test_laufende_zeilen() -> None:
    speicher = FakeBrueckeStore()
    speicher.einfuegen(_zeile("a", rolle="prompt", status="laeuft"))
    speicher.einfuegen(_zeile("b", rolle="prompt", status="fertig"))
    assert [zeile.id for zeile in speicher.laufende(USER)] == ["a"]
    assert speicher.laufende(ANDERER) == []


def test_unbekannte_rolle_und_status_werden_abgelehnt() -> None:
    speicher = FakeBrueckeStore()
    try:
        speicher.einfuegen(_zeile("a", rolle="boese"))
    except ValueError:
        pass
    else:
        raise AssertionError("unbekannte Rolle wurde angenommen")
