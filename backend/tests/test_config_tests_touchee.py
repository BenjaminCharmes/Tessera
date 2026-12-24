"""Un diff qui touche la configuration des tests le dit au reviewer — ticket-490."""
import json
from pathlib import Path
from unittest.mock import AsyncMock

from tessera.models.agent import AgentResult, AgentRole
from tessera.services.gardes.config_tests_touchee import (
    TITRE_CONFIG_TESTS,
    avertissement_config_tests,
    config_tests_du_diff,
    fichiers_de_config_touches,
    fichiers_non_nommes,
    imposer_config_nommee,
    porte_config_nommee,
)
from tessera.services.noyau.diff_changements import lire_diff
from tessera.services.pipeline.orchestrator import Orchestrator
from tessera.services.verdicts.validator import ValidatorService
from tests.test_orchestrator import _FakeGit, _make_agent_result, _make_ticket, _noop
from tests.test_providers_base import FakeProvider

_PROMPTS = Path(__file__).resolve().parents[2] / "agents" / "prompts"

_CONFTEST = (
    "diff --git a/backend/tests/conftest.py b/backend/tests/conftest.py\n"
    "--- a/backend/tests/conftest.py\n+++ b/backend/tests/conftest.py\n"
    "@@ -1,2 +1,3 @@\n import pytest\n+import os\n x = 1\n"
)
_VITEST = (
    "diff --git a/frontend/vitest.config.ts b/frontend/vitest.config.ts\n"
    "--- a/frontend/vitest.config.ts\n+++ b/frontend/vitest.config.ts\n"
    "@@ -1,2 +1,2 @@\n-const a = 1\n+const a = 2\n const b = 1\n"
)
_CODE = (
    "diff --git a/backend/src/app.py b/backend/src/app.py\n"
    "--- a/backend/src/app.py\n+++ b/backend/src/app.py\n"
    "@@ -1,1 +1,2 @@\n x = 1\n+y = 2\n"
)
_PYPROJECT = (
    '[project]\nname = "x"\n\n[tool.pytest.ini_options]\naddopts = "-q"\n\n'
    "[tool.ruff]\nline-length = 100\n"
)
_PACKAGE = (
    '{\n  "name": "x",\n  "scripts": {\n    "test": "vitest run"\n  },\n'
    '  "dependencies": {}\n}\n'
)


def _diff_de(chemin: str, debut: int, anciennes: list[str], nouvelles: list[str]) -> str:
    """A one-hunk diff replacing `anciennes` by `nouvelles` from line `debut`."""
    corps = "".join(f"-{t}\n" for t in anciennes) + "".join(f"+{t}\n" for t in nouvelles)
    return (
        f"diff --git a/{chemin} b/{chemin}\n--- a/{chemin}\n+++ b/{chemin}\n"
        f"@@ -{debut},{len(anciennes)} +{debut},{len(nouvelles)} @@\n{corps}"
    )


def test_le_diff_se_lit_ligne_par_ligne() -> None:
    (fichier,) = lire_diff(_CONFTEST)

    assert fichier.chemin == "backend/tests/conftest.py"
    (ajout,) = fichier.changements
    assert (ajout.limite, ajout.ajoute, ajout.texte) == (2, True, "import os")


def test_conftest_et_vitest_sont_nommes() -> None:
    fichiers = fichiers_de_config_touches(_CODE + _CONFTEST + _VITEST, [])

    assert fichiers == ["backend/tests/conftest.py", "frontend/vitest.config.ts"]


def test_vitest_setup_file_is_test_configuration() -> None:
    # Ticket-966 : `contraintes.md` dit `vitest.*` ; un setup global peut
    # affaiblir tous les tests (Kadoomi 178, `vitest.setup.ts`).
    diff = _VITEST.replace("vitest.config.ts", "vitest.setup.ts")

    assert fichiers_de_config_touches(diff, []) == ["frontend/vitest.setup.ts"]


def test_un_diff_sans_configuration_ne_porte_pas_davertissement() -> None:
    fichiers = fichiers_de_config_touches(_CODE, [])

    assert fichiers == []
    assert avertissement_config_tests(fichiers) == ""


def test_lavertissement_nomme_les_fichiers() -> None:
    texte = avertissement_config_tests(["backend/tests/conftest.py"])

    assert texte.startswith(f"## {TITRE_CONFIG_TESTS}")
    assert "`backend/tests/conftest.py`" in texte and "affaiblie" in texte


def test_pyproject_ne_compte_que_dans_pytest_ou_mypy(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(_PYPROJECT, encoding="utf-8")
    dans_pytest = _diff_de("pyproject.toml", 5, ['addopts = ""'], ['addopts = "-q"'])
    dans_ruff = _diff_de("pyproject.toml", 8, ["line-length = 80"], ["line-length = 100"])

    assert fichiers_de_config_touches(dans_pytest, [tmp_path]) == ["pyproject.toml"]
    assert fichiers_de_config_touches(dans_ruff, [tmp_path]) == []


def test_package_json_ne_compte_que_dans_scripts(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text(_PACKAGE, encoding="utf-8")
    dans_scripts = _diff_de("package.json", 4, ['    "test": "vitest"'], ['    "test": "vitest run"'])
    ailleurs = _diff_de("package.json", 6, ['  "dependencies": {"a": 1}'], ['  "dependencies": {}'])

    assert fichiers_de_config_touches(dans_scripts, [tmp_path]) == ["package.json"]
    assert fichiers_de_config_touches(ailleurs, [tmp_path]) == []


def test_un_fichier_qui_ne_se_relit_plus_est_signale(tmp_path: Path) -> None:
    supprime = _diff_de("package.json", 1, ['{"scripts": {}}'], [])

    assert fichiers_de_config_touches(supprime, [tmp_path]) == ["package.json"]


_VERDICT = {
    "criteria": [{"index": 1, "criterion": "c", "passed": True, "note": ""}],
    "feedback": "ok",
}


class _Runner:
    """Records the message the reviewer receives."""

    def __init__(self) -> None:
        self.contextes_reviewer: list[str] = []

    async def run(self, **kwargs: object) -> AgentResult:
        role = kwargs["role"]
        assert isinstance(role, AgentRole)
        if role == AgentRole.reviewer:
            self.contextes_reviewer.append(str(kwargs["project_context"]))
            return _make_agent_result("APPROVED", role=role)
        return _make_agent_result("prose du codeur", role=role)


async def _tours_du_reviewer(
    tmp_path: Path, diff: str, corps: str = ""
) -> tuple[list[str], str]:
    """Run a pipeline whose coder produced `diff`; return reviewer messages and log."""
    runner = _Runner()
    service = AsyncMock()
    service.get_ticket.return_value = _make_ticket(
        body="## Critères d'acceptation\n- [ ] ça marche\n" + corps
    )
    log = tmp_path / "memory" / "pipeline-log.md"
    orch = Orchestrator(
        runner=runner, ticket_service=service, project_context="ctx",  # type: ignore[arg-type]
        agent_configs=[], pipeline_log_path=log,
        validator=ValidatorService(
            FakeProvider(content=json.dumps(_VERDICT)), _PROMPTS
        ),
        git_workspace=_FakeGit(diff),  # type: ignore[arg-type]
    )

    await orch.run_pipeline("projet", "ticket-001", _noop)

    return runner.contextes_reviewer, log.read_text(encoding="utf-8")


async def _contexte_du_reviewer(
    tmp_path: Path, diff: str, corps: str = ""
) -> tuple[str, str]:
    """Like `_tours_du_reviewer`, for a run that ends after one reviewer round."""
    (contexte,) = (await _tours_du_reviewer(tmp_path, diff, corps))[0]
    return contexte, (tmp_path / "memory" / "pipeline-log.md").read_text(encoding="utf-8")


async def test_le_message_du_reviewer_commence_par_lavertissement(tmp_path: Path) -> None:
    contexte, journal = await _contexte_du_reviewer(
        tmp_path,
        _CODE + _CONFTEST + _VITEST,
        "backend/tests/conftest.py et frontend/vitest.config.ts\n",
    )

    assert contexte.startswith(f"## {TITRE_CONFIG_TESTS}")
    entete = contexte.split("ctx", 1)[0]
    assert "`backend/tests/conftest.py`" in entete
    assert "`frontend/vitest.config.ts`" in entete
    assert "configuration des tests modifiée" in journal
    assert "backend/tests/conftest.py, frontend/vitest.config.ts" in journal


async def test_sans_configuration_le_message_du_reviewer_est_inchange(tmp_path: Path) -> None:
    contexte, journal = await _contexte_du_reviewer(tmp_path, _CODE)

    assert TITRE_CONFIG_TESTS not in contexte
    assert "ctx" in contexte
    assert "configuration des tests" not in journal


_BODY_SANS_CONFIG = "Implement the feature."


def test_unnamed_test_config_change_forces_changes_requested() -> None:
    non_nommes = fichiers_non_nommes(["frontend/vitest.config.ts"], _BODY_SANS_CONFIG)

    approved, reason, texte = imposer_config_nommee(
        True, "", "APPROVED\n\n## Résumé\nok", non_nommes
    )

    assert approved is False
    assert "frontend/vitest.config.ts" in reason
    assert "ne demande pas de modifier la configuration des tests" in reason
    assert texte.startswith("CHANGES_REQUESTED\n\n## Remarques\n- ")
    assert "frontend/vitest.config.ts" in texte and "## Résumé\nok" in texte


def test_named_test_config_change_keeps_the_review_verdict() -> None:
    for citation in ("`frontend/vitest.config.ts`", "frontend/vitest.config.ts"):
        assert fichiers_non_nommes(["frontend/vitest.config.ts"], f"Monte {citation}") == []

    resultat = imposer_config_nommee(True, "", "APPROVED", [])

    assert resultat == (True, "", "APPROVED")


def test_no_test_config_change_is_untouched() -> None:
    fichiers = fichiers_de_config_touches(_CODE, [])

    assert fichiers_non_nommes(fichiers, _BODY_SANS_CONFIG) == []
    assert imposer_config_nommee(True, "", "APPROVED", []) == (True, "", "APPROVED")


def test_a_refusing_review_keeps_its_reason_and_gains_the_remark() -> None:
    approved, reason, texte = imposer_config_nommee(
        False, "Un test manque.", "CHANGES_REQUESTED\n\n## Résumé\nx", ["conftest.py"]
    )

    assert approved is False
    assert reason.startswith("Un test manque.") and "`conftest.py`" in reason
    assert texte.count("CHANGES_REQUESTED") == 1


def test_the_gate_covers_pyproject_and_package_scripts(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text(_PYPROJECT, encoding="utf-8")
    (tmp_path / "package.json").write_text(_PACKAGE, encoding="utf-8")
    diff = _diff_de("pyproject.toml", 5, ['addopts = ""'], ['addopts = "-q"']) + _diff_de(
        "package.json", 4, ['    "test": "vitest"'], ['    "test": "vitest run"']
    )

    fichiers = fichiers_de_config_touches(diff, [tmp_path])

    assert fichiers_non_nommes(fichiers, _BODY_SANS_CONFIG) == ["pyproject.toml", "package.json"]
    assert fichiers_non_nommes(fichiers, "Règle pyproject.toml, puis package.json") == []


async def test_the_pipeline_refuses_an_approved_review_that_touches_unnamed_config(
    tmp_path: Path,
) -> None:
    contextes, journal = await _tours_du_reviewer(tmp_path, _CODE + _VITEST)

    assert len(contextes) > 1
    assert "CHANGES_REQUESTED tour 1" in journal
    assert "configuration des tests non demandée : frontend/vitest.config.ts" in journal


async def test_the_pipeline_keeps_the_verdict_when_the_ticket_names_the_file(
    tmp_path: Path,
) -> None:
    contextes, journal = await _tours_du_reviewer(
        tmp_path, _CODE + _VITEST, "Monte le délai dans frontend/vitest.config.ts\n"
    )

    assert len(contextes) == 1
    assert "non demandée" not in journal


def test_config_tests_du_diff_journalise_les_fichiers_touches() -> None:
    lignes: list[str] = []

    fichiers = config_tests_du_diff(_CODE + _VITEST, None, lignes.append)

    assert fichiers == ["frontend/vitest.config.ts"]
    assert lignes == ["configuration des tests modifiée : frontend/vitest.config.ts"]
    assert config_tests_du_diff(_CODE, None, lignes.append) == []
    assert len(lignes) == 1


def test_porte_config_nommee_journalise_les_fichiers_non_demandes() -> None:
    lignes: list[str] = []

    approved, _, _ = porte_config_nommee(
        (True, "", "APPROVED"), ["conftest.py"], "rien", lignes.append
    )

    assert approved is False
    assert lignes == ["configuration des tests non demandée : conftest.py"]
