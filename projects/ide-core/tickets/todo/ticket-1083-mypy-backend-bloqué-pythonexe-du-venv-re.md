---
agent: codeur
created: '2026-12-03'
depends_on: []
estimated_days: 1
id: ticket-1083
pr_number: null
priority: high
status: todo
title: 'A test step refused by Smart App Control blocks the run at once instead of sending the coder back three times'
type: fix
---

# ticket-1083 — Un refus de Smart App Control arrête le run au lieu de renvoyer trois fois le codeur

## Signalement

- Source : agent:codeur@ticket-054
- Nature : bug
- Projet source : finances
- Catégorie : outil_casse
- Composant : verification

## Objectif

Quand une étape de test échoue parce que Smart App Control refuse le lanceur
`python.exe` d'un `.venv`, le run s'arrête en `blocked` dès le premier tour,
avec une raison qui dit que c'est le poste, pas le code.

## Contexte

Finances, ticket-054, le 03/12 (`projects/finances/memory/pipeline-log.md`,
16:39-16:42 UTC) : un ticket 100 % frontend. Aux trois tours, le testeur écrit
bien « panne d'environnement : outil `python.exe de .venv (bloqué par Smart App
Control)` introuvable […] Ce n'est pas un test en échec » ; le pipeline renvoie
quand même le codeur (« tests rouges au tour 1, 2, 3 »), qui ne peut rien
corriger, puis bloque après trois tours. Trois appels de codeur perdus, et un
`blocked` dont la raison parle de revue.

Ce qui existe : `services/verification/reprise_sac.py` (`refuse_par_sac`,
réparation du venv, ticket-948) ; `services/verification/outil_introuvable.py`
rend le nom « python.exe de .venv (bloqué par Smart App Control) » quand
`refuse_par_sac` reconnaît la sortie, et `test_runner.py` (ligne ~274) passe
alors le résultat en `demarree=False` par `marquer_panne_d_environnement`.
`pipeline_testeur.run_tests` traite déjà un cas « rien à demander au codeur » :
deux expirations de suite → `finish_timeout_expired` (ticket-349). Une commande
introuvable, elle, renvoie volontairement au codeur (ticket-157 : il peut
manquer une dépendance que le code doit déclarer). Le refus de Smart App
Control n'est pas ce cas : c'est le lanceur du poste qui est refusé, après que
la réparation de 948 a déjà été tentée.

## Solution proposée

1. `TestResult` (`services/verification/resultat_de_test.py`) gagne un champ
   booléen `refus_du_poste` (défaut `False`), documenté par un commentaire.
2. Là où `test_runner.py` marque une panne d'environnement, il pose
   `refus_du_poste = True` quand la sortie de l'étape est reconnue par
   `refuse_par_sac` (le même test qu'`outil_introuvable`, pas une comparaison
   de libellé).
3. `pipeline_testeur.run_tests`, hors `reprise` : un résultat avec
   `refus_du_poste` termine le run par une nouvelle issue, dans un **nouveau
   module** `services/pipeline/arret_poste.py` (`pipeline_outcomes.py` dépasse
   déjà le plafond de lignes) : ticket en `blocked`, commit de travail non
   approuvé comme `finish_timeout_expired`, événement `ERROR` et
   `PIPELINE_DONE` avec `reason="test_environment_refused"`, ligne de journal
   `[ticket-…] BLOCKED — testeur: lanceur refusé par Smart App Control sur
   l'étape `<commande>` (poste, pas le code)`.
   En `reprise`, `run_tests` rend `False` comme aujourd'hui.

## Critères d'acceptation

- [ ] `resultat_de_test.py` déclare `refus_du_poste: bool = False` sur `TestResult`.
- [ ] `test_runner.py` pose `refus_du_poste = True` quand la sortie de l'étape en échec est reconnue par `refuse_par_sac`, et seulement alors.
- [ ] Le nouveau module `backend/src/tessera/services/pipeline/arret_poste.py` termine le run en `blocked` avec un commit non approuvé et `reason="test_environment_refused"`, et la raison journalisée nomme Smart App Control et la commande de l'étape.
- [ ] `pipeline_testeur.run_tests` (hors `reprise`) rend le `PipelineResult` de ce module dès le premier résultat qui porte `refus_du_poste`, sans rendre `False`.
- [ ] Un test montre qu'un run dont la suite est refusée par Smart App Control au tour 1 finit `blocked` sans second appel au codeur.
- [ ] Un test montre qu'une commande introuvable sans refus de Smart App Control (`demarree=False`, `refus_du_poste=False`) rend toujours `False` (le codeur reprend, ticket-157).
- [ ] Un test montre qu'en `reprise`, un refus de Smart App Control rend `False`.
- [ ] `arret_poste.py` fait moins de 300 lignes et chaque fonction publique a son test.

## Ce que ça ne fait pas

- Ne change pas la réparation du venv (ticket-948) : elle ne copie que depuis
  la racine des interpréteurs uv. Depuis le 27/11, les venv réparés à la main
  prennent le lanceur signé de Python 3.11 (python.org) ; étendre la
  réparation à cette source est un autre ticket, à décider.
- Ne relance pas le run après réparation et ne prévient pas l'utilisateur
  autrement que par la raison du `blocked`.
- Ne touche ni le cas de la commande introuvable, ni les deux expirations.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Un faux positif de `refuse_par_sac` bloquerait un run réparable par le codeur :
le motif exige déjà le code 4551 (ou son message) **et** un chemin `.venv`.
