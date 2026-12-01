"""Copie les règles d'interface communes dans chaque projet — ticket-1065.

    python scripts/regles_ui_sync.py [--check] [--projet nom ...] [--racine chemin]

Lit `design/regles/regles-ui.md`, en calcule l'empreinte (sha256, 12 caractères),
puis, pour chaque projet de `projects/` qui a un `memory/design.md` :
- écrit `memory/regles-ui.md` (en-tête avec l'empreinte, puis le texte source) ;
- pose ou remplace, juste après le premier titre de `design.md`, un bloc délimité
  qui renvoie à cette copie. Le reste de `design.md` n'est jamais modifié.

`--check` n'écrit rien et sort en code 1 en listant les projets à mettre à jour.
Le script n'écrit que des fichiers : aucune opération git.
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path

SOURCE = Path("design") / "regles" / "regles-ui.md"
DEBUT = "<!-- regles-ui:debut -->"
FIN = "<!-- regles-ui:fin -->"
_BLOC = re.compile(re.escape(DEBUT) + r".*?" + re.escape(FIN), re.DOTALL)
_TITRE = re.compile(r"^#{1,6}[ \t].*(?:\r\n|\n|$)", re.MULTILINE)


def empreinte(texte: str) -> str:
    """First 12 hex characters of the sha256 of `texte`."""
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()[:12]


def _lire(chemin: Path) -> str:
    return chemin.read_bytes().decode("utf-8")


def _ecrire(chemin: Path, texte: str) -> None:
    chemin.write_bytes(texte.encode("utf-8"))


def copie_attendue(source: str) -> str:
    """Content of `memory/regles-ui.md`: header line, blank line, source text."""
    entete = (
        "Copie de `design/regles/regles-ui.md` de Tessera, empreinte "
        f"`{empreinte(source)}`. Ne pas modifier ici : corriger la source puis relancer le script."
    )
    return f"{entete}\n\n{source}"


def bloc_attendu(source: str) -> str:
    """The delimited block that points a charter to the common rules."""
    return (
        f"{DEBUT}\n"
        f"Les règles d'interface communes sont dans `memory/regles-ui.md` (empreinte `{empreinte(source)}`).\n"
        "Cette charte les précise sans les contredire.\n"
        f"{FIN}"
    )


def design_attendu(design: str, bloc: str) -> str:
    """`design` with the block replaced, or inserted right after the first title."""
    if _BLOC.search(design):
        return _BLOC.sub(lambda _m: bloc, design, count=1)
    titre = _TITRE.search(design)
    if titre is None:
        return f"{bloc}\n\n{design}"
    fin = titre.end()
    saut = "" if titre.group(0).endswith("\n") else "\n"
    return f"{design[:fin]}{saut}\n{bloc}\n{design[fin:]}"


def projets_cibles(racine: Path, noms: list[str]) -> list[Path]:
    """Project folders with a `memory/design.md`, limited to `noms` when given."""
    dossier = racine / "projects"
    if not dossier.is_dir():
        return []
    candidats = sorted(p for p in dossier.iterdir() if p.is_dir())
    if noms:
        candidats = [p for p in candidats if p.name in noms]
    return [p for p in candidats if (p / "memory" / "design.md").is_file()]


def _etat(projet: Path, source: str) -> tuple[str, str, str, str]:
    """(copy path text, expected copy, current design, expected design)."""
    copie = projet / "memory" / "regles-ui.md"
    courant = _lire(projet / "memory" / "design.md")
    voulu = design_attendu(courant, bloc_attendu(source))
    return str(copie), copie_attendue(source), courant, voulu


def synchroniser(projet: Path, source: str, ecrire: bool) -> bool:
    """True when the project was out of date; writes the fixes only if `ecrire`."""
    chemin_copie, copie, courant, voulu = _etat(projet, source)
    copie_path = Path(chemin_copie)
    copie_ok = copie_path.is_file() and _lire(copie_path) == copie
    design_ok = courant == voulu
    if ecrire and not copie_ok:
        _ecrire(copie_path, copie)
    if ecrire and not design_ok:
        _ecrire(projet / "memory" / "design.md", voulu)
    return not (copie_ok and design_ok)


def main(argv: list[str] | None = None) -> int:
    parseur = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parseur.add_argument("--check", action="store_true")
    parseur.add_argument("--projet", action="append", default=[])
    parseur.add_argument("--racine", type=Path, default=Path(__file__).resolve().parent.parent)
    args = parseur.parse_args(argv)
    chemin_source = args.racine / SOURCE
    if not chemin_source.is_file():
        sys.stderr.write(f"source introuvable : {chemin_source}\n")
        return 2
    source = _lire(chemin_source)
    perimes = [
        p.name for p in projets_cibles(args.racine, args.projet)
        if synchroniser(p, source, ecrire=not args.check)
    ]
    if args.check and perimes:
        sys.stdout.write("périmés : " + ", ".join(perimes) + "\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
