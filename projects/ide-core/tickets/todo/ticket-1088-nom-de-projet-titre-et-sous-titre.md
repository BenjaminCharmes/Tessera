---
id: ticket-1088
title: "Project names split at the middle dot again, on the cards and on the project chooser, which says when the project list failed"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: ["ticket-1085"]
estimated_days: 1
created: 2026-12-04
---

# ticket-1088 — Nom de projet : un titre, un sous-titre, et une vraie erreur

## Objectif
Que le nom d'un projet se lise de la même façon partout (le nom court en titre, ce qu'il fait
dessous), et qu'une vue de projet dise que la liste des projets n'a pas pu être lue au lieu
d'inviter à en choisir un dans une liste vide.

## Contexte
- Depuis le ticket-1080, le backend rend les noms avec un point médian
  (« Kadoomi · listes d'envies partagées entre proches »). `titreEtSousTitre` de
  `frontend/src/lib/titreDuProjet.ts` ne coupe que sur `" — "` : l'écran de choix
  (`frontend/src/components/ChoixDuProjet.tsx`) affiche désormais le nom entier en titre,
  sans sous-titre.
- La carte de projet (`frontend/src/components/ProjetsView/ProjetCarte.tsx`) met le nom entier
  dans son `h3` tronqué : à 1 920 px on lit « Freelance · cockpit de l'activ… », « Carrière ·
  compétences, mis… » (planche `vues-1920.png`, passe O du 04/12). Deux écrans, deux façons
  d'écrire le même objet (O7).
- Toutes les lectures en 500 : Tickets, Fichiers, Historique, Agents et Chat affichent
  « Sur quel projet travailles-tu ? » au-dessus d'une liste vide (`erreurs-1920.png`) :
  l'erreur se lit comme une absence de choix.

## Solution proposée
- `titreEtSousTitre` coupe sur le premier `" · "`, et encore sur `" — "` pour un nom ancien.
- `ProjetCarte` : `h3` = le titre ; le sous-titre sur sa propre ligne dessous ; le nom entier
  reste dans l'`aria-label` existant et passe dans un `title` du `h3`.
- `ChoixDuProjet` lit l'état de la liste par `useProjects()`
  (`frontend/src/hooks/useProjects.ts`) : liste vide **et** `error` posé → `Erreur` de
  `frontend/src/design/ui/ViewState.tsx` (avec `onRetry` = `refresh`) à la place de
  l'invitation.

## Critères d'acceptation
- [ ] Un test de `titreEtSousTitre` : `"Kadoomi · listes d'envies"` donne `{ titre: "Kadoomi", sousTitre: "listes d'envies" }` ; `"Kadoomi — listes d'envies"` aussi ; `"Finances"` donne `{ titre: "Finances", sousTitre: null }`
- [ ] Un test de `ProjetCarte` avec le nom `"Vigie · veille tech hebdomadaire"` trouve un `h3` dont le texte est « Vigie » et le texte « veille tech hebdomadaire » dans la carte
- [ ] Un test de `ChoixDuProjet`, `useProjects` simulé avec une liste vide et `error: "API 500: boom"` : un bouton « Réessayer » est rendu et appelle `refresh`, et le titre « Sur quel projet travailles-tu ? » est absent
- [ ] Le même test avec une liste non vide et `error` nul rend toujours « Sur quel projet travailles-tu ? »

## Ce que ça ne fait pas
Ne change pas `parse_name` côté backend, ni le sélecteur de projet de la colonne latérale
(`SelecteurDeProjet.tsx`), qui garde le nom entier.
