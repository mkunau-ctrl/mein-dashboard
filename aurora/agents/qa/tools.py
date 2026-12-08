"""Werkzeuge für eigenständige QA-Prüfungen (Etappe E7).

QA liest Dateien und führt Tests selbst aus. Die Standardfunktionen sind
echte Werkzeuge; Tests injizieren Fakes und führen nichts aus.
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from core.logging import redact

MAX_AUSGABE = 4000

# Nur Test-/Prüfwerkzeuge dürfen laufen; alles andere wird abgelehnt (kein beliebiger Befehl).
ERLAUBTE_PROGRAMME = frozenset(
    {"python", "python3", "pytest", "ruff", "npm", "npx", "node", "tsc", "vitest", "eslint"}
)
_GEHEIM_NAME = re.compile(
    r"(?i)(key|token|secret|password|passwd|pwd|credential|authorization|dsn|database_url|cookie)"
)
_ERLAUBTE_UMGEBUNG = frozenset(
    {"PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "HOME",
     "USERPROFILE", "LANG", "LC_ALL", "PYTHONPATH", "VIRTUAL_ENV", "NODE_ENV", "CI"}
)


class EvidenceError(ValueError):
    """Ein Nachweis konnte nicht erhoben werden."""


@dataclass(frozen=True, slots=True)
class TestRunResult:
    """Ergebnis eines selbst ausgeführten Testlaufs."""

    command: tuple[str, ...]
    passed: bool
    returncode: int = 0
    output: str = ""


def read_text(path: str, *, root: Path) -> str:
    """Liest eine Datei ausschließlich innerhalb der Projektwurzel."""
    wurzel = Path(root).resolve()
    ziel = (wurzel / path).resolve()
    if ziel != wurzel and not ziel.is_relative_to(wurzel):
        raise EvidenceError(f"Pfad liegt außerhalb der Projektwurzel: {path!r}")
    return ziel.read_text(encoding="utf-8")


def saubere_umgebung(quelle: Mapping[str, str] | None = None) -> dict[str, str]:
    """Gibt dem Kindprozess nur harmlose Variablen; Schlüssel und Tokens bleiben draußen."""
    umgebung = os.environ if quelle is None else quelle
    return {
        name: wert
        for name, wert in umgebung.items()
        if name.upper() in _ERLAUBTE_UMGEBUNG and not _GEHEIM_NAME.search(name)
    }


def _programmname(command0: str) -> str:
    name = Path(command0).name.lower()
    for endung in (".exe", ".cmd", ".bat", ".ps1"):
        if name.endswith(endung):
            name = name[: -len(endung)]
    return name


def run_command(
    command: Sequence[str],
    *,
    cwd: Path,
    timeout_s: float = 120.0,
) -> TestRunResult:
    """Führt einen Testbefehl aus und wertet nur den echten Rückgabewert."""
    args = tuple(str(teil) for teil in command)
    if not args:
        raise EvidenceError("Leerer Testbefehl")
    if _programmname(args[0]) not in ERLAUBTE_PROGRAMME:
        raise EvidenceError(f"Programm nicht erlaubt: {Path(args[0]).name!r}")
    try:
        ergebnis = subprocess.run(  # noqa: S603 – feste, vom Agenten gewählte Liste
            list(args),
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
            env=saubere_umgebung(),
        )
    except (OSError, subprocess.TimeoutExpired) as fehler:
        raise EvidenceError(f"Testbefehl nicht ausführbar: {type(fehler).__name__}") from fehler
    ausgabe = redact((ergebnis.stdout + ergebnis.stderr)[-MAX_AUSGABE:])
    return TestRunResult(
        command=args,
        passed=ergebnis.returncode == 0,
        returncode=ergebnis.returncode,
        output=ausgabe,
    )


FileReader = Callable[[str], str]
TestRunner = Callable[[tuple[str, ...]], TestRunResult]
