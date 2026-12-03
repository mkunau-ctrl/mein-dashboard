"""Workspace- und Git-Regeln des Developers (Etappe E15, T1).

Alles wird gegen echte Verzeichnisse und ein echtes Git-Repository in
``tmp_path`` geprüft. Es gibt keinen Netzwerkzugriff und keinen Push.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from agents.developer.tools import BranchNotAllowed
from core.workspace import (
    DateiAuftrag,
    GitError,
    WorkspaceViolation,
    git_ausfuehren,
    git_committen,
    projekt_verzeichnis,
    pruefe_datei,
    pruefe_projekt,
    schreibe_dateien,
    workspace_wurzel,
)


def _git(cwd, *args: str) -> str:
    ergebnis = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, text=True, check=False
    )
    assert ergebnis.returncode == 0, ergebnis.stderr
    return ergebnis.stdout


def _workspace(tmp_path: Path) -> Path:
    return projekt_verzeichnis(tmp_path, "demo")


@pytest.mark.parametrize(
    "pfad",
    [
        "../ausbruch.py",
        "a/../../ausbruch.py",
        "/etc/passwd",
        "C:/Windows/x.py",
        "a\\b.py",
        ".git/config",
        "unter/.git/config",
        ".env",
        ".env.local",
        "a/.env.produktion",
        "a/id_rsa",
        "a/id_rsa.pub",
        "a/schluessel.pem",
        "a/schluessel.key",
        "a/programm.exe",
        "ohne_endung",
        "a/",
        "",
        "mit leerzeichen.py",
        "mit;semikolon.py",
        "a/b.py\x00",
    ],
)
def test_verbotene_pfade_werden_abgelehnt(pfad: str) -> None:
    with pytest.raises(WorkspaceViolation):
        pruefe_datei(pfad, "x")


@pytest.mark.parametrize(
    "pfad",
    ["app.py", "src/modul.py", "docs/README.md", "Makefile", "Dockerfile", "LICENSE", "README"],
)
def test_erlaubte_pfade_werden_normalisiert(pfad: str) -> None:
    assert pruefe_datei(pfad, "x") == pfad


def test_normalisierung_entfernt_punkt_segmente() -> None:
    assert pruefe_datei("./src//modul.py", "x") == "src/modul.py"


def test_zu_grosse_datei_und_zu_viele_dateien(tmp_path) -> None:
    with pytest.raises(WorkspaceViolation):
        pruefe_datei("gross.py", "x" * 100_001)
    assert pruefe_datei("ok.py", "x" * 100_000) == "ok.py"
    workspace = _workspace(tmp_path)
    with pytest.raises(WorkspaceViolation):
        schreibe_dateien(
            workspace,
            [DateiAuftrag(f"d{i}.py", "x") for i in range(11)],
        )
    assert not any(workspace.iterdir())


def test_projektnamen_sind_streng() -> None:
    for name in ("demo", "projekt-1", "a", "x" * 40, "9demo"):
        assert pruefe_projekt(name) == name
    for name in ("", "Demo", "mit leer", "../x", "a/b", "x" * 41, "-demo", "demo."):
        with pytest.raises(WorkspaceViolation):
            pruefe_projekt(name)


def test_alles_oder_nichts(tmp_path) -> None:
    workspace = _workspace(tmp_path)

    with pytest.raises(WorkspaceViolation):
        schreibe_dateien(
            workspace,
            [
                DateiAuftrag("gut.py", "print('ok')\n"),
                DateiAuftrag("../boese.py", "print('nein')\n"),
            ],
        )

    assert not (workspace / "gut.py").exists()
    assert not (tmp_path / "boese.py").exists()


def test_dateien_werden_geschrieben(tmp_path) -> None:
    workspace = _workspace(tmp_path)

    ziele = schreibe_dateien(
        workspace,
        [DateiAuftrag("src/modul.py", "print('hallo')\n"), DateiAuftrag("README.md", "# Demo\n")],
    )

    assert [ziel.relative_to(workspace).as_posix() for ziel in ziele] == [
        "src/modul.py",
        "README.md",
    ]
    assert (workspace / "src/modul.py").read_text(encoding="utf-8") == "print('hallo')\n"


def test_symlink_ziel_wird_abgelehnt(tmp_path) -> None:
    workspace = _workspace(tmp_path)
    aussen = tmp_path / "aussen.py"
    aussen.write_text("geheim", encoding="utf-8")
    try:
        (workspace / "link.py").symlink_to(aussen)
    except (OSError, NotImplementedError) as fehler:
        pytest.skip(f"Symlinks nicht erlaubt: {fehler}")

    with pytest.raises(WorkspaceViolation):
        schreibe_dateien(workspace, [DateiAuftrag("link.py", "x")])
    assert aussen.read_text(encoding="utf-8") == "geheim"


def test_symlink_elternordner_wird_abgelehnt(tmp_path) -> None:
    workspace = _workspace(tmp_path)
    aussen = tmp_path / "aussen"
    aussen.mkdir()
    try:
        (workspace / "unter").symlink_to(aussen, target_is_directory=True)
    except (OSError, NotImplementedError) as fehler:
        pytest.skip(f"Symlinks nicht erlaubt: {fehler}")

    with pytest.raises(WorkspaceViolation):
        schreibe_dateien(workspace, [DateiAuftrag("unter/x.py", "x")])
    assert not (aussen / "x.py").exists()


def test_workspace_wurzel_aus_umgebung() -> None:
    assert workspace_wurzel({"AURORA_WORKSPACE_ROOT": "/tmp/ws"}) == Path("/tmp/ws")
    assert str(workspace_wurzel({})).startswith(os.sep)


def test_git_committet_auf_eigenem_branch(tmp_path) -> None:
    workspace = _workspace(tmp_path)
    schreibe_dateien(workspace, [DateiAuftrag("app.py", "print('a')\n")])

    commit = git_committen(
        workspace, ["app.py"], branch="aurora/abc12345", task_id="abc12345"
    )

    assert len(commit) == 40
    assert _git(workspace, "rev-parse", "--abbrev-ref", "HEAD").strip() == "aurora/abc12345"
    autor = _git(workspace, "log", "-1", "--format=%an|%ae").strip()
    assert autor == "AURORA|aurora@localhost"
    dateien = _git(workspace, "show", "--name-only", "--format=", "HEAD").split()
    assert dateien == ["app.py"]


def test_git_wechselt_und_committet_erneut(tmp_path) -> None:
    workspace = _workspace(tmp_path)
    schreibe_dateien(workspace, [DateiAuftrag("app.py", "print('a')\n")])
    erster = git_committen(workspace, ["app.py"], branch="aurora/abc12345", task_id="abc12345")

    schreibe_dateien(workspace, [DateiAuftrag("app.py", "print('b')\n")])
    zweiter = git_committen(workspace, ["app.py"], branch="aurora/abc12345", task_id="abc12345")

    assert zweiter != erster
    assert _git(workspace, "log", "-1", "--format=%s").strip()


def test_git_verbietet_geschuetzten_branch(tmp_path) -> None:
    workspace = _workspace(tmp_path)
    schreibe_dateien(workspace, [DateiAuftrag("app.py", "x")])

    with pytest.raises(BranchNotAllowed):
        git_committen(workspace, ["app.py"], branch="main", task_id="abc12345")


@pytest.mark.parametrize(
    "args",
    [
        ["push"],
        ["remote", "-v"],
        ["config", "user.name", "boese"],
        ["reset", "--hard"],
        ["clean", "-fd"],
        ["-c", "user.name=boese", "commit"],
    ],
)
def test_git_verbotene_befehle(tmp_path, args: list[str]) -> None:
    workspace = _workspace(tmp_path)

    with pytest.raises(GitError):
        git_ausfuehren(workspace, args)
    assert not (workspace / ".git").exists()


def test_git_ohne_neue_aenderung_bleibt_bei_alten_commit(tmp_path) -> None:
    workspace = _workspace(tmp_path)
    datei = DateiAuftrag("app.py", "print('a')\n")
    schreibe_dateien(workspace, [datei])
    erster = git_committen(workspace, ["app.py"], branch="aurora/abc12345", task_id="abc12345")

    zweiter = git_committen(workspace, ["app.py"], branch="aurora/abc12345", task_id="abc12345")

    assert zweiter == erster
