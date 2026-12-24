---
agent: codeur
created: 2026-12-24
depends_on: ["ticket-1115"]
estimated_days: 1
id: ticket-1116
pr_number: null
priority: high
status: todo
title: Off-schema values in the validator and security audit answers refuse instead of passing
type: fix
---

# ticket-1116 — Off-schema values in the validator and security audit answers refuse instead of passing

## Objectif

Une valeur hors schéma dans la réponse du validateur ou de l'audit sécurité
fait refuser, comme le reviewer le fait déjà.

## Contexte

`contraintes.md` : le verdict « se lit dans une sortie validée par schéma […] ;
absente, hors schéma ou contradictoire, elle refuse ». Le reviewer le tient
(`verdict_reviewer.py`, `_invalid_cause`). Le validateur et l'audit, non.
Seul le provider `agent_sdk` valide la sortie contre le schéma ; `ollama`,
`openai_compatible` et `anthropic_api` ne font que `json.loads`
(`ollama_corps.py`, `openai_corps.py`, `anthropic_api.py`), et un rôle peut
déclarer l'un d'eux ou y replier.

Rejoué le 24/12 sur `_parse_structured` :

- `validator.py` ligne 239, `passed=bool(entry.get("passed", False))` :
  `{"index": 1, "passed": "false"}` donne `APPROVED` (`bool("false")` est vrai) ;
- ligne 244, `index_map[raw_idx] = cr` : deux entrées d'index 1, `false` puis
  `true`, donnent `APPROVED` (la dernière écrase) ;
- `security_auditor.py` ligne 197 : une sévérité `"high"` en minuscules devient
  `INFO`, et `{"verdict": "PASS", "issues": [{"severity": "high", "introduced": true, …}]}`
  rend `PASS` au lieu du `BLOCK` qu'une faille HIGH impose.

Le même fichier traite pourtant `introduced` en échec fermé (`is not False`).

## Solution proposée

- Validateur : une entrée dont `passed` n'est pas un booléen JSON compte le
  critère comme non passé, avec une note qui dit la valeur hors schéma ; deux
  entrées du même index qui se contredisent laissent le critère non passé.
- Audit : la sévérité se compare après `strip().upper()` ; une valeur encore
  hors de `SEVERITY_KEYS` compte comme `HIGH`.

## Critères d'acceptation

- [ ] `backend/src/tessera/services/verdicts/validator.py` (ou un module qu'il importe) : une entrée dont `passed` n'est pas de type `bool` donne un `CriterionResult` non passé dont la note mentionne `hors schéma`
- [ ] Deux entrées de même `index` dont les `passed` diffèrent donnent un critère non passé
- [ ] `backend/src/tessera/services/verdicts/security_auditor.py` : la sévérité se lit après `strip().upper()`, et une valeur hors de `SEVERITY_KEYS` compte comme `HIGH`
- [ ] Un test nouveau de `backend/tests/test_validator.py` vérifie que `{"index": 1, "passed": "false"}` donne `CHANGES_REQUESTED`, et un autre que deux entrées d'index 1 (`false` puis `true`) donnent `CHANGES_REQUESTED`
- [ ] Un test nouveau de `backend/tests/test_security_auditor.py` vérifie qu'un `PASS` listant une faille introduite de sévérité `"high"` donne `BLOCK`, et qu'une sévérité `"grave"` introduite donne aussi `BLOCK`

## Ce que ça ne fait pas

- Il n'ajoute pas de validation `jsonschema` générique dans les providers.
- Il ne touche pas au reviewer, déjà strict.

## Dépendances

ticket-1115 : mêmes fichiers.

## Estimation

Une demi-journée à une journée.

## Risques

- `validator.py` compte 298 lignes pour un plafond de 300 : la lecture des
  entrées passe dans un module voisin (comme `validator_contradiction.py`).
- Des tests existants peuvent fournir `passed: 1` ou des index en double : ils
  décrivent alors l'ancien comportement et se corrigent.
