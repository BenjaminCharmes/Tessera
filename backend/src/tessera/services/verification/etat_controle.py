"""The structured state of each after-queue check — ticket-1139, ADR-101.

Les portes lisent ce fichier, jamais le rapport Markdown (ADR-061) : un JSON
par contrôle, `memory/controles/<id>.json`, posé à côté de `<id>.md` par
Tessera. Il porte le SHA contrôlé, le verdict, les défauts et, s'il y en a
une, la levée humaine. Un fichier illisible ne compte pas : la porte de la
release, qui exige un rapport valide, reste alors fermée.
"""
import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

DOSSIER_ETATS = "memory/controles"


@dataclass(frozen=True)
class DefautEtat:
    """A defect as the gates and the measure need it: its id and its severity."""

    id: str
    gravite: str


@dataclass(frozen=True)
class Levee:
    """A human override, valid for the SHA of its check only."""

    sha: str
    motif: str
    date: str
    faux_positifs: tuple[str, ...] = ()


@dataclass(frozen=True)
class EtatControle:
    """What a gate reads of one check."""

    id: str
    sha: str
    verdict: str
    date: str
    rapport: str
    defauts: tuple[DefautEtat, ...] = ()
    levee: Levee | None = field(default=None)


def maintenant() -> str:
    """UTC timestamp, sortable as text."""
    return datetime.now(UTC).isoformat(timespec="microseconds")


def chemin_etat(project_path: Path, controle_id: str) -> Path:
    """`memory/controles/<id>.json` of the project."""
    return project_path / DOSSIER_ETATS / f"{controle_id}.json"


def ecrire_etat(project_path: Path, etat: EtatControle) -> None:
    """Write (or replace) the state of one check."""
    chemin = chemin_etat(project_path, etat.id)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(asdict(etat), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _levee(brut: object) -> Levee | None:
    if brut is None:
        return None
    if not isinstance(brut, dict):
        raise ValueError("levee")
    faux = brut.get("faux_positifs", [])
    if not isinstance(faux, list) or not all(isinstance(f, str) for f in faux):
        raise ValueError("faux_positifs")
    return Levee(sha=str(brut["sha"]), motif=str(brut["motif"]), date=str(brut["date"]), faux_positifs=tuple(faux))


def _depuis_json(brut: object) -> EtatControle:
    if not isinstance(brut, dict):
        raise ValueError("etat")
    defauts = brut.get("defauts", [])
    if not isinstance(defauts, list):
        raise ValueError("defauts")
    return EtatControle(
        id=str(brut["id"]), sha=str(brut["sha"]), verdict=str(brut["verdict"]),
        date=str(brut["date"]), rapport=str(brut["rapport"]),
        defauts=tuple(DefautEtat(id=str(d["id"]), gravite=str(d["gravite"])) for d in defauts),
        levee=_levee(brut.get("levee")),
    )


def lire_etat(chemin: Path) -> EtatControle | None:
    """One state file, or None when it cannot be read."""
    try:
        return _depuis_json(json.loads(chemin.read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def dernier_etat(project_path: Path) -> EtatControle | None:
    """The most recent readable check of the project, by its date."""
    dossier = project_path / DOSSIER_ETATS
    if not dossier.is_dir():
        return None
    etats = [e for e in (lire_etat(c) for c in dossier.glob("*.json")) if e is not None]
    return max(etats, key=lambda e: e.date, default=None)
