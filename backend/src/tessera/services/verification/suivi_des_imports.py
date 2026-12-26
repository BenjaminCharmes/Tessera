"""Follow the relative imports of a test file, three levels deep (ticket-1130).

Un test qui expire parce que le run a changé le code qu'il exerce n'est pas
« hors du diff » : la frontière suit les imports du test, pas seulement son
voisin de même nom. Un fichier illisible ou un import non résolu ne rend rien ;
rien n'est lu hors de la racine donnée.
"""
import re
from pathlib import Path

PROFONDEUR_MAX = 3
_TAILLE_MAX = 500_000
_EXTENSIONS_TS = (".ts", ".tsx", ".js", ".jsx")
_IMPORT_TS = re.compile(r"""(?:\bfrom|\bimport)\s*\(?\s*['"](\.{1,2}/[^'"]*)['"]""")
_FROM_PY = re.compile(r"^\s*from\s+(\.*[\w.]*)\s+import\s+\(?([^#]*)", re.MULTILINE)
_IMPORT_PY = re.compile(r"^\s*import\s+([\w.]+(?:\s*,\s*[\w.]+)*)", re.MULTILINE)


def _lire(fichier: Path) -> str:
    try:
        with fichier.open(encoding="utf-8") as flux:
            return flux.read(_TAILLE_MAX)
    except (OSError, UnicodeDecodeError):
        return ""


def _dans(chemin: Path, racine: Path) -> Path | None:
    """The resolved file when it is a file under ``racine``; else None."""
    try:
        resolu = chemin.resolve()
    except OSError:
        return None
    return resolu if resolu.is_file() and resolu.is_relative_to(racine) else None


def _resoudre_ts(dossier: Path, cible: str, racine: Path) -> Path | None:
    base = dossier / cible
    candidats = [base, *(Path(f"{base}{e}") for e in _EXTENSIONS_TS)]
    candidats += [base / f"index{e}" for e in _EXTENSIONS_TS]
    for candidat in candidats:
        trouve = _dans(candidat, racine)
        if trouve is not None:
            return trouve
    return None


def _imports_ts(fichier: Path, texte: str, racine: Path) -> set[Path]:
    trouves = (_resoudre_ts(fichier.parent, c, racine) for c in _IMPORT_TS.findall(texte))
    return {f for f in trouves if f is not None}


def _module_py(bases: list[Path], parties: list[str], racine: Path) -> set[Path]:
    if not parties:
        return set()
    for base in bases:
        chemin = base.joinpath(*parties)
        for candidat in (chemin.with_name(chemin.name + ".py"), chemin / "__init__.py"):
            trouve = _dans(candidat, racine)
            if trouve is not None:
                return {trouve}
    return set()


def _bases_py(fichier: Path, module: str, base_projet: Path) -> tuple[list[Path], list[str]]:
    """Search folders and dotted parts of ``module``, relative imports included."""
    points = len(module) - len(module.lstrip("."))
    parties = [p for p in module.lstrip(".").split(".") if p]
    if points == 0:
        return [base_projet, base_projet / "src"], parties
    dossier = fichier.parent
    for _ in range(points - 1):
        dossier = dossier.parent
    return [dossier], parties


def _imports_py(fichier: Path, texte: str, base_projet: Path, racine: Path) -> set[Path]:
    trouves: set[Path] = set()
    for module, noms in _FROM_PY.findall(texte):
        bases, parties = _bases_py(fichier, module, base_projet)
        trouves |= _module_py(bases, parties, racine)
        # `from app import y` : y peut être un module ; un alias ne se résout pas, sans effet.
        for nom in re.findall(r"\w+", noms):
            trouves |= _module_py(bases, [*parties, nom], racine)
    for groupe in _IMPORT_PY.findall(texte):
        for module in re.split(r"\s*,\s*", groupe):
            bases, parties = _bases_py(fichier, module, base_projet)
            trouves |= _module_py(bases, parties, racine)
    return trouves


def _imports(fichier: Path, base_projet: Path, racine: Path) -> set[Path]:
    texte = _lire(fichier)
    if fichier.suffix == ".py":
        return _imports_py(fichier, texte, base_projet, racine)
    return _imports_ts(fichier, texte, racine)


def _base_du_test(fichier: str, racine: Path) -> Path | None:
    for base in (racine, racine / "frontend", racine / "backend"):
        if _dans(base / fichier, racine) is not None:
            return base
    return None


def fichiers_importes(fichier: str, racine: Path, profondeur: int = PROFONDEUR_MAX) -> set[str]:
    """Files reached from ``fichier`` within ``profondeur`` import levels, relative to ``racine``.

    ``fichier`` is read under ``racine``, ``racine/frontend`` or ``racine/backend``;
    Python absolute imports resolve under that folder and its ``src``.
    """
    racine = racine.resolve()
    base = _base_du_test(fichier, racine)
    if base is None:
        return set()
    depart = (base / fichier).resolve()
    vus: set[Path] = {depart}
    front = {depart}
    for _ in range(profondeur):
        front = {f for courant in front for f in _imports(courant, base, racine)} - vus
        vus |= front
    return {f.relative_to(racine).as_posix() for f in vus - {depart}}
