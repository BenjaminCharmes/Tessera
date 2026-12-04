---
id: ticket-1098
title: "Dans une file, un ticket qui dépend d'un ticket approuvé dont la livraison est en cours attend son merge au lieu d'être sauté"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-04
---

# ticket-1098 — Un dépendant de file attend la livraison en cours de sa dépendance

## Objectif
Qu'une file ne saute plus en cascade les dépendants d'un ticket approuvé dont la
livraison (rebase, tests rejoués, push, PR, merge) n'est pas finie : ils
attendent, un temps borné, que le merge aboutisse ou échoue.

## Contexte
Constat du 04/12 sur le projet `affut` (`autonomy: merge`, `merge_without_ci: true`,
sans worktree, mode file). ticket-113 est APPROUVÉ à 12:51:37, la documentation
passe à 12:52:13. À 13:07:36 la file saute d'un coup ticket-116, ticket-114 puis
leurs transitifs (122, 125, 126, 127) avec « dépend de ticket-113, non mergé ».
La PR #177 de ticket-113 n'a été mergée qu'à 13:24. Même chose à 13:38:15 pour
ticket-115 (approuvé 13:23, doc 13:27) : 120, 121, 128, 114 et leurs transitifs.

Le code en cause :
- `livraison_arrete_la_file` → `_pr_ouverte` → `_attente_merge_sans_ci`
  (`services/file/pipeline_file_livraison.py`) appelle `attendre_merge_et_syncer`
  (`services/pipeline/pipeline_fin_de_file.py`). Un résultat faux passe par
  `_sans_dependants_sautes` puis `sauter_dependants` et `dependants_a_sauter`
  (`services/livraison/attente_dependance.py`), qui écrit
  « sauté : dépend de … non mergé » et retire dépendants directs et transitifs.
- `CIWatcher.attendre_merge` (`services/livraison/ci_watcher.py`) rend `False`
  aussi bien pour une PR bloquée que pour une PR qu'il ne suit pas encore :
  dans ce dernier cas il relit la PR par `pr_mergee`
  (`services/livraison/suivi_des_merges.py`), qui ne compte que `merged` et rend
  `False` pour une PR encore ouverte, ou une relecture impossible. Une livraison
  en cours est donc lue comme un échec définitif.
- `attendre_merge_et_syncer` borne l'attente à `attente_merge_max_s` (600 s par
  défaut, `config.py`), plus court que le délai du watcher (deux phases 2 et une
  marge) et que l'attente d'ADR-065 (`attente_des_merges.py`, 2 700 s). Une
  expiration est journalisée « délai d'attente du merge dépassé » : cette ligne
  est absente du journal du 04/12, ce qui confirme que le « non mergé » est
  rendu sans attendre le délai.

Le diagnostic est donc : l'attente existe, mais elle ne distingue pas « pas
encore mergé » de « bloqué ou fermé », et saute dans les deux cas. ADR-051
(la phase 1 libère le verrou, `depends_on` bloque jusqu'au merge) et ADR-065
(une livraison attend, borné, les PR confiées à `CIWatcher`) disent que le
dépendant attend ; ce chemin ne le fait pas. Le codeur confirme d'abord la
cause exacte par un test qui la reproduit, avant de corriger.

## Solution proposée
- Distinguer trois issues d'une PR de file : mergée, échouée (bloquée, fermée,
  CI rouge, refus de merge), encore en cours (ouverte, livraison ou phase 2
  non finies). Seule une PR en cours déclenche l'attente ; seule une issue
  « échouée » saute les dépendants.
- Pour une PR en cours, `attendre_merge_et_syncer` (ou son appelant dans
  `pipeline_file_livraison.py`) attend jusqu'au même délai que le watcher, sans
  dépasser ce qu'ADR-065 admet, puis relit la PR ; au-delà du délai, les
  dépendants sautent comme aujourd'hui, avec la ligne « délai d'attente du merge
  dépassé ».
- Réutiliser `CIWatcher.attendre_merge` et `pr_visee` / `en_cours` plutôt
  qu'ajouter un second mécanisme ; la relecture `etat_pr` doit pouvoir dire
  « open » sans le confondre avec une erreur.
- Aucun changement pour les tickets sans dépendant dans le reste de la file :
  ils continuent de partir sans attendre (chemin `attendre_si_dependant`
  inchangé sauf si la même confusion y est présente, auquel cas la même
  correction s'y applique).

## Critères d'acceptation
- [ ] Un test de `backend/tests/test_pipeline_file.py` fait approuver un ticket
  de file dont la PR est ouverte mais pas encore mergée au moment du contrôle,
  avec `merge_without_ci`, puis la fait merger : le dépendant n'est pas sauté,
  il démarre après le merge, et le journal ne contient pas « sauté ».
- [ ] Un test du même fichier fait échouer la PR (bloquée ou fermée) pendant
  l'attente : le dépendant direct et ses transitifs sont sautés avec
  « dépend de … non mergé » et « sauté », comme avant.
- [ ] Un test fait dépasser le délai d'attente : les dépendants sautent et le
  journal porte « délai d'attente du merge dépassé ».
- [ ] Un test de `backend/tests/test_attente_dependance.py` couvre
  `sauter_dependants` et `dependants_a_sauter` inchangés (ticket sans PR
  mergée, dépendants transitifs).
- [ ] Un test couvre la lecture d'état d'une PR encore ouverte dans
  `services/livraison/suivi_des_merges.py` : elle est distinguée d'une erreur
  de relecture et d'une PR fermée sans merge.
- [ ] Le diff modifie `services/livraison/suivi_des_merges.py` ou
  `services/livraison/ci_watcher.py` pour que cette distinction existe, et
  `services/file/pipeline_file_livraison.py` ou
  `services/pipeline/pipeline_fin_de_file.py` pour que seule l'issue « échouée »
  appelle `sauter_dependants`.
- [ ] Un ticket sans dépendant dans la file ne déclenche aucune attente : un
  test de `backend/tests/test_pipeline_file.py` le vérifie avec un double du
  watcher dont `attendre_merge` n'est pas appelé.
- [ ] Le diff ne modifie ni `agents.json` ni `memory/contraintes.md`.
- [ ] Une ADR au prochain numéro libre de `memory/decisions.md` complète ADR-065
  et dit que le dépendant de file attend une livraison en cours, et ce qui
  l'en dispense.
- [ ] Aucun fichier modifié ne dépasse 300 lignes.

## Ce que ça ne fait pas
- Ne change ni `attente_merge_max_s` ni `_ATTENTE_MAX_S` au-delà de ce qui est
  nécessaire pour les aligner sur le délai du watcher ; pas de nouveau réglage.
- Ne reprend pas un dépendant déjà sauté : seul le contrôle au moment du
  passage du ticket suivant change, le journal du 04/12 ne se rejoue pas.
- Ne force aucun merge et ne contourne pas une CI rouge ou un refus de GitHub
  (ADR-030, ADR-039) : une PR échouée saute toujours ses dépendants.
- Ne touche pas la livraison elle-même (rebase, tests rejoués, push) ni
  l'attente de phase 1 d'ADR-065.
- Ne traite pas la durée de la livraison (une quinzaine de minutes ce jour-là,
  tests rejoués après rebase) : seulement ce que la file en fait.

## Dépendances
Aucune.

## Estimation
1 jour.

## Risques
- Une attente trop longue immobilise la file ; elle reste bornée et journalisée.
- Si la cause réelle diffère du diagnostic (par exemple une PR jamais inscrite
  au watcher sous `merge_without_ci`), le test de reproduction doit le montrer
  avant la correction et le ticket se corrige en conséquence.
