"""Visual-QA-Agent: nur verifizierte Bildmodelle, sonst manuelle Prüfung (E8)."""

from __future__ import annotations

from collections.abc import Callable

from agents.base import AgentResult, BaseAgent
from agents.visual.tools import (
    MANUELL_ZU_PRUEFEN,
    manuell_zu_pruefen,
    vision_kandidaten,
)
from core.repository import Task
from gateway.model_catalog import ModelConfig


class VisualQAAgent(BaseAgent):
    """Prüft Bilder nur mit einem Modell, dessen Bildinput belegt ist.

    Fehlt ein solches Modell, wird **kein** Routeraufruf gemacht; die
    Aufgabe wird als ``manuell zu prüfen`` markiert.
    """

    def __init__(
        self,
        *,
        catalog: ModelConfig | None = None,
        catalog_loader: Callable[[], ModelConfig] | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self._catalog = catalog
        self._catalog_loader = catalog_loader

    def _katalog(self) -> ModelConfig:
        if self._catalog is None:
            if self._catalog_loader is None:
                from gateway.model_catalog import load_model_config

                self._catalog = load_model_config()
            else:
                self._catalog = self._catalog_loader()
        return self._catalog

    def _profil(self) -> str:
        """Profil der Aufgabenklasse (Übergang: altes ``model_profile``)."""
        if self.config.task_class is not None:
            return self._katalog().aufgabenklasse(self.config.task_class).erste_wahl
        assert self.config.model_profile is not None
        return self.config.model_profile

    def _vision_modelle(self) -> list[object]:
        return list(vision_kandidaten(self._katalog(), self._profil()))

    def execute(self, task: Task, **kwargs: object) -> AgentResult:
        """Ohne verifiziertes Bildmodell wird die Aufgabe manuell markiert."""
        if not self._vision_modelle():
            ergebnis = AgentResult(
                success=False,
                summary="manuell zu prüfen",
                error="ManuellZuPruefen",
                data=manuell_zu_pruefen(self._profil()),
            )
            self._melde(task, ergebnis)
            self._audit_eintrag(task, ergebnis)
            return ergebnis
        return super().execute(task, **kwargs)  # type: ignore[arg-type]

    @property
    def status(self) -> str:
        """Aktueller Modus, ohne einen Aufruf auszulösen."""
        return "vision" if self._vision_modelle() else MANUELL_ZU_PRUEFEN
