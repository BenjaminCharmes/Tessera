---
agent: codeur
created: 2026-12-24
depends_on: []
estimated_days: 1
id: ticket-1117
pr_number: null
priority: high
status: todo
title: The pipeline's forbidden-terms gate judges file paths, without writing them
type: fix
---

# ticket-1117 — The pipeline's forbidden-terms gate judges file paths, without writing them

## Objectif

Un fichier ajouté ou renommé dont le chemin contient un terme interdit bloque
le push du pipeline, et le message de refus ne recopie pas ce chemin.

## Contexte

ADR-048 : rien ne sort qui porte un terme interdit. Le `CLAUDE.md` global
insiste : un nom de projet client compte autant qu'un nom d'entreprise.

`TermesInterditsService.verifier`
(`backend/src/tessera/services/gardes/termes_interdits.py`, ligne 146) saute
les en-têtes `+++ b/<chemin>` sans les juger, et
`_verifier_termes_interdits`
(`backend/src/tessera/services/github/github_workflow.py`, ligne 262) ne lui
passe que les lignes qui commencent par `+` : un renommage pur (`rename to …`,
sans ligne `+`) n'est jamais vu. Rejoué le 24/12 avec un terme inventé :
`["+++ b/docs/societe-inventee-notes.md", "+bonjour"]` ne donne aucune
violation, alors que le même terme dans le contenu en donne une.

Deuxième défaut, sur le chemin déjà signalé : la source vaut
`file:<chemin>`. Quand le chemin lui-même porte le terme, le message
`Push bloqué : terme interdit détecté. Sources : file:…` l'écrit en clair,
alors que le module promet de ne jamais nommer un terme.

Le hook `pre-push` et la CI (`scripts/hooks/pre-push`,
`scripts/termes_interdits_ci.py`) ont le même angle mort, mais ces fichiers
sont protégés en écriture : leur part se fait à la main (voir Risques).

## Solution proposée

- `verifier` juge aussi le chemin d'un en-tête `+++ b/<chemin>` et celui d'une
  ligne `rename to <chemin>`.
- `_verifier_termes_interdits` lui transmet aussi les lignes `rename to ` du
  diff de branche.
- Une violation dont le chemin contient un terme a pour source
  `file:#<n>` (rang du fichier dans le diff), jamais le chemin.

## Critères d'acceptation

- [ ] `backend/src/tessera/services/gardes/termes_interdits.py` : `verifier` signale une violation quand le chemin d'un en-tête `+++ b/<chemin>` contient un terme, même si aucune ligne ajoutée n'en contient
- [ ] `verifier` signale une violation pour une ligne `rename to <chemin>` dont le chemin contient un terme
- [ ] `backend/src/tessera/services/github/github_workflow.py` : `_verifier_termes_interdits` passe à `verifier` les lignes du diff qui commencent par `rename to `, en plus de celles qui commencent par `+`
- [ ] Quand le chemin d'un fichier contient un terme, la `source` de sa violation ne contient pas ce chemin
- [ ] Des tests nouveaux de `backend/tests/test_termes_interdits.py` couvrent : un fichier neuf au chemin interdit et au contenu neutre, un renommage pur vers un chemin interdit, et une source qui ne recopie pas un chemin interdit

## Ce que ça ne fait pas

- Il ne modifie ni `scripts/hooks/pre-push` ni `scripts/termes_interdits_ci.py` :
  le garde d'écriture les refuse à tout agent (`chemins_proteges.py`).
- Il ne juge pas le nom de la branche poussée (le titre du ticket est déjà
  dans le message de commit, que la porte juge).

## Dépendances

Aucune.

## Estimation

Une journée.

## Risques

- La même correction doit suivre, à la main, dans la fonction `verifier` de
  `scripts/hooks/pre-push`, que la CI réutilise : sans elle, la porte du
  pipeline et les deux autres divergent.
- Le chemin se normalise comme le contenu (`_normaliser`) : `societe-inventee`
  et `societe_inventee` attrapent `societe inventee`.
