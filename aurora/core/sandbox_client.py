"""Client für den abgeschotteten Sandbox-Dienst (Etappe E15, T3).

Der Worker führt **niemals** fremden Code selbst aus. Er schreibt einen Job
(Projekt, Befehl als Liste, Zeitlimit) atomar in ``<jobs>/inbox`` und wartet
auf ``<jobs>/outbox/<job-id>.json``. Fehlt der Dienst, gibt es
``SandboxUnavailable`` – keinen Ersatzlauf im Worker.

Das Ergebnis wird streng geprüft (Schema, Typen, Größen), gekürzt und mit
``core.logging.redact`` von Geheimnissen befreit. Die Testausgabe bleibt
nicht vertrauenswürdiger Text.
"""

from __future__ import annotations

import json
import math
import os
import time
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from core.logging import redact
from sandbox.runner import (
    JOBS_ENV,
    MAX_AUSGABE,
    MAX_ZEIT_S,
    JobRejected,
    pruefe_befehl,
    pruefe_projekt,
)

TIMEOUT_ENV = "AURORA_SANDBOX_TIMEOUT_S"
DEFAULT_TIMEOUT_S = 90.0
MAX_ERGEBNIS_ZEICHEN = 8000
_GRACE_S = 5.0
_ERLAUBTE_FELDER = frozenset(
    {"id", "returncode", "stdout", "stderr", "timed_out", "dauer_s", "error"}
)


class SandboxUnavailable(RuntimeError):
    """Der Sandbox-Dienst hat im Zeitlimit kein Ergebnis geliefert."""


class SandboxCommandRejected(ValueError):
    """Der Befehl ist nicht in der Allowlist (wird nie geschrieben)."""


class SandboxResultRejected(ValueError):
    """Das Ergebnis des Dienstes verletzt das Schema."""


@dataclass(frozen=True, slots=True)
class SandboxResult:
    """Geprüftes Ergebnis eines Sandbox-Laufs."""

    returncode: int
    stdout: str
    stderr: str
    timed_out: bool
    dauer_s: float


def _zeitgrenze(wert: float) -> float:
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        raise ValueError("Zeitlimit muss eine Zahl sein")
    zahl = float(wert)
    if not math.isfinite(zahl) or zahl <= 0:
        raise ValueError("Zeitlimit muss positiv und endlich sein")
    if zahl > MAX_ZEIT_S:
        raise ValueError(f"Zeitlimit höchstens {MAX_ZEIT_S:.0f} s")
    return zahl


def _redigiere(text: str) -> str:
    return redact(text)[:MAX_ERGEBNIS_ZEICHEN]


def validiere_ergebnis(daten: object, *, job_id: str) -> SandboxResult:
    """Prüft das Runner-Ergebnis streng; jede Abweichung ist ein Fehler."""
    if not isinstance(daten, Mapping):
        raise SandboxResultRejected("Ergebnis muss ein Objekt sein")
    unbekannt = set(daten) - _ERLAUBTE_FELDER
    if unbekannt:
        raise SandboxResultRejected(f"Unbekannte Ergebnisfelder: {sorted(unbekannt)}")
    if daten.get("id") != job_id:
        raise SandboxResultRejected("Ergebnis gehört zu einem anderen Job")
    if "error" in daten:
        fehler = daten["error"]
        if not isinstance(fehler, str):
            raise SandboxResultRejected("error muss Text sein")
        raise SandboxResultRejected(f"Sandbox meldet Fehler: {fehler[:500]}")

    returncode = daten.get("returncode")
    if isinstance(returncode, bool) or not isinstance(returncode, int):
        raise SandboxResultRejected("returncode muss eine Ganzzahl sein")
    stdout, stderr = daten.get("stdout"), daten.get("stderr")
    if not isinstance(stdout, str) or not isinstance(stderr, str):
        raise SandboxResultRejected("stdout/stderr müssen Text sein")
    if len(stdout) > MAX_AUSGABE or len(stderr) > MAX_AUSGABE:
        raise SandboxResultRejected("Ausgabe überschreitet die Obergrenze")
    timed_out = daten.get("timed_out")
    if not isinstance(timed_out, bool):
        raise SandboxResultRejected("timed_out muss bool sein")
    dauer = daten.get("dauer_s")
    if isinstance(dauer, bool) or not isinstance(dauer, (int, float)):
        raise SandboxResultRejected("dauer_s muss eine Zahl sein")
    if not math.isfinite(float(dauer)) or dauer < 0:
        raise SandboxResultRejected("dauer_s muss endlich und nichtnegativ sein")

    return SandboxResult(
        returncode=returncode,
        stdout=_redigiere(stdout),
        stderr=_redigiere(stderr),
        timed_out=timed_out,
        dauer_s=float(dauer),
    )


class SandboxClient:
    """Schreibt Jobs und wartet auf geprüfte Ergebnisse."""

    def __init__(
        self,
        jobs_dir: str | Path,
        *,
        timeout_s: float = DEFAULT_TIMEOUT_S,
        pause: float = 0.05,
        sleep: Callable[[float], None] = time.sleep,
        jetzt: Callable[[], float] = time.monotonic,
        gesamt_zuschlag_s: float = _GRACE_S,
    ) -> None:
        self._jobs = Path(jobs_dir)
        self._timeout_s = _zeitgrenze(timeout_s)
        self._pause = max(0.0, float(pause))
        self._sleep = sleep
        self._jetzt = jetzt
        self._zuschlag = max(0.0, float(gesamt_zuschlag_s))

    @property
    def timeout_s(self) -> float:
        return self._timeout_s

    def laeuft(self, *, max_alter_s: float = 30.0) -> bool:
        """``True``, wenn der Runner in letzter Zeit ein Lebenszeichen geschrieben hat.

        Vor dem (bezahlten) Modellaufruf prüfen: ohne Sandbox wäre das Ergebnis des Modells wertlos.
        """
        try:
            alter = time.time() - (self._jobs / "heartbeat").stat().st_mtime
        except OSError:
            return False
        return 0 <= alter <= max_alter_s

    @property
    def jobs_dir(self) -> Path:
        return self._jobs

    @classmethod
    def aus_umgebung(cls, env: Mapping[str, str] | None = None, **kwargs: object) -> SandboxClient:
        """Baut den Client aus ``AURORA_SANDBOX_JOBS`` / ``_TIMEOUT_S``."""
        quelle = os.environ if env is None else env
        jobs = quelle.get(JOBS_ENV, "/sandbox-jobs")
        roh = quelle.get(TIMEOUT_ENV, str(DEFAULT_TIMEOUT_S))
        try:
            zeit = float(roh)
        except (TypeError, ValueError) as fehler:
            raise ValueError(f"{TIMEOUT_ENV} muss eine Zahl sein") from fehler
        return cls(jobs, timeout_s=_zeitgrenze(zeit), **kwargs)  # type: ignore[arg-type]

    def _job_schreiben(self, daten: Mapping[str, object]) -> Path:
        inbox = self._jobs / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        job_id = str(daten["id"])
        ziel = inbox / f"{job_id}.json"
        temp = inbox / f".{job_id}.tmp"
        temp.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, ziel)
        return ziel

    def run(
        self,
        projekt: str,
        befehl: list[str] | tuple[str, ...],
        *,
        timeout_s: float | None = None,
    ) -> SandboxResult:
        """Sendet einen Job und liefert das geprüfte Ergebnis."""
        try:
            name = pruefe_projekt(projekt)
            teile = list(pruefe_befehl(befehl))
        except JobRejected as fehler:
            raise SandboxCommandRejected(str(fehler)) from fehler

        limit = _zeitgrenze(self._timeout_s if timeout_s is None else timeout_s)
        job_id = uuid.uuid4().hex
        inbox_datei = self._job_schreiben(
            {"id": job_id, "projekt": name, "befehl": teile, "timeout_s": limit}
        )
        outbox_datei = self._jobs / "outbox" / f"{job_id}.json"
        ende = self._jetzt() + limit + self._zuschlag

        try:
            while True:
                if outbox_datei.is_file():
                    return self._lese_ergebnis(outbox_datei, job_id)
                rest = ende - self._jetzt()
                if rest <= 0:
                    break
                self._sleep(min(self._pause, rest))
        finally:
            # Nach dem Zeitlimit darf kein veralteter Job mehr laufen.
            if not outbox_datei.is_file():
                try:
                    inbox_datei.unlink()
                except OSError:
                    pass

        raise SandboxUnavailable(
            f"Sandbox-Dienst antwortet nicht (Job {job_id[:8]}, Limit {limit:.0f} s)"
        )

    @staticmethod
    def _lese_ergebnis(datei: Path, job_id: str) -> SandboxResult:
        try:
            daten = json.loads(datei.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as fehler:
            raise SandboxResultRejected(
                f"Ergebnis nicht lesbar: {type(fehler).__name__}"
            ) from fehler
        return validiere_ergebnis(daten, job_id=job_id)
