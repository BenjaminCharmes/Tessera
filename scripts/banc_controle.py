"""Replays the after-queue check on the frozen corpus, two arms (ticket-1140, ADR-101).

Outside the product, like ADR-095: each queue is replayed in a history-less copy
under `~/.tessera/banc-controle`, never under `IDE_WORKTREES_DIR`; no push, no
PR, no `RunLock`. Nothing here writes `backend/src`, `agents.json` or
`agents/prompts/`. The JSONL makes the trial resumable: a queue already `ok`
for an arm is not replayed. The judge is injected: it serves the copy and asks
the controller, and reports a verdict, the defects found and the cost.
"""
from __future__ import annotations

import argparse
import io
import os
import shutil
import subprocess
import sys
import tarfile
import time
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from banc_controle_corpus import Corpus, CorpusInvalide, FileARejouer, charger_corpus, files_a_rejouer, shas_manquants, verifier_taille
from banc_controle_decision import BRAS, Resultat, Retrouve, Verdict, conclure, lire_resultats, texte_de_conclusion, vers_ligne

PLAFOND_ESSAI_USD = 60.0
PLAFOND_FILE_USD = 15.0  # plafond d'un contrôle posé par Tessera (spec § 5)
_RACINE = Path(__file__).resolve().parent.parent
_ESSAI = _RACINE / "docs" / "essais" / "controle-apres-file"
_COPIES = Path.home() / ".tessera" / "banc-controle"


class BancRefuse(RuntimeError):
    """The trial cannot start or continue: corpus, results, budget or folder."""


@dataclass(frozen=True)
class Observation:
    verdict: Verdict
    retrouves: tuple[Retrouve, ...]
    cout_usd: float


class Juge(Protocol):
    async def __call__(self, file: FileARejouer, copie: Path, modele: str) -> Observation: ...


def verifier_racine(racine: Path) -> None:
    """Refuses a copy folder inside `IDE_WORKTREES_DIR`: the product would see it."""
    worktrees = os.environ.get("IDE_WORKTREES_DIR")
    if worktrees and racine.resolve().is_relative_to(Path(worktrees).expanduser().resolve()):
        raise BancRefuse(f"{racine} est sous IDE_WORKTREES_DIR")


def copier_sans_historique(depot: Path, sha: str, cible: Path) -> None:
    """`git archive sha` extracted into `cible`, without `.git` (read-only on `depot`)."""
    if cible.exists():
        shutil.rmtree(cible)
    cible.mkdir(parents=True)
    archive = subprocess.run(["git", "-C", str(depot), "archive", "--format=tar", sha],
                             capture_output=True, check=True)
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as tar:
        tar.extractall(cible, filter="data")


def _verifier_depart(corpus: Corpus, existants: list[Resultat]) -> None:
    if corpus.statut != "gele":
        raise BancRefuse("le corpus n'est pas gelé : aucun appel mesuré avant sa relecture")
    raisons = verifier_taille(corpus)
    if raisons:
        raise BancRefuse("corpus hors seuils : " + " ; ".join(raisons))
    for r in existants:
        if r.gel_sha256 != corpus.gel_sha256:
            raise BancRefuse(f"résultats écrits pour le gel {r.gel_sha256!r}")


def _verifier_budget(lignes: list[Resultat]) -> None:
    depense = sum(r.cout_usd for r in lignes)
    if depense + PLAFOND_FILE_USD > PLAFOND_ESSAI_USD:
        raise BancRefuse(f"plafond de {PLAFOND_ESSAI_USD:.0f} $ : {depense:.2f} $ consignés")


async def _rejouer_file(file: FileARejouer, bras: str, juge: Juge, copie: Path, gel: str) -> Resultat:
    debut = time.monotonic()
    try:
        obs = await juge(file, copie, BRAS[bras])
    except Exception as exc:  # noqa: BLE001 — une file en échec se consigne, l'essai continue
        # Coût inconnu : la part maximale compte, comme pour un appel coupé.
        return Resultat(bras, file.projet, file.sha, file.classe, gel, "echec", "NON_JUGE", (),
                        PLAFOND_FILE_USD, (time.monotonic() - debut) / 60, str(exc)[:500])
    return Resultat(bras, file.projet, file.sha, file.classe, gel, "ok", obs.verdict,
                    obs.retrouves, obs.cout_usd, (time.monotonic() - debut) / 60)


async def rejouer(
    corpus: Corpus, bras: str, juge: Juge, *, depots: dict[str, Path], sortie: Path,
    racine: Path = _COPIES,
) -> list[Resultat]:
    """Replays every queue `bras` does not hold as `ok`; returns the new lines."""
    verifier_racine(racine)
    existants = lire_resultats(sortie)
    _verifier_depart(corpus, existants)
    faits = {(r.projet, r.sha, r.classe) for r in existants if r.bras == bras and r.etat == "ok"}
    nouveaux: list[Resultat] = []
    for file in files_a_rejouer(corpus):
        if (file.projet, file.sha, file.classe) in faits:
            continue
        _verifier_budget(existants + nouveaux)  # avant chaque file, tous bras confondus
        copie = racine / bras / f"{file.projet}-{file.sha[:12]}-{file.classe}"
        copier_sans_historique(depots[file.projet], file.sha, copie)
        ligne = await _rejouer_file(file, bras, juge, copie, corpus.gel_sha256)
        sortie.parent.mkdir(parents=True, exist_ok=True)
        with sortie.open("a", encoding="utf-8") as fichier:
            fichier.write(vers_ligne(ligne) + "\n")
        nouveaux.append(ligne)
    return nouveaux


def _arguments(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verifier", "conclure"))
    parser.add_argument("--corpus", type=Path, default=_ESSAI / "corpus.json")
    parser.add_argument("--resultats", type=Path, default=_ESSAI / "resultats.jsonl")
    parser.add_argument("--depot", action="append", default=[], metavar="PROJET=CHEMIN")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    """`verifier`: corpus, thresholds and SHAs; `conclure`: the decision on the results."""
    args = _arguments(argv)
    try:
        corpus = charger_corpus(args.corpus)
    except CorpusInvalide as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    if args.action == "conclure":
        conclusion, bilans = conclure(corpus, lire_resultats(args.resultats))
        sys.stdout.write(texte_de_conclusion(conclusion, bilans) + "\n")
        return 0
    depots = {p: Path(c) for p, _, c in (d.partition("=") for d in args.depot)}
    problemes = verifier_taille(corpus) + [f"SHA absent : {s}" for s in shas_manquants(corpus, depots)]
    sys.stdout.write(f"statut : {corpus.statut}, gel : {corpus.gel_sha256}\n")
    sys.stdout.write("".join(f"- {p}\n" for p in problemes))
    return 1 if problemes else 0


if __name__ == "__main__":
    raise SystemExit(main())
