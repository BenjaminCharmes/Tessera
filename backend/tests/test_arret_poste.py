"""ticket-1083: a test step refused by Smart App Control blocks the run at once."""
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

from tessera.models.ticket import Ticket, TicketPriority, TicketStatus, TicketType
from tessera.services.noyau.pipeline_events import EventType, OrchestratorEvent, PipelineResult
from tessera.services.pipeline import pipeline_testeur
from tessera.services.pipeline.arret_poste import RAISON, finish_environment_refused, raison_du_refus
from tessera.services.pipeline.pipeline_run import PipelineRun
from tessera.services.verification.resultat_de_test import EtapeTest, TestResult
from tests.doubles_git import GitWorkspaceDouble
from tests.test_arret_motif_des_sorties import _Orch, _run
from tests.test_tests_rouges import _orchestrateur, _rien

COMMANDE = "uv run pytest"


def _refuse(*, refus: bool = True) -> TestResult:
    return TestResult(
        passed=False, total=0, failed=0, output_summary="panne d'environnement",
        demarree=False, refus_du_poste=refus,
        etapes=[EtapeTest(commande=COMMANDE, code=1)],
    )


def test_the_reason_names_smart_app_control_and_the_step() -> None:
    raison = raison_du_refus(_refuse())
    assert "Smart App Control" in raison
    assert f"`{COMMANDE}`" in raison
    assert "poste, pas le code" in raison


def test_the_reason_without_steps_still_names_smart_app_control() -> None:
    nu = TestResult(passed=False, total=0, failed=0, output_summary="", refus_du_poste=True)
    assert "Smart App Control" in raison_du_refus(nu)


async def test_finish_blocks_commits_unapproved_and_states_the_reason() -> None:
    evenements: list[OrchestratorEvent] = []

    async def _noter(event: OrchestratorEvent) -> None:
        evenements.append(event)

    git = GitWorkspaceDouble()
    orch = _Orch(git)
    orch._log = MagicMock()  # type: ignore[method-assign]
    run = _run()
    run.on_event = _noter

    resultat = await finish_environment_refused(orch, run, _refuse())  # type: ignore[arg-type]

    assert resultat.final_status == TicketStatus.blocked
    assert resultat.approved is False
    assert "Smart App Control" in (resultat.arret or "")
    raisons = [(e.type, e.data.get("reason")) for e in evenements]
    assert (EventType.ERROR, RAISON) in raisons
    assert (EventType.PIPELINE_DONE, RAISON) in raisons
    ligne = orch._log.call_args.args[0]
    assert ligne.startswith("[ticket-001] BLOCKED — testeur: lanceur refusé par Smart App Control")
    assert COMMANDE in ligne


def _orch_et_run(tmp_path: Path, resultat: TestResult) -> tuple[MagicMock, PipelineRun]:
    runner = MagicMock()
    runner.run_tests = AsyncMock(return_value=resultat)
    orch = MagicMock()
    orch._test_runner = runner
    orch._project_path = tmp_path
    orch._test_command = COMMANDE
    orch._log = MagicMock()
    orch._git_workspace = MagicMock(spec=[])
    ticket = Ticket(
        id="ticket-000", title="t", type=TicketType.feat, status=TicketStatus.in_progress,
        priority=TicketPriority.medium, agent="codeur",
    )
    return orch, PipelineRun(project_id="p", ticket=ticket, on_event=AsyncMock())


async def test_run_tests_returns_the_blocked_result_on_a_refusal(
    tmp_path: Path, monkeypatch: Any
) -> None:
    attendu = MagicMock(spec=PipelineResult)
    fin = AsyncMock(return_value=attendu)
    monkeypatch.setattr(pipeline_testeur, "finish_environment_refused", fin)
    orch, run = _orch_et_run(tmp_path, _refuse())

    assert await pipeline_testeur.run_tests(orch, run) is attendu
    fin.assert_awaited_once()


async def test_a_missing_command_without_refusal_still_returns_false(tmp_path: Path) -> None:
    orch, run = _orch_et_run(tmp_path, _refuse(refus=False))
    assert await pipeline_testeur.run_tests(orch, run) is False


async def test_a_refusal_during_a_resume_returns_false(tmp_path: Path, monkeypatch: Any) -> None:
    fin = AsyncMock()
    monkeypatch.setattr(pipeline_testeur, "finish_environment_refused", fin)
    orch, run = _orch_et_run(tmp_path, _refuse())

    assert await pipeline_testeur.run_tests(orch, run, reprise=True) is False
    fin.assert_not_awaited()


class _RunnerRefuse:
    def __init__(self) -> None:
        self.appels = 0

    async def run_tests(self, project_path: Path, test_command: Any = None, **_: Any) -> TestResult:
        self.appels += 1
        return _refuse()


async def test_a_run_refused_at_round_one_blocks_without_a_second_coder_call(
    tmp_path: Path, monkeypatch: Any
) -> None:
    codeur: list[int] = []
    revues: list[int] = []

    async def _codeur(orch: Any, run: Any, contexte: Any) -> None:
        codeur.append(1)

    async def _revue(orch: Any, run: Any, contexte: Any) -> tuple[bool, str, str]:
        revues.append(1)
        return True, "", "APPROVED"

    from tessera.services.pipeline import pipeline_controles, pipeline_production

    monkeypatch.setattr(pipeline_production, "run_coder", _codeur)
    monkeypatch.setattr(pipeline_controles, "run_review", _revue)
    runner = _RunnerRefuse()
    orch = _orchestrateur(tmp_path, runner, rounds=3)  # type: ignore[arg-type]

    resultat = await orch.run_pipeline("p", "ticket-001", _rien)

    assert codeur == [1]
    assert runner.appels == 1
    assert revues == []
    assert resultat.approved is False
    assert resultat.final_status == TicketStatus.blocked
