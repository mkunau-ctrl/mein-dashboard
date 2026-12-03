"""Struktur-Tests für das Grundgerüst (Etappe E1, T1)."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ORDNER = [
    "agents/ceo",
    "agents/orchestrator",
    "agents/research",
    "agents/developer",
    "agents/qa",
    "agents/visual",
    "agents/memory",
    "agents/monitor",
    "agents/security",
    "core",
    "gateway",
    "infrastructure/docker",
    "infrastructure/database",
    "infrastructure/redis",
    "infrastructure/monitoring",
    "openhands/config",
    "openhands/workspaces",
    "openhands/sessions",
    "projects/active",
    "projects/completed",
    "projects/archived",
    "knowledge/global",
    "knowledge/projects",
    "knowledge/decisions",
    "knowledge/research",
    "knowledge/procedures",
    "dashboard/backend",
    "dashboard/frontend",
    "scripts",
    "tests",
    "docs",
]

ENV_NAMEN = [
    "DATABASE_URL",
    "OPENROUTER_API_KEY",
    "DEEPSEEK_API_KEY",
    "AURORA_API_TOKEN",
    "AURORA_BUDGET_EUR=25",
]


def test_ordnerstruktur_vorhanden() -> None:
    fehlend = [pfad for pfad in ORDNER if not (ROOT / pfad).is_dir()]
    assert fehlend == []


def test_konfigurationsdateien_vorhanden() -> None:
    for name in ("pyproject.toml", ".gitignore", "README.md"):
        assert (ROOT / name).is_file(), f"{name} fehlt"


def test_env_example_enthaelt_nur_variablennamen() -> None:
    text = (ROOT / ".env.example").read_text(encoding="utf-8")
    zeilen = {zeile.strip() for zeile in text.splitlines()}
    for name in ENV_NAMEN:
        erwartet = name if "=" in name else name + "="
        assert erwartet in zeilen, f"{erwartet} fehlt in .env.example"
    # Keine echten Werte außer dem Budget-Vorgabewert.
    for zeile in zeilen:
        if not zeile or zeile.startswith("#"):
            continue
        name, _, wert = zeile.partition("=")
        if name != "AURORA_BUDGET_EUR":
            assert wert == "", f"{name} darf keinen Wert enthalten"


def test_gitignore_schuetzt_geheimnisse_und_laufzeitdaten() -> None:
    text = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for eintrag in (".env", ".venv", "__pycache__", "logs/", "backups/"):
        assert eintrag in text, f"{eintrag} fehlt in .gitignore"
