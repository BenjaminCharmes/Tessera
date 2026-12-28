"""Tests for scripts/banc_controle_corpus.py (ticket-1140).

No model is called and `tessera` is not imported.
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, replace
from pathlib import Path

import pytest

_RACINE = Path(__file__).resolve().parent.parent.parent
if str(_RACINE / "scripts") not in sys.path:
    sys.path.insert(0, str(_RACINE / "scripts"))

from banc_controle_corpus import Corpus, CorpusInvalide, Entree, charger_corpus, files_a_rejouer, somme_gel, verifier_taille  # noqa: E402

_REEL = _RACINE / "docs" / "essais" / "controle-apres-file" / "corpus.json"


def _entree(n: int, projet: str = "devinoo", classe: str = "defaut", sha: int | None = None) -> Entree:
    return Entree(
        id=f"e{n}", projet=projet, sha=f"{sha if sha is not None else n:040x}",
        classe=classe,  # type: ignore[arg-type]
        ecran="accueil", largeur=390, ticket_origine=f"ticket-{n}",
        preuve=f"fix {n}" if classe == "defaut" else "", phrase=f"phrase {n}",
    )


def _complet() -> list[Entree]:
    defauts = [_entree(i, "devinoo", sha=1) for i in range(4)]
    defauts += [_entree(10 + i, "kadoomi", sha=2) for i in range(5)]
    return defauts + [_entree(100 + i, "kadoomi", "sain") for i in range(6)]


def _ecrire(chemin: Path, entrees: list[Entree], **en_plus: object) -> Path:
    contenu: dict[str, object] = {"statut": "gele", "gel_sha256": somme_gel(entrees),
                                  "entrees": [asdict(e) for e in entrees]}
    contenu.update(en_plus)
    chemin.write_text(json.dumps(contenu), encoding="utf-8")
    return chemin


def test_loads_a_complete_corpus_that_meets_the_thresholds(tmp_path: Path) -> None:
    corpus = charger_corpus(_ecrire(tmp_path / "c.json", _complet()))
    assert corpus.statut == "gele"
    assert verifier_taille(corpus) == []


def test_freeze_sum_ignores_order() -> None:
    entrees = _complet()
    assert somme_gel(entrees) == somme_gel(list(reversed(entrees)))


def test_refuses_a_freeze_sum_that_does_not_match(tmp_path: Path) -> None:
    with pytest.raises(CorpusInvalide, match="gel_sha256"):
        charger_corpus(_ecrire(tmp_path / "c.json", _complet(), gel_sha256="0" * 64))


@pytest.mark.parametrize("modif, motif", [
    ({"sha": "abc"}, "sha"),
    ({"largeur": 0}, "largeur"),
    ({"classe": "autre"}, "classe"),
    ({"preuve": " "}, "preuve"),
    ({"phrase": ""}, "phrase"),
])
def test_refuses_a_malformed_entry(tmp_path: Path, modif: dict[str, object], motif: str) -> None:
    brut = asdict(_entree(1))
    brut.update(modif)
    chemin = tmp_path / "c.json"
    chemin.write_text(json.dumps({"statut": "gele", "gel_sha256": "x", "entrees": [brut]}), encoding="utf-8")
    with pytest.raises(CorpusInvalide, match=motif):
        charger_corpus(chemin)


def test_refuses_an_unknown_status_and_duplicate_ids(tmp_path: Path) -> None:
    with pytest.raises(CorpusInvalide, match="statut"):
        charger_corpus(_ecrire(tmp_path / "a.json", _complet(), statut="pret"))
    double = [_entree(1), replace(_entree(2), id="e1")]
    with pytest.raises(CorpusInvalide, match="double"):
        charger_corpus(_ecrire(tmp_path / "b.json", double))


def test_thresholds_name_each_shortfall() -> None:
    corpus = Corpus(tuple(_entree(i, "kadoomi") for i in range(3)), "", "gele")
    raisons = verifier_taille(corpus)
    assert len(raisons) == 3


def test_queues_group_defects_of_the_same_sha() -> None:
    files = files_a_rejouer(Corpus(tuple(_complet()), "", "gele"))
    defauts = [f for f in files if f.classe == "defaut"]
    assert [len(f.ids) for f in defauts] == [4, 5]
    assert len([f for f in files if f.classe == "sain"]) == 6


def test_real_corpus_loads_with_its_freeze_sum() -> None:
    corpus = charger_corpus(_REEL)
    assert corpus.gel_sha256 == somme_gel(corpus.entrees)
    assert len([e for e in corpus.entrees if e.classe == "defaut"]) == 9
