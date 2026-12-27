"""A human lifts a closed gate — ticket-1139, ADR-101, spec § 4.

Seule la route `POST /api/v1/controles/{id}/lever`, derrière un `Origin`
déclaré (ADR-075), appelle `lever` ; aucun agent ne l'appelle (ADR-031). La
levée vaut pour le SHA du contrôle et ne porte que sur le dernier : un contrôle
ultérieur la remplace. Elle s'écrit dans l'état, dans le rapport et dans
`memory/pipeline-log.md`. Un défaut marqué faux positif part aussi dans
`memory/controles/faux-positifs.jsonl`, que la mesure du ticket-1140 relit.
"""
import json
from dataclasses import replace
from pathlib import Path

from tessera.services.noyau.journal_pipeline import ajouter_ligne
from tessera.services.verification.etat_controle import DOSSIER_ETATS, EtatControle, Levee, chemin_etat, dernier_etat, ecrire_etat, lire_etat, maintenant
from tessera.utils.logger import get_logger

_logger = get_logger(__name__)

MOTIF_MIN = 20
JOURNAL = "memory/pipeline-log.md"
FAUX_POSITIFS = f"{DOSSIER_ETATS}/faux-positifs.jsonl"


class LeveeRefusee(ValueError):
    """The override cannot be written: the message says why."""


class ControleInconnu(LeveeRefusee):
    """No readable check carries this id."""


def _verifier(project_path: Path, controle_id: str, motif: str, faux_positifs: tuple[str, ...]) -> EtatControle:
    if len(motif.strip()) < MOTIF_MIN:
        raise LeveeRefusee(f"motif de levée trop court : {MOTIF_MIN} caractères au moins")
    etat = lire_etat(chemin_etat(project_path, controle_id)) if "/" not in controle_id and "\\" not in controle_id else None
    if etat is None:
        raise ControleInconnu(f"contrôle inconnu : {controle_id}")
    if not etat.rapport.startswith(f"{DOSSIER_ETATS}/") or ".." in Path(etat.rapport).parts:
        raise LeveeRefusee(f"rapport hors de {DOSSIER_ETATS} : {etat.rapport}")
    dernier = dernier_etat(project_path)
    if dernier is None or dernier.id != etat.id:
        raise LeveeRefusee(f"`{controle_id}` n'est plus le dernier contrôle : un contrôle ultérieur l'a remplacé")
    inconnus = sorted(set(faux_positifs) - {d.id for d in etat.defauts})
    if inconnus:
        raise LeveeRefusee(f"défauts absents du contrôle : {', '.join(inconnus)}")
    return etat


def _journaliser_faux_positifs(project_path: Path, etat: EtatControle, levee: Levee) -> None:
    if not levee.faux_positifs:
        return
    gravites = {d.id: d.gravite for d in etat.defauts}
    chemin = project_path / FAUX_POSITIFS
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("a", encoding="utf-8") as f:
        for defaut in levee.faux_positifs:
            f.write(json.dumps({
                "controle": etat.id, "sha": etat.sha, "defaut": defaut, "gravite": gravites[defaut],
                "faux_positif": True, "motif": levee.motif, "date": levee.date,
            }, ensure_ascii=False) + "\n")
    _logger.info("controle_faux_positif", extra={"controle": etat.id, "defauts": list(levee.faux_positifs)})


def _ecrire_dans_le_rapport(project_path: Path, etat: EtatControle, levee: Levee) -> None:
    rapport = project_path / etat.rapport
    faux = f" — faux positifs : {', '.join(levee.faux_positifs)}" if levee.faux_positifs else ""
    with rapport.open("a", encoding="utf-8") as f:
        f.write(f"\n## Levée\n\n- {levee.date} — pour `{levee.sha}` — {levee.motif}{faux}\n")


def lever(project_path: Path, controle_id: str, motif: str, faux_positifs: tuple[str, ...] = ()) -> EtatControle:
    """Record a human override of the check `controle_id` ; raises `LeveeRefusee`."""
    etat = _verifier(project_path, controle_id, motif, faux_positifs)
    levee = Levee(sha=etat.sha, motif=motif.strip(), date=maintenant(), faux_positifs=tuple(faux_positifs))
    leve = replace(etat, levee=levee)
    ecrire_etat(project_path, leve)
    _ecrire_dans_le_rapport(project_path, etat, levee)
    _journaliser_faux_positifs(project_path, etat, levee)
    ajouter_ligne(
        project_path / JOURNAL,
        f"[controle] levée de `{etat.id}` ({etat.verdict}) pour {etat.sha[:7]} : {levee.motif}",
    )
    return leve
