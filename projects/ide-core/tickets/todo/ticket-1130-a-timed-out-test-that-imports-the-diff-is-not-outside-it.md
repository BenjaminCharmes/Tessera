---
id: ticket-1130
title: "A timed-out test that imports a file of the diff is not outside the diff"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-24
---

# ticket-1130 — Un test expiré qui importe un fichier du diff n'est pas hors du diff

## Objectif

Un test qui expire parce que le run a changé le code qu'il exerce revient au
codeur, au lieu de bloquer le run en accusant la machine.

## Contexte

Le ticket-1103 bloque un run sans rappeler le codeur quand ses seuls échecs
sont des expirations « hors du diff », restées rouges à la relance seule
(`finish_test_timeouts_outside_diff` de
`backend/src/tessera/services/pipeline/arret_poste.py`). « Hors du diff » est
décidé par `touche_le_diff` de
`backend/src/tessera/services/verification/relance_instable.py` : le fichier
de test lui-même, ou le module de même nom dans le même dossier.

Le 24/12, le ticket 221 de Carrière changeait la phrase de `paySentence`
(`frontend/src/lib/pay-logic.ts`). `frontend/src/components/pay-charts.test.tsx`
attendait l'ancienne phrase par `findByRole` : l'élément n'apparaissait
jamais, le test expirait à 5 s. Le test importe `./pay-tab`, qui importe
`../lib/pay-logic` ; `touche_le_diff` ne suit pas les imports, le fichier a
été jugé hors du diff, et le run s'est bloqué « (machine, pas le code) ».
Le défaut était réel ; il a été corrigé à la main (PR #270 de Carrière).

## Solution proposée

`touche_le_diff` reçoit la racine du projet et suit les imports relatifs du
fichier de test (TypeScript : `from './x'`, `from '../y'`, avec les extensions
`.ts`, `.tsx`, `.js`, `.jsx` et `index`; Python : `from app.x import`,
`import app.x` résolus sous le dossier du backend), sur trois niveaux au
plus. Un fichier atteint qui est dans le diff rend le test « touché ». Un
fichier illisible ou un import non résolu ne rend rien.

## Critères d'acceptation

- [ ] `touche_le_diff` de `backend/src/tessera/services/verification/relance_instable.py` suit les imports relatifs du fichier de test, sur trois niveaux au plus
- [ ] Un test de `backend/tests/` construit dans `tmp_path` `src/components/a.test.tsx` qui importe `./a`, `src/components/a.tsx` qui importe `../lib/b`, et `src/lib/b.ts` : avec le diff `["src/lib/b.ts"]`, `touche_le_diff` rend vrai pour `src/components/a.test.tsx`
- [ ] Le même fichier de test vérifie qu'avec le diff `["src/lib/c.ts"]`, `touche_le_diff` rend faux
- [ ] Un test vérifie le cas Python : `tests/test_x.py` qui fait `from app.y import f`, avec le diff `["app/y.py"]`, est touché
- [ ] Un test vérifie qu'une chaîne de quatre niveaux d'imports n'est pas suivie au-delà du troisième

## Dépendances

Aucune.

## Estimation

Une journée.

## Risques

Un test qui importe un module très partagé (un utilitaire de format, par
exemple) sera plus souvent « touché » : son expiration reviendra au codeur
au lieu de bloquer. C'est le sens voulu : le doute revient au code.
