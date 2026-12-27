"""The `controleur` judges each ticket of a queue on the served app — ticket-1138.

Échec fermé (ADR-037, ADR-039) : exception, provider muet, sortie absente ou
hors schéma, ticket de la file sans entrée, budget ou durée épuisés donnent
`NON_JUGE`, que seul Tessera pose. Le budget et la durée bornent l'appel en
deux temps : l'examen reçoit 80 % de l'un et de l'autre ; s'il ne rend pas de
verdict, une seconde question donne l'ordre de conclure avec ce qui reste, en
reprenant la session quand il y en a une, sinon depuis les notes du scratch.
Une sortie contradictoire vaut une seule seconde question, définitive (ADR-098).
"""
import asyncio
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from tessera.services.noyau.prompt_loader import load_system_prompt
from tessera.services.providers.base import LLMProvider, ProviderResult
from tessera.services.verdicts.controle_schema import VERDICT_CONTROLE_SCHEMA
from tessera.services.verdicts.verdict_controle import HorsSchema, VerdictControle, appliquer_les_regles, contradictions, non_juge, relire
from tessera.services.verification.controle_mecanique import ResultatSuite
from tessera.utils.logger import get_logger

_logger = get_logger(__name__)

PROMPT = "controleur.md"
#: La part du budget et de la durée laissée à l'examen avant l'ordre de conclure.
PART_EXAMEN = 0.8
_MAX_TOKENS = 8192

#: Bâtit le provider d'un appel, borné à ce budget en dollars.
FabriqueProvider = Callable[[float], LLMProvider]


@dataclass(frozen=True)
class DemandeControle:
    """What the controller checks: the queue's tickets on the app at `url`."""

    tickets: tuple[str, ...]
    url: str
    ecrans: tuple[str, ...]
    largeurs: tuple[int, ...]
    cwd: Path
    scratch: Path
    suites: tuple[ResultatSuite, ...] = ()


def message_initial(demande: DemandeControle) -> str:
    """The user message: tickets, app, screens, widths, and the suites' outcome."""
    suites = "\n".join(f"- `{s.nom}` : {'verte' if s.ok else f'rouge (code {s.code})'}" for s in demande.suites)
    return (
        f"## Tickets de la file\n{chr(10).join(f'- {t}' for t in demande.tickets)}\n\n"
        f"## App servie\n{demande.url} — aucun autre hôte.\n\n"
        f"## Écrans déclarés\n{', '.join(demande.ecrans) or '(aucun : pars de /)'}\n\n"
        f"## Largeurs déclarées\n{', '.join(f'{w} px' for w in demande.largeurs) or '(aucune : 390 et 1536 px)'}\n\n"
        f"## Suites lancées par Tessera\n{suites or '(aucune)'}\n\n"
        f"## Scratch du run\n{demande.scratch.as_posix()} — captures et `notes.md`, hors du dépôt.\n"
    )


def ordre_de_conclure(scratch: Path, avec_session: bool) -> str:
    """The order sent at 80 % of the budget or the duration."""
    source = "ce que tu as déjà vu" if avec_session else f"tes notes de `{scratch.as_posix()}/notes.md`"
    return (
        "\n\n## Ordre de conclure\nLe budget ou la durée du contrôle sont presque épuisés."
        f" N'ouvre plus d'écran : rends maintenant ton verdict structuré à partir de {source},"
        " chaque ticket non vu marqué `non_verifie`, et écris les fiches des défauts déjà reproduits.\n"
    )


def suffixe_de_rejugement(trouvees: list[str]) -> str:
    """The second question, naming what contradicted itself."""
    lignes = "\n".join(f"- {t}" for t in trouvees)
    return (
        "\n\n## Réponse à rejuger\nTa réponse précédente se contredisait :\n"
        f"{lignes}\nRends à nouveau le verdict structuré entier, accordé à tes preuves.\n"
    )


class ControleurService:
    """Ask the controller, bounded by budget and duration, and read its verdict."""

    def __init__(
        self, fabrique: FabriqueProvider, prompts_dir: Path, model: str,
        sur_cout: Callable[[float], None] | None = None,
    ) -> None:
        self._fabrique = fabrique
        self._prompts_dir = prompts_dir
        self._model = model
        self._sur_cout = sur_cout
        self.depense_usd = 0.0

    async def _appel(self, user: str, cwd: Path, budget: float, duree_s: float, session: str | None) -> ProviderResult | None:
        """One bounded call ; None on timeout. Other exceptions propagate."""
        provider = self._fabrique(budget)
        system = load_system_prompt(self._prompts_dir, PROMPT)
        # `session` seulement quand il y en a une : un double de test qui ne
        # sait pas reprendre ne la voit jamais (contrat de `LLMProvider`).
        appel = provider.complete(
            system=system, user=user, model=self._model, max_tokens=_MAX_TOKENS, cwd=cwd,
            schema=VERDICT_CONTROLE_SCHEMA, session=session,
        ) if session else provider.complete(
            system=system, user=user, model=self._model, max_tokens=_MAX_TOKENS, cwd=cwd,
            schema=VERDICT_CONTROLE_SCHEMA,
        )
        try:
            resultat = await asyncio.wait_for(appel, timeout=duree_s)
        except TimeoutError:
            # Le coût d'un appel coupé est inconnu : sa part allouée compte comme
            # dépensée, sinon la question suivante repartirait du budget entier.
            self._compter(budget)
            return None
        # Coût non rapporté : même borne prudente que pour un appel coupé.
        self._compter(resultat.cost_usd if resultat.cost_usd is not None else budget)
        return resultat

    def _compter(self, cout: float) -> None:
        self.depense_usd += cout
        if self._sur_cout is not None:
            self._sur_cout(self.depense_usd)

    async def _examiner(self, demande: DemandeControle, budget: float, duree_s: float) -> ProviderResult | None:
        """The examination, then the order to conclude if it gave no answer."""
        user = message_initial(demande)
        boucle = asyncio.get_running_loop()
        fin = boucle.time() + duree_s
        premier = await self._appel(user, demande.cwd, budget * PART_EXAMEN, duree_s * PART_EXAMEN, None)
        if premier is not None and premier.structured:
            return premier
        session = premier.session_id if premier is not None else None
        reste_budget, reste_duree = budget - self.depense_usd, fin - boucle.time()
        if reste_budget <= 0 or reste_duree <= 0:
            return None
        _logger.info("controleur_ordre_de_conclure", extra={"depense_usd": self.depense_usd})
        suite = user + ordre_de_conclure(demande.scratch, session is not None)
        return await self._appel(suite, demande.cwd, reste_budget, reste_duree, session)

    async def _lire(self, resultat: ProviderResult | None, demande: DemandeControle) -> VerdictControle:
        if resultat is None:
            return non_juge("budget ou durée épuisés avant un verdict", demande.suites)
        try:
            lu = relire(resultat.structured)
        except HorsSchema as exc:
            return non_juge(f"sortie hors schéma : {exc}", demande.suites)
        return lu

    async def juger(self, demande: DemandeControle, budget_usd: float, duree_s: float) -> VerdictControle:
        """Judge the queue ; never raise, `NON_JUGE` on any failure."""
        try:
            return await self._juger(demande, budget_usd, duree_s)
        except Exception as exc:  # noqa: BLE001 — échec fermé (ADR-039)
            _logger.warning("controleur_echoue", extra={"erreur": str(exc)})
            return non_juge(f"appel du controleur en échec : {exc}", demande.suites)

    async def _juger(self, demande: DemandeControle, budget_usd: float, duree_s: float) -> VerdictControle:
        boucle = asyncio.get_running_loop()
        fin = boucle.time() + duree_s
        resultat = await self._examiner(demande, budget_usd, duree_s)
        lu = await self._lire(resultat, demande)
        if lu.verdict == "NON_JUGE" or resultat is None:
            return lu
        trouvees = contradictions(lu)
        if trouvees:
            reste_budget, reste_duree = budget_usd - self.depense_usd, fin - boucle.time()
            if reste_budget <= 0 or reste_duree <= 0:
                return non_juge("sortie contradictoire, plus de budget pour la rejuger", demande.suites)
            suite = message_initial(demande) + suffixe_de_rejugement(trouvees)
            second = await self._appel(suite, demande.cwd, reste_budget, reste_duree, resultat.session_id)
            lu = await self._lire(second, demande)
            if lu.verdict == "NON_JUGE" or contradictions(lu):
                return non_juge("sortie encore contradictoire après la seconde question", demande.suites)
        return appliquer_les_regles(lu, demande.tickets, demande.suites)
