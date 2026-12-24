---
agent: codeur
created: 2026-12-24
depends_on: []
estimated_days: 1
id: ticket-1122
pr_number: null
priority: low
status: todo
title: make install-hooks installs the pre-push hook from a worktree too
type: chore
---

# ticket-1122 — make install-hooks installs the pre-push hook from a worktree too

## Objectif

`make install-hooks` pose le hook `pre-push` là où git le lit, qu'on le lance
depuis le checkout ou depuis un worktree.

## Contexte

La cible `install-hooks` du `Makefile` copie vers `.git/hooks/pre-push`. Dans
un worktree, `.git` est un fichier (`gitdir: …/.git/worktrees/<nom>`), pas un
dossier : la copie échoue. Constaté le 24/12 dans un worktree de Tessera :
`.git` est un fichier, et `git rev-parse --git-path hooks` désigne le dossier
`hooks` du dépôt principal, que tous les worktrees partagent.
`projects/ide-core/CLAUDE.md` demande pourtant de lancer la cible « chaque
clone/worktree ».

`git rev-parse --git-path hooks` suit aussi `core.hooksPath` quand il est
déclaré.

## Solution proposée

La cible copie vers `$(git rev-parse --git-path hooks)/pre-push` et y applique
le `chmod`, et son message nomme ce dossier.

## Critères d'acceptation

- [ ] Dans `Makefile`, la cible `install-hooks` copie `scripts/hooks/pre-push` vers le dossier rendu par `git rev-parse --git-path hooks`, et n'écrit plus `.git/hooks/pre-push` en dur
- [ ] Le `chmod +x` de la cible vise le même fichier que la copie

## Ce que ça ne fait pas

- Il ne modifie pas `scripts/hooks/pre-push` (protégé en écriture).
- Il ne corrige pas la phrase de `projects/ide-core/CLAUDE.md` : un agent ne
  peut pas l'écrire, elle se reprend à la main après le merge.

## Dépendances

Aucune.

## Estimation

Une heure.

## Risques

- Sous Windows, `make` lance la recette dans le shell de Git Bash : la
  substitution `$(…)` s'écrit `$$(…)` dans un `Makefile`.
