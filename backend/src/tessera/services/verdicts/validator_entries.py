"""Read the validator's criterion entries, failing closed (ticket-1116).

Only the ``agent_sdk`` provider validates the answer against the schema;
the others only ``json.loads`` it. An off-schema ``passed`` or two entries
that disagree on the same criterion therefore leave it not passed.
"""

import re
from dataclasses import dataclass
from typing import Any, TypeVar

from tessera.services.verdicts.validator_contradiction import NOTE_NON_JUGE

_CHECKBOX_PREFIX = re.compile(r"^\s*-?\s*\[[ xX]?\]\s*")
# Matches backtick, ASCII quotes, guillemets and typographic curly quotes.
# \uXXXX escapes keep this file 100 % ASCII on disk (avoids cp1252/UTF-8 mix).
_QUOTES_AND_TICKS = re.compile("[\x60\"'\u00ab\u00bb\u201c\u201d\u2018\u2019]")
_PUNCTUATION_TAIL = re.compile(r"[.,;:!?]+$")
_MULTI_SPACE = re.compile(r"\s+")

K = TypeVar("K", int, str)

NOTE_CONTRADICTOIRE = "entrées contradictoires pour ce critère dans la réponse du validateur"


@dataclass
class CriterionResult:
    criterion: str
    passed: bool
    note: str = ""


def read_entry(entry: dict[str, Any]) -> CriterionResult:
    """Build a result from one entry; a non-boolean ``passed`` counts as failed."""
    raw_passed = entry.get("passed")
    note = str(entry.get("note", ""))
    # `bool("false")` est vrai : seul un booléen JSON se lit (ADR-039).
    if not isinstance(raw_passed, bool):
        note = f"valeur `passed` hors schéma ({raw_passed!r}). {note}".strip()
        raw_passed = False
    return CriterionResult(str(entry.get("criterion", "")), raw_passed, note)


def _merge(lookup: dict[K, CriterionResult], key: K, cr: CriterionResult) -> None:
    """Store ``cr`` under ``key``; two disagreeing entries leave it not passed."""
    previous = lookup.get(key)
    if previous is None:
        lookup[key] = cr
    elif previous.passed != cr.passed:
        lookup[key] = CriterionResult(cr.criterion, False, NOTE_CONTRADICTOIRE)


def build_criterion_lookups(
    raw_entries: list[dict[str, Any]],
    n_criteria: int,
) -> tuple[dict[int, CriterionResult], dict[str, CriterionResult]]:
    """Build index-based and tolerant-text-based lookup maps from LLM response entries."""
    index_map: dict[int, CriterionResult] = {}
    tolerant_map: dict[str, CriterionResult] = {}
    for entry in raw_entries:
        cr = read_entry(entry)
        raw_idx = entry.get("index")
        if isinstance(raw_idx, int) and not isinstance(raw_idx, bool) and 1 <= raw_idx <= n_criteria:
            _merge(index_map, raw_idx, cr)
        norm = tolerant_normalize(cr.criterion)
        if norm:
            _merge(tolerant_map, norm, cr)
    return index_map, tolerant_map


def reconcile_criteria(
    sent_criteria: list[str],
    index_map: dict[int, CriterionResult],
    tolerant_map: dict[str, CriterionResult],
) -> list[CriterionResult]:
    """Match each sent criterion to an LLM response entry, by index then by text."""
    criteria: list[CriterionResult] = []
    for i, sent in enumerate(sent_criteria, start=1):
        matched: CriterionResult | None = index_map.get(i)
        if matched is None:
            matched = tolerant_map.get(tolerant_normalize(sent))
        if matched is not None:
            # Texte envoyé : la sortie structurée n'exige que `index` (ticket-662).
            criteria.append(CriterionResult(sent, matched.passed, matched.note))
        else:
            criteria.append(CriterionResult(sent, False, NOTE_NON_JUGE))
    return criteria


def tolerant_normalize(text: str) -> str:
    """Normalize tolerantly: strip checkboxes, backticks, quotes, trailing punctuation."""
    text = _CHECKBOX_PREFIX.sub("", text.strip())
    text = _QUOTES_AND_TICKS.sub("", text)
    text = _PUNCTUATION_TAIL.sub("", text.strip())
    text = _MULTI_SPACE.sub(" ", text)
    return text.lower().strip()
