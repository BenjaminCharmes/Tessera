"""The approved tickets a queue left undelivered, handed to « À toi » — ticket-1146, ADR-080, ADR-103.

A delivery that fails twice (the run, then the queue's retry of ticket-792)
leaves an approved ticket on a local branch. Neither `reconfier_pr` (it needs an
open PR) nor `relancer_file` (it needs an interrupted queue) takes it back, so
this source offers one `signaler_non_livre` candidate per such run: its newest
run is approved, closed `blocked`, never pushed, its queue (if any) is over, and
its ticket is still `todo`. A ticket taken back by hand (done) is not offered.

The candidate calls no model and acts on nothing: it returns one `a_toi`
decision naming the ticket and the local branch, that the loop announces and
journals once. The idempotence `sha` is the run id: one report per run. No
redelivery, push or merge comes from here (ADR-030, ADR-039).

The branch is read from the run's last `branch_created` event, stored under the
envelope run for a queued ticket; without one, the target says so.
"""
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

import aiosqlite

from tessera.models.ticket import TicketStatus
from tessera.services.gardes.secrets_diff import masquer_secrets
from tessera.services.noyau.pipeline_events import EventType
from tessera.services.supervision.anomalies.lecture_base import ouvrir_en_lecture
from tessera.services.supervision.superviseur_actions import RAISON_MAX, Action, Decision
from tessera.services.supervision.superviseur_boucle_ports import Candidat

BRANCHE_INCONNUE = "inconnue"

# Le dernier run de chaque ticket, approuvé, clos `blocked`, jamais poussé, dont
# la file parente (s'il en a une) est close. L'enveloppe d'une file n'a pas de ticket.
_REQUETE = (
    "SELECT r.id, r.ticket_id, r.arret, r.parent_run_id FROM pipeline_runs r"
    " LEFT JOIN pipeline_runs p ON p.id = r.parent_run_id"
    " WHERE r.project_id = ? AND r.ticket_id != ''"
    " AND r.approved = 1 AND r.final_status = ? AND r.pushed_sha IS NULL AND r.finished_at IS NOT NULL"
    " AND (r.parent_run_id IS NULL OR p.finished_at IS NOT NULL)"
    " AND r.rowid = (SELECT d.rowid FROM pipeline_runs d WHERE d.project_id = r.project_id"
    " AND d.ticket_id = r.ticket_id ORDER BY d.started_at DESC, d.rowid DESC LIMIT 1)"
    " ORDER BY r.started_at, r.rowid"
)


@dataclass(frozen=True)
class RunNonLivre:
    """One approved run whose delivery never reached a PR."""

    run_id: str
    ticket_id: str
    branche: str
    arret: str


@dataclass(frozen=True)
class SourcesNonLivre:
    """What the collector reads: the undelivered runs, and the tickets still `todo`."""

    runs: Callable[[], Awaitable[list[RunNonLivre]]]
    a_faire: Callable[[], Awaitable[set[str]]]


async def _branche(db: aiosqlite.Connection, run_id: str, enveloppe: str, ticket_id: str) -> str:
    """The run's last created branch, from its own events or its queue's."""
    requete = (
        "SELECT data_json FROM agent_events WHERE type = ? AND"
        " (run_id = ? OR (run_id = ? AND ticket_id = ?)) ORDER BY id DESC LIMIT 1"
    )
    valeurs = (EventType.BRANCH_CREATED.value, run_id, enveloppe, ticket_id)
    async with db.execute(requete, valeurs) as curseur:
        ligne = await curseur.fetchone()
    try:
        donnees = json.loads(ligne[0]) if ligne is not None and isinstance(ligne[0], str) else None
    except ValueError:
        return BRANCHE_INCONNUE
    branche = donnees.get("branch") if isinstance(donnees, dict) else None
    return branche if isinstance(branche, str) and branche.strip() else BRANCHE_INCONNUE


async def runs_non_livres(db_path: Path | str, project_id: str) -> list[RunNonLivre]:
    """The approved, `blocked`, unpushed newest runs of `project_id` whose queue is over."""
    async with ouvrir_en_lecture(db_path) as db:
        async with db.execute(_REQUETE, (project_id, TicketStatus.blocked.value)) as curseur:
            lignes = list(await curseur.fetchall())
        runs: list[RunNonLivre] = []
        for run_id, ticket_id, arret, parent in lignes:
            branche = await _branche(db, str(run_id), str(parent or run_id), str(ticket_id))
            runs.append(RunNonLivre(str(run_id), str(ticket_id), branche, arret if isinstance(arret, str) else ""))
    return runs


def raison_de(run: RunNonLivre) -> str:
    """Why it goes to « À toi », on one line, secrets masked, within `RAISON_MAX`.

    The reason is journaled in a committed file, and a stop can carry a git
    output with a remote URL: it is masked like the queue's journal line.
    """
    texte = (
        f"approuvé, non livré après la reprise de fin de file ; travail sur la branche locale "
        f"{run.branche} ; arrêt : {run.arret or 'inconnu'}"
    )
    return " ".join(masquer_secrets(texte).split())[:RAISON_MAX]


def _signaler(cible: str, run: RunNonLivre) -> Callable[[], Awaitable[list[Decision]]]:
    """The report of one run: a single `a_toi` decision, and nothing done."""

    async def executer() -> list[Decision]:
        return [Decision(Action.SIGNALER_NON_LIVRE, cible, "a_toi", raison_de(run))]

    return executer


async def candidats_non_livres(project_id: str, sources: SourcesNonLivre) -> list[Candidat]:
    """One `signaler_non_livre` candidate per undelivered run whose ticket is still `todo`."""
    runs = await sources.runs()
    if not runs:
        return []
    a_faire = await sources.a_faire()
    candidats: list[Candidat] = []
    for run in runs:
        if run.ticket_id not in a_faire:
            continue
        cible = f"{run.ticket_id} branche {run.branche}"
        candidats.append(Candidat(project_id, Action.SIGNALER_NON_LIVRE, cible, run.run_id, True, _signaler(cible, run)))
    return candidats
