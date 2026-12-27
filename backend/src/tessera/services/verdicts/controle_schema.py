"""JSON schema (draft-07) of the controller answer — ticket-1138, ADR-061.

Ni `suites` ni `NON_JUGE` : Tessera remplit les suites et pose seul `NON_JUGE`
(spec § 4). Le modèle ne choisit qu'entre `OK`, `A_RELIRE` et `BLOQUANT`.
"""
from typing import Any

GRAVITES: tuple[str, ...] = ("bloquant", "majeur", "mineur")
TENUS: tuple[str, ...] = ("oui", "non", "non_verifie")
VERDICTS_DU_MODELE: tuple[str, ...] = ("OK", "A_RELIRE", "BLOQUANT")

_DEFAUT: dict[str, Any] = {
    "type": "object",
    "properties": {
        "id": {"type": "string"},
        "ticket_origine": {"type": ["string", "null"]},
        "gravite": {"type": "string", "enum": list(GRAVITES)},
        "ecran": {"type": "string"},
        "largeur_px": {"type": ["integer", "null"]},
        "reproduit": {"type": "boolean"},
        "preuve": {"type": "string"},
    },
    "required": ["id", "ticket_origine", "gravite", "ecran", "largeur_px", "reproduit", "preuve"],
}

_TICKET: dict[str, Any] = {
    "type": "object",
    "properties": {
        "ticket": {"type": "string"},
        "tenu": {"type": "string", "enum": list(TENUS)},
        "preuve": {"type": "string"},
    },
    "required": ["ticket", "tenu", "preuve"],
}

VERDICT_CONTROLE_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "verdict": {"type": "string", "enum": list(VERDICTS_DU_MODELE)},
        "tickets": {"type": "array", "items": _TICKET},
        "defauts": {"type": "array", "items": _DEFAUT},
        "non_verifie": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["verdict", "tickets", "defauts", "non_verifie"],
}
