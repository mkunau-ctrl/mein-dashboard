"""Profile, Wissen und Freigaben aus dem Dashboard (Übergabe 2026-11-24).

* Profil (``agent_profile``) und Wissen (``agent_wissen``) werden vor jedem
  Modellaufruf als zusätzliche Systemnachrichten vorangestellt.
* Wissen mit ``vertrauen='extern'`` wird als nicht vertrauenswürdige Daten
  gehüllt (``wrap_untrusted``), eigenes Wissen nicht.
* Neues Gelerntes wird nur als ``status='vorschlag'`` zurückgeschrieben.
* Aktionen aus ``freigabe_noetig`` brauchen ein „ja“ in der Tabelle ``freigaben``
  (Mark bestätigt per Telegram-Knopf oder Dashboard).

Datenbankfehler sind nie fatal: ohne Dashboard läuft der Agent wie bisher.
Zugangsdaten stehen nie in Fehlertexten.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

import psycopg

from core.untrusted import wrap_untrusted

logger = logging.getLogger("aurora.wissen")

KERNAGENTEN = frozenset(
    {"ceo", "orchestrator", "research", "developer", "qa", "visual", "memory", "monitor", "security"}
)
MAX_WISSEN_ZEICHEN = 1500
WISSEN_LIMIT = 8
PROFIL_TTL_S = 300.0
_WORT = re.compile(r"[A-Za-zÄÖÜäöüß0-9]{4,}")
_STOPPWOERTER = frozenset(
    "oder aber auch nicht eine einen einem einer eines dass diese dieser dieses wird werden sind sein "
    "habe haben dann dort hier noch mehr sehr schon beim dazu damit dafür über unter nach vor für".split()
)


@dataclass(frozen=True)
class AgentProfil:
    agent: str
    titel: str
    rolle: str
    zugehoerigkeit: tuple[str, ...]
    ton: str
    system_prompt: str
    werkzeuge: tuple[str, ...]
    darf: tuple[str, ...]
    freigabe_noetig: tuple[str, ...]
    modell_klasse: str


@dataclass(frozen=True)
class WissensTreffer:
    titel: str
    auszug: str
    vertrauen: str
    quelle: str


@dataclass(frozen=True)
class WissensKontext:
    nachrichten: list[dict[str, str]]
    titel: list[str]
    spezialist: str | None


class WissenStore(Protocol):
    def lade_profile(self, user_id: str) -> list[AgentProfil]: ...

    def suche_wissen(
        self, user_id: str, agent: str, frage: str, limit: int
    ) -> list[WissensTreffer]: ...

    def speichere_vorschlag(
        self, user_id: str, agent: str, titel: str, inhalt: str, quelle: str, vertrauen: str
    ) -> None: ...

    def lege_freigabe_an(self, user_id: str, agent: str, aktion: str, text: str) -> str: ...

    def freigabe_status(self, user_id: str, freigabe_id: str) -> str: ...


# -- reine Hilfen --------------------------------------------------------------

def profil_text(p: AgentProfil) -> str:
    teile = [p.system_prompt.strip()]
    if p.zugehoerigkeit:
        teile.append("Gehört zu: " + ", ".join(p.zugehoerigkeit))
    if p.darf:
        teile.append("Darf: " + ", ".join(p.darf))
    if p.werkzeuge:
        teile.append("Werkzeuge: " + ", ".join(p.werkzeuge))
    if p.freigabe_noetig:
        teile.append("Freigabe nötig für: " + ", ".join(p.freigabe_noetig))
    return "\n".join(teile)


def wissen_text(treffer: Sequence[WissensTreffer], max_zeichen: int = MAX_WISSEN_ZEICHEN) -> str:
    """Treffer als Wissensblock (höchstens ``max_zeichen`` Zeichen Inhalt)."""
    if not treffer:
        return ""
    zeilen = ["Wissen aus der Wissensdatenbank (Quelle jeweils genannt):"]
    rest = max_zeichen
    for t in treffer:
        if rest <= 0:
            break
        auszug = " ".join(t.auszug.split())[:rest]
        rest -= len(auszug)
        if t.vertrauen == "extern":
            zeilen.append(wrap_untrusted(auszug, f"Wissen: {t.titel}"))
        else:
            zeilen.append(f"- {t.titel}: {auszug}")
    return "\n".join(zeilen)


def suchbegriffe(text: str, maximal: int = 8) -> str:
    """Stichwörter aus dem Auftrag, ODER-verknüpft für ``websearch_to_tsquery``."""
    gesehen: list[str] = []
    for wort in _WORT.findall(text.lower()):
        if wort not in _STOPPWOERTER and wort not in gesehen:
            gesehen.append(wort)
        if len(gesehen) >= maximal:
            break
    return " or ".join(gesehen)


def waehle_profil(profile: Mapping[str, AgentProfil], text: str) -> AgentProfil | None:
    """Spezialist nach ``zugehoerigkeit`` (Kernagenten und „alle“ zählen nicht)."""
    klein = text.lower()
    beste: tuple[int, str] | None = None
    for name in sorted(profile):
        if name in KERNAGENTEN:
            continue
        treffer = sum(
            1 for k in profile[name].zugehoerigkeit if k != "alle" and k.lower() in klein
        )
        if treffer and (beste is None or treffer > beste[0]):
            beste = (treffer, name)
    return profile[beste[1]] if beste else None


def braucht_freigabe(profil: AgentProfil, aktion: str) -> str | None:
    """Gibt den passenden Eintrag aus ``freigabe_noetig`` zurück (sonst ``None``)."""
    woerter = [w.lower() for w in _WORT.findall(aktion)]
    for eintrag in profil.freigabe_noetig:
        praefixe = {w.lower()[:5] for w in _WORT.findall(eintrag) if len(w) >= 5}
        if any(wort.startswith(p) for p in praefixe for wort in woerter):
            return eintrag
    return None


# -- Quelle (mit Cache, fehlertolerant) ---------------------------------------

class WissensQuelle:
    def __init__(
        self,
        store: WissenStore,
        user_id: str,
        *,
        profil_ttl_s: float = PROFIL_TTL_S,
        uhr: Callable[[], float] = time.monotonic,
    ) -> None:
        self._store = store
        self._user_id = user_id
        self._ttl = profil_ttl_s
        self._uhr = uhr
        self._cache: dict[str, AgentProfil] = {}
        self._geladen = float("-inf")
        self._sperre = threading.Lock()

    def profile(self) -> dict[str, AgentProfil]:
        with self._sperre:
            if self._uhr() - self._geladen >= self._ttl:
                try:
                    self._cache = {p.agent: p for p in self._store.lade_profile(self._user_id)}
                    self._geladen = self._uhr()
                except Exception as fehler:  # noqa: BLE001 – Dashboard darf Agent nicht stoppen
                    logger.warning("Profile nicht ladbar: %s", type(fehler).__name__)
            return dict(self._cache)

    def lade(self, agent: str, text: str) -> WissensKontext:
        profile = self.profile()
        eigen = profile.get(agent)
        spezialist = waehle_profil(profile, text)
        if spezialist is not None and spezialist.agent == agent:
            spezialist = None
        nachrichten: list[dict[str, str]] = []
        if eigen is not None:
            nachrichten.append({"role": "system", "content": profil_text(eigen)})
        if spezialist is not None:
            nachrichten.append(
                {"role": "system", "content": "Zuständiger Spezialist für diesen Auftrag:\n" + profil_text(spezialist)}
            )
        treffer: list[WissensTreffer] = []
        frage = suchbegriffe(text)
        if frage:
            for name in [agent] + ([spezialist.agent] if spezialist else []):
                try:
                    treffer.extend(self._store.suche_wissen(self._user_id, name, frage, WISSEN_LIMIT))
                except Exception as fehler:  # noqa: BLE001
                    logger.warning("Wissenssuche gescheitert: %s", type(fehler).__name__)
                    break
        block = wissen_text(treffer)
        if block:
            nachrichten.append({"role": "system", "content": block})
        return WissensKontext(
            nachrichten=nachrichten,
            titel=[t.titel for t in treffer],
            spezialist=spezialist.agent if spezialist else None,
        )

    def nachrichten(self, agent: str, text: str) -> list[dict[str, str]]:
        return self.lade(agent, text).nachrichten

    def schlage_vor(self, agent: str, titel: str, inhalt: str, *, aus_web: bool = False) -> None:
        """Neues Gelerntes: nur als Vorschlag, nie als aktives Wissen."""
        self._store.speichere_vorschlag(
            self._user_id, agent, titel[:200], inhalt[:4000], "agent", "extern" if aus_web else "eigen"
        )

    def fordere_freigabe(self, agent: str, aktion: str, text: str) -> str:
        return self._store.lege_freigabe_an(self._user_id, agent, aktion[:200], text[:1000])

    def freigabe_status(self, freigabe_id: str) -> str:
        return self._store.freigabe_status(self._user_id, freigabe_id)


def fordere_freigabe(quelle: WissensQuelle, agent: str, aktion: str, text: str) -> str:
    return quelle.fordere_freigabe(agent, aktion, text)


def warte_auf_freigabe(
    quelle: WissensQuelle,
    freigabe_id: str,
    *,
    timeout_s: float = 3600.0,
    intervall_s: float = 5.0,
    schlafen: Callable[[float], None] = time.sleep,
    uhr: Callable[[], float] = time.monotonic,
) -> str:
    """``'ja'``, ``'nein'`` oder ``'offen'`` (Zeit abgelaufen: nichts passiert)."""
    ende = uhr() + timeout_s
    while True:
        status = quelle.freigabe_status(freigabe_id)
        if status in ("ja", "nein"):
            return status
        if uhr() >= ende:
            return "offen"
        schlafen(intervall_s)


# -- Postgres (Supabase, Rolle aurora_sync) -----------------------------------

class WissenStoreError(RuntimeError):
    pass


class PostgresWissenStore:
    def __init__(self, url: str, *, timeout: int = 10) -> None:
        self._url = url
        self._timeout = timeout
        self._conn: psycopg.Connection | None = None
        self._sperre = threading.RLock()

    def _verbindung(self) -> psycopg.Connection:
        if self._conn is None or self._conn.closed:
            self._conn = psycopg.connect(
                self._url, autocommit=True, prepare_threshold=None, connect_timeout=self._timeout
            )
        return self._conn

    def _sql(self, sql: str, params: Sequence[object] = ()) -> list[tuple[object, ...]]:
        try:
            with self._sperre, self._verbindung().cursor() as cursor:
                cursor.execute(sql, params)  # type: ignore[arg-type]
                return list(cursor.fetchall()) if cursor.description else []
        except psycopg.Error as fehler:
            with self._sperre:
                if self._conn is not None:
                    try:
                        self._conn.close()
                    finally:
                        self._conn = None
            raise WissenStoreError(f"Dashboard-Datenbank: {type(fehler).__name__}") from fehler

    def lade_profile(self, user_id: str) -> list[AgentProfil]:
        zeilen = self._sql(
            "select agent, titel, rolle, zugehoerigkeit, ton, system_prompt, werkzeuge, darf,"
            " freigabe_noetig, modell_klasse from agent_profile where user_id = %s and aktiv",
            (user_id,),
        )
        return [
            AgentProfil(z[0], z[1], z[2], tuple(z[3]), z[4], z[5], tuple(z[6]), tuple(z[7]), tuple(z[8]), z[9])  # type: ignore[arg-type]
            for z in zeilen
        ]

    def suche_wissen(self, user_id: str, agent: str, frage: str, limit: int) -> list[WissensTreffer]:
        zeilen = self._sql(
            "select titel, auszug, vertrauen from agent_wissen_suche(%s, %s, %s, %s::uuid)",
            (agent, frage, limit, user_id),
        )
        return [WissensTreffer(z[0], z[1], z[2], "agent_wissen") for z in zeilen]  # type: ignore[arg-type]

    def speichere_vorschlag(
        self, user_id: str, agent: str, titel: str, inhalt: str, quelle: str, vertrauen: str
    ) -> None:
        self._sql(
            "insert into agent_wissen (user_id, agent, titel, inhalt, quelle, vertrauen, status)"
            " values (%s, %s, %s, %s, %s, %s, 'vorschlag')",
            (user_id, agent, titel, inhalt, quelle, vertrauen),
        )

    def lege_freigabe_an(self, user_id: str, agent: str, aktion: str, text: str) -> str:
        zeilen = self._sql(
            "insert into freigaben (user_id, agent, aktion, text) values (%s, %s, %s, %s) returning id::text",
            (user_id, agent, aktion, text),
        )
        return str(zeilen[0][0])

    def freigabe_status(self, user_id: str, freigabe_id: str) -> str:
        zeilen = self._sql(
            "select status from freigaben where user_id = %s and id = %s::uuid", (user_id, freigabe_id)
        )
        return str(zeilen[0][0]) if zeilen else "nein"


__all__ = [
    "AgentProfil",
    "KERNAGENTEN",
    "PostgresWissenStore",
    "WissenStore",
    "WissenStoreError",
    "WissensKontext",
    "WissensQuelle",
    "WissensTreffer",
    "braucht_freigabe",
    "fordere_freigabe",
    "profil_text",
    "suchbegriffe",
    "waehle_profil",
    "warte_auf_freigabe",
    "wissen_text",
]
