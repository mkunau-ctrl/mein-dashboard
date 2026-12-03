"""Startlogik des Brücken-Dienstes (B2, T5).

Liegt im Paket ``bruecke`` und wird vom Windows-Starter
``scripts/bruecke_dienst.py`` per ``runpy`` aufgerufen. Der Starter importiert
das Paket bewusst nicht statisch: ``bruecke`` läuft nur auf Windows und gehört
nicht ins Docker-Image des Workers.
"""

from __future__ import annotations

import logging
import signal
import sys
from pathlib import Path

from bruecke.archiv import ArchivStore
from bruecke.claude_lauf import SubprocessClaudeLauf
from bruecke.config import KonfigurationsFehler, lade_einstellungen
from bruecke.dienst import BrueckeDienst
from bruecke.openrouter import Nutzungszaehler, OpenRouterModell
from bruecke.store import PostgresBrueckeStore
from core.logging import setup_logging

_log = logging.getLogger("aurora.bruecke")
LOG_DATEI = Path("logs") / "bruecke.log"
NUTZUNGSDATEI = "nutzung.json"


def main() -> int:
    setup_logging(log_file=LOG_DATEI)
    try:
        einstellungen = lade_einstellungen(wurzel=Path.cwd())
    except KonfigurationsFehler as fehler:
        # Die Meldung enthält nur Variablennamen, keine Werte.
        print(f"Bruecke nicht gestartet: {fehler}", file=sys.stderr)
        _log.error("Bruecke nicht gestartet: %s", fehler)
        return 2

    speicher = ArchivStore(
        PostgresBrueckeStore(einstellungen.database_url),
        einstellungen.datenordner / "archiv",
    )
    modell = OpenRouterModell(
        einstellungen.openrouter_key,
        nutzung=Nutzungszaehler(
            einstellungen.datenordner / NUTZUNGSDATEI,
            einstellungen.tageslimit,
        ),
    )
    claude = SubprocessClaudeLauf()
    dienst = BrueckeDienst(
        user_id=einstellungen.user_id,
        store=speicher,
        modell=modell,
        claude=claude,
        projekt_wurzel=einstellungen.projekt_wurzel,
    )

    def beenden(_signum: int, _rahmen: object) -> None:
        dienst.request_stop()

    for name in ("SIGINT", "SIGTERM"):
        signalnummer = getattr(signal, name, None)
        if signalnummer is not None:
            try:
                signal.signal(signalnummer, beenden)
            except (OSError, ValueError):
                pass

    _log.info("Bruecke startet")
    try:
        dienst.run_until_stopped()
    finally:
        speicher.close()
        modell.close()
    _log.info("Bruecke beendet")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
