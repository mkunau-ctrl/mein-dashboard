"""Antwortformat des Developers: tolerant gegen Rahmen, streng im Inhalt (E15, T4)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agents.developer.auftrag import (
    DeveloperAntwortFehler,
    parse_developer_auftrag,
    projekt_aus_text,
)

VERZEICHNIS = Path(__file__).resolve().parents[1]


def _antwort(**aenderung: object) -> str:
    daten = {
        "projekt": "demo",
        "dateien": [{"pfad": "app.py", "inhalt": "print('hallo')\n"}],
        "befehle": [["python", "-m", "pytest", "-q"]],
    }
    daten.update(aenderung)
    return json.dumps(daten)


def test_prompt_beispiel_ist_ein_gueltiger_auftrag() -> None:
    prompt = (VERZEICHNIS / "system_prompt.md").read_text(encoding="utf-8")
    anfang = prompt.index("{\"projekt\"")
    ende = prompt.index("```", anfang)
    auftrag = parse_developer_auftrag(prompt[anfang:ende])

    assert auftrag.projekt == "demo"
    assert auftrag.dateien[0].pfad == "app.py"
    assert auftrag.befehle


def test_tolerant_gegen_zaun_und_fliesstext() -> None:
    auftrag = parse_developer_auftrag(f"Hier ist der Auftrag:\n```json\n{_antwort()}\n```\nEnde.")
    assert auftrag.projekt == "demo"


def test_ohne_json_klarer_fehler() -> None:
    with pytest.raises(DeveloperAntwortFehler):
        parse_developer_auftrag("Ich habe leider keine Ahnung.")


@pytest.mark.parametrize(
    "aenderung",
    [
        {"projekt": "Demo"},
        {"projekt": "../demo"},
        {"projekt": "a" * 41},
        {"projekt": None},
        {"dateien": "app.py"},
        {"dateien": [{"pfad": "../x.py", "inhalt": "x"}]},
        {"dateien": [{"pfad": ".env", "inhalt": "x"}]},
        {"dateien": [{"pfad": "app.py", "inhalt": 5}]},
        {"dateien": [{"pfad": "app.py", "inhalt": "x", "extra": 1}]},
        {"dateien": [{"pfad": f"d{i}.py", "inhalt": "x"} for i in range(11)]},
        {"befehle": "python -m pytest"},
        {"befehle": [["curl", "http://x"]]},
        {"befehle": [["python", "-c", "print(1)"]]},
        {"befehle": [["python", "-m", "pytest", "-q"]] * 4},
        {"unbekannt": 1},
    ],
)
def test_inhalt_wird_streng_geprueft(aenderung: dict) -> None:
    with pytest.raises(DeveloperAntwortFehler):
        parse_developer_auftrag(_antwort(**aenderung))


def test_projektname_im_auftrag_wird_gelesen() -> None:
    assert projekt_aus_text("projekt: demo\nBaue etwas") == "demo"
    assert projekt_aus_text("Baue etwas") is None
    assert projekt_aus_text("projekt: Demo") is None
