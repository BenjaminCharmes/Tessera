---
id: ticket-1090
title: "Sentences in panels, forms and pipeline options no longer use an em dash"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: ["ticket-1089"]
estimated_days: 1
created: 2026-12-04
---

# ticket-1090 — Des phrases sans tiret cadratin

## Objectif
Que les phrases affichées par les panneaux, les modales et les réglages enchaînent leurs
propositions par deux-points, virgule ou parenthèses, plus par « — ». Règle commune 18.

## Contexte
Après le ticket-1089 (séparateurs), il reste des « — » dans des phrases et des options :
- `frontend/src/components/AgentPanel/AgentDialogue.tsx`, `AgentPanel/index.tsx` (« — <ticket> »), `PipelineSummary.tsx`, `QuotaBadge.tsx`, `TicketActivity.tsx`
- `frontend/src/components/DiffView/index.tsx`
- `frontend/src/components/EnCoursView/AgentsDeProduit.tsx`
- `frontend/src/components/MiseEnLigne/Deroule.tsx`
- `frontend/src/components/SupervisionView/VueVide.tsx`
- `frontend/src/components/Sidebar/AgentList.tsx`, `CreateTicketModal.tsx` (libellés des types : « Fonction — une nouvelle fonctionnalité »…), `GitLinkPanel.tsx`, `importValidation.ts`, `PanneauPipeline.tsx` (options « commit — … », « pr — … », « merge — … »), `PlanEvolutionModal.tsx`, `RemoveProjectModal.tsx`

## Solution proposée
Réécrire chaque phrase : deux-points devant une explication (« Fonction : une nouvelle
fonctionnalité », « commit : le travail reste sur sa branche »), virgule ou point ailleurs.
Le sens ne change pas. Mettre à jour les tests qui citent ces textes.

## Critères d'acceptation
- [ ] Dans les fichiers cités au Contexte, le diff retire chaque « — » des chaînes et du texte JSX (les commentaires peuvent garder le leur)
- [ ] Un test de `CreateTicketModal` trouve l'option « Fonction : une nouvelle fonctionnalité »
- [ ] Un test de `PanneauPipeline` trouve l'option « merge : merge si la CI est verte »
- [ ] Les tests existants qui citaient l'ancien texte sont mis à jour, et seulement pour ce texte

## Ce que ça ne fait pas
Ne touche pas aux valeurs absentes « — » (ticket-1091) ni aux commentaires du code.
