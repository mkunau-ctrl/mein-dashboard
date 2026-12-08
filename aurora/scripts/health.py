"""Deterministische Betriebspruefungen fuer AURORA (Etappe E11, T1).

Das Skript laeuft im WSL-Linux (Docker Engine dort), nicht unter Windows.
Es ruft **kein** Modell und keinen Provider mit Schluessel auf: die
Provider-Pruefung sendet nur einen HEAD ohne Authentifizierung.

Aufruf aus dem Projektordner::

    .venv/bin/python scripts/health.py
    .venv/bin/python -m scripts.health

Optionen (alle auch per Umgebung)::

    --api-url URL        AURORA_HEALTH_API_URL   Standard http://127.0.0.1:8000/health
    --docker PRAEFIX     AURORA_DOCKER           Standard "docker" (z. B. "sudo docker")
    --timeout SEKUNDEN   AURORA_HEALTH_TIMEOUT   Standard 5
    --disk-path PFAD     AURORA_HEALTH_DISK_PATH Standard Home-Verzeichnis
    --providers URLS     AURORA_HEALTH_PROVIDERS Kommaliste; leer = config/models.yaml

Jeder Check liefert ``ok``, ``warnung``, ``fehler`` oder ``uebersprungen``.
Die Ausgabe ist JSON auf stdout; der Exit-Code ist 0 (alles ok),
1 (mindestens eine Warnung) oder 2 (mindestens ein Fehler). Einzelne
Pruefungen und ihre Grenzwerte sind injizierbar, damit die Tests ohne
Docker, Netz oder Datenbank laufen.
"""

from __future__ import annotations

import argparse
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from pathlib import Path
from typing import Any

# Direktaufruf ``python scripts/health.py`` legt nur ``scripts/`` in
# sys.path. Fuer ``core``-Importe aus dem Projektwurzelverzeichnis sorgen.
_PROJEKT = Path(__file__).resolve().parent.parent
if str(_PROJEKT) not in sys.path:
    sys.path.insert(0, str(_PROJEKT))

from core.budget_manager import BudgetLevel, BudgetManager, BudgetStatus  # noqa: E402
from core.budget_repository import Budget, month_start  # noqa: E402
from core.money import cents_to_eur, eur_to_cents  # noqa: E402

STANDARD_API = "http://127.0.0.1:8000/health"
STANDARD_TIMEOUT = 5.0
HEARTBEAT_PFAD = "/tmp/aurora-worker.heartbeat"
STANDARD_BUDGET_EUR = "25"


class Status(StrEnum):
    OK = "ok"
    WARNUNG = "warnung"
    FEHLER = "fehler"
    UEBERSPRUNGEN = "uebersprungen"


EXIT_CODES = {Status.OK: 0, Status.WARNUNG: 1, Status.FEHLER: 2}


class HealthCheckError(Exception):
    """Fehler mit einer fuer die Ausgabe bestimmten, kurzen Meldung."""


@dataclass(frozen=True)
class CommandResult:
    returncode: int
    stdout: str = ""
    stderr: str = ""


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: Status
    detail: str
    duration_ms: int = 0


@dataclass(frozen=True)
class Check:
    """Eine benannte Pruefung; ``run`` liefert Status und Kurztext."""

    name: str
    run: Callable[[], tuple[Status, str]]


CommandRunner = Callable[[Sequence[str], float], CommandResult]
HttpGet = Callable[[str, float], tuple[int, str]]
HeadRequest = Callable[[str, float], int]
DiskUsage = Callable[[str | os.PathLike[str]], tuple[int, int, int]]
MeminfoReader = Callable[[Path], tuple[int, int]]


# -- Standard-Schnittstellen (werden von den Tests ersetzt) ----------------
def default_command_runner(args: Sequence[str], timeout: float) -> CommandResult:
    fertig = subprocess.run(
        list(args),
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    return CommandResult(fertig.returncode, fertig.stdout, fertig.stderr)


def default_http_get(url: str, timeout: float) -> tuple[int, str]:
    anfrage = urllib.request.Request(
        url, method="GET", headers={"User-Agent": "aurora-health/1"}
    )
    try:
        with urllib.request.urlopen(anfrage, timeout=timeout) as antwort:
            return antwort.status, antwort.read(65536).decode("utf-8", "replace")
    except urllib.error.HTTPError as fehler:
        return fehler.code, ""


def default_head(url: str, timeout: float) -> int:
    """HEAD ohne Schluessel. Jede HTTP-Antwort gilt als erreichbar."""
    anfrage = urllib.request.Request(
        url, method="HEAD", headers={"User-Agent": "aurora-health/1"}
    )
    try:
        with urllib.request.urlopen(anfrage, timeout=timeout) as antwort:
            return antwort.status
    except urllib.error.HTTPError as fehler:
        return fehler.code


def _split_docker(wert: str) -> tuple[str, ...]:
    teile = shlex.split(wert)
    if not teile:
        raise HealthCheckError("Docker-Befehl ist leer")
    return tuple(teile)


# -- Docker ---------------------------------------------------------------
def parse_docker_ps(ausgabe: str) -> dict[str, str]:
    """Wandelt ``docker ps --format '{{.Names}}\\t{{.State}}'`` um."""
    ergebnis: dict[str, str] = {}
    for zeile in ausgabe.splitlines():
        teile = zeile.strip().split("\t")
        if len(teile) < 2:
            continue
        name = teile[0].strip()
        zustand = teile[1].strip()
        if name:
            ergebnis[name] = zustand
    return ergebnis


def find_container(container: dict[str, str], service: str) -> str | None:
    """Findet ``<projekt>-<service>-1`` (Compose v2) oder den exakten Namen."""
    for name in container:
        if name == service or name.endswith(f"-{service}-1"):
            return name
    return None


class DockerInventory:
    """Liest ``docker ps`` einmal und merkt sich das Ergebnis."""

    def __init__(
        self, runner: CommandRunner, docker: Sequence[str], timeout: float
    ) -> None:
        self._runner = runner
        self._docker = tuple(docker)
        self._timeout = timeout
        self._cache: dict[str, str] | None = None

    def containers(self) -> dict[str, str]:
        if self._cache is None:
            ergebnis = self._runner(
                [*self._docker, "ps", "--format", "{{.Names}}\t{{.State}}"],
                self._timeout,
            )
            if ergebnis.returncode != 0:
                raise HealthCheckError("docker ps ist fehlgeschlagen")
            self._cache = parse_docker_ps(ergebnis.stdout)
        return self._cache

    def find(self, service: str) -> str | None:
        return find_container(self.containers(), service)


# -- Einzelne Pruefungen --------------------------------------------------
def api_check(
    name: str, url: str, http_get: HttpGet, timeout: float
) -> Check:
    def run() -> tuple[Status, str]:
        status_code, koerper = http_get(url, timeout)
        if status_code != 200:
            return Status.FEHLER, f"HTTP {status_code}"
        try:
            daten = json.loads(koerper)
        except json.JSONDecodeError:
            return Status.WARNUNG, "HTTP 200, Antwort ist kein JSON"
        zustand = str(daten.get("status", "")).strip().lower()
        if zustand == "ok":
            return Status.OK, "HTTP 200, status ok"
        if zustand:
            return Status.WARNUNG, f"HTTP 200, status {zustand}"
        return Status.WARNUNG, "HTTP 200, status fehlt"

    return Check(name, run)


def containers_check(
    inventory: DockerInventory, services: Sequence[str]
) -> Check:
    def run() -> tuple[Status, str]:
        vorhanden = inventory.containers()
        fehlend: list[str] = []
        gestoppt: list[str] = []
        for service in services:
            treffer = find_container(vorhanden, service)
            if treffer is None:
                fehlend.append(service)
            elif vorhanden[treffer] != "running":
                gestoppt.append(f"{service}={vorhanden[treffer] or 'unbekannt'}")
        if fehlend or gestoppt:
            teile = []
            if fehlend:
                teile.append("fehlt: " + ", ".join(fehlend))
            if gestoppt:
                teile.append("nicht running: " + ", ".join(gestoppt))
            return Status.FEHLER, "; ".join(teile)
        return Status.OK, f"{len(services)} Container laufen"

    return Check("container", run)


def postgres_check(
    inventory: DockerInventory,
    docker: Sequence[str],
    runner: CommandRunner,
    timeout: float,
) -> Check:
    def run() -> tuple[Status, str]:
        container = inventory.find("postgres")
        if container is None:
            return Status.FEHLER, "Postgres-Container nicht gefunden"
        ergebnis = runner([*docker, "exec", container, "pg_isready", "-q"], timeout)
        if ergebnis.returncode != 0:
            return Status.FEHLER, f"pg_isready Exit {ergebnis.returncode}"
        return Status.OK, f"pg_isready in {container}"

    return Check("postgres", run)


def worker_check(
    inventory: DockerInventory,
    docker: Sequence[str],
    runner: CommandRunner,
    timeout: float,
    *,
    max_age_s: int = 120,
    heartbeat: str = HEARTBEAT_PFAD,
) -> Check:
    skript = (
        "import os,sys,time; p=sys.argv[1]; "
        "sys.exit(3) if not os.path.exists(p) "
        "else print(int(time.time()-os.stat(p).st_mtime))"
    )

    def run() -> tuple[Status, str]:
        container = inventory.find("aurora-worker")
        if container is None:
            return Status.FEHLER, "Worker-Container nicht gefunden"
        ergebnis = runner(
            [*docker, "exec", container, "python", "-c", skript, heartbeat], timeout
        )
        if ergebnis.returncode != 0:
            return Status.FEHLER, f"kein Heartbeat (Exit {ergebnis.returncode})"
        try:
            alter = int(ergebnis.stdout.strip())
        except ValueError as fehler:
            raise HealthCheckError("Heartbeat nicht lesbar") from fehler
        alter = max(0, alter)
        if alter > max_age_s:
            return Status.FEHLER, f"Heartbeat {alter}s alt (Grenze {max_age_s}s)"
        return Status.OK, f"Heartbeat {alter}s alt"

    return Check("worker-heartbeat", run)


def disk_check(
    name: str,
    path: str | os.PathLike[str],
    *,
    warn_percent: float,
    fail_percent: float,
    disk_usage: DiskUsage = shutil.disk_usage,
) -> Check:
    def run() -> tuple[Status, str]:
        gesamt, belegt, frei = disk_usage(path)
        if gesamt <= 0:
            return Status.FEHLER, "Speichergroesse unbekannt"
        anteil = belegt / gesamt * 100
        detail = f"{anteil:.1f}% belegt, {frei / 1024**3:.1f} GiB frei ({path})"
        if anteil >= fail_percent:
            return Status.FEHLER, detail
        if anteil >= warn_percent:
            return Status.WARNUNG, detail
        return Status.OK, detail

    return Check(name, run)


def read_meminfo(path: Path) -> tuple[int, int]:
    werte: dict[str, int] = {}
    try:
        inhalt = path.read_text(encoding="utf-8")
    except FileNotFoundError as fehler:
        raise HealthCheckError("keine /proc/meminfo (kein Linux)") from fehler
    for zeile in inhalt.splitlines():
        if ":" not in zeile:
            continue
        schluessel, rest = zeile.split(":", 1)
        teile = rest.split()
        if not teile:
            continue
        try:
            werte[schluessel.strip()] = int(teile[0])
        except ValueError:
            continue
    gesamt = werte.get("MemTotal")
    verfuegbar = werte.get("MemAvailable")
    if not gesamt or verfuegbar is None:
        raise HealthCheckError("MemTotal/MemAvailable fehlt in /proc/meminfo")
    return gesamt, verfuegbar


def ram_check(
    name: str,
    meminfo: Path,
    *,
    warn_mb: int,
    fail_mb: int,
    reader: MeminfoReader = read_meminfo,
) -> Check:
    def run() -> tuple[Status, str]:
        try:
            gesamt, verfuegbar = reader(meminfo)
        except HealthCheckError as fehler:
            if "kein Linux" in str(fehler):
                return Status.UEBERSPRUNGEN, str(fehler)
            raise
        verfuegbar_mb = verfuegbar // 1024
        anteil = verfuegbar / gesamt * 100 if gesamt else 0.0
        detail = (
            f"{verfuegbar_mb} MiB verfuegbar ({anteil:.0f}% von "
            f"{gesamt // 1024} MiB)"
        )
        if verfuegbar_mb < fail_mb:
            return Status.FEHLER, detail
        if verfuegbar_mb < warn_mb:
            return Status.WARNUNG, detail
        return Status.OK, detail

    return Check(name, run)


def provider_check(
    name: str, urls: Sequence[str], head: HeadRequest, timeout: float
) -> Check:
    def run() -> tuple[Status, str]:
        if not urls:
            return Status.UEBERSPRUNGEN, "keine Provider-Adresse konfiguriert"
        erreichbar = 0
        fehler: list[str] = []
        for url in urls:
            try:
                head(url, timeout)
            except Exception as problem:  # noqa: BLE001 - nur Typ, nie Details
                fehler.append(f"{url}: {type(problem).__name__}")
            else:
                erreichbar += 1
        if fehler:
            return (
                Status.FEHLER,
                f"{erreichbar}/{len(urls)} erreichbar; " + ", ".join(fehler),
            )
        return Status.OK, f"{erreichbar}/{len(urls)} erreichbar (HEAD ohne Schluessel)"

    return Check(name, run)


def budget_check(name: str, provider: Callable[[], BudgetStatus]) -> Check:
    def run() -> tuple[Status, str]:
        zustand = provider()
        belegt = zustand.spent_cents + zustand.reserved_cents
        detail = (
            f"{zustand.level.value}: {cents_to_eur(belegt)} EUR belegt, "
            f"{cents_to_eur(zustand.available_cents)} EUR verfuegbar "
            f"(Limit {cents_to_eur(zustand.limit_cents)})"
        )
        if zustand.level in (BudgetLevel.GESPERRT, BudgetLevel.KILL_SWITCH):
            return Status.FEHLER, detail
        if zustand.level in (BudgetLevel.WARNUNG, BudgetLevel.DROSSELN):
            return Status.WARNUNG, detail
        return Status.OK, detail

    return Check(name, run)


class _SingleBudgetStore:
    """Liest das Monatsbudget aus einer Zeile, ohne etwas zu schreiben."""

    def __init__(self, budget: Budget) -> None:
        self._budget = budget

    def get_budget(self, month: Any) -> Budget | None:
        return self._budget if month == self._budget.month else None

    def ensure_budget(self, month: Any, limit_cents: int) -> Budget:
        return self._budget


def container_budget_provider(
    inventory: DockerInventory,
    docker: Sequence[str],
    runner: CommandRunner,
    timeout: float,
    *,
    limit_eur: str = STANDARD_BUDGET_EUR,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> Callable[[], BudgetStatus]:
    """Liest das Budget per ``psql`` im Postgres-Container (nur SELECT)."""

    def read() -> BudgetStatus:
        container = inventory.find("postgres")
        if container is None:
            raise HealthCheckError("Postgres-Container nicht gefunden")
        sql = (
            "SELECT limit_eur::text, reserved_eur::text, spent_eur::text, "
            "kill_switch::text FROM budgets WHERE month = "
            "date_trunc('month', (now() AT TIME ZONE 'utc'))::date"
        )
        ergebnis = runner(
            [
                *docker,
                "exec",
                container,
                "psql",
                "-X",
                "-U",
                os.environ.get("POSTGRES_USER", "aurora"),
                "-d",
                os.environ.get("POSTGRES_DB", "aurora"),
                "-At",
                "-F",
                "\t",
                "-c",
                sql,
            ],
            timeout,
        )
        if ergebnis.returncode != 0:
            raise HealthCheckError("Budgetabfrage fehlgeschlagen")
        jetzt = clock()
        zeile = ergebnis.stdout.strip()
        if not zeile:
            budget = Budget(
                id="00000000-0000-0000-0000-000000000000",
                month=month_start(jetzt),
                limit_cents=eur_to_cents(limit_eur),
            )
        else:
            teile = [teil.strip() for teil in zeile.split("\t")]
            if len(teile) != 4:
                raise HealthCheckError("Budgetzeile unlesbar")
            try:
                budget = Budget(
                    id="00000000-0000-0000-0000-000000000000",
                    month=month_start(jetzt),
                    limit_cents=eur_to_cents(Decimal(teile[0])),
                    reserved_cents=eur_to_cents(Decimal(teile[1])),
                    spent_cents=eur_to_cents(Decimal(teile[2])),
                    kill_switch=teile[3].lower() in {"t", "true", "1"},
                )
            except (ValueError, ArithmeticError) as fehler:
                raise HealthCheckError("Budgetzeile unlesbar") from fehler
        return BudgetManager(_SingleBudgetStore(budget), limit_eur=limit_eur).status(jetzt)

    return read


# -- Ausfuehrung und Bericht ---------------------------------------------
def execute(checks: Sequence[Check]) -> list[CheckResult]:
    ergebnisse: list[CheckResult] = []
    for check in checks:
        start = time.monotonic()
        try:
            status, detail = check.run()
        except HealthCheckError as fehler:
            status, detail = Status.FEHLER, str(fehler)
        except Exception as problem:  # noqa: BLE001 - nie interne Details ausgeben
            status, detail = Status.FEHLER, f"unerwarteter Fehler: {type(problem).__name__}"
        dauer = int((time.monotonic() - start) * 1000)
        ergebnisse.append(CheckResult(check.name, status, detail, dauer))
    return ergebnisse


def overall_status(ergebnisse: Sequence[CheckResult]) -> Status:
    if any(ergebnis.status is Status.FEHLER for ergebnis in ergebnisse):
        return Status.FEHLER
    if any(ergebnis.status is Status.WARNUNG for ergebnis in ergebnisse):
        return Status.WARNUNG
    return Status.OK


def build_report(
    ergebnisse: Sequence[CheckResult],
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    gesamt = overall_status(ergebnisse)
    return {
        "status": gesamt.value,
        "exit_code": EXIT_CODES[gesamt],
        "checked_at": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        "checks": [
            {
                "name": ergebnis.name,
                "status": ergebnis.status.value,
                "detail": ergebnis.detail,
                "duration_ms": ergebnis.duration_ms,
            }
            for ergebnis in ergebnisse
        ],
    }


@dataclass(frozen=True)
class HealthConfig:
    api_url: str = STANDARD_API
    docker: tuple[str, ...] = ("docker",)
    timeout: float = STANDARD_TIMEOUT
    services: tuple[str, ...] = ("postgres", "aurora-api", "aurora-worker")
    disk_path: str = str(Path.home())
    disk_warn_percent: float = 85.0
    disk_fail_percent: float = 95.0
    meminfo: Path = Path("/proc/meminfo")
    ram_warn_mb: int = 1024
    ram_fail_mb: int = 256
    heartbeat_max_age_s: int = 120
    provider_urls: tuple[str, ...] = ()
    budget_limit_eur: str = STANDARD_BUDGET_EUR
    # Platzhalter, falls die ersten Checks bereits scheitern.
    budget_provider: Callable[[], BudgetStatus] | None = None


def build_checks(
    config: HealthConfig,
    *,
    runner: CommandRunner = default_command_runner,
    http_get: HttpGet = default_http_get,
    head: HeadRequest = default_head,
    disk_usage: DiskUsage = shutil.disk_usage,
    meminfo_reader: MeminfoReader = read_meminfo,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> list[Check]:
    inventory = DockerInventory(runner, config.docker, config.timeout)
    budget_provider = config.budget_provider or container_budget_provider(
        inventory,
        config.docker,
        runner,
        config.timeout,
        limit_eur=config.budget_limit_eur,
        clock=clock,
    )
    return [
        api_check("api", config.api_url, http_get, config.timeout),
        containers_check(inventory, config.services),
        postgres_check(inventory, config.docker, runner, config.timeout),
        worker_check(
            inventory,
            config.docker,
            runner,
            config.timeout,
            max_age_s=config.heartbeat_max_age_s,
        ),
        disk_check(
            "speicherplatz",
            config.disk_path,
            warn_percent=config.disk_warn_percent,
            fail_percent=config.disk_fail_percent,
            disk_usage=disk_usage,
        ),
        ram_check(
            "ram",
            config.meminfo,
            warn_mb=config.ram_warn_mb,
            fail_mb=config.ram_fail_mb,
            reader=meminfo_reader,
        ),
        provider_check("provider", config.provider_urls, head, config.timeout),
        budget_check("budget", budget_provider),
    ]


def _provider_urls(pfad: Path) -> tuple[str, ...]:
    """Liest die eindeutigen ``base_url``-Werte aus ``config/models.yaml``."""
    try:
        import yaml
    except ImportError:  # pragma: no cover - PyYAML ist Projektabhaengigkeit
        return ()
    try:
        daten = yaml.safe_load(pfad.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return ()
    if not isinstance(daten, dict):
        return ()
    provider = daten.get("providers")
    if not isinstance(provider, dict):
        return ()
    urls: list[str] = []
    for eintrag in provider.values():
        if not isinstance(eintrag, dict):
            continue
        url = eintrag.get("base_url")
        if isinstance(url, str) and url and url not in urls:
            urls.append(url)
    return tuple(urls)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Deterministische AURORA-Betriebspruefung (JSON, Exit-Code)."
    )
    parser.add_argument(
        "--api-url",
        default=os.environ.get("AURORA_HEALTH_API_URL", STANDARD_API),
    )
    parser.add_argument(
        "--docker",
        default=os.environ.get("AURORA_DOCKER", "docker"),
        help="Docker-Befehl, z. B. 'sudo docker'",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=float(os.environ.get("AURORA_HEALTH_TIMEOUT", STANDARD_TIMEOUT)),
    )
    parser.add_argument(
        "--disk-path",
        default=os.environ.get("AURORA_HEALTH_DISK_PATH", str(Path.home())),
    )
    parser.add_argument(
        "--providers",
        default=os.environ.get("AURORA_HEALTH_PROVIDERS", ""),
        help="Kommaliste von URLs; leer = config/models.yaml",
    )
    args = parser.parse_args(argv)

    if args.providers:
        provider_urls = tuple(
            url.strip() for url in args.providers.split(",") if url.strip()
        )
    else:
        provider_urls = _provider_urls(_PROJEKT / "config" / "models.yaml")

    config = HealthConfig(
        api_url=args.api_url,
        docker=_split_docker(args.docker),
        timeout=args.timeout,
        disk_path=args.disk_path,
        provider_urls=provider_urls,
        budget_limit_eur=os.environ.get("AURORA_BUDGET_EUR", STANDARD_BUDGET_EUR),
    )
    ergebnisse = execute(build_checks(config))
    bericht = build_report(ergebnisse)
    print(json.dumps(bericht, ensure_ascii=False, indent=2))
    return int(bericht["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
