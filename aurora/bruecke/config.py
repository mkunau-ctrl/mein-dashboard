"""Einstellungen und Grenzen des Brücken-Dienstes (B2, T1).

Die Zugangsdaten stehen in ``.env.bruecke`` (Brücken-Datenbank) und ``.env``
(Nutzer-ID, OpenRouter-Schlüssel). Der Dienst liest beide Dateien selbst mit
einem einfachen ``KEY=VALUE``-Parser. Fehlermeldungen nennen nur Variablen-
namen, **nie** Werte.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

#: Projektwurzel, unter der die wählbaren Claude-Projekte liegen.
PROJEKT_WURZEL_ENV = "AURORA_BRUECKE_PROJEKT_WURZEL"
PROJEKT_WURZEL_STANDARD = Path(r"C:\Users\PC\Projekte")
DATENORDNER_ENV = "AURORA_BRUECKE_DATENORDNER"
TAGESLIMIT_ENV = "AURORA_BRUECKE_TAGESLIMIT"

BRUECKE_ENV_DATEI = ".env.bruecke"
DASHBOARD_ENV_DATEI = ".env"

DATABASE_URL_ENV = "AURORA_BRUECKE_DATABASE_URL"
USER_ID_ENV = "AURORA_DASHBOARD_USER_ID"
OPENROUTER_ENVS: tuple[str, ...] = ("OPENROUTER_API_KEY", "TALKME_OPENROUTER_KEY")

# -- Grenzen (Plan B2) ------------------------------------------------
MAX_OFFEN = 10
VERLAUF_MAX = 12
VERLAUF_ZEICHEN = 800
VERLAUF_FUER_MODELL = 6
MAX_FRAGEN = 8
EINTRAG_MAX = 300
VORLESETEXT_MAX_WOERTER = 120
ROHTEXT_MAX = 8000
TAGESLIMIT_STANDARD = 300
AUSGABE_MAX = 60_000
PROJEKT_MUSTER = re.compile(r"[A-Za-z0-9_-]{1,60}")

_ENV_ZEILE = re.compile(r"^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")


class KonfigurationsFehler(RuntimeError):
    """Einstellungen fehlen oder sind unbrauchbar (ohne Werte im Text)."""


class ProjektPfadFehler(ValueError):
    """Der Projektname oder der daraus gebildete Ordner ist nicht erlaubt."""


def _wert_bereinigen(roh: str) -> str:
    """Entfernt Hochkommas und Kommentare von einem ``KEY=VALUE``-Wert."""
    wert = roh.strip()
    if wert[:1] in ("'", '"'):
        hochkomma = wert[0]
        ende = wert.find(hochkomma, 1)
        if ende > 0:
            return wert[1:ende]
        return wert[1:]
    for marker in (" #", "\t#"):
        stelle = wert.find(marker)
        if stelle >= 0:
            wert = wert[:stelle]
    return wert.strip()


def parse_env_text(text: str) -> dict[str, str]:
    """Liest ein einfaches ``KEY=VALUE``-Format (Kommentare, Hochkommas)."""
    werte: dict[str, str] = {}
    for zeile in text.splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#"):
            continue
        treffer = _ENV_ZEILE.match(zeile)
        if treffer is None:
            continue
        werte[treffer.group(1)] = _wert_bereinigen(treffer.group(2))
    return werte


def lade_env_dateien(
    pfade: Sequence[Path],
    env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Liest die Dateien; bereits gesetzte Umgebungswerte haben Vorrang."""
    werte = dict(os.environ if env is None else env)
    for pfad in pfade:
        try:
            inhalt = Path(pfad).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for name, wert in parse_env_text(inhalt).items():
            werte.setdefault(name, wert)
    return werte


@dataclass(frozen=True, slots=True)
class Einstellungen:
    """Geprüfte Verbindungs- und Laufzeiteinstellungen."""

    database_url: str
    user_id: str
    openrouter_key: str
    projekt_wurzel: Path
    datenordner: Path
    tageslimit: int = TAGESLIMIT_STANDARD


def lade_einstellungen(
    *,
    wurzel: Path | None = None,
    env: Mapping[str, str] | None = None,
) -> Einstellungen:
    """Lädt ``.env.bruecke`` und ``.env``; fehlende Variablen nennen nur Namen."""
    basis = Path(wurzel) if wurzel is not None else Path.cwd()
    werte = lade_env_dateien(
        [basis / BRUECKE_ENV_DATEI, basis / DASHBOARD_ENV_DATEI], env
    )

    fehlend = [
        name
        for name in (DATABASE_URL_ENV, USER_ID_ENV)
        if not werte.get(name, "").strip()
    ]
    openrouter_key = next(
        (werte[name].strip() for name in OPENROUTER_ENVS if werte.get(name, "").strip()),
        "",
    )
    if not openrouter_key:
        fehlend.append(" oder ".join(OPENROUTER_ENVS))
    if fehlend:
        raise KonfigurationsFehler("Fehlende Einstellungen: " + ", ".join(fehlend))

    tageslimit_text = werte.get(TAGESLIMIT_ENV, "").strip()
    try:
        tageslimit = int(tageslimit_text) if tageslimit_text else TAGESLIMIT_STANDARD
    except ValueError as fehler:
        raise KonfigurationsFehler(
            f"Ungültiger Wert für {TAGESLIMIT_ENV} (Zahl erwartet)"
        ) from fehler
    if tageslimit < 1:
        raise KonfigurationsFehler(f"Ungültiger Wert für {TAGESLIMIT_ENV} (mindestens 1)")

    wurzel_text = werte.get(PROJEKT_WURZEL_ENV, "").strip()
    daten_text = werte.get(DATENORDNER_ENV, "").strip()
    return Einstellungen(
        database_url=werte[DATABASE_URL_ENV].strip(),
        user_id=werte[USER_ID_ENV].strip(),
        openrouter_key=openrouter_key,
        projekt_wurzel=Path(wurzel_text) if wurzel_text else PROJEKT_WURZEL_STANDARD,
        datenordner=Path(daten_text) if daten_text else Path(__file__).resolve().parent,
        tageslimit=tageslimit,
    )


def arbeitsverzeichnis(wurzel: str | Path, projekt: str) -> Path:
    """Prüft den Projektnamen und liefert den Ordner **unter** der Wurzel.

    Erlaubt sind nur ``[A-Za-z0-9_-]{1,60}``. Nach ``resolve()`` muss der
    Ordner echt unter der Wurzel liegen (kein ``..``, kein Symlink-Ausbruch)
    und existieren. Das leere Projekt ist nie erlaubt.
    """
    if not isinstance(projekt, str) or PROJEKT_MUSTER.fullmatch(projekt) is None:
        raise ProjektPfadFehler("Projektname ungültig")
    basis = Path(wurzel).resolve()
    if not basis.is_dir():
        raise ProjektPfadFehler("Projektwurzel ist kein Ordner")
    ziel = (basis / projekt).resolve()
    try:
        ziel.relative_to(basis)
    except ValueError as fehler:
        raise ProjektPfadFehler("Projekt liegt außerhalb der Projektwurzel") from fehler
    if ziel == basis:
        raise ProjektPfadFehler("Projekt darf nicht die Wurzel selbst sein")
    if not ziel.is_dir():
        raise ProjektPfadFehler("Projektordner existiert nicht")
    return ziel
