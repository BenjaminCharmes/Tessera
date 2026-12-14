"""ticket-1083: the tester flags a Smart App Control refusal as the machine's fault."""
from pathlib import Path

import pytest

from tessera.services.verification import reprise_sac, test_runner
from tessera.services.verification.resultat_de_test import TestResult
from tessera.services.verification.test_runner import TestRunnerService
from tests.test_reprise_sac import DLL_REFUSEE, REFUS, _lanceur, _proc, _projet


def test_a_result_is_not_refused_by_default() -> None:
    result = TestResult(passed=False, total=0, failed=0, output_summary="")
    assert result.refus_du_poste is False


async def test_a_refused_launcher_sets_refus_du_poste(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    projet = _projet(tmp_path, monkeypatch)
    monkeypatch.setattr(reprise_sac, "_est_windows", lambda: False)
    _lanceur(monkeypatch, [_proc(1, REFUS)])

    result = await TestRunnerService().run_tests(projet, test_command="python -m pytest")

    assert result.demarree is False
    assert result.refus_du_poste is True


async def test_a_missing_tool_without_refusal_leaves_refus_du_poste_false(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    projet = _projet(tmp_path, monkeypatch)
    introuvable = "'tsc' is not recognized as an internal or external command"
    _lanceur(monkeypatch, [_proc(1, introuvable)])

    result = await TestRunnerService().run_tests(projet, test_command="python -m pytest")

    assert result.demarree is False
    assert result.refus_du_poste is False


async def test_a_red_test_leaves_refus_du_poste_false(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    projet = _projet(tmp_path, monkeypatch)
    _lanceur(monkeypatch, [_proc(1, "FAILED tests/test_x.py::test_y\n1 failed in 0.1s")])

    result = await TestRunnerService().run_tests(projet, test_command="python -m pytest")

    assert result.passed is False
    assert result.refus_du_poste is False


async def test_a_refused_dll_sets_refus_du_poste_without_a_missing_tool(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ticket-1104: the refusal is read even when no missing tool is recognised."""
    projet = _projet(tmp_path, monkeypatch)
    monkeypatch.setattr(reprise_sac, "_est_windows", lambda: False)
    monkeypatch.setattr(test_runner, "outil_introuvable", lambda *_args: None)
    _lanceur(monkeypatch, [_proc(1, DLL_REFUSEE)])

    result = await TestRunnerService().run_tests(projet, test_command="python -m mypy")

    assert result.passed is False
    assert result.refus_du_poste is True


async def test_an_ordinary_type_error_leaves_refus_du_poste_false(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ticket-1104: a real mypy error in a venv stays the coder's to fix."""
    projet = _projet(tmp_path, monkeypatch)
    erreur = "src\\app.py:3: error: Incompatible types in assignment\nFound 1 error in 1 file"
    _lanceur(monkeypatch, [_proc(1, erreur)])

    result = await TestRunnerService().run_tests(projet, test_command="python -m mypy")

    assert result.passed is False
    assert result.refus_du_poste is False
