"""Read the controller's structured answer into a verdict — ticket-1138, ADR-101.

Le texte ne donne jamais le verdict (ADR-061) : seule la sortie validée par
`VERDICT_CONTROLE_SCHEMA` compte, relue ici champ par champ. Les règles de
lecture vivent en code, pas dans le prompt (spec § 4) :

- une suite rouge fait `BLOQUANT` ;
- un défaut `bloquant` sans `reproduit` ou sans preuve descend en `majeur` ;
- `OK` avec un ticket `non_verifie` et aucune ligne dans `non_verifie` devient
  `A_RELIRE` ;
- sortie absente, hors schéma, ou ticket de la file sans entrée : `NON_JUGE`.
"""
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from tessera.services.verdicts.controle_schema import GRAVITES, TENUS, VERDICTS_DU_MODELE
from tessera.services.verdicts.validator_contradiction import MOTS_ACCORD, _first_word
from tessera.services.verification.controle_mecanique import NON_JUGE, ResultatSuite


@dataclass(frozen=True)
class DefautControle:
    """A defect seen on screen, with the proof that makes it blocking."""

    id: str
    ticket_origine: str | None
    gravite: str
    ecran: str
    largeur_px: int | None
    reproduit: bool
    preuve: str


@dataclass(frozen=True)
class TicketControle:
    """Whether one ticket of the queue holds on screen."""

    ticket: str
    tenu: str
    preuve: str


@dataclass(frozen=True)
class VerdictControle:
    """The verdict Tessera keeps: the model's, after the reading rules."""

    verdict: str
    suites: tuple[ResultatSuite, ...] = ()
    tickets: tuple[TicketControle, ...] = ()
    defauts: tuple[DefautControle, ...] = ()
    non_verifie: tuple[str, ...] = ()
    #: Pourquoi Tessera a posé `NON_JUGE`, ou rétrogradé : jamais du modèle.
    raison: str = ""
    retrogrades: tuple[str, ...] = field(default=())


class HorsSchema(ValueError):
    """The structured answer does not match `VERDICT_CONTROLE_SCHEMA`."""


def non_juge(raison: str, suites: Sequence[ResultatSuite] = ()) -> VerdictControle:
    """The verdict only Tessera states: nothing was judged, and why."""
    return VerdictControle(verdict=NON_JUGE, suites=tuple(suites), raison=raison)


def _texte(entree: Mapping[str, Any], cle: str) -> str:
    valeur = entree.get(cle)
    if not isinstance(valeur, str):
        raise HorsSchema(f"`{cle}` n'est pas un texte")
    return valeur


def _defaut(entree: Any) -> DefautControle:
    if not isinstance(entree, dict) or entree.get("gravite") not in GRAVITES:
        raise HorsSchema("défaut illisible")
    origine, largeur, reproduit = entree.get("ticket_origine"), entree.get("largeur_px"), entree.get("reproduit")
    if origine is not None and not isinstance(origine, str):
        raise HorsSchema("`ticket_origine` illisible")
    if largeur is not None and (not isinstance(largeur, int) or isinstance(largeur, bool)):
        raise HorsSchema("`largeur_px` illisible")
    if not isinstance(reproduit, bool):
        raise HorsSchema("`reproduit` illisible")
    return DefautControle(
        id=_texte(entree, "id"), ticket_origine=origine, gravite=entree["gravite"],
        ecran=_texte(entree, "ecran"), largeur_px=largeur, reproduit=reproduit, preuve=_texte(entree, "preuve"),
    )


def _ticket(entree: Any) -> TicketControle:
    if not isinstance(entree, dict) or entree.get("tenu") not in TENUS:
        raise HorsSchema("ticket illisible")
    return TicketControle(ticket=_texte(entree, "ticket"), tenu=entree["tenu"], preuve=_texte(entree, "preuve"))


def _liste(sortie: Mapping[str, Any], cle: str) -> list[Any]:
    valeur = sortie.get(cle)
    if not isinstance(valeur, list):
        raise HorsSchema(f"`{cle}` absent ou illisible")
    return valeur


def relire(sortie: Mapping[str, Any] | None) -> VerdictControle:
    """Parse the structured answer as is ; raises `HorsSchema`."""
    if not sortie or sortie.get("verdict") not in VERDICTS_DU_MODELE:
        raise HorsSchema("sortie absente ou sans verdict admis")
    non_verifie = _liste(sortie, "non_verifie")
    if not all(isinstance(n, str) for n in non_verifie):
        raise HorsSchema("`non_verifie` illisible")
    return VerdictControle(
        verdict=sortie["verdict"],
        tickets=tuple(_ticket(t) for t in _liste(sortie, "tickets")),
        defauts=tuple(_defaut(d) for d in _liste(sortie, "defauts")),
        non_verifie=tuple(non_verifie),
    )


def contradictions(lu: VerdictControle) -> list[str]:
    """What the answer says against itself, read on structure only (ADR-098)."""
    bloquants = [d for d in lu.defauts if d.gravite == "bloquant"]
    non_tenus = [t for t in lu.tickets if t.tenu == "non"]
    trouvees: list[str] = []
    if lu.verdict == "OK" and (bloquants or non_tenus):
        trouvees.append("verdict `OK` avec un défaut `bloquant` ou un ticket non tenu")
    if lu.verdict == "BLOQUANT" and not bloquants:
        trouvees.append("verdict `BLOQUANT` sans aucun défaut `bloquant`")
    trouvees += [
        f"ticket `{t.ticket}` dit non tenu, preuve qui le dit tenu"
        for t in non_tenus if _first_word(t.preuve) in MOTS_ACCORD
    ]
    return trouvees


def _sans_preuve(defaut: DefautControle) -> bool:
    return defaut.gravite == "bloquant" and (not defaut.reproduit or not defaut.preuve.strip())


def _verdict_final(lu: VerdictControle, suites: Sequence[ResultatSuite]) -> str:
    if any(not s.ok for s in suites) or any(d.gravite == "bloquant" for d in lu.defauts):
        return "BLOQUANT"
    if lu.verdict == "BLOQUANT":
        return "A_RELIRE"  # ses bloquants ont tous été rétrogradés
    if lu.verdict == "OK" and any(t.tenu == "non_verifie" for t in lu.tickets) and not lu.non_verifie:
        return "A_RELIRE"
    return lu.verdict


def appliquer_les_regles(
    lu: VerdictControle, tickets_de_la_file: Sequence[str], suites: Sequence[ResultatSuite],
) -> VerdictControle:
    """Apply the reading rules of spec § 4 to a parsed answer."""
    vus = {t.ticket for t in lu.tickets}
    manquants = [t for t in tickets_de_la_file if t not in vus]
    if manquants:
        return non_juge(f"ticket(s) de la file sans entrée : {', '.join(manquants)}", suites)
    retrogrades = tuple(d.id for d in lu.defauts if _sans_preuve(d))
    defauts = tuple(replace(d, gravite="majeur") if _sans_preuve(d) else d for d in lu.defauts)
    lu = replace(lu, defauts=defauts, suites=tuple(suites), retrogrades=retrogrades)
    raison = f"rétrogradé(s) en `majeur`, sans reproduction ni preuve : {', '.join(retrogrades)}" if retrogrades else ""
    return replace(lu, verdict=_verdict_final(lu, suites), raison=raison)
