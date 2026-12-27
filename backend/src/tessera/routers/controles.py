"""Lift a closed after-queue check gate — ticket-1139, ADR-101.

`POST /api/v1/controles/{id}/lever` : `auth.py` exige un `Origin` déclaré
avant d'arriver ici (ADR-075), et aucun agent n'appelle cette route (ADR-031).
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from tessera.config import settings
from tessera.services.verification.levee_controle import MOTIF_MIN, ControleInconnu, LeveeRefusee, lever
from tessera.utils.project_id import validate_project_id

router = APIRouter(prefix="/controles", tags=["controles"])


class LeveeDemandee(BaseModel):
    """Body of a lift: the project, the reason, and the defects judged wrongly."""

    project_id: str = Field(max_length=100)
    motif: str = Field(min_length=MOTIF_MIN, max_length=2000)
    faux_positifs: list[str] = Field(default_factory=list, max_length=100)


class LeveeEcrite(BaseModel):
    """What was recorded."""

    controle_id: str
    sha: str
    verdict: str
    rapport: str
    faux_positifs: list[str]


@router.post("/{controle_id}/lever", response_model=LeveeEcrite)
async def lever_controle(controle_id: str, demande: LeveeDemandee) -> LeveeEcrite:
    """Record a human override of the latest check, for its SHA only."""
    if not validate_project_id(demande.project_id) or not validate_project_id(controle_id):
        raise HTTPException(status_code=422, detail="identifiant de projet ou de contrôle invalide")
    project_path = settings.ide_workspace_dir / demande.project_id
    if not project_path.is_dir():
        raise HTTPException(status_code=404, detail=f"projet inconnu : {demande.project_id}")
    try:
        etat = lever(project_path, controle_id, demande.motif, tuple(demande.faux_positifs))
    except ControleInconnu as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except LeveeRefusee as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return LeveeEcrite(
        controle_id=etat.id, sha=etat.sha, verdict=etat.verdict, rapport=etat.rapport,
        faux_positifs=list(etat.levee.faux_positifs) if etat.levee else [],
    )
