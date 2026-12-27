"""Tests for the `controleur` service — ticket-1138, ADR-101, ADR-098."""
import asyncio
from pathlib import Path
from typing import Any

import pytest

from tessera.services.agents.controleur import PART_EXAMEN, ControleurService, DemandeControle
from tessera.services.providers.base import LLMProvider, ProviderResult

_OK: dict[str, Any] = {
    "verdict": "OK", "tickets": [{"ticket": "ticket-1", "tenu": "oui", "preuve": "vu à 390 px"}],
    "defauts": [], "non_verifie": [],
}
_CONTRADICTOIRE: dict[str, Any] = {
    **_OK, "defauts": [{
        "id": "d1", "ticket_origine": None, "gravite": "bloquant", "ecran": "/",
        "largeur_px": None, "reproduit": True, "preuve": "capture",
    }],
}

Reponse = ProviderResult | Exception | None  # None : l'appel ne finit pas


class _Provider:
    name = "faux"

    def __init__(self, reponse: Reponse, appels: list[dict[str, Any]]) -> None:
        self._reponse = reponse
        self._appels = appels

    async def complete(self, **kwargs: Any) -> ProviderResult:
        self._appels.append(kwargs)
        if self._reponse is None:
            await asyncio.sleep(3600)
        if isinstance(self._reponse, Exception):
            raise self._reponse
        assert self._reponse is not None
        return self._reponse


def _service(tmp_path: Path, reponses: list[Reponse]) -> tuple[ControleurService, list[float], list[dict[str, Any]]]:
    (tmp_path / "controleur.md").write_text("consignes", encoding="utf-8")
    budgets: list[float] = []
    appels: list[dict[str, Any]] = []

    def fabrique(budget: float) -> LLMProvider:
        budgets.append(budget)
        return _Provider(reponses.pop(0), appels)

    return ControleurService(fabrique, tmp_path, "modele"), budgets, appels


def _demande(tmp_path: Path) -> DemandeControle:
    return DemandeControle(
        tickets=("ticket-1",), url="http://127.0.0.1:5000", ecrans=("/",), largeurs=(390,),
        cwd=tmp_path, scratch=tmp_path / "scratch",
    )


def _resultat(structured: dict[str, Any] | None, cout: float = 1.0, session: str | None = "s1") -> ProviderResult:
    return ProviderResult(content="", structured=structured, cost_usd=cout, session_id=session)


async def test_a_valid_answer_gives_its_verdict_and_bounds_the_exam_at_80_percent(tmp_path: Path) -> None:
    service, budgets, appels = _service(tmp_path, [_resultat(_OK)])
    verdict = await service.juger(_demande(tmp_path), 10.0, 60.0)
    assert verdict.verdict == "OK"
    assert budgets == [pytest.approx(10.0 * PART_EXAMEN)]
    assert appels[0]["schema"]["required"] == ["verdict", "tickets", "defauts", "non_verifie"]


async def test_an_exception_is_not_judged(tmp_path: Path) -> None:
    service, _, _ = _service(tmp_path, [RuntimeError("provider muet")])
    verdict = await service.juger(_demande(tmp_path), 10.0, 60.0)
    assert verdict.verdict == "NON_JUGE"
    assert "provider muet" in verdict.raison


async def test_an_answer_out_of_schema_is_not_judged(tmp_path: Path) -> None:
    service, _, _ = _service(tmp_path, [_resultat({"verdict": "OK"})])
    assert (await service.juger(_demande(tmp_path), 10.0, 60.0)).verdict == "NON_JUGE"


async def test_no_answer_gets_the_order_to_conclude_with_the_rest_of_the_budget(tmp_path: Path) -> None:
    service, budgets, appels = _service(tmp_path, [_resultat(None, cout=7.5), _resultat(_OK, cout=1.0)])
    verdict = await service.juger(_demande(tmp_path), 10.0, 60.0)
    assert verdict.verdict == "OK"
    assert budgets == [pytest.approx(8.0), pytest.approx(2.5)]
    assert "Ordre de conclure" in appels[1]["user"] and appels[1]["session"] == "s1"
    assert service.depense_usd == pytest.approx(8.5)


async def test_the_ceiling_interrupts_and_leaves_it_not_judged(tmp_path: Path) -> None:
    service, _, appels = _service(tmp_path, [None, None])
    verdict = await service.juger(_demande(tmp_path), 10.0, 0.5)
    assert verdict.verdict == "NON_JUGE"
    assert "épuisés" in verdict.raison
    assert len(appels) == 2 and "notes.md" in appels[1]["user"]


async def test_a_timed_out_exam_counts_its_share_and_the_order_gets_only_the_rest(tmp_path: Path) -> None:
    service, budgets, _ = _service(tmp_path, [None, None])
    await service.juger(_demande(tmp_path), 10.0, 0.5)
    assert budgets == [pytest.approx(8.0), pytest.approx(2.0)]
    assert sum(budgets) <= 10.0 + 1e-9
    assert service.depense_usd == pytest.approx(10.0)


async def test_a_timed_out_exam_leaves_only_the_rest_for_a_contradiction(tmp_path: Path) -> None:
    service, budgets, appels = _service(tmp_path, [None, _resultat(_CONTRADICTOIRE, cout=1.0), _resultat(_OK)])
    verdict = await service.juger(_demande(tmp_path), 10.0, 1.0)
    # 8 $ comptés pour l'examen coupé, 1 $ rapporté par l'ordre de conclure : il reste 1 $.
    assert budgets == [pytest.approx(8.0), pytest.approx(2.0), pytest.approx(1.0)]
    assert verdict.verdict == "OK" and "Réponse à rejuger" in appels[2]["user"]


async def test_an_unreported_cost_counts_the_whole_share(tmp_path: Path) -> None:
    resultat = ProviderResult(content="", structured=None, cost_usd=None, session_id="s1")
    service, budgets, _ = _service(tmp_path, [resultat, _resultat(_OK)])
    assert (await service.juger(_demande(tmp_path), 10.0, 60.0)).verdict == "OK"
    assert budgets == [pytest.approx(8.0), pytest.approx(2.0)]


async def test_a_spent_budget_gets_no_second_call(tmp_path: Path) -> None:
    service, _, appels = _service(tmp_path, [_resultat(None, cout=10.0)])
    assert (await service.juger(_demande(tmp_path), 10.0, 60.0)).verdict == "NON_JUGE"
    assert len(appels) == 1


async def test_a_contradiction_is_asked_again_once(tmp_path: Path) -> None:
    service, _, appels = _service(tmp_path, [_resultat(_CONTRADICTOIRE), _resultat(_OK)])
    verdict = await service.juger(_demande(tmp_path), 10.0, 60.0)
    assert verdict.verdict == "OK"
    assert "Réponse à rejuger" in appels[1]["user"]


async def test_a_second_contradiction_is_final_and_not_judged(tmp_path: Path) -> None:
    service, _, appels = _service(tmp_path, [_resultat(_CONTRADICTOIRE), _resultat(_CONTRADICTOIRE)])
    verdict = await service.juger(_demande(tmp_path), 10.0, 60.0)
    assert verdict.verdict == "NON_JUGE"
    assert len(appels) == 2


async def test_the_cost_is_reported_while_running(tmp_path: Path) -> None:
    vus: list[float] = []
    service, _, _ = _service(tmp_path, [_resultat(None, cout=3.0), _resultat(_OK, cout=1.0)])
    service._sur_cout = vus.append
    await service.juger(_demande(tmp_path), 10.0, 60.0)
    assert vus == [3.0, 4.0]
