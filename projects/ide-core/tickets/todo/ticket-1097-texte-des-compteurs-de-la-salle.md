---
id: ticket-1097
title: "Text on the Tessera room counters in En cours reaches 4.5:1 contrast"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-04
---

# ticket-1097 — Les compteurs de la salle Tessera lisibles

## Objectif
Que le texte secondaire des compteurs de la salle Tessera (vue En cours) atteigne 4,5:1,
comme tout le reste depuis le ticket-1071.

## Contexte
Audit du 02/12, E1 : texte `zinc-400` sur le fond `zinc-700` (#3f3f47) des panneaux en
sprite d'En cours, 3,98:1. Dans `frontend/src/components/EnCoursView/SalleTessera.tsx`,
le composant `Compteur` (fond `bg-zinc-700`) écrit son titre (« Quota de l'abonnement »,
« Activité ») en `text-zinc-400`, et la ligne « tessera.db … » aussi.

## Solution proposée
Passer ces textes, posés sur `bg-zinc-700`, en `text-zinc-300` (environ 6,5:1). Le reste de
la salle ne change pas.

## Critères d'acceptation
- [ ] Dans `SalleTessera.tsx`, le diff remplace `text-zinc-400` par `text-zinc-300` pour le titre de `Compteur` et pour la ligne « tessera.db »
- [ ] Le diff ne touche aucun autre fichier que `SalleTessera.tsx` et, si besoin, son test
- [ ] Les tests existants de `SalleTessera` passent sans changement de leurs assertions

## Ce que ça ne fait pas
Ne change pas les écrans sombres (`MoniteurMural`, fond `zinc-900`), déjà à 4,5:1. La mesure
du contraste dans la page se refait à la main après la file.
