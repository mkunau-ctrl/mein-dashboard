"""Zusammenfassung mit Schema, Reparatur und Rückfall (B2-T2)."""

from __future__ import annotations

import json

import pytest

from bruecke.openrouter import MAX_TOKENS_ZUSAMMENFASSUNG, FakeModell, ModellFehler
from bruecke.zusammenfassung import (
    MAX_FRAGEN,
    Zusammenfasser,
    ZusammenfassungFehler,
    parse_antwort,
    regel_zusammenfassung,
)

GEHEIM = "sk-geheim123456789"


def _daten(**aenderungen: object) -> dict[str, object]:
    daten: dict[str, object] = {
        "verstanden": "Du möchtest den Bericht kürzen.",
        "fragen": ["Welche Zielgruppe?", "Wie lang?"],
        "du_musst": ["Zielgruppe nennen"],
        "entscheidungen": ["Planmodus"],
        "vorlesetext": "**Verstanden:** Du möchtest den Bericht kürzen.",
    }
    daten.update(aenderungen)
    return daten


def _json(**aenderungen: object) -> str:
    return json.dumps(_daten(**aenderungen), ensure_ascii=False)


def test_gueltiges_json_wird_geparst() -> None:
    ergebnis = parse_antwort(_json())
    assert ergebnis.verstanden.startswith("Du möchtest")
    assert ergebnis.fragen == ("Welche Zielgruppe?", "Wie lang?")
    assert ergebnis.du_musst == ("Zielgruppe nennen",)
    assert ergebnis.entscheidungen == ("Planmodus",)
    # Markdown weg, fehlende Fragen nummeriert ergänzt.
    assert "*" not in ergebnis.vorlesetext and "#" not in ergebnis.vorlesetext
    assert "Frage 1: Welche Zielgruppe?" in ergebnis.vorlesetext
    assert "Frage 2: Wie lang?" in ergebnis.vorlesetext
    assert len(ergebnis.vorlesetext.split()) <= 120


def test_json_im_zaun_mit_text_drumherum() -> None:
    text = "Klar, hier:\n```json\n" + _json() + "\n```\nViel Erfolg."
    assert parse_antwort(text).fragen[0] == "Welche Zielgruppe?"


def test_als_json_ist_wieder_parsebar() -> None:
    ergebnis = parse_antwort(_json())
    wieder = parse_antwort(ergebnis.als_json())
    assert wieder == ergebnis


@pytest.mark.parametrize(
    "text",
    [
        "kein json",
        "[]",
        json.dumps({"verstanden": "x"}),
        _json(fragen="keine Liste"),
        _json(fragen=["?"] * (MAX_FRAGEN + 1)),
        _json(fragen=["x" * 301]),
        _json(verstanden=12),
        _json(vorlesetext=None),
    ],
)
def test_ungueltige_antworten_werden_abgelehnt(text: str) -> None:
    with pytest.raises(ZusammenfassungFehler):
        parse_antwort(text)


def test_kaputtes_json_wird_einmal_repariert() -> None:
    modell = FakeModell(["kaputt", _json()])
    ergebnis = Zusammenfasser(modell).fasse_zusammen("Claude sagt: bitte kürzen.")
    assert ergebnis.verstanden.startswith("Du möchtest")
    assert len(modell.aufrufe) == 2
    assert all(aufruf[2] == MAX_TOKENS_ZUSAMMENFASSUNG for aufruf in modell.aufrufe)


def test_zweimal_kaputt_ergibt_regel_rueckfall() -> None:
    antwort = "Claude rät, den Bericht zu kürzen. Ist die Zielgruppe klar? Bitte prüfen."
    modell = FakeModell(["kaputt", "immer noch kaputt"])
    ergebnis = Zusammenfasser(modell).fasse_zusammen(antwort)
    assert len(modell.aufrufe) == 2
    assert "Claude rät" in ergebnis.verstanden
    assert ergebnis.fragen == ("Ist die Zielgruppe klar?",)


def test_modellfehler_fuehrt_sofort_zum_rueckfall() -> None:
    modell = FakeModell(fehler=[ModellFehler("Netzfehler")])
    ergebnis = Zusammenfasser(modell).fasse_zusammen("Erster Satz. Zweiter Satz.")
    assert len(modell.aufrufe) == 1
    assert ergebnis.verstanden == "Erster Satz. Zweiter Satz."


def test_geheimnis_wird_redigiert() -> None:
    modell = FakeModell([_json(verstanden=f"Claude nennt {GEHEIM} im Klartext.")])
    ergebnis = Zusammenfasser(modell).fasse_zusammen(
        f"Die Antwort enthält {GEHEIM} und mehr."
    )
    assert GEHEIM not in modell.aufrufe[0][1]
    assert "[REDACTED]" in modell.aufrufe[0][1]
    assert GEHEIM not in ergebnis.als_json()


def test_regel_rueckfall_ohne_modell() -> None:
    ergebnis = regel_zusammenfassung(
        "Satz eins. Satz zwei? Satz drei.\n- Warum das? \n" + "x" * 500
    )
    assert ergebnis.verstanden.startswith("Satz eins.")
    assert ergebnis.fragen[0] == "Satz zwei?"
    assert "Warum das?" in ergebnis.fragen
    assert ergebnis.du_musst == () and ergebnis.entscheidungen == ()
    assert "Frage 1: Satz zwei?" in ergebnis.vorlesetext
    assert len(ergebnis.vorlesetext.split()) <= 120
