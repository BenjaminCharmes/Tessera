"""Borner le diff envoyé à l'audit sécurité et au validateur — ticket-1115.

Une coupe brute à 120 000 caractères taisait les derniers fichiers : l'auditeur
rendait `PASS` sans savoir qu'il manquait quelque chose. Au-delà du budget, on
garde des fichiers entiers et on nomme les autres, pour qu'un juge outillé les
lise et qu'un juge sans outil sache au moins ce qu'il n'a pas vu.
"""
from tessera.services.git_workspace.diff_sections import borner, decouper, marqueur

_ENTETE = "diff --git "
_COUPE_PROSE = "[texte tronqué : {total} caractères, {budget} montrés]\n"


def _debut_des_sections(diff: str) -> int:
    """Index du premier en-tête `diff --git` en début de ligne, -1 sinon."""
    if diff.startswith(_ENTETE):
        return 0
    index = diff.find("\n" + _ENTETE)
    return index + 1 if index >= 0 else -1


def _couper_la_prose(texte: str, budget: int) -> str:
    fin = "" if texte[:budget].endswith("\n") else "\n"
    return texte[:budget] + fin + _COUPE_PROSE.format(total=len(texte), budget=budget)


def fichiers_non_montres(diff: str, budget: int) -> list[str]:
    """Return the files `borner_le_diff` would leave out for `budget`; empty if none would be."""
    # Même découpe que `borner_le_diff` : un juge sans outil sait ainsi, au
    # fichier près, ce qu'il n'a pas lu (ticket-1132).
    if len(diff) <= budget:
        return []
    debut = _debut_des_sections(diff)
    if debut < 0:
        return []
    preambule = diff[:debut][:budget]
    _, non_montres = borner(decouper(diff[debut:]), budget - len(preambule))
    return non_montres


def borner_le_diff(diff: str, budget: int) -> str:
    """Return the diff whole within `budget`, else whole file sections and a marker naming the rest."""
    if len(diff) <= budget:
        return diff
    debut = _debut_des_sections(diff)
    if debut < 0:
        return _couper_la_prose(diff, budget)
    # Le texte qui précède le premier fichier compte dans le budget ; s'il le
    # dépasse seul, aucun fichier ne tient et tous sont nommés.
    preambule = diff[:debut][:budget]
    sections = decouper(diff[debut:])
    gardees, non_montres = borner(sections, budget - len(preambule))
    if not non_montres:
        return preambule + gardees
    return preambule + gardees + marqueur(non_montres)
