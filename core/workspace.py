"""Freigegebener Workspace und Git-Regeln des Developers (Etappe E15, T1).

Der Developer schreibt ausschließlich unterhalb einer Workspace-Wurzel, je
Projekt in einem eigenen Ordner. Die Regeln sind deterministisch und ohne
Modell: geprüft wird **zuerst alles**, geschrieben erst danach. Ein einziger
Verstoß lehnt den ganzen Auftrag ab.

Git läuft nur innerhalb des Workspace, nur über feste, argumentweise Listen
(kein Shell) und nur mit erlaubten Unterbefehlen. Push, Remote, Konfiguration,
``reset --hard`` und ``clean`` sind technisch gesperrt.
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from agents.developer.tools import require_branch

WORKSPACE_ROOT_ENV = "AURORA_WORKSPACE_ROOT"
DEFAULT_WORKSPACE_ROOT = "/workspaces"
JOB_ID_MUSTER = re.compile(r"[a-f0-9-]{8,64}")
PROJEKT_MUSTER = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")

MAX_DATEIEN = 10
MAX_ZEICHEN = 100_000

ERLAUBTE_ENDUNGEN = frozenset(
    {
        ".py", ".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".cfg", ".ini",
        ".js", ".ts", ".css", ".html", ".sql", ".sh",
    }
)
ERLAUBTE_NAMEN = frozenset({"Makefile", "Dockerfile", "LICENSE", "README"})
_PFAD_ZEICHEN = re.compile(r"[A-Za-z0-9_./-]+")
_PUNKT_SEGMENTE = frozenset({"", "."})

#: Nur diese Unterbefehle werden überhaupt gestartet.
ERLAUBTE_GIT_BEFEHLE = frozenset(
    {"init", "checkout", "switch", "symbolic-ref", "rev-parse", "add", "commit", "status"}
)
#: Diese Unterbefehle sind ausdrücklich verboten (für klare Fehlermeldungen).
VERBOTENE_GIT_BEFEHLE = frozenset(
    {
        "push", "remote", "config", "fetch", "pull", "clone", "merge", "rebase",
        "reset", "clean", "rm", "gc", "filter-branch", "submodule",
    }
)
_ERLAUBTE_GIT_UMGEBUNG = frozenset(
    {
        "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP",
        "HOME", "USERPROFILE", "LANG", "LC_ALL",
    }
)
_GIT = (
    "git",
    "-c", "core.hooksPath=/dev/null",
    "-c", "commit.gpgsign=false",
    "-c", "core.fsmonitor=false",
    "-c", "core.pager=cat",
    "-c", "protocol.allow=never",
)
_GIT_TIMEOUT_S = 60


class WorkspaceError(ValueError):
    """Ein Workspace-Auftrag ist ungültig."""


class WorkspaceViolation(WorkspaceError):
    """Ein Pfad, Inhalt oder Projektname verletzt die Regeln."""


class GitError(WorkspaceError):
    """Ein Git-Aufruf ist nicht erlaubt oder ist fehlgeschlagen."""


@dataclass(frozen=True, slots=True)
class DateiAuftrag:
    """Eine vom Modell vorgeschlagene Datei (Pfad relativ zum Workspace)."""

    pfad: str
    inhalt: str


# -- Pfade und Projekte ----------------------------------------------------
def workspace_wurzel(env: Mapping[str, str] | None = None) -> Path:
    """Workspace-Wurzel aus ``AURORA_WORKSPACE_ROOT`` (Standard ``/workspaces``)."""
    quelle = os.environ if env is None else env
    return Path(quelle.get(WORKSPACE_ROOT_ENV, DEFAULT_WORKSPACE_ROOT))


def pruefe_projekt(projekt: str) -> str:
    """Projektname muss ``[a-z0-9][a-z0-9_-]{0,39}`` erfüllen."""
    if not isinstance(projekt, str) or not PROJEKT_MUSTER.fullmatch(projekt):
        raise WorkspaceViolation(f"Ungültiger Projektname: {projekt!r}")
    return projekt


def projekt_verzeichnis(
    wurzel: Path, projekt: str, *, anlegen: bool = True
) -> Path:
    """Liefert ``<wurzel>/<projekt>``; legt es bei Bedarf an."""
    name = pruefe_projekt(projekt)
    ziel = (Path(wurzel).resolve() / name).resolve(strict=False)
    basis = Path(wurzel).resolve()
    if ziel != basis and not ziel.is_relative_to(basis):
        raise WorkspaceViolation(f"Projektordner liegt außerhalb der Wurzel: {projekt!r}")
    if anlegen:
        ziel.mkdir(parents=True, exist_ok=True)
    return ziel


def pruefe_datei(pfad: str, inhalt: str) -> str:
    """Prüft Pfad und Inhalt; liefert den normalisierten relativen Pfad."""
    if not isinstance(pfad, str) or not isinstance(inhalt, str):
        raise WorkspaceViolation("Pfad und Inhalt müssen Text sein")
    if not pfad or pfad != pfad.strip() or "\x00" in pfad:
        raise WorkspaceViolation(f"Leerer oder ungültiger Pfad: {pfad!r}")
    if "\\" in pfad:
        raise WorkspaceViolation(f"Backslashes sind im Pfad nicht erlaubt: {pfad!r}")
    if ":" in pfad:
        raise WorkspaceViolation(f"Doppelpunkt im Pfad ist nicht erlaubt: {pfad!r}")
    if pfad.startswith("/") or pfad.startswith("//"):
        raise WorkspaceViolation(f"Absolute Pfade sind nicht erlaubt: {pfad!r}")
    if not _PFAD_ZEICHEN.fullmatch(pfad):
        raise WorkspaceViolation(f"Unzulässige Zeichen im Pfad: {pfad!r}")

    teile = [
        teil
        for teil in PurePosixPath(pfad).parts
        if teil not in _PUNKT_SEGMENTE
    ]
    if not teile or any(teil == ".." for teil in teile):
        raise WorkspaceViolation(f"Pfadausbruch erkannt: {pfad!r}")

    name = teile[-1]
    klein = name.lower()
    if ".git" in [teil.lower() for teil in teile]:
        raise WorkspaceViolation(f"Zugriff auf .git ist verboten: {pfad!r}")
    if klein.startswith(".env"):
        raise WorkspaceViolation(f"Umgebungsdateien sind verboten: {pfad!r}")
    if klein.endswith((".pem", ".key")) or klein.startswith("id_rsa"):
        raise WorkspaceViolation(f"Schlüsseldateien sind verboten: {pfad!r}")
    if name not in ERLAUBTE_NAMEN and Path(name).suffix.lower() not in ERLAUBTE_ENDUNGEN:
        raise WorkspaceViolation(f"Dateiendung nicht erlaubt: {pfad!r}")

    if len(inhalt) > MAX_ZEICHEN:
        raise WorkspaceViolation(
            f"Datei zu groß: {len(inhalt)} Zeichen, erlaubt {MAX_ZEICHEN}"
        )
    return "/".join(teile)


def _pruefe_dateien(dateien: Sequence[DateiAuftrag]) -> tuple[tuple[str, str], ...]:
    if len(dateien) > MAX_DATEIEN:
        raise WorkspaceViolation(
            f"Zu viele Dateien: {len(dateien)}, erlaubt {MAX_DATEIEN}"
        )
    geprueft: list[tuple[str, str]] = []
    gesehen: set[str] = set()
    for datei in dateien:
        if not isinstance(datei, DateiAuftrag):
            raise WorkspaceViolation("Dateien müssen DateiAuftrag-Objekte sein")
        pfad = pruefe_datei(datei.pfad, datei.inhalt)
        if pfad in gesehen:
            raise WorkspaceViolation(f"Pfad doppelt angegeben: {pfad!r}")
        gesehen.add(pfad)
        geprueft.append((pfad, datei.inhalt))
    return tuple(geprueft)


def _ist_symlink(pfad: Path) -> bool:
    if pfad.is_symlink():
        return True
    ist_junction = getattr(pfad, "is_junction", None)
    return bool(ist_junction and ist_junction())


def _pruefe_ziel(workspace: Path, relativ: str) -> Path:
    """Prüft nach ``resolve``, dass Ziel und Eltern im Workspace bleiben."""
    basis = workspace.resolve()
    ziel = (basis / relativ).resolve(strict=False)
    if ziel != basis and not ziel.is_relative_to(basis):
        raise WorkspaceViolation(f"Pfad führt aus dem Workspace: {relativ!r}")

    aktuell = basis
    for teil in PurePosixPath(relativ).parts:
        aktuell = aktuell / teil
        if _ist_symlink(aktuell):
            raise WorkspaceViolation(f"Symlinks sind nicht erlaubt: {relativ!r}")
        if not aktuell.exists():
            break
    return ziel


def schreibe_dateien(
    workspace: Path, dateien: Sequence[DateiAuftrag]
) -> tuple[Path, ...]:
    """Prüft alle Dateien und schreibt erst dann – alles oder nichts."""
    workspace = Path(workspace).resolve()
    if not workspace.is_dir():
        raise WorkspaceViolation(f"Workspace fehlt: {workspace}")
    geprueft = _pruefe_dateien(dateien)
    ziele = [(relativ, inhalt, _pruefe_ziel(workspace, relativ)) for relativ, inhalt in geprueft]

    geschrieben: list[Path] = []
    for _relativ, inhalt, ziel in ziele:
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(inhalt, encoding="utf-8")
        geschrieben.append(ziel)
    return tuple(geschrieben)


# -- Git -------------------------------------------------------------------
def git_umgebung(quelle: Mapping[str, str] | None = None) -> dict[str, str]:
    """Bereinigte Umgebung für Git (keine Schlüssel, keine Tokens)."""
    umgebung = os.environ if quelle is None else quelle
    erlaubt = {
        name: wert
        for name, wert in umgebung.items()
        if name.upper() in _ERLAUBTE_GIT_UMGEBUNG
    }
    erlaubt["GIT_TERMINAL_PROMPT"] = "0"
    # Keine System-/Nutzerkonfiguration; Verteidigung in der Tiefe zusätzlich zum Schreibschutz
    # des Workspace für die Sandbox (die Sandbox hat nie Schreibrechte auf .git).
    erlaubt["GIT_CONFIG_NOSYSTEM"] = "1"
    erlaubt["GIT_CONFIG_GLOBAL"] = "/dev/null"
    return erlaubt


def _git_roh(
    workspace: Path,
    args: Sequence[str],
    *,
    configs: Sequence[str] = (),
    env: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    befehl = [*_GIT]
    for eintrag in configs:
        befehl.extend(("-c", eintrag))
    befehl.extend(args)
    try:
        return subprocess.run(  # noqa: S603 – feste Liste, kein Shell
            befehl,
            cwd=str(workspace),
            capture_output=True,
            text=True,
            timeout=_GIT_TIMEOUT_S,
            check=False,
            env=git_umgebung(env),
        )
    except (OSError, subprocess.TimeoutExpired) as fehler:
        raise GitError(f"Git nicht ausführbar: {type(fehler).__name__}") from fehler


def _pruefe_git_args(args: Sequence[str]) -> tuple[str, ...]:
    if not args:
        raise GitError("Leerer Git-Befehl")
    teile = tuple(str(teil) for teil in args)
    unterbefehl = teile[0]
    if unterbefehl in VERBOTENE_GIT_BEFEHLE:
        raise GitError(f"Git-Unterbefehl {unterbefehl!r} ist gesperrt")
    if unterbefehl.startswith("-") or unterbefehl not in ERLAUBTE_GIT_BEFEHLE:
        raise GitError(f"Git-Unterbefehl {unterbefehl!r} ist nicht erlaubt")
    for teil in teile[1:]:
        if teil == "-c" or teil.startswith("--config-env") or teil.startswith("--exec-path"):
            raise GitError(f"Git-Option {teil!r} ist gesperrt")
    return teile


def git_ausfuehren(
    workspace: Path,
    args: Sequence[str],
    *,
    configs: Sequence[str] = (),
    env: Mapping[str, str] | None = None,
) -> str:
    """Führt einen erlaubten Git-Unterbefehl aus und liefert dessen Ausgabe."""
    teile = _pruefe_git_args(args)
    ergebnis = _git_roh(workspace, teile, configs=configs, env=env)
    if ergebnis.returncode != 0:
        meldung = (ergebnis.stderr or ergebnis.stdout).strip()[-500:]
        raise GitError(f"git {teile[0]} fehlgeschlagen: {meldung}")
    return ergebnis.stdout


def _git_initialisieren(workspace: Path, *, env: Mapping[str, str] | None = None) -> None:
    if not (workspace / ".git").is_dir():
        git_ausfuehren(workspace, ["init", "-q"], env=env)


def branch_wechseln(
    workspace: Path, branch: str, *, env: Mapping[str, str] | None = None
) -> str:
    """Wechselt auf den (sicheren) Aufgabenbranch und legt ihn bei Bedarf an."""
    name = require_branch(branch)
    _git_initialisieren(workspace, env=env)
    vorhanden = _git_roh(
        workspace, ["rev-parse", "--verify", "--quiet", f"refs/heads/{name}"], env=env
    )
    if vorhanden.returncode == 0:
        git_ausfuehren(workspace, ["checkout", "-q", name], env=env)
    else:
        git_ausfuehren(workspace, ["checkout", "-q", "-b", name], env=env)
    return name


def git_committen(
    workspace: Path,
    pfade: Sequence[str],
    *,
    branch: str,
    task_id: str,
    nachricht: str | None = None,
    env: Mapping[str, str] | None = None,
) -> str:
    """Committet die geschriebenen Pfade auf dem Aufgabenbranch; liefert den Hash."""
    workspace = Path(workspace).resolve()
    branch_wechseln(workspace, branch, env=env)
    relativ = []
    for pfad in pfade:
        text = PurePosixPath(str(pfad).replace("\\", "/")).as_posix()
        if text.startswith("/") or ".." in PurePosixPath(text).parts:
            raise GitError(f"Ungültiger Commit-Pfad: {pfad!r}")
        relativ.append(text)

    if relativ:
        git_ausfuehren(workspace, ["add", "--", *relativ], env=env)

    autor = ("user.name=AURORA", "user.email=aurora@localhost")
    gestaged = _git_roh(workspace, ["diff", "--cached", "--quiet"], env=env)
    if relativ and gestaged.returncode != 0:
        text = nachricht or f"AURORA: {task_id[:8]} – {len(relativ)} Datei(en)"
        git_ausfuehren(
            workspace, ["commit", "-q", "-m", text], configs=autor, env=env
        )

    kopf = _git_roh(workspace, ["rev-parse", "--verify", "--quiet", "HEAD"], env=env)
    if kopf.returncode != 0:
        raise GitError("Kein Commit vorhanden")
    return kopf.stdout.strip()
