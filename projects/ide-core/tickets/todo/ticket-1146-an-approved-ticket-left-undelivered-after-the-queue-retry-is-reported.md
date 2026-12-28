---
id: ticket-1146
title: "An approved ticket left undelivered after the queue's retry is reported with its full cause"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-28
plan: true
---

# ticket-1146 — Un ticket approuvé resté non livré après la reprise de fin de file est signalé, avec sa cause entière

## Objectif
Qu'un ticket approuvé dont la livraison a échoué deux fois ne reste pas un
travail fini sur une branche locale que personne ne voit.

## Contexte
Le 28/12, sur un projet privé, deux tickets approuvés au premier tour n'ont
pas été livrés : `Tests rouges après rebase sur main : rien n'est poussé`
(`backend/src/tessera/services/livraison/retest_apres_rebase.py`), la base
ayant avancé pendant le run. Ce qui existe a fonctionné comme prévu :

- le run est clos `blocked` avec son `arret`, la fiche reste dans `todo/`
  (ADR-030) ;
- la file continue si aucun ticket restant n'en dépend
  (`backend/src/tessera/services/file/pipeline_file_livraison.py`) ;
- en fin de file, `relivrer_les_non_livres`
  (`backend/src/tessera/services/file/pipeline_file_reprise.py`,
  ticket-792) retente une fois, et le dernier `queue_progress` porte
  `non_livres`.

Deux choses ont manqué :

1. La reprise de l'un des deux a levé, et le journal du projet n'en garde
   que `relivraison: échec — git command failed (code 1): git -c
   core.hooksPath=…` : `orch._log` coupe l'erreur à 100 caractères, avant
   la sortie de git. La cause n'a pas pu être lue.
2. Après la reprise, plus rien ne ramène ces tickets. Les deux candidats
   sans modèle du superviseur
   (`backend/src/tessera/services/supervision/superviseur_collecte_livraison.py`)
   sont `reconfier_pr`, qui exige une PR ouverte, et `relancer_file`, qui
   exige une file `interrupted`. Un ticket approuvé, sans PR, dans une file
   allée au bout, n'entre dans aucun. Les deux tickets n'ont été retrouvés
   que six heures plus tard, en lisant `tickets/todo/` à la main ; les
   suivants de la file avaient été écrits et relus sans leur diff.

## Solution proposée
Tour de plan d'abord (`plan: true`) : le second point touche la collecte du
superviseur (ADR-080) et l'ordre des domaines (ADR-076).

- **Cause lisible.** Dans `relivrer_les_non_livres`, la ligne
  `relivraison: échec` écrite par `orch._log` porte la fin de l'erreur
  (là où git écrit sa sortie), dans la limite de longueur déjà utilisée
  par `arret_de` pour un retest rouge, et sans secret (mêmes filtres que
  les autres lignes du journal).
- **Signalement.** Une source de plus dans la collecte du superviseur : un
  run approuvé, clos `blocked`, sans `pushed_sha` ni PR, dont la file
  parente est terminée et dont la fiche est encore `todo`, donne une
  décision `a_toi` journalisée par `journaliser_a_toi`
  (`backend/src/tessera/services/supervision/intervention_a_toi.py`) :
  ticket, branche locale, `arret`. Une fois par run (clé d'idempotence sur
  l'identifiant du run), jamais de relivraison, de push ni de merge par le
  superviseur : il signale, un humain ou une session reprend.
- Sans `pipeline.superviseur` déclaré, rien ne change (ADR-080).

## Critères d'acceptation
- [ ] Test dans `backend/tests/test_non_livres.py` : quand la reprise lève
      une erreur de plus de 100 caractères dont la fin dit la cause, la
      ligne `relivraison: échec` passée à `_log` contient cette fin.
- [ ] Test : la source nouvelle rend un candidat pour un run approuvé,
      `blocked`, sans PR ni `pushed_sha`, dont la file parente est
      terminée et la fiche `todo`.
- [ ] Test : elle ne rend rien pour un run non approuvé, pour un run dont
      la PR existe, pour un run dont la file parente tourne encore, ni
      pour un ticket dont la fiche est `done`.
- [ ] Test : le même run ne donne pas un second candidat une fois sa
      décision journalisée.
- [ ] Test, avec des doubles : la décision produite est `a_toi` et son
      texte nomme le ticket et la branche ; aucun appel à la livraison, à
      `git push` ni à `gh` n'est fait par ce chemin.
- [ ] `backend/tests/test_domaines_services.py` reste vert sans
      modification de `ORDRE`.

## Dépendances
Aucune.

## Estimation
Une journée.

## Risques
- La lecture de « file parente terminée » depuis la base doit suivre ce
  que `superviseur_collecte_file.py` lit déjà (`pipeline_runs`,
  `parent_run_id`) ; un run lancé seul, sans file, compte comme terminé.
- Un ticket repris à la main entre-temps (fiche passée `done` par une PR
  manuelle) ne doit plus être signalé : c'est le troisième critère.

## Ce que ça ne fait pas
- Pas de troisième tentative de livraison automatique.
- Ne change pas la règle « un run non approuvé ne se livre jamais » ni le
  fait que la file continue quand aucun ticket restant ne dépend du ticket
  non livré.
