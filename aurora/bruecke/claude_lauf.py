"""Lokaler Claude-Code-Lauf im Planmodus (B2, T3).

Der Prompt geht **nur über stdin** an ``claude`` – nie als Kommandozeilen-
argument und nie über eine Shell. Immer ``--permission-mode plan``; Ausführen
ist Etappe B5. Nach dem Zeitlimit wird der ganze Prozessbaum beendet.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from bruecke.config import AUSGABE_MAX, arbeitsverzeichnis

ZEITLIMIT_S = 1200.0
PLANMODUS = "plan"

#: Variablen, die ein Claude-Kindprozess nie erben soll: Schlüssel/Zugangsdaten des
#: Dienstes und alles, was ``claude`` auf einen anderen Anbieter oder auf API-Abrechnung
#: umlenken würde (Abo-Anmeldung soll gelten).
_GESPERRTE_PRAEFIXE = (
    "ANTHROPIC_", "OPENROUTER_", "AURORA_", "DEEPSEEK_", "POSTGRES_", "SUPABASE_", "TALKME_",
)
_GESPERRTE_TEILE = ("KEY", "SECRET", "PASSWORD", "PASSWD", "TOKEN", "DATABASE_URL")
_ERLAUBT = frozenset({"CLAUDE_CODE_OAUTH_TOKEN"})


def bereinigte_umgebung(env: dict[str, str] | None = None) -> dict[str, str]:
    """Kopie der Umgebung ohne Schlüssel und ohne Anbieter-Umleitungen."""
    quelle = os.environ if env is None else env
    ergebnis: dict[str, str] = {}
    for name, wert in quelle.items():
        gross = name.upper()
        if gross in _ERLAUBT:
            ergebnis[name] = wert
            continue
        if gross.startswith(_GESPERRTE_PRAEFIXE) or any(t in gross for t in _GESPERRTE_TEILE):
            continue
        ergebnis[name] = wert
    return ergebnis
_BEENDEN_S = 5.0


class ClaudeLaufFehler(RuntimeError):
    """Der Claude-Lauf ist fehlgeschlagen (Text ohne Pfade/Geheimnisse)."""


@dataclass(frozen=True, slots=True)
class ClaudeErgebnis:
    """Ergebnis eines ``claude -p``-Laufs."""

    text: str
    session_id: str | None = None
    is_error: bool = False


@runtime_checkable
class ClaudeLauf(Protocol):
    """Port für den lokalen Claude-Aufruf; Tests nutzen :class:`FakeClaudeLauf`."""

    def fuehre_aus(
        self,
        prompt: str,
        arbeitsverzeichnis: Path,
        *,
        resume: str | None = None,
    ) -> ClaudeErgebnis: ...

    def abbrechen(self) -> None: ...


class FakeClaudeLauf:
    """Skriptbarer Lauf für Tests – startet keinen Prozess."""

    def __init__(
        self,
        ergebnisse: list[ClaudeErgebnis] | None = None,
        fehler: list[Exception] | None = None,
    ) -> None:
        self.aufrufe: list[dict[str, object]] = []
        self.abgebrochen = 0
        self._ergebnisse = list(ergebnisse or [])
        self._fehler = list(fehler or [])

    def fuehre_aus(
        self,
        prompt: str,
        arbeitsverzeichnis: Path,
        *,
        resume: str | None = None,
    ) -> ClaudeErgebnis:
        self.aufrufe.append(
            {"prompt": prompt, "arbeitsverzeichnis": Path(arbeitsverzeichnis), "resume": resume}
        )
        if self._fehler:
            raise self._fehler.pop(0)
        if self._ergebnisse:
            return self._ergebnisse.pop(0)
        return ClaudeErgebnis(text="Plan: so vorgehen.")

    def abbrechen(self) -> None:
        self.abgebrochen += 1


class SubprocessClaudeLauf:
    """Startet ``claude`` als Unterprozess (stdin-Prompt, Planmodus)."""

    def __init__(
        self,
        claude_pfad: str | Sequence[str] | None = None,
        *,
        timeout: float = ZEITLIMIT_S,
    ) -> None:
        if claude_pfad is None:
            gefunden = shutil.which("claude")
            self._prefix: tuple[str, ...] | None = (gefunden,) if gefunden else None
        elif isinstance(claude_pfad, str):
            self._prefix = (claude_pfad,)
        else:
            self._prefix = tuple(str(teil) for teil in claude_pfad)
        self._timeout = float(timeout)
        self._sperre = threading.RLock()
        self._prozess: subprocess.Popen[str] | None = None

    def befehl(self, *, resume: str | None = None) -> list[str]:
        """Baut die Argumentliste; der Prompt ist bewusst **nicht** dabei."""
        if self._prefix is None:
            raise ClaudeLaufFehler("claude nicht gefunden")
        befehl = [
            *self._prefix,
            "-p",
            "--output-format",
            "json",
            "--permission-mode",
            PLANMODUS,
        ]
        if resume:
            befehl.extend(("--resume", resume))
        return befehl

    def fuehre_aus(
        self,
        prompt: str,
        arbeitsverzeichnis: Path,
        *,
        resume: str | None = None,
    ) -> ClaudeErgebnis:
        befehl = self.befehl(resume=resume)
        ordner = Path(arbeitsverzeichnis)
        if not ordner.is_dir():
            raise ClaudeLaufFehler("Arbeitsordner fehlt")
        optionen: dict[str, object] = {
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
            "text": True,
            "encoding": "utf-8",
            "errors": "replace",
            "cwd": str(ordner),
            "env": bereinigte_umgebung(),
        }
        if os.name == "nt":
            optionen["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        else:
            optionen["start_new_session"] = True
        with self._sperre:
            prozess = subprocess.Popen(befehl, **optionen)  # type: ignore[arg-type]
            self._prozess = prozess
        try:
            stdout, _stderr = prozess.communicate(prompt, timeout=self._timeout)
        except subprocess.TimeoutExpired as fehler:
            self._beenden(prozess)
            try:
                prozess.communicate(timeout=_BEENDEN_S)
            except (subprocess.TimeoutExpired, OSError):
                pass
            raise ClaudeLaufFehler("Zeitlimit erreicht") from fehler
        finally:
            with self._sperre:
                if self._prozess is prozess:
                    self._prozess = None
        return self._parse(stdout or "")

    def abbrechen(self) -> None:
        with self._sperre:
            prozess = self._prozess
        if prozess is not None and prozess.poll() is None:
            self._beenden(prozess)

    @staticmethod
    def _beenden(prozess: subprocess.Popen[str]) -> None:
        if prozess.poll() is not None:
            return
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/T", "/F", "/PID", str(prozess.pid)],
                capture_output=True,
                check=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        else:
            try:
                os.killpg(os.getpgid(prozess.pid), 9)
            except (ProcessLookupError, PermissionError, OSError):
                try:
                    prozess.kill()
                except OSError:
                    pass

    @staticmethod
    def _parse(ausgabe: str) -> ClaudeErgebnis:
        try:
            daten = json.loads(ausgabe)
        except ValueError as fehler:
            raise ClaudeLaufFehler("Claude-Ausgabe ist kein JSON") from fehler
        if not isinstance(daten, dict):
            raise ClaudeLaufFehler("Claude-Ausgabe ist kein Objekt")
        text = daten.get("result")
        if not isinstance(text, str) or not text.strip():
            raise ClaudeLaufFehler("Claude-Ausgabe ohne result")
        session_id = daten.get("session_id")
        return ClaudeErgebnis(
            text=text[:AUSGABE_MAX],
            session_id=session_id if isinstance(session_id, str) and session_id else None,
            is_error=bool(daten.get("is_error", False)),
        )


# Re-Export für Aufrufer, die nur den Lauf kennen.
__all__ = [
    "ClaudeErgebnis",
    "ClaudeLauf",
    "ClaudeLaufFehler",
    "FakeClaudeLauf",
    "SubprocessClaudeLauf",
    "arbeitsverzeichnis",
]
