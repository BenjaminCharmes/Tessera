---
id: ticket-1103
title: "A round whose only test failures are timeouts in files the run did not touch does not count as a code refusal"
type: feat
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-14
plan: true
---

# ticket-1103 — Un tour perdu sur des délais de tests hors diff n'est pas un refus

## Objectif

Quand les seuls échecs d'un tour sont des expirations dans des fichiers de test
que le run n'a pas modifiés, Tessera ne renvoie pas le travail au codeur et ne
décompte pas ce tour : il bloque le run en nommant la machine, pas le code.

## Contexte

`services/verification/relance_instable.py` (ticket-971) relance déjà une fois,
seuls, les fichiers de test qui n'ont fait qu'expirer hors du diff. Quand cette
relance reste rouge, l'étape reste rouge, `run_tests`
(`services/pipeline/pipeline_testeur.py`) rend `False` et le codeur reprend.

Le 13/12, le PC entrait et sortait de veille : Curio 139 a été refusé après
trois tours, sur des délais vitest de 5 s dans des écrans sans rapport,
différents à chaque tour. Trois appels au codeur pour un code qui n'était pas
en cause, et au tour 3 le codeur de Carrière 183 a fini par rallonger
`testTimeout` dans la config de tests, ce qu'il n'a pas le droit de faire.

Le cas voisin existe déjà : une étape de tests qui dépasse son délai deux fois
bloque le run sans appeler le codeur (`finish_timeout_expired`, ticket-349).

## Solution proposée

`relance_instable.py` sait dire qu'une étape rouge ne porte que des expirations
hors diff, relance comprise, et qu'aucun échec étranger ne s'y mêle
(`echecs_etrangers.py`). Porter ce fait sur `TestResult` (un champ booléen,
faux par défaut).

Dans `run_tests`, hors `reprise` : quand ce champ est vrai, terminer le run
comme le fait `finish_timeout_expired`, statut `blocked`, commit non approuvé,
avec une raison propre (`test_timeouts_outside_diff`) et un détail qui liste
les fichiers expirés. Le codeur n'est pas appelé. En `reprise`, rendre `False`
comme aujourd'hui.

Un échec d'assertion, une expiration dans un fichier du diff, une erreur de
type ou de lint gardent le chemin actuel : le codeur reprend.

## Critères d'acceptation

- [ ] `TestResult` (`backend/src/tessera/services/verification/resultat_de_test.py`) porte un champ booléen, faux par défaut, vrai quand l'étape rouge ne contient que des expirations hors diff après la relance seule
- [ ] Un test de `backend/tests/test_relance_instable.py` vérifie que ce champ est vrai pour une sortie vitest dont le seul fichier en échec expire, n'est pas dans le diff, et reste rouge à la relance
- [ ] Un test vérifie que ce champ reste faux quand le fichier expiré est dans le diff, et quand un échec d'assertion accompagne l'expiration
- [ ] Un test vérifie, avec des doubles, que `run_tests` rend un `PipelineResult` de statut `blocked` avec la raison `test_timeouts_outside_diff` quand ce champ est vrai, et que le codeur n'est pas appelé
- [ ] Un test vérifie que `run_tests` appelé avec `reprise=True` rend `False` dans le même cas
- [ ] L'événement de fin de run porte dans son détail les fichiers de test expirés

## Dépendances

Aucune.

## Estimation

Un jour.

## Risques

Un test rendu lent par le diff sans que son fichier soit modifié (un composant
partagé) passerait pour un souci de machine : le run se bloque au lieu de
tourner trois fois, et le détail nomme les fichiers, ce qui se relit. La file
s'arrête sur ce blocage comme sur un délai dépassé deux fois ; la relancer
reprend la branche.
