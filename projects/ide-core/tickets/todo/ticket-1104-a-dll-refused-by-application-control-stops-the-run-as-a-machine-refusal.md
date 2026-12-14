---
id: ticket-1104
title: "A DLL refused by Windows application control inside a test step stops the run as a machine refusal instead of sending the work back to the coder"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-14
---

# ticket-1104 — Une DLL refusée par le contrôle d'application arrête le run comme un refus du poste

## Objectif

Quand une étape de tests échoue parce que Smart App Control refuse une DLL d'un paquet du `.venv`, le run s'arrête en nommant le poste, au lieu de rendre trois fois le travail au codeur.

## Contexte

Le 14/12, le ticket-061 d'un projet piloté a été refusé après trois tours. Son étape `uv run python -m mypy` sortait :

```
…\.venv\Scripts\python.exe: Error while finding module specification for 'mypy.__main__' (ImportError: DLL load failed while importing mypy: Une strat�gie de contr�le d�application a bloqu� ce fichier.)
```

Le ticket ne touchait que le frontend. Le codeur a dit lui-même, au tour 3, que la panne venait du poste. Le ticket-1083 arrête déjà un run quand le poste refuse le lanceur du `.venv` (`finish_environment_refused`, `services/pipeline/arret_poste.py`), mais ce cas-ci lui échappe pour deux raisons, lues dans le code :

- `services/verification/test_runner.py` n'appelle `refuse_par_sac` que si `outil_introuvable` a reconnu l'étape : une DLL refusée à l'import d'un module n'est pas un outil introuvable.
- `_MARQUEURS` de `services/verification/reprise_sac.py` attend « contr[ôo]le d.application a bloqu ». La sortie de Windows arrive mal décodée, les lettres accentuées et l'apostrophe remplacées par U+FFFD (« contr�le d�application a bloqu� ») : le marqueur ne correspond pas.

## Solution proposée

- `reprise_sac.py` : le marqueur français tolère un caractère quelconque à la place de « ô » (comme il le fait déjà pour l'apostrophe) ; ajouter le marqueur « DLL load failed while importing » accompagné d'un des marqueurs de blocage, pour ne pas confondre avec une DLL simplement absente.
- `test_runner.py` : `result.refus_du_poste` se calcule sur la sortie de l'étape en échec, que `outil_introuvable` l'ait reconnue ou non ; `refuse_par_sac` garde sa condition sur `.venv`.
- Rien ne change dans `arret_poste.py` : il termine déjà le run en `blocked` sans appeler le codeur.

Hors périmètre : réparer le `.venv` (un paquet compilé ne se répare pas par le remplacement du lanceur) ; le message d'arrêt peut dire que le paquet est à installer sans binaire ou à épingler.

## Critères d'acceptation

- [ ] Un test de `backend/tests/test_reprise_sac.py` vérifie que `refuse_par_sac` rend `True` pour la sortie du contexte ci-dessus, caractères U+FFFD compris
- [ ] Un test de `backend/tests/test_reprise_sac.py` vérifie que `refuse_par_sac` rend `False` pour « ImportError: DLL load failed while importing x: Le module spécifié est introuvable. » dans un `.venv`
- [ ] Un test de `backend/tests/test_refus_du_poste_runner.py` vérifie qu'une étape en échec dont la sortie est celle du contexte donne un `TestResult` avec `refus_du_poste` vrai, sans que `outil_introuvable` la reconnaisse
- [ ] Un test de `backend/tests/test_refus_du_poste_runner.py` vérifie qu'une étape en échec sur une erreur de type ordinaire (`error: Incompatible types`) garde `refus_du_poste` faux
- [ ] Le diff ne modifie pas `backend/src/tessera/services/pipeline/arret_poste.py`

## Dépendances

Aucune.

## Estimation

Un jour.

## Risques

Un faux positif arrêterait un run sur une vraie erreur de code : la condition reste étroite (marqueur de blocage et `.venv` dans la même sortie), et le run arrêté garde sa branche.
