"""Hauptschleife des Brücken-Dienstes (B2, T4).

Je Zyklus werden höchstens zehn offene Nutzerzeilen (``roh``/``steuer``,
Status ``neu``) abgearbeitet – eine Aufgabe zur Zeit:

1. ``roh`` → DeepSeek baut einen Prompt (``entwurf``; bei ``auto_senden``
   direkt ``bereit`` und weiter wie „senden“).
2. ``steuer senden`` → lokaler Claude-Lauf im Planmodus, Antwort und
   Zusammenfassung als eigene Zeilen.
3. ``steuer abbrechen`` → laufenden Lauf beenden, Prompt ``fehler``.

Antwortzeilen bekommen feste UUIDv5-IDs (Quellzeile + Rolle), damit ein
Neustart nichts doppelt anlegt. Alle Texte werden vor dem Schreiben
redigiert. Netzfehler sind nie fatal (Backoff bis 60 s, Log nur beim Wechsel).
"""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Callable
from pathlib import Path

from bruecke.claude_lauf import ClaudeErgebnis, ClaudeLauf, ClaudeLaufFehler
from bruecke.config import (
    MAX_OFFEN,
    VERLAUF_MAX,
    ProjektPfadFehler,
    arbeitsverzeichnis,
)
from bruecke.openrouter import Modell, ModellFehler
from bruecke.prompt_bau import PromptFehler, Verlaufszeile, baue_prompt
from bruecke.store import BrueckeStore, Nachricht
from bruecke.zusammenfassung import Zusammenfasser
from core.logging import redact

_log = logging.getLogger("aurora.bruecke.dienst")

POLLING_S = 2.0
BACKOFF_START_S = 2.0
BACKOFF_MAX_S = 60.0
TEXT_MAX = 60_000
UUID_NAMESPACE = uuid.UUID("6ba7b811-9dad-11d1-80b4-00c04fd430c8")

STEUER_SENDEN = "senden"
STEUER_ABBRECHEN = "abbrechen"


def feste_id(quelle_id: str, rolle: str) -> str:
    """Stabile UUIDv5 aus Quellzeilen-ID und Rolle (Idempotenz)."""
    return str(uuid.uuid5(UUID_NAMESPACE, f"bruecke:{quelle_id}:{rolle}"))


def _sicher(text: str) -> str:
    return redact(text)[:TEXT_MAX]


class BrueckeDienst:
    """Pollt die Brückentabellen und führt die Runden aus."""

    def __init__(
        self,
        *,
        user_id: str,
        store: BrueckeStore,
        modell: Modell,
        claude: ClaudeLauf,
        projekt_wurzel: str | Path,
        interval: float = POLLING_S,
        warten: Callable[[float], bool] | None = None,
    ) -> None:
        self._user_id = user_id
        self._store = store
        self._modell = modell
        self._claude = claude
        self._wurzel = Path(projekt_wurzel)
        self._interval = max(0.1, float(interval))
        self._warten = warten
        self._stop = threading.Event()
        self._zusammenfasser = Zusammenfasser(modell)

    # -- Steuerung -----------------------------------------------------
    def request_stop(self) -> None:
        self._stop.set()

    def run_until_stopped(self) -> None:
        """Schleife mit Backoff; Verbindungsfehler beenden den Dienst nicht."""
        self.aufraeumen()
        versuch = 0
        verbunden: bool | None = None
        while not self._stop.is_set():
            try:
                self.run_cycle()
            except Exception as fehler:  # noqa: BLE001 – Dienst läuft weiter
                if verbunden is not False:
                    _log.warning("Bruecke getrennt: %s", type(fehler).__name__)
                    verbunden = False
                warte = min(BACKOFF_MAX_S, BACKOFF_START_S * (2**versuch))
                versuch += 1
            else:
                if verbunden is not True:
                    _log.info("Bruecke verbunden")
                    verbunden = True
                warte = self._interval
                versuch = 0
            if self._pause(warte):
                return

    def _pause(self, sekunden: float) -> bool:
        if self._warten is not None:
            return bool(self._warten(sekunden))
        return self._stop.wait(sekunden)

    # -- Start-Aufräumen ----------------------------------------------
    def aufraeumen(self) -> None:
        """Setzt liegengebliebene ``laeuft``-Zeilen auf ``fehler``."""
        for zeile in self._store.laufende(self._user_id):
            self._store.status_setzen(self._user_id, zeile.id, "fehler")
            self._systemzeile(
                zeile.sitzung_id,
                zeile.id,
                "Dienst neu gestartet",
                schluessel="neustart",
            )

    # -- Zyklus --------------------------------------------------------
    def run_cycle(self) -> None:
        zeilen = self._store.offene_nutzerzeilen(self._user_id, MAX_OFFEN)
        for zeile in zeilen[:MAX_OFFEN]:
            if zeile.rolle == "roh":
                self._roh(zeile)
            elif zeile.rolle == "steuer":
                self._steuer(zeile)

    def _roh(self, zeile: Nachricht) -> None:
        self._store.status_setzen(self._user_id, zeile.id, "fertig")
        sitzung = self._store.sitzung(self._user_id, zeile.sitzung_id)
        if sitzung is None:
            self._scheitern(zeile, "Sitzung nicht gefunden", schluessel="sitzung")
            return
        verlauf = [
            Verlaufszeile(rolle=alt.rolle, text=alt.text)
            for alt in self._store.verlauf(self._user_id, zeile.sitzung_id, VERLAUF_MAX)
            if alt.id != zeile.id
        ]
        try:
            prompt = baue_prompt(self._modell, zeile.text, verlauf)
        except (ModellFehler, PromptFehler) as fehler:
            self._scheitern(
                zeile, f"Prompt-Bau fehlgeschlagen: {type(fehler).__name__}", "prompt"
            )
            return
        prompt_zeile = Nachricht(
            user_id=self._user_id,
            id=feste_id(zeile.id, "prompt"),
            sitzung_id=zeile.sitzung_id,
            rolle="prompt",
            text=_sicher(prompt),
            status="entwurf",
            ref_id=zeile.id,
        )
        self._store.einfuegen(prompt_zeile)
        if sitzung.auto_senden:
            self._store.status_setzen(self._user_id, prompt_zeile.id, "bereit")
            self._sende(prompt_zeile)

    def _steuer(self, zeile: Nachricht) -> None:
        befehl = zeile.text.strip()
        if befehl == STEUER_ABBRECHEN:
            self._abbrechen(zeile)
            return
        if befehl != STEUER_SENDEN:
            self._steuer_fehler(zeile, "Unbekannter Befehl")
            return
        prompt = (
            self._store.nachricht(self._user_id, zeile.ref_id)
            if zeile.ref_id
            else None
        )
        if (
            prompt is None
            or prompt.rolle != "prompt"
            or prompt.sitzung_id != zeile.sitzung_id
            or prompt.status not in ("entwurf", "bereit")
        ):
            self._steuer_fehler(zeile, "Steuerzeile verweist auf keinen Prompt-Entwurf")
            return
        self._store.status_setzen(self._user_id, zeile.id, "fertig")
        self._sende(prompt)

    def _abbrechen(self, zeile: Nachricht) -> None:
        ziel = (
            self._store.nachricht(self._user_id, zeile.ref_id)
            if zeile.ref_id
            else None
        )
        if ziel is not None and (
            ziel.rolle != "prompt" or ziel.sitzung_id != zeile.sitzung_id
        ):
            ziel = None
        if ziel is None:
            laufende = [
                offen
                for offen in self._store.laufende(self._user_id)
                if offen.sitzung_id == zeile.sitzung_id and offen.rolle == "prompt"
            ]
            ziel = laufende[-1] if laufende else None
        if ziel is None:
            self._steuer_fehler(zeile, "Kein laufender Auftrag")
            return
        self._claude.abbrechen()
        self._store.status_setzen(self._user_id, ziel.id, "fehler")
        self._systemzeile(ziel.sitzung_id, ziel.id, "abgebrochen", schluessel="abbrechen")
        self._store.status_setzen(self._user_id, zeile.id, "fertig")

    def _sende(self, prompt: Nachricht) -> None:
        sitzung = self._store.sitzung(self._user_id, prompt.sitzung_id)
        if sitzung is None:
            self._scheitern(prompt, "Sitzung nicht gefunden", schluessel="sitzung")
            return
        try:
            ordner = arbeitsverzeichnis(self._wurzel, sitzung.projekt)
        except ProjektPfadFehler:
            self._scheitern(prompt, "Projektordner ungültig", schluessel="projekt")
            return
        self._store.status_setzen(self._user_id, prompt.id, "laeuft")
        ergebnis_box: list[ClaudeErgebnis] = []
        fehler_box: list[Exception] = []
        fertig = threading.Event()

        def lauf() -> None:
            try:
                ergebnis_box.append(
                    self._claude.fuehre_aus(
                        prompt.text, ordner, resume=sitzung.claude_sitzung
                    )
                )
            except Exception as fehler:  # noqa: BLE001 – wird unten eingeordnet
                fehler_box.append(fehler)
            finally:
                fertig.set()

        arbeiter = threading.Thread(target=lauf, name="bruecke-claude", daemon=True)
        arbeiter.start()
        if self._warte_mit_abbrechen(fertig, prompt.sitzung_id):
            arbeiter.join(timeout=10)
            self._store.status_setzen(self._user_id, prompt.id, "fehler")
            self._systemzeile(
                prompt.sitzung_id, prompt.id, "abgebrochen", schluessel="abbrechen"
            )
            return
        if fehler_box:
            fehler = fehler_box[0]
            if isinstance(fehler, ClaudeLaufFehler):
                grund = f"Claude-Fehler: {_sicher(str(fehler))[:300]}"
            else:
                grund = f"Claude-Fehler: {type(fehler).__name__}"
            self._scheitern(prompt, grund, schluessel="claude")
            return
        ergebnis = ergebnis_box[0]
        if ergebnis.session_id:
            self._store.claude_sitzung_speichern(
                self._user_id, prompt.sitzung_id, ergebnis.session_id
            )
        if ergebnis.is_error:
            self._scheitern(
                prompt, "Claude meldete einen Fehler", schluessel="claude-fehler"
            )
            return

        claude_zeile = Nachricht(
            user_id=self._user_id,
            id=feste_id(prompt.id, "claude"),
            sitzung_id=prompt.sitzung_id,
            rolle="claude",
            text=_sicher(ergebnis.text),
            status="fertig",
            ref_id=prompt.id,
        )
        self._store.einfuegen(claude_zeile)
        try:
            zusammenfassung = self._zusammenfasser.fasse_zusammen(ergebnis.text)
            zusammenfassung_text = _sicher(zusammenfassung.als_json())
        except Exception as fehler:  # noqa: BLE001 – Rückfall schreibt trotzdem
            zusammenfassung_text = _sicher(
                f'{{"verstanden": "Zusammenfassung fehlgeschlagen: '
                f'{type(fehler).__name__}", "fragen": [], "du_musst": [], '
                f'"entscheidungen": [], "vorlesetext": ""}}'
            )
        self._store.einfuegen(
            Nachricht(
                user_id=self._user_id,
                id=feste_id(claude_zeile.id, "zusammenfassung"),
                sitzung_id=prompt.sitzung_id,
                rolle="zusammenfassung",
                text=zusammenfassung_text,
                status="fertig",
                ref_id=claude_zeile.id,
            )
        )
        self._store.status_setzen(self._user_id, prompt.id, "fertig")

    def _warte_mit_abbrechen(
        self, fertig: threading.Event, sitzung_id: str
    ) -> bool:
        """Wartet auf den Lauf und verarbeitet ``abbrechen`` schon währenddessen."""
        while not fertig.wait(self._interval):
            for steuerzeile in self._store.offene_nutzerzeilen(
                self._user_id, MAX_OFFEN
            ):
                if (
                    steuerzeile.rolle == "steuer"
                    and steuerzeile.sitzung_id == sitzung_id
                    and steuerzeile.text.strip() == STEUER_ABBRECHEN
                ):
                    self._store.status_setzen(
                        self._user_id, steuerzeile.id, "fertig"
                    )
                    self._claude.abbrechen()
                    return True
            if self._stop.is_set():
                self._claude.abbrechen()
                return True
        return False

    # -- Hilfen --------------------------------------------------------
    def _systemzeile(
        self,
        sitzung_id: str,
        ref_id: str | None,
        text: str,
        *,
        schluessel: str,
    ) -> None:
        quelle = ref_id or sitzung_id
        self._store.einfuegen(
            Nachricht(
                user_id=self._user_id,
                id=feste_id(quelle, f"system:{schluessel}"),
                sitzung_id=sitzung_id,
                rolle="system",
                text=_sicher(text),
                status="fertig",
                ref_id=ref_id,
            )
        )

    def _steuer_fehler(self, zeile: Nachricht, grund: str) -> None:
        self._store.status_setzen(self._user_id, zeile.id, "fehler")
        self._systemzeile(
            zeile.sitzung_id,
            zeile.id,
            f"Steuerzeile ungültig: {grund}",
            schluessel=f"steuer:{grund[:40]}",
        )

    def _scheitern(self, zeile: Nachricht, grund: str, schluessel: str) -> None:
        self._store.status_setzen(self._user_id, zeile.id, "fehler")
        self._systemzeile(
            zeile.sitzung_id,
            zeile.id,
            f"{grund}",
            schluessel=schluessel,
        )


__all__ = [
    "BACKOFF_MAX_S",
    "BACKOFF_START_S",
    "BrueckeDienst",
    "POLLING_S",
    "feste_id",
]
