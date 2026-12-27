"""Tests for the `controle` run at the end of a queue — ticket-1137, ADR-101."""
import asyncio
import json
import subprocess
from pathlib import Path

import pytest

from tessera.models.ticket import TicketStatus
from tessera.services.agents.controleur import DemandeControle
from tessera.services.livraison.livraison_resultat import Livraison
from tessera.services.noyau.event_hub import EventHub
from tessera.services.noyau.pipeline_events import PipelineResult
from tessera.services.pipeline.juge_controle import Juge
from tessera.services.pipeline.run_controle import TYPE_CONTROLE, apres_la_file, attendre_les_pr, lancer_controle, tickets_livres
from tessera.services.pipeline.run_registry import RunAlreadyInProgress, RunRegistry
from tessera.services.verdicts.verdict_controle import VerdictControle
from tessera.services.verification.controle_apres_file import ControleApresFile
from tessera.services.verification.controle_mecanique import Banc, IssueMecanique

_DECLARATION = {
    "mode": "observe",
    "demarrage": {"commande": "serve --port {port}"},
    "donnees": {"creation": "creer {dossier_donnees}"},
}


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def projet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A clone whose `origin/develop` carries a declaration ; worktrees under tmp."""
    origine, depot = tmp_path / "origine.git", tmp_path / "depot"
    _git(tmp_path, "init", "--bare", "-b", "develop", str(origine))
    _git(tmp_path, "clone", str(origine), str(depot))
    _git(depot, "config", "user.email", "test@example.com")
    _git(depot, "config", "user.name", "Test")
    depot.joinpath("agents.json").write_text(json.dumps({"pipeline": {"controle_apres_file": _DECLARATION}}))
    _git(depot, "add", "agents.json")
    _git(depot, "commit", "-m", "init")
    _git(depot, "push", "origin", "HEAD:develop")
    depot.joinpath(".env").write_text("DATABASE_URL=sqlite:///vraie.db")
    monkeypatch.setattr("tessera.config.settings.ide_worktrees_dir", tmp_path / "worktrees")
    monkeypatch.setattr("tessera.config.settings.agent_user", None)
    return depot


async def test_the_check_holds_the_project_lock_and_names_itself(projet: Path) -> None:
    registre = RunRegistry()
    entre, libere = asyncio.Event(), asyncio.Event()

    async def mecanique(config: ControleApresFile, banc: Banc) -> IssueMecanique:
        entre.set()
        await libere.wait()
        return IssueMecanique()

    tache = asyncio.create_task(lancer_controle("p", projet, "f1", registry=registre, mecanique=mecanique))
    await entre.wait()
    run = registre.run_du_projet("p")
    assert run is not None and run.mode == TYPE_CONTROLE
    with pytest.raises(RunAlreadyInProgress, match="controle-f1"):
        registre.ouvrir("p", "ticket-2")
    libere.set()
    assert await tache == IssueMecanique()
    assert registre.run_du_projet("p") is None


async def test_the_worktree_sits_on_origin_develop_without_env(projet: Path, tmp_path: Path) -> None:
    vus: list[Banc] = []

    async def mecanique(config: ControleApresFile, banc: Banc) -> IssueMecanique:
        vus.append(banc)
        assert _git(banc.cwd, "rev-parse", "HEAD") == _git(projet, "rev-parse", "origin/develop")
        assert not (banc.cwd / ".env").exists()
        assert banc.cwd.is_relative_to(tmp_path / "worktrees" / "p" / "controle-f1")
        return IssueMecanique()

    await lancer_controle("p", projet, "f1", registry=RunRegistry(), mecanique=mecanique)
    assert len(vus) == 1
    assert not (tmp_path / "worktrees" / "p" / "controle-f1").exists()


async def test_no_declaration_takes_no_lock(tmp_path: Path) -> None:
    async def mecanique(config: ControleApresFile, banc: Banc) -> IssueMecanique:
        raise AssertionError("rien ne doit tourner")

    assert await lancer_controle("p", tmp_path, "f1", registry=RunRegistry(), mecanique=mecanique) is None


def _resultat(ticket: str, approved: bool, livraison: Livraison | None) -> PipelineResult:
    return PipelineResult(
        ticket_id=ticket, final_status=TicketStatus.done, rounds=1, approved=approved, livraison=livraison,
    )


def test_only_approved_and_delivered_tickets_count() -> None:
    resultats = [
        _resultat("t1", True, Livraison(merged=True)),
        _resultat("t2", True, Livraison(pr_number=4)),
        _resultat("t3", False, Livraison(pr_number=5)),
        _resultat("t4", True, None),
    ]
    assert tickets_livres(resultats) == ("t1", "t2")


async def test_a_queue_without_delivered_ticket_triggers_nothing(projet: Path) -> None:
    assert await apres_la_file("p", "f1", [_resultat("t1", False, None)], None, projet) is None


class _Surveillance:
    def __init__(self, tours: int) -> None:
        self.tours = tours

    def en_attente(self, project_id: str) -> tuple[str, ...]:
        self.tours -= 1
        return ("t1",) if self.tours >= 0 else ()


async def test_waits_until_the_queue_prs_are_merged_or_blocked() -> None:
    assert await attendre_les_pr(_Surveillance(2), "p", ("t1",), attente_max_s=5, pause_s=0)
    assert not await attendre_les_pr(_Surveillance(10**6), "p", ("t1",), attente_max_s=0.05, pause_s=0.01)
    assert await attendre_les_pr(_Surveillance(10**6), "p", ("autre",), attente_max_s=0, pause_s=0)


async def test_waits_for_the_queue_to_release_the_project() -> None:
    registre = RunRegistry()
    run = registre.ouvrir("p", "ticket-1")
    assert not await attendre_les_pr(None, "p", ("t1",), attente_max_s=0.05, pause_s=0.01, registry=registre)
    registre.fermer(run.run_id)
    assert await attendre_les_pr(None, "p", ("t1",), attente_max_s=0, pause_s=0, registry=registre)


def _juge_qui_ecrit(relatif: str, verdict: str = "OK") -> Juge:
    async def juge(demande: DemandeControle, budget: float, duree_s: float) -> VerdictControle:
        cible = demande.cwd / relatif
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_text("fiche", encoding="utf-8")
        return VerdictControle(verdict=verdict)

    return juge


async def _mecanique_qui_juge(config: ControleApresFile, banc: Banc) -> IssueMecanique:
    assert banc.pendant is not None
    await banc.pendant("http://127.0.0.1:1", ())
    return IssueMecanique()


@pytest.mark.parametrize("relatif, statut, verdict", [
    ("tickets/todo/ticket-9-fix.md", "termine", "OK"),
    ("backend/app.py", "blocked", "NON_JUGE"),
])
async def test_the_controller_writes_only_its_perimeter_and_the_end_is_published(
    projet: Path, relatif: str, statut: str, verdict: str,
) -> None:
    hub = EventHub()
    abonnement = hub.subscribe()
    await lancer_controle(
        "p", projet, "f1", registry=RunRegistry(), mecanique=_mecanique_qui_juge,
        tickets=["ticket-1"], juge=_juge_qui_ecrit(relatif), hub=hub,
    )
    fin = await abonnement.recevoir()
    assert fin.data["statut"] == statut and fin.data["verdict"] == verdict
    assert (projet / fin.data["rapport"]).is_file()
    assert (projet / relatif).exists() == (statut == "termine")
