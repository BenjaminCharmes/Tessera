---
id: ticket-1099
title: "The housekeeping report prunes heavy folders while walking, so a full run ends"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-12
---

# ticket-1099 — Le relevé de ménage ne descend plus dans les dossiers lourds

## Objectif
Que `python scripts/releve_menage.py`, lancé sans `--projets`, finisse en un temps borné,
au lieu de parcourir les dépendances et caches de chaque projet.

## Contexte
Constat du 12/12 : le relevé complet ne se termine pas en 20 minutes, alors que chaque projet
lancé seul finit. La cause est dans `backend/src/tessera/services/projets/releve_menage.py` :
`_fichiers_du_projet` énumère `projet.rglob("*")`, qui descend dans **tous** les dossiers,
puis écarte après coup ceux de `_DOSSIERS_IGNORES` (`.git`, `node_modules`, `.venv`,
`__pycache__`, `dist`) en testant les parties du chemin. L'exclusion se fait donc après la
traversée : un `node_modules` est entièrement parcouru avant d'être ignoré. S'y ajoute que la
liste ne couvre pas `.next`, `.mypy_cache`, `.pytest_cache` (présents dans des projets de
`projects/`), `build`, `target`. `adr_et_orphelines` appelle `_fichiers_du_projet`, et
`fichiers_memoire` fait un `rglob` limité à `memory/`, qui n'est pas en cause.

## Solution proposée
Remplacer le `rglob` de `_fichiers_du_projet` par un parcours qui élague : `os.walk` (ou
`Path.walk`) en retirant de `dirnames` les dossiers exclus avant de descendre, sans suivre les
liens symboliques de dossier. Compléter `_DOSSIERS_IGNORES` avec `.next`, `.mypy_cache`,
`.pytest_cache`, `.ruff_cache`, `build`, `target`. Le résultat reste le même : mêmes
suffixes, mêmes fichiers retenus hors dossiers exclus.

## Critères d'acceptation
- [ ] `_fichiers_du_projet` de `releve_menage.py` n'appelle plus `rglob` et ne descend jamais dans un dossier de `_DOSSIERS_IGNORES` (élagage de `dirnames` pendant le parcours)
- [ ] `_DOSSIERS_IGNORES` contient aussi `.next`, `.mypy_cache`, `.pytest_cache`, `.ruff_cache`, `build` et `target`
- [ ] Un test de `backend/tests/test_releve_menage.py` place, dans un faux projet, un `node_modules` portant une citation `ADR-001` : l'ADR est signalée comme non citée, comme avant
- [ ] Un test du même fichier prouve l'élagage : avec un double de `os.walk` (ou un espion), aucun chemin sous `node_modules` n'est lu ni énuméré
- [ ] Les tests existants de `test_releve_menage.py` passent sans changement de leurs assertions

## Ce que ça ne fait pas
Ne change ni le format du rapport, ni le calcul des tickets bloqués (un `git log` par fiche,
déjà borné à 30 s), ni `fichiers_memoire`. N'ajoute pas de plafond de temps global ni
d'option de ligne de commande. Ne touche pas aux autres scripts de `scripts/`.

## Dépendances
Aucune.

## Estimation
Une demi-journée.

## Risques
Un projet qui range de la mémoire sous un dossier nommé `build` ou `target` ne serait plus
compté pour les citations d'ADR ; aucun projet actuel ne le fait.
