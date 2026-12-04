"""End a run whose test step was refused by the machine, not the code (ticket-1083).

Smart App Control refuse le lanceur ``python.exe`` d'un ``.venv`` même après la
réparation du venv (ticket-948) : renvoyer le codeur ne corrige rien. Le run
s'arrête dès le premier tour, avec une raison qui nomme le poste.
"""
from typing import TYPE_CHECKING

from tessera.models.ticket import TicketStatus
from tessera.services.noyau.pipeline_events import EventType, PipelineResult
from tessera.services.pipeline.pipeline_outcomes import commit_ou_bloquer
from tessera.services.pipeline.pipeline_run import PipelineRun, emit, set_status
from tessera.services.pipeline.pipeline_text import _unapproved_commit_message
from tessera.services.verification.resultat_de_test import TestResult

if TYPE_CHECKING:
    from tessera.services.pipeline.orchestrator import Orchestrator

RAISON = "test_environment_refused"


def raison_du_refus(result: TestResult) -> str:
    """The blocked reason: Smart App Control and the refused step's command."""
    commande = result.etapes[-1].commande if result.etapes else "commande de test"
    return (
        f"testeur: lanceur refusé par Smart App Control sur l'étape "
        f"`{commande}` (poste, pas le code)"
    )


async def finish_environment_refused(
    orch: "Orchestrator", run: PipelineRun, result: TestResult
) -> PipelineResult:
    """Block the run at once: the test launcher was refused by the machine."""
    raison = raison_du_refus(result)
    await set_status(orch, run, TicketStatus.blocked)
    await emit(run, EventType.ERROR, reason=RAISON, detail=raison)
    orch._log(f"[{run.ticket_id}] BLOCKED — {raison}")
    commit_sha, arret = await commit_ou_bloquer(
        orch, run, _unapproved_commit_message(run.ticket_id, "test environment refused")
    )
    await emit(
        run,
        EventType.PIPELINE_DONE,
        approved=False,
        rounds=run.round_num,
        reason=RAISON,
        branch=run.branch,
    )
    return PipelineResult(
        ticket_id=run.ticket_id,
        final_status=TicketStatus.blocked,
        rounds=run.round_num,
        approved=False,
        branch=run.branch,
        commit_sha=commit_sha,
        arret=arret or raison,
    )
