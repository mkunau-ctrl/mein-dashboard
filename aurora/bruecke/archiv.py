"""Lokale Zweitkopie aller Brücken-Nachrichten (nur anhängen, eine Datei je Sitzung).

Alles, was der Dienst sieht oder schreibt, wird zusätzlich als JSON-Zeile in
``<datenordner>/archiv/<sitzung>.jsonl`` abgelegt. So geht auch bei einem Ausfall
oder Fehler der Cloud-Datenbank nichts verloren. Fehler beim Archivieren dürfen den
Dienst nie stoppen. Der Ordner steht in ``.gitignore`` (private Inhalte).
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from bruecke.store import BrueckeStore, Nachricht, Sitzung

_log = logging.getLogger("aurora.bruecke.archiv")
_SICHER = re.compile(r"[^A-Za-z0-9_-]")


class ArchivStore:
    """Dekorator um einen ``BrueckeStore``: alles Gesehene/Geschriebene wird mitgeschrieben."""

    def __init__(self, innen: BrueckeStore, ordner: Path) -> None:
        self._innen = innen
        self._ordner = Path(ordner)
        self._gesehen: set[tuple[str, str]] = set()

    # -- Archiv -----------------------------------------------------------
    def _archiviere(self, nachricht: Nachricht) -> None:
        schluessel = (nachricht.id, nachricht.status)
        if schluessel in self._gesehen:
            return
        self._gesehen.add(schluessel)
        try:
            self._ordner.mkdir(parents=True, exist_ok=True)
            name = _SICHER.sub("_", nachricht.sitzung_id)[:80] or "unbekannt"
            zeile = {
                "id": nachricht.id,
                "sitzung_id": nachricht.sitzung_id,
                "rolle": nachricht.rolle,
                "status": nachricht.status,
                "ref_id": nachricht.ref_id,
                "erstellt_am": nachricht.erstellt_am.isoformat(),
                "text": nachricht.text,
            }
            with (self._ordner / f"{name}.jsonl").open("a", encoding="utf-8") as datei:
                datei.write(json.dumps(zeile, ensure_ascii=False) + "\n")
        except OSError as fehler:
            _log.warning("Archiv nicht schreibbar: %s", type(fehler).__name__)

    # -- Durchreichen mit Mitschrift ---------------------------------------
    def offene_nutzerzeilen(self, *args: Any, **kwargs: Any) -> list[Nachricht]:
        zeilen = self._innen.offene_nutzerzeilen(*args, **kwargs)
        for zeile in zeilen:
            self._archiviere(zeile)
        return zeilen

    def einfuegen(self, nachricht: Nachricht) -> None:
        self._innen.einfuegen(nachricht)
        self._archiviere(nachricht)

    def nachricht(self, user_id: str, nachricht_id: str) -> Nachricht | None:
        return self._innen.nachricht(user_id, nachricht_id)

    def status_setzen(self, *args: Any, **kwargs: Any) -> Any:
        return self._innen.status_setzen(*args, **kwargs)

    def verlauf(self, *args: Any, **kwargs: Any) -> Sequence[Nachricht]:
        return self._innen.verlauf(*args, **kwargs)

    def sitzung(self, user_id: str, sitzung_id: str) -> Sitzung | None:
        return self._innen.sitzung(user_id, sitzung_id)

    def claude_sitzung_speichern(self, *args: Any, **kwargs: Any) -> Any:
        return self._innen.claude_sitzung_speichern(*args, **kwargs)

    def laufende(self, user_id: str) -> list[Nachricht]:
        return self._innen.laufende(user_id)

    def close(self) -> None:
        schliesse = getattr(self._innen, "close", None)
        if callable(schliesse):
            schliesse()
