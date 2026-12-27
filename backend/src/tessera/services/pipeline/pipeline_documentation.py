"""Documentation of an approved run — ticket-686.

`Orchestrator.run_pipeline` reaches this module through `apres_approbation`.
The batch documentation runs once, on the branch of the run, before its
delivery (ADR-035, ADR-018).
"""
import time
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from tessera.services.documentation.documentation_issues import SANS_ECRITURE
from tessera.services.documentation.documentation_selection import MAX_REFUS
from tessera.services.noyau.pipeline_events import EventCallback, EventType, OrchestratorEvent, PipelineResult
from tessera.utils.logger import get_logger

if TYPE_CHECKING:
    from tessera.services.pipeline.orchestrator import Orchestrator

_logger = get_logger(__name__)

#: Le manifeste du projet, relatif à la racine d'écriture du run.
_MANIFESTE = "agents.json"


@dataclass
class _Lot:
    """What one documentation pass reported, read tolerantly."""

    fichiers: list[str]
    refus: list[str]
    tickets: list[str]
    ecartes: list[str]
    abandonnes: list[str]
    reduits: list[str]
    tronque: bool
    marqueur_ecrit: bool
    correction: bool
    issues: dict[str, str]

    @classmethod
    def lire(cls, doc: object) -> "_Lot":
        # getattr : les doubles de documentation des tests n'ont pas tous
        # chaque champ.
        return cls(
            fichiers=list(getattr(doc, "fichiers_modifies", []) or []),
            refus=list(getattr(doc, "refus", []) or []),
            tickets=list(getattr(doc, "tickets", []) or []),
            ecartes=list(getattr(doc, "ecartes", []) or []),
            abandonnes=list(getattr(doc, "abandonnes", []) or []),
            reduits=list(getattr(doc, "reduits", []) or []),
            tronque=bool(getattr(doc, "tronque", False)),
            marqueur_ecrit=bool(getattr(doc, "marqueur_ecrit", False)),
            correction=bool(getattr(doc, "tour_de_correction", False)),
            issues=dict(getattr(doc, "issues", {}) or {}),
        )


async def documenter_le_run(
    orch: "Orchestrator", resultat: PipelineResult, on_event: EventCallback
) -> None:
    """Update the documentation after an approved run, on its branch.

    The batch stays the marker's: a run that follows five undocumented tickets
    documents them all. The documentation is committed here, on the run's
    branch, to leave in its PR — at the end of a queue it used to stay on disk
    uncommitted and the next run refused the dirty tree (ADR-018). A failure
    does not break the run: the work is committed, and losing its result for a
    late documentation would be disproportionate (ticket-198).
    """
    if orch._documenter is None:
        return
    await on_event(
        OrchestratorEvent(
            type=EventType.DOCUMENTATION_STARTED, ticket_id=resultat.ticket_id
        )
    )
    t0 = time.monotonic()
    avant = await _manifeste_deja_modifie(orch)
    deja_sales = await _fichiers_deja_modifies(orch)
    try:
        doc = await orch._documenter()
    except Exception as exc:  # noqa: BLE001 — voir la docstring
        remis = await _remettre_les_fichiers_du_lot(orch, deja_sales)
        await _echec(orch, resultat, exc, on_event, remis)
        return
    lot = _Lot.lire(doc)
    description = _proteger_le_manifeste(orch, lot, avant)
    _journaliser(orch, resultat, lot, int((time.monotonic() - t0) * 1000))
    await _commiter(orch, resultat, lot, description)
    await _signaler(resultat, lot, on_event)


async def _manifeste_deja_modifie(orch: "Orchestrator") -> bytes | None:
    """Content of `agents.json` if it already carried a change before the lot.

    Cette modification vient de l'interface, pendant le run (ticket-296) : elle
    ne doit pas partir avec la documentation. Un état git illisible protège
    aussi — mieux vaut refuser une description que commiter un réglage (ticket-866).
    """
    git, projet = orch._git_workspace, orch._project_path
    if git is None or projet is None:
        return None
    chemin = projet / _MANIFESTE
    if not chemin.is_file():
        return None
    try:
        modifie = await git.est_modifie(_MANIFESTE)
    except Exception as exc:  # noqa: BLE001 — état inconnu : on protège
        _logger.warning("manifeste_etat_illisible", extra={"erreur": str(exc)})
        modifie = True
    return chemin.read_bytes() if modifie else None


def _proteger_le_manifeste(
    orch: "Orchestrator", lot: _Lot, avant: bytes | None
) -> bool:
    """True when the lot wrote a description that is to be committed.

    Si `agents.json` portait déjà une modification, la description est défaite :
    le fichier retrouve octet pour octet son état d'avant le lot, et le refus
    est journalisé comme les autres (ticket-866).
    """
    ecrits = [f for f in lot.fichiers if Path(f).name == _MANIFESTE]
    if not ecrits:
        return False
    if avant is None:
        return True
    if orch._project_path is not None:
        (orch._project_path / _MANIFESTE).write_bytes(avant)
    lot.fichiers = [f for f in lot.fichiers if f not in ecrits]
    lot.refus.append("agents.json modifié pendant le run : description non écrite")
    return False


async def _fichiers_deja_modifies(orch: "Orchestrator") -> set[str] | None:
    """Tracked files already modified before the lot, or None if unreadable.

    Ils ne sont jamais remis : ils peuvent porter une modification de
    l'utilisateur faite pendant la file (ticket-1141). Un état illisible ne
    permet pas de les distinguer : rien ne sera remis.
    """
    if orch._git_workspace is None:
        return None
    try:
        return set(await orch._git_workspace.fichiers_suivis_modifies())
    except Exception as exc:  # noqa: BLE001 — état inconnu : on ne remettra rien
        _logger.warning("documentation_etat_illisible", extra={"erreur": str(exc)})
        return None


async def _remettre_les_fichiers_du_lot(
    orch: "Orchestrator", deja_sales: set[str] | None
) -> int:
    """Put back the tracked files the failed lot modified; return their count.

    Un échec de la remise est journalisé sans lever : la livraison refusera
    alors l'arbre sale, ce qui reste un échec fermé (ticket-1141).
    """
    git = orch._git_workspace
    if git is None or deja_sales is None:
        return 0
    # Chemins depuis la racine du dépôt : sous `git_root: ancestor`, le lot
    # écrit hors du dossier du projet.
    try:
        chemins = [f for f in await git.fichiers_suivis_modifies() if f not in deja_sales]
        await git.restaurer_chemins(chemins)
    except Exception as exc:  # noqa: BLE001 — voir la docstring
        _logger.warning("documentation_remise_echouee", extra={"erreur": str(exc)})
        orch._log(f"documentation_remise_echouee — {str(exc)[:80]}")
        return 0
    return len(chemins)


async def _echec(
    orch: "Orchestrator",
    resultat: PipelineResult,
    exc: Exception,
    on_event: EventCallback,
    remis: int,
) -> None:
    _logger.warning("documentation_echouee", extra={"erreur": str(exc), "fichiers_remis": remis})
    orch._log(
        f"[{resultat.ticket_id}] documentation: échec — {str(exc)[:80]}"
        f" — {remis} fichier(s) remis"
    )
    await on_event(
        OrchestratorEvent(
            type=EventType.DOCUMENTATION_FAILED,
            ticket_id=resultat.ticket_id,
            data={"error": str(exc), "fichiers_remis": remis},
        )
    )


def _journaliser(
    orch: "Orchestrator", resultat: PipelineResult, lot: _Lot, doc_ms: int
) -> None:
    # « 0 fichier(s) » seul cachait six refus d'affilée sur démineur, chacun
    # pour plusieurs minutes de calcul (ticket-342).
    motifs = "".join(f" — refusé : {' '.join(r.split())[:160]}" for r in lot.refus)
    # Un tour de correction coûte un appel de plus : le journal le dit (ticket-395).
    correction = " — après tour de correction" if lot.correction else ""
    # Ce que chaque rôle sans écriture dit de lui-même (ticket-1037).
    correction += "".join(
        f" — {role} : {issue}" for role, issue in lot.issues.items() if issue in SANS_ECRITURE
    )
    orch._log(
        f"[{resultat.ticket_id}] documentation: {len(lot.fichiers)} fichier(s)"
        f" ({doc_ms}ms){correction}{motifs}"
    )
    # Un ticket sans diff retrouvable n'est pas documenté : le journal le
    # dit, ticket par ticket (ticket-541).
    for ecarte in lot.ecartes:
        orch._log(f"[{ecarte}] documentation: pas de diff retrouvable, non documenté")
    for reduit in lot.reduits:
        orch._log(f"documentation : fichier donné par ses titres, sections à la demande : {reduit}")
    if lot.abandonnes:
        orch._log(
            f"documentation abandonnée pour {', '.join(lot.abandonnes)}"
            f" après {MAX_REFUS} refus"
        )


async def _commiter(
    orch: "Orchestrator", resultat: PipelineResult, lot: _Lot, description: bool = False
) -> None:
    """Commit when doc files changed **or** the marker was rewritten.

    Either way the tree must stay clean before delivery (ADR-018, ticket-213).
    La description d'`agents.json` est stagée par son nom : `commit_all` exclut
    les fichiers de politique du run et la laisserait dans l'arbre (ticket-866).
    """
    if not (lot.fichiers or lot.marqueur_ecrit):
        return
    if orch._git_workspace is None or resultat.branch is None:
        return
    try:
        if description:
            await orch._git_workspace.stager_chemins([_MANIFESTE])
        await orch._git_workspace.commit_all(
            f"docs: update documentation for {resultat.ticket_id}"
        )
    except Exception as exc:  # noqa: BLE001
        _logger.warning("documentation_commit_echoue", extra={"erreur": str(exc)})
        lot.refus.append(f"commit : {exc}")


async def _signaler(
    resultat: PipelineResult, lot: _Lot, on_event: EventCallback
) -> None:
    if not (lot.fichiers or lot.refus or lot.tronque or lot.ecartes or lot.abandonnes):
        return
    await on_event(
        OrchestratorEvent(
            type=EventType.DOC_UPDATED,
            ticket_id=resultat.ticket_id,
            data={
                "fichiers": lot.fichiers,
                "refus": lot.refus,
                "tickets": lot.tickets,
                "tronque": lot.tronque,
                "ecartes": lot.ecartes,
                "abandonnes": lot.abandonnes,
            },
        )
    )
