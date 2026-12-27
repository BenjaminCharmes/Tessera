"""Tests for reading the controller's verdict — ticket-1138, ADR-101."""
from typing import Any

import pytest

from tessera.services.verdicts.verdict_controle import HorsSchema, appliquer_les_regles, contradictions, relire
from tessera.services.verification.controle_mecanique import ResultatSuite


def _defaut(gravite: str = "bloquant", reproduit: bool = True, preuve: str = "étapes, capture a.png") -> dict[str, Any]:
    return {
        "id": "d1", "ticket_origine": "ticket-1", "gravite": gravite, "ecran": "/",
        "largeur_px": 390, "reproduit": reproduit, "preuve": preuve,
    }


def _sortie(verdict: str = "OK", tickets: list[dict[str, Any]] | None = None, **autres: Any) -> dict[str, Any]:
    sortie: dict[str, Any] = {
        "verdict": verdict,
        "tickets": tickets if tickets is not None else [{"ticket": "ticket-1", "tenu": "oui", "preuve": "vu"}],
        "defauts": [], "non_verifie": [],
    }
    sortie.update(autres)
    return sortie


@pytest.mark.parametrize("sortie", [
    None, {}, {"verdict": "NON_JUGE", "tickets": [], "defauts": [], "non_verifie": []},
    _sortie(tickets=[{"ticket": "ticket-1", "tenu": "peut-etre", "preuve": ""}]),
    _sortie(defauts=[{**_defaut(), "reproduit": "oui"}]),
    _sortie(non_verifie="tout"),
])
def test_an_answer_out_of_schema_is_refused(sortie: dict[str, Any] | None) -> None:
    with pytest.raises(HorsSchema):
        relire(sortie)


def test_a_queue_ticket_without_entry_is_not_judged() -> None:
    verdict = appliquer_les_regles(relire(_sortie()), ["ticket-1", "ticket-2"], ())
    assert verdict.verdict == "NON_JUGE"
    assert "ticket-2" in verdict.raison


@pytest.mark.parametrize("reproduit, preuve", [(False, "capture a.png"), (True, "  "), (False, "")])
def test_a_blocking_defect_without_proof_is_demoted(reproduit: bool, preuve: str) -> None:
    lu = relire(_sortie("BLOQUANT", defauts=[_defaut(reproduit=reproduit, preuve=preuve)]))
    verdict = appliquer_les_regles(lu, ["ticket-1"], ())
    assert verdict.defauts[0].gravite == "majeur"
    assert verdict.verdict == "A_RELIRE"
    assert verdict.retrogrades == ("d1",)


def test_a_proven_blocking_defect_blocks() -> None:
    verdict = appliquer_les_regles(relire(_sortie("BLOQUANT", defauts=[_defaut()])), ["ticket-1"], ())
    assert verdict.verdict == "BLOQUANT"
    assert verdict.defauts[0].gravite == "bloquant"


def test_a_red_suite_blocks_and_is_filled_by_tessera() -> None:
    suites = (ResultatSuite(nom="backend", code=1, sortie=""),)
    verdict = appliquer_les_regles(relire(_sortie()), ["ticket-1"], suites)
    assert verdict.verdict == "BLOQUANT"
    assert verdict.suites == suites


def test_ok_with_an_unverified_ticket_and_no_line_needs_reading() -> None:
    lu = relire(_sortie(tickets=[{"ticket": "ticket-1", "tenu": "non_verifie", "preuve": ""}]))
    assert appliquer_les_regles(lu, ["ticket-1"], ()).verdict == "A_RELIRE"
    avec_ligne = relire(_sortie(
        tickets=[{"ticket": "ticket-1", "tenu": "non_verifie", "preuve": ""}], non_verifie=["service externe"],
    ))
    assert appliquer_les_regles(avec_ligne, ["ticket-1"], ()).verdict == "OK"


def test_contradictions_are_read_on_structure() -> None:
    assert contradictions(relire(_sortie("OK", defauts=[_defaut()])))
    assert contradictions(relire(_sortie("BLOQUANT", defauts=[_defaut("majeur")])))
    non_tenu = [{"ticket": "ticket-1", "tenu": "non", "preuve": "Conforme à la fiche"}]
    assert contradictions(relire(_sortie("A_RELIRE", tickets=non_tenu)))
    assert contradictions(relire(_sortie("BLOQUANT", defauts=[_defaut()]))) == []
