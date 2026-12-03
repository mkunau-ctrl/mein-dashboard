"""Berechtigungswerk je Agent (Etappe E4, T1).

Regeln stehen in ``config/permissions.yaml``. Sicherheitsentscheidungen
werden **hier im Core** getroffen, nicht im Prompt eines Agenten:

* Werkzeuge und Aktionsklassen sind eine Allowlist.
* Pfade werden normalisiert (``..``, Symlinks, absolute Pfade,
  Windows-Laufwerke, Backslashes, UNC) und gegen erlaubte Wurzeln geprüft.
* ``external`` und ``irreversible`` verlangen zusätzlich eine genehmigte,
  nicht abgelaufene Freigabe.
* Rechte und Budgetgrenzen darf nur eine ``user:``-Identität ändern.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Any

import yaml

from core.approvals import Approval, ApprovalStatus
from core.identity import is_user
from core.permission_repository import PermissionRepository


def _utc_now() -> datetime:
    return datetime.now(UTC)


class ActionClass(StrEnum):
    READ = "read"
    WRITE_WORKSPACE = "write_workspace"
    EXTERNAL = "external"
    IRREVERSIBLE = "irreversible"
    SPEND = "spend"


# Diese Klassen sind ohne genehmigte Freigabe nie erlaubt.
APPROVAL_PFLICHTIG = frozenset({ActionClass.EXTERNAL, ActionClass.IRREVERSIBLE})

_ERLAUBTE_AENDERUNGEN = frozenset({"permissions", "budget"})
_LAUFWERK = re.compile(r"^[A-Za-z]:")


class PermissionDenied(Exception):
    """Die Aktion ist für diesen Agenten nicht erlaubt."""


class PathNotAllowed(PermissionDenied):
    """Der Pfad liegt außerhalb der Allowlist oder ist ein Ausbruchsversuch."""


class ApprovalRequired(PermissionDenied):
    """Die Aktion braucht eine gültige, genehmigte Freigabe."""


@dataclass(frozen=True, slots=True)
class AgentPermissions:
    agent: str
    tools: frozenset[str]
    path_roots: tuple[Path, ...]
    actions: frozenset[ActionClass]

    def __post_init__(self) -> None:
        if not self.agent:
            raise ValueError("agent darf nicht leer sein")


@dataclass(frozen=True, slots=True)
class PermissionRules:
    base_dir: Path
    agents: Mapping[str, AgentPermissions]


def _normalize_relative(raw: str) -> PurePosixPath:
    """Prüft einen vom Agenten gelieferten Pfad und liefert ihn relativ.

    Lehnt ab: leere Pfade, Nullbytes, absolute Pfade (POSIX wie Windows),
    Laufwerksbuchstaben, UNC-Pfade, ``..`` und Doppelpunkte (Windows-ADS).
    """
    if not isinstance(raw, str):
        raise PathNotAllowed("Pfad muss Text sein")
    text = raw.strip()
    if not text or "\x00" in text:
        raise PathNotAllowed("Leerer Pfad oder Nullbyte")
    # Backslashes gelten auf beiden Plattformen als Trenner.
    text = text.replace("\\", "/")
    if _LAUFWERK.match(text) or text.startswith("//") or text.startswith("/"):
        raise PathNotAllowed(f"Absolute Pfade sind nicht erlaubt: {raw!r}")
    if ":" in text:
        raise PathNotAllowed(f"Doppelpunkt im Pfad ist nicht erlaubt: {raw!r}")
    pfad = PurePosixPath(text)
    if pfad.is_absolute() or any(teil == ".." for teil in pfad.parts):
        raise PathNotAllowed(f"Pfadausbruch erkannt: {raw!r}")
    return pfad


def _resolve_root(base: Path, raw: str) -> Path:
    rela = _normalize_relative(raw)
    wurzel = (base / Path(*rela.parts)).resolve(strict=False)
    if wurzel != base and not wurzel.is_relative_to(base):
        raise PathNotAllowed(f"Wurzel liegt außerhalb der Basis: {raw!r}")
    return wurzel


def load_permissions(path: str | Path, *, base_dir: str | Path | None = None) -> PermissionRules:
    """Lädt und validiert ``permissions.yaml``.

    Ohne ``base_dir`` gilt der Elternordner des ``config/``-Ordners als Basis
    (also das Projektverzeichnis).
    """
    datei = Path(path)
    with datei.open(encoding="utf-8") as handle:
        daten: Any = yaml.safe_load(handle)
    if not isinstance(daten, dict):
        raise ValueError("permissions.yaml muss ein Objekt enthalten")

    basis = Path(base_dir) if base_dir is not None else datei.resolve().parents[1]
    basis = basis.resolve()

    roh_agenten = daten.get("agents")
    if not isinstance(roh_agenten, dict) or not roh_agenten:
        raise ValueError("permissions.yaml braucht einen nicht leeren 'agents'-Block")

    agenten: dict[str, AgentPermissions] = {}
    for name, eintrag in roh_agenten.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Agentenname darf nicht leer sein")
        if not isinstance(eintrag, dict):
            raise ValueError(f"Agent {name!r} muss ein Objekt sein")

        roh_tools = eintrag.get("tools", [])
        if not isinstance(roh_tools, list) or not all(isinstance(t, str) for t in roh_tools):
            raise ValueError(f"tools von {name!r} muss eine Textliste sein")

        roh_wurzeln = eintrag.get("path_roots", [])
        if not isinstance(roh_wurzeln, list) or not all(isinstance(w, str) for w in roh_wurzeln):
            raise ValueError(f"path_roots von {name!r} muss eine Textliste sein")

        roh_aktionen = eintrag.get("actions", {})
        if not isinstance(roh_aktionen, dict):
            raise ValueError(f"actions von {name!r} muss ein Objekt sein")
        aktionen: set[ActionClass] = set()
        for schluessel, wert in roh_aktionen.items():
            try:
                aktion = ActionClass(schluessel)
            except ValueError as fehler:
                raise ValueError(
                    f"Unbekannte Aktionsklasse {schluessel!r} bei {name!r}"
                ) from fehler
            if not isinstance(wert, bool):
                raise ValueError(f"actions.{schluessel} bei {name!r} muss bool sein")
            if wert:
                aktionen.add(aktion)

        unbekannt = set(eintrag) - {"tools", "path_roots", "actions"}
        if unbekannt:
            raise ValueError(f"Unbekannte Felder bei {name!r}: {sorted(unbekannt)}")

        agenten[name] = AgentPermissions(
            agent=name,
            tools=frozenset(roh_tools),
            path_roots=tuple(_resolve_root(basis, wurzel) for wurzel in roh_wurzeln),
            actions=frozenset(aktionen),
        )

    return PermissionRules(base_dir=basis, agents=agenten)


class PermissionManager:
    """Setzt die Berechtigungsregeln technisch durch."""

    def __init__(
        self,
        rules: PermissionRules,
        *,
        store: PermissionRepository | None = None,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._base = Path(rules.base_dir).resolve()
        self._agents = dict(rules.agents)
        self._roots: dict[str, tuple[Path, ...]] = {}
        for name, permissions in self._agents.items():
            wurzeln: list[Path] = []
            for wurzel in permissions.path_roots:
                aufgeloest = Path(wurzel).resolve(strict=False)
                if aufgeloest != self._base and not aufgeloest.is_relative_to(self._base):
                    raise PathNotAllowed(f"Wurzel von {name!r} liegt außerhalb der Basis")
                wurzeln.append(aufgeloest)
            self._roots[name] = tuple(wurzeln)
        self._store = store
        self._clock = clock

    @classmethod
    def from_yaml(
        cls,
        path: str | Path,
        *,
        base_dir: str | Path | None = None,
        store: PermissionRepository | None = None,
        clock: Callable[[], datetime] = _utc_now,
    ) -> PermissionManager:
        return cls(
            load_permissions(path, base_dir=base_dir),
            store=store,
            clock=clock,
        )

    # -- Agenten -------------------------------------------------------
    @staticmethod
    def _agent_name(identity: str) -> str:
        name = identity.removeprefix("agent:") if isinstance(identity, str) else ""
        return name.strip()

    def agent_permissions(self, identity: str) -> AgentPermissions:
        name = self._agent_name(identity)
        permissions = self._agents.get(name)
        if permissions is None:
            raise PermissionDenied(f"Unbekannter Agent: {identity!r}")
        return permissions

    def has_tool(self, identity: str, tool: str) -> bool:
        return tool in self.agent_permissions(identity).tools

    # -- Aktionsprüfung ------------------------------------------------
    def check(
        self,
        identity: str,
        action: ActionClass | str,
        *,
        resource: str | None = None,
        tool: str | None = None,
        approval: Approval | None = None,
        now: datetime | None = None,
    ) -> Path | None:
        """Prüft eine Aktion; gibt bei Pfadaktionen den sicheren Pfad zurück.

        Verstöße lösen ``PermissionDenied``, ``PathNotAllowed`` oder
        ``ApprovalRequired`` aus – es gibt keinen stillen Durchlass.
        """
        permissions = self.agent_permissions(identity)
        try:
            aktion = action if isinstance(action, ActionClass) else ActionClass(action)
        except ValueError as fehler:
            raise PermissionDenied(f"Unbekannte Aktionsklasse: {action!r}") from fehler

        if tool is not None and tool not in permissions.tools:
            raise PermissionDenied(
                f"Werkzeug {tool!r} ist für {permissions.agent!r} nicht erlaubt"
            )

        if not self._action_allowed(permissions, aktion, resource):
            raise PermissionDenied(
                f"Aktion {aktion.value!r} ist für {permissions.agent!r} nicht erlaubt"
            )

        if aktion in APPROVAL_PFLICHTIG:
            zeit = now or self._clock()
            if not self._approval_valid(approval, permissions.agent, aktion, zeit):
                raise ApprovalRequired(
                    f"Aktion {aktion.value!r} braucht eine genehmigte Freigabe"
                )

        if aktion in (ActionClass.READ, ActionClass.WRITE_WORKSPACE):
            if resource is None:
                raise PathNotAllowed("Pfadaktion ohne Pfad")
            return self.resolve_path(identity, resource)

        return None

    def can(self, identity: str, action: ActionClass | str, **kwargs: Any) -> bool:
        """Wie ``check``, aber ohne Ausnahme."""
        try:
            self.check(identity, action, **kwargs)
        except PermissionDenied:
            return False
        return True

    def _action_allowed(
        self,
        permissions: AgentPermissions,
        action: ActionClass,
        resource: str | None,
    ) -> bool:
        if self._store is not None:
            schluessel = resource if resource is not None else "*"
            regel = self._store.get_rule(permissions.agent, action.value, schluessel)
            if regel is None:
                regel = self._store.get_rule(permissions.agent, action.value, "*")
            if regel is not None:
                return regel.allowed
        return action in permissions.actions

    @staticmethod
    def _approval_valid(
        approval: Approval | None,
        agent: str,
        action: ActionClass,
        now: datetime,
    ) -> bool:
        if approval is None:
            return False
        if approval.status is not ApprovalStatus.APPROVED:
            return False
        if approval.requested_by not in (agent, f"agent:{agent}"):
            return False
        if approval.action_class != action.value:
            return False
        if approval.expires_at is not None:
            ablauf = approval.expires_at
            if ablauf.tzinfo is None:
                ablauf = ablauf.replace(tzinfo=UTC)
            if ablauf <= now:
                return False
        return True

    # -- Pfadprüfung ---------------------------------------------------
    def resolve_path(self, identity: str, path: str) -> Path:
        """Normalisiert einen Agentenpfad und prüft die Allowlist-Wurzel."""
        permissions = self.agent_permissions(identity)
        rela = _normalize_relative(path)
        ziel = (self._base / Path(*rela.parts)).resolve(strict=False)
        for wurzel in self._roots[permissions.agent]:
            if ziel == wurzel or ziel.is_relative_to(wurzel):
                return ziel
        raise PathNotAllowed(f"Pfad liegt außerhalb der erlaubten Wurzeln: {path!r}")

    # -- Änderung von Rechten/Budgets ---------------------------------
    def require_change_authority(
        self,
        actor: str,
        *,
        kind: str,
        target_agent: str | None = None,
    ) -> None:
        """Nur ``user:``-Identitäten dürfen Rechte oder Budgets ändern.

        Agenten werden immer abgelehnt, auch wenn sie ein anderes Ziel
        angeben – eine Selbstausweitung ist damit technisch ausgeschlossen.
        """
        if kind not in _ERLAUBTE_AENDERUNGEN:
            raise ValueError(f"Unbekannte Änderungsart: {kind!r}")
        if not is_user(actor):
            raise PermissionDenied(
                f"{kind}-Änderung für {target_agent!r} nur durch user:-Identität, "
                f"nicht durch {actor!r}"
            )
