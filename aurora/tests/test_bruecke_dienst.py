"""Zustandsablauf des Brücken-Dienstes mit Fakes (B2-T4)."""

from __future__ import annotations

import json
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

from bruecke.claude_lauf import ClaudeErgebnis, ClaudeLaufFehler, FakeClaudeLauf
from bruecke.config import MAX_OFFEN
from bruecke.dienst import BrueckeDienst, feste_id
from bruecke.openrouter import FakeModell, ModellFehler
from bruecke.store import FakeBrueckeStore, Nachricht, Sitzung

USER = "11111111-1111-1111-1111-111111111111"
SITZUNG = "22222222-2222-2222-2222-222222222222"
ANDERE_SITZUNG = "33333333-3333-3333-3333-333333333333"
GEHEIM = "sk-geheim999999"

PROMPT = """\
## Ziel
Ich möchte den Bericht kürzen.

## Kontext
Keine Angaben.

## Anforderungen
- Kurz.

## Erfolgskriterium
Eine Seite.

## Annahmen/Unklarheiten
Keine.
"""

ZUSAMMENFASSUNG = json.dumps(
    {
        "verstanden": "Bericht kürzen.",
        "fragen": ["Welche Zielgruppe?"],
        "du_musst": [],
        "entscheidungen": [],
        "vorlesetext": "Verstanden: Bericht kürzen. Frage 1: Welche Zielgruppe?",
    },
    ensure_ascii=False,
)


def _welt(
    tmp_path: Path,
    *,
    auto: bool = False,
    projekt: str = "projekt",
    antworten: list[str] | None = None,
    modell_fehler: list[Exception] | None = None,
    ergebnisse: list[ClaudeErgebnis] | None = None,
    claude_fehler: list[Exception] | None = None,
    claude=None,
    interval: float = 2.0,
    warten=None,
) -> SimpleNamespace:
    if projekt:
        (tmp_path / projekt).mkdir(exist_ok=True)
    store = FakeBrueckeStore()
    store.sitzung_anlegen(
        Sitzung(
            user_id=USER,
            id=SITZUNG,
            titel="Test",
            projekt=projekt,
            auto_senden=auto,
        )
    )
    modell = FakeModell(antworten or [PROMPT, ZUSAMMENFASSUNG], fehler=modell_fehler)
    if claude is None:
        claude = FakeClaudeLauf(ergebnisse, claude_fehler)
    dienst = BrueckeDienst(
        user_id=USER,
        store=store,
        modell=modell,
        claude=claude,
        projekt_wurzel=tmp_path,
        interval=interval,
        warten=warten,
    )
    return SimpleNamespace(store=store, modell=modell, claude=claude, dienst=dienst)


def _zeile(
    name: str,
    rolle: str,
    text: str,
    *,
    status: str = "neu",
    ref_id: str | None = None,
    sitzung: str = SITZUNG,
) -> Nachricht:
    return Nachricht(
        user_id=USER,
        id=name,
        sitzung_id=sitzung,
        rolle=rolle,
        text=text,
        status=status,
        ref_id=ref_id,
    )


def _rollen(store: FakeBrueckeStore, rolle: str) -> list[Nachricht]:
    return [zeile for zeile in store.zeilen(USER) if zeile.rolle == rolle]


def test_roh_wird_zu_prompt_entwurf(tmp_path: Path) -> None:
    welt = _welt(tmp_path)
    welt.store.einfuegen(_zeile("roh1", "roh", "Kürze den Bericht."))

    welt.dienst.run_cycle()

    assert welt.store.nachricht(USER, "roh1").status == "fertig"
    prompt = _rollen(welt.store, "prompt")[0]
    assert prompt.status == "entwurf"
    assert prompt.ref_id == "roh1"
    assert prompt.text.startswith("## Ziel")
    assert welt.claude.aufrufe == []
    assert welt.modell.aufrufe[0][2] == 1500


def test_senden_fuehrt_claude_und_zusammenfassung_aus(tmp_path: Path) -> None:
    welt = _welt(
        tmp_path,
        antworten=[ZUSAMMENFASSUNG],
        ergebnisse=[ClaudeErgebnis(text="Claude-Antwort", session_id="s-1")],
    )
    prompt_id = feste_id("roh1", "prompt")
    welt.store.einfuegen(_zeile(prompt_id, "prompt", PROMPT, status="bereit", ref_id="roh1"))
    welt.store.einfuegen(_zeile("steuer1", "steuer", "senden", ref_id=prompt_id))

    welt.dienst.run_cycle()

    assert welt.store.nachricht(USER, "steuer1").status == "fertig"
    assert welt.store.nachricht(USER, prompt_id).status == "fertig"
    assert welt.claude.aufrufe[0]["prompt"] == PROMPT
    assert welt.claude.aufrufe[0]["resume"] is None
    claude_zeile = _rollen(welt.store, "claude")[0]
    assert claude_zeile.text == "Claude-Antwort"
    assert claude_zeile.ref_id == prompt_id
    assert claude_zeile.id == feste_id(prompt_id, "claude")
    summary = _rollen(welt.store, "zusammenfassung")[0]
    assert summary.ref_id == claude_zeile.id
    assert json.loads(summary.text)["fragen"] == ["Welche Zielgruppe?"]
    assert welt.store.sitzung(USER, SITZUNG).claude_sitzung == "s-1"
    # Zusammenfassung geht über das zweite Modell (Prompt-Bau war nicht nötig).
    assert len(welt.modell.aufrufe) == 1


def test_auto_senden_geht_direkt_weiter(tmp_path: Path) -> None:
    welt = _welt(
        tmp_path, auto=True, ergebnisse=[ClaudeErgebnis(text="Antwort", session_id="s")]
    )
    welt.store.einfuegen(_zeile("roh1", "roh", "Bitte planen."))

    welt.dienst.run_cycle()

    prompt = _rollen(welt.store, "prompt")[0]
    assert prompt.status == "fertig"
    assert len(welt.claude.aufrufe) == 1
    assert len(_rollen(welt.store, "claude")) == 1
    assert len(_rollen(welt.store, "zusammenfassung")) == 1
    assert len(welt.modell.aufrufe) == 2


def test_ungueltige_steuerzeile_erzeugt_systemzeile(tmp_path: Path) -> None:
    welt = _welt(tmp_path)
    welt.store.einfuegen(_zeile("prompt1", "prompt", PROMPT, status="fertig"))
    welt.store.einfuegen(_zeile("steuer1", "steuer", "senden", ref_id="prompt1"))
    welt.store.einfuegen(_zeile("steuer2", "steuer", "quatsch"))

    welt.dienst.run_cycle()

    assert welt.store.nachricht(USER, "steuer1").status == "fehler"
    assert welt.store.nachricht(USER, "steuer2").status == "fehler"
    texte = [zeile.text for zeile in _rollen(welt.store, "system")]
    assert any("Steuerzeile ungültig" in text for text in texte)
    assert welt.claude.aufrufe == []


def test_steuerzeile_aus_fremder_sitzung_wird_abgelehnt(tmp_path: Path) -> None:
    welt = _welt(tmp_path)
    welt.store.einfuegen(
        _zeile("prompt1", "prompt", PROMPT, status="bereit", sitzung=ANDERE_SITZUNG)
    )
    welt.store.einfuegen(_zeile("steuer1", "steuer", "senden", ref_id="prompt1"))

    welt.dienst.run_cycle()

    assert welt.store.nachricht(USER, "steuer1").status == "fehler"
    assert welt.store.nachricht(USER, "prompt1").status == "bereit"


def test_abbrechen_beendet_und_markiert(tmp_path: Path) -> None:
    welt = _welt(tmp_path)
    welt.store.einfuegen(_zeile("prompt1", "prompt", PROMPT, status="laeuft"))
    welt.store.einfuegen(_zeile("steuer1", "steuer", "abbrechen", ref_id="prompt1"))

    welt.dienst.run_cycle()

    assert welt.claude.abgebrochen == 1
    assert welt.store.nachricht(USER, "prompt1").status == "fehler"
    assert welt.store.nachricht(USER, "steuer1").status == "fertig"
    system = _rollen(welt.store, "system")[0]
    assert system.text == "abgebrochen" and system.ref_id == "prompt1"


def test_abbrechen_ohne_laufenden_auftrag(tmp_path: Path) -> None:
    welt = _welt(tmp_path)
    welt.store.einfuegen(_zeile("steuer1", "steuer", "abbrechen"))

    welt.dienst.run_cycle()

    assert welt.store.nachricht(USER, "steuer1").status == "fehler"
    assert welt.claude.abgebrochen == 0


def test_neustart_raeumt_laufende_zeilen_auf(tmp_path: Path) -> None:
    welt = _welt(tmp_path)
    welt.store.einfuegen(_zeile("prompt1", "prompt", PROMPT, status="laeuft"))

    welt.dienst.aufraeumen()
    welt.dienst.aufraeumen()

    assert welt.store.nachricht(USER, "prompt1").status == "fehler"
    system = _rollen(welt.store, "system")
    assert len(system) == 1  # feste ID: kein Duplikat
    assert system[0].text == "Dienst neu gestartet"


def test_idempotente_antwortzeilen(tmp_path: Path) -> None:
    welt = _welt(tmp_path, ergebnisse=[ClaudeErgebnis(text="Antwort", session_id="s")])
    prompt_id = feste_id("roh1", "prompt")
    welt.store.einfuegen(_zeile(prompt_id, "prompt", PROMPT, status="bereit"))
    welt.store.einfuegen(_zeile("steuer1", "steuer", "senden", ref_id=prompt_id))
    welt.dienst.run_cycle()
    assert len(_rollen(welt.store, "claude")) == 1

    # Neustart mitten in der Runde: Prompt wieder bereit, Befehl erneut neu.
    welt.store.status_setzen(USER, prompt_id, "bereit")
    welt.store.status_setzen(USER, "steuer1", "neu")
    welt.dienst.run_cycle()

    assert len(_rollen(welt.store, "claude")) == 1
    assert len(_rollen(welt.store, "zusammenfassung")) == 1


def test_claude_fehler_ergeben_systemzeile_ohne_claude_zeile(tmp_path: Path) -> None:
    welt = _welt(tmp_path, claude_fehler=[ClaudeLaufFehler("Zeitlimit erreicht")])
    prompt_id = "prompt1"
    welt.store.einfuegen(_zeile(prompt_id, "prompt", PROMPT, status="bereit"))
    welt.store.einfuegen(_zeile("steuer1", "steuer", "senden", ref_id=prompt_id))

    welt.dienst.run_cycle()

    assert welt.store.nachricht(USER, prompt_id).status == "fehler"
    assert _rollen(welt.store, "claude") == []
    assert "Zeitlimit erreicht" in _rollen(welt.store, "system")[0].text


def test_claude_is_error_ohne_antwortzeile(tmp_path: Path) -> None:
    welt = _welt(
        tmp_path, ergebnisse=[ClaudeErgebnis(text="Fehler", session_id="s", is_error=True)]
    )
    welt.store.einfuegen(_zeile("prompt1", "prompt", PROMPT, status="bereit"))
    welt.store.einfuegen(_zeile("steuer1", "steuer", "senden", ref_id="prompt1"))

    welt.dienst.run_cycle()

    assert welt.store.nachricht(USER, "prompt1").status == "fehler"
    assert _rollen(welt.store, "claude") == []
    assert welt.store.sitzung(USER, SITZUNG).claude_sitzung == "s"
    assert "Claude meldete einen Fehler" in _rollen(welt.store, "system")[0].text


def test_fehlender_projektordner_stoppt_vor_claude(tmp_path: Path) -> None:
    welt = _welt(tmp_path, projekt="gibtsnicht")
    (tmp_path / "gibtsnicht").rmdir()
    welt.store.einfuegen(_zeile("prompt1", "prompt", PROMPT, status="bereit"))
    welt.store.einfuegen(_zeile("steuer1", "steuer", "senden", ref_id="prompt1"))

    welt.dienst.run_cycle()

    assert welt.store.nachricht(USER, "prompt1").status == "fehler"
    assert welt.claude.aufrufe == []
    assert "Projektordner ungültig" in _rollen(welt.store, "system")[0].text


def test_roh_ohne_sitzung_scheitert_sauber(tmp_path: Path) -> None:
    welt = _welt(tmp_path)
    welt.store.einfuegen(_zeile("roh1", "roh", "Text", sitzung=ANDERE_SITZUNG))

    welt.dienst.run_cycle()

    assert welt.store.nachricht(USER, "roh1").status == "fehler"
    assert "Sitzung nicht gefunden" in _rollen(welt.store, "system")[0].text


def test_prompt_bau_fehler(tmp_path: Path) -> None:
    welt = _welt(tmp_path, modell_fehler=[ModellFehler("Netzfehler")])
    welt.store.einfuegen(_zeile("roh1", "roh", "Text"))

    welt.dienst.run_cycle()

    assert welt.store.nachricht(USER, "roh1").status == "fehler"
    assert "Prompt-Bau fehlgeschlagen: ModellFehler" in _rollen(welt.store, "system")[0].text
    assert _rollen(welt.store, "prompt") == []


def test_alle_texte_werden_redigiert(tmp_path: Path) -> None:
    welt = _welt(
        tmp_path, antworten=[f"## Ziel\nNutze {GEHEIM}", ZUSAMMENFASSUNG]
    )
    welt.store.einfuegen(_zeile("roh1", "roh", f"Mein Schlüssel ist {GEHEIM}"))

    welt.dienst.run_cycle()

    prompt = _rollen(welt.store, "prompt")[0]
    assert GEHEIM not in prompt.text
    assert "[REDACTED]" in prompt.text


def test_offene_zeilen_werden_begrenzt(tmp_path: Path) -> None:
    welt = _welt(tmp_path)
    for nummer in range(MAX_OFFEN + 3):
        welt.store.einfuegen(_zeile(f"roh{nummer}", "roh", f"Text {nummer}"))
    welt.dienst.run_cycle()
    assert len(_rollen(welt.store, "prompt")) == MAX_OFFEN
    assert len([z for z in welt.store.zeilen(USER) if z.status == "neu"]) == 3


class _WackelStore(FakeBrueckeStore):
    def __init__(self) -> None:
        super().__init__()
        self.aufrufe = 0

    def offene_nutzerzeilen(self, user_id: str, limit: int = MAX_OFFEN):
        self.aufrufe += 1
        if self.aufrufe <= 2:
            raise OSError("Verbindung weg")
        return super().offene_nutzerzeilen(user_id, limit)


def test_netzfehler_ergeben_backoff_ohne_absturz(tmp_path: Path) -> None:
    store = _WackelStore()
    store.sitzung_anlegen(Sitzung(user_id=USER, id=SITZUNG, projekt="projekt"))
    wartezeiten: list[float] = []

    def warten(sekunden: float) -> bool:
        wartezeiten.append(sekunden)
        return len(wartezeiten) >= 3

    dienst = BrueckeDienst(
        user_id=USER,
        store=store,
        modell=FakeModell([PROMPT, ZUSAMMENFASSUNG]),
        claude=FakeClaudeLauf(),
        projekt_wurzel=tmp_path,
        interval=2.0,
        warten=warten,
    )
    dienst.run_until_stopped()
    assert wartezeiten == [2.0, 4.0, 2.0]


@pytest.mark.parametrize("befehl", ["senden", "abbrechen"])
def test_feste_ids_sind_stabil(befehl: str) -> None:
    assert feste_id("abc", befehl) == feste_id("abc", befehl)
    assert feste_id("abc", befehl) != feste_id("abd", befehl)


class _BlockierLauf:
    """Bleibt im Lauf, bis ``abbrechen`` ihn freigibt."""

    def __init__(self) -> None:
        self.gestartet = threading.Event()
        self.freigabe = threading.Event()
        self.abgebrochen = 0

    def fuehre_aus(self, prompt, arbeitsverzeichnis, *, resume=None):
        self.gestartet.set()
        if not self.freigabe.wait(10):
            raise ClaudeLaufFehler("Zeitlimit")
        return ClaudeErgebnis(text="ok", session_id="s")

    def abbrechen(self) -> None:
        self.abgebrochen += 1
        self.freigabe.set()


def test_abbrechen_waehrend_des_laufs(tmp_path: Path) -> None:
    claude = _BlockierLauf()
    welt = _welt(tmp_path, claude=claude, interval=0.05)
    welt.store.einfuegen(_zeile("prompt1", "prompt", PROMPT, status="bereit"))
    welt.store.einfuegen(_zeile("steuer1", "steuer", "senden", ref_id="prompt1"))

    arbeiter = threading.Thread(target=welt.dienst.run_cycle, daemon=True)
    arbeiter.start()
    assert claude.gestartet.wait(5)
    welt.store.einfuegen(_zeile("abort1", "steuer", "abbrechen", ref_id="prompt1"))
    arbeiter.join(timeout=10)

    assert not arbeiter.is_alive()
    assert claude.abgebrochen == 1
    assert welt.store.nachricht(USER, "prompt1").status == "fehler"
    assert welt.store.nachricht(USER, "abort1").status == "fertig"
    assert _rollen(welt.store, "claude") == []
    assert _rollen(welt.store, "system")[0].text == "abgebrochen"
