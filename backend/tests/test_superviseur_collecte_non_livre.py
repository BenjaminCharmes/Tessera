"""The approved tickets left undelivered are reported to « À toi » — ticket-1146 (ADR-080, ADR-103)."""
import json
from pathlib import Path

import aiosqlite
import pytest

from tessera.models.superviseur_config import ConfigSuperviseur
from tessera.services.noyau.database import init_db
from tessera.services.noyau.event_hub import EventHub
from tessera.services.noyau.pipeline_events import EventType
from tessera.services.pipeline.run_registry import RunRegistry
from tessera.services.supervision import superviseur_collecte_livraison
from tessera.services.supervision.intervention import Resultat
from tessera.services.supervision.superviseur_actions import Action, Decision
from tessera.services.supervision.superviseur_boucle import SuperviseurBoucle
from tessera.services.supervision.superviseur_boucle_etat import EtatIdempotence
from tessera.services.supervision.superviseur_boucle_ports import Candidat, ProjetSupervise
from tessera.services.supervision.superviseur_collecte_non_livre import (
    BRANCHE_INCONNUE,
    RunNonLivre,
    SourcesNonLivre,
    candidats_non_livres,
    raison_de,
    runs_non_livres,
)

ARRET = "Tests rouges après rebase sur main : rien n'est poussé."
BRANCHE = "ticket-41-add-export"
_RUN = (
    "INSERT INTO pipeline_runs (id, project_id, ticket_id, started_at, finished_at, approved, final_status,"
    " arret, mode, parent_run_id, pushed_sha) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_EVENEMENT = "INSERT INTO agent_events (run_id, type, data_json, ts, ticket_id) VALUES (?, ?, ?, ?, ?)"
FIN = "2026-12-28T02:00:00"


async def _inserer(db_path: Path, requete: str, valeurs: tuple[object, ...]) -> None:
    async with aiosqlite.connect(db_path) as db:
        await db.execute(requete, valeurs)
        await db.commit()


async def _base(
    tmp_path: Path, *, approved: int = 1, pushed: str | None = None, file_finie: str | None = FIN
) -> Path:
    """A queue `q1` holding one ticket run `t1`, its branch recorded under the queue."""
    db_path = tmp_path / "ide.db"
    await init_db(db_path)
    await _inserer(db_path, _RUN, ("q1", "demo", "", "2026-12-28T01:00:00", file_finie, 0, "done", None, "queue", None, None))
    statut = "blocked"
    await _inserer(db_path, _RUN, ("t1", "demo", "ticket-41", "2026-12-28T01:01:00", FIN, approved, statut, ARRET, "single", "q1", pushed))
    donnees = json.dumps({"branch": BRANCHE})
    await _inserer(db_path, _EVENEMENT, ("q1", EventType.BRANCH_CREATED.value, donnees, "2026-12-28T01:01:01", "ticket-41"))
    return db_path


def _sources(runs: list[RunNonLivre], a_faire: set[str]) -> SourcesNonLivre:
    async def lire_runs() -> list[RunNonLivre]:
        return runs

    async def lire_a_faire() -> set[str]:
        return a_faire

    return SourcesNonLivre(lire_runs, lire_a_faire)


async def _candidats(db_path: Path, a_faire: set[str]) -> list[Candidat]:
    runs = await runs_non_livres(db_path, "demo")
    return await candidats_non_livres("demo", _sources(runs, a_faire))


async def test_an_approved_blocked_unpushed_run_of_a_finished_queue_is_offered(tmp_path: Path) -> None:
    db_path = await _base(tmp_path)

    candidats = await _candidats(db_path, {"ticket-41"})

    assert [(c.action, c.cible, c.sha, c.sans_modele) for c in candidats] == [
        (Action.SIGNALER_NON_LIVRE, f"ticket-41 branche {BRANCHE}", "t1", True)
    ]


async def test_a_run_alone_counts_as_a_finished_queue(tmp_path: Path) -> None:
    db_path = tmp_path / "ide.db"
    await init_db(db_path)
    await _inserer(db_path, _RUN, ("s1", "demo", "ticket-42", "2026-12-28T01:00:00", FIN, 1, "blocked", ARRET, "single", None, None))

    runs = await runs_non_livres(db_path, "demo")

    assert runs == [RunNonLivre("s1", "ticket-42", BRANCHE_INCONNUE, ARRET)]


@pytest.mark.parametrize(
    ("approved", "pushed", "file_finie"),
    [(0, None, FIN), (1, "abc123", FIN), (1, None, None)],
    ids=["not-approved", "pr-exists", "queue-still-running"],
)
async def test_nothing_is_offered_outside_the_case(
    tmp_path: Path, approved: int, pushed: str | None, file_finie: str | None
) -> None:
    db_path = await _base(tmp_path, approved=approved, pushed=pushed, file_finie=file_finie)

    assert await _candidats(db_path, {"ticket-41"}) == []


async def test_a_ticket_whose_card_is_done_is_not_offered(tmp_path: Path) -> None:
    db_path = await _base(tmp_path)

    assert await _candidats(db_path, set()) == []


async def test_a_later_run_of_the_ticket_replaces_the_undelivered_one(tmp_path: Path) -> None:
    db_path = await _base(tmp_path)
    await _inserer(db_path, _RUN, ("t2", "demo", "ticket-41", "2026-12-28T03:00:00", FIN, 1, "done", None, "single", None, "def456"))

    assert await _candidats(db_path, {"ticket-41"}) == []


class _Journal:
    def __init__(self) -> None:
        self.appels: list[tuple[str, list[Decision]]] = []

    async def __call__(self, project_id: str, decisions: list[Decision]) -> Resultat | None:
        self.appels.append((project_id, decisions))
        return None


async def test_the_same_run_is_reported_once_as_a_toi_and_nothing_is_delivered(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_path = await _base(tmp_path)
    interdits: list[str] = []

    def refuser(nom: str) -> object:
        async def appel(*_args: object, **_kwargs: object) -> None:
            interdits.append(nom)
        return appel

    # Ni livraison, ni push, ni `gh` : le module de collecte n'a rien d'autre à appeler.
    monkeypatch.setattr(superviseur_collecte_livraison, "candidats_pr", refuser("candidats_pr"))
    monkeypatch.setattr(superviseur_collecte_livraison, "prs_a_reprendre", refuser("prs_a_reprendre"))
    monkeypatch.setattr("tessera.services.pipeline.pipeline_livraison.livrer_le_resultat", refuser("livrer"))
    monkeypatch.setattr("asyncio.create_subprocess_exec", refuser("subprocess"))

    async def collecter(project_id: str, _path: Path) -> list[Candidat]:
        return await _candidats(db_path, {"ticket-41"})

    async def depense() -> float:
        return 0.0

    journal = _Journal()
    projets = [ProjetSupervise("demo", tmp_path, ConfigSuperviseur())]
    etat = EtatIdempotence(tmp_path / "cles.json")
    boucle = SuperviseurBoucle(RunRegistry(), EventHub(), lambda: projets, collecter, depense, etat, journaliser=journal)

    premiere = await boucle.passe()
    seconde = await boucle.passe()

    assert seconde == []
    [decision] = premiere
    assert decision.action is Action.SIGNALER_NON_LIVRE and decision.verdict == "a_toi"
    assert "ticket-41" in decision.cible and BRANCHE in decision.cible
    assert BRANCHE in decision.raison and ARRET[:30] in decision.raison
    assert journal.appels == [("demo", [decision])]
    assert interdits == []


async def test_the_collector_reads_the_undelivered_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_path = await _base(tmp_path)
    projet = tmp_path / "demo"
    (projet / "tickets" / "todo").mkdir(parents=True)
    fiche = "---\nid: ticket-41\ntitle: \"Add export\"\ntype: feat\nstatus: todo\npriority: medium\nagent: codeur\n---\n\nCorps.\n"
    (projet / "tickets" / "todo" / "ticket-41-add-export.md").write_text(fiche, encoding="utf-8")

    async def rien(_project_id: str, _path: Path) -> list[Candidat]:
        return []

    monkeypatch.setattr(superviseur_collecte_livraison, "collecter", rien)
    monkeypatch.setattr(superviseur_collecte_livraison.settings, "ide_db_path", db_path)

    candidats = await superviseur_collecte_livraison.Collecteur()("demo", projet)

    assert [(c.action, c.sha) for c in candidats] == [(Action.SIGNALER_NON_LIVRE, "t1")]


def test_the_reason_masks_a_secret_carried_by_the_stop() -> None:
    jeton = "gh" + "p_" + "a" * 36
    run = RunNonLivre("t1", "ticket-41", BRANCHE, f"push failed: token {jeton} — fatal: 403")

    raison = raison_de(run)

    assert jeton not in raison
    assert "fatal: 403" in raison and BRANCHE in raison
