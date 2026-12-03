---
id: ticket-1080
title: "A project's name reads its CLAUDE.md title with a middle dot instead of an em dash"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: []
estimated_days: 0.25
created: 2026-12-03
---

# ticket-1080 — Le nom d'un projet remplace le tiret cadratin de son titre par un point médian

## Objectif

Les noms de projet affichés par Tessera (barre latérale, cartes de Projets,
en-têtes) ne portent plus de tiret cadratin.

## Contexte

L'audit UI de Tessera du 02/12 (point N2, décision 6) relève un tiret cadratin
dans chaque nom de projet : « Tessera — l'IDE qui se construit lui-même »,
« Kadoomi — listes d'envies partagées entre proches »… Seize projets sur
dix-sept l'ont. La règle UI commune les proscrit.

Ces noms viennent du premier titre du `CLAUDE.md` de chaque projet, lu par
`parse_name` dans `backend/src/tessera/services/projets/extraction_claude_md.py`.
Réécrire seize `CLAUDE.md`, chacun dans son propre dépôt, demanderait seize PR
à la main, et les projets créés ensuite reprendraient le même gabarit. La
correction se fait donc à la lecture : les fichiers ne changent pas.

## Solution proposée

Dans `parse_name`, après le retrait de la décoration `CLAUDE.md`, remplacer un
séparateur entouré d'espaces, tiret cadratin (« — ») ou demi-cadratin (« – »),
par « · » (espace, point médian, espace). Un tiret sans espaces autour
(« Habit-Tracker ») ne change pas. Le gabarit des nouveaux projets
(`gabarits_projet.py`) n'est pas touché.

## Critères d'acceptation

- [ ] Dans `extraction_claude_md.py`, `parse_name("# Tessera — l'IDE qui se construit lui-même", fallback="x")` renvoie `"Tessera · l'IDE qui se construit lui-même"` ; un test du fichier `backend/tests/test_project_loader_decoupe.py` le vérifie.
- [ ] Un test vérifie qu'un demi-cadratin entouré d'espaces (« # Vigie – veille ») donne `"Vigie · veille"`.
- [ ] Un test vérifie qu'un tiret sans espaces (« # Habit-Tracker ») reste `"Habit-Tracker"`.
- [ ] Le test existant `test_parse_name_strips_the_file_name_decoration` passe toujours : « # CLAUDE.md — projet X » donne encore le nom sans la décoration, sans point médian en tête.
- [ ] Le diff ne modifie aucun fichier `CLAUDE.md`, ni `gabarits_projet.py`.

## Ce que ça ne fait pas

- Les autres tirets cadratins de l'interface (« Chat — ide-core », types de
  ticket, `DASH` des cellules vides) restent : ils relèvent d'une autre décision.
- Le titre des `CLAUDE.md` eux-mêmes ne change pas.

## Dépendances

Aucune.

## Estimation

Un quart de journée.

## Risques

Un nom de projet qui contiendrait volontairement « — » serait réécrit : aucun
n'en a aujourd'hui en dehors du séparateur.
