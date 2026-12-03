---
agent: codeur
created: 2026-12-03
depends_on: []
estimated_days: 1
id: ticket-1084
pr_number: null
priority: medium
status: done
title: 'Every main view opens with the same top bar: Projets, En cours, Rituels and
  Chat follow Supervision'
type: fix
---

# ticket-1084 — La même barre du haut sur chaque vue

## Objectif
Que chaque vue principale s'ouvre sur la même barre : titre à gauche, commandes à droite, même
hauteur, même filet. Relevé par Benjamin le 03/12.

## Contexte
Le modèle est l'en-tête de Supervision (`frontend/src/components/SupervisionView/EnteteSupervision.tsx`) :
`${BAND} justify-between border-b border-zinc-800 px-3` (`BAND` de `frontend/src/design/layout.ts`,
`flex h-10 shrink-0 items-center`), `RegionTitle` à gauche (`frontend/src/design/RegionTitle.tsx`),
commandes à droite. Écarts constatés en capture à 1 920 px :
- **Projets** (`frontend/src/components/ProjetsView/index.tsx`) : aucune barre de titre, la recherche
  occupe le haut.
- **En cours** (`frontend/src/components/EnCoursView/index.tsx`) : `RegionTitle` dans un
  `header` à marge (`mb-3`) à l'intérieur du contenu rembourré (`p-4`), pas dans une bande.
- **Rituels** (`frontend/src/components/RituelsView/index.tsx`) : même chose.
- **Chat** (`frontend/src/components/ChatPanel/index.tsx`) : bande `BAND` mais titre en `span`
  `text-xs` (« Chat — <projet> ») au lieu de `RegionTitle`.

## Solution proposée
- Extraire `frontend/src/design/EnTeteDeVue.tsx` : la bande d'`EnteteSupervision` (titre via
  `RegionTitle`, emplacement de droite pour les commandes, `as="header"`). `EnteteSupervision`
  l'utilise.
- Projets : `EnTeteDeVue` « Projets » en haut ; « Importer un projet » et « Créer un projet » vont dans
  son emplacement de droite ; la recherche, le tri et les puces restent dessous.
- En cours : « En cours » dans `EnTeteDeVue`, mémoire totale et sélecteur de vue à droite ; le contenu
  défile sous la bande.
- Rituels : « Rituels » dans `EnTeteDeVue` ; les sous-sections gardent leur `RegionTitle taille="sm"`.
- Chat : `EnTeteDeVue` avec le titre « Chat » et le projet, le coût à droite.

## Critères d'acceptation
- [ ] `frontend/src/design/EnTeteDeVue.tsx` existe et un test vérifie qu'il rend son titre et son contenu de droite dans un `header`
- [ ] Le diff fait importer `EnTeteDeVue` par `EnteteSupervision.tsx`, `ProjetsView/index.tsx`, `EnCoursView/index.tsx`, `RituelsView/index.tsx` et `ChatPanel/index.tsx`
- [ ] Un test de `ProjetsView` trouve le titre « Projets » et les boutons « Importer un projet » / « Créer un projet » dans le même `header`
- [ ] Les tests existants des cinq vues passent, mis à jour seulement là où ils cherchaient l'ancien titre

## Ce que ça ne fait pas
Ne change pas les colonnes latérales (« Choisir un projet ») ni le contenu des vues.