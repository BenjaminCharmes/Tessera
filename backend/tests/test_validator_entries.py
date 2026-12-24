"""Tests for the fail-closed reading of validator entries (ticket-1116)."""

from tessera.services.verdicts.validator_contradiction import NOTE_NON_JUGE
from tessera.services.verdicts.validator_entries import NOTE_CONTRADICTOIRE, build_criterion_lookups, read_entry, reconcile_criteria, tolerant_normalize


def test_read_entry_keeps_a_boolean_passed() -> None:
    cr = read_entry({"index": 1, "passed": True, "note": "ok"})
    assert cr.passed is True
    assert cr.note == "ok"


def test_read_entry_marks_a_string_passed_off_schema() -> None:
    cr = read_entry({"index": 1, "passed": "true"})
    assert cr.passed is False
    assert "hors schéma" in cr.note


def test_lookups_leave_disagreeing_duplicates_not_passed() -> None:
    entries = [{"index": 1, "passed": False}, {"index": 1, "passed": True}]
    index_map, _ = build_criterion_lookups(entries, 1)
    assert index_map[1].passed is False
    assert index_map[1].note == NOTE_CONTRADICTOIRE


def test_lookups_ignore_a_boolean_index() -> None:
    index_map, _ = build_criterion_lookups([{"index": True, "passed": True}], 1)
    assert index_map == {}


def test_lookups_merge_disagreeing_texts() -> None:
    entries = [
        {"criterion": "A", "passed": True},
        {"criterion": "a.", "passed": False},
    ]
    _, tolerant_map = build_criterion_lookups(entries, 1)
    assert tolerant_map["a"].passed is False


def test_reconcile_marks_absent_criterion_unjudged() -> None:
    result = reconcile_criteria(["A"], {}, {})
    assert result[0].passed is False
    assert result[0].note == NOTE_NON_JUGE


def test_tolerant_normalize_strips_checkbox_and_quotes() -> None:
    assert tolerant_normalize("- [ ] `Foo` bar.") == "foo bar"
