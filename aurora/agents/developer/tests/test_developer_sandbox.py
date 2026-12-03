"""Developer schreibt im Workspace, committet und testet in der Sandbox (E15, T4)."""

from __future__ import annotations

import json
import subprocess
import threading
import time
from pathlib import Path

import pytest

import sandbox.runner as runner
from agents.developer.agent import DeveloperAgent
from agents.testing import FakeRouter, agent_verzeichnis, manager_und_repo
from core.sandbox_client import SandboxClient
from core.sandbox_client import SandboxResult as SandboxLauf


class _RunnerThread:
    def __init__(self, jobs: Path, workspace_root: Path) -> None:
        self.jobs = jobs
        self.stop = threading.Event()
        self.thread = threading.Thread(
            target=runner.serve,
            args=(jobs, workspace_root),
            kwargs={"stop": self.stop, "pause": 0.01},
            daemon=True,
        )

    def __enter__(self) -> _RunnerThread:
        self.thread.start()
        # Lebenszeichen abwarten: der Developer fragt es vor dem (bezahlten) Modellaufruf ab.
        for _ in range(200):
            if (self.jobs / "heartbeat").exists():
                break
            time.sleep(0.01)
        return self

    def __exit__(self, *args: object) -> None:
        self.stop.set()
        self.thread.join(timeout=5)


class _FakeSandbox:
    def __init__(self, returncode: int = 0, ausgabe: str = "1 passed") -> None:
        self.returncode = returncode
        self.ausgabe = ausgabe
        self.aufrufe: list[tuple[str, list[str]]] = []

    def laeuft(self, *, max_alter_s: float = 30.0) -> bool:
        return True

    def run(self, projekt: str, befehl, *, timeout_s: float | None = None) -> SandboxLauf:
        self.aufrufe.append((projekt, list(befehl)))
        return SandboxLauf(
            returncode=self.returncode,
            stdout=self.ausgabe,
            stderr="",
            timed_out=False,
            dauer_s=0.01,
        )


def _antwort(
    projekt: str = "demo",
    dateien: list[dict] | None = None,
    befehle: list[list[str]] | None = None,
) -> str:
    return json.dumps(
        {
            "projekt": projekt,
            "dateien": dateien
            if dateien is not None
            else [{"pfad": "app.py", "inhalt": "def add(a, b):\n    return a + b\n"}],
            "befehle": befehle
            if befehle is not None
            else [["python", "-m", "pytest", "-q"]],
        }
    )


def _agent(tmp_path: Path, router: FakeRouter, sandbox) -> DeveloperAgent:
    return DeveloperAgent.from_directory(
        agent_verzeichnis("developer"),
        router=router,
        workspace_root=tmp_path / "ws",
        sandbox=sandbox,
        permissions_base_dir=tmp_path,
    )


def test_ende_zu_ende_datei_commit_und_sandbox(tmp_path: Path) -> None:
    jobs = tmp_path / "jobs"
    (jobs / "inbox").mkdir(parents=True)
    (jobs / "outbox").mkdir(parents=True)
    router = FakeRouter(
        inhalt=_antwort(
            dateien=[
                {"pfad": "app.py", "inhalt": "def add(a, b):\n    return a + b\n"},
                {
                    "pfad": "test_app.py",
                    "inhalt": (
                        "from app import add\n\n"
                        "def test_add():\n    assert add(2, 3) == 5\n"
                    ),
                },
            ]
        )
    )
    agent = _agent(
        tmp_path, router, SandboxClient(jobs, timeout_s=30, pause=0.01)
    )
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(
        creator="user:test", input_text="projekt: demo\nBaue add"
    )

    with _RunnerThread(jobs, tmp_path / "ws"):
        ergebnis = agent.execute(aufgabe)

    assert ergebnis.success is True, ergebnis.error
    workspace = tmp_path / "ws" / "demo"
    assert (workspace / "app.py").is_file()
    assert (workspace / "test_app.py").is_file()
    assert ergebnis.data["projekt"] == "demo"
    assert str(ergebnis.data["branch"]).startswith("aurora/")
    assert len(str(ergebnis.data["commit"])) == 40
    assert ergebnis.data["befehle"][0]["returncode"] == 0
    assert "1 passed" in ergebnis.summary
    assert ergebnis.untrusted is True
    autor = subprocess.run(
        ["git", "log", "-1", "--format=%an|%ae"],
        cwd=workspace,
        capture_output=True,
        text=True,
        check=False,
    )
    assert autor.stdout.strip() == "AURORA|aurora@localhost"


@pytest.mark.parametrize(
    "antwort",
    [
        _antwort(dateien=[{"pfad": "../ausbruch.py", "inhalt": "x"}]),
        _antwort(dateien=[{"pfad": ".env", "inhalt": "GEHEIM=1"}]),
        _antwort(dateien=[{"pfad": "schluessel.pem", "inhalt": "x"}]),
        _antwort(befehle=[["curl", "http://example.invalid"]]),
        _antwort(befehle=[["python", "-c", "print(1)"]]),
        "Ich kann das leider nicht umsetzen.",
    ],
)
def test_negativfaelle_schreiben_nichts(tmp_path: Path, antwort: str) -> None:
    jobs = tmp_path / "jobs"
    jobs.mkdir()
    agent = _agent(tmp_path, FakeRouter(inhalt=antwort), SandboxClient(jobs))
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(creator="user:test", input_text="Baue etwas")

    ergebnis = agent.execute(aufgabe)

    assert ergebnis.success is False
    assert ergebnis.error
    assert not (tmp_path / "ws" / "demo").exists()
    assert not (tmp_path / "ausbruch.py").exists()


def test_geschuetzter_branch_verhindert_lauf_vor_dem_modell(tmp_path: Path) -> None:
    jobs = tmp_path / "jobs"
    jobs.mkdir()
    router = FakeRouter(inhalt=_antwort())
    agent = _agent(tmp_path, router, SandboxClient(jobs))
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(
        creator="user:test", input_text="branch: main\nprojekt: demo\nBaue etwas"
    )

    ergebnis = agent.execute(aufgabe)

    assert ergebnis.success is False
    assert ergebnis.error == "BranchNotAllowed"
    assert router.calls == []


def test_ohne_sandbox_startet_der_developer_nicht(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AURORA_SANDBOX_JOBS", str(tmp_path / "fehlt"))
    router = FakeRouter(inhalt=_antwort())
    agent = DeveloperAgent.from_directory(
        agent_verzeichnis("developer"),
        router=router,
        workspace_root=tmp_path / "ws",
        permissions_base_dir=tmp_path,
    )
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(creator="user:test", input_text="Baue etwas")

    ergebnis = agent.execute(aufgabe)

    assert ergebnis.success is False
    assert ergebnis.blocked is True  # kontrollierte Sperre, kein Fehlversuch und kein Retry
    assert ergebnis.error.startswith("SANDBOX_UNAVAILABLE")
    assert router.calls == []  # kein bezahlter Modellaufruf ohne Sandbox


def test_projekt_im_auftrag_muss_zur_antwort_passen(tmp_path: Path) -> None:
    jobs = tmp_path / "jobs"
    jobs.mkdir()
    agent = _agent(tmp_path, FakeRouter(inhalt=_antwort(projekt="anders")), SandboxClient(jobs))
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(
        creator="user:test", input_text="projekt: demo\nBaue etwas"
    )

    ergebnis = agent.execute(aufgabe)

    assert ergebnis.success is False
    assert not (tmp_path / "ws" / "demo").exists()


def test_fehlgeschlagene_tests_bleiben_ein_ergebnis(tmp_path: Path) -> None:
    jobs = tmp_path / "jobs"
    jobs.mkdir()
    sandbox = _FakeSandbox(returncode=1, ausgabe="1 failed")
    agent = _agent(tmp_path, FakeRouter(inhalt=_antwort(dateien=[])), sandbox)
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(creator="user:test", input_text="projekt: demo")

    ergebnis = agent.execute(aufgabe)

    assert ergebnis.success is True
    assert ergebnis.data["befehle"][0]["returncode"] == 1
    assert sandbox.aufrufe == [("demo", ["python", "-m", "pytest", "-q"])]


def test_runner_ohne_lebenszeichen_sperrt_vor_dem_modellaufruf(tmp_path: Path) -> None:
    """Echtlauf: Sandbox lief nicht, der Developer wiederholte die Aufgabe 3x und bezahlte 3 Modellaufrufe."""
    jobs = tmp_path / "jobs"
    (jobs / "inbox").mkdir(parents=True)
    (jobs / "outbox").mkdir(parents=True)
    router = FakeRouter(inhalt=_antwort())
    agent = _agent(tmp_path, router, SandboxClient(jobs, timeout_s=5, pause=0.01))
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(creator="user:test", input_text="projekt: demo\nBaue add")

    ergebnis = agent.execute(aufgabe)

    assert ergebnis.blocked is True
    assert router.calls == []
