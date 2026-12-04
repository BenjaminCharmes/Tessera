---
id: ticket-1091
title: "A missing value reads « n. d. » instead of an em dash, and a coherence test keeps the em dash out of displayed text"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: ["ticket-1090"]
estimated_days: 1
created: 2026-12-04
---

# ticket-1091 — « n. d. » pour une valeur absente, et un verrou

## Objectif
Qu'une valeur absente (coût d'un run en cours, ports, tours, durée) se lise « n. d. »,
comme dans Vigie (ticket Vigie 121), et qu'un test empêche le tiret cadratin de revenir
dans le texte affiché.

## Contexte
Audit du 02/12, K3 et N2 : les cellules vides affichent « — » (`DASH` de
`frontend/src/lib/format.ts`, `ABSENT` de `frontend/src/components/AgentDetail/chiffres.ts`,
et des « — » écrits en dur). Passe O du 04/12 : détail d'un run en cours dans Historique,
« Coût — », « Tours — ». Fichiers qui écrivent ce « — » de valeur absente :
`lib/format.ts`, `components/AgentDetail/chiffres.ts`, `components/EnCoursView/format.ts`,
`EnCoursView/LigneApp.tsx`, `EnCoursView/BaieAvecFiche.tsx`, `components/HistoriqueView/runs.ts`,
`HistoriqueView/DetailDuRun.tsx`, `HistoriqueView/TousLesRuns.tsx`,
`components/KanbanView/KanbanColumn.tsx` (colonne vide), `components/RituelsView/format.ts`,
`components/Sidebar/PlafondsDeDepense.tsx`, `Sidebar/RunHistory.tsx`,
`components/StatsView/KpiRow.tsx`, `StatsView/QualityCard.tsx`,
`components/SupervisionView/duree.ts`, `SupervisionView/RunCard.tsx`,
`SupervisionView/ServicesLances.tsx`, `design/ui/JaugesDeQuota.tsx` (tous sous `frontend/src/`).

## Solution proposée
- Une constante unique `VALEUR_ABSENTE = "n. d."` dans `frontend/src/lib/format.ts`
  (avec un `title` « non disponible » là où c'est une cellule), que les fichiers ci-dessus
  importent au lieu de leur « — ».
- La colonne vide du tableau (`KanbanColumn.tsx`) dit « Aucun ticket ».
- Un test dans `frontend/src/design/coherence.test.ts` : dans chaque `.ts`/`.tsx` de
  `frontend/src/` hors tests, une fois les commentaires retirés (`//…`, `/* … */`,
  `{/* … */}`), aucun « — ».

## Critères d'acceptation
- [ ] `frontend/src/lib/format.ts` exporte `VALEUR_ABSENTE` valant `"n. d."`, et un test le vérifie à travers une des fonctions qui le rendent (durée nulle, par exemple)
- [ ] Le diff remplace par `VALEUR_ABSENTE` le « — » de valeur absente dans les fichiers cités au Contexte
- [ ] Un test de `KanbanColumn` vérifie qu'une colonne vide affiche « Aucun ticket »
- [ ] `frontend/src/design/coherence.test.ts` contient un test qui échoue si un « — » reste hors commentaire dans une source non-test de `frontend/src/`
- [ ] Les tests existants qui attendaient « — » pour une valeur absente sont mis à jour, et seulement pour ce texte

## Ce que ça ne fait pas
Ne touche pas aux commentaires, ni aux tests e2e (`frontend/e2e/`), ni aux textes venus du
backend (journaux, messages d'agents).
