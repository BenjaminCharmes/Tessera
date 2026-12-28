"""Tests for scripts/banc_controle_decision.py (ticket-1140): the frozen rule, no model."""
from __future__ import annotations

import sys
from collections.abc import Sequence
from pathlib import Path

_RACINE = Path(__file__).resolve().parent.parent.parent
if str(_RACINE / "scripts") not in sys.path:
    sys.path.insert(0, str(_RACINE / "scripts"))

from banc_controle_corpus import Corpus, Entree  # noqa: E402
from banc_controle_decision import Resultat, Retrouve, Verdict, bilan, conclure, lire_resultats, texte_de_conclusion, vers_ligne  # noqa: E402

_GEL = "g" * 64
_SHA_DEV, _SHA_KAD = f"{1:040x}", f"{2:040x}"


def _e(id_: str, projet: str, sha: str, classe: str = "defaut") -> Entree:
    return Entree(id_, projet, sha, classe, "accueil", 390, "ticket-1", "fix", "phrase")  # type: ignore[arg-type]


def _corpus() -> Corpus:
    entrees = [_e(f"d{i}", "devinoo", _SHA_DEV) for i in range(4)]
    entrees += [_e(f"k{i}", "kadoomi", _SHA_KAD) for i in range(5)]
    entrees += [_e(f"s{i}", "kadoomi", f"{100 + i:040x}", "sain") for i in range(6)]
    return Corpus(tuple(entrees), _GEL, "gele")


def _r(bras: str, projet: str, sha: str, classe: str, trouves: Sequence[str] = (),
       verdict: Verdict = "OK", cout: float = 3.0, duree: float = 20.0, preuve: str = "capture") -> Resultat:
    retrouves = tuple(Retrouve(t, True, preuve) for t in trouves)
    return Resultat(bras, projet, sha, classe, _GEL, "ok", verdict, retrouves, cout, duree)


def _essai(bras: str, dev: list[str], kad: list[str], bloquants: int = 0, cout: float = 3.0) -> list[Resultat]:
    lignes = [_r(bras, "devinoo", _SHA_DEV, "defaut", dev, "BLOQUANT", cout),
              _r(bras, "kadoomi", _SHA_KAD, "defaut", kad, "BLOQUANT", cout)]
    lignes += [_r(bras, "kadoomi", f"{100 + i:040x}", "sain",
                  verdict="BLOQUANT" if i < bloquants else "OK", cout=cout) for i in range(6)]
    return lignes


def test_seven_found_no_false_block_cheap_is_adoptable() -> None:
    b = bilan(_corpus(), _essai("A", ["d0", "d1"], ["k0", "k1", "k2", "k3", "k4"]), "A")
    assert (b.retrouves, b.retrouves_reference, b.issue) == (7, 2, "adoptable")


def test_fewer_than_two_reference_defects_is_not_adoptable() -> None:
    b = bilan(_corpus(), _essai("A", ["d0"], ["k0", "k1", "k2", "k3", "k4"]), "A")
    assert b.issue == "non_concluant"


def test_one_false_block_is_inconclusive_two_rejects() -> None:
    complet = (["d0", "d1"], ["k0", "k1", "k2", "k3", "k4"])
    assert bilan(_corpus(), _essai("A", *complet, bloquants=1), "A").issue == "non_concluant"
    assert bilan(_corpus(), _essai("A", *complet, bloquants=2), "A").issue == "rejete"


def test_median_cost_above_eight_dollars_is_not_adoptable() -> None:
    b = bilan(_corpus(), _essai("A", ["d0", "d1"], ["k0", "k1", "k2", "k3", "k4"], cout=8.5), "A")
    assert b.issue == "non_concluant"


def test_a_find_without_proof_or_reproduction_does_not_count() -> None:
    lignes = _essai("A", [], ["k0", "k1", "k2", "k3", "k4"])
    lignes[0] = _r("A", "devinoo", _SHA_DEV, "defaut", ["d0", "d1"], preuve="  ")
    assert bilan(_corpus(), lignes, "A").retrouves == 5


def test_a_missing_queue_leaves_the_arm_incomplete() -> None:
    b = bilan(_corpus(), _essai("A", ["d0", "d1"], ["k0", "k1", "k2", "k3", "k4"])[:-1], "A")
    assert b.issue == "incomplet"


def test_two_adoptable_arms_keep_the_cheaper_and_none_is_inconclusive() -> None:
    complet = (["d0", "d1"], ["k0", "k1", "k2", "k3", "k4"])
    lignes = _essai("A", *complet, cout=5.0) + _essai("B", *complet, cout=4.0)
    assert conclure(_corpus(), lignes)[0] == "B"
    conclusion, bilans = conclure(_corpus(), _essai("A", ["d0"], ["k0"]))
    assert conclusion == "non_concluant"
    assert "mode: observe" in texte_de_conclusion(conclusion, bilans)


def test_results_round_trip_through_jsonl(tmp_path: Path) -> None:
    chemin = tmp_path / "r.jsonl"
    lignes = _essai("A", ["d0"], [])
    chemin.write_text("".join(vers_ligne(r) + "\n" for r in lignes), encoding="utf-8")
    assert lire_resultats(chemin) == lignes
    assert lire_resultats(tmp_path / "absent.jsonl") == []
