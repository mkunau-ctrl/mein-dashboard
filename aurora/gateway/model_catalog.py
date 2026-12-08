"""Modellkatalog, Anbieter und Profile (Etappe E5, T2).

Alle Modell-IDs, Anbieter, Preise und Grenzen stehen ausschließlich in
``config/models.yaml``. Dieses Modul enthält keine festen Modell- oder
Providernamen.

Fähigkeiten (``tools``, ``json``, ``vision``) werden nur gewählt, wenn der
Minimaltest bestanden wurde (``minimaltest_ok``); eine bloße Angabe
``supports_*`` genügt nicht. Reiner Text darf auch mit ungeprüften Modellen
laufen.

Zusätzlich zur Konfiguration gibt es einen kleinen Katalog-Speicher mit
In-Memory- und Postgres-Variante (``gateway/postgres_model_catalog.py``).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from types import MappingProxyType
from typing import Any, Protocol, runtime_checkable

import yaml

STANDARD_PFAD = Path(__file__).resolve().parents[1] / "config" / "models.yaml"

CAPABILITY_FELDER: Mapping[str, str] = MappingProxyType(
    {
        "tools": "supports_tools",
        "json": "supports_json",
        "vision": "supports_vision",
        "streaming": "supports_streaming",
    }
)
# Nur diese Fähigkeiten verlangen einen bestandenen Minimaltest.
VERIFIKATIONSPFLICHTIG = frozenset({"tools", "json", "vision"})

# Sonderwerte für ``fallback`` einer Aufgabenklasse: kein Modellaufruf.
PAUSIEREN = "pausieren"
MANUELL = "manuell"

# Denk-Aufwand je Aufgabenklasse (E5c). ``standard`` sendet keinen Parameter.
DENKEN_AUS = "aus"
DENKEN_NIEDRIG = "niedrig"
DENKEN_STANDARD = "standard"
DENKEN_WERTE = frozenset({DENKEN_AUS, DENKEN_NIEDRIG, DENKEN_STANDARD})
# Abbildung auf den Provider-Parameter; die Konfiguration enthält nur Wörter.
DENKEN_PARAMETER: Mapping[str, Mapping[str, Any] | None] = MappingProxyType(
    {
        DENKEN_AUS: MappingProxyType({"enabled": False}),
        DENKEN_NIEDRIG: MappingProxyType({"effort": "low"}),
        DENKEN_STANDARD: None,
    }
)


class CatalogError(ValueError):
    """Ungültige Modellkonfiguration."""


def _text(wert: Any, feldname: str, *, leer_erlaubt: bool = False) -> str:
    if not isinstance(wert, str) or (not wert.strip() and not leer_erlaubt):
        raise CatalogError(f"{feldname} muss ein nichtleerer Text sein")
    return wert.strip()


def _ganzzahl(wert: Any, feldname: str, *, minimum: int = 0) -> int:
    if isinstance(wert, bool) or not isinstance(wert, int):
        raise CatalogError(f"{feldname} muss eine Ganzzahl sein, nicht {wert!r}")
    if wert < minimum:
        raise CatalogError(f"{feldname} muss mindestens {minimum} sein")
    return wert


def _zahl(wert: Any, feldname: str) -> float:
    if isinstance(wert, bool) or not isinstance(wert, (int, float)):
        raise CatalogError(f"{feldname} muss eine Zahl sein, nicht {wert!r}")
    zahl = float(wert)
    if zahl < 0:
        raise CatalogError(f"{feldname} darf nicht negativ sein")
    return zahl


def _preis(wert: Any, feldname: str) -> Decimal | None:
    if wert is None:
        return None
    if isinstance(wert, bool) or isinstance(wert, float) or wert is None:
        raise CatalogError(f"{feldname} muss eine Dezimalzahl als Text sein, nicht {wert!r}")
    try:
        zahl = Decimal(str(wert))
    except InvalidOperation as fehler:
        raise CatalogError(f"{feldname}: ungültiger Wert {wert!r}") from fehler
    if not zahl.is_finite() or zahl < 0:
        raise CatalogError(f"{feldname} muss endlich und nichtnegativ sein")
    return zahl


def _datum(wert: Any, feldname: str) -> str | None:
    if wert is None:
        return None
    if isinstance(wert, date):
        return wert.isoformat()
    if isinstance(wert, str):
        try:
            return date.fromisoformat(wert).isoformat()
        except ValueError as fehler:
            raise CatalogError(f"{feldname} muss ein ISO-Datum sein: {wert!r}") from fehler
    raise CatalogError(f"{feldname} muss ein ISO-Datum oder null sein")


def _ja_nein(wert: Any, feldname: str, *, standard: bool) -> bool:
    if wert is None:
        return standard
    if not isinstance(wert, bool):
        raise CatalogError(f"{feldname} muss true oder false sein")
    return wert


@dataclass(frozen=True, slots=True)
class ProviderConfig:
    """Anbieter-Konfiguration; der Schlüssel wird über den Feldnamen geladen."""

    name: str
    base_url: str
    api_key_setting: str
    timeout_s: float = 30.0

    def __post_init__(self) -> None:
        if not self.name or not self.base_url or not self.api_key_setting:
            raise CatalogError("Anbieter braucht name, base_url und api_key_setting")
        if self.timeout_s <= 0:
            raise CatalogError(f"Anbieter {self.name}: timeout_s muss positiv sein")


@dataclass(frozen=True, slots=True)
class CatalogModel:
    """Ein Katalog-Eintrag inklusive Herkunft und Prüfstatus."""

    id: str
    provider: str
    is_free: bool
    context_window: int
    max_output_tokens: int
    supports_tools: bool = False
    supports_json: bool = False
    supports_vision: bool = False
    supports_streaming: bool = False
    supports_reasoning_control: bool = False
    geprueft_am: str | None = None
    minimaltest_ok: bool = False
    platzhalter: bool = True
    rate_limit_hinweis: str = ""
    price_in_usd: Decimal | None = None
    price_out_usd: Decimal | None = None
    price_cache_usd: Decimal | None = None

    def __post_init__(self) -> None:
        if not self.id or not self.provider:
            raise CatalogError("Modell braucht id und provider")
        _ganzzahl(self.context_window, f"{self.id}.context_window", minimum=1)
        _ganzzahl(self.max_output_tokens, f"{self.id}.max_output_tokens", minimum=1)
        if self.geprueft_am is not None:
            _datum(self.geprueft_am, f"{self.id}.geprueft_am")
        if self.minimaltest_ok and self.geprueft_am is None:
            raise CatalogError(f"Modell {self.id}: minimaltest_ok verlangt geprueft_am")
        if self.minimaltest_ok and self.platzhalter:
            raise CatalogError(
                f"Modell {self.id}: platzhalter darf nicht als geprüft gelten"
            )

    def supports(self, faehigkeit: str) -> bool:
        """Deklarierte Fähigkeit (ungeachtet des Prüfstatus)."""
        feld = CAPABILITY_FELDER.get(faehigkeit)
        if feld is None:
            raise CatalogError(f"Unbekannte Fähigkeit: {faehigkeit}")
        return bool(getattr(self, feld))

    def eligible(self, requires: Iterable[str]) -> bool:
        """``True``, wenn alle geforderten Fähigkeiten geprüft vorhanden sind."""
        for faehigkeit in requires:
            if not self.supports(faehigkeit):
                return False
            if faehigkeit in VERIFIKATIONSPFLICHTIG and not self.minimaltest_ok:
                return False
        return True


@dataclass(frozen=True, slots=True)
class ModelProfile:
    name: str
    model_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.name or not self.model_ids:
            raise CatalogError("Profil braucht einen Namen und mindestens ein Modell")


@dataclass(frozen=True, slots=True)
class Aufgabenklasse:
    """Eine Zeile der Master-Prompt-Tabelle (``routing.aufgabenklassen``).

    ``erste_wahl`` ist immer ein Profil; ``fallback`` ist ein Profil oder der
    Sonderwert ``pausieren``/``manuell`` (dann wird kein Modell aufgerufen).
    """

    name: str
    erste_wahl: str
    fallback: str
    braucht: tuple[str, ...] = ()
    denken: str = DENKEN_STANDARD

    @property
    def pausiert(self) -> bool:
        return self.fallback == PAUSIEREN

    @property
    def manuell(self) -> bool:
        return self.fallback == MANUELL

    @property
    def fallback_profil(self) -> str | None:
        """Profilname des Fallbacks; ``None`` bei ``pausieren``/``manuell``."""
        return None if self.pausiert or self.manuell else self.fallback


@dataclass(frozen=True, slots=True)
class RoutingSettings:
    """Grenzen aus ``routing`` – bewusst Konfiguration, keine Codekonstanten."""

    max_parallel_paid: int
    free_limit_per_minute: int
    free_limit_per_day: int
    max_input_chars_per_task: int
    max_input_tokens_per_task: int
    chars_per_token: int
    max_output_tokens_per_task: int
    probe_max_output_tokens: int
    backoff_basis_s: float
    backoff_max_s: float
    backoff_attempts: int
    backoff_jitter: float
    paid_fallback: Mapping[str, str] = field(default_factory=dict)
    aufgabenklassen: Mapping[str, Aufgabenklasse] = field(default_factory=dict)

    def __post_init__(self) -> None:
        _ganzzahl(self.max_parallel_paid, "routing.max_parallel_paid", minimum=1)
        _ganzzahl(self.free_limit_per_minute, "routing.free_limit_pro_minute")
        _ganzzahl(self.free_limit_per_day, "routing.free_limit_pro_tag")
        _ganzzahl(self.max_input_chars_per_task, "routing.max_input_chars_per_task", minimum=1)
        _ganzzahl(self.max_input_tokens_per_task, "routing.max_input_tokens_per_task", minimum=1)
        _ganzzahl(self.chars_per_token, "routing.zeichen_pro_token", minimum=1)
        _ganzzahl(
            self.max_output_tokens_per_task,
            "routing.max_output_tokens_per_task",
            minimum=1,
        )
        _ganzzahl(self.probe_max_output_tokens, "routing.probe_max_output_tokens", minimum=1)
        _zahl(self.backoff_basis_s, "routing.backoff.basis_s")
        _zahl(self.backoff_max_s, "routing.backoff.maximum_s")
        _ganzzahl(self.backoff_attempts, "routing.backoff.versuche", minimum=1)
        _zahl(self.backoff_jitter, "routing.backoff.jitter")
        if self.backoff_jitter > 1:
            raise CatalogError("routing.backoff.jitter darf höchstens 1 sein")
        if self.backoff_max_s < self.backoff_basis_s:
            raise CatalogError("routing.backoff.maximum_s muss >= basis_s sein")

    def to_mapping(self) -> dict[str, Any]:
        """Rohform für Tests und erneutes Laden."""
        return {
            "max_parallel_paid": self.max_parallel_paid,
            "free_limit_pro_minute": self.free_limit_per_minute,
            "free_limit_pro_tag": self.free_limit_per_day,
            "max_input_chars_per_task": self.max_input_chars_per_task,
            "max_input_tokens_per_task": self.max_input_tokens_per_task,
            "zeichen_pro_token": self.chars_per_token,
            "max_output_tokens_per_task": self.max_output_tokens_per_task,
            "probe_max_output_tokens": self.probe_max_output_tokens,
            "backoff": {
                "basis_s": self.backoff_basis_s,
                "maximum_s": self.backoff_max_s,
                "versuche": self.backoff_attempts,
                "jitter": self.backoff_jitter,
            },
            "bezahlter_fallback": dict(self.paid_fallback),
            "aufgabenklassen": {
                name: {
                    "erste_wahl": klasse.erste_wahl,
                    "fallback": klasse.fallback,
                    **({"braucht": list(klasse.braucht)} if klasse.braucht else {}),
                    "denken": klasse.denken,
                }
                for name, klasse in self.aufgabenklassen.items()
            },
        }


@dataclass(frozen=True, slots=True)
class ModelConfig:
    """Geladene Anbieter, Modelle, Profile und Routing-Grenzen."""

    providers: Mapping[str, ProviderConfig]
    models: Mapping[str, CatalogModel]
    profiles: Mapping[str, ModelProfile]
    routing: RoutingSettings
    stand: str = ""
    geprueft_am: str | None = None
    quelle: str = ""

    # -- Laden ---------------------------------------------------------
    @classmethod
    def load(cls, pfad: str | Path | None = None) -> ModelConfig:
        ziel = Path(pfad) if pfad is not None else STANDARD_PFAD
        with ziel.open(encoding="utf-8") as datei:
            daten = yaml.safe_load(datei)
        if not isinstance(daten, Mapping):
            raise CatalogError("models.yaml muss eine Zuordnung enthalten")
        return cls.from_mapping(daten)

    @classmethod
    def from_mapping(cls, daten: Mapping[str, Any]) -> ModelConfig:
        roh_provider = daten.get("providers")
        roh_modelle = daten.get("model_catalog")
        roh_profile = daten.get("profiles")
        roh_routing = daten.get("routing")
        if not isinstance(roh_provider, Mapping) or not roh_provider:
            raise CatalogError("providers muss eine nichtleere Zuordnung sein")
        if not isinstance(roh_modelle, Mapping) or not roh_modelle:
            raise CatalogError("model_catalog muss eine nichtleere Zuordnung sein")
        if not isinstance(roh_profile, Mapping) or not roh_profile:
            raise CatalogError("profiles muss eine nichtleere Zuordnung sein")
        if not isinstance(roh_routing, Mapping):
            raise CatalogError("routing muss eine Zuordnung sein")

        providers: dict[str, ProviderConfig] = {}
        for name, eintrag in roh_provider.items():
            if not isinstance(eintrag, Mapping):
                raise CatalogError(f"Anbieter {name}: Eintrag muss eine Zuordnung sein")
            providers[str(name)] = ProviderConfig(
                name=str(name),
                base_url=_text(eintrag.get("base_url"), f"{name}.base_url"),
                api_key_setting=_text(
                    eintrag.get("api_key_setting"), f"{name}.api_key_setting"
                ),
                timeout_s=_zahl(eintrag.get("timeout_s", 30.0), f"{name}.timeout_s"),
            )

        modelle: dict[str, CatalogModel] = {}
        for modell_id, eintrag in roh_modelle.items():
            if not isinstance(eintrag, Mapping):
                raise CatalogError(f"Modell {modell_id}: Eintrag muss eine Zuordnung sein")
            provider = _text(eintrag.get("provider"), f"{modell_id}.provider")
            if provider not in providers:
                raise CatalogError(
                    f"Modell {modell_id} verweist auf unbekannten Anbieter {provider!r}"
                )
            preis = eintrag.get("preis") or {}
            if not isinstance(preis, Mapping):
                raise CatalogError(f"Modell {modell_id}: preis muss eine Zuordnung sein")
            modelle[str(modell_id)] = CatalogModel(
                id=str(modell_id),
                provider=provider,
                is_free=_ja_nein(eintrag.get("is_free"), f"{modell_id}.is_free", standard=False),
                context_window=_ganzzahl(
                    eintrag.get("context_window"), f"{modell_id}.context_window", minimum=1
                ),
                max_output_tokens=_ganzzahl(
                    eintrag.get("max_output_tokens"),
                    f"{modell_id}.max_output_tokens",
                    minimum=1,
                ),
                supports_tools=_ja_nein(
                    eintrag.get("supports_tools"), f"{modell_id}.supports_tools", standard=False
                ),
                supports_json=_ja_nein(
                    eintrag.get("supports_json"), f"{modell_id}.supports_json", standard=False
                ),
                supports_vision=_ja_nein(
                    eintrag.get("supports_vision"),
                    f"{modell_id}.supports_vision",
                    standard=False,
                ),
                supports_streaming=_ja_nein(
                    eintrag.get("supports_streaming"),
                    f"{modell_id}.supports_streaming",
                    standard=False,
                ),
                supports_reasoning_control=_ja_nein(
                    eintrag.get("supports_reasoning_control"),
                    f"{modell_id}.supports_reasoning_control",
                    standard=False,
                ),
                geprueft_am=_datum(eintrag.get("geprueft_am"), f"{modell_id}.geprueft_am"),
                minimaltest_ok=_ja_nein(
                    eintrag.get("minimaltest_ok"),
                    f"{modell_id}.minimaltest_ok",
                    standard=False,
                ),
                platzhalter=_ja_nein(
                    eintrag.get("platzhalter"), f"{modell_id}.platzhalter", standard=True
                ),
                rate_limit_hinweis=str(eintrag.get("rate_limit_hinweis") or ""),
                price_in_usd=_preis(
                    preis.get("eingabe_usd_pro_1m"), f"{modell_id}.preis.eingabe_usd_pro_1m"
                ),
                price_out_usd=_preis(
                    preis.get("ausgabe_usd_pro_1m"), f"{modell_id}.preis.ausgabe_usd_pro_1m"
                ),
                price_cache_usd=_preis(
                    preis.get("cache_lesen_usd_pro_1m"),
                    f"{modell_id}.preis.cache_lesen_usd_pro_1m",
                ),
            )

        profile: dict[str, ModelProfile] = {}
        for name, eintrag in roh_profile.items():
            if not isinstance(eintrag, Mapping):
                raise CatalogError(f"Profil {name}: Eintrag muss eine Zuordnung sein")
            ids = eintrag.get("modelle")
            if not isinstance(ids, list) or not ids:
                raise CatalogError(f"Profil {name}: modelle muss eine nichtleere Liste sein")
            for modell_id in ids:
                if modell_id not in modelle:
                    raise CatalogError(
                        f"Profil {name} verweist auf unbekanntes Modell {modell_id!r}"
                    )
            profile[str(name)] = ModelProfile(
                name=str(name), model_ids=tuple(str(modell_id) for modell_id in ids)
            )

        routing = _routing(roh_routing, profile, modelle)
        return cls(
            providers=MappingProxyType(providers),
            models=MappingProxyType(modelle),
            profiles=MappingProxyType(profile),
            routing=routing,
            stand=str(daten.get("stand", "")),
            geprueft_am=_datum(daten.get("geprueft_am"), "geprueft_am"),
            quelle=str(daten.get("quelle", "")),
        )

    # -- Auswahl -------------------------------------------------------
    def candidates(
        self,
        profile_name: str,
        *,
        requires: Iterable[str] = (),
    ) -> list[CatalogModel]:
        """Modelle eines Profils, die alle geforderten Fähigkeiten erfüllen.

        Leere Liste heißt: kein passendes Modell (Aufrufer entscheidet über
        Fehler oder Blockieren). Ein unbekanntes Profil ist ein Fehler.
        """
        profil = self.profiles.get(profile_name)
        if profil is None:
            raise CatalogError(f"Unbekanntes Profil: {profile_name}")
        return self.candidates_for_models(profil.model_ids, requires=requires)

    def candidates_for_models(
        self,
        model_ids: Iterable[str],
        *,
        requires: Iterable[str] = (),
    ) -> list[CatalogModel]:
        gefordert = tuple(requires)
        return [
            self.models[modell_id]
            for modell_id in model_ids
            if self.models[modell_id].eligible(gefordert)
        ]

    def fallback_profile(self, profile_name: str) -> str | None:
        """Konfiguriertes bezahltes Ausweichprofil (oder ``None``)."""
        return self.routing.paid_fallback.get(profile_name)

    def aufgabenklasse(self, name: str) -> Aufgabenklasse:
        """Aufgabenklasse nach Namen; unbekannt ist ein klarer Fehler."""
        klasse = self.routing.aufgabenklassen.get(name)
        if klasse is None:
            raise CatalogError(f"Unbekannte Aufgabenklasse: {name!r}")
        return klasse

    def profil_ist_frei(self, profile_name: str) -> bool:
        """``True``, wenn alle Modelle des Profils kostenlos sind."""
        kandidaten = self.candidates(profile_name)
        return bool(kandidaten) and all(modell.is_free for modell in kandidaten)

    def verifizierte_freie(
        self,
        profile_name: str,
        *,
        requires: Iterable[str] = (),
    ) -> list[CatalogModel]:
        """Free-Modelle, die Minimaltest und Fähigkeiten nachweislich bestehen."""
        return [
            modell
            for modell in self.candidates(profile_name, requires=requires)
            if modell.is_free and modell.minimaltest_ok
        ]

    def candidate_chain(
        self,
        profile_name: str,
        *,
        requires: Iterable[str] = (),
        complex_task: bool = False,
    ) -> list[CatalogModel]:
        """Auswahlreihenfolge: Free zuerst (einfach) bzw. bezahlt zuerst (komplex)."""
        gefordert = tuple(requires)
        eigene = self.candidates(profile_name, requires=gefordert)
        ausweich_name = self.fallback_profile(profile_name)
        ausweich = (
            self.candidates(ausweich_name, requires=gefordert)
            if ausweich_name is not None and ausweich_name != profile_name
            else []
        )
        # Free nur verifiziert (E5b, Regel 2): ohne Minimaltest kein Versuch.
        eigene_free = [m for m in eigene if m.is_free and m.minimaltest_ok]
        eigene_paid = [m for m in eigene if not m.is_free]
        ausweich_free = [m for m in ausweich if m.is_free and m.minimaltest_ok]
        ausweich_paid = [m for m in ausweich if not m.is_free]
        if complex_task:
            reihenfolge = eigene_paid + ausweich_paid + eigene_free + ausweich_free
        else:
            reihenfolge = eigene_free + ausweich_free + eigene_paid + ausweich_paid

        gesehen: set[str] = set()
        ergebnis: list[CatalogModel] = []
        for modell in reihenfolge:
            if modell.id not in gesehen:
                gesehen.add(modell.id)
                ergebnis.append(modell)
        return ergebnis


def _aufgabenklassen(
    roh: Any,
    profile: Mapping[str, ModelProfile],
    modelle: Mapping[str, CatalogModel],
) -> dict[str, Aufgabenklasse]:
    """Lädt und validiert ``routing.aufgabenklassen`` (Master-Prompt 2.1)."""
    if not isinstance(roh, Mapping) or not roh:
        raise CatalogError(
            "routing.aufgabenklassen muss eine nichtleere Zuordnung sein"
        )
    ergebnis: dict[str, Aufgabenklasse] = {}
    for name, eintrag in roh.items():
        feld = f"routing.aufgabenklassen.{name}"
        if not isinstance(eintrag, Mapping):
            raise CatalogError(f"{feld} muss eine Zuordnung sein")
        erste_wahl = _text(eintrag.get("erste_wahl"), f"{feld}.erste_wahl")
        if erste_wahl not in profile:
            raise CatalogError(f"{feld}.erste_wahl: unbekanntes Profil {erste_wahl!r}")
        frei = {modelle[modell_id].is_free for modell_id in profile[erste_wahl].model_ids}
        if len(frei) != 1:
            raise CatalogError(
                f"{feld}.erste_wahl: Profil {erste_wahl!r} mischt freie und "
                "bezahlte Modelle"
            )
        fallback = _text(eintrag.get("fallback"), f"{feld}.fallback")
        if fallback not in (PAUSIEREN, MANUELL) and fallback not in profile:
            raise CatalogError(
                f"{feld}.fallback: unbekanntes Profil oder Sonderwert {fallback!r}"
            )
        roh_braucht = eintrag.get("braucht")
        if roh_braucht is None:
            braucht: tuple[str, ...] = ()
        elif isinstance(roh_braucht, list) and all(
            isinstance(faehigkeit, str) for faehigkeit in roh_braucht
        ):
            for faehigkeit in roh_braucht:
                if faehigkeit not in CAPABILITY_FELDER:
                    raise CatalogError(f"{feld}.braucht: unbekannte Fähigkeit {faehigkeit!r}")
            braucht = tuple(roh_braucht)
        else:
            raise CatalogError(f"{feld}.braucht muss eine Textliste sein")
        roh_denken = eintrag.get("denken")
        if roh_denken is None:
            denken = DENKEN_STANDARD
        elif not isinstance(roh_denken, str) or roh_denken not in DENKEN_WERTE:
            erlaubt = ", ".join(sorted(DENKEN_WERTE))
            raise CatalogError(
                f"{feld}.denken: unbekannter Wert {roh_denken!r} (erlaubt: {erlaubt})"
            )
        else:
            denken = roh_denken
        ergebnis[str(name)] = Aufgabenklasse(
            name=str(name),
            erste_wahl=erste_wahl,
            fallback=fallback,
            braucht=braucht,
            denken=denken,
        )
    return ergebnis


def _routing(
    roh: Mapping[str, Any],
    profile: Mapping[str, ModelProfile],
    modelle: Mapping[str, CatalogModel],
) -> RoutingSettings:
    backoff = roh.get("backoff")
    if not isinstance(backoff, Mapping):
        raise CatalogError("routing.backoff muss eine Zuordnung sein")
    fallback_roh = roh.get("bezahlter_fallback") or {}
    if not isinstance(fallback_roh, Mapping):
        raise CatalogError("routing.bezahlter_fallback muss eine Zuordnung sein")
    fallback: dict[str, str] = {}
    for freies, bezahlt in fallback_roh.items():
        if freies not in profile:
            raise CatalogError(f"routing.bezahlter_fallback: unbekanntes Profil {freies!r}")
        if bezahlt not in profile:
            raise CatalogError(f"routing.bezahlter_fallback: unbekanntes Profil {bezahlt!r}")
        fallback[str(freies)] = str(bezahlt)
    return RoutingSettings(
        max_parallel_paid=_ganzzahl(roh.get("max_parallel_paid"), "routing.max_parallel_paid", minimum=1),
        free_limit_per_minute=_ganzzahl(
            roh.get("free_limit_pro_minute"), "routing.free_limit_pro_minute"
        ),
        free_limit_per_day=_ganzzahl(
            roh.get("free_limit_pro_tag"), "routing.free_limit_pro_tag"
        ),
        max_input_chars_per_task=_ganzzahl(
            roh.get("max_input_chars_per_task"), "routing.max_input_chars_per_task", minimum=1
        ),
        max_input_tokens_per_task=_ganzzahl(
            roh.get("max_input_tokens_per_task"),
            "routing.max_input_tokens_per_task",
            minimum=1,
        ),
        chars_per_token=_ganzzahl(
            roh.get("zeichen_pro_token"), "routing.zeichen_pro_token", minimum=1
        ),
        max_output_tokens_per_task=_ganzzahl(
            roh.get("max_output_tokens_per_task"),
            "routing.max_output_tokens_per_task",
            minimum=1,
        ),
        probe_max_output_tokens=_ganzzahl(
            roh.get("probe_max_output_tokens"), "routing.probe_max_output_tokens", minimum=1
        ),
        backoff_basis_s=_zahl(backoff.get("basis_s"), "routing.backoff.basis_s"),
        backoff_max_s=_zahl(backoff.get("maximum_s"), "routing.backoff.maximum_s"),
        backoff_attempts=_ganzzahl(
            backoff.get("versuche"), "routing.backoff.versuche", minimum=1
        ),
        backoff_jitter=_zahl(backoff.get("jitter"), "routing.backoff.jitter"),
        paid_fallback=MappingProxyType(fallback),
        aufgabenklassen=MappingProxyType(
            _aufgabenklassen(roh.get("aufgabenklassen"), profile, modelle)
        ),
    )


# -- Katalog-Speicher ------------------------------------------------------
@runtime_checkable
class ModelCatalogRepository(Protocol):
    """Speicher-Schnittstelle für Katalog-Einträge."""

    def upsert_model(self, model: CatalogModel) -> CatalogModel: ...

    def get_model(self, model_id: str) -> CatalogModel | None: ...

    def list_models(self) -> list[CatalogModel]: ...


class InMemoryModelCatalogRepository:
    """Threadsichere In-Memory-Variante (Tests, kleine Läufe)."""

    def __init__(self) -> None:
        import threading

        self._modelle: dict[str, CatalogModel] = {}
        self._lock = threading.RLock()

    def upsert_model(self, model: CatalogModel) -> CatalogModel:
        with self._lock:
            self._modelle[model.id] = model
            return model

    def get_model(self, model_id: str) -> CatalogModel | None:
        with self._lock:
            return self._modelle.get(model_id)

    def list_models(self) -> list[CatalogModel]:
        with self._lock:
            return [self._modelle[modell_id] for modell_id in sorted(self._modelle)]


def load_model_config(pfad: str | Path | None = None) -> ModelConfig:
    """Lädt die Modellkonfiguration (Kurzform für ``ModelConfig.load``)."""
    return ModelConfig.load(pfad)


def seed_repository(config: ModelConfig, repository: ModelCatalogRepository) -> int:
    """Schreibt alle Katalogmodelle in einen Speicher; liefert die Anzahl."""
    for modell in config.models.values():
        repository.upsert_model(modell)
    return len(config.models)
