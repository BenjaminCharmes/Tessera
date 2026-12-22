---
agent: codeur
created: 2026-12-16
depends_on: []
estimated_days: 0.2
id: ticket-1106
priority: low
status: done
title: The Opus coder trial on ide-core is concluded
type: chore
---

# ticket-1106 — L'essai d'Opus pour le codeur d'ide-core est conclu

## Objectif

Écrire la conclusion de la relecture prévue par ADR-096 : le codeur d'ide-core
reste sur Opus 5.5, les autres projets sur Sonnet 5.5.

## Contexte

ADR-096 (02/12/2026) a passé le codeur d'ide-core sur Opus 5.5 à l'essai,
jusqu'à une relecture sur deux semaines des tours par ticket et du coût. La
relecture a été faite le 16/12/2026 sur la base des runs (`pipeline_runs` et
`agent_calls` de `backend/tessera.db`, en lecture seule).

| | Runs | Approuvés au 1er tour | Tours par run | Coût par ticket approuvé |
|---|---|---|---|---|
| ide-core, Sonnet (18/11 au 03/12) | 78 | 48 % | 1,69 | 3,52 $ |
| ide-core, Opus (03/12 au 16/12) | 22 | 77 % | 1,23 | 3,64 $ |
| Autres projets, Sonnet, avant | 263 | 66 % | | 1,41 $ |
| Autres projets, Sonnet, après | 312 | 57 % | | 1,41 $ |

La première utilisation d'Opus par le codeur d'ide-core date du 03/12 à
09:35 UTC : c'est la borne entre « avant » et « après ». Le seul run Opus non
approuvé tient à un audit de sécurité indisponible, pas au code.

Réserve : 22 runs, sur des tickets qui ne sont pas les mêmes que ceux
d'avant. L'écart au premier tour est net, sa taille exacte ne l'est pas.

## Ce qui est fait

- `memory/decisions.md` : ADR-099 conclut l'essai et prend la place d'ADR-096.
- `memory/decisions-archive.md` : ADR-096 y part, avec sa ligne « Remplacée
  par ».
- `memory/contraintes.md` : la règle quitte `## Proposées` et entre en vigueur
  en version courte, dans le bloc réservé à l'architecte, au codeur et au
  reviewer. Trois formulations voisines sont resserrées pour tenir sous le
  plafond du fichier, sans changer ce qu'elles disent.
- `backend/tests/test_adr_pertinents.py` : ADR-099 rejoint les choix passés,
  qui portent une portée.

`agents.json` ne change pas : c'est déjà l'état en place.

## Critères d'acceptation

- [x] `memory/decisions.md` porte un ADR-099 daté, avec portée, sous 160 mots.
- [x] `memory/contraintes.md` porte la règle en vigueur avec ADR-099, hors de
      `## Proposées`, et reste sous son plafond de caractères.
- [x] ADR-096 est dans `memory/decisions-archive.md` avec « Remplacée par ».
- [x] `test_adr_pertinents.py` et `test_consignes_coherentes.py` passent.

## Ce que ça ne fait pas

Aucun changement de modèle sur un autre projet. Un projet qui enchaîne les
refus après trois tours se réexamine à part, sur ses propres chiffres.
