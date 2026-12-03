"""Prüfung der Docker-Dateien, ohne Docker auszuführen (Etappe E9, T2).

Die Dateien werden nur gelesen und als YAML/Text ausgewertet. Geprüft werden
feste Tags, Nicht-Root, Healthchecks, Restart-Policies, Ressourcenlimits für
6 GB WSL, Log-Rotation, ausschließlich Loopback-Portfreigabe und das Fehlen
eines Docker-Socket-Mounts.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

WURZEL = Path(__file__).resolve().parent.parent
COMPOSE = WURZEL / "infrastructure" / "docker" / "docker-compose.yml"
DOCKERFILE = WURZEL / "infrastructure" / "docker" / "Dockerfile"
DOCKERIGNORE = WURZEL / ".dockerignore"


@pytest.fixture(scope="module")
def compose() -> dict[str, Any]:
    assert COMPOSE.is_file(), "docker-compose.yml fehlt"
    daten = yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))
    assert isinstance(daten, dict)
    return daten


@pytest.fixture(scope="module")
def dockerfile() -> str:
    assert DOCKERFILE.is_file(), "Dockerfile fehlt"
    return DOCKERFILE.read_text(encoding="utf-8")


def _dienste(compose: dict[str, Any]) -> dict[str, Any]:
    dienste = compose.get("services")
    assert isinstance(dienste, dict)
    return dienste


def test_pflichtdienste_und_kein_redis(compose: dict[str, Any]) -> None:
    dienste = _dienste(compose)

    assert {"aurora-api", "aurora-worker", "postgres"} <= set(dienste)
    assert not any("redis" in name.lower() for name in dienste)


def test_feste_image_tags(compose: dict[str, Any], dockerfile: str) -> None:
    dienste = _dienste(compose)

    postgres = dienste["postgres"]["image"]
    assert postgres == "postgres:16.4"
    assert "latest" not in postgres

    # Anwendungsteile bauen aus dem Dockerfile und tragen einen festen Tag.
    for name in ("aurora-api", "aurora-worker"):
        assert "build" in dienste[name]
        assert dienste[name].get("image", "").startswith("aurora-app:")
        assert ":latest" not in dienste[name]["image"]

    basis = re.search(r"^FROM\s+(\S+)", dockerfile, flags=re.MULTILINE)
    assert basis is not None
    assert basis.group(1) == "python:3.12-slim"
    assert "@sha256" not in dockerfile
    assert "FROM python:3.12-slim\n" in dockerfile


def test_nicht_root_und_healthcheck_im_dockerfile(dockerfile: str) -> None:
    assert re.search(r"^USER\s+aurora\s*$", dockerfile, flags=re.MULTILINE)
    assert "HEALTHCHECK" in dockerfile
    assert "useradd" in dockerfile
    assert "sudo" not in dockerfile.lower()
    assert "/var/run/docker.sock" not in dockerfile


def test_alle_dienste_mit_healthcheck_und_restart(compose: dict[str, Any]) -> None:
    for name, dienst in _dienste(compose).items():
        assert dienst.get("restart") == "unless-stopped", name
        assert "healthcheck" in dienst, name
        health = dienst["healthcheck"]
        assert health.get("test"), name
        assert health.get("interval"), name
        assert health.get("timeout"), name
        assert health.get("retries"), name


def test_nur_loopback_portfreigabe(compose: dict[str, Any]) -> None:
    for name, dienst in _dienste(compose).items():
        for eintrag in dienst.get("ports", []):
            text = str(eintrag)
            assert text.startswith("127.0.0.1:"), f"{name}: {text}"
    # Postgres darf gar nicht nach außen veröffentlicht werden.
    assert not _dienste(compose)["postgres"].get("ports")


def test_kein_docker_socket_und_keine_privilegien(compose: dict[str, Any]) -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    assert "/var/run/docker.sock" not in text
    for name, dienst in _dienste(compose).items():
        assert dienst.get("privileged") is not True, name
        assert dienst.get("network_mode") != "host", name
        for volumen in dienst.get("volumes", []):
            assert "docker.sock" not in str(volumen), name


def _speicher_in_mb(wert: str | int) -> int:
    text = str(wert).lower().strip()
    if text.endswith("g"):
        return int(float(text[:-1]) * 1024)
    if text.endswith("m"):
        return int(float(text[:-1]))
    return int(text) // (1024 * 1024)


def test_ressourcenlimits_passen_zu_6_gb_wsl(compose: dict[str, Any]) -> None:
    gesamt_mb = 0
    gesamt_cpus = 0.0
    for name, dienst in _dienste(compose).items():
        assert "mem_limit" in dienst, name
        assert "cpus" in dienst, name
        gesamt_mb += _speicher_in_mb(dienst["mem_limit"])
        gesamt_cpus += float(dienst["cpus"])

    assert gesamt_mb <= 6 * 1024
    assert gesamt_cpus <= 6.0


def test_log_rotation_fuer_alle_dienste(compose: dict[str, Any]) -> None:
    for name, dienst in _dienste(compose).items():
        optionen = dienst.get("logging", {}).get("options", {})
        assert dienst.get("logging", {}).get("driver") == "json-file", name
        assert optionen.get("max-size"), name
        assert optionen.get("max-file"), name


def test_secrets_nur_ueber_env_datei(compose: dict[str, Any]) -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    # Keine Klartext-Geheimnisse und keine echten Muster im Compose.
    assert "sk-" not in text
    assert "$argon2" not in text
    assert "POSTGRES_PASSWORD" not in text or "${" in text
    for name in ("aurora-api", "aurora-worker"):
        dienst = _dienste(compose)[name]
        assert dienst.get("env_file"), name
    # Postgres bekommt nur sein Passwort per Interpolation, nie die ganze .env (API-Schlüssel).
    postgres = _dienste(compose)["postgres"]
    assert not postgres.get("env_file")
    assert str(postgres["environment"]["POSTGRES_PASSWORD"]).startswith("${POSTGRES_PASSWORD")


def test_persistente_volumes_fuer_postgres(compose: dict[str, Any]) -> None:
    postgres = _dienste(compose)["postgres"]
    volumes = [str(eintrag) for eintrag in postgres.get("volumes", [])]

    assert any("pgdata" in eintrag for eintrag in volumes)
    assert isinstance(compose.get("volumes"), dict)
    assert "pgdata" in compose["volumes"]


def test_dockerignore_schliesst_geheimnisse_und_venv_aus() -> None:
    assert DOCKERIGNORE.is_file()
    text = DOCKERIGNORE.read_text(encoding="utf-8")

    for muster in (".env", ".venv", ".git", "logs", "backups", "__pycache__"):
        assert muster in text


def test_alle_importierten_eigenen_pakete_werden_ins_app_image_kopiert() -> None:
    """Echtlauf: 'ModuleNotFoundError: sandbox' erst im Container, weil COPY fehlte."""
    import re

    wurzel = Path(__file__).resolve().parents[1]
    dockerfile = (wurzel / "infrastructure" / "docker" / "Dockerfile").read_text(encoding="utf-8")
    kopiert = set(re.findall(r"^COPY\s+(\S+)\s+\./", dockerfile, flags=re.MULTILINE))
    eigene = {
        p.name for p in wurzel.iterdir() if p.is_dir() and (p / "__init__.py").is_file()
    } | {"sandbox"}
    # Laufzeitcode des App-Images: was core/agents/gateway/dashboard/scripts importieren
    gebraucht: set[str] = set()
    for ordner in ("core", "agents", "gateway", "dashboard", "scripts"):
        for datei in (wurzel / ordner).rglob("*.py"):
            if "tests" in datei.parts or datei.name.startswith("test_") or datei.name == "conftest.py":
                continue
            text = datei.read_text(encoding="utf-8")
            for treffer in re.findall(r"^\s*(?:from|import)\s+([A-Za-z_][A-Za-z0-9_]*)", text, re.MULTILINE):
                if treffer in eigene:
                    gebraucht.add(treffer)
    fehlt = sorted(name for name in gebraucht if name not in kopiert)
    assert not fehlt, f"Im Dockerfile fehlt COPY für: {fehlt}"


def test_sandbox_workspace_nur_lesend_und_ohne_netz(compose: dict[str, Any]) -> None:
    """Sicherheits-Review: Sandbox darf Workspace (.git) nicht beschreiben; Testcode nicht als Worker-UID."""
    sandbox = _dienste(compose)["aurora-sandbox"]
    assert sandbox["network_mode"] == "none"
    volumes = [str(v) for v in sandbox["volumes"]]
    assert any(v.startswith("workspaces:/workspaces") and v.endswith(":ro") for v in volumes)
    assert not sandbox.get("env_file")
    assert sandbox["cap_drop"] == ["ALL"]
    assert set(sandbox["cap_add"]) == {"SETUID", "SETGID", "CHOWN", "KILL", "DAC_OVERRIDE"}
    assert sandbox["read_only"] is True
    assert "no-new-privileges:true" in sandbox["security_opt"]
    docker = (COMPOSE.parent / "Dockerfile.sandbox").read_text(encoding="utf-8")
    assert "--uid 10001" in docker
    assert "--uid 999" not in docker


def test_worker_bekommt_workspace_schreibend_aber_keine_docker_socket_mounts(compose: dict[str, Any]) -> None:
    worker = _dienste(compose)["aurora-worker"]
    volumes = [str(v) for v in worker["volumes"]]
    assert "workspaces:/workspaces" in volumes
    for name, dienst in _dienste(compose).items():
        assert not any("docker.sock" in str(v) for v in dienst.get("volumes", [])), name
