---
id: ticket-1111
title: "A delivery interrupted after the PR opening still records the pushed head"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-22
---

# ticket-1111 — A delivery interrupted after the PR opening still records the pushed head

## Objectif

Quand la phase 1 d'une livraison lève une exception après l'ouverture de la
PR, le SHA poussé reste connu, pour que `CIWatcher` puisse merger la PR au
lieu de la laisser ouverte.

## Contexte

Le 22/12/2026, sur un projet en autonomie `merge`, un run approuvé en un tour
a ouvert sa PR, puis un `ReadTimeout` de GitHub a interrompu la phase 1.
`livraison_interrompue` (`backend/src/tessera/services/pipeline/livreur_run.py`)
a rendu une `Livraison` avec `pr_orpheline=True` mais sans `pushed_sha` :
`LivraisonInterrompue` (`backend/src/tessera/services/livraison/livraison.py`)
ne porte que `pr_number` et `cause`. `noter_sha_pousse` n'a donc rien écrit,
et `verifier_tete` (`backend/src/tessera/services/livraison/controle_tete.py`)
a refusé le merge : « commit poussé inconnu ». Le run est resté `done`, le
ticket dans `todo/`, sa PR ouverte, et le ticket suivant qui en dépendait a
été sauté. La PR est ensuite entrée en conflit avec le ticket d'après.

Le push a pourtant eu lieu avant l'ouverture de la PR : la tête distante de la
branche est lisible par `sha_pousse`
(`backend/src/tessera/services/livraison/livraison_apres.py`).

## Solution proposée

`LivraisonInterrompue` reçoit un troisième champ `pushed_sha: str | None`
(défaut `None`). `LivraisonService.livrer_phase_1`, dans son `except` qui
relève `LivraisonInterrompue` après `_apres_ouverture`, lit la tête poussée
avec `sha_pousse(self._git, tete)` et la passe à l'exception ; une lecture
qui échoue donne `None`, comme aujourd'hui (le watcher refuse alors, ADR-039).
`livraison_interrompue` recopie ce champ dans la `Livraison` qu'il rend.

Le second `raise LivraisonInterrompue` (PR perdue par `ouvrir_avec_recours`)
ne change pas : aucune tête de PR n'y est connue.

## Critères d'acceptation

- [ ] `backend/src/tessera/services/livraison/livraison.py` : `LivraisonInterrompue.__init__` accepte un paramètre `pushed_sha` de défaut `None` et le garde en attribut
- [ ] `backend/src/tessera/services/livraison/livraison.py` : le `except` de `livrer_phase_1` qui suit `_apres_ouverture` passe à `LivraisonInterrompue` le résultat de `sha_pousse(self._git, tete)`
- [ ] `backend/src/tessera/services/pipeline/livreur_run.py` : `livraison_interrompue` rend une `Livraison` dont `pushed_sha` est celui de l'exception quand elle est une `LivraisonInterrompue`
- [ ] Un test nouveau de `backend/tests/test_livraison.py` vérifie qu'une exception levée par le rappel d'après ouverture de PR produit une `LivraisonInterrompue` dont `pushed_sha` est la tête distante de la branche
- [ ] Un test nouveau vérifie que `livraison_interrompue` recopie `pushed_sha` et garde `pr_orpheline=True`, et qu'avec une exception ordinaire `pushed_sha` reste `None`

## Ce que ça ne fait pas

- Il ne rejoue pas l'appel GitHub qui a expiré.
- Il ne change pas la règle : sans SHA poussé, le watcher refuse toujours.
- Il ne met pas en `blocked` un ticket dont la PR reste ouverte.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

- Le rappel d'après ouverture avale déjà ses propres exceptions
  (`post_pr_callback_failed`) : le test doit faire lever `sha_pousse` ou
  `pr_a_relire`, ou remplacer `_apres_ouverture`, pour atteindre le `except`.
