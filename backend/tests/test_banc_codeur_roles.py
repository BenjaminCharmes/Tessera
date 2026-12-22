"""Tests for the real roles of the coder bench (ticket-1066): tools and test result. No model is called."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_SCRIPTS_DIR = Path(__file__).resolve().parent.parent.parent / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

import banc_codeur_roles as banc_roles  # noqa: E402
from banc_codeur_bras import Bras  # noqa: E402

from tessera.services.agents.agent_runner import OUTILS_DE_RELECTURE  # noqa: E402
from tessera.services.verification.resultat_de_test import TestResult  # noqa: E402

_TICKET = "---\nid: 1\n---\n# Ticket\n\n## Critères d'acceptation\n- [ ] ok\n"


class _Reviewer:
    def __init__(self) -> None:
        self.users: list[str] = []

    async def complete(self, **kwargs: object) -> SimpleNamespace:
        self.users.append(str(kwargs["user"]))
        return SimpleNamespace(structured={}, cost_usd=0.0)


class _Validateur:
    appels: list[dict[str, object]] = []

    def __init__(self, *_: object) -> None:
        pass

    async def validate(self, **kwargs: object) -> SimpleNamespace:
        _Validateur.appels.append(kwargs)
        return SimpleNamespace(verdict="APPROVED", feedback="")


@pytest.mark.asyncio
async def test_reviewer_has_read_tools_and_judges_on_test_result(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    prompts = tmp_path / "agents" / "prompts"
    prompts.mkdir(parents=True)
    for nom in ("codeur", "reviewer"):
        (prompts / f"{nom}.md").write_text("prompt", encoding="utf-8")
    venv = tmp_path / "venv"
    (venv / "Scripts").mkdir(parents=True)
    (venv / "Scripts" / "python.exe").write_text("", encoding="utf-8")
    reviewer = _Reviewer()
    options: dict[str, dict[str, object]] = {}

    def fabrique(_d: Path, role: str, **kwargs: object) -> object:
        options[role] = kwargs
        return reviewer

    monkeypatch.setattr(banc_roles, "provider_pour_role", fabrique)
    monkeypatch.setattr(banc_roles, "modele_du_role", lambda *_a: None)
    monkeypatch.setattr(banc_roles, "ValidatorService", _Validateur)
    monkeypatch.setattr(banc_roles, "diff_de_la_copie", lambda _c: "diff")
    monkeypatch.setattr(banc_roles, "lire_verdict", lambda *_a: (True, ""))
    roles = banc_roles._coeur(tmp_path, Bras("A", "m", "agent_sdk", "p.md"), venv)

    await roles.controler(tmp_path, _TICKET, False, "Found 1 error")

    assert options["reviewer"]["tools"] == OUTILS_DE_RELECTURE
    assert "allow_tools" not in options["reviewer"]
    assert "rouges" in reviewer.users[0] and "Found 1 error" in reviewer.users[0]
    resultat = _Validateur.appels[0]["test_result"]
    assert isinstance(resultat, TestResult) and resultat.passed is False
    assert resultat.failure_details == "Found 1 error"
