"""Results and decision rule of the after-queue check trial (ticket-1140, ADR-101).

The rule is the one of spec § 6, frozen before the first measured call. Pure
functions: no model, no git, no `tessera`.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import median
from typing import Literal

from banc_controle_corpus import PROJET_REFERENCE, Corpus, files_a_rejouer

BRAS: dict[str, str] = {"A": "claude-sonnet-5-5", "B": "claude-opus-5-5"}
MIN_RETROUVES = 7
MIN_RETROUVES_REFERENCE = 2
MIN_RETROUVES_NON_CONCLUANT = 5
MAX_MEDIANE_COUT_USD = 8.0
MAX_MEDIANE_DUREE_MIN = 45.0

Verdict = Literal["OK", "A_RELIRE", "BLOQUANT", "NON_JUGE"]
Issue = Literal["adoptable", "non_concluant", "rejete", "incomplet"]


@dataclass(frozen=True)
class Retrouve:
    """A corpus defect the controller claims to have found."""

    id: str
    reproduit: bool
    preuve: str


@dataclass(frozen=True)
class Resultat:
    """One JSONL line: one queue replayed by one arm."""

    bras: str
    projet: str
    sha: str
    classe: str
    gel_sha256: str
    etat: Literal["ok", "echec"]
    verdict: Verdict
    retrouves: tuple[Retrouve, ...]
    cout_usd: float
    duree_min: float
    erreur: str = ""


@dataclass(frozen=True)
class Bilan:
    bras: str
    retrouves: int
    retrouves_reference: int
    faux_bloquants: int
    mediane_cout_usd: float
    mediane_duree_min: float
    issue: Issue


def vers_ligne(resultat: Resultat) -> str:
    return json.dumps(asdict(resultat), ensure_ascii=False, sort_keys=True)


def lire_resultats(chemin: Path) -> list[Resultat]:
    """Every line of the JSONL file; an absent file is an empty trial."""
    if not chemin.exists():
        return []
    lignes = [t for t in chemin.read_text(encoding="utf-8").splitlines() if t.strip()]
    resultats: list[Resultat] = []
    for ligne in lignes:
        brut = json.loads(ligne)
        brut["retrouves"] = tuple(Retrouve(**r) for r in brut["retrouves"])
        resultats.append(Resultat(**brut))
    return resultats


def _defauts_retrouves(corpus: Corpus, r: Resultat) -> set[str]:
    """Defects of this queue found with `reproduit` and a non-empty proof."""
    attendus = {e.id for e in corpus.entrees
                if e.classe == "defaut" and e.projet == r.projet and e.sha == r.sha}
    return {t.id for t in r.retrouves if t.id in attendus and t.reproduit and t.preuve.strip()}


def _issue(retrouves: int, reference: int, faux: int, cout: float, duree: float) -> Issue:
    if (retrouves >= MIN_RETROUVES and reference >= MIN_RETROUVES_REFERENCE and faux == 0
            and cout <= MAX_MEDIANE_COUT_USD and duree <= MAX_MEDIANE_DUREE_MIN):
        return "adoptable"
    if retrouves >= MIN_RETROUVES_NON_CONCLUANT and faux <= 1:
        return "non_concluant"
    return "rejete"


def bilan(corpus: Corpus, resultats: list[Resultat], bras: str) -> Bilan:
    """The arm's score; `incomplet` while a queue of the corpus lacks an `ok` line."""
    lignes = {(r.projet, r.sha, r.classe): r for r in resultats
              if r.bras == bras and r.etat == "ok" and r.gel_sha256 == corpus.gel_sha256}
    files = files_a_rejouer(corpus)
    retenues = [lignes[k] for f in files if (k := (f.projet, f.sha, f.classe)) in lignes]
    trouves: set[str] = set()
    for r in retenues:
        if r.classe == "defaut":
            trouves |= _defauts_retrouves(corpus, r)
    reference = {e.id for e in corpus.entrees if e.projet == PROJET_REFERENCE} & trouves
    faux = sum(1 for r in retenues if r.classe == "sain" and r.verdict == "BLOQUANT")
    cout = median([r.cout_usd for r in retenues]) if retenues else 0.0
    duree = median([r.duree_min for r in retenues]) if retenues else 0.0
    issue: Issue = ("incomplet" if len(retenues) < len(files)
                    else _issue(len(trouves), len(reference), faux, cout, duree))
    return Bilan(bras, len(trouves), len(reference), faux, cout, duree, issue)


def conclure(corpus: Corpus, resultats: list[Resultat]) -> tuple[str, list[Bilan]]:
    """`A`, `B` or `non_concluant`. Two adoptable arms: lower median cost, A on a tie."""
    bilans = [bilan(corpus, resultats, b) for b in sorted(BRAS)]
    adoptables = [b for b in bilans if b.issue == "adoptable"]
    if not adoptables:
        return "non_concluant", bilans
    retenu = min(adoptables, key=lambda b: (b.mediane_cout_usd, b.bras))
    return retenu.bras, bilans


def texte_de_conclusion(conclusion: str, bilans: list[Bilan]) -> str:
    """The figures the concluding ADR quotes, one line per arm."""
    lignes = [
        f"- {b.bras} ({BRAS[b.bras]}) : {b.retrouves}/9 retrouvés, dont {b.retrouves_reference} "
        f"{PROJET_REFERENCE}, {b.faux_bloquants} faux bloquant(s), médiane {b.mediane_cout_usd:.2f} $ "
        f"et {b.mediane_duree_min:.0f} min : {b.issue}"
        for b in bilans
    ]
    tete = ("Non concluant : le contrôle reste en `mode: observe`." if conclusion == "non_concluant"
            else f"Bras retenu : {conclusion} ({BRAS[conclusion]}), sans rien adopter.")
    return "\n".join([tete, *lignes])
