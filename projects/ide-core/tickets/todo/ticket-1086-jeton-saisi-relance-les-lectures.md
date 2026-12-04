---
id: ticket-1086
title: "A token typed in the banner reloads every failed read: Projets, En cours and Rituels stop showing a 401"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: ["ticket-1085"]
estimated_days: 1
created: 2026-12-04
---

# ticket-1086 — Le jeton saisi relance les lectures en échec

## Objectif
Qu'après la saisie du jeton dans le bandeau, chaque vue relise aussitôt ce qui avait échoué
en 401, au lieu de garder l'erreur jusqu'au prochain tick (cinq minutes pour Rituels) ou
pour toujours (aperçus de Projets).

## Contexte
Capture du 04/12 : toutes les requêtes en 401 au chargement, puis jeton saisi dans le
bandeau (`frontend/src/components/BandeauJeton/index.tsx`, qui appelle `saisirJeton` de
`frontend/src/lib/auth.ts`). Six secondes après :
- **Projets** garde « API 401 » : les aperçus viennent de `useResource`
  (`frontend/src/hooks/useResource.ts`), qui ne relit qu'au changement de `fetcher` ou sur
  `refresh()` ; seule la liste de `useProjects` relit toute seule (3 s, ticket-621).
- **Rituels** garde « API 401 » : `useRituels` (`frontend/src/hooks/useRituels.ts`) relit
  toutes les cinq minutes.
- **En cours** ne revient qu'au tick suivant de `useAppsEnCours`
  (`frontend/src/hooks/useAppsEnCours.ts`, 10 s).
`saisirJeton` range le jeton mais ne prévient personne.

## Solution proposée
- `frontend/src/lib/auth.ts` exporte `EVENEMENT_JETON_SAISI` (nom d'évènement de
  `window`) ; `saisirJeton` l'émet après avoir rangé un jeton non vide.
- `useResource` écoute cet évènement et relit (`refresh`) quand sa dernière lecture est
  en erreur.
- `useRituels` relit (`relire`, ticket-1085) et `useAppsEnCours` rafraîchit sur cet
  évènement.

## Critères d'acceptation
- [ ] `frontend/src/lib/auth.ts` exporte `EVENEMENT_JETON_SAISI`, et un test de `frontend/src/lib/auth.test.ts` vérifie que `saisirJeton("x")` l'émet sur `window` et que `saisirJeton("  ")` ne l'émet pas
- [ ] Un test de `frontend/src/hooks/useResource.test.ts` : une lecture rejetée, puis l'évènement émis, et le `fetcher` est rappelé ; un autre test : lecture réussie, évènement émis, le `fetcher` n'est pas rappelé
- [ ] Un test de `frontend/src/hooks/useRituels.test.ts` vérifie que l'évènement provoque un nouvel appel à `lireRituels`
- [ ] Un test de `frontend/src/hooks/useAppsEnCours.test.ts` vérifie que l'évènement provoque un nouvel appel à `api.services.running`
- [ ] Les écouteurs sont retirés au démontage (un test de `useResource` le vérifie)

## Ce que ça ne fait pas
Ne change ni le bandeau, ni la cadence des relectures, ni les WebSocket (Supervision se
reconnecte déjà seule). La vérification dans le navigateur (jeton saisi après un 401) se
fait à la main après la file.
