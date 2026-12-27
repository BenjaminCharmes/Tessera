"""Wire the `controleur` into the `controle` run — ticket-1138, ADR-101.

Le `controleur` juge pendant que l'app est servie (`Banc.pendant`) ; son
verdict se combine ensuite à l'issue mécanique : une issue `NON_JUGE` le
reste, une suite rouge fait `BLOQUANT`, sinon le verdict lu par schéma.
Sans rôle `controleur` déclaré dans `agents.json` (un humain l'écrit), rien
n'est jugé : `NON_JUGE`, jamais un repli sur un modèle par défaut.
"""
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, replace
from pathlib import Path

from tessera.config import settings
from tessera.services.agents.controleur import ControleurService, DemandeControle
from tessera.services.noyau.modeles_par_defaut import MODELE_PRODUCTION
from tessera.services.providers.agent_sdk import ClaudeAgentSDKProvider
from tessera.services.providers.base import LLMProvider
from tessera.services.providers.par_role import config_du_role
from tessera.services.verdicts.verdict_controle import VerdictControle, non_juge
from tessera.services.verification.controle_apres_file import ControleApresFile
from tessera.services.verification.controle_mecanique import IssueMecanique, ResultatSuite

ROLE = "controleur"
#: Les outils du `controleur` (spec § 2) : ni `Edit`, ni `WebFetch`, ni `WebSearch`.
OUTILS: tuple[str, ...] = ("Read", "Glob", "Grep", "Bash", "Write")
_TOURS_MAX = 200

#: Juge une file : demande, budget en dollars, durée en secondes.
Juge = Callable[[DemandeControle, float, float], Awaitable[VerdictControle]]


@dataclass
class Seance:
    """What the controller returned while the app was served."""

    verdict: VerdictControle | None = None


def juge_du_projet(project_path: Path, cwd: Path, compte_agent: bool, sur_cout: Callable[[float], None]) -> Juge | None:
    """The real controller when the project declares the role ; None otherwise."""
    config = config_du_role(project_path, ROLE)
    if config is None:
        return None

    def fabrique(budget: float) -> LLMProvider:
        return ClaudeAgentSDKProvider(
            max_turns=_TOURS_MAX, max_budget_usd=budget, allowed_tools=list(OUTILS), racine_ecriture=cwd,
            compte_agent=compte_agent, compte_exige=compte_agent,
        )

    service = ControleurService(fabrique, settings.ide_prompts_dir, config.model or MODELE_PRODUCTION, sur_cout)
    return service.juger


def pendant_du_juge(
    juge: Juge | None, config: ControleApresFile, tickets: Sequence[str], cwd: Path, scratch: Path, seance: Seance,
) -> Callable[[str, tuple[ResultatSuite, ...]], Awaitable[None]]:
    """The hook `Banc.pendant` runs with the app's URL and the suites."""
    async def pendant(url: str, suites: tuple[ResultatSuite, ...]) -> None:
        if juge is None:
            seance.verdict = non_juge(f"rôle `{ROLE}` non déclaré dans agents.json", suites)
            return
        captures = scratch / "controleur"
        captures.mkdir(parents=True, exist_ok=True)
        demande = DemandeControle(
            tickets=tuple(tickets), url=url, ecrans=config.ecrans, largeurs=config.largeurs,
            cwd=cwd, scratch=captures, suites=suites,
        )
        seance.verdict = await juge(demande, config.budget_usd, float(config.duree_max_min * 60))

    return pendant


def verdict_final(issue: IssueMecanique, seance: Seance) -> VerdictControle:
    """Combine the mechanical outcome and the controller's verdict."""
    if issue.non_juge is not None:
        return non_juge(issue.non_juge, issue.suites)
    rouges = [s for s in issue.suites if not s.ok]
    if seance.verdict is None:
        base = non_juge("le controleur n'a rendu aucun verdict", issue.suites)
    else:
        base = replace(seance.verdict, suites=issue.suites)
    if rouges:
        noms = ", ".join(s.nom for s in rouges)
        return replace(base, verdict="BLOQUANT", raison=f"suite(s) rouge(s) : {noms}. {base.raison}".strip())
    return base
