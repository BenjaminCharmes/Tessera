"""Tests for the tool-less retry on a cut diff (ticket-1132)."""

from pathlib import Path
from typing import Any

from tessera.services.verdicts.security_auditor import SecurityAuditorService
from tests.test_providers_base import FakeProvider

_PROMPTS = Path(__file__).resolve().parents[2] / "agents" / "prompts"
_PASS = '{"issues": [], "verdict": "PASS", "summary": "ok"}'
_TURN_LIMIT = "Reached maximum number of turns (20)"


class _TurnLimitProvider(FakeProvider):
    """Stops every call on the SDK turn limit."""

    async def complete(self, **kwargs: Any) -> Any:  # type: ignore[override]
        self.calls.append(kwargs)
        raise RuntimeError(_TURN_LIMIT)


def _section(chemin: str, corps: str) -> str:
    return (
        f"diff --git a/{chemin} b/{chemin}\n--- a/{chemin}\n+++ b/{chemin}\n"
        f"@@ -0,0 +1 @@\n{corps}"
    )


def _diff_beyond_the_budget() -> str:
    # `gros.py` remplit le budget : `fin.py` et `autre.py` ne sont pas montrés.
    diff = (
        _section("gros.py", "+x = 1\n" * 17_000)
        + _section("fin.py", "+y = 2\n" * 200)
        + _section("autre.py", "+z = 3\n" * 200)
    )
    assert len(diff) > 120_000
    return diff


async def test_tool_less_pass_on_a_cut_diff_blocks_and_counts_unread_files(
    tmp_path: Path,
) -> None:
    diff_only = FakeProvider(content=_PASS)
    service = SecurityAuditorService(
        _TurnLimitProvider(), _PROMPTS, max_turns=20, diff_only_provider=diff_only
    )

    result = await service.audit(_diff_beyond_the_budget(), tmp_path)

    assert result.verdict == "BLOCK"
    assert "2 fichier(s) non lu(s)" in result.reason
    assert "sans outils" in result.reason
    assert result.reason in result.summary
    assert "maximum number of turns" in result.fallback_reason
    assert len(diff_only.calls) == 1


async def test_tool_less_retry_keeps_the_model_issues(tmp_path: Path) -> None:
    reponse = (
        '{"issues": [{"severity": "LOW", "type": "t", "location": "l", '
        '"description": "d", "fix": "f"}], "verdict": "PASS", "summary": "ok"}'
    )
    service = SecurityAuditorService(
        _TurnLimitProvider(), _PROMPTS, diff_only_provider=FakeProvider(content=reponse)
    )

    result = await service.audit(_diff_beyond_the_budget(), tmp_path)

    assert result.verdict == "BLOCK"
    assert [issue.severity for issue in result.issues] == ["LOW"]


async def test_tool_less_pass_on_a_diff_within_the_budget_still_passes(
    tmp_path: Path,
) -> None:
    service = SecurityAuditorService(
        _TurnLimitProvider(), _PROMPTS, diff_only_provider=FakeProvider(content=_PASS)
    )

    result = await service.audit(_section("a.py", "+x = 1\n"), tmp_path)

    assert result.verdict == "PASS"
    assert result.reason == ""
    assert result.fallback_reason


async def test_tooled_pass_on_a_cut_diff_still_passes(tmp_path: Path) -> None:
    tools = FakeProvider(content=_PASS)
    diff_only = FakeProvider(content=_PASS)
    service = SecurityAuditorService(
        tools, _PROMPTS, max_turns=20, diff_only_provider=diff_only
    )

    result = await service.audit(_diff_beyond_the_budget(), tmp_path)

    assert result.verdict == "PASS"
    assert result.reason == ""
    assert result.fallback_reason == ""
    assert diff_only.calls == []
