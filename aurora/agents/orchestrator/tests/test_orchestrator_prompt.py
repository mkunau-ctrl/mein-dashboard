"""Der Prompt des Orchestrators muss zum Plan-Prüfer passen (Echtlauf: Fließtext statt JSON führte zum Abbruch)."""

from __future__ import annotations

from pathlib import Path

from core.plan_expander import ERLAUBTE_AGENTEN, VERBOTENE_AGENTEN, parse_plan

PROMPT = (Path(__file__).resolve().parents[1] / "system_prompt.md").read_text(encoding="utf-8")


def test_prompt_verlangt_json_mit_dem_schema_des_pruefers() -> None:
    for schluessel in ("schritte", "agent", "auftrag", "kriterium", "abhaengig_von", "id"):
        assert f'"{schluessel}"' in PROMPT, schluessel
    assert "ausschließlich ein JSON-Objekt" in PROMPT


def test_prompt_nennt_genau_die_erlaubten_agenten() -> None:
    for name in ERLAUBTE_AGENTEN:
        assert f"`{name}`" in PROMPT, name
    for name in VERBOTENE_AGENTEN:
        assert f"`{name}`" in PROMPT  # als ausdrücklich verboten genannt
        assert f'"agent": "{name}"' not in PROMPT


def test_prompt_nennt_projektnamen_fuer_developer() -> None:
    # E15: Developer-Schritte brauchen einen Projektnamen für ihren Workspace.
    assert "`developer`" in PROMPT
    assert "projekt: <name>" in PROMPT


def test_beispiel_aus_dem_prompt_ist_ein_gueltiger_plan() -> None:
    anfang = PROMPT.index("{\"schritte\"")
    ende = PROMPT.index("```", anfang)
    plan = parse_plan(PROMPT[anfang:ende])
    assert [schritt.id for schritt in plan] == ["s1", "s2"]
