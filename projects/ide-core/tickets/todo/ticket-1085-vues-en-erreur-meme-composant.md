---
id: ticket-1085
title: "En cours and Rituels keep their top bar on error and say it in the same words as Projets, with a retry"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-04
---

# ticket-1085 — Une erreur de lecture dite partout de la même façon

## Objectif
Qu'une vue principale en erreur garde sa barre du haut et dise l'erreur avec le même
composant, la même phrase lisible et le même bouton « Réessayer », au lieu d'un
`API 500: {"detail":…}` brut. Relevé par la passe O du 04/12 (O1, O5).

## Contexte
Captures du 04/12 à 1 920 px, toutes les lectures de l'API forcées en 500 :
- **En cours** (`frontend/src/components/EnCoursView/index.tsx`) : tant que
  `apps === null` et `erreur` est posé, la vue rend seulement
  `<p role="alert" className="p-8 text-center text-sm text-red-300">{erreur}</p>` :
  la barre `EnTeteDeVue` disparaît, et il n'y a aucun moyen de réessayer.
- **Rituels** (`frontend/src/components/RituelsView/index.tsx`) : un encadré rouge pleine
  largeur avec le texte brut, sans « Réessayer », **et** « Rien en retard. » dessous :
  l'état vide ment pendant l'erreur.
- **Projets** (`frontend/src/components/ProjetsView/index.tsx`) passe déjà par `Erreur` de
  `frontend/src/design/ui/ViewState.tsx` (centré, « Réessayer ») : c'est le modèle.
- Les trois affichent le message de `send` (`frontend/src/lib/http.ts`) tel quel :
  `API <code>: <corps>`.

## Solution proposée
- Ajouter `frontend/src/lib/messageLisible.ts` : `messageLisible(message: string): string`.
  `API 401: …` → « Jeton de session refusé : saisis-le dans le bandeau en haut de la
  fenêtre. » ; `API 5xx: …` → « Le backend de Tessera a répondu une erreur (<code>).
  Réessaie dans un instant. » ; `API 4xx: {"detail":"X"}` avec un `detail` texte → `X` ;
  `Failed to fetch` → « Le backend de Tessera ne répond pas. » ; tout autre message
  inchangé.
- `Erreur` de `ViewState.tsx` affiche `messageLisible(message)`.
- En cours : `EnTeteDeVue` toujours rendue ; sous elle, `Chargement` de `ViewState` pendant
  la première lecture, `Erreur` (avec `onRetry` = `appsEnCours.rafraichir`) quand la
  première lecture a échoué. L'erreur d'une relecture, données déjà affichées, reste la
  ligne `role="alert"` actuelle, passée par `messageLisible`.
- Rituels : `useRituels` (`frontend/src/hooks/useRituels.ts`) expose `relire` ; la vue
  rend `Erreur` (avec `onRetry` = `relire`) à la place de l'encadré, et ne rend pas
  « Rien en retard. » quand la liste est vide à cause d'une erreur.

## Critères d'acceptation
- [ ] `frontend/src/lib/messageLisible.ts` existe et `frontend/src/lib/messageLisible.test.ts` couvre les cinq cas : 401, 500, 404 avec `{"detail":"X"}` (rend `X`), `Failed to fetch`, message quelconque inchangé
- [ ] `Erreur` de `frontend/src/design/ui/ViewState.tsx` affiche `messageLisible(message)` ; un test le vérifie avec `API 500: boom`
- [ ] Un test d'`EnCoursView` rend la vue avec `apps: null` et `erreur: "API 500: boom"` et trouve à la fois le titre « En cours » de la barre du haut et un bouton « Réessayer » qui appelle `rafraichir`
- [ ] Un test de `RituelsView` rend la vue en erreur avec une liste vide : un bouton « Réessayer » appelle `relire`, et le texte « Rien en retard. » est absent
- [ ] `useRituels` renvoie `relire`, et un test de `frontend/src/hooks/useRituels.test.ts` vérifie qu'il relit `lireRituels`
- [ ] Les tests existants d'`EnCoursView`, `RituelsView` et `ProjetsView` qui attendaient le texte `API 500: boom` sont mis à jour pour la phrase lisible, et seulement eux

## Ce que ça ne fait pas
Ne relance pas les lectures quand le jeton est saisi dans le bandeau (ticket-1086). Ne touche
ni aux erreurs des formulaires et modales, ni à la colonne Agents, ni aux erreurs d'action
(arrêt, lancement) dont le texte vient du backend. Les captures en erreur se refont à la
main après la file.
