"""Documentation after every approved run, on its branch — ticket-198.

La documentation ne se mettait à jour qu'à la fin d'une file ou d'un run
autonome — jamais après un run simple — et restait sur le disque sans commit :
le run suivant refusait l'arbre sale. Et pour le projet bootstrap, elle
cherchait `README.md` sous `projects/ide-core/`.
"""
import subprocess
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from tessera.models.agent import AgentResult, AgentRole
from tessera.models.ticket import TicketStatus
from tessera.services.documentation.documentation import DocumentationService, ResultatDocumentation
from tessera.services.git_workspace import GitWorkspaceService
from tessera.services.git_workspace.remise import chemins_modifies_depuis_racine
from tessera.services.noyau.pipeline_events import EventType, OrchestratorEvent, PipelineResult
from tessera.services.pipeline.pipeline_documentation import documenter_le_run
from tests.matiere_factice import matiere_factice
from tests.test_orchestrator import _FakeGit, _make_agent_result, _make_orchestrator, _make_ticket, _make_ticket_service_for, _noop
from tests.test_providers_base import FakeProvider


def _runner(approuve: bool = True) -> Any:
    async def fake_run(**kwargs: Any) -> AgentResult:
        role = kwargs["role"]
        verdict = "APPROVED" if approuve else "CHANGES_REQUESTED: non"
        return _make_agent_result(verdict if role == AgentRole.reviewer else "code", role)

    runner = MagicMock()
    runner.run = fake_run
    return runner


def _documenteur(fichiers: list[str]) -> AsyncMock:
    return AsyncMock(return_value=ResultatDocumentation(fichiers, [], ["ticket-001"]))


async def test_un_run_simple_approuve_documente_une_fois(tmp_path: Path) -> None:
    documenter = _documenteur(["README.md"])
    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=_FakeGit())
    orc._documenter = documenter
    await orc.run_pipeline("proj", "ticket-001", _noop)
    documenter.assert_awaited_once()


async def test_un_run_non_approuve_ne_documente_pas(tmp_path: Path) -> None:
    documenter = _documenteur(["README.md"])
    orc = _make_orchestrator(tmp_path, runner=_runner(approuve=False), max_review_rounds=1)
    orc._documenter = documenter
    await orc.run_pipeline("proj", "ticket-001", _noop)
    documenter.assert_not_awaited()


async def test_la_documentation_est_commitee_sur_la_branche_du_run(tmp_path: Path) -> None:
    # À la fin d'une file, elle restait sur le disque : arbre sale, run
    # suivant refusé (ADR-018). Sur la branche, elle part dans la PR.
    git = _FakeGit()
    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=git)
    orc._documenter = _documenteur(["README.md", "docs/architecture.md"])
    await orc.run_pipeline("proj", "ticket-001", _noop)
    assert any(m.startswith("docs: update documentation for ticket-001") for m in git.commits)
    # Le commit du travail vient avant celui de la documentation.
    assert git.commits[0].startswith("feat: ticket-001")


async def test_rien_a_documenter_ne_commite_rien(tmp_path: Path) -> None:
    git = _FakeGit()
    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=git)
    orc._documenter = _documenteur([])
    await orc.run_pipeline("proj", "ticket-001", _noop)
    assert not any(m.startswith("docs:") for m in git.commits)


async def test_doc_updated_porte_les_fichiers_et_les_refus(tmp_path: Path) -> None:
    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=_FakeGit())
    orc._documenter = AsyncMock(
        return_value=ResultatDocumentation(["README.md"], ["doc-fonctionnelle : ancien absent"], ["ticket-001"])
    )
    events: list[OrchestratorEvent] = []

    async def capture(ev: OrchestratorEvent) -> None:
        events.append(ev)

    await orc.run_pipeline("proj", "ticket-001", capture)
    [doc] = [e for e in events if e.type is EventType.DOC_UPDATED]
    assert doc.data["fichiers"] == ["README.md"]
    assert doc.data["refus"] == ["doc-fonctionnelle : ancien absent"]


async def test_une_documentation_qui_leve_ne_change_pas_le_resultat(tmp_path: Path) -> None:
    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=_FakeGit())
    orc._documenter = AsyncMock(side_effect=RuntimeError("Ollama absent"))
    result = await orc.run_pipeline("proj", "ticket-001", _noop)
    assert result.approved is True
    assert result.final_status == TicketStatus.done


async def test_documentation_failed_event_emis_quand_le_provider_leve(tmp_path: Path) -> None:
    """Un provider qui lève émet documentation_failed avec la cause, sans bloquer le run."""
    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=_FakeGit())
    orc._documenter = AsyncMock(side_effect=RuntimeError("Ollama absent"))
    events: list[OrchestratorEvent] = []

    async def capture(ev: OrchestratorEvent) -> None:
        events.append(ev)

    result = await orc.run_pipeline("proj", "ticket-001", capture)

    assert result.approved is True
    failed = [e for e in events if e.type is EventType.DOCUMENTATION_FAILED]
    assert len(failed) == 1
    assert "Ollama absent" in str(failed[0].data.get("error", ""))


async def test_doc_updated_emis_avec_tronque_vrai_meme_sans_fichier_modifie(
    tmp_path: Path,
) -> None:
    """15 tickets à documenter → DOC_UPDATED est émis avec tronque=True même si aucun fichier changé."""
    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=_FakeGit())
    orc._documenter = AsyncMock(
        return_value=ResultatDocumentation([], [], ["ticket-006", "ticket-007"], tronque=True)
    )
    events: list[OrchestratorEvent] = []

    async def capture(ev: OrchestratorEvent) -> None:
        events.append(ev)

    await orc.run_pipeline("proj", "ticket-001", capture)

    doc_events = [e for e in events if e.type is EventType.DOC_UPDATED]
    assert len(doc_events) == 1
    assert doc_events[0].data["tronque"] is True


# ------------------------------------------------------------------
# Tests d'intégration : service réel + orchestrateur
# Les deux tests suivants exercent le chemin complet sans mock du service,
# pour vérifier que les comportements demandés traversent réellement le code.
# ------------------------------------------------------------------


def _init_projet(tmp_path: Path, n_tickets: int) -> tuple[Path, Path]:
    """Crée les tickets et les prompts ; retourne (project_path, prompts_dir)."""
    done = tmp_path / "tickets" / "done"
    done.mkdir(parents=True)
    for n in range(1, n_tickets + 1):
        (done / f"ticket-{n:03d}-slug.md").write_text(
            f'---\ntitle: "T{n}"\ntype: feat\nstatus: done\n---\n# ticket-{n:03d}\n',
            encoding="utf-8",
        )
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    for role in ("doc-technique", "doc-fonctionnelle"):
        (prompts / f"{role}.md").write_text(f"prompt {role}", encoding="utf-8")
    return tmp_path, prompts


def _avec_marqueur_vide(project_path: Path) -> None:
    """Marqueur vide : le service traitera les tickets au lieu d'initialiser."""
    (project_path / "memory").mkdir(parents=True, exist_ok=True)
    (project_path / "memory" / "documentation.json").write_text(
        '{"documentes": []}', encoding="utf-8"
    )


async def test_integration_quinze_tickets_tronque_event(tmp_path: Path) -> None:
    """Service réel + 15 tickets → DOC_UPDATED avec tronque=True émis par l'orchestrateur.

    Vérifie le chemin complet : DocumentationService tronque à _PLAFOND,
    et l'orchestrateur émet l'événement même sans fichier doc modifié.
    """
    from tessera.services.documentation.documentation import _PLAFOND, DocumentationService

    project_path, prompts = _init_projet(tmp_path, _PLAFOND + 5)  # 15 tickets
    _avec_marqueur_vide(project_path)

    svc = DocumentationService(
        FakeProvider(content='{"editions": []}'), prompts, matiere=matiere_factice()
    )

    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=_FakeGit())
    orc._documenter = lambda: svc.mettre_a_jour(project_path)

    events: list[OrchestratorEvent] = []

    async def capture(ev: OrchestratorEvent) -> None:
        events.append(ev)

    await orc.run_pipeline("proj", "ticket-001", capture)

    doc_events = [e for e in events if e.type is EventType.DOC_UPDATED]
    assert len(doc_events) == 1
    assert doc_events[0].data["tronque"] is True
    assert len(doc_events[0].data["tickets"]) == _PLAFOND


async def test_integration_tickets_sans_diff_listes_dans_l_evenement_et_le_journal(
    tmp_path: Path,
) -> None:
    """Un ticket sans diff retrouvable : une ligne de journal, et l'événement le liste."""
    project_path, prompts = _init_projet(tmp_path, 3)
    _avec_marqueur_vide(project_path)
    provider = FakeProvider(content='{"editions": []}')
    svc = DocumentationService(
        provider, prompts, matiere=matiere_factice(sans_diff=("ticket-002",))
    )
    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=_FakeGit())
    orc._documenter = lambda: svc.mettre_a_jour(project_path)
    lignes: list[str] = []
    orc._log = lignes.append  # type: ignore[method-assign]
    events: list[OrchestratorEvent] = []

    async def capture(ev: OrchestratorEvent) -> None:
        events.append(ev)

    await orc.run_pipeline("proj", "ticket-001", capture)

    doc_events = [e for e in events if e.type is EventType.DOC_UPDATED]
    assert len(doc_events) == 1
    assert doc_events[0].data["ecartes"] == ["ticket-002"]
    assert doc_events[0].data["tickets"] == ["ticket-001", "ticket-003"]
    journal = [ln for ln in lignes if "pas de diff retrouvable, non documenté" in ln]
    assert len(journal) == 1
    assert "ticket-002" in journal[0]


async def test_un_fichier_reduit_a_ses_titres_est_ecrit_dans_le_journal(tmp_path: Path) -> None:
    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=_FakeGit())
    orc._documenter = AsyncMock(
        return_value=ResultatDocumentation(
            [], [], ["ticket-001"], reduits=["docs/x.md (250000 caractères)"]
        )
    )
    lignes: list[str] = []
    orc._log = lignes.append  # type: ignore[method-assign]

    await orc.run_pipeline("proj", "ticket-001", _noop)

    journal = [ln for ln in lignes if "fichier donné par ses titres" in ln]
    assert journal == [
        "documentation : fichier donné par ses titres, sections à la demande : docs/x.md (250000 caractères)"
    ]
    assert not any("trop longue" in ln for ln in lignes)


async def test_integration_provider_qui_leve_emet_documentation_failed(tmp_path: Path) -> None:
    """Service réel avec provider défaillant → DOCUMENTATION_FAILED émis, run toujours approuvé.

    Vérifie que l'exception levée par provider.complete() remonte hors du
    service, est attrapée par documenter_le_run, et produit l'événement attendu.
    """
    from tessera.services.documentation.documentation import DocumentationService
    from tessera.services.providers.base import ProviderResult

    class _RaisingProvider:
        name = "raising"

        async def complete(self, *, system: str, user: str, model: str, max_tokens: int, **_: object) -> ProviderResult:
            raise RuntimeError("modèle indisponible")

        async def stream(self, **_: object) -> ProviderResult:  # type: ignore[override]
            raise RuntimeError("modèle indisponible")

    project_path, prompts = _init_projet(tmp_path, 1)
    _avec_marqueur_vide(project_path)

    svc = DocumentationService(
        _RaisingProvider(), prompts, matiere=matiere_factice()  # type: ignore[arg-type]
    )

    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=_FakeGit())
    orc._documenter = lambda: svc.mettre_a_jour(project_path)

    events: list[OrchestratorEvent] = []

    async def capture(ev: OrchestratorEvent) -> None:
        events.append(ev)

    result = await orc.run_pipeline("proj", "ticket-001", capture)

    assert result.approved is True
    failed = [e for e in events if e.type is EventType.DOCUMENTATION_FAILED]
    assert len(failed) == 1
    assert "indisponible" in str(failed[0].data.get("error", ""))


async def test_le_marqueur_seul_est_commite_quand_marqueur_ecrit(tmp_path: Path) -> None:
    """Sans fichier doc modifié mais marqueur_ecrit=True, un commit docs est créé."""
    git = _FakeGit()
    orc = _make_orchestrator(tmp_path, runner=_runner(), git_workspace=git)
    # Simule l'initialisation du marqueur : aucun fichier doc, mais marqueur écrit
    orc._documenter = AsyncMock(
        return_value=ResultatDocumentation([], [], [], marqueur_ecrit=True)
    )
    await orc.run_pipeline("proj", "ticket-001", _noop)
    assert any(m.startswith("docs: update documentation for ticket-001") for m in git.commits)


async def test_une_file_documente_apres_chaque_ticket_approuve_et_plus_a_sa_fin(
    tmp_path: Path,
) -> None:
    tickets = [_make_ticket(id=f"ticket-00{i}") for i in (1, 2, 3)]
    documenter = _documenteur(["README.md"])
    orc = _make_orchestrator(
        tmp_path, runner=_runner(), git_workspace=_FakeGit(),
        ticket_service=_make_ticket_service_for(tickets),
    )
    orc._documenter = documenter
    await orc.run_queue("proj", [t.id for t in tickets])
    assert documenter.await_count == 3


async def test_en_git_root_ancestor_les_editions_visent_la_racine_du_depot(tmp_path: Path) -> None:
    depot = tmp_path / "depot"
    projet = depot / "projects" / "ide-core"
    (projet / "tickets" / "done").mkdir(parents=True)
    (projet / "tickets" / "done" / "ticket-001-x.md").write_text(
        "---\nid: ticket-001\ntitle: \"x\"\ntype: feat\nstatus: done\n---\n# x\n", encoding="utf-8"
    )
    (depot / "README.md").write_text("# Tessera\n\nAncien texte.\n", encoding="utf-8")
    # Un projet sans marqueur ne rattrape plus rien (ticket-213) : on en pose un.
    (projet / "memory").mkdir()
    (projet / "memory" / "documentation.json").write_text('{"dernier_ticket": "ticket-000"}', encoding="utf-8")
    prompts = tmp_path / "prompts"
    prompts.mkdir()
    for role in ("doc-technique", "doc-fonctionnelle"):
        (prompts / f"{role}.md").write_text("doc", encoding="utf-8")
    edition = '{"editions": [{"fichier": "README.md", "ancien": "Ancien texte.", "nouveau": "Nouveau texte.", "preuve": [{"fichier": "src/ticket-001.py", "extrait": "code de ticket-001"}]}]}'
    svc = DocumentationService(FakeProvider(content=edition), prompts, matiere=matiere_factice())

    resultat = await svc.mettre_a_jour(projet, racine_doc=depot)

    assert resultat.fichiers_modifies
    assert "Nouveau texte." in (depot / "README.md").read_text(encoding="utf-8")
    assert not (projet / "README.md").exists()


# ------------------------------------------------------------------
# Un lot en échec remet ce qu'il avait écrit — ticket-1141.
# Le 27/12, un lot coupé par `duree_max` a laissé deux fichiers de doc
# modifiés : la livraison n'a pas pu se rebaser. Ici, un vrai dépôt.
# ------------------------------------------------------------------

_ORIGINAUX = {"README.md": "# projet\n", "docs/a.md": "# A\n", "docs/b.md": "# B\n"}


def _sh(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", *args], cwd=cwd, capture_output=True, encoding="utf-8", check=True
    )
    return proc.stdout.strip()


@pytest.fixture
def depot(tmp_path: Path) -> Path:
    racine = tmp_path / "projet"
    (racine / "docs").mkdir(parents=True)
    _sh(racine, "init", "-q")
    _sh(racine, "config", "user.email", "test@tessera.local")
    _sh(racine, "config", "user.name", "Tessera test")
    _sh(racine, "config", "core.autocrlf", "false")
    for chemin, contenu in _ORIGINAUX.items():
        (racine / chemin).write_text(contenu, encoding="utf-8")
    _sh(racine, "add", "-A")
    _sh(racine, "commit", "-q", "-m", "init")
    return racine


def _lot_qui_leve(
    depot: Path, chemins: list[str], stager: bool = False
) -> Callable[[], Awaitable[ResultatDocumentation]]:
    """A documenter that edits tracked files, then dies like `duree_max`."""

    async def documenter() -> ResultatDocumentation:
        for chemin in chemins:
            (depot / chemin).write_text("édition à moitié faite\n", encoding="utf-8")
        if stager:
            _sh(depot, "add", *chemins)
        raise TimeoutError("durée maximale dépassée (900 s)")

    return documenter


async def _lancer(
    tmp_path: Path, depot: Path, documenter: Callable[[], Awaitable[ResultatDocumentation]]
) -> tuple[GitWorkspaceService, list[OrchestratorEvent]]:
    git = GitWorkspaceService(depot)
    await git.create_branch("ticket-1141", "essai")
    orc = _make_orchestrator(tmp_path, git_workspace=git, project_path=depot)
    orc._documenter = documenter
    orc._log = lambda _ligne: None  # type: ignore[method-assign]
    evenements: list[OrchestratorEvent] = []

    async def capter(ev: OrchestratorEvent) -> None:
        evenements.append(ev)

    resultat = PipelineResult(
        ticket_id="ticket-1141", final_status=TicketStatus.in_review, rounds=1,
        approved=True, branch="ticket-1141-essai",
    )
    await documenter_le_run(orc, resultat, capter)
    return git, evenements


async def test_a_failed_lot_puts_back_the_tracked_files_it_modified(
    tmp_path: Path, depot: Path
) -> None:
    git, _ = await _lancer(tmp_path, depot, _lot_qui_leve(depot, ["docs/a.md"]))
    assert await git.is_clean() is True
    assert (depot / "docs/a.md").read_text(encoding="utf-8") == _ORIGINAUX["docs/a.md"]


async def test_a_file_modified_before_the_failed_lot_keeps_its_change(
    tmp_path: Path, depot: Path
) -> None:
    (depot / "README.md").write_text("# projet\n\nmodifié par l'utilisateur\n", encoding="utf-8")
    await _lancer(tmp_path, depot, _lot_qui_leve(depot, ["docs/a.md"]))
    assert (depot / "README.md").read_text(encoding="utf-8").endswith("modifié par l'utilisateur\n")
    assert (depot / "docs/a.md").read_text(encoding="utf-8") == _ORIGINAUX["docs/a.md"]
    assert _sh(depot, "status", "--porcelain", "--untracked-files=no") == "M README.md"


async def test_documentation_failed_carries_the_number_of_files_put_back(
    tmp_path: Path, depot: Path
) -> None:
    _, evenements = await _lancer(
        tmp_path, depot, _lot_qui_leve(depot, ["docs/a.md", "docs/b.md"], stager=True)
    )
    [echec] = [e for e in evenements if e.type is EventType.DOCUMENTATION_FAILED]
    assert echec.data["fichiers_remis"] == 2
    assert "durée maximale" in echec.data["error"]
    assert _sh(depot, "status", "--porcelain", "--untracked-files=no") == ""


async def test_a_successful_lot_is_committed_and_nothing_is_put_back(
    tmp_path: Path, depot: Path
) -> None:
    async def documenter() -> ResultatDocumentation:
        (depot / "docs/a.md").write_text("# A\n\nDocumenté.\n", encoding="utf-8")
        return ResultatDocumentation(["docs/a.md"], [], ["ticket-1141"])

    git, evenements = await _lancer(tmp_path, depot, documenter)
    assert await git.is_clean() is True
    assert "Documenté." in _sh(depot, "show", "HEAD:docs/a.md")
    assert _sh(depot, "log", "-1", "--format=%s").startswith(
        "docs: update documentation for ticket-1141"
    )
    assert not [e for e in evenements if e.type is EventType.DOCUMENTATION_FAILED]


async def test_under_git_root_ancestor_the_failed_lot_puts_back_root_files(tmp_path: Path) -> None:
    # Le lot écrit à la racine du dépôt ; `git` tourne depuis `projects/p/`.
    # Un fichier de même nom dans le projet, modifié avant le lot, ne bouge pas.
    racine = tmp_path / "depot"
    projet = racine / "projects" / "p"
    (projet / "docs").mkdir(parents=True)
    (racine / "docs").mkdir()
    _sh(racine, "init", "-q")
    _sh(racine, "config", "user.email", "test@tessera.local")
    _sh(racine, "config", "user.name", "Tessera test")
    _sh(racine, "config", "core.autocrlf", "false")
    (projet / "agents.json").write_text('{"git_root": "ancestor"}\n', encoding="utf-8")
    for dossier in (racine, projet):
        (dossier / "docs" / "architecture.md").write_text("# Archi\n", encoding="utf-8")
    (racine / "README.md").write_text("# Tessera\n", encoding="utf-8")
    _sh(racine, "add", "-A")
    _sh(racine, "commit", "-q", "-m", "init")
    (projet / "docs" / "architecture.md").write_text("# Archi\n\nà moi\n", encoding="utf-8")

    async def documenter() -> ResultatDocumentation:
        for chemin in ("README.md", "docs/architecture.md"):
            (racine / chemin).write_text("à moitié\n", encoding="utf-8")
        raise TimeoutError("durée maximale dépassée (900 s)")

    orc = _make_orchestrator(tmp_path, git_workspace=GitWorkspaceService(projet), project_path=projet)
    orc._documenter = documenter
    orc._log = lambda _ligne: None  # type: ignore[method-assign]
    evenements: list[OrchestratorEvent] = []

    async def capter(ev: OrchestratorEvent) -> None:
        evenements.append(ev)

    resultat = PipelineResult(
        ticket_id="ticket-1141", final_status=TicketStatus.in_review, rounds=1, approved=True,
    )
    await documenter_le_run(orc, resultat, capter)

    [echec] = [e for e in evenements if e.type is EventType.DOCUMENTATION_FAILED]
    assert echec.data["fichiers_remis"] == 2
    assert (racine / "README.md").read_text(encoding="utf-8") == "# Tessera\n"
    assert (racine / "docs" / "architecture.md").read_text(encoding="utf-8") == "# Archi\n"
    assert _sh(racine, "status", "--porcelain", "--untracked-files=no") == (
        "M projects/p/docs/architecture.md"
    )


def test_root_relative_paths_are_read_from_porcelain_z() -> None:
    sortie = "\0".join(
        [" M docs/a b.md", "R  docs/neuf.md", "docs/ancien.md",
         " M projects/p/memory/pipeline-log.md", "M  projects/p/src/x.py", ""]
    )
    assert chemins_modifies_depuis_racine(sortie, "projects/p/") == [
        "docs/a b.md", "docs/neuf.md", "projects/p/src/x.py",
    ]


async def test_restaurer_chemins_only_touches_the_given_paths(depot: Path) -> None:
    git = GitWorkspaceService(depot)
    for chemin in ("docs/a.md", "docs/b.md", "README.md"):
        (depot / chemin).write_text("changé\n", encoding="utf-8")
    _sh(depot, "add", "docs/b.md")
    await git.restaurer_chemins(["docs/a.md", "docs/b.md"])
    assert (depot / "docs/a.md").read_text(encoding="utf-8") == _ORIGINAUX["docs/a.md"]
    assert (depot / "docs/b.md").read_text(encoding="utf-8") == _ORIGINAUX["docs/b.md"]
    assert (depot / "README.md").read_text(encoding="utf-8") == "changé\n"
    assert _sh(depot, "status", "--porcelain", "--untracked-files=no") == "M README.md"
