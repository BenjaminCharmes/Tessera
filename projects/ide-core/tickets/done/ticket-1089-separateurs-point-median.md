---
agent: codeur
created: 2026-12-04
depends_on: []
estimated_days: 1
id: ticket-1089
pr_number: null
priority: medium
status: done
title: 'Titles and labels separate their parts with a middle dot, not an em dash:
  Chat, Journal, Bureau, Supervision, Fichiers, Historique'
type: fix
---

# ticket-1089 — Le point médian sépare, plus le tiret cadratin

## Objectif
Que les titres et libellés composés de l'interface séparent leurs parties par « · », comme le
font déjà les noms de projet depuis le ticket-1080 et les titres d'onglet (« Projets ·
Tessera »). Règle commune 18 : ni emoji, ni tiret cadratin.

## Contexte
Passe O du 04/12 : « Chat — ide-core » dans la barre du Chat, « Journal — <projet> » et
« — en attente d'un pipeline — » dans le bandeau du bas, sur chaque écran. Le backend ne
renvoie plus de « — » dans les noms (ticket-1080) : ce qui reste est composé côté frontend.
Séparateurs relevés dans le code :
- `frontend/src/components/ChatPanel/index.tsx` (titre « Chat — <projet> », dernier run « <ticket> — »)
- `frontend/src/components/BottomPanel/index.tsx` (titre du journal, « — en attente d'un pipeline — » deux fois, « Pipeline terminé — », « Documentation : échec — », « rouges — retour au codeur »)
- `frontend/src/components/BureauView/BaieDeServeurs.tsx`, `Dossiers.tsx`, `Piece.tsx`, `SallePause.tsx`, `SalleReunion.tsx`, `TableauDesCriteres.tsx`
- `frontend/src/lib/bureau/agentChoisi.ts`, `copie.ts`, `criteres.ts`
- `frontend/src/components/SupervisionView/RunCard.tsx` (« PR #n — en attente de CI »)
- `frontend/src/components/FichiersView/Sections.tsx` (« Touchés par le dernier run — <ticket> »)
- `frontend/src/components/HistoriqueView/CapturesDuRun.tsx` (`aria-label` et légende)
- `frontend/src/components/KanbanView/index.tsx` (« — <erreur> »)
- `frontend/src/design/etatDuService.ts` (« arrêté — code … »)
- `frontend/src/components/Sidebar/titreDuProjet.ts`, `frontend/src/components/Sidebar/BranchCleanup.tsx`

## Solution proposée
Dans ces fichiers, remplacer le séparateur « — » par « · » entre deux parties
(« Chat · ide-core », « Journal · Tessera », « PR #12 · en attente de CI »). « — en attente
d'un pipeline — » devient « En attente d'un pipeline ». Une phrase qui enchaîne deux
propositions prend deux-points (« Documentation : échec, <raison> » ou équivalent).
Mettre à jour les tests qui citent ces textes.

## Critères d'acceptation
- [ ] Dans les fichiers cités au Contexte, le diff retire chaque « — » des chaînes et du texte JSX (les commentaires peuvent garder le leur)
- [ ] Un test du Chat trouve le titre « Chat » et l'identifiant du projet séparés par « · »
- [ ] Un test de `BottomPanel` trouve « En attente d'un pipeline » sans tiret
- [ ] Un test de `etatDuService` attend « arrêté · code … » (ou la forme retenue) sans « — »
- [ ] Les tests existants qui citaient l'ancien texte sont mis à jour, et seulement pour ce texte

## Ce que ça ne fait pas
Ne touche ni aux phrases des panneaux et des modales (ticket-1090), ni aux valeurs absentes
« — » des tableaux (ticket-1091), ni à `frontend/src/lib/titreDuProjet.ts` (ticket-1088).