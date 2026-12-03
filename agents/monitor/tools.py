"""Deterministische Healthchecks ohne Modellaufruf (Etappe E8).

Alle äußeren Prüfungen (API, Postgres, Worker, Container, Anbieter) werden
injiziert. Nur Speicherplatz und RAM/CPU haben lokale Standardfunktionen;
Tests ersetzen auch diese durch Fakes.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class CheckStatus(StrEnum):
    OK = "ok"
    WARNUNG = "warnung"
    FEHLER = "fehler"
    UNBEKANNT = "unbekannt"


PRUEFUNGEN = (
    "api",
    "postgres",
    "worker",
    "container",
    "speicherplatz",
    "ram_cpu",
    "provider",
    "budget",
)


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Ergebnis eines einzelnen Healthchecks."""

    name: str
    status: CheckStatus
    detail: str = ""
    value: object | None = None


HealthCheck = Callable[[], CheckResult]


def nicht_konfiguriert(name: str) -> CheckResult:
    """Kein stiller Erfolg: ohne Prüfquelle bleibt der Status unbekannt."""
    return CheckResult(name=name, status=CheckStatus.UNBEKANNT, detail="nicht konfiguriert")


def disk_check(path: str | Path, *, min_free_gb: float = 5.0) -> CheckResult:
    """Freier Speicherplatz am angegebenen Pfad."""
    try:
        nutzung = shutil.disk_usage(str(path))
    except OSError as fehler:
        return CheckResult("speicherplatz", CheckStatus.FEHLER, type(fehler).__name__)
    frei_gb = nutzung.free / (1024**3)
    status = CheckStatus.OK if frei_gb >= min_free_gb else CheckStatus.WARNUNG
    return CheckResult(
        "speicherplatz",
        status,
        f"{frei_gb:.1f} GB frei, gefordert {min_free_gb:.1f} GB",
        value=round(frei_gb, 2),
    )


def _ram_prozent() -> float | None:
    try:
        import ctypes

        class _Speicher(ctypes.Structure):
            _fields_ = [
                ("length", ctypes.c_uint32),
                ("load", ctypes.c_uint32),
                ("total", ctypes.c_uint64),
                ("available", ctypes.c_uint64),
                ("used", ctypes.c_uint64),
                ("used_percent", ctypes.c_uint32),
                ("available_ext", ctypes.c_uint64),
                ("total_ext", ctypes.c_uint64),
            ]

        speicher = _Speicher()
        speicher.length = ctypes.sizeof(_Speicher)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(speicher)):
            return float(speicher.used_percent)
    except (AttributeError, OSError, ValueError):
        pass
    try:
        with open("/proc/meminfo", encoding="utf-8") as datei:
            werte = {
                zeile.split(":")[0]: int(zeile.split()[1])
                for zeile in datei
                if ":" in zeile
            }
        gesamt = werte["MemTotal"]
        frei = werte.get("MemAvailable", werte.get("MemFree", 0))
        return round((gesamt - frei) / gesamt * 100, 1)
    except (OSError, KeyError, ValueError):
        return None


def _cpu_prozent() -> float | None:
    try:
        last = os.getloadavg()[0]
    except (AttributeError, OSError):
        return None
    kerne = os.cpu_count() or 1
    return round(min(100.0, last / kerne * 100), 1)


def ram_cpu_check(
    *,
    sampler: Callable[[], tuple[float | None, float | None]] | None = None,
    max_percent: float = 90.0,
) -> CheckResult:
    """RAM- und CPU-Auslastung; ohne Messquelle bleibt der Wert unbekannt."""
    quelle = sampler or (lambda: (_ram_prozent(), _cpu_prozent()))
    ram, cpu = quelle()
    if ram is None and cpu is None:
        return CheckResult("ram_cpu", CheckStatus.UNBEKANNT, "keine Messquelle")
    hoechster = max(wert for wert in (ram, cpu) if wert is not None)
    status = CheckStatus.OK if hoechster < max_percent else CheckStatus.WARNUNG
    return CheckResult(
        "ram_cpu",
        status,
        f"RAM {ram if ram is not None else '?'} %, CPU {cpu if cpu is not None else '?'} %",
        value={"ram": ram, "cpu": cpu},
    )
