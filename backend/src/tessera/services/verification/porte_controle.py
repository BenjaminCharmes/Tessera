"""The gates `mode: bloque` closes — ticket-1139, ADR-101, spec § 4.

| verdict    | file suivante | release `develop` → `main` |
|------------|---------------|----------------------------|
| `OK`       | libre         | libre                      |
| `A_RELIRE` | libre         | libre, rapport affiché     |
| `BLOQUANT` | refusée       | refusée                    |
| `NON_JUGE` | libre         | refusée                    |

Une levée humaine, valable pour le SHA de son contrôle, rouvre les deux. En
`mode: observe`, ou sans déclaration, rien ne s'arrête. La release exige en
plus un rapport qui porte sur le SHA livré, ou sur un ancêtre que seuls des
commits de rangement ont suivi (ADR-039) : sinon il est périmé, et elle est
refusée. Toute incertitude de git refuse (ADR-037).
"""
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from tessera.services.git_workspace import GitCommandError
from tessera.services.git_workspace.chemins import _is_orchestrator_artifact_path, _relatif_au_projet
from tessera.services.verification.controle_apres_file import lire_controle_apres_file
from tessera.services.verification.controle_mecanique import NON_JUGE
from tessera.services.verification.etat_controle import EtatControle, dernier_etat
from tessera.services.worktrees.temporary_worktree import run_git

MODE_BLOQUE = "bloque"
BLOQUANT = "BLOQUANT"
#: Ce que chaque porte refuse, levée absente.
FERME_LA_FILE: frozenset[str] = frozenset({BLOQUANT})
FERME_LA_RELEASE: frozenset[str] = frozenset({BLOQUANT, NON_JUGE})

#: (projet, sha contrôlé, sha livré) → seuls des commits de rangement les séparent.
Rangement = Callable[[Path, str, str], Awaitable[bool]]


@dataclass(frozen=True)
class Refus:
    """Why a gate is closed, and the report that says so (None when there is none)."""

    motif: str
    rapport: str | None = None


def _leve(etat: EtatControle) -> bool:
    return etat.levee is not None and etat.levee.sha == etat.sha


def _en_mode_bloque(project_path: Path) -> bool:
    config = lire_controle_apres_file(project_path)
    return config is not None and config.mode == MODE_BLOQUE


def _refus_du_verdict(etat: EtatControle, fermants: frozenset[str], quoi: str) -> Refus | None:
    if etat.verdict not in fermants or _leve(etat):
        return None
    motif = f"{quoi} refusée : le contrôle `{etat.id}` a rendu {etat.verdict} sur {etat.sha[:7]}, sans levée"
    return Refus(motif=motif, rapport=etat.rapport)


def porte_de_la_file(project_path: Path) -> Refus | None:
    """None when the next queue of the project may start."""
    if not _en_mode_bloque(project_path):
        return None
    etat = dernier_etat(project_path)
    return None if etat is None else _refus_du_verdict(etat, FERME_LA_FILE, "file")


async def seuls_du_rangement(project_path: Path, depuis: str, jusqu_a: str) -> bool:
    """True when every commit of `depuis..jusqu_a` is bookkeeping (ADR-039)."""
    try:
        await run_git(project_path, "merge-base", "--is-ancestor", depuis, jusqu_a)
        prefixe = (await run_git(project_path, "rev-parse", "--show-prefix")).strip()
        journal = await run_git(project_path, "log", "--format=%H %P", f"{depuis}..{jusqu_a}")
        for ligne in journal.splitlines():
            sha, *parents = ligne.split()
            if len(parents) != 1:
                return False
            touches = await run_git(project_path, "diff-tree", "--no-commit-id", "--name-only", "-r", sha)
            for chemin in touches.splitlines():
                relatif = _relatif_au_projet(chemin, prefixe)
                if relatif is None or not _is_orchestrator_artifact_path(relatif):
                    return False
    except GitCommandError:
        return False  # ancêtre absent ou git en échec : on ne sait pas, donc périmé
    return True


async def porte_de_la_release(
    project_path: Path, sha: str, rangement: Rangement = seuls_du_rangement,
) -> Refus | None:
    """None when `sha` may go from `develop` to `main`."""
    if not _en_mode_bloque(project_path):
        return None
    etat = dernier_etat(project_path)
    if etat is None:
        return Refus(motif="release refusée : aucun contrôle après file lisible")
    if etat.sha != sha and not await rangement(project_path, etat.sha, sha):
        motif = f"release refusée : le contrôle `{etat.id}` porte sur {etat.sha[:7]}, périmé pour {sha[:7]}"
        return Refus(motif=motif, rapport=etat.rapport)
    return _refus_du_verdict(etat, FERME_LA_RELEASE, "release")
