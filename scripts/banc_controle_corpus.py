"""Corpus of the after-queue check trial: format and checks (ticket-1140, ADR-101).

Pure functions plus one read-only git call. Outside `backend/src`: the product
never imports this module, and it imports nothing from `tessera`.
"""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal, cast

# Spec § 6 : neuf défauts, dont quatre de la même file Devinoo, et six files saines.
NB_DEFAUTS = 9
MIN_SAINS = 6
PROJET_REFERENCE = "devinoo"
NB_DEFAUTS_REFERENCE = 4

_CHAMPS_TEXTE = ("id", "projet", "sha", "classe", "ecran", "ticket_origine", "preuve", "phrase")
_SHA = re.compile(r"[0-9a-f]{40}")

Classe = Literal["defaut", "sain"]
Statut = Literal["a_relire", "gele"]


class CorpusInvalide(ValueError):
    """The corpus file is malformed or inconsistent."""


@dataclass(frozen=True)
class Entree:
    """A defect at the SHA before its fix, or a sound queue at the SHA after."""

    id: str
    projet: str
    sha: str
    classe: Classe
    ecran: str
    largeur: int
    ticket_origine: str
    preuve: str
    phrase: str


@dataclass(frozen=True)
class Corpus:
    entrees: tuple[Entree, ...]
    gel_sha256: str
    statut: Statut


@dataclass(frozen=True)
class FileARejouer:
    """One replay: the corpus counts defects, the replay counts queues."""

    projet: str
    sha: str
    classe: Classe
    ids: tuple[str, ...]


def somme_gel(entrees: Iterable[Entree]) -> str:
    """SHA-256 of the entries, whatever their order."""
    triees = sorted(entrees, key=lambda e: e.id)
    contenu = json.dumps([asdict(e) for e in triees], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(contenu.encode("utf-8")).hexdigest()


def _texte(brut: dict[str, object], nom: str, position: str) -> str:
    valeur = brut.get(nom)
    if not isinstance(valeur, str):
        raise CorpusInvalide(f"{position} : champ `{nom}` absent ou de mauvais type")
    return valeur


def _entree(brut: object, rang: int) -> Entree:
    position = f"entrees[{rang}]"
    if not isinstance(brut, dict):
        raise CorpusInvalide(f"{position} n'est pas un objet")
    texte = {nom: _texte(brut, nom, position) for nom in _CHAMPS_TEXTE}
    largeur = brut.get("largeur")
    if not isinstance(largeur, int) or isinstance(largeur, bool) or largeur <= 0:
        raise CorpusInvalide(f"{position} : `largeur` doit être un entier positif")
    if texte["classe"] not in ("defaut", "sain"):
        raise CorpusInvalide(f"{position} : `classe` hors énumération : {texte['classe']!r}")
    if not _SHA.fullmatch(texte["sha"]):
        raise CorpusInvalide(f"{position} : `sha` doit être un SHA complet en minuscules")
    for nom in ("id", "projet", "ecran", "ticket_origine", "phrase"):
        if not texte[nom].strip():
            raise CorpusInvalide(f"{position} : `{nom}` est vide")
    if texte["classe"] == "defaut" and not texte["preuve"].strip():
        raise CorpusInvalide(f"{position} : un `defaut` exige la preuve de sa correction")
    return Entree(
        id=texte["id"], projet=texte["projet"], sha=texte["sha"],
        classe=cast(Classe, texte["classe"]), ecran=texte["ecran"], largeur=largeur,
        ticket_origine=texte["ticket_origine"], preuve=texte["preuve"], phrase=texte["phrase"],
    )


def charger_corpus(chemin: Path) -> Corpus:
    """Reads and checks the manifest; raises `CorpusInvalide` when malformed."""
    try:
        brut = json.loads(chemin.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CorpusInvalide(f"corpus illisible : {exc}") from exc
    if not isinstance(brut, dict) or not isinstance(brut.get("entrees"), list):
        raise CorpusInvalide("le corpus doit être un objet portant une liste `entrees`")
    gel, statut = brut.get("gel_sha256"), brut.get("statut")
    if not isinstance(gel, str):
        raise CorpusInvalide("champ absent ou de mauvais type : gel_sha256")
    if statut not in ("a_relire", "gele"):
        raise CorpusInvalide(f"`statut` hors énumération : {statut!r}")
    entrees = tuple(_entree(e, i) for i, e in enumerate(brut["entrees"]))
    ids = [e.id for e in entrees]
    if len(set(ids)) != len(ids):
        raise CorpusInvalide("`id` en double dans le corpus")
    if somme_gel(entrees) != gel:
        raise CorpusInvalide("gel_sha256 ne correspond pas aux entrées")
    return Corpus(entrees=entrees, gel_sha256=gel, statut=cast(Statut, statut))


def verifier_taille(corpus: Corpus) -> list[str]:
    """One reason per missed threshold of spec § 6; empty when the corpus conforms."""
    defauts = [e for e in corpus.entrees if e.classe == "defaut"]
    sains = [e for e in corpus.entrees if e.classe == "sain"]
    reference = [e for e in defauts if e.projet == PROJET_REFERENCE]
    raisons: list[str] = []
    if len(defauts) != NB_DEFAUTS:
        raisons.append(f"{len(defauts)} défaut(s), il en faut exactement {NB_DEFAUTS}")
    if len(reference) != NB_DEFAUTS_REFERENCE:
        raisons.append(
            f"{len(reference)} défaut(s) {PROJET_REFERENCE}, il en faut {NB_DEFAUTS_REFERENCE}"
        )
    if len(files_a_rejouer(Corpus(tuple(sains), "", corpus.statut))) < MIN_SAINS:
        raisons.append(f"moins de {MIN_SAINS} files saines")
    return raisons


def files_a_rejouer(corpus: Corpus) -> tuple[FileARejouer, ...]:
    """Entries grouped by project, SHA and class, in a stable order."""
    groupes: dict[tuple[str, str, Classe], list[str]] = {}
    for e in corpus.entrees:
        groupes.setdefault((e.projet, e.sha, e.classe), []).append(e.id)
    return tuple(
        FileARejouer(projet=p, sha=s, classe=c, ids=tuple(sorted(ids)))
        for (p, s, c), ids in sorted(groupes.items())
    )


def shas_manquants(corpus: Corpus, depots: dict[str, Path]) -> list[str]:
    """The `projet:sha` the local clones do not hold (`git cat-file`, read only)."""
    manquants: list[str] = []
    for e in corpus.entrees:
        depot = depots.get(e.projet)
        present = depot is not None and subprocess.run(
            ["git", "-C", str(depot), "cat-file", "-e", f"{e.sha}^{{commit}}"],
            capture_output=True,
        ).returncode == 0
        if not present:
            manquants.append(f"{e.projet}:{e.sha}")
    return manquants
