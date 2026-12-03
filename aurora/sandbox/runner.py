"""Sandbox-Runner: führt fremde Tests ohne Netz, Shell und Geheimnisse aus.

Der Runner kommt **nur mit der Standardbibliothek** aus und importiert keine
AURORA-Pakete. Er liest Jobs aus ``<jobs>/inbox/<job-id>.json``, prüft sie
streng, startet höchstens erlaubte Befehle als Liste (nie über eine Shell) im
Projekt-Workspace und schreibt das Ergebnis atomar nach
``<jobs>/outbox/<job-id>.json``.

Der Dienst läuft in einem eigenen Container ohne Docker-Socket und ohne
Zugriff auf die Anwendungsgeheimnisse. Er ist kein Ersatz für AppArmor o. Ä.,
sondern die zweite Schutzschicht hinter dem allowlistenden Client.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

JOBS_ENV = "AURORA_SANDBOX_JOBS"
WORKSPACE_ENV = "AURORA_WORKSPACE_ROOT"
DEFAULT_JOBS = "/sandbox-jobs"
DEFAULT_WORKSPACE = "/workspaces"

MAX_ZEIT_S = 120.0
MAX_AUSGABE = 65_536
MAX_ALTER_S = 3600.0
PAUSE_S = 1.0

_JOB_ID = re.compile(r"[a-f0-9-]{8,64}")
_PROJEKT = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")
_ARG = re.compile(r"[-A-Za-z0-9_./=:]+")
_STEM = re.compile(r"[A-Za-z0-9_.-]{1,80}")
_ERLAUBTE_PROGRAMME = frozenset({"python", "python3"})
_ERLAUBTE_MODULE = frozenset({"pytest", "ruff", "compileall"})
_ERLAUBTE_UMGEBUNG = (
    "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "LANG",
)

log = logging.getLogger("aurora.sandbox")


class JobRejected(ValueError):
    """Ein Job verletzt die Regeln und wird nie ausgeführt."""


@dataclass(frozen=True, slots=True)
class Job:
    id: str
    projekt: str
    befehl: tuple[str, ...]
    timeout_s: float


# -- Prüfungen -------------------------------------------------------------
def pruefe_job_id(job_id: object) -> str:
    if not isinstance(job_id, str) or not _JOB_ID.fullmatch(job_id):
        raise JobRejected(f"Ungültige Job-ID: {job_id!r}")
    return job_id


def pruefe_projekt(projekt: object) -> str:
    if not isinstance(projekt, str) or not _PROJEKT.fullmatch(projekt):
        raise JobRejected(f"Ungültiger Projektname: {projekt!r}")
    return projekt


def pruefe_befehl(befehl: object) -> tuple[str, ...]:
    """Allowlist: ``python -m pytest|ruff check|compileall`` mit engen Argumenten."""
    if not isinstance(befehl, (list, tuple)) or not befehl:
        raise JobRejected("Befehl muss eine nicht leere Liste sein")
    teile = tuple(str(teil) for teil in befehl)
    if any(not isinstance(teil, str) for teil in befehl):
        raise JobRejected("Befehl darf nur Textteile enthalten")
    if len(teile) > 32:
        raise JobRejected("Zu viele Argumente")
    if teile[0] not in _ERLAUBTE_PROGRAMME:
        raise JobRejected(f"Programm nicht erlaubt: {teile[0]!r}")
    if len(teile) < 3 or teile[1] != "-m" or teile[2] not in _ERLAUBTE_MODULE:
        raise JobRejected("Nur python -m pytest|ruff|compileall ist erlaubt")
    rest = teile[3:]
    if teile[2] == "ruff" and (not rest or rest[0] != "check"):
        raise JobRejected("ruff nur als 'ruff check' erlaubt")
    for argument in rest:
        if (
            not _ARG.fullmatch(argument)
            or argument.startswith("/")
            or ".." in argument
        ):
            raise JobRejected(f"Argument nicht erlaubt: {argument!r}")
    return teile


def lade_job(daten: object) -> Job:
    if not isinstance(daten, Mapping):
        raise JobRejected("Job muss ein Objekt sein")
    job_id = pruefe_job_id(daten.get("id"))
    projekt = pruefe_projekt(daten.get("projekt"))
    befehl = pruefe_befehl(daten.get("befehl"))
    roh_zeit = daten.get("timeout_s", 60)
    if isinstance(roh_zeit, bool) or not isinstance(roh_zeit, (int, float)):
        raise JobRejected("timeout_s muss eine Zahl sein")
    zeit = float(roh_zeit)
    if not math.isfinite(zeit) or zeit <= 0:
        raise JobRejected("timeout_s muss positiv und endlich sein")
    return Job(job_id, projekt, befehl, min(zeit, MAX_ZEIT_S))


def saubere_umgebung(quelle: Mapping[str, str] | None = None) -> dict[str, str]:
    """Nur harmlose Variablen; Schlüssel und Tokens bleiben draußen."""
    umgebung = os.environ if quelle is None else quelle
    erlaubt = {
        name: wert
        for name, wert in umgebung.items()
        if name.upper() in _ERLAUBTE_UMGEBUNG
    }
    erlaubt.update(
        {
            "HOME": "/tmp",
            "LANG": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )
    return erlaubt


def _kuerzen(text: str) -> str:
    return text[:MAX_AUSGABE]


def _toete(prozess: subprocess.Popen[str]) -> None:
    try:
        if os.name != "nt":
            os.killpg(os.getpgid(prozess.pid), signal.SIGKILL)
        else:
            prozess.kill()
    except (ProcessLookupError, PermissionError, OSError):
        pass


#: Unprivilegierter Nutzer für Testcode. Der Runner selbst läuft im Container als root (nur mit
#: den Capabilities SETUID/SETGID) und gibt vor dem Start des Kindprozesses die Rechte ab; dadurch
#: kann Testcode weder das Jobs-Volume beschreiben noch Ergebnisse fälschen noch den Runner lesen.
KIND_UID = 10001
KIND_GID = 10001
MAX_KOPIE_BYTES = 20 * 1024 * 1024
MAX_KOPIE_DATEIEN = 2000


def _rechte_abgeben() -> None:  # pragma: no cover – läuft im Kindprozess
    if os.name == "nt" or os.getuid() != 0:
        return
    os.setgroups([])
    os.setgid(KIND_GID)
    os.setuid(KIND_UID)


def _limits_setzen(cpu_s: int) -> None:  # pragma: no cover – läuft im Kindprozess
    """Harte Grenzen gegen Speicher-/Platz-/Prozessbomben, zusätzlich zu den Container-Limits."""
    import resource

    _rechte_abgeben()

    grenzen = (
        (resource.RLIMIT_CPU, cpu_s),
        (resource.RLIMIT_FSIZE, 50 * 1024 * 1024),
        (resource.RLIMIT_NPROC, 128),
        (resource.RLIMIT_NOFILE, 256),
        (resource.RLIMIT_CORE, 0),
    )
    for art, wert in grenzen:
        try:
            resource.setrlimit(art, (wert, wert))
        except (ValueError, OSError):
            pass


def fuehre_aus(
    befehl: Sequence[str],
    *,
    cwd: Path,
    timeout_s: float,
    env_extra: Mapping[str, str] | None = None,
) -> dict[str, object]:
    """Startet den geprüften Befehl; harte Zeitgrenze, gekappte Ausgabe."""
    geplant = min(max(float(timeout_s), 1.0), MAX_ZEIT_S)
    start = time.monotonic()
    try:
        prozess = subprocess.Popen(  # noqa: S603 – feste Liste, kein Shell
            [sys.executable, *befehl[1:]],
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={**saubere_umgebung(), **(env_extra or {})},
            start_new_session=(os.name != "nt"),
            preexec_fn=(
                (lambda: _limits_setzen(int(geplant) + 5)) if os.name != "nt" else None
            ),
        )
    except OSError as fehler:
        return {
            "returncode": -1,
            "stdout": "",
            "stderr": "",
            "timed_out": False,
            "dauer_s": 0.0,
            "error": f"Start fehlgeschlagen: {type(fehler).__name__}",
        }

    timed_out = False
    try:
        stdout, stderr = prozess.communicate(timeout=geplant)
    except subprocess.TimeoutExpired:
        timed_out = True
        _toete(prozess)
        try:
            stdout, stderr = prozess.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            stdout, stderr = "", ""

    dauer = round(time.monotonic() - start, 3)
    returncode = prozess.returncode if prozess.returncode is not None else -1
    return {
        "returncode": returncode,
        "stdout": _kuerzen(stdout or ""),
        "stderr": _kuerzen(stderr or ""),
        "timed_out": timed_out,
        "dauer_s": dauer,
    }


# -- Job-Dateien -----------------------------------------------------------
def _fehler_ergebnis(job_id: object, meldung: str) -> dict[str, object]:
    return {
        "id": job_id if isinstance(job_id, str) else str(job_id),
        "returncode": -1,
        "stdout": "",
        "stderr": "",
        "timed_out": False,
        "dauer_s": 0.0,
        "error": meldung[:2000],
    }


def _schreibe_atomar(ziel: Path, daten: Mapping[str, object]) -> None:
    ziel.parent.mkdir(parents=True, exist_ok=True)
    temp = ziel.with_name(f".{ziel.name}.tmp")
    temp.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, ziel)


def _ausgabe_name(job_id: object, stem: str) -> str:
    if isinstance(job_id, str) and _JOB_ID.fullmatch(job_id):
        return job_id
    if _STEM.fullmatch(stem):
        return stem
    return hashlib.sha256(stem.encode("utf-8")).hexdigest()[:32]


def _arbeitsverzeichnis(workspace_root: Path, projekt: str) -> Path:
    wurzel = Path(workspace_root).resolve()
    ziel = (wurzel / projekt).resolve(strict=False)
    if ziel == wurzel or not ziel.is_relative_to(wurzel):
        raise JobRejected(f"Projekt liegt außerhalb des Workspace: {projekt!r}")
    if not ziel.is_dir():
        raise JobRejected(f"Workspace fehlt: {projekt!r}")
    return ziel


def kopiere_projekt(quelle: Path, ziel: Path) -> None:
    """Kopiert den Workspace OHNE ``.git`` und ohne Symlinks in ein frisches Verzeichnis.

    Der Testcode arbeitet nur auf dieser Wegwerfkopie: Er kann weder ``.git/config`` (Ausbruch in
    spätere Git-Aufrufe des Workers) noch die Originaldateien verändern.
    """
    gesamt = 0
    anzahl = 0
    for ordner, unterordner, dateien in os.walk(quelle, followlinks=False):
        unterordner[:] = [name for name in unterordner if name != ".git"]
        relativ = Path(ordner).relative_to(quelle)
        (ziel / relativ).mkdir(parents=True, exist_ok=True)
        for name in dateien:
            pfad = Path(ordner) / name
            if pfad.is_symlink() or not pfad.is_file():
                continue
            anzahl += 1
            gesamt += pfad.stat().st_size
            if anzahl > MAX_KOPIE_DATEIEN or gesamt > MAX_KOPIE_BYTES:
                raise JobRejected("Projekt zu groß für die Sandbox")
            shutil.copyfile(pfad, ziel / relativ / name)
    _gehoert_dem_kind(ziel)


def _gehoert_dem_kind(wurzel: Path) -> None:
    """Arbeitsbaum privat für die Kind-UID (0700/0600). Als root: chown; sonst (Tests) nur chmod."""
    root = os.name != "nt" and os.getuid() == 0
    for ordner, _unterordner, dateien in os.walk(wurzel):
        os.chmod(ordner, 0o700)
        if root:
            os.chown(ordner, KIND_UID, KIND_GID)
        for name in dateien:
            pfad = Path(ordner) / name
            os.chmod(pfad, 0o600)
            if root:
                os.chown(pfad, KIND_UID, KIND_GID)


def _kind_pids() -> list[int]:
    """PIDs aller Prozesse der Kind-UID (Linux, /proc)."""
    pids: list[int] = []
    try:
        eintraege = list(Path("/proc").iterdir())
    except OSError:
        return pids
    for eintrag in eintraege:
        if not eintrag.name.isdigit():
            continue
        try:
            if eintrag.stat().st_uid == KIND_UID:
                pids.append(int(eintrag.name))
        except OSError:
            continue
    return pids


def raeume_tmp_auf(verzeichnis: Path | None = None, *, ist_kind: Any = None) -> int:
    """Löscht alles in ``/tmp`` (bzw. ``verzeichnis``), was der Kind-UID gehört.

    Testcode darf über Jobs hinweg nichts hinterlassen (z. B. ``sitecustomize``, Caches). Links
    werden nie verfolgt. Nur als root sinnvoll; ``ist_kind`` ist für Tests austauschbar.
    """
    if ist_kind is None and (os.name == "nt" or os.getuid() != 0):
        return 0
    pruefe = ist_kind if ist_kind is not None else (lambda st: st.st_uid == KIND_UID)
    ordner = Path(verzeichnis) if verzeichnis is not None else Path(tempfile.gettempdir())
    entfernt = 0
    try:
        eintraege = list(ordner.iterdir())
    except OSError:
        return 0
    for eintrag in eintraege:
        try:
            info = os.lstat(eintrag)
            if not pruefe(info):
                continue
            if stat.S_ISDIR(info.st_mode):
                shutil.rmtree(eintrag, ignore_errors=True)
            else:
                eintrag.unlink()
            entfernt += 1
        except OSError:
            continue
    return entfernt


def toete_kind_prozesse(
    *,
    finde: Any = None,
    toete: Any = None,
    pause: float = 0.01,
    max_runden: int = 50,
) -> int:
    """Beendet ALLE Prozesse der Kind-UID und wiederholt, bis ein voller Durchlauf keinen mehr findet.

    Ein einzelner Durchlauf wäre ein Wettlauf: ein Prozess könnte sich zwischen Suchen und Beenden
    erneut abspalten. Die Schleife läuft darum, bis nichts mehr übrig ist (oder ``max_runden``).
    Nur Linux/root; sonst ``0``. ``finde``/``toete`` sind für Tests austauschbar.
    """
    if finde is None and (os.name == "nt" or os.getuid() != 0):
        return 0
    suche = finde if finde is not None else _kind_pids
    beende = toete if toete is not None else (lambda pid: os.kill(pid, signal.SIGKILL))
    beendet = 0
    for _ in range(max_runden):
        pids = suche()
        if not pids:
            return beendet
        for pid in pids:
            try:
                beende(pid)
                beendet += 1
            except (OSError, ProcessLookupError):
                continue
        time.sleep(pause)
    log.warning("Kind-Prozesse nach %s Runden noch nicht vollständig beendet", max_runden)
    return beendet


def verarbeite_job(job: Job, workspace_root: Path) -> dict[str, object]:
    quelle = _arbeitsverzeichnis(workspace_root, job.projekt)
    toete_kind_prozesse()  # Reste eines früheren Jobs dürfen nie in diesen hineinwirken
    temp = Path(tempfile.mkdtemp(prefix="aurora-job-"))  # 0700, Eigentümer: Runner
    try:
        arbeit = temp / "work"
        arbeit.mkdir()
        kopiere_projekt(quelle, arbeit)
        # Eigenes HOME/TMPDIR je Job: nichts Gemeinsames, das einen späteren Job beeinflussen könnte.
        privat = {}
        for name in ("home", "tmp"):
            ordner = temp / name
            ordner.mkdir()
            _gehoert_dem_kind(ordner)
            privat[name] = str(ordner)
        env_job = {
            "HOME": privat["home"],
            "TMPDIR": privat["tmp"],
            "XDG_CONFIG_HOME": privat["home"] + "/.config",
            "XDG_CACHE_HOME": privat["home"] + "/.cache",
            "PYTHONNOUSERSITE": "1",  # kein ~/.local/.../site-packages, kein usercustomize
        }
        if os.name != "nt" and os.getuid() == 0:
            os.chmod(temp, 0o711)  # Kind darf das Elternverzeichnis nur durchqueren, nicht lesen/ändern
        ergebnis = fuehre_aus(job.befehl, cwd=arbeit, timeout_s=job.timeout_s, env_extra=env_job)
    finally:
        toete_kind_prozesse()
        shutil.rmtree(temp, ignore_errors=True)
        raeume_tmp_auf()
    return {"id": job.id, **ergebnis}


def verarbeite_inbox_datei(datei: Path, *, jobs: Path, workspace_root: Path) -> None:
    """Liest, prüft, führt aus (oder lehnt ab) und schreibt das Ergebnis."""
    job_id: object = datei.stem
    try:
        roh = datei.read_text(encoding="utf-8")
        daten = json.loads(roh)
    except (OSError, json.JSONDecodeError) as fehler:
        daten = None
        ergebnis = _fehler_ergebnis(job_id, f"Job nicht lesbar: {type(fehler).__name__}")
    else:
        if isinstance(daten, Mapping):
            job_id = daten.get("id", job_id)
        try:
            job = lade_job(daten)
            ergebnis = verarbeite_job(job, workspace_root)
        except JobRejected as fehler:
            ergebnis = _fehler_ergebnis(job_id, str(fehler))
        except Exception as fehler:  # noqa: BLE001 – ein Job darf den Dienst nicht kippen
            ergebnis = _fehler_ergebnis(job_id, f"Interner Fehler: {type(fehler).__name__}")

    name = _ausgabe_name(job_id, datei.stem)
    _schreibe_atomar(jobs / "outbox" / f"{name}.json", ergebnis)
    try:
        datei.unlink()
    except OSError:
        pass


def verarbeite_alle(jobs: Path, workspace_root: Path) -> int:
    """Verarbeitet alle wartenden Jobs; liefert die Anzahl."""
    jobs = Path(jobs)
    inbox = jobs / "inbox"
    outbox = jobs / "outbox"
    inbox.mkdir(parents=True, exist_ok=True)
    outbox.mkdir(parents=True, exist_ok=True)
    anzahl = 0
    for datei in sorted(inbox.glob("*.json")):
        verarbeite_inbox_datei(datei, jobs=jobs, workspace_root=Path(workspace_root))
        anzahl += 1
    return anzahl


def raeume_auf(
    jobs: Path, *, max_alter_s: float = MAX_ALTER_S, jetzt: float | None = None
) -> int:
    """Entfernt Job-Dateien älter als ``max_alter_s`` (Standard 1 Stunde)."""
    grenze = (time.time() if jetzt is None else jetzt) - max_alter_s
    entfernt = 0
    for unterordner in ("inbox", "outbox"):
        ordner = Path(jobs) / unterordner
        if not ordner.is_dir():
            continue
        for datei in ordner.glob("*.json"):
            try:
                if datei.stat().st_mtime < grenze:
                    datei.unlink()
                    entfernt += 1
            except OSError:
                continue
    return entfernt


def _herzschlag(jobs: Path | None = None) -> None:
    """Zeitstempeldateien: für den Docker-Healthcheck und für den Worker (Lebenszeichen vor Modellaufrufen)."""
    ziele = [Path(os.environ.get("AURORA_SANDBOX_HEARTBEAT", "/tmp/aurora-sandbox.heartbeat"))]
    if jobs is not None:
        ziele.append(Path(jobs) / "heartbeat")
    for ziel in ziele:
        try:
            ziel.touch()
        except OSError:
            pass


def serve(
    jobs: Path,
    workspace_root: Path,
    *,
    stop: Any | None = None,
    pause: float = PAUSE_S,
) -> None:
    """Dauerschleife mit Pause (kein Busy-Loop); ``stop`` ist ein Event."""
    while not (stop is not None and stop.is_set()):
        try:
            verarbeite_alle(jobs, workspace_root)
            raeume_auf(jobs)
            _herzschlag(jobs)
        except Exception as fehler:  # noqa: BLE001 – Schleife bleibt stehen
            log.warning("Sandbox-Durchlauf gescheitert: %s", type(fehler).__name__)
        if stop is not None:
            stop.wait(pause)
        else:
            time.sleep(pause)


def main() -> int:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
    )
    jobs = Path(os.environ.get(JOBS_ENV, DEFAULT_JOBS))
    workspace = Path(os.environ.get(WORKSPACE_ENV, DEFAULT_WORKSPACE))
    log.info("Sandbox-Runner startet: jobs=%s workspace=%s", jobs, workspace)
    try:
        serve(jobs, workspace)
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
