"""ticket-1103: timeouts outside the diff, red again alone, block the run without the coder."""
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

from tessera.models.ticket import TicketStatus
from tessera.services.noyau.pipeline_events import EventType, OrchestratorEvent, PipelineResult
from tessera.services.pipeline import pipeline_testeur
from tessera.services.pipeline.arret_poste import RAISON_DELAIS, finish_test_timeouts_outside_diff, raison_des_delais
from tessera.services.verification.resultat_de_test import TestResult
from tests.doubles_git import GitWorkspaceDouble
from tests.test_arret_motif_des_sorties import _Orch, _run
from tests.test_arret_poste import _orch_et_run
from tests.test_tests_rouges import _orchestrateur, _rien

FICHIERS = ["src/play-screen.test.tsx", "src/StatsView/RecentRunsCard.test.tsx"]


def _expire(*, delais: bool = True) -> TestResult:
    return TestResult(
        passed=False, total=10, failed=2, output_summary="2 failed",
        delais_hors_diff=delais, instables_rouges=list(FICHIERS) if delais else [],
    )


def test_the_reason_names_the_machine_and_the_files() -> None:
    raison = raison_des_delais(_expire())
    assert "machine, pas le code" in raison
    assert all(fichier in raison for fichier in FICHIERS)


async def test_run_tests_blocks_with_the_timeouts_reason(tmp_path: Path) -> None:
    """The real end of run runs, on the git double: no stubbed finish."""
    evenements: list[OrchestratorEvent] = []

    async def _noter(event: OrchestratorEvent) -> None:
        evenements.append(event)

    orch = _Orch(GitWorkspaceDouble())
    orch._log = MagicMock()  # type: ignore[method-assign]
    orch._test_runner = _RunnerExpire()  # type: ignore[attr-defined]
    orch._project_path = tmp_path  # type: ignore[attr-defined]
    orch._test_command = None  # type: ignore[attr-defined]
    run = _run()
    run.on_event = _noter

    resultat = await pipeline_testeur.run_tests(orch, run)  # type: ignore[arg-type]

    assert isinstance(resultat, PipelineResult)
    assert resultat.final_status == TicketStatus.blocked
    assert resultat.approved is False
    raisons = [(e.type, e.data.get("reason")) for e in evenements]
    assert (EventType.ERROR, RAISON_DELAIS) in raisons
    assert (EventType.PIPELINE_DONE, RAISON_DELAIS) in raisons


async def test_the_end_event_lists_the_timed_out_files() -> None:
    evenements: list[OrchestratorEvent] = []

    async def _noter(event: OrchestratorEvent) -> None:
        evenements.append(event)

    orch = _Orch(GitWorkspaceDouble())
    orch._log = MagicMock()  # type: ignore[method-assign]
    run = _run()
    run.on_event = _noter

    await finish_test_timeouts_outside_diff(orch, run, _expire())  # type: ignore[arg-type]

    fin = [e for e in evenements if e.type == EventType.PIPELINE_DONE]
    assert len(fin) == 1
    assert all(fichier in fin[0].data["detail"] for fichier in FICHIERS)


async def test_a_resume_returns_false(tmp_path: Path, monkeypatch: Any) -> None:
    fin = MagicMock()
    monkeypatch.setattr(pipeline_testeur, "finish_test_timeouts_outside_diff", fin)
    orch, run = _orch_et_run(tmp_path, _expire())

    assert await pipeline_testeur.run_tests(orch, run, reprise=True) is False
    fin.assert_not_called()


async def test_red_tests_without_the_flag_still_return_false(tmp_path: Path) -> None:
    orch, run = _orch_et_run(tmp_path, _expire(delais=False))
    assert await pipeline_testeur.run_tests(orch, run) is False


class _RunnerExpire:
    def __init__(self) -> None:
        self.appels = 0

    async def run_tests(self, project_path: Path, test_command: Any = None, **_: Any) -> TestResult:
        self.appels += 1
        return _expire()


async def test_the_pipeline_blocks_without_a_second_coder_call(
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
    runner = _RunnerExpire()
    orch = _orchestrateur(tmp_path, runner, rounds=3)  # type: ignore[arg-type]

    resultat = await orch.run_pipeline("p", "ticket-001", _rien)

    assert codeur == [1]
    assert runner.appels == 1
    assert revues == []
    assert resultat.approved is False
    assert resultat.final_status == TicketStatus.blocked
