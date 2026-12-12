"""Queue helpers split out of the orchestrator — ticket-685, ticket-1098."""
import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from unittest.mock import AsyncMock, MagicMock

import pytest

from tessera.models.ticket import Ticket, TicketPriority, TicketStatus, TicketType
from tessera.services.file.pipeline_file import plafond_effectif
from tessera.services.file.pipeline_file_tour import Tour, progres
from tessera.services.livraison import issue_du_merge
from tessera.services.livraison.ci_watcher import CIWatcher
from tessera.services.livraison.livraison import Livraison
from tessera.services.noyau.pipeline_events import EventType, OrchestratorEvent, PipelineResult
from tessera.services.pipeline.orchestrator import Orchestrator


def _orch(plafond_par_ticket: float) -> Orchestrator:
    return cast(Orchestrator, SimpleNamespace(_run_max_budget_usd=plafond_par_ticket))


def test_ceiling_is_the_per_ticket_ceiling_times_the_ticket_count() -> None:
    assert plafond_effectif(_orch(2.0), 3, None) == 6.0


def test_ceiling_override_replaces_the_computed_one() -> None:
    assert plafond_effectif(_orch(2.0), 3, 1.5) == 1.5


def test_no_per_ticket_ceiling_means_no_queue_ceiling() -> None:
    assert plafond_effectif(_orch(0.0), 3, None) == 0.0


def test_tour_payload_names_the_done_and_remaining_tickets() -> None:
    tour = Tour("p", ["a", "b", "c"], 2, "b")

    assert tour.restants == ["c"]
    assert tour.donnees() == {
        "index": 2, "total": 3, "restants": ["c"], "faits": ["a"], "non_livres": [],
    }


def test_tour_payload_can_start_remaining_at_the_current_ticket() -> None:
    tour = Tour("p", ["a", "b", "c"], 2, "b")

    assert tour.donnees(depuis=1)["restants"] == ["b", "c"]


async def test_progress_emits_a_queue_progress_event() -> None:
    recus: list[OrchestratorEvent] = []

    async def collecter(event: OrchestratorEvent) -> None:
        recus.append(event)

    await progres(collecter, "t-1", {"index": 1})

    assert [(e.type, e.ticket_id, e.data) for e in recus] == [
        (EventType.QUEUE_PROGRESS, "t-1", {"index": 1})
    ]


# --- ticket-1098 : un dépendant attend la livraison en cours de sa dépendance ---
_DEPENDANCES = {"ticket-001": [], "ticket-002": ["ticket-001"], "ticket-003": ["ticket-002"]}


class _File(Orchestrator):
    """Only the inner pipeline and the log are doubled: queue and wait are real."""

    def __init__(self, ids: list[str], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self._a_rendre = [
            PipelineResult(
                ticket_id=tid, final_status=TicketStatus.done, rounds=1,
                approved=True, branch=f"{tid}-x", commit_sha="abc",
            )
            for tid in ids
        ]
        self.lignes: list[str] = []
        self.departs: list[str] = []

    async def _run_pipeline(self, *args: Any, **kwargs: Any) -> PipelineResult:
        resultat = self._a_rendre.pop(0)
        self.departs.append(resultat.ticket_id)
        return resultat

    def _log(self, message: str) -> None:
        self.lignes.append(message)


def _tickets(dependances: dict[str, list[str]]) -> AsyncMock:
    def _ticket(tid: str) -> Ticket | None:
        if tid not in dependances:
            return None
        return Ticket(
            id=tid, title="t", type=TicketType.feat, status=TicketStatus.todo,
            priority=TicketPriority.medium, agent="codeur", body="b",
            depends_on=dependances[tid],
        )

    svc = AsyncMock()
    svc.get_ticket.side_effect = _ticket
    return svc


class _Pr:
    """State of PR #14 as GitHub would answer it; changes while the queue waits."""

    def __init__(self, etat: str) -> None:
        self.etat = etat
        self.lectures = 0

    async def lire(self, pr_number: int) -> str:
        self.lectures += 1
        return self.etat


async def _pr_ouverte_non_surveillee(result: PipelineResult) -> Livraison:
    # Phase 1 arrêtée PR ouverte : le watcher ne la suit pas (cas du 04/12).
    return Livraison(pr_number=14, arret="arrêt d'infrastructure après l'ouverture")


def _file(
    tmp_path: Path, ids: list[str], watcher: Any, etat_pr: Any, **kwargs: Any
) -> _File:
    return _File(
        ids,
        runner=MagicMock(),
        ticket_service=_tickets(_DEPENDANCES),
        project_context="ctx",
        agent_configs=[],
        pipeline_log_path=tmp_path / "memory" / "log.md",
        livrer=_pr_ouverte_non_surveillee,
        ci_watcher=watcher,
        etat_pr=etat_pr,
        **kwargs,
    )


@pytest.fixture
def relecture_rapide(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(issue_du_merge, "INTERVALLE_RELECTURE_S", 0.01)


async def _attendre_lectures(pr: _Pr, nombre: int) -> None:
    for _ in range(500):
        if pr.lectures >= nombre:
            return
        await asyncio.sleep(0.01)
    raise AssertionError("the queue never re-read the PR")


@pytest.mark.usefixtures("relecture_rapide")
async def test_dependent_waits_for_an_open_pr_and_starts_once_it_merges(
    tmp_path: Path,
) -> None:
    pr = _Pr("open")
    orch = _file(tmp_path, ["ticket-001", "ticket-002"], CIWatcher(), pr.lire, merge_without_ci=True)
    tache = asyncio.create_task(orch.run_queue("proj", ["ticket-001", "ticket-002"]))

    await _attendre_lectures(pr, 2)
    assert orch.departs == ["ticket-001"]

    pr.etat = "merged"
    results = await asyncio.wait_for(tache, timeout=5)

    assert orch.departs == ["ticket-001", "ticket-002"]
    assert len(results) == 2
    assert not any("sauté" in ligne for ligne in orch.lignes)


@pytest.mark.usefixtures("relecture_rapide")
async def test_dependents_skip_when_the_pr_fails_during_the_wait(tmp_path: Path) -> None:
    ids = ["ticket-001", "ticket-002", "ticket-003"]
    pr = _Pr("open")
    orch = _file(tmp_path, ids, CIWatcher(), pr.lire, merge_without_ci=True)
    tache = asyncio.create_task(orch.run_queue("proj", list(ids)))

    await _attendre_lectures(pr, 2)
    pr.etat = "closed"
    await asyncio.wait_for(tache, timeout=5)

    assert orch.departs == ["ticket-001"]
    assert "[proj] ticket-002 sauté : dépend de ticket-001, non mergé" in orch.lignes
    assert "[proj] ticket-003 sauté : dépend de ticket-002, sauté" in orch.lignes


@pytest.mark.usefixtures("relecture_rapide")
async def test_dependents_skip_once_the_merge_wait_times_out(tmp_path: Path) -> None:
    pr = _Pr("open")
    orch = _file(
        tmp_path, ["ticket-001", "ticket-002"], CIWatcher(), pr.lire,
        merge_without_ci=True, attente_merge_max_s=0.1,
    )

    await asyncio.wait_for(orch.run_queue("proj", ["ticket-001", "ticket-002"]), timeout=5)

    assert orch.departs == ["ticket-001"]
    assert any("délai d'attente du merge dépassé" in ligne for ligne in orch.lignes)
    assert "[proj] ticket-002 sauté : dépend de ticket-001, non mergé" in orch.lignes


async def test_a_ticket_without_dependent_triggers_no_wait(tmp_path: Path) -> None:
    watcher = MagicMock()
    watcher.attendre_merge = AsyncMock(return_value=False)
    orch = _File(
        ["ticket-001", "ticket-003"],
        runner=MagicMock(),
        ticket_service=_tickets({"ticket-001": [], "ticket-003": []}),
        project_context="ctx",
        agent_configs=[],
        pipeline_log_path=tmp_path / "memory" / "log.md",
        livrer=_pr_ouverte_non_surveillee,
        ci_watcher=watcher,
        etat_pr=_Pr("open").lire,
    )

    await orch.run_queue("proj", ["ticket-001", "ticket-003"])

    assert orch.departs == ["ticket-001", "ticket-003"]
    watcher.attendre_merge.assert_not_called()
