---
id: ticket-1065
title: "Shared UI rules, copied into every project"
type: chore
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-01
---

# ticket-1065 — Des règles d'interface communes, recopiées dans chaque projet

## Objectif

Que les agents et les sessions de chaque projet lisent les mêmes règles d'interface, tenues à un seul endroit :
`design/regles/regles-ui.md` du dépôt Tessera, recopié dans chaque projet par un script.

## Contexte

Benjamin a validé le 01/12 un cadre d'interface commun (19 thèmes, décisions sur les bibliothèques, PWA,
téléphone). Le texte est déjà committé avec ce ticket dans `design/regles/regles-ui.md`. Chaque projet a sa
charte `projects/<projet>/memory/design.md`, lue par ses agents, mais rien ne les relie aux règles communes.
Kadoomi tient déjà un mécanisme voisin pour son kit (`projects/kadoomi/scripts/kit-sync.mjs` : empreinte,
copie, `--check`), qui sert de modèle.

Les projets sous `projects/` sont pour la plupart des dépôts git distincts : le script écrit des fichiers et ne
fait aucune opération git ; chaque projet committe sa copie par son propre ticket.

## Solution proposée

`scripts/regles_ui_sync.py` (stdlib seule) :
- lit `design/regles/regles-ui.md`, calcule son empreinte (sha256, 12 premiers caractères) ;
- pour chaque projet de `projects/` qui a un `memory/design.md` (ou les seuls projets passés par `--projet`,
  répétable) :
  - écrit `memory/regles-ui.md` : une ligne d'en-tête (« Copie de `design/regles/regles-ui.md` de Tessera,
    empreinte `<empreinte>`. Ne pas modifier ici : corriger la source puis relancer le script. »), puis le texte
    source tel quel ;
  - pose ou remplace, juste après le premier titre de `memory/design.md`, un bloc délimité par
    `<!-- regles-ui:debut -->` et `<!-- regles-ui:fin -->` qui dit en deux lignes que les règles communes sont dans
    `memory/regles-ui.md` (avec l'empreinte), et que la charte du projet les précise sans les contredire ;
    le reste de `design.md` n'est jamais modifié, et un second passage ne change rien ;
- `--check` n'écrit rien et sort en code 1 en listant les projets dont la copie ou le bloc est absent ou périmé ;
- `--racine` (défaut : la racine du dépôt) pour que les tests travaillent dans un dossier temporaire.

## Critères d'acceptation

- [ ] `scripts/regles_ui_sync.py` existe, n'importe que la bibliothèque standard, et ne lance aucune commande git.
- [ ] Un passage sur une racine temporaire à deux projets écrit `memory/regles-ui.md` (en-tête avec l'empreinte,
  puis le texte source à l'identique) et pose le bloc délimité juste après le premier titre de `design.md`,
  le reste du fichier inchangé octet pour octet.
- [ ] Un second passage ne modifie aucun fichier ; après une modification de la source, le bloc et la copie
  portent la nouvelle empreinte et le bloc n'est pas dupliqué.
- [ ] Un projet sans `memory/design.md` est ignoré ; `--projet` limite le passage aux projets nommés.
- [ ] `--check` sort en code 0 quand tout est à jour, en code 1 avec le nom du projet sinon, sans rien écrire.
- [ ] Les tests vivent dans `backend/tests/test_regles_ui_sync.py`, sur le modèle de `test_prochain_numero.py`,
  et ne touchent jamais au vrai dossier `projects/`.

## Ce que ça ne fait pas

- Ne lance pas le script sur les vrais projets : la recopie projet par projet se fait par les tickets d'audit.
- Ne modifie pas `design/regles/regles-ui.md`.
- Ni grille d'audit, ni test des classes interdites, ni kit commun : tickets suivants.
