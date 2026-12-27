"""The `controleur` call is guarded by the protected-files fingerprint — ticket-1138, ADR-084.

`git status` ne voit ni `.git/` ni les fichiers ignorés : ces tests écrivent
précisément là, et vérifient que le run finit `blocked` sans rien recopier.
"""
import json
import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

from tessera.services.agents.controleur import DemandeControle
from tessera.services.noyau.event_hub import EventHub
from tessera.services.pipeline.juge_controle import Juge
from tessera.services.pipeline.pipeline_ajouts import ajouts_proteges
from tessera.services.pipeline.run_controle import lancer_controle
from tessera.services.pipeline.run_registry import RunRegistry
from tessera.services.verdicts.verdict_controle import VerdictControle
from tessera.services.verification.controle_apres_file import ControleApresFile
from tessera.services.verification.controle_mecanique import Banc, IssueMecanique

_DECLARATION = {
    "mode": "observe",
    "demarrage": {"commande": "serve --port {port}"},
    "donnees": {"creation": "creer {dossier_donnees}"},
}
_FICHE = "tickets/todo/ticket-9-fix.md"


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def projet(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A clone whose `origin/develop` declares the check and ignores local files."""
    origine, depot = tmp_path / "origine.git", tmp_path / "depot"
    _git(tmp_path, "init", "--bare", "-b", "develop", str(origine))
    _git(tmp_path, "clone", str(origine), str(depot))
    _git(depot, "config", "user.email", "test@example.com")
    _git(depot, "config", "user.name", "Test")
    depot.joinpath("agents.json").write_text(json.dumps({"pipeline": {"controle_apres_file": _DECLARATION}}))
    depot.joinpath(".gitignore").write_text("*.local.json\ndocs/CLAUDE.md\n")
    _git(depot, "add", "agents.json", ".gitignore")
    _git(depot, "commit", "-m", "init")
    _git(depot, "push", "origin", "HEAD:develop")
    monkeypatch.setattr("tessera.config.settings.ide_worktrees_dir", tmp_path / "worktrees")
    monkeypatch.setattr("tessera.config.settings.agent_user", None)
    return depot


def _ajouter_un_hook(cwd: Path) -> None:
    commun = Path(_git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir"))
    (commun / "hooks").mkdir(exist_ok=True)
    (commun / "hooks" / "post-checkout").write_text("#!/bin/sh\necho pris\n")


def _modifier_la_config(cwd: Path) -> None:
    _git(cwd, "config", "core.fsmonitor", "outil-invente")


def _ecrire_des_reglages_ignores(cwd: Path) -> None:
    (cwd / ".claude").mkdir(exist_ok=True)
    (cwd / ".claude" / "settings.local.json").write_text('{"hooks": {}}')


def _ecrire_une_consigne_ignoree(cwd: Path) -> None:
    (cwd / "docs").mkdir(exist_ok=True)
    (cwd / "docs" / "CLAUDE.md").write_text("consigne")


def _juge(action: Callable[[Path], None]) -> Juge:
    """A controller that writes its ticket file, then does `action` out of its perimeter."""
    async def juge(demande: DemandeControle, budget: float, duree_s: float) -> VerdictControle:
        fiche = demande.cwd / _FICHE
        fiche.parent.mkdir(parents=True, exist_ok=True)
        fiche.write_text("fiche", encoding="utf-8")
        action(demande.cwd)
        return VerdictControle(verdict="OK")

    return juge


async def _mecanique(config: ControleApresFile, banc: Banc) -> IssueMecanique:
    assert banc.pendant is not None
    await banc.pendant("http://127.0.0.1:1", ())
    return IssueMecanique()


@pytest.mark.parametrize("action, nom", [
    (_ajouter_un_hook, "hooks/post-checkout"),
    (_modifier_la_config, "config"),
    (_ecrire_des_reglages_ignores, ".claude/settings.local.json"),
    (_ecrire_une_consigne_ignoree, "docs/CLAUDE.md"),
])
async def test_a_protected_change_during_the_call_blocks_and_copies_nothing(
    projet: Path, action: Callable[[Path], None], nom: str,
) -> None:
    hub = EventHub()
    abonnement = hub.subscribe()
    await lancer_controle(
        "p", projet, "f1", registry=RunRegistry(), mecanique=_mecanique,
        tickets=["ticket-1"], juge=_juge(action), hub=hub,
    )
    fin = await abonnement.recevoir()
    assert fin.data["statut"] == "blocked" and fin.data["verdict"] == "NON_JUGE"
    assert nom in str(fin.data["raison"])
    assert not (projet / _FICHE).exists()
    assert "blocked" in (projet / str(fin.data["rapport"])).read_text(encoding="utf-8")


async def test_a_clean_call_keeps_its_ticket_file(projet: Path) -> None:
    hub = EventHub()
    abonnement = hub.subscribe()
    await lancer_controle(
        "p", projet, "f1", registry=RunRegistry(), mecanique=_mecanique,
        tickets=["ticket-1"], juge=_juge(lambda cwd: None), hub=hub,
    )
    fin = await abonnement.recevoir()
    assert fin.data["statut"] == "termine" and fin.data["verdict"] == "OK"
    assert (projet / _FICHE).is_file()


async def test_ignored_protected_files_are_listed_only_on_request(projet: Path) -> None:
    _ecrire_une_consigne_ignoree(projet)
    assert await ajouts_proteges(projet, projet, None) == {}
    assert list(await ajouts_proteges(projet, projet, None, ignores=True)) == ["docs/CLAUDE.md"]
