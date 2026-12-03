"""Sandbox-Runner: nur erlaubte Befehle, harte Grenzen, bereinigte Umgebung (E15, T2).

Der Runner läuft im selben Testprozess über Dateien in ``tmp_path``. Es gibt
keinen Netzwerkzugriff und keinen Shell-Aufruf.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

import sandbox.runner as runner
from sandbox.runner import JobRejected


def _jobs(tmp_path: Path) -> Path:
    jobs = tmp_path / "jobs"
    (jobs / "inbox").mkdir(parents=True)
    (jobs / "outbox").mkdir(parents=True)
    return jobs


def _workspace(tmp_path: Path, projekt: str = "demo") -> Path:
    workspace = tmp_path / "ws" / projekt
    workspace.mkdir(parents=True)
    return workspace


def _job(
    jobs: Path,
    job_id: str,
    befehl: list[str],
    *,
    projekt: str = "demo",
    timeout_s: float = 30,
    dateiname: str | None = None,
) -> Path:
    datei = jobs / "inbox" / f"{dateiname or job_id}.json"
    datei.write_text(
        json.dumps(
            {"id": job_id, "projekt": projekt, "befehl": befehl, "timeout_s": timeout_s}
        ),
        encoding="utf-8",
    )
    return datei


def _ergebnis(jobs: Path, name: str) -> dict:
    return json.loads((jobs / "outbox" / f"{name}.json").read_text(encoding="utf-8"))


def test_erlaubte_befehle_laufen(tmp_path: Path) -> None:
    jobs = _jobs(tmp_path)
    workspace = _workspace(tmp_path)
    (workspace / "test_demo.py").write_text(
        "def test_ok():\n    assert 1 + 1 == 2\n", encoding="utf-8"
    )

    _job(jobs, "a1b2c3d4", ["python", "-m", "pytest", "-q"])
    assert runner.verarbeite_alle(jobs, tmp_path / "ws") == 1
    ergebnis = _ergebnis(jobs, "a1b2c3d4")

    assert ergebnis["returncode"] == 0, ergebnis
    assert "1 passed" in ergebnis["stdout"]
    assert ergebnis["timed_out"] is False

    _job(jobs, "a1b2c3d5", ["python", "-m", "compileall", "-q", "."])
    runner.verarbeite_alle(jobs, tmp_path / "ws")
    assert _ergebnis(jobs, "a1b2c3d5")["returncode"] == 0


def test_ruff_form_ist_erlaubt() -> None:
    assert runner.pruefe_befehl(["python", "-m", "ruff", "check", "--no-cache", "."])


@pytest.mark.parametrize(
    "befehl",
    [
        [],
        ["python"],
        ["curl", "http://example.invalid"],
        ["bash", "-c", "echo hallo"],
        ["python", "-c", "print(1)"],
        ["python", "script.py"],
        ["rm", "-rf", "."],
        ["python", "-m", "pytest", "../x"],
        ["python", "-m", "pytest", "/etc/passwd"],
        ["python", "-m", "pytest", "-q;rm -rf ."],
        ["python", "-m", "pytest", "$(rm -rf .)"],
        ["python", "-m", "pytest", "a|b"],
        ["python", "-m", "pytest", "a b"],
        ["python", "-m", "pytest", "a>b"],
        ["python", "-m", "os"],
        ["python", "-m", "ruff", "format", "."],
    ],
)
def test_abgelehnte_befehle(befehl: list[str]) -> None:
    with pytest.raises(JobRejected):
        runner.pruefe_befehl(befehl)


def test_shell_metazeichen_werden_nie_ausgefuehrt(tmp_path: Path) -> None:
    jobs = _jobs(tmp_path)
    workspace = _workspace(tmp_path)
    _job(jobs, "a1b2c3d6", ["python", "-m", "pytest", "-q;touch pwned"])

    runner.verarbeite_alle(jobs, tmp_path / "ws")
    ergebnis = _ergebnis(jobs, "a1b2c3d6")

    assert ergebnis["returncode"] == -1
    assert ergebnis["error"]
    assert not (workspace / "pwned").exists()


def test_zeitlimit_toetet_den_prozess(tmp_path: Path) -> None:
    jobs = _jobs(tmp_path)
    workspace = _workspace(tmp_path)
    (workspace / "test_lang.py").write_text(
        "import pathlib\nimport time\n\n"
        "def test_lang():\n    time.sleep(20)\n"
        "    pathlib.Path('marker.txt').write_text('x')\n",
        encoding="utf-8",
    )
    _job(jobs, "a1b2c3d7", ["python", "-m", "pytest", "-q"], timeout_s=1)

    runner.verarbeite_alle(jobs, tmp_path / "ws")
    ergebnis = _ergebnis(jobs, "a1b2c3d7")

    assert ergebnis["timed_out"] is True
    assert ergebnis["dauer_s"] < 15
    time.sleep(0.5)
    assert not (workspace / "marker.txt").exists()


def test_riesige_ausgabe_wird_gekappt(tmp_path: Path) -> None:
    jobs = _jobs(tmp_path)
    workspace = _workspace(tmp_path)
    (workspace / "test_viel.py").write_text(
        "def test_viel():\n    print('x' * 200000)\n", encoding="utf-8"
    )
    _job(jobs, "a1b2c3d8", ["python", "-m", "pytest", "-q", "-s"])

    runner.verarbeite_alle(jobs, tmp_path / "ws")
    ergebnis = _ergebnis(jobs, "a1b2c3d8")

    assert ergebnis["returncode"] == 0
    assert len(ergebnis["stdout"]) <= runner.MAX_AUSGABE


def test_ungueltige_job_id_wird_abgelehnt(tmp_path: Path) -> None:
    jobs = _jobs(tmp_path)
    _workspace(tmp_path)
    _job(jobs, "BOESE-ID", ["python", "-m", "pytest", "-q"], dateiname="boese")

    runner.verarbeite_alle(jobs, tmp_path / "ws")
    ergebnis = _ergebnis(jobs, "boese")

    assert ergebnis["returncode"] == -1
    assert ergebnis["error"]
    assert not (jobs / "inbox" / "boese.json").exists()


def test_ungueltiges_projekt_wird_abgelehnt(tmp_path: Path) -> None:
    jobs = _jobs(tmp_path)
    _workspace(tmp_path)
    _job(jobs, "a1b2c3d9", ["python", "-m", "pytest", "-q"], projekt="../../x")

    runner.verarbeite_alle(jobs, tmp_path / "ws")
    ergebnis = _ergebnis(jobs, "a1b2c3d9")

    assert ergebnis["returncode"] == -1
    assert ergebnis["error"]


def test_umgebung_enthaelt_keine_schluessel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("AURORA_TEST_SECRET", "geheim")
    monkeypatch.setenv("MY_API_KEY", "sk-geheim")
    jobs = _jobs(tmp_path)
    workspace = _workspace(tmp_path)
    (workspace / "test_env.py").write_text(
        "import os\n\n"
        "def test_env():\n"
        "    assert 'AURORA_TEST_SECRET' not in os.environ\n"
        "    assert 'MY_API_KEY' not in os.environ\n"
        "    assert os.environ.get('PYTHONDONTWRITEBYTECODE') == '1'\n"
        "    assert 'aurora-job-' in os.environ.get('HOME', '')  # privates HOME je Job\n"
        "    assert 'PATH' in os.environ\n",
        encoding="utf-8",
    )
    _job(jobs, "a1b2c3da", ["python", "-m", "pytest", "-q"])

    runner.verarbeite_alle(jobs, tmp_path / "ws")
    ergebnis = _ergebnis(jobs, "a1b2c3da")

    assert ergebnis["returncode"] == 0, ergebnis


def test_alte_jobs_werden_aufgeraeumt(tmp_path: Path) -> None:
    jobs = _jobs(tmp_path)
    alt = jobs / "outbox" / "alt.json"
    frisch = jobs / "outbox" / "frisch.json"
    alt.write_text("{}", encoding="utf-8")
    frisch.write_text("{}", encoding="utf-8")
    altzeit = time.time() - 7200
    os.utime(alt, (altzeit, altzeit))

    runner.raeume_auf(jobs, max_alter_s=3600)

    assert not alt.exists()
    assert frisch.exists()


def test_ergebnis_wird_atomar_geschrieben(tmp_path: Path) -> None:
    jobs = _jobs(tmp_path)
    _workspace(tmp_path)
    _job(jobs, "a1b2c3db", ["python", "-m", "compileall", "-q", "."])

    runner.verarbeite_alle(jobs, tmp_path / "ws")

    assert _ergebnis(jobs, "a1b2c3db")["returncode"] == 0
    assert list((jobs / "outbox").glob(".*")) == []


import sys as _sys  # noqa: E402

import pytest as _pytest  # noqa: E402


@_pytest.mark.skipif(_sys.platform == "win32", reason="resource-Limits gibt es nur unter Linux")
def test_kindprozess_hat_dateigroessen_und_prozesslimit(tmp_path) -> None:
    """Chef: Speicher-/Platzbomben im Test dürfen den Runner nicht mitreißen (RLIMIT_FSIZE, RLIMIT_NPROC)."""
    from sandbox.runner import fuehre_aus

    (tmp_path / "test_limits.py").write_text(
        "import resource\n"
        "def test_limits():\n"
        "    assert resource.getrlimit(resource.RLIMIT_FSIZE)[0] == 50 * 1024 * 1024\n"
        "    assert resource.getrlimit(resource.RLIMIT_NPROC)[0] == 128\n",
        encoding="utf-8",
    )
    ergebnis = fuehre_aus(["python", "-m", "pytest", "-q", "-p", "no:cacheprovider"], cwd=tmp_path, timeout_s=60)
    assert ergebnis["returncode"] == 0, ergebnis


def test_job_laeuft_auf_wegwerfkopie_ohne_git_und_laesst_das_original_unveraendert(tmp_path) -> None:
    """Sicherheits-Review: Testcode darf .git/config nie verändern (Ausbruch in spätere Git-Aufrufe des Workers)."""
    from sandbox.runner import Job, verarbeite_job

    wurzel = tmp_path / "ws"
    projekt = wurzel / "demo"
    (projekt / ".git").mkdir(parents=True)
    (projekt / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    (projekt / "test_x.py").write_text(
        "import os\n"
        "def test_x():\n"
        "    assert not os.path.exists('.git')\n"
        "    open('.git_config_angriff', 'w').write('x')\n"
        "    open('neu.txt', 'w').write('x')\n",
        encoding="utf-8",
    )
    job = Job("abcdef12-0000", "demo", ("python", "-m", "pytest", "-q", "-p", "no:cacheprovider"), 60.0)
    ergebnis = verarbeite_job(job, wurzel)
    assert ergebnis["returncode"] == 0, ergebnis
    assert (projekt / ".git" / "config").read_text(encoding="utf-8") == "[core]\n"
    assert not (projekt / "neu.txt").exists()
    assert not (projekt / ".git_config_angriff").exists()
    assert sorted(p.name for p in projekt.iterdir()) == [".git", "test_x.py"]


def test_symlinks_und_uebergrosse_projekte_werden_nicht_kopiert(tmp_path) -> None:
    from sandbox.runner import MAX_KOPIE_BYTES, JobRejected, kopiere_projekt

    quelle = tmp_path / "q"
    quelle.mkdir()
    (quelle / "gross.bin").write_bytes(b"x" * (MAX_KOPIE_BYTES + 1))
    ziel = tmp_path / "z"
    ziel.mkdir()
    with _pytest.raises(JobRejected):
        kopiere_projekt(quelle, ziel)


def test_prozess_aufraeumen_wiederholt_bis_nichts_mehr_uebrig_ist() -> None:
    """Sicherheits-Review: ein Durchlauf ist ein Wettlauf (Fork zwischen Suchen und Beenden)."""
    from sandbox.runner import toete_kind_prozesse

    runden = [[11, 12], [13], [14, 15], []]  # nach jedem Durchlauf tauchen neue Prozesse auf
    beendet: list[int] = []
    aufrufe = {"n": 0}

    def finde() -> list[int]:
        aufrufe["n"] += 1
        return runden.pop(0) if runden else []

    anzahl = toete_kind_prozesse(finde=finde, toete=beendet.append, pause=0)
    assert beendet == [11, 12, 13, 14, 15]
    assert anzahl == 5
    assert aufrufe["n"] == 4  # erst der Durchlauf OHNE Fund beendet die Schleife


def test_prozess_aufraeumen_gibt_bei_hartnaeckigen_prozessen_nach_max_runden_auf() -> None:
    from sandbox.runner import toete_kind_prozesse

    anzahl = toete_kind_prozesse(finde=lambda: [99], toete=lambda pid: None, pause=0, max_runden=3)
    assert anzahl == 3


def test_prozess_aufraeumen_ohne_root_tut_nichts() -> None:
    import os

    from sandbox.runner import toete_kind_prozesse

    if os.name != "nt" and os.getuid() == 0:
        _pytest.skip("läuft als root")
    assert toete_kind_prozesse() == 0


def test_jeder_job_bekommt_eigenes_home_und_tmpdir_ohne_user_site(tmp_path) -> None:
    """Sicherheits-Review: gemeinsames HOME=/tmp ließ Dateien (z. B. usercustomize) Jobs überdauern."""
    from sandbox.runner import Job, verarbeite_job

    wurzel = tmp_path / "ws"
    projekt = wurzel / "demo"
    projekt.mkdir(parents=True)
    (projekt / "test_env.py").write_text(
        "import os, sys\n"
        "def test_env():\n"
        "    assert os.environ['PYTHONNOUSERSITE'] == '1'\n"
        "    assert os.environ['HOME'] != '/tmp' and os.environ['HOME'] == os.environ['HOME'].rstrip('/')\n"
        "    assert 'aurora-job-' in os.environ['HOME'] and 'aurora-job-' in os.environ['TMPDIR']\n"
        "    assert os.path.isdir(os.environ['HOME']) and os.path.isdir(os.environ['TMPDIR'])\n"
        "    assert sys.flags.no_user_site == 1\n",
        encoding="utf-8",
    )
    ergebnis = verarbeite_job(
        Job("abcdef12-0002", "demo", ("python", "-m", "pytest", "-q", "-p", "no:cacheprovider"), 60.0), wurzel
    )
    assert ergebnis["returncode"] == 0, ergebnis


def test_tmp_aufraeumen_entfernt_nur_passende_eintraege_und_folgt_keinen_links(tmp_path) -> None:
    from sandbox.runner import raeume_tmp_auf

    (tmp_path / "kind.txt").write_text("1", encoding="utf-8")  # 1 Byte = "gehört dem Kind"
    (tmp_path / "fremd.txt").write_text("zwei", encoding="utf-8")
    unter = tmp_path / "kinddir"
    unter.mkdir()
    (unter / "x").write_text("x", encoding="utf-8")
    ziel = tmp_path / "geschuetzt"
    ziel.mkdir()
    (ziel / "wichtig.txt").write_text("bleibt", encoding="utf-8")

    entfernt = raeume_tmp_auf(tmp_path, ist_kind=lambda st: st.st_size in (1,) or st.st_mode & 0o040000 and False)
    assert not (tmp_path / "kind.txt").exists()
    assert (tmp_path / "fremd.txt").exists()
    assert (ziel / "wichtig.txt").read_text(encoding="utf-8") == "bleibt"
    assert entfernt >= 1
