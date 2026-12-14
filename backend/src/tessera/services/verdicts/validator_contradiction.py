"""Detect a validator answer that contradicts itself (ticket-1102).

The text never yields a verdict: a contradiction only triggers one more
question to the validator, whose second answer is final (ADR-098).
"""

import re
import unicodedata
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from tessera.services.verdicts.validator import CriterionResult

# Note posée par la réconciliation sur un critère absent de la réponse.
NOTE_NON_JUGE = "non jugé par le validateur"

# Liste fermée exprès : l'élargir à une lecture libre de la note reviendrait
# à lire le verdict dans le texte. Formes sans accents, comparées après
# normalisation de la note.
MOTS_ACCORD: frozenset[str] = frozenset(
    {"satisfait", "conforme", "verifie", "respecte", "ok"}
)

_PREMIER_MOT = re.compile(r"[a-z]+")


def _first_word(note: str) -> str:
    """Return the first word of ``note``, lowercased and without accents."""
    decomposed = unicodedata.normalize("NFKD", note.lower())
    ascii_note = "".join(c for c in decomposed if not unicodedata.combining(c))
    match = _PREMIER_MOT.search(ascii_note)
    # Seuls ponctuation et espaces peuvent précéder le mot d'accord.
    if match is None or ascii_note[: match.start()].strip(" \t\n\"'`*-:.,;!?«»()[]"):
        return ""
    return match.group(0)


def find_contradictions(criteria: list["CriterionResult"]) -> list[int]:
    """Return the 1-based indexes of the criteria whose answer contradicts itself.

    Two forms are read, without interpreting the substance: a refused
    criterion whose note starts with an agreement word of ``MOTS_ACCORD``,
    and a criterion left unjudged while at least one other was judged.
    """
    unjudged = {i for i, c in enumerate(criteria, start=1) if c.note == NOTE_NON_JUGE}
    some_judged = len(unjudged) < len(criteria)
    found: list[int] = []
    for i, c in enumerate(criteria, start=1):
        if c.passed:
            continue
        if (i in unjudged and some_judged) or _first_word(c.note) in MOTS_ACCORD:
            found.append(i)
    return found


def build_rejudge_suffix(indexes: list[int], criteria: list["CriterionResult"]) -> str:
    """Build the sentence appended to the message, naming the criteria to judge again."""
    lignes = "\n".join(f"{i}. {criteria[i - 1].criterion}" for i in indexes)
    return (
        "\n\n## Critères à rejuger\n"
        "Ta réponse précédente se contredisait sur ces critères (non jugés,"
        " ou refusés avec une note qui les dit satisfaits). Rejuge chacun"
        " d'eux, avec son `index`, et accorde `passed` à ta note :\n"
        f"{lignes}\n"
    )
