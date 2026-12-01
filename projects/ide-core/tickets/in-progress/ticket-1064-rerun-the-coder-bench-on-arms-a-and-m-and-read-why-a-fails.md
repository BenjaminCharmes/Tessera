---
id: ticket-1064
title: "Rerun the coder bench on arms A and M, and read why A fails"
type: chore
status: in-progress
pr_number: null
priority: medium
agent: codeur
depends_on: ["ticket-1063"]
estimated_days: 1
created: 2026-12-01
---

# ticket-1064 — Rejouer le banc du codeur sur les bras A et M, et lire pourquoi A échoue

## Objectif

Comprendre pourquoi le codeur de production (bras A, Sonnet 5.5) n'aboutit qu'à 1 entrée sur 9 dans le banc
alors que ces 9 tickets ont été approuvés en production, et vérifier l'avance du bras M (Opus 5.5) : c'est la
suite 3 de la lecture de l'essai du 30/11 (`docs/essais/banc-codeur.md`).

## Contexte

L'essai 1 (ticket-1058, PR #1288) n'est pas concluant : A 1/9, M 6/9 au final. Le banc ne gardait alors que des
booléens, et une lecture des refus était impossible. Le ticket-1063 (PR #1290, #1291) conserve désormais, pour
chaque tour, le retour des contrôles et la fin de la sortie des tests, et consigne `indisponible` une cellule
dont le provider se tait. Benjamin a accepté le 01/12 une relance sur A et M seulement (~45 $) ; le bras P, qui
n'a rien donné, n'est pas rejoué.

## Ce qui est figé avant le premier appel (ADR-095)

- Corpus : les neuf références gelées par le ticket-1058 (#1286), inchangé.
- Bras : A puis M, définis dans `scripts/banc_codeur_bras.py`, inchangés.
- Règle : celle d'ADR-095 et de `banc_codeur_decision.py`, inchangée.
- Résultats : `docs/essais/banc-codeur/resultats-essai-2.jsonl`, séparé de l'essai 1. Copies :
  `~/.tessera/banc-codeur/essai-2/`. Plafond : 60 $ cumulés (18 cellules, 6 $ au plus chacune).
- Lancement depuis un worktree manuel sur `origin/develop` à `e1e91a19`, hors `IDE_WORKTREES_DIR`, sans push,
  PR ni `RunLock` pendant l'essai.

## Critères d'acceptation

- [ ] `resultats-essai-2.jsonl` compte une ligne `ok` ou `indisponible` pour chacune des 18 cellules (9 entrées
  × A, M), chaque ligne avec ses traces par tour.
- [ ] `docs/essais/banc-codeur.md` porte une section « Lecture de l'essai 2 » : pour chaque refus de A, la cause
  lue dans les traces, classée par famille, et la comparaison avec M sur les mêmes entrées.
- [ ] La lecture dit si l'écart tient au modèle, au prompt ou au banc (copie sans historique, périmètre
  d'écriture, commande de test), et propose au plus un ticket de suite.

## Ce que ça ne fait pas

- Ne change ni le codeur de production, ni `agents.json`, ni `agents/prompts/`, ni `backend/src`.
- Ne rejoue pas le bras P.
