---
id: ticket-1093
title: "Action labels name their object and say « jetons »: Créer un agent, Créer le ticket, Enregistrer le jeton"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: ["ticket-1092"]
estimated_days: 1
created: 2026-12-04
---

# ticket-1093 — Un verbe et son objet, le même mot partout

## Objectif
Qu'une même action porte le même mot partout et dise sur quoi elle agit, et que
l'interface dise « jetons » comme le reste de Tessera. Passe O du 04/12 (O8), audit du
02/12 (N1, G1).

## Contexte
- Créer un objet : « Créer un projet » (Projets), « Créer un ticket » (colonne Tickets),
  mais « + Nouveau » pour un agent (`frontend/src/components/Sidebar/AgentList.tsx`) et
  « Créer » sans objet dans les modales (`frontend/src/components/Sidebar/CreateTicketModal.tsx`,
  `CreateProjectModal.tsx`, `AgentCreatorModal.tsx`).
- Le bandeau du jeton valide par « Valider » (`frontend/src/components/BandeauJeton/index.tsx`).
- Réglages : cinq boutons « Appliquer » identiques pour un lecteur d'écran
  (`frontend/src/components/Sidebar/LigneDeReglage.tsx`).
- Statistiques : « Tokens par jour » (`frontend/src/components/StatsView/index.tsx`),
  « Tokens entrants », « Tokens sortants » (`StatsView/KpiRow.tsx`), « Tokens entrants /
  sortants » (`StatsView/RecentRuns.tsx`).
- Le titre d'un nouveau ticket a pour texte indicatif « Implémenter la fonctionnalité X »
  (`CreateTicketModal.tsx`), qui se lit comme une valeur déjà saisie.

## Solution proposée
« + Nouveau » → « Créer un agent » ; « Créer » → « Créer le ticket », « Créer le projet »,
« Créer l'agent » (« Envoyer » de l'assistant d'agent inchangé) ; « Valider » → « Enregistrer
le jeton » ; chaque « Appliquer » reçoit un `aria-label` « Appliquer <libellé du réglage> » ;
« Tokens » → « Jetons » dans les quatre libellés cités ; texte indicatif du titre →
« Par exemple : afficher la date du dernier run ».

## Critères d'acceptation
- [ ] Un test d'`AgentList` trouve un bouton nommé « Créer un agent » et plus « + Nouveau »
- [ ] Un test de `CreateTicketModal` trouve le bouton « Créer le ticket » et le texte indicatif commençant par « Par exemple »
- [ ] Un test de `BandeauJeton` trouve le bouton « Enregistrer le jeton »
- [ ] Un test de `LigneDeReglage` trouve le bouton par son nom accessible « Appliquer » suivi du libellé du réglage
- [ ] Un test des Statistiques trouve « Jetons entrants » et ne trouve plus « Tokens entrants »
- [ ] Les tests existants qui citaient les anciens libellés sont mis à jour, et seulement pour ces libellés

## Ce que ça ne fait pas
Ne renomme ni les champs de l'API (`input_tokens`…), ni les identifiants du code. Ne change
pas les styles (ticket-1092).
