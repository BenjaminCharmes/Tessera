---
id: ticket-1134
title: "Design an after-queue check that runs by itself at the end of a queue"
type: design
status: todo
pr_number: null
priority: high
agent: architect
depends_on: []
estimated_days: 2
created: 2026-12-26
---

# ticket-1134 — Un contrôle après file qui tourne seul en fin de file

## Objectif

Concevoir l'étape qui, à la fin d'une file, contrôle sur l'app servie ce que la file vient de livrer, comme le fait aujourd'hui la session ide-core à la main, pour qu'une file soit sûre sans elle.

## Contexte

Du 21 au 26/12/2026, environ 380 tickets sont passés sur quatorze projets, presque tous approuvés en un ou deux tours. Après chaque file, la session ide-core a lancé à la main un agent de contrôle (suites complètes, chaque ticket vérifié à l'écran, quatre largeurs, écrans voisins). Ce contrôle a trouvé, dans presque chaque projet, des défauts que le reviewer et le validateur avaient approuvés :

- Devinoo : 10 tests de bout en bout cassés sur 34, un contour de focus déclaré mais invisible, une adresse `supprime-<id>` réservable par un autre compte, des noms écrits une lettre par ligne à 320 px ;
- Kadoomi : un bouton « Annuler » qui ne faisait plus rien dans deux cas, un contournement restant de la faille des photos ;
- Carrière : les quatre fonctions d'IA répondaient 502 en vrai ;
- portfolio : une image de partage perdue, une ligne de contact hors écran sous 380 px.

Ce qui existe et ne suffit pas :
- ADR-062 : `pipeline.controle_visuel` joint des captures à un run, sans les juger, par run et non par file ; aucun projet ne le déclare.
- Les tests de bout en bout ne tournent qu'à la CI de release des projets qui en ont.

Le protocole manuel qui a fait ses preuves : suites (backend, typage, lint, frontend, build, bout en bout) ; chaque ticket de la file relu dans sa fiche puis vérifié à l'écran sur l'app servie depuis la base intégrée ; largeurs 390, 768, 1536 et 1920 px, clair et sombre ; écrans voisins ; défaut né de la file et petit → correctif dans une PR non mergée, sinon décrit ; rapport court (suites, ticket par ticket tenu ou non avec la preuve, défauts, ce qui n'a pas pu être vérifié).

## Solution proposée

À concevoir par l'architecte, en répondant au moins à :

1. **Quand** : fin de file, avant une release `develop` → `main`, ou les deux ; et ce qui se passe si une autre file démarre pendant le contrôle (`RunLock`, ADR-038).
2. **Sous quel compte et avec quels outils** : le compte agent (ADR-083) et la toolchain de `C:\ProgramData\Tessera\toolchain\` ; un navigateur piloté (Playwright sur Edge) y est-il lançable ; quels ports.
3. **Données** : comment le contrôle sert l'app sans jamais ouvrir une base réelle (Finances, Freelance, Carrière) : base neuve, données inventées, déclaration dans `agents.json`.
4. **Ce qu'il rend** : rapport joint à la file et visible dans l'interface ; correctifs proposés en PR jamais mergée seule (ADR-030) ou fiches de tickets ; ce qui arrête une file suivante ou une release.
5. **Qui juge** : un rôle à part (`controleur`), son modèle, son budget et sa durée bornés, et comment il échoue fermé (ADR-037, ADR-039).
6. **Mesure** : sur quel corpus prouver qu'il trouve ce que le contrôle manuel a trouvé (les défauts listés plus haut sont un corpus prêt).

## Critères d'acceptation

- [ ] Un fichier de spécification sous `docs/superpowers/specs/` répond aux six questions de la solution proposée, chacune sous son propre titre.
- [ ] `projects/ide-core/memory/decisions.md` porte une ADR au prochain numéro libre qui décrit l'étape, avec ses sections Décision, Raison, Mesure et Alternative rejetée.
- [ ] `projects/ide-core/memory/contraintes.md` porte, sous `## Proposées` seulement, au moins une règle nouvelle citant cette ADR.
- [ ] Au moins deux fiches de tickets de type `feat` ou `chore` sont créées dans `projects/ide-core/tickets/todo/`, chacune avec au plus six critères d'acceptation et un `depends_on` qui ordonne leur enchaînement.
- [ ] Le diff ne modifie aucun fichier sous `backend/`, `frontend/` ni `agents/prompts/`.

## Dépendances

Aucune.

## Estimation

Deux jours d'architecte.

## Risques

- Coût : un contrôle complet a pris de 20 à 60 minutes par projet en Fable. Le budget doit être borné et visible.
- Faux positifs : un contrôle qui bloque à tort une release coûte plus qu'il ne rapporte ; la spécification dit comment un humain passe outre.
