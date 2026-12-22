"""End a run whose test step failed because of the machine, not the code.

Smart App Control refuse le lanceur ``python.exe`` d'un ``.venv`` même après la
réparation du venv (ticket-948) : renvoyer le codeur ne corrige rien. Le run
s'arrête dès le premier tour, avec une raison qui nomme le poste (ticket-1083).

De même, des tests qui n'ont fait qu'expirer hors du diff, restés rouges à la
relance seule, disent un poste chargé ou en veille : le run s'arrête en nommant
la machine et les fichiers, sans rappeler le codeur (ticket-1103).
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
RAISON_DELAIS = "test_timeouts_outside_diff"


def raison_du_refus(result: TestResult) -> str:
    """The blocked reason: Smart App Control and the refused step's command."""
    commande = result.etapes[-1].commande if result.etapes else "commande de test"
    return (
        f"testeur: lanceur refusé par Smart App Control sur l'étape "
        f"`{commande}` (poste, pas le code)"
    )


def raison_des_delais(result: TestResult) -> str:
    """The blocked reason: timeouts outside the diff, and the files still red."""
    fichiers = ", ".join(result.instables_rouges) or "fichiers non nommés"
    return (
        f"testeur: délais de tests dépassés hors du diff, restés rouges à la "
        f"relance seule : {fichiers} (machine, pas le code)"
    )


async def _bloquer(
    orch: "Orchestrator", run: PipelineRun, code: str, raison: str, motif: str, detail: str
) -> PipelineResult:
    """Block the run, commit its work as unapproved and announce ``code``."""
    await set_status(orch, run, TicketStatus.blocked)
    await emit(run, EventType.ERROR, reason=code, detail=raison)
    orch._log(f"[{run.ticket_id}] BLOCKED — {raison}")
    commit_sha, arret = await commit_ou_bloquer(
        orch, run, _unapproved_commit_message(run.ticket_id, motif)
    )
    await emit(
        run,
        EventType.PIPELINE_DONE,
        approved=False,
        rounds=run.round_num,
        reason=code,
        detail=detail,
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


async def finish_environment_refused(
    orch: "Orchestrator", run: PipelineRun, result: TestResult
) -> PipelineResult:
    """Block the run at once: the test launcher was refused by the machine."""
    raison = raison_du_refus(result)
    return await _bloquer(orch, run, RAISON, raison, "test environment refused", raison)


async def finish_test_timeouts_outside_diff(
    orch: "Orchestrator", run: PipelineRun, result: TestResult
) -> PipelineResult:
    """Block the run: only untouched test files timed out, even run again alone."""
    raison = raison_des_delais(result)
    fichiers = ", ".join(result.instables_rouges)
    return await _bloquer(
        orch, run, RAISON_DELAIS, raison, "test timeouts outside the diff", fichiers
    )
