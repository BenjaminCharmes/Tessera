"""The validator is asked once more when its answer contradicts itself (ticket-1102)."""

from pathlib import Path
from typing import Any

from tessera.services.pipeline import pipeline_controles
from tessera.services.providers.base import ProviderResult
from tessera.services.verdicts.validator import CriterionResult, ValidationResult, ValidatorService
from tests.test_pipeline_stages import _Orch, _run
from tests.test_providers_base import FakeProvider

_PROMPTS = Path(__file__).resolve().parents[2] / "agents" / "prompts"

_CRITERIA = ["La route renvoie 200", "Un test couvre la route"]


class _QueuedProvider(FakeProvider):
    """Serves one structured answer per call, in order; None once the queue is empty."""

    def __init__(self, answers: list[dict[str, Any] | None]) -> None:
        super().__init__()
        self._answers = list(answers)

    async def complete(
        self, *, system: str, user: str, model: str, max_tokens: int,
        cwd: Path | None = None, **extra: Any,
    ) -> ProviderResult:
        self.set_structured(self._answers.pop(0) if self._answers else None)
        return await super().complete(
            system=system, user=user, model=model, max_tokens=max_tokens, cwd=cwd, **extra
        )


def _answer(*entries: tuple[int, bool, str]) -> dict[str, Any]:
    return {
        "criteria": [{"index": i, "passed": p, "note": n} for i, p, n in entries],
        "feedback": "",
    }


async def _validate(provider: FakeProvider) -> ValidationResult:
    service = ValidatorService(provider, _PROMPTS)
    return await service.validate(criteria=_CRITERIA, code_produced="diff", test_result=None)


async def test_agreement_note_on_a_refused_criterion_asks_again_and_keeps_the_second_answer() -> None:
    provider = _QueuedProvider([
        _answer((1, True, ""), (2, False, "Satisfait : test_route le couvre")),
        _answer((1, True, ""), (2, True, "test_route le couvre")),
    ])

    result = await _validate(provider)

    assert len(provider.calls) == 2
    assert result.verdict == "APPROVED"
    assert result.rejudged == [2]
    assert "2. Un test couvre la route" in provider.calls[1]["user"]
    assert provider.calls[1]["user"].startswith(provider.calls[0]["user"])


async def test_second_contradictory_answer_refuses_without_a_third_call() -> None:
    contradictory = _answer((1, True, ""), (2, False, "conforme"))
    provider = _QueuedProvider([contradictory, contradictory, _answer((1, True, ""), (2, True, ""))])

    result = await _validate(provider)

    assert len(provider.calls) == 2
    assert result.verdict == "CHANGES_REQUESTED"


async def test_refusal_without_contradiction_is_not_asked_again() -> None:
    provider = _QueuedProvider([
        _answer((1, True, ""), (2, False, "Aucun test ne couvre la route")),
        _answer((1, True, ""), (2, True, "")),
    ])

    result = await _validate(provider)

    assert len(provider.calls) == 1
    assert result.verdict == "CHANGES_REQUESTED"
    assert result.rejudged == []


async def test_unjudged_criterion_among_judged_ones_asks_again() -> None:
    provider = _QueuedProvider([
        _answer((1, True, "")),
        _answer((1, True, ""), (2, True, "test_route")),
    ])

    result = await _validate(provider)

    assert len(provider.calls) == 2
    assert result.verdict == "APPROVED"
    assert result.rejudged == [2]


async def test_answer_without_criteria_refuses_without_a_second_call() -> None:
    provider = _QueuedProvider([{"feedback": "rien"}, _answer((1, True, ""), (2, True, ""))])

    result = await _validate(provider)

    assert len(provider.calls) == 1
    assert result.verdict == "CHANGES_REQUESTED"


class _RejudgedValidator:
    async def validate(self, **kwargs: object) -> ValidationResult:
        return ValidationResult(
            all_passed=True,
            criteria=[CriterionResult("A", True, ""), CriterionResult("B", True, "")],
            verdict="APPROVED",
            feedback="",
            rejudged=[2],
        )


async def test_run_journal_says_the_validator_was_asked_again_and_for_which_criteria() -> None:
    orch = _Orch(_validator=_RejudgedValidator())

    approved, _ = await pipeline_controles.run_validation(orch, _run())

    assert approved is True
    assert any("validateur rejoué" in line and "critères 2" in line for line in orch.logs)
