---
id: ticket-1112
title: "The vault refuses to store a secret shorter than eight characters"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-22
---

# ticket-1112 — The vault refuses to store a secret shorter than eight characters

## Objectif

`python -m tessera.coffre_cli set <NOM>` refuse une valeur trop courte pour
être un secret, au lieu de la ranger sans rien dire.

## Contexte

Le 22/12/2026, la saisie masquée de `scripts/tessera.ps1 secrets set` a rangé
deux fois une valeur d'un seul caractère à la place d'un jeton : le collage
n'était pas passé dans l'invite. `definir`
(`backend/src/tessera/coffre_cli.py`) ne refuse que la valeur vide, a répondu
« rangé dans le coffre », et l'ancien jeton valide a été écrasé. Le défaut ne
s'est vu qu'au premier appel refusé par le service distant.

## Solution proposée

Dans `definir`, après le retrait des fins de ligne : une valeur de moins de
huit caractères est refusée, code de sortie 2, message sur la sortie d'erreur
qui donne le nombre de caractères reçus et dit que rien n'est écrit. La valeur
elle-même n'est jamais affichée. Le coffre n'est pas ouvert dans ce cas.

Le seuil vit dans une constante nommée du module.

## Critères d'acceptation

- [ ] `backend/src/tessera/coffre_cli.py` déclare une constante de longueur minimale égale à 8 et `definir` rend 2 sans appeler `coffre.ecrire` pour une valeur plus courte
- [ ] Le message d'erreur de ce refus contient le nombre de caractères reçus et ne contient pas la valeur
- [ ] Un test nouveau de `backend/tests/test_coffre_cli.py` vérifie le refus d'une valeur d'un caractère : code 2, coffre inchangé, valeur absente de la sortie
- [ ] Un test nouveau de `backend/tests/test_coffre_cli.py` vérifie qu'une valeur de huit caractères est rangée

## Ce que ça ne fait pas

- Il ne change pas `scripts/tessera.ps1` : la saisie masquée reste telle
  quelle, c'est la commande qui refuse.
- Il ne vérifie pas le secret auprès du service qui l'a émis.
- Il ne touche pas `secrets migrer`.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

- Un test existant qui range une valeur courte dans le coffre de test devra
  allonger sa valeur.
