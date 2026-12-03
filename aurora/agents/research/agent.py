"""Research-Agent: Fremdtexte bleiben Daten, keine Anweisungen (E7)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from agents.base import AgentResult, BaseAgent
from agents.research.tools import ExternalSource, wrap_source
from core.repository import Task


class ResearchAgent(BaseAgent):
    """Hüllt alle externen Quellen, bevor sie an das Modell gehen."""

    def __init__(
        self,
        *,
        sources: Sequence[ExternalSource] = (),
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self._sources = tuple(sources)

    def wrap_external(self, text: str, quelle: str) -> str:
        """Öffentlicher Einstieg: Fremdtext über ``wrap_untrusted`` hüllen."""
        return wrap_source(text, quelle)

    def _zusatz_nachrichten(self, task: Task) -> Sequence[Mapping[str, str]]:
        return tuple(
            {"role": "user", "content": quelle.wrapped()} for quelle in self._sources
        )

    def _ergebnis_anreichern(self, ergebnis: AgentResult, task: Task) -> AgentResult:
        if not ergebnis.success:
            return ergebnis
        gehüllt = tuple(quelle.wrapped() for quelle in self._sources)
        return replace(
            ergebnis,
            untrusted=bool(gehüllt),
            data={
                **ergebnis.data,
                "quellen": gehüllt,
                "muster": tuple(
                    muster for quelle in self._sources for muster in quelle.patterns()
                ),
            },
        )
