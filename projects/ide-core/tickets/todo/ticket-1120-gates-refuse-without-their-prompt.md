---
agent: codeur
created: 2026-12-24
depends_on: ["ticket-1116"]
estimated_days: 1
id: ticket-1120
pr_number: null
priority: medium
status: todo
title: The security audit and the validator refuse when their system prompt is missing
type: fix
---

# ticket-1120 — The security audit and the validator refuse when their system prompt is missing

## Objectif

L'audit sécurité et le validateur chargent leur prompt par `load_system_prompt`,
et refusent quand il manque, au lieu de juger avec une phrase générique.

## Contexte

Le ticket-051 a centralisé le chargement des prompts dans
`backend/src/tessera/services/noyau/prompt_loader.py` : `MissingPromptError`
plutôt qu'un prompt de repli, parce qu'un agent privé de ses consignes
« produit un travail plausible mais hors sujet — le validateur valide au
jugé ». `agent_runner.py`, `chat_service.py`, `planner.py` et les autres s'y
sont rangés.

Les deux portes, non : `security_auditor.py` (ligne 169) et `validator.py`
(ligne 143) gardent leur propre `_load_system_prompt`, qui rend
`"Audit code for security vulnerabilities. Respond with JSON."` ou
`"Validate acceptance criteria and respond with JSON."` quand le fichier
manque. Un `IDE_PROMPTS_DIR` mal pointé — `config.py` raconte que c'est déjà
arrivé à tous les agents — fait tourner les deux portes sans leurs règles
(sévérités, `introduced`, lecture du code avant un `BLOCK`), sans autre signe
qu'un verdict.

Les deux portes échouent déjà fermées sur une exception :
`run_security_audit` (`pipeline_controles.py`) transforme toute exception de
l'auditeur en `BLOCK`, et une exception du validateur fait refuser.

## Solution proposée

Les deux `_load_system_prompt` appellent
`load_system_prompt(self._prompts_dir, _PROMPT_FILE)` et laissent
`MissingPromptError` remonter.

## Critères d'acceptation

- [ ] `backend/src/tessera/services/verdicts/security_auditor.py` et `backend/src/tessera/services/verdicts/validator.py` chargent leur prompt par `load_system_prompt` de `prompt_loader.py`, et ne contiennent plus les chaînes `"Audit code for security vulnerabilities. Respond with JSON."` ni `"Validate acceptance criteria and respond with JSON."`
- [ ] Un test nouveau de `backend/tests/test_security_auditor.py` vérifie qu'avec un dossier de prompts sans `securite.md`, `audit` lève `MissingPromptError` sans appeler le provider
- [ ] Un test nouveau de `backend/tests/test_validator.py` vérifie qu'avec un dossier de prompts sans `validateur.md`, `validate` lève `MissingPromptError` sans appeler le provider

## Ce que ça ne fait pas

- Il ne touche pas aux autres `_load_system_prompt` du code.

## Dépendances

ticket-1116 : mêmes fichiers.

## Estimation

Une demi-journée.

## Risques

- Des tests existants construisent `ValidatorService` ou
  `SecurityAuditorService` sur un `tmp_path` sans prompt et comptaient sur le
  repli : ils doivent écrire un prompt minimal dans leur dossier.
