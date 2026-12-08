"""Sandbox-Client gegen den echten Runner im selben Prozess (E15, T3).

Der Client schreibt Jobs über Dateien und wartet auf das Ergebnis. Fehlt der
Runner, gibt es einen klaren Fehler – niemals eine Ausführung im Worker.
"""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import pytest

import sandbox.runner as runner
from core.sandbox_client import (
    SandboxClient,
    SandboxCommandRejected,
    SandboxResult,
    SandboxResultRejected,
    SandboxUnavailable,
    validiere_ergebnis,
)


class _RunnerThread:
    def __init__(self, jobs: Path, workspace_root: Path) -> None:
        self.stop = threading.Event()
        self.thread = threading.Thread(
            target=runner.serve,
            args=(jobs, workspace_root),
            kwargs={"stop": self.stop, "pause": 0.01},
            daemon=True,
        )

    def __enter__(self) -> _RunnerThread:
        self.thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        self.stop.set()
        self.thread.join(timeout=5)


@pytest.fixture()
def umgebung(tmp_path: Path):
    jobs = tmp_path / "jobs"
    (jobs / "inbox").mkdir(parents=True)
    (jobs / "outbox").mkdir(parents=True)
    workspace_root = tmp_path / "ws"
    workspace = workspace_root / "demo"
    workspace.mkdir(parents=True)
    (workspace / "test_demo.py").write_text(
        "def test_ok():\n    assert 2 + 2 == 4\n", encoding="utf-8"
    )
    return jobs, workspace_root, workspace


def test_client_fuehrt_tests_ueber_den_runner_aus(umgebung) -> None:
    jobs, workspace_root, _ = umgebung
    client = SandboxClient(jobs, timeout_s=30, pause=0.01)

    with _RunnerThread(jobs, workspace_root):
        ergebnis = client.run("demo", ["python", "-m", "pytest", "-q"])

    assert isinstance(ergebnis, SandboxResult)
    assert ergebnis.returncode == 0
    assert "1 passed" in ergebnis.stdout
    assert ergebnis.timed_out is False
    assert ergebnis.dauer_s >= 0


def test_ohne_runner_klarer_fehler(umgebung) -> None:
    jobs, _, _ = umgebung
    client = SandboxClient(jobs, timeout_s=1, pause=0.01)

    start = time.monotonic()
    with pytest.raises(SandboxUnavailable):
        client.run("demo", ["python", "-m", "pytest", "-q"])

    assert time.monotonic() - start < 15
    # Der Job wurde nicht heimlich im Worker ausgeführt.
    assert not list((jobs / "outbox").glob("*.json"))


def test_verbotene_befehle_werden_vor_dem_schreiben_abgelehnt(umgebung) -> None:
    jobs, _, _ = umgebung
    client = SandboxClient(jobs, timeout_s=5, pause=0.01)

    for befehl in (
        ["curl", "http://example.invalid"],
        ["bash", "-c", "echo hallo"],
        ["python", "-c", "print(1)"],
        ["python", "-m", "pytest", "../x"],
    ):
        with pytest.raises(SandboxCommandRejected):
            client.run("demo", befehl)

    assert not list((jobs / "inbox").glob("*.json"))


def _fake_runner(ausgabe: dict, jobs: Path, stop: threading.Event) -> None:
    while not stop.is_set():
        for datei in sorted((jobs / "inbox").glob("*.json")):
            daten = json.loads(datei.read_text(encoding="utf-8"))
            ergebnis = {"id": daten["id"], **ausgabe}
            (jobs / "outbox" / f"{daten['id']}.json").write_text(
                json.dumps(ergebnis), encoding="utf-8"
            )
            datei.unlink(missing_ok=True)
        time.sleep(0.01)


def test_manipuliertes_ergebnis_wird_abgelehnt(umgebung) -> None:
    jobs, _, _ = umgebung
    client = SandboxClient(jobs, timeout_s=5, pause=0.01)
    stop = threading.Event()
    thread = threading.Thread(
        target=_fake_runner,
        args=(
            {
                "returncode": 0,
                "stdout": 12345,
                "stderr": "",
                "timed_out": False,
                "dauer_s": 0.1,
            },
            jobs,
            stop,
        ),
        daemon=True,
    )
    thread.start()
    try:
        with pytest.raises(SandboxResultRejected):
            client.run("demo", ["python", "-m", "compileall", "."])
    finally:
        stop.set()
        thread.join(timeout=5)


def test_ausgabe_wird_redigiert_und_gekuerzt(umgebung) -> None:
    jobs, _, _ = umgebung
    client = SandboxClient(jobs, timeout_s=5, pause=0.01)
    stop = threading.Event()
    thread = threading.Thread(
        target=_fake_runner,
        args=(
            {
                "returncode": 0,
                "stdout": "api_key=sk-geheim123456 token=abc " + "x" * 12000,
                "stderr": "",
                "timed_out": False,
                "dauer_s": 0.1,
            },
            jobs,
            stop,
        ),
        daemon=True,
    )
    thread.start()
    try:
        ergebnis = client.run("demo", ["python", "-m", "compileall", "."])
    finally:
        stop.set()
        thread.join(timeout=5)

    assert "sk-geheim" not in ergebnis.stdout
    assert "[REDACTED]" in ergebnis.stdout
    assert len(ergebnis.stdout) <= 8000


@pytest.mark.parametrize(
    "aenderung",
    [
        {"id": "fremd"},
        {"returncode": True},
        {"stdout": None},
        {"stderr": 5},
        {"timed_out": "nein"},
        {"dauer_s": float("nan")},
        {"dauer_s": -1},
        {"stdout": "x" * 65_537},
        {"error": 5},
    ],
)
def test_ergebnisschema_ist_streng(aenderung: dict) -> None:
    gueltig = {
        "id": "a1b2c3d4",
        "returncode": 0,
        "stdout": "ok",
        "stderr": "",
        "timed_out": False,
        "dauer_s": 0.2,
    }
    with pytest.raises(SandboxResultRejected):
        validiere_ergebnis({**gueltig, **aenderung}, job_id="a1b2c3d4")


def test_zeitgrenze_ist_begrenzt(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        SandboxClient(tmp_path, timeout_s=500)
    with pytest.raises(ValueError):
        SandboxClient(tmp_path, timeout_s=0)


def test_aus_der_umgebung(tmp_path: Path) -> None:
    client = SandboxClient.aus_umgebung(
        {"AURORA_SANDBOX_JOBS": str(tmp_path), "AURORA_SANDBOX_TIMEOUT_S": "120"}
    )
    assert client.timeout_s == 120
    with pytest.raises(ValueError):
        SandboxClient.aus_umgebung({"AURORA_SANDBOX_TIMEOUT_S": "121"})
