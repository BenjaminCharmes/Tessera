---
id: ticket-1066
title: "Align the coder bench with the production pipeline before the next trial"
type: chore
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: ["ticket-1064"]
estimated_days: 1
created: 2026-12-02
---

# ticket-1066 — Aligner le banc du codeur sur le pipeline de production

## Objectif

Que le banc rejoue le codeur dans les conditions de la production, pour qu'un essai mesure le modèle et non le
banc.

## Contexte

La lecture de l'essai 2 (`docs/essais/banc-codeur.md`, section « Lecture de l'essai 2 », ticket-1064) montre que
le banc retire au codeur et aux contrôles ce que la production leur donne :

- `_tours` (`scripts/banc_codeur_cellule.py`) ne passe au codeur que `controle.retour`. La sortie des tests ne lui
  parvient jamais : le même ruff `I001` revient trois tours de suite. En production, `pipeline_testeur.py` met le
  détail des échecs dans `run.test_context`.
- `_coeur` (`scripts/banc_codeur_roles.py`) crée le reviewer avec `allow_tools=False`. En production, il a
  `OUTILS_DE_RELECTURE` (`backend/src/tessera/services/agents/agent_runner.py`). Le validateur reçoit
  `test_result=None` et ne peut juger aucun critère sur les tests.
- `_lancer` colle stderr après stdout et `tronquer` garde la fin : la trace ne contient que des avertissements
  pytest-asyncio, la ligne d'échec est perdue.

Benjamin a choisi le 02/12 de corriger le banc puis de rejouer le bras A seul.

## Solution proposée

Dans `scripts/` seulement. Une fonction `extraire_echec(sortie)` : le résultat de `extract_failure_details`
(`tessera.services.verification.sortie_de_test`) s'il n'est pas vide, sinon la sortie privée des lignes
d'avertissement Python (`...Warning:` et la ligne `warnings.warn(...)` qui suit), tronquée par la fin. Elle sert à
la trace et au retour du codeur. Les tests rouges du tour N arrivent au codeur au tour N+1, avec le retour des
contrôles. Le reviewer reçoit les outils de relecture et le résultat des tests ; le validateur reçoit un
`TestResult` construit depuis le verdict et la sortie des tests de la copie.

## Critères d'acceptation

- [ ] `scripts/banc_codeur_cellule.py` définit `extraire_echec`. Un test de `backend/tests/test_banc_codeur_cellule.py`
  lui donne une sortie où « Found 1 error » est suivi de 50 avertissements `PytestDeprecationWarning`, et vérifie
  que le résultat contient « Found 1 error ».
- [ ] Un test de `backend/tests/test_banc_codeur_cellule.py`, avec des rôles doubles, vérifie que, quand les tests
  du tour 1 sont rouges, le `retour` reçu par le codeur au tour 2 contient le texte d'échec de ces tests, même
  quand le retour des contrôles est vide.
- [ ] La `Trace` d'un tour enregistre `extraire_echec` de la sortie des tests (et non plus la fin brute) ; un test le
  vérifie.
- [ ] Dans `scripts/banc_codeur_roles.py`, le reviewer est créé avec `tools=OUTILS_DE_RELECTURE`, importé
  d'`agent_runner`, et non plus avec `allow_tools=False`.
- [ ] Dans `scripts/banc_codeur_roles.py`, `controler` reçoit la sortie des tests : le contexte du reviewer porte le
  verdict et l'extrait d'échec, et `validateur.validate` reçoit un `TestResult` (non `None`) dont `passed` vaut le
  verdict des tests. Un test de `backend/tests/test_banc_codeur_bras.py` ou d'un nouveau fichier de test le vérifie
  avec des doubles.
- [ ] Le diff ne modifie ni `backend/src/`, ni `agents.json`, ni `agents/prompts/`, ni
  `docs/essais/banc-codeur/corpus.json`, ni `scripts/banc_codeur_decision.py`.

## Ce que ça ne fait pas

- Ne lance aucun essai : la relance du bras A (essai 3, ~17 $) se fait à la main après le merge, avec un dossier
  de résultats séparé.
- Ne change ni le corpus ni la règle de décision (ADR-095). L'entrée 9766766d7159, qui exige un chemin refusé au
  codeur, reste au corpus : elle compte contre tous les bras.
- Ne touche pas au codeur de production.

## Dépendances

ticket-1064 (lecture de l'essai 2).

## Estimation

1 jour.

## Risques

Le reviewer avec outils coûte un peu plus par cellule. La copie n'a pas d'historique git : les outils de lecture
restent dans la copie (`cwd`).
