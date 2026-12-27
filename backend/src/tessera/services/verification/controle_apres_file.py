"""The after-queue check a project declares — ticket-1137, ADR-101.

Pur, comme `controle_visuel.py` : ce module lit `pipeline.controle_apres_file`
et ne démarre rien. Sans déclaration, ou dès qu'un champ est illisible, il rend
`None` et la porte reste fermée. La déclaration est écrite par un humain :
`agents.json` se refuse aux agents.

`mode: observe` n'arrête rien ; `bloque` ferme la file suivante et la release
selon le dernier verdict, portes et levée dans `porte_controle.py` et
`levee_controle.py` (ticket-1139). Passer un projet en `bloque` reste une
décision humaine, après la mesure du ticket-1140.
"""
from dataclasses import dataclass
from pathlib import Path

from tessera.services.projets.manifeste import lire_objet, lire_valeur
from tessera.services.verification.controle_apres_file_env import JETON_DONNEES, env_des_donnees
from tessera.services.verification.controle_visuel import Demarrage, lire_demarrage

#: Les modes admis ; `bloque` a ses portes depuis le ticket-1139.
MODES_ACCEPTES: tuple[str, ...] = ("observe", "bloque")
#: Plafonds de dépense et de durée d'un contrôle (spec § 5).
BUDGET_MAX_USD = 15.0
DUREE_MAX_MIN = 60
#: Valeurs prises quand le projet n'en déclare pas.
BUDGET_DEFAUT_USD = 8.0
DUREE_DEFAUT_MIN = 45


@dataclass(frozen=True)
class Suite:
    """A declared suite: a name and the command that runs it."""

    nom: str
    commande: str


@dataclass(frozen=True)
class Donnees:
    """The project script that fills a fresh folder, and the app's environment."""

    creation: str
    env: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class ControleApresFile:
    """A usable declaration of the after-queue check."""

    mode: str
    demarrage: Demarrage
    donnees: Donnees
    suites: tuple[Suite, ...] = ()
    ecrans: tuple[str, ...] = ()
    largeurs: tuple[int, ...] = ()
    budget_usd: float = BUDGET_DEFAUT_USD
    duree_max_min: int = DUREE_DEFAUT_MIN
    #: Le projet a déclaré `worktree.compte_agent` : tout part sous ce compte.
    compte_agent: bool = False


class _Illisible(Exception):
    """One field of the declaration cannot be used: the whole of it is refused."""


def _donnees(brut: object) -> Donnees:
    if not isinstance(brut, dict):
        raise _Illisible("donnees")
    creation = brut.get("creation")
    if not isinstance(creation, str) or JETON_DONNEES not in creation:
        raise _Illisible("donnees.creation")
    env = env_des_donnees(brut.get("env"))
    if env is None:
        raise _Illisible("donnees.env")
    return Donnees(creation=creation.strip(), env=env)


def _suites(brut: object) -> tuple[Suite, ...]:
    if brut is None:
        return ()
    if not isinstance(brut, list):
        raise _Illisible("suites")
    suites: list[Suite] = []
    for entree in brut:
        nom = entree.get("nom") if isinstance(entree, dict) else None
        commande = entree.get("commande") if isinstance(entree, dict) else None
        if not isinstance(nom, str) or not isinstance(commande, str) or not commande.strip():
            raise _Illisible("suites")
        suites.append(Suite(nom=nom.strip(), commande=commande.strip()))
    return tuple(suites)


def _ecrans(brut: object) -> tuple[str, ...]:
    if brut is None:
        return ()
    if not isinstance(brut, list) or not all(isinstance(e, str) and e.startswith("/") for e in brut):
        raise _Illisible("ecrans")
    return tuple(brut)


def _largeurs(brut: object) -> tuple[int, ...]:
    if brut is None:
        return ()
    # `bool` est un `int` en Python : `true` ne serait pas une largeur.
    if not isinstance(brut, list) or not all(type(e) is int and e > 0 for e in brut):
        raise _Illisible("largeurs")
    return tuple(brut)


def _plafonne(brut: object, defaut: float, plafond: float) -> float:
    """A positive number capped at `plafond` ; absent takes `defaut`."""
    if brut is None:
        return defaut
    # `bool` est un `int` en Python : `true` ne serait pas un montant.
    if isinstance(brut, bool) or not isinstance(brut, (int, float)) or brut <= 0:
        raise _Illisible("plafond")
    return min(float(brut), plafond)


def _controle(brut: dict[str, object], compte_agent: bool) -> ControleApresFile:
    mode = brut.get("mode")
    if mode not in MODES_ACCEPTES:
        raise _Illisible("mode")
    demarrage = lire_demarrage(brut.get("demarrage"))
    if demarrage is None:
        raise _Illisible("demarrage")
    return ControleApresFile(
        mode=str(mode),
        demarrage=demarrage,
        donnees=_donnees(brut.get("donnees")),
        suites=_suites(brut.get("suites")),
        ecrans=_ecrans(brut.get("ecrans")),
        largeurs=_largeurs(brut.get("largeurs")),
        budget_usd=_plafonne(brut.get("budget_usd"), BUDGET_DEFAUT_USD, BUDGET_MAX_USD),
        duree_max_min=int(_plafonne(brut.get("duree_max_min"), DUREE_DEFAUT_MIN, DUREE_MAX_MIN)),
        compte_agent=compte_agent,
    )


def _compte_agent(project_path: Path) -> bool:
    worktree = lire_valeur(project_path, "worktree")
    return isinstance(worktree, dict) and worktree.get("compte_agent") is True


def lire_controle_apres_file(project_path: Path) -> ControleApresFile | None:
    """Read the declared after-queue check, or None when the gate stays closed."""
    pipeline = lire_objet(project_path, "pipeline")
    brut = pipeline.get("controle_apres_file") if pipeline is not None else None
    if not isinstance(brut, dict):
        return None
    try:
        return _controle(brut, _compte_agent(project_path))
    except _Illisible:
        return None
