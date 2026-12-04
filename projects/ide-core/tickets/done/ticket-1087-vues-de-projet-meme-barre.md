---
agent: codeur
created: 2026-12-04
depends_on: []
estimated_days: 1
id: ticket-1087
pr_number: 1335
priority: medium
status: done
title: 'Project views open with the same top bar as the main views: one EnTeteDeVue
  for Tickets, Fichiers, Historique, Agents and Statistiques'
type: fix
---

# ticket-1087 — Une seule barre du haut, vues de projet comprises

## Objectif
Que la bande de titre du centre des vues de projet soit le même composant que celle des
vues principales : même filet, même marge, titre à la même place. Suite du ticket-1084.

## Contexte
Le ticket-1084 a extrait `frontend/src/design/EnTeteDeVue.tsx`
(`${BAND} justify-between gap-3 border-b border-zinc-800 px-3`, titre par `RegionTitle`,
commandes à droite) pour Projets, En cours, Supervision, Rituels et Chat. Le centre des
vues de projet garde chacun sa copie de la bande, avec un autre filet (`border-zinc-700`) et
une autre marge (`px-4`) : planche `barre-du-haut-1920.png` de la passe O du 04/12. Copies :
- `frontend/src/components/FichiersView/index.tsx` (« Fichiers »)
- `frontend/src/components/HistoriqueView/index.tsx` (« Historique »)
- `frontend/src/components/KanbanView/index.tsx` (« Tableau des tickets »)
- `frontend/src/components/StatsView/index.tsx` (« Statistiques »)
- `frontend/src/components/AgentDetail/index.tsx` (« Agents ») et `frontend/src/components/AgentDetail/Definition.tsx` (rôle de l'agent)
- `frontend/src/components/DiffView/index.tsx` (« Diff du ticket »)
- `frontend/src/components/RunView/index.tsx` (« Run en cours »)
- `frontend/src/components/AgentPanel/index.tsx` (« Agents » de l'observation)

## Solution proposée
Chaque fichier rend sa bande par `EnTeteDeVue`, son titre en `titre` et ses commandes
actuelles (sélecteurs de vue, branche, file, boutons) en enfants, sans changer ce qu'elles
font. `EnTeteDeVue` garde son filet et sa marge : ce sont eux la référence.

## Critères d'acceptation
- [ ] Le diff fait importer `EnTeteDeVue` par les neuf fichiers cités au Contexte, et chacun y rend sa bande de titre du centre
- [ ] Dans ces neuf fichiers, le diff retire la `div` de bande construite avec `BAND` qu'`EnTeteDeVue` remplace
- [ ] Un test d'`HistoriqueView` trouve le titre « Historique » et le sélecteur « Détail du run / Tous les runs » dans le même `header`
- [ ] Un test de `StatsView` trouve le titre « Statistiques » dans un `header`
- [ ] Les tests existants de ces vues passent, mis à jour seulement là où ils cherchaient l'ancienne bande

## Ce que ça ne fait pas
Ne touche pas aux bandes de la colonne latérale (`ProjectHeader`, `BarreDOutilsDesTickets`,
`AgentList`, `RunHistory`) ni aux colonnes du tableau (`KanbanColumn`). Ne change aucun
titre. La planche après la file se refait à la main.