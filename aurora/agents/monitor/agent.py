"""Monitor-Agent: deterministische Healthchecks, kein LLM-Aufruf (E8).

Der Agent besitzt bewusst **keinen** Router. Jede äußere Prüfung ist eine
injizierbare Schnittstelle; fehlt eine Quelle, lautet der Status
``unbekannt`` statt eines stillen Erfolgs.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from agents.base import AgentConfig, AgentResult, load_agent_config
from agents.monitor.tools import (
    PRUEFUNGEN,
    CheckResult,
    CheckStatus,
    HealthCheck,
    disk_check,
    nicht_konfiguriert,
    ram_cpu_check,
)
from core.permission_manager import PermissionManager
from core.repository import Task


def _jetzt() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class MonitorReport:
    """Gesammelter Statusbericht eines Monitorlaufs."""

    results: tuple[CheckResult, ...] = ()
    started_at: datetime = field(default_factory=_jetzt)

    @property
    def overall(self) -> str:
        staende = {eintrag.status for eintrag in self.results}
        if CheckStatus.FEHLER in staende:
            return "fehler"
        if staende & {CheckStatus.WARNUNG, CheckStatus.UNBEKANNT}:
            return "warnung"
        return "ok"

    @property
    def by_name(self) -> dict[str, CheckResult]:
        return {eintrag.name: eintrag for eintrag in self.results}

    def to_mapping(self) -> dict[str, object]:
        return {
            "overall": self.overall,
            "checks": {
                eintrag.name: {"status": eintrag.status.value, "detail": eintrag.detail}
                for eintrag in self.results
            },
        }


class MonitorAgent:
    """Führt Healthchecks aus; ein Modell wird nie aufgerufen."""

    def __init__(
        self,
        *,
        name: str,
        system_prompt: str,
        config: AgentConfig,
        permissions: PermissionManager | None = None,
        checks: Mapping[str, HealthCheck] | None = None,
        budget: object | None = None,
        project_root: Path | None = None,
        clock: object = _jetzt,
    ) -> None:
        if config.agent != name:
            raise ValueError(f"config.agent {config.agent!r} passt nicht zu {name!r}")
        self._name = name
        self._system_prompt = system_prompt.strip()
        self._config = config
        self._permissions = permissions
        self._checks = dict(checks or {})
        self._budget = budget
        self._root = Path(project_root) if project_root is not None else Path.cwd()
        self._clock = clock

    @property
    def name(self) -> str:
        return self._name

    @property
    def identity(self) -> str:
        return f"agent:{self._name}"

    @classmethod
    def from_directory(
        cls,
        verzeichnis: str | Path,
        *,
        permissions_base_dir: str | Path | None = None,
        **kwargs: object,
    ) -> MonitorAgent:
        basis = Path(verzeichnis)
        config = load_agent_config(basis / "config.yaml")
        prompt = (basis / "system_prompt.md").read_text(encoding="utf-8")
        permissions = None
        rechte_datei = basis / "permissions.yaml"
        if rechte_datei.is_file():
            wurzel = (
                Path(permissions_base_dir)
                if permissions_base_dir is not None
                else basis.resolve().parents[2]
            )
            permissions = PermissionManager.from_yaml(rechte_datei, base_dir=wurzel)
        return cls(
            name=config.agent,
            system_prompt=prompt,
            config=config,
            permissions=permissions,
            **kwargs,
        )

    def check_all(self, now: datetime | None = None) -> MonitorReport:
        zeit = now or self._clock()  # type: ignore[operator]
        ergebnisse: list[CheckResult] = []
        for name in PRUEFUNGEN:
            ergebnisse.append(self._fuehre_aus(name, zeit))
        return MonitorReport(results=tuple(ergebnisse), started_at=zeit)

    def execute(self, task: Task) -> AgentResult:
        bericht = self.check_all()
        return AgentResult(
            success=bericht.overall != "fehler",
            summary=f"Systemstatus: {bericht.overall}",
            data=bericht.to_mapping(),
            tokens=0,
            cost_eur=0.0,
        )

    def run(self, task: Task) -> object:
        return self.execute(task).to_outcome()

    def _fuehre_aus(self, name: str, zeit: datetime) -> CheckResult:
        pruefung = self._checks.get(name)
        try:
            if pruefung is not None:
                return pruefung()
            if name == "budget" and self._budget is not None:
                return self._budget_status()
            if name == "speicherplatz":
                return disk_check(self._root)
            if name == "ram_cpu":
                return ram_cpu_check()
        except Exception as fehler:  # noqa: BLE001 – ein Defekt stoppt die anderen nicht
            return CheckResult(name, CheckStatus.FEHLER, type(fehler).__name__)
        return nicht_konfiguriert(name)

    def _budget_status(self) -> CheckResult:
        status = self._budget.status()  # type: ignore[attr-defined]
        level = getattr(status.level, "name", str(status.level))
        zuordnung = {
            "OK": CheckStatus.OK,
            "WARNUNG": CheckStatus.WARNUNG,
            "DROSSELN": CheckStatus.WARNUNG,
            "GESPERRT": CheckStatus.FEHLER,
            "KILL_SWITCH": CheckStatus.FEHLER,
        }
        return CheckResult(
            "budget",
            zuordnung.get(level, CheckStatus.UNBEKANNT),
            f"{level}, verfügbar {status.available_cents} Cent",
            value=level,
        )
