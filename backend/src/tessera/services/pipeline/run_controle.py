"""The `controle` run at the end of a queue — ticket-1137, ADR-101.

Après la dernière livraison d'une file, une fois ses PR mergées ou bloquées par
`CIWatcher`, un run de type `controle` prend le verrou du projet (ADR-038) : une
file lancée pendant ce temps reçoit le 409 habituel, qui nomme `controle-<file>`.
Il contrôle un SHA, pas une branche : `origin/develop` résolu à l'ouverture,
dans un worktree détaché sous `IDE_WORKTREES_DIR/<projet>/controle-<file>`. Rien
n'y est lié — ni `.env`, ni base : `populate` n'y passe pas.

Aucun modèle n'est appelé ici : seule la moitié mécanique tourne (ticket-1138
ajoutera le `controleur`). Rien n'arrête ni file ni release.
"""
import asyncio
import shutil
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from tessera.config import settings
from tessera.services.git_workspace import GitCommandError
from tessera.services.noyau.pipeline_events import PipelineResult
from tessera.services.pipeline.run_registry import RUN_REGISTRY, RunRegistry
from tessera.services.verification.controle_apres_file import ControleApresFile, lire_controle_apres_file
from tessera.services.verification.controle_mecanique import Banc, IssueMecanique, executer_le_mecanique
from tessera.services.worktrees.dossier_agent import dossier_des_worktrees
from tessera.services.worktrees.temporary_worktree import run_git
from tessera.utils.logger import get_logger

_logger = get_logger(__name__)

TYPE_CONTROLE = "controle"
#: Le contrôle porte sur ce que la file a livré : la tête distante de `develop`.
BASE_CONTROLEE = "develop"
_ATTENTE_DES_PR_MAX_S = 2700.0
_PAUSE_S = 15.0

Mecanique = Callable[[ControleApresFile, Banc], Awaitable[IssueMecanique]]


class _Surveillance(Protocol):
    def en_attente(self, project_id: str) -> tuple[str, ...]: ...


@dataclass(frozen=True)
class Ouverture:
    """The SHA under check, its detached worktree and the run's scratch folder."""

    sha: str
    racine: Path
    scratch: Path


def id_du_controle(file_id: str) -> str:
    """The name the lock shows, so a refused queue knows what holds the project."""
    return f"{TYPE_CONTROLE}-{file_id}"


async def _retirer(depot: Path, racine: Path, parent: Path) -> None:
    """Drop the detached worktree and its folder ; never raise."""
    # L'arbre est détaché et n'accueille aucun commit : rien à garder (ADR-056).
    try:
        await run_git(depot, "worktree", "remove", "--force", str(racine))
    except GitCommandError as exc:
        _logger.warning("worktree_controle_non_retire", extra={"erreur": str(exc)})
    shutil.rmtree(parent, ignore_errors=True)
    try:
        await run_git(depot, "worktree", "prune")
    except GitCommandError as exc:
        _logger.warning("worktree_controle_non_elague", extra={"erreur": str(exc)})


@asynccontextmanager
async def worktree_de_controle(
    depot: Path, project_id: str, file_id: str, compte_agent: bool,
) -> AsyncIterator[Ouverture]:
    """Resolve `origin/develop` now, and open a detached worktree on that SHA."""
    await run_git(depot, "fetch", "origin", BASE_CONTROLEE)
    sha = (await run_git(depot, "rev-parse", f"origin/{BASE_CONTROLEE}")).strip()
    parent = dossier_des_worktrees(compte_agent) / project_id / id_du_controle(file_id)
    parent.mkdir(parents=True, exist_ok=False)  # un contrôle, un dossier neuf
    racine = parent / "arbre"
    try:
        await run_git(depot, "worktree", "add", "--detach", str(racine), sha)
        yield Ouverture(sha=sha, racine=racine, scratch=parent / "scratch")
    finally:
        await _retirer(depot, racine, parent)


async def _dossier_dans_l_arbre(project_path: Path, racine: Path) -> Path:
    """The project's folder inside the worktree (ide-core lives under its ancestor)."""
    toplevel = Path((await run_git(project_path, "rev-parse", "--show-toplevel")).strip())
    return racine / project_path.resolve().relative_to(toplevel.resolve())


async def lancer_controle(
    project_id: str, project_path: Path, file_id: str, *,
    registry: RunRegistry = RUN_REGISTRY, mecanique: Mecanique = executer_le_mecanique,
) -> IssueMecanique | None:
    """Run the check under the project lock ; None when nothing is declared.

    Raises `RunAlreadyInProgress` when the project is busy: no queue of runs.
    """
    config = lire_controle_apres_file(project_path)
    if config is None:
        return None
    async with registry.acquire(project_id, id_du_controle(file_id), mode=TYPE_CONTROLE):
        async with worktree_de_controle(project_path, project_id, file_id, config.compte_agent) as ouv:
            cwd = await _dossier_dans_l_arbre(project_path, ouv.racine)
            issue = await mecanique(config, Banc(cwd=cwd, scratch=ouv.scratch))
    _logger.info("controle_apres_file", extra={
        "projet": project_id, "sha": ouv.sha, "verdict": issue.verdict,
        "raison": issue.non_juge, "defauts": list(issue.defauts),
    })
    return issue


def tickets_livres(resultats: Iterable[PipelineResult]) -> tuple[str, ...]:
    """Tickets approved whose delivery merged or opened a PR."""
    return tuple(
        r.ticket_id for r in resultats
        if r.approved and r.livraison is not None and (r.livraison.merged or r.livraison.pr_number)
    )


def _occupe(
    surveillance: _Surveillance | None, registry: RunRegistry, project_id: str, tickets: Sequence[str],
) -> bool:
    """A queue PR is still watched, or the queue has not released the project yet."""
    en_attente = set(surveillance.en_attente(project_id)) if surveillance is not None else set()
    return bool(en_attente & set(tickets)) or registry.projet_occupe(project_id)


async def attendre_les_pr(
    surveillance: _Surveillance | None, project_id: str, tickets: Sequence[str],
    attente_max_s: float = _ATTENTE_DES_PR_MAX_S, pause_s: float = _PAUSE_S,
    registry: RunRegistry = RUN_REGISTRY,
) -> bool:
    """Wait until no PR of `tickets` is watched and the project is free ; False after `attente_max_s`."""
    echeance = asyncio.get_running_loop().time() + attente_max_s
    while _occupe(surveillance, registry, project_id, tickets):
        if asyncio.get_running_loop().time() >= echeance:
            return False
        await asyncio.sleep(pause_s)
    return True


async def apres_la_file(
    project_id: str, file_id: str, resultats: Sequence[PipelineResult],
    surveillance: _Surveillance | None, project_path: Path | None = None,
    registry: RunRegistry = RUN_REGISTRY,
) -> IssueMecanique | None:
    """Trigger the check once a queue's PRs are merged or blocked ; never raise."""
    try:
        chemin = project_path or settings.ide_workspace_dir / project_id
        livres = tickets_livres(resultats)
        if not livres or lire_controle_apres_file(chemin) is None:
            return None
        if not await attendre_les_pr(surveillance, project_id, livres, registry=registry):
            _logger.warning("controle_apres_file_pr_en_attente", extra={"projet": project_id})
            return None
        return await lancer_controle(project_id, chemin, file_id, registry=registry)
    except Exception as exc:  # noqa: BLE001 — la file est finie, rien à interrompre
        _logger.warning("controle_apres_file_echoue", extra={"projet": project_id, "erreur": str(exc)})
        return None


#: Les contrôles en attente : une tâche sans référence peut être ramassée en route.
_TACHES: set["asyncio.Task[IssueMecanique | None]"] = set()


def programmer_apres_la_file(
    project_id: str, file_id: str, resultats: Sequence[PipelineResult], surveillance: _Surveillance | None,
) -> None:
    """Schedule the check without holding the queue: it waits for the lock to drop."""
    tache = asyncio.create_task(apres_la_file(project_id, file_id, list(resultats), surveillance))
    _TACHES.add(tache)
    tache.add_done_callback(_TACHES.discard)
