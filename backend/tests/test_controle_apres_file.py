"""Tests for the after-queue check declaration — ticket-1137, ADR-101."""
import copy
import json
from pathlib import Path

import pytest

from tessera.services.verification.controle_apres_file import BUDGET_MAX_USD, DUREE_MAX_MIN, lire_controle_apres_file
from tessera.services.verification.controle_apres_file_env import valeur_sure

_DECLARATION: dict[str, object] = {
    "mode": "observe",
    "demarrage": {"commande": "npm run dev -- --port {port}", "delai_s": 90},
    "donnees": {
        "creation": "uv run python scripts/donnees_de_controle.py {dossier_donnees}",
        "env": {"DATABASE_URL": "sqlite:///{dossier_donnees}/controle.db", "MODE": "controle"},
    },
    "suites": [{"nom": "backend", "commande": "uv run pytest -q"}],
    "ecrans": ["/", "/reglages"],
    "largeurs": [390, 1920],
    "budget_usd": 8,
    "duree_max_min": 45,
}


def _projet(tmp_path: Path, controle: object, worktree: object = None) -> Path:
    manifeste: dict[str, object] = {"pipeline": {"controle_apres_file": controle}}
    if worktree is not None:
        manifeste["worktree"] = worktree
    tmp_path.joinpath("agents.json").write_text(json.dumps(manifeste), encoding="utf-8")
    return tmp_path


def _avec(**champs: object) -> dict[str, object]:
    declaration = copy.deepcopy(_DECLARATION)
    declaration.update(champs)
    return declaration


def _avec_env(env: object) -> dict[str, object]:
    donnees = {"creation": "x {dossier_donnees}", "env": env}
    return _avec(donnees=donnees)


def test_reads_every_field_of_the_declaration(tmp_path: Path) -> None:
    config = lire_controle_apres_file(_projet(tmp_path, _DECLARATION))
    assert config is not None
    assert config.mode == "observe"
    assert config.demarrage.delai_s == 90
    assert config.donnees.env == (
        ("DATABASE_URL", "sqlite:///{dossier_donnees}/controle.db"), ("MODE", "controle"),
    )
    assert [s.nom for s in config.suites] == ["backend"]
    assert config.ecrans == ("/", "/reglages")
    assert config.largeurs == (390, 1920)
    assert (config.budget_usd, config.duree_max_min) == (8.0, 45)
    assert config.compte_agent is False


def test_reads_the_agent_account_from_worktree(tmp_path: Path) -> None:
    config = lire_controle_apres_file(_projet(tmp_path, _DECLARATION, {"compte_agent": True}))
    assert config is not None and config.compte_agent is True


def test_without_declaration_or_manifest_is_none(tmp_path: Path) -> None:
    assert lire_controle_apres_file(tmp_path) is None
    tmp_path.joinpath("agents.json").write_text("{pas du json", encoding="utf-8")
    assert lire_controle_apres_file(tmp_path) is None
    tmp_path.joinpath("agents.json").write_text(json.dumps({"pipeline": {}}), encoding="utf-8")
    assert lire_controle_apres_file(tmp_path) is None


@pytest.mark.parametrize("mode", ["joindre", "BLOQUE", None, True])
def test_unknown_modes_are_refused(tmp_path: Path, mode: object) -> None:
    assert lire_controle_apres_file(_projet(tmp_path, _avec(mode=mode))) is None


def test_blocking_mode_is_accepted_since_its_gates_exist(tmp_path: Path) -> None:
    config = lire_controle_apres_file(_projet(tmp_path, _avec(mode="bloque")))
    assert config is not None and config.mode == "bloque"


@pytest.mark.parametrize("champs", [
    {"demarrage": {"commande": "npm run dev"}},
    {"demarrage": None},
    {"donnees": None},
    {"donnees": {"creation": "uv run python scripts/donnees.py"}},
    {"suites": [{"nom": "backend"}]},
    {"suites": "uv run pytest"},
    {"ecrans": ["reglages"]},
    {"largeurs": [390, True]},
    {"largeurs": [0]},
    {"budget_usd": "8"},
    {"budget_usd": -1},
    {"duree_max_min": True},
])
def test_an_unreadable_field_refuses_the_whole_declaration(tmp_path: Path, champs: dict[str, object]) -> None:
    assert lire_controle_apres_file(_projet(tmp_path, _avec(**champs))) is None


@pytest.mark.parametrize("env", [
    {"DATABASE_URL": "sqlite:///C:/Users/moi/finances.db"},
    {"DATABASE_URL": "postgresql://db.example.com:5432/app"},
    {"API_URL": "http://localhost:8000"},
    {"DATA_DIR": "{dossier_donnees}/../../vraie"},
    {"DATA_DIR": "{dossier_donnees}x"},
    {"DATA_DIR": "C:\\donnees"},
    {"PATH": "{dossier_donnees}"},
    {"DATA_DIR": 3},
    "DATABASE_URL=x",
])
def test_an_env_value_outside_the_data_or_localhost_refuses_everything(tmp_path: Path, env: object) -> None:
    assert lire_controle_apres_file(_projet(tmp_path, _avec_env(env))) is None


@pytest.mark.parametrize("valeur", [
    "sqlite:///{dossier_donnees}/controle.db",
    "postgresql://app@127.0.0.1:5432/app",
    "http://127.0.0.1:{port}",
    "{dossier_donnees}",
    "{dossier_donnees}/uploads",
    "controle",
])
def test_safe_values_are_accepted(valeur: str) -> None:
    assert valeur_sure(valeur)


def test_budget_and_duration_are_capped(tmp_path: Path) -> None:
    config = lire_controle_apres_file(_projet(tmp_path, _avec(budget_usd=40, duree_max_min=240)))
    assert config is not None
    assert config.budget_usd == BUDGET_MAX_USD == 15.0
    assert config.duree_max_min == DUREE_MAX_MIN == 60
