---
agent: codeur
created: 2026-12-24
depends_on: []
estimated_days: 1
id: ticket-1121
pr_number: null
preuve_reelle: true
priority: medium
status: done
title: Startup worktree recovery leaves folders outside a known project and branches
  that are not the ticket's
type: fix
---

# ticket-1121 — Startup worktree recovery leaves folders outside a known project and branches that are not the ticket's

## Objectif

Au démarrage, la reprise des worktrees orphelins ne commite et ne supprime que
des worktrees de run : un dossier de projet connu, une branche du ticket.

## Contexte

`reprendre_worktrees_orphelins`
(`backend/src/tessera/services/pipeline/reprise_worktrees.py`) parcourt
`<IDE_WORKTREES_DIR>/<n'importe quel dossier>/<ticket-NNN>` (`_candidats`,
ligne 128), commite ce qui est sale avec le message des runs non approuvés,
puis supprime le dossier. Le seul filtre est le nom exact `ticket-NNN`
(ligne 148) ; ni le dossier parent ni la branche ne sont vérifiés.

Or les worktrees manuels des sessions humaines vivent sous
`~/.tessera/worktrees/manuel/`, c'est-à-dire sous `IDE_WORKTREES_DIR` (défaut
`~/.tessera/worktrees`), et `manuel` n'est pas un projet.

Rejoué le 24/12 dans un dossier jetable, avec `IDE_WORKTREES_DIR` pointé
dessus : un worktree `manuel/ticket-42` sur la branche `travail-humain`, avec
un fichier non commité, ressort commité
(`chore: ticket-42 — unapproved work (run interrupted by a backend stop)`) sur
la branche humaine, puis supprimé.

## Solution proposée

- `_reprendre_tous` ne garde que les candidats dont le dossier parent porte le
  nom d'un dossier de `workspace_dir` (un projet connu) ; les autres passent
  par `_laisser(racine, "inconnu_des_depots")`.
- `_commiter_le_travail` ne commite que si la branche courante vaut
  `ticket_id` ou commence par `ticket_id + "-"` ; sinon
  `_laisser(racine, "branche_etrangere")` et le dossier reste.

## Critères d'acceptation

- [ ] `backend/src/tessera/services/pipeline/reprise_worktrees.py` : un candidat dont le dossier parent ne correspond à aucun dossier de `workspace_dir` n'est ni commité ni supprimé
- [ ] `backend/src/tessera/services/pipeline/reprise_worktrees.py` : un worktree dont la branche n'est ni `ticket_id` ni préfixée par `ticket_id-` n'est ni commité ni supprimé, et le journal porte la raison `branche_etrangere`
- [ ] Un test nouveau de `backend/tests/test_reprise_worktrees.py` vérifie qu'un worktree sale sous `<worktrees>/manuel/ticket-42` reste en place et que sa branche n'a pas reçu de commit
- [ ] Un test nouveau de `backend/tests/test_reprise_worktrees.py` vérifie qu'un worktree sale sous `<worktrees>/<projet>/ticket-42` sur une branche `autre-chose` reste en place sans commit
- [ ] `test_dirty_worktree_is_committed_as_unapproved_work_then_removed` garde ses assertions ; seule sa préparation peut changer, pour créer dans l'espace de travail le dossier du projet `demo` que ses worktrees déclarent

## Preuve réelle

Sur la machine, avec le backend arrêté :

1. `git worktree add -b essai-manuel ~/.tessera/worktrees/manuel/ticket-9999 origin/develop`
   depuis le checkout de Tessera, puis créer un fichier non suivi dedans ;
2. démarrer le backend (skill `run-tessera`), attendre `/health` ;
3. constater que `~/.tessera/worktrees/manuel/ticket-9999` existe toujours,
   que `git log -1 essai-manuel` ne montre aucun commit `unapproved work`, et
   que `backend/logs/tessera.log` porte `reprise_worktree_laisse` pour ce
   dossier ;
4. retirer le worktree et la branche d'essai.

## Ce que ça ne fait pas

- Il ne déplace pas les worktrees manuels hors de `IDE_WORKTREES_DIR`.
- Il ne change rien pour un vrai worktree de run, sur sa branche de ticket.

## Dépendances

Aucune.

## Estimation

Une demi-journée, plus la preuve réelle.

## Risques

- Les tests actuels créent leurs worktrees sous `<worktrees>/demo/…` alors que
  l'espace de travail ne contient que `checkout` : le fixture doit y ajouter
  un dossier `demo`, comme en production où le dossier du projet porte son
  identifiant (`settings.ide_workspace_dir / project_id`).
- Une tête détachée est déjà laissée (`tete_detachee`) : le contrôle de
  branche vient après, sans changer ce cas.
- Les projets du compte agent (`IDE_WORKTREES_DIR_AGENT`) suivent la même
  règle : leurs dossiers parents portent aussi l'identifiant du projet.