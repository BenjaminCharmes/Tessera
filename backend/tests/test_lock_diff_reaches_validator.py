"""A cited lockfile reaches the validator as its real diff — ticket-1126.

Le diff relu résume chaque verrou en une ligne (ticket-272) : le validateur ne
pouvait donc jamais lire les versions qu'un critère cite (repo-health 140,
refusé trois tours le 24/12, alors que le reviewer approuvait).
"""
import json
from pathlib import Path
from typing import Any

import pytest

from tessera.models.ticket import Ticket, TicketPriority, TicketStatus, TicketType
from tessera.services.git_workspace import GitWorkspaceService
from tessera.services.git_workspace.lockfiles import sections_des_verrous
from tessera.services.noyau.pipeline_events import OrchestratorEvent
from tessera.services.pipeline.pipeline_production import _capture_diff
from tessera.services.pipeline.pipeline_run import PipelineRun
from tessera.services.verdicts.validator import ValidatorService
from tests.depot_worktree import git
from tests.test_providers_base import FakeProvider

_PROMPTS = Path(__file__).resolve().parents[2] / "agents" / "prompts"

_LOCK = "frontend/package-lock.json"
_DIFF_BRUT = (
    "diff --git a/app.py b/app.py\n"
    "--- a/app.py\n"
    "+++ b/app.py\n"
    "+print('x')\n"
    f"diff --git a/{_LOCK} b/{_LOCK}\n"
    f"--- a/{_LOCK}\n"
    f"+++ b/{_LOCK}\n"
    '-      "version": "7.0.6",\n'
    '+      "version": "7.1.2",\n'
)


def test_sections_des_verrous_keeps_only_raw_lockfile_sections() -> None:
    sections = sections_des_verrous(_DIFF_BRUT)

    assert '+      "version": "7.1.2",' in sections
    assert f"diff --git a/{_LOCK} b/{_LOCK}" in sections
    assert "print('x')" not in sections


def test_sections_des_verrous_is_empty_without_lockfile() -> None:
    assert sections_des_verrous("diff --git a/a.py b/a.py\n+x\n") == ""


@pytest.fixture
def depot(tmp_path: Path) -> Path:
    racine = tmp_path / "projet"
    (racine / "frontend").mkdir(parents=True)
    git(racine, "init", "-q", "-b", "main")
    git(racine, "config", "user.email", "t@example.com")
    git(racine, "config", "user.name", "T")
    (racine / _LOCK).write_text('{\n  "version": "7.0.6"\n}\n', encoding="utf-8")
    git(racine, "add", _LOCK)
    git(racine, "commit", "-q", "-m", "init")
    return racine


class _Orch:
    def __init__(self, workspace: Any) -> None:
        self._git_workspace = workspace


def _run() -> PipelineRun:
    async def _on_event(event: OrchestratorEvent) -> None:
        pass

    ticket = Ticket(
        id="ticket-001", title="t", type=TicketType.chore, status=TicketStatus.in_progress,
        priority=TicketPriority.medium, agent="codeur", body="",
    )
    run = PipelineRun(project_id="projet", ticket=ticket, on_event=_on_event)
    run.round_num = 1
    return run


async def test_capture_keeps_the_lockfile_diff_for_the_validator(depot: Path) -> None:
    workspace = GitWorkspaceService(depot)
    run = _run()
    run.branch = await workspace.create_branch("ticket-001", "t")
    (depot / _LOCK).write_text('{\n  "version": "7.1.2"\n}\n', encoding="utf-8")

    run.reviewed_code = await _capture_diff(_Orch(workspace), run, "prose")  # type: ignore[arg-type]

    assert "lockfile modified" in run.reviewed_code
    assert '"version": "7.1.2"' not in run.reviewed_code
    assert '+  "version": "7.1.2"' in run.diff_verrous


def test_a_new_round_forgets_the_lockfile_diff() -> None:
    run = _run()
    run.diff_verrous = "x"

    run.start_round(2)

    assert run.diff_verrous == ""


async def test_validator_sees_the_cited_lockfile_versions(tmp_path: Path) -> None:
    (tmp_path / "frontend").mkdir()
    (tmp_path / _LOCK).write_text("LOCK_CONTENT " * 100, encoding="utf-8")
    provider = FakeProvider()
    provider.set_content(json.dumps({
        "all_passed": True,
        "criteria": [{"criterion": "c", "passed": True, "note": ""}],
        "verdict": "APPROVED",
        "feedback": "",
    }))
    service = ValidatorService(provider, _PROMPTS)

    await service.validate(
        criteria=[f"Le diff de `{_LOCK}` porte `cross-spawn` au-delà de 7.1.0"],
        code_produced=f"{_LOCK}: lockfile modified, 1 lines added, 1 deleted\n",
        test_result=None,
        project_root=tmp_path,
        lock_diff=sections_des_verrous(_DIFF_BRUT),
    )

    message = provider.calls[-1]["user"]
    assert '+      "version": "7.1.2",' in message
    assert "LOCK_CONTENT" not in message


async def test_lire_les_verrous_is_empty_for_a_workspace_without_the_method() -> None:
    from tessera.services.pipeline.pipeline_diff import lire_les_verrous

    assert await lire_les_verrous(object()) == ""
