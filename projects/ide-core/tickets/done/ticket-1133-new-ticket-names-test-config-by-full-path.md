---
id: ticket-1133
title: "The new-ticket skill says to name test configuration files by their full path"
type: docs
status: done
pr_number: null
priority: low
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-25
---

# ticket-1133 — Le skill new-ticket fait nommer la configuration des tests par son chemin complet

## Objectif

Qu'une fiche qui veut modifier `conftest.py` ou une autre configuration de
tests la nomme par son chemin depuis la racine du dépôt, pour que la revue ne
fasse pas retirer ce que le ticket demande.

## Contexte

Le 25/12, la fiche 173 de Vigie demandait de changer la fixture `settings`
de `tests/conftest.py`. Le fichier est `backend/tests/conftest.py`. La règle
d'ADR-072 refuse à la revue un diff qui touche la configuration des tests
sans que le ticket la nomme par son chemin complet : le reviewer a fait
retirer la modification aux tours 1 et 2, et le validateur a refusé le
troisième. La fiche corrigée a été relancée (Vigie #245).

## Solution

Fait à la main : `.claude/` est refusé en écriture aux agents. Un paragraphe
du skill `new-ticket`, avant « Pas de critère négatif sur tout le code »,
donne la règle et l'incident.

## Critères d'acceptation

- [x] `.claude/skills/new-ticket/SKILL.md` porte un paragraphe « Un fichier de configuration des tests se nomme par son chemin complet »

## Ce que ça ne fait pas

- Il ne change pas la règle d'ADR-072 ni le reviewer.

## Dépendances

Aucune.
