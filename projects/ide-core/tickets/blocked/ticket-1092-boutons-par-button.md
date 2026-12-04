---
agent: codeur
created: 2026-12-04
depends_on: []
estimated_days: 1
id: ticket-1092
pr_number: null
priority: medium
status: blocked
title: 'Projets and every creation dialog use the shared Button: the main action is
  plain violet, cancel is discreet'
type: fix
---

# ticket-1092 — Un seul bouton, l'action principale en plein

## Objectif
Que l'action principale d'un écran ou d'une modale ait partout le même style plein, et les
actions secondaires le même style entre elles, en passant par le composant partagé
`Button` au lieu de classes recopiées. Passe O du 04/12 (O3, O7) et audit du 02/12 (B1).

## Contexte
`frontend/src/design/ui/Button.tsx` définit `plein` (violet, « un seul par vue : l'action
principale »), `borde`, `discret` et `arret`. Rituels (« Fait ») et le Chat (« Envoyer »)
s'en servent. Ailleurs, chaque fichier recopie ses classes, toutes grises :
- `frontend/src/components/ProjetsView/index.tsx` : constante `BOUTON`
  (`rounded-sm bg-zinc-700 …`) pour « Importer un projet » **et** « Créer un projet » :
  aucune des deux ne se lit comme l'action principale.
- Modales, bouton de validation en `bg-zinc-700 hover:bg-zinc-600 text-white` et « Annuler »
  en `text-zinc-400` recopiés : `frontend/src/components/Sidebar/CreateTicketModal.tsx`
  (« Créer »), `CreateProjectModal.tsx` (« Continuer », « Créer »), `AgentCreatorModal.tsx`,
  `PlanEvolutionModal.tsx` (« Planifier », « Créer n tickets »), `SignalementModal.tsx`
  (« Envoyer », « Fermer »), `ImportSaisie.tsx` (« Importer » / « Cloner »),
  `RemoveProjectModal.tsx` (« Retirer de l'IDE », « Supprimer définitivement »,
  « Confirmer la suppression », « Annuler »).

## Solution proposée
- Projets : « Créer un projet » en `Button variante="plein"`, « Importer un projet » en
  `borde` ; la constante `BOUTON` disparaît si plus rien ne s'en sert.
- Chaque modale citée : le bouton de validation en `plein` (l'indicateur de chargement
  reste son enfant), « Annuler », « Retour » et « Fermer » en `discret`.
- `RemoveProjectModal` : « Supprimer définitivement » et « Confirmer la suppression » en
  `arret` (jamais plein, dit `Button.tsx`), « Retirer de l'IDE » en `borde`.

## Critères d'acceptation
- [ ] Le diff fait importer `Button` de `frontend/src/design/ui/Button.tsx` par `ProjetsView/index.tsx` et les sept fichiers de modale cités au Contexte
- [ ] Un test de `ProjetsView` vérifie que « Créer un projet » porte la classe `bg-violet-600` et « Importer un projet » non
- [ ] Un test de `CreateTicketModal` vérifie que le bouton « Créer » porte `bg-violet-600` et que « Annuler » ne la porte pas
- [ ] Un test de `RemoveProjectModal` vérifie que « Confirmer la suppression » ne porte pas `bg-violet-600`
- [ ] Dans les fichiers cités, le diff retire les classes `bg-zinc-700 hover:bg-zinc-600` des boutons qu'il remplace

## Ce que ça ne fait pas
Ne change pas les libellés (ticket-1093), ni les boutons des cartes de projet, ni les
sélecteurs de vue. Ne touche pas à `Button.tsx`.