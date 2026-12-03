"""Tests fuer scripts/health.py (Etappe E11, T1) – ohne Docker, Netz, DB.

Alle Schnittstellen (docker ps/exec, HTTP, HEAD, Speicherplatz, /proc) werden
durch Fakes ersetzt. Geprueft werden Status, Grenzwerte, JSON-Bericht und
Exit-Codes.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from scripts.health import (
    Check,
    CheckResult,
    CommandResult,
    DockerInventory,
    HealthCheckError,
    Status,
    _provider_urls,
    _split_docker,
    api_check,
    budget_check,
    build_report,
    container_budget_provider,
    containers_check,
    disk_check,
    execute,
    find_container,
    overall_status,
    parse_docker_ps,
    postgres_check,
    provider_check,
    ram_check,
    read_meminfo,
    worker_check,
)

PS_AUSGABE = (
    "aurora-postgres-1\trunning\n"
    "aurora-aurora-api-1\trunning\n"
    "aurora-aurora-worker-1\trunning\n"
)


class FakeRunner:
    def __init__(self, handler) -> None:
        self._handler = handler
        self.calls: list[list[str]] = []

    def __call__(self, args, timeout):
        self.calls.append(list(args))
        return self._handler(list(args))


def _status(check: Check) -> tuple[Status, str]:
    ergebnis = execute([check])[0]
    return ergebnis.status, ergebnis.detail


def _docker_handler(*, ps: str = PS_AUSGABE, exec_result: CommandResult | None = None):
    def handler(args: list[str]) -> CommandResult:
        if "ps" in args:
            return CommandResult(0, ps)
        if "pg_isready" in args:
            return CommandResult(0, "")
        return exec_result or CommandResult(0, "0")

    return handler


def _budget_status(level: str, *, spent: int = 0, reserved: int = 0):
    from core.budget_manager import BudgetLevel, BudgetStatus

    stufe = BudgetLevel(level)
    return BudgetStatus(
        month=date(2026, 11, 1),
        limit_cents=2500,
        spent_cents=spent,
        reserved_cents=reserved,
        safety_reserve_cents=300,
        available_cents=max(0, 2500 - spent - reserved - 300),
        level=stufe,
        kill_switch=stufe is BudgetLevel.KILL_SWITCH,
        warn_cents=1500,
        throttle_cents=2000,
        block_cents=2200,
        kill_cents=2500,
    )


# -- Docker-Auswertung -----------------------------------------------------
def test_parse_docker_ps_und_find_container() -> None:
    container = parse_docker_ps(PS_AUSGABE + "\nkaputte zeile\n")
    assert container["aurora-postgres-1"] == "running"
    assert find_container(container, "postgres") == "aurora-postgres-1"
    assert find_container(container, "aurora-api") == "aurora-aurora-api-1"
    assert find_container(container, "aurora-worker") == "aurora-aurora-worker-1"
    assert find_container(container, "fehlt") is None


def test_container_check_alle_laufen() -> None:
    runner = FakeRunner(_docker_handler())
    inventory = DockerInventory(runner, ("docker",), 5.0)
    status, detail = _status(
        containers_check(inventory, ("postgres", "aurora-api", "aurora-worker"))
    )
    assert status is Status.OK
    assert "3 Container" in detail
    assert sum(1 for aufruf in runner.calls if "ps" in aufruf) == 1


def test_container_check_erkennt_fehlenden_und_gestoppten_container() -> None:
    ps = "aurora-postgres-1\trunning\naurora-aurora-api-1\texited\n"
    inventory = DockerInventory(FakeRunner(_docker_handler(ps=ps)), ("docker",), 5.0)
    status, detail = _status(
        containers_check(inventory, ("postgres", "aurora-api", "aurora-worker"))
    )
    assert status is Status.FEHLER
    assert "aurora-worker" in detail
    assert "aurora-api=exited" in detail


# -- API -------------------------------------------------------------------
def test_api_ok_warnung_und_fehler() -> None:
    ok = api_check("api", "http://x/health", lambda u, t: (200, '{"status":"ok"}'), 5)
    assert _status(ok)[0] is Status.OK

    warnung = api_check(
        "api", "http://x/health", lambda u, t: (200, '{"status":"degraded"}'), 5
    )
    assert _status(warnung)[0] is Status.WARNUNG

    fehler = api_check("api", "http://x/health", lambda u, t: (503, ""), 5)
    assert _status(fehler)[0] is Status.FEHLER


def test_api_antwort_ohne_json_ist_warnung() -> None:
    check = api_check("api", "http://x/health", lambda u, t: (200, "<html>"), 5)
    assert _status(check)[0] is Status.WARNUNG


# -- Postgres --------------------------------------------------------------
def test_postgres_ok_und_fehlend() -> None:
    runner = FakeRunner(_docker_handler())
    inventory = DockerInventory(runner, ("docker",), 5.0)
    assert _status(postgres_check(inventory, ("docker",), runner, 5.0))[0] is Status.OK
    assert any("pg_isready" in aufruf for aufruf in runner.calls)

    leer = FakeRunner(_docker_handler(ps=""))
    leere_inventory = DockerInventory(leer, ("docker",), 5.0)
    status, detail = _status(
        postgres_check(leere_inventory, ("docker",), leer, 5.0)
    )
    assert status is Status.FEHLER
    assert "nicht gefunden" in detail


def test_postgres_fehler_exitcode() -> None:
    def handler(args):
        if "ps" in args:
            return CommandResult(0, PS_AUSGABE)
        return CommandResult(1, "")

    runner = FakeRunner(handler)
    inventory = DockerInventory(runner, ("docker",), 5.0)
    status, detail = _status(postgres_check(inventory, ("docker",), runner, 5.0))
    assert status is Status.FEHLER
    assert "Exit 1" in detail


# -- Worker-Heartbeat ------------------------------------------------------
def _worker_check(exec_result: CommandResult):
    runner = FakeRunner(_docker_handler(exec_result=exec_result))
    inventory = DockerInventory(runner, ("docker",), 5.0)
    return worker_check(inventory, ("docker",), runner, 5.0, max_age_s=120)


def test_worker_heartbeat_frisch_und_alt() -> None:
    assert _status(_worker_check(CommandResult(0, "5")))[0] is Status.OK
    assert _status(_worker_check(CommandResult(0, "500")))[0] is Status.FEHLER


def test_worker_heartbeat_fehlt_oder_unlesbar() -> None:
    assert _status(_worker_check(CommandResult(3, "")))[0] is Status.FEHLER
    assert _status(_worker_check(CommandResult(0, "abc")))[0] is Status.FEHLER


# -- Speicherplatz ---------------------------------------------------------
@pytest.mark.parametrize(
    ("belegt", "erwartet"),
    [(500, Status.OK), (860, Status.WARNUNG), (960, Status.FEHLER)],
)
def test_speicherplatz_grenzwerte(belegt: int, erwartet: Status) -> None:
    check = disk_check(
        "speicherplatz",
        "/",
        warn_percent=85,
        fail_percent=95,
        disk_usage=lambda path: (1000, belegt, 1000 - belegt),
    )
    assert _status(check)[0] is erwartet


def test_speicherplatz_unbekannte_groesse() -> None:
    check = disk_check(
        "speicherplatz",
        "/",
        warn_percent=85,
        fail_percent=95,
        disk_usage=lambda path: (0, 0, 0),
    )
    assert _status(check)[0] is Status.FEHLER


# -- RAM -------------------------------------------------------------------
@pytest.mark.parametrize(
    ("verfuegbar_kb", "erwartet"),
    [(2 * 1024 * 1024, Status.OK), (700 * 1024, Status.WARNUNG), (100 * 1024, Status.FEHLER)],
)
def test_ram_grenzwerte(verfuegbar_kb: int, erwartet: Status) -> None:
    check = ram_check(
        "ram",
        Path("/proc/meminfo"),
        warn_mb=1024,
        fail_mb=256,
        reader=lambda pfad: (8 * 1024 * 1024, verfuegbar_kb),
    )
    assert _status(check)[0] is erwartet


def test_ram_ohne_linux_ist_uebersprungen() -> None:
    def reader(pfad: Path) -> tuple[int, int]:
        raise HealthCheckError("keine /proc/meminfo (kein Linux)")

    check = ram_check("ram", Path("/x"), warn_mb=1024, fail_mb=256, reader=reader)
    assert _status(check)[0] is Status.UEBERSPRUNGEN


def test_read_meminfo_liest_werte(tmp_path: Path) -> None:
    datei = tmp_path / "meminfo"
    datei.write_text(
        "MemTotal:       8388608 kB\n"
        "MemFree:         123456 kB\n"
        "MemAvailable:   2097152 kB\n",
        encoding="utf-8",
    )
    assert read_meminfo(datei) == (8388608, 2097152)


def test_read_meminfo_unvollstaendig(tmp_path: Path) -> None:
    datei = tmp_path / "meminfo"
    datei.write_text("MemTotal: 100 kB\n", encoding="utf-8")
    with pytest.raises(HealthCheckError):
        read_meminfo(datei)


# -- Provider --------------------------------------------------------------
def test_provider_erreichbar_auch_bei_http_fehler() -> None:
    check = provider_check(
        "provider", ("https://a", "https://b"), lambda url, t: 405, 5
    )
    assert _status(check)[0] is Status.OK


def test_provider_nicht_erreichbar() -> None:
    def head(url: str, timeout: float) -> int:
        if "b" in url:
            raise OSError("kein Netz")
        return 200

    status, detail = _status(provider_check("provider", ("https://a", "https://b"), head, 5))
    assert status is Status.FEHLER
    assert "1/2" in detail


def test_provider_ohne_adressen_uebersprungen() -> None:
    assert _status(provider_check("provider", (), lambda u, t: 200, 5))[0] is (
        Status.UEBERSPRUNGEN
    )


# -- Budget ----------------------------------------------------------------
@pytest.mark.parametrize(
    ("level", "erwartet"),
    [
        ("OK", Status.OK),
        ("WARNUNG", Status.WARNUNG),
        ("DROSSELN", Status.WARNUNG),
        ("GESPERRT", Status.FEHLER),
        ("KILL_SWITCH", Status.FEHLER),
    ],
)
def test_budget_stufen(level: str, erwartet: Status) -> None:
    check = budget_check("budget", lambda: _budget_status(level))
    assert _status(check)[0] is erwartet


def test_budget_provider_liest_zeile_aus_container() -> None:
    def handler(args):
        if "ps" in args:
            return CommandResult(0, PS_AUSGABE)
        return CommandResult(0, "25.00\t0.00\t10.00\tf\n")

    runner = FakeRunner(handler)
    inventory = DockerInventory(runner, ("docker",), 5.0)
    provider = container_budget_provider(
        inventory,
        ("docker",),
        runner,
        5.0,
        clock=lambda: datetime(2026, 11, 20, 12, 0, tzinfo=UTC),
    )
    zustand = provider()
    assert zustand.level.value == "OK"
    assert zustand.spent_cents == 1000
    assert zustand.limit_cents == 2500


def test_budget_provider_ohne_zeile_nutzt_standardlimit() -> None:
    runner = FakeRunner(_docker_handler(exec_result=CommandResult(0, "")))
    inventory = DockerInventory(runner, ("docker",), 5.0)
    provider = container_budget_provider(
        inventory,
        ("docker",),
        runner,
        5.0,
        limit_eur="25",
        clock=lambda: datetime(2026, 11, 20, 12, 0, tzinfo=UTC),
    )
    zustand = provider()
    assert zustand.level.value == "OK"
    assert zustand.limit_cents == 2500
    assert zustand.spent_cents == 0


def test_budget_provider_fehler_wird_fehlercheck() -> None:
    runner = FakeRunner(_docker_handler(exec_result=CommandResult(1, "")))
    inventory = DockerInventory(runner, ("docker",), 5.0)
    provider = container_budget_provider(inventory, ("docker",), runner, 5.0)
    status, detail = _status(budget_check("budget", provider))
    assert status is Status.FEHLER
    assert "Budgetabfrage" in detail


# -- Bericht und Ausfuehrung ----------------------------------------------
def _result(name: str, status: Status) -> CheckResult:
    return CheckResult(name, status, "detail", 1)


def test_gesamtstatus_und_exit_codes() -> None:
    assert overall_status([_result("a", Status.OK)]) is Status.OK
    assert overall_status([_result("a", Status.OK), _result("b", Status.WARNUNG)]) is (
        Status.WARNUNG
    )
    assert overall_status(
        [_result("a", Status.WARNUNG), _result("b", Status.FEHLER)]
    ) is Status.FEHLER
    assert overall_status([_result("a", Status.UEBERSPRUNGEN)]) is Status.OK

    assert build_report([])["exit_code"] == 0
    assert build_report([_result("a", Status.WARNUNG)])["exit_code"] == 1
    assert build_report([_result("a", Status.FEHLER)])["exit_code"] == 2


def test_bericht_ist_json_serialisierbar() -> None:
    bericht = build_report(
        [_result("api", Status.OK)], now=datetime(2026, 11, 20, tzinfo=UTC)
    )
    text = json.dumps(bericht, ensure_ascii=False)
    geladen = json.loads(text)
    assert geladen["status"] == "ok"
    assert geladen["checked_at"] == "2026-11-20T00:00:00+00:00"
    assert geladen["checks"][0]["name"] == "api"


def test_execute_faengt_fehler_ohne_details() -> None:
    def kaputt() -> tuple[Status, str]:
        raise ValueError("geheim: sk-test-123")

    ergebnis = execute([Check("x", kaputt)])[0]
    assert ergebnis.status is Status.FEHLER
    assert "ValueError" in ergebnis.detail
    assert "sk-test-123" not in ergebnis.detail

    def bekannt() -> tuple[Status, str]:
        raise HealthCheckError("docker fehlt")

    ergebnis = execute([Check("y", bekannt)])[0]
    assert ergebnis.detail == "docker fehlt"


def test_docker_befehl_und_provider_urls(tmp_path: Path) -> None:
    assert _split_docker("docker") == ("docker",)
    assert _split_docker("sudo docker") == ("sudo", "docker")

    config = tmp_path / "models.yaml"
    config.write_text(
        "providers:\n"
        "  a:\n    base_url: https://a/api\n"
        "  b:\n    base_url: https://b/api\n"
        "  c:\n    base_url: https://a/api\n",
        encoding="utf-8",
    )
    assert _provider_urls(config) == ("https://a/api", "https://b/api")
    assert _provider_urls(tmp_path / "fehlt.yaml") == ()


def test_budget_abfrage_nennt_benutzer_und_datenbank_explizit() -> None:
    """Ohne -U/-d versucht psql den Systembenutzer root und scheitert (im echten Lauf beobachtet)."""
    aufrufe: list[list[str]] = []

    def handler(args):
        aufrufe.append(list(args))
        if "ps" in args:
            return CommandResult(0, PS_AUSGABE)
        return CommandResult(0, "25.00\t0.00\t10.00\tf\n")

    runner = FakeRunner(handler)
    inventory = DockerInventory(runner, ("docker",), 5.0)
    container_budget_provider(
        inventory, ("docker",), runner, 5.0,
        clock=lambda: datetime(2026, 11, 20, 12, 0, tzinfo=UTC),
    )()
    psql = next(a for a in aufrufe if "psql" in a)
    assert "-U" in psql and "-d" in psql
