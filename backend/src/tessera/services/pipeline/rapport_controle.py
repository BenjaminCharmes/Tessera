"""The check's report, its write perimeter and its closing event — ticket-1138.

Le `controleur` n'écrit que `memory/controles/**` et des fiches sous
`tickets/todo/` (ADR-101) : tout autre chemin changé dans l'arbre de contrôle
met le run en `blocked` (ADR-084), et rien n'en est repris. Sinon ses fichiers
sont recopiés dans le projet avant que l'arbre détaché ne disparaisse.
Le rapport est écrit par Tessera, depuis le verdict structuré : il existe
même quand rien n'a été jugé, avec la cause.
"""
import shutil
from dataclasses import dataclass
from pathlib import Path

from tessera.services.noyau.event_hub import EventHub
from tessera.services.noyau.pipeline_events import EventType, OrchestratorEvent
from tessera.services.verdicts.verdict_controle import VerdictControle
from tessera.services.verification.etat_controle import DefautEtat, EtatControle, ecrire_etat, maintenant
from tessera.services.worktrees.temporary_worktree import run_git

#: Les seuls chemins, relatifs au projet, où le `controleur` écrit.
CHEMINS_ADMIS: tuple[str, ...] = ("memory/controles/", "tickets/todo/")
DOSSIER_RAPPORTS = "memory/controles"
STATUT_BLOQUE = "blocked"
STATUT_TERMINE = "termine"


@dataclass(frozen=True)
class Perimetre:
    """What the controller changed: paths kept, and paths that block the run."""

    admis: tuple[str, ...] = ()
    refuses: tuple[str, ...] = ()


def _chemins_changes(sortie: str) -> list[str]:
    """Paths of `git status --porcelain -z`, both sides of a rename."""
    entrees = [e for e in sortie.split("\0") if e]
    chemins: list[str] = []
    i = 0
    while i < len(entrees):
        statut, chemin = entrees[i][:2], entrees[i][3:]
        chemins.append(chemin)
        if "R" in statut or "C" in statut:
            i += 1
            if i < len(entrees):
                chemins.append(entrees[i])
        i += 1
    return chemins


def _etat_force(relatif: str) -> bool:
    """A state file the gates read (ticket-1139): Tessera writes it, never the controller."""
    return relatif.startswith(f"{DOSSIER_RAPPORTS}/") and relatif.lower().endswith((".json", ".jsonl"))


def classer(chemins: list[str], prefixe_projet: str) -> Perimetre:
    """Split repo-relative paths into those the controller may write and the rest."""
    admis: list[str] = []
    refuses: list[str] = []
    for chemin in chemins:
        relatif = chemin[len(prefixe_projet):] if chemin.startswith(prefixe_projet) else None
        sur = relatif is not None and ".." not in Path(relatif).parts
        if sur and relatif is not None and relatif.startswith(CHEMINS_ADMIS) and not _etat_force(relatif):
            admis.append(relatif)
        else:
            refuses.append(chemin)
    return Perimetre(admis=tuple(admis), refuses=tuple(refuses))


async def perimetre_du_diff(racine: Path, projet_dans_arbre: Path) -> Perimetre:
    """Read what changed in the check's worktree, against `CHEMINS_ADMIS`."""
    sortie = await run_git(racine, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    relatif = projet_dans_arbre.resolve().relative_to(racine.resolve()).as_posix()
    prefixe = "" if relatif == "." else f"{relatif}/"
    return classer(_chemins_changes(sortie), prefixe)


def recopier(admis: tuple[str, ...], source: Path, cible: Path) -> list[str]:
    """Copy the controller's files from the worktree into the project."""
    copies: list[str] = []
    for relatif in admis:
        origine = source / relatif
        if not origine.is_file() or origine.is_symlink():
            continue  # supprimé ou lien : rien à reprendre
        destination = cible / relatif
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(origine, destination)
        copies.append(relatif)
    return copies


def _lignes(verdict: VerdictControle) -> list[str]:
    lignes = [f"- suite `{s.nom}` : {'verte' if s.ok else f'rouge (code {s.code})'}" for s in verdict.suites]
    lignes += [f"- {t.ticket} — tenu : {t.tenu} — {t.preuve}" for t in verdict.tickets]
    lignes += [
        f"- défaut `{d.id}` ({d.gravite}) — {d.ecran}"
        f"{f' à {d.largeur_px} px' if d.largeur_px else ''} — reproduit : {'oui' if d.reproduit else 'non'}"
        f" — origine : {d.ticket_origine or 'aucune'} — {d.preuve or '(sans preuve)'}"
        for d in verdict.defauts
    ]
    return lignes + [f"- non vérifié : {n}" for n in verdict.non_verifie]


def ecrire_rapport(project_path: Path, file_id: str, sha: str, verdict: VerdictControle, statut: str) -> str:
    """Write `memory/controles/<file>-<sha7>.md` ; returns its project-relative path."""
    relatif = f"{DOSSIER_RAPPORTS}/{file_id}-{sha[:7]}.md"
    chemin = project_path / relatif
    chemin.parent.mkdir(parents=True, exist_ok=True)
    texte = [
        f"# Contrôle après file `{file_id}`", "",
        f"- SHA contrôlé : `{sha}`", f"- Verdict : **{verdict.verdict}**", f"- Run : {statut}",
    ]
    if verdict.raison:
        texte.append(f"- Cause : {verdict.raison}")
    texte += ["", "## Détail", "", *(_lignes(verdict) or ["- (rien)"]), ""]
    chemin.write_text("\n".join(texte), encoding="utf-8")
    # Les portes lisent cet état, jamais le texte ci-dessus (ticket-1139).
    ecrire_etat(project_path, EtatControle(
        id=f"{file_id}-{sha[:7]}", sha=sha, verdict=verdict.verdict, date=maintenant(), rapport=relatif,
        defauts=tuple(DefautEtat(id=d.id, gravite=d.gravite) for d in verdict.defauts),
    ))
    return relatif


async def publier_fin(
    hub: EventHub, *, run_id: str, project_id: str, controle_id: str,
    verdict: VerdictControle, rapport: str, statut: str,
) -> None:
    """Announce `controle_termine` on the observation channel (ADR-041)."""
    await hub.publish(OrchestratorEvent(
        type=EventType.CONTROLE_TERMINE, ticket_id=controle_id, run_id=run_id, project_id=project_id,
        data={"verdict": verdict.verdict, "rapport": rapport, "statut": statut, "raison": verdict.raison},
    ))
