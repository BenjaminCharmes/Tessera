"""Which values `donnees.env` of the after-queue check may carry — ticket-1137, ADR-101.

Une valeur d'environnement de l'app servie ne nomme que ce que Tessera a fait
naître pour le contrôle : un chemin sous `{dossier_donnees}`, ou une URL vers
`127.0.0.1`. Tout le reste refuse la déclaration entière (ADR-037) : rien ne se
devine, et une base réelle ne s'atteint pas par une variable mal écrite.

Une valeur nue (`1`, `test`, `controle`), sans séparateur de chemin ni `:`,
n'est ni un chemin ni une URL et passe telle quelle.
"""
import re
from collections.abc import Mapping
from urllib.parse import urlsplit

#: Jeton remplacé par le dossier neuf des données, sous le scratch du run.
JETON_DONNEES = "{dossier_donnees}"
#: Le seul hôte qu'une URL déclarée peut viser.
HOTE_LOCAL = "127.0.0.1"
#: Une valeur sans séparateur de chemin, sans `:` et sans `@`.
_VALEUR_NUE = re.compile(r"^[^/\\:@]*$")
#: Noms refusés : PATH vient de la chaîne d'outils (ADR-086).
_NOMS_INTERDITS = frozenset({"path"})


def _chemin_sous_les_donnees(chemin: str) -> bool:
    """True when `chemin` starts with the data token and never climbs out of it."""
    if not chemin.startswith(JETON_DONNEES):
        return False
    reste = chemin[len(JETON_DONNEES):]
    if reste and reste[0] not in "/\\":
        return False
    segments = re.split(r"[/\\]", reste)
    return ".." not in segments and JETON_DONNEES not in reste


def _url_sure(valeur: str) -> bool:
    """An URL is safe on `127.0.0.1`, or with no host and a path under the data."""
    try:
        parties = urlsplit(valeur)
        hote = parties.hostname
    except ValueError:
        return False
    if parties.netloc:
        return hote == HOTE_LOCAL
    # `sqlite:///{dossier_donnees}/x.db` : pas d'hôte, le chemin suit le `/`.
    return _chemin_sous_les_donnees(parties.path.removeprefix("/"))


def valeur_sure(valeur: str) -> bool:
    """True when an env value names nothing outside the data folder or `127.0.0.1`."""
    if "://" in valeur:
        return _url_sure(valeur)
    if JETON_DONNEES not in valeur and _VALEUR_NUE.match(valeur):
        return True
    return _chemin_sous_les_donnees(valeur)


def env_des_donnees(brut: object) -> tuple[tuple[str, str], ...] | None:
    """Read `donnees.env` ; None as soon as one entry is unusable or unsafe."""
    if brut is None:
        return ()
    if not isinstance(brut, Mapping):
        return None
    lues: list[tuple[str, str]] = []
    for nom, valeur in brut.items():
        if not isinstance(nom, str) or not nom.strip() or not isinstance(valeur, str):
            return None
        if nom.lower() in _NOMS_INTERDITS or not valeur_sure(valeur):
            return None
        lues.append((nom, valeur))
    return tuple(lues)
