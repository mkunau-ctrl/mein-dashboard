"""QA-Agent: prüft selbst, statt Behauptungen zu übernehmen (E7)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from agents.base import BaseAgent
from agents.qa.tools import FileReader, TestRunner, TestRunResult, read_text

MAX_DETAIL = 300


@dataclass(frozen=True, slots=True)
class QACheck:
    """Ein eigener Nachweis (Datei gelesen, Test ausgeführt)."""

    name: str
    passed: bool
    detail: str = ""


@dataclass(frozen=True, slots=True)
class QAVerdict:
    """Ergebnis einer QA-Prüfung."""

    passed: bool
    checks: tuple[QACheck, ...] = ()
    findings: tuple[str, ...] = ()
    disputed_claims: tuple[str, ...] = ()
    data: Mapping[str, object] = field(default_factory=dict)


class QAAgent(BaseAgent):
    """Liest Dateien und Testausgaben selbst; Behauptungen zählen nicht."""

    def __init__(
        self,
        *,
        project_root: Path | None = None,
        file_reader: FileReader | None = None,
        test_runner: TestRunner | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self._root = Path(project_root) if project_root is not None else Path.cwd()
        self._file_reader = file_reader or (lambda pfad: read_text(pfad, root=self._root))
        self._test_runner = test_runner

    def verify(
        self,
        task: object,
        *,
        claims: Mapping[str, object],
        expected_files: Sequence[str] = (),
        test_command: Sequence[str] | None = None,
    ) -> QAVerdict:
        """Prüft Dateien und Tests selbst und vergleicht sie mit Behauptungen."""
        checks: list[QACheck] = []
        findings: list[str] = []
        disputed: list[str] = []

        vorhandene: set[str] = set()
        for pfad in expected_files:
            try:
                inhalt = self._file_reader(pfad)
            except (OSError, ValueError) as fehler:
                checks.append(QACheck(f"datei:{pfad}", False, type(fehler).__name__))
                findings.append(f"Datei fehlt oder nicht lesbar: {pfad}")
            else:
                vorhandene.add(pfad)
                checks.append(QACheck(f"datei:{pfad}", True, f"{len(inhalt)} Zeichen"))

        tatsaechliche_tests: bool | None = None
        if test_command is not None:
            if self._test_runner is None:
                checks.append(QACheck("tests", False, "kein Testläufer"))
                findings.append("Testlauf nicht möglich: kein Testläufer")
            else:
                lauf: TestRunResult = self._test_runner(tuple(test_command))
                tatsaechliche_tests = lauf.passed
                checks.append(
                    QACheck(
                        "tests",
                        lauf.passed,
                        (lauf.output or "")[-MAX_DETAIL:],
                    )
                )
                if not lauf.passed:
                    findings.append(
                        f"Testlauf fehlgeschlagen (Rückgabewert {lauf.returncode})"
                    )

        behauptung = claims.get("tests_passed")
        if behauptung is not None:
            behauptet = behauptung is True
            if tatsaechliche_tests is None:
                disputed.append("tests_passed")
                findings.append("Behauptung zu Tests ohne eigenen Nachweis")
                checks.append(QACheck("behauptung:tests_passed", False, "ungeprüft"))
            else:
                stimmt = behauptet == tatsaechliche_tests
                checks.append(
                    QACheck(
                        "behauptung:tests_passed",
                        stimmt,
                        f"behauptet={behauptet} tatsächlich={tatsaechliche_tests}",
                    )
                )
                if not stimmt:
                    disputed.append("tests_passed")
                    findings.append(
                        "Developer-Behauptung zu Tests widerspricht dem Testlauf"
                    )

        behauptete_dateien = claims.get("files_created") or ()
        if isinstance(behauptete_dateien, (list, tuple, set, frozenset)):
            fehlend = sorted(set(map(str, behauptete_dateien)) - vorhandene)
            if fehlend:
                disputed.append("files_created")
                findings.append(f"Behauptete Dateien fehlen: {', '.join(fehlend)}")
                checks.append(QACheck("behauptung:files_created", False, ", ".join(fehlend)))
            else:
                checks.append(QACheck("behauptung:files_created", True, "alle vorhanden"))

        passed = all(check.passed for check in checks) and not disputed
        return QAVerdict(
            passed=passed,
            checks=tuple(checks),
            findings=tuple(findings),
            disputed_claims=tuple(disputed),
            data={"task_id": getattr(task, "id", None)},
        )
