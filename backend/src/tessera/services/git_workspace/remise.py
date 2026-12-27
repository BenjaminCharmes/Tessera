"""Reading `git status --porcelain -z` into repository-root paths — ticket-1141."""

from tessera.services.git_workspace.chemins import _is_orchestrator_artifact_path, _is_run_policy_path

#: Statuts dont l'entrée `-z` est suivie du chemin d'origine.
_AVEC_ORIGINE = frozenset("RC")


def chemins_modifies_depuis_racine(sortie: str, prefixe: str) -> list[str]:
    """Tracked modified paths, relative to the repository root.

    `git status` donne ses chemins depuis la racine du dépôt, même sous
    `git_root: ancestor`, où le lot de documentation écrit hors du projet.
    Les garder ainsi permet de les désigner sans ambiguïté par `:(top)`.
    Le suivi de Tessera et les fichiers de politique du run, jugés relatifs
    au projet comme dans `dirty_files`, sont écartés.
    """
    entrees = sortie.split("\0")
    chemins: list[str] = []
    i = 0
    while i < len(entrees):
        entree = entrees[i]
        i += 1
        if len(entree) < 4:  # noqa: PLR2004 — « XY chemin »
            continue
        if entree[0] in _AVEC_ORIGINE:
            i += 1
        chemin = entree[3:]
        relatif = chemin[len(prefixe):] if prefixe and chemin.startswith(prefixe) else chemin
        if not _is_orchestrator_artifact_path(relatif) and not _is_run_policy_path(relatif):
            chemins.append(chemin)
    return chemins
