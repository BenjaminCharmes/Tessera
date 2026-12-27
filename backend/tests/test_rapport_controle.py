"""Tests for the check's report, perimeter and event — ticket-1138, ADR-084."""
import subprocess
from pathlib import Path

from tessera.services.noyau.event_hub import EventHub
from tessera.services.noyau.pipeline_events import EventType
from tessera.services.pipeline.juge_controle import Seance, pendant_du_juge, verdict_final
from tessera.services.pipeline.rapport_controle import classer, ecrire_rapport, perimetre_du_diff, publier_fin, recopier
from tessera.services.verdicts.verdict_controle import VerdictControle, non_juge
from tessera.services.verification.controle_apres_file import ControleApresFile, Donnees
from tessera.services.verification.controle_mecanique import IssueMecanique, ResultatSuite
from tessera.services.verification.controle_visuel import Demarrage


def test_only_reports_and_todo_tickets_are_admitted() -> None:
    perimetre = classer([
        "projects/p/memory/controles/f1.md", "projects/p/tickets/todo/ticket-9-fix.md",
        "projects/p/backend/app.py", "projects/p/tickets/done/ticket-1.md", "agents.json",
        "projects/p/tickets/todo/../../agents.json",
    ], "projects/p/")
    assert perimetre.admis == ("memory/controles/f1.md", "tickets/todo/ticket-9-fix.md")
    assert len(perimetre.refuses) == 4


async def test_the_perimeter_is_read_from_git(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    projet = tmp_path / "projects" / "p"
    (projet / "tickets" / "todo").mkdir(parents=True)
    (projet / "tickets" / "todo" / "ticket-9-fix.md").write_text("fiche")
    (tmp_path / "hors.txt").write_text("x")
    perimetre = await perimetre_du_diff(tmp_path, projet)
    assert perimetre.admis == ("tickets/todo/ticket-9-fix.md",)
    assert perimetre.refuses == ("hors.txt",)


def test_admitted_files_are_copied_into_the_project(tmp_path: Path) -> None:
    source, cible = tmp_path / "arbre", tmp_path / "projet"
    (source / "tickets" / "todo").mkdir(parents=True)
    (source / "tickets" / "todo" / "ticket-9.md").write_text("fiche")
    assert recopier(("tickets/todo/ticket-9.md", "tickets/todo/absent.md"), source, cible) == ["tickets/todo/ticket-9.md"]
    assert (cible / "tickets" / "todo" / "ticket-9.md").read_text() == "fiche"


def test_the_report_names_verdict_sha_and_cause(tmp_path: Path) -> None:
    rapport = ecrire_rapport(tmp_path, "f1", "abcdef123456", non_juge("app non démarrée"), "termine")
    assert rapport == "memory/controles/f1-abcdef1.md"
    texte = (tmp_path / rapport).read_text(encoding="utf-8")
    assert "NON_JUGE" in texte and "abcdef123456" in texte and "app non démarrée" in texte


async def test_the_end_event_carries_verdict_and_report() -> None:
    hub = EventHub()
    abonnement = hub.subscribe()
    await publier_fin(
        hub, run_id="r1", project_id="p", controle_id="controle-f1",
        verdict=VerdictControle(verdict="OK"), rapport="memory/controles/f1-abc.md", statut="termine",
    )
    recu = await abonnement.recevoir()
    assert recu.type == EventType.CONTROLE_TERMINE and recu.run_id == "r1"
    assert recu.data["verdict"] == "OK" and recu.data["rapport"] == "memory/controles/f1-abc.md"


def test_the_final_verdict_keeps_mechanical_non_judged_and_red_suites() -> None:
    rouge = ResultatSuite(nom="e2e", code=1, sortie="")
    assert verdict_final(IssueMecanique(non_juge="données non créées"), Seance(VerdictControle("OK"))).verdict == "NON_JUGE"
    assert verdict_final(IssueMecanique(suites=(rouge,)), Seance(VerdictControle("OK"))).verdict == "BLOQUANT"
    assert verdict_final(IssueMecanique(), Seance()).verdict == "NON_JUGE"
    assert verdict_final(IssueMecanique(), Seance(VerdictControle("A_RELIRE"))).verdict == "A_RELIRE"


async def test_without_declared_role_nothing_is_judged(tmp_path: Path) -> None:
    config = ControleApresFile(mode="observe", demarrage=Demarrage(commande="serve"), donnees=Donnees(creation="c"))
    seance = Seance()
    await pendant_du_juge(None, config, ["ticket-1"], tmp_path, tmp_path, seance)("http://127.0.0.1:1", ())
    assert seance.verdict is not None and seance.verdict.verdict == "NON_JUGE"
    assert "controleur" in seance.verdict.raison


def test_the_report_comes_with_the_state_the_gates_read(tmp_path: Path) -> None:
    from tessera.services.verdicts.verdict_controle import DefautControle
    from tessera.services.verification.etat_controle import dernier_etat

    defaut = DefautControle(
        id="d1", ticket_origine=None, gravite="bloquant", ecran="/", largeur_px=None, reproduit=True, preuve="p",
    )
    rapport = ecrire_rapport(tmp_path, "f1", "abcdef123456", VerdictControle(verdict="BLOQUANT", defauts=(defaut,)), "termine")
    etat = dernier_etat(tmp_path)
    assert etat is not None
    assert (etat.id, etat.sha, etat.verdict, etat.rapport) == ("f1-abcdef1", "abcdef123456", "BLOQUANT", rapport)
    assert [(d.id, d.gravite) for d in etat.defauts] == [("d1", "bloquant")] and etat.levee is None


def test_the_controller_cannot_forge_a_gate_state() -> None:
    perimetre = classer([
        "memory/controles/f1-abcdef1.json", "memory/controles/faux-positifs.JSONL", "memory/controles/f1.md",
    ], "")
    assert perimetre.admis == ("memory/controles/f1.md",)
    assert len(perimetre.refuses) == 2
