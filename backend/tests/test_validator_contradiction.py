"""Tests for the contradiction detector of the validator (ticket-1102)."""

from tessera.services.verdicts.validator import CriterionResult
from tessera.services.verdicts.validator_contradiction import NOTE_NON_JUGE, build_rejudge_suffix, find_contradictions


def _c(passed: bool, note: str, criterion: str = "critère") -> CriterionResult:
    return CriterionResult(criterion=criterion, passed=passed, note=note)


def test_refused_criterion_whose_note_starts_with_an_agreement_word_is_flagged() -> None:
    criteria = [_c(True, ""), _c(False, "Satisfait : la route renvoie 200")]

    assert find_contradictions(criteria) == [2]


def test_each_agreement_word_is_recognised_with_or_without_accents() -> None:
    notes = ["satisfait", "Conforme au ticket", "Vérifié dans le test", "verifie", "respecté", "OK."]

    criteria = [_c(False, note) for note in notes]

    assert find_contradictions(criteria) == [1, 2, 3, 4, 5, 6]


def test_leading_punctuation_does_not_hide_the_agreement_word() -> None:
    assert find_contradictions([_c(False, "**Satisfait** — présent")]) == [1]


def test_refusal_that_describes_a_gap_is_not_flagged() -> None:
    criteria = [_c(False, "Aucun test ne couvre la route"), _c(False, "Non satisfait")]

    assert find_contradictions(criteria) == []


def test_ok_must_be_a_whole_word() -> None:
    assert find_contradictions([_c(False, "okay mais le test manque")]) == []


def test_passed_criterion_is_never_flagged() -> None:
    assert find_contradictions([_c(True, "satisfait"), _c(True, NOTE_NON_JUGE)]) == []


def test_unjudged_criterion_among_judged_ones_is_flagged() -> None:
    criteria = [_c(False, "Il manque le test"), _c(False, NOTE_NON_JUGE)]

    assert find_contradictions(criteria) == [2]


def test_unjudged_criteria_alone_are_not_flagged() -> None:
    # Rien n'a été jugé : ce n'est pas une contradiction, c'est un refus.
    assert find_contradictions([_c(False, NOTE_NON_JUGE), _c(False, NOTE_NON_JUGE)]) == []


def test_empty_list_has_no_contradiction() -> None:
    assert find_contradictions([]) == []


def test_rejudge_suffix_names_each_flagged_criterion_with_its_index() -> None:
    criteria = [_c(True, "", "A"), _c(False, "satisfait", "B"), _c(False, NOTE_NON_JUGE, "C")]

    suffix = build_rejudge_suffix([2, 3], criteria)

    assert "2. B" in suffix
    assert "3. C" in suffix
    assert "1. A" not in suffix
