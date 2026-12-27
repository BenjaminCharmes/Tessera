---
agent: codeur
depends_on:
- ticket-1136
id: ticket-1137
pr_number: 1407
priority: high
status: done
title: The after-queue check declaration serves invented data and runs the suites
type: feat
---

# ticket-1137 — La déclaration du contrôle après file, ses données et ses suites

## Objectif

Poser le socle du run `controle` (ADR-101) : lire `pipeline.controle_apres_file`,
servir l'app d'un SHA de `develop` sur des données inventées, lancer les suites. Aucun
modèle n'est appelé ici.

## Contexte

Spec § 1 à 3. Modèle à suivre : `services/verification/controle_visuel.py` (lecture pure,
porte fermée sans déclaration) et `app_du_run.py` (app d'un worktree sur port libre).
La déclaration dans `agents.json` est écrite par un humain : un agent ne peut pas l'écrire.

## Critères d'acceptation

- [ ] `services/verification/controle_apres_file.py` lit la déclaration (`mode`, `demarrage`, `donnees`, `suites`, `ecrans`, `largeurs`, `budget_usd`, `duree_max_min`) ; sans elle, ou illisible, il rend `None`. Seul `mode: observe` est accepté ; `bloque` est refusé tant que le ticket-1139 n'est pas livré.
- [ ] Une valeur de `donnees.env` qui sort de `{dossier_donnees}` ou vise un hôte autre que `127.0.0.1` refuse toute la déclaration ; `budget_usd` et `duree_max_min` sont plafonnés à 15 et 60.
- [ ] Un run de type `controle` prend le `RunLock` du projet (409 qui nomme le contrôle), ouvre un worktree depuis `origin/develop` résolu à l'ouverture, sans lier `.env` ni base, et se déclenche à la fin d'une file une fois ses PR mergées ou bloquées.
- [ ] Le script `donnees.creation` du projet remplit un dossier neuf sous le scratch du run ; l'app part avec un environnement bâti de zéro (ADR-085) et un port libre.
- [ ] Les suites déclarées tournent sous le compte agent quand le projet l'exige, leurs résultats se journalisent ; une suite rouge ou une app qui ne démarre pas pose `NON_JUGE` ou le défaut correspondant, sans repli.
- [ ] Un test couvre chaque refus de la déclaration, un autre le verrou, un autre l'environnement bâti de zéro.

## Ce que ça ne fait pas

N'appelle aucun modèle, n'écrit aucun rapport, n'arrête ni file ni release. Ne modifie pas
`agents.json` : la déclaration d'un projet est faite par un humain.