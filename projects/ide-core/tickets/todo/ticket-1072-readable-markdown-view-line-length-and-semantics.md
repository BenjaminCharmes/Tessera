---
id: ticket-1072
title: "Markdown view keeps lines readable and its header and checkboxes valid"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-02
---

# ticket-1072 — La vue Markdown garde des lignes lisibles, une fiche et des cases valides

## Objectif

Qu'un ticket, une ADR ou un `CLAUDE.md` ouverts dans le cockpit se lisent en lignes de 90 signes au plus, et que
la fiche d'en-tête et les cases à cocher soient annoncées correctement.

## Contexte

Audit d'interface du 02/12 (règles 02, 04 et 09 de `design/regles/regles-ui.md`), écran « ticket ouvert » de
`components/Editor/MarkdownView.tsx` :
- le corps `.markdown-rendu` prend toute la largeur du centre : lignes de 213 signes à 1 920 px (« Ordinateur :
  plus de colonnes, jamais une ligne plus longue » ; 45 à 90 signes) ;
- axe `dlitem` (sérieux) : la fiche d'en-tête est un `<dl role="group">` ; le rôle remplace celui de liste de
  définitions, et les `dt`/`dd` n'ont plus de parent valide ;
- axe `label` (critique) : les cases des listes de tâches (`- [ ]` des critères d'acceptation) que `marked`
  rend en `<input type="checkbox" disabled>` n'ont aucun nom accessible.

## Solution proposée

- Limiter la largeur du corps rendu (fiche comprise) à environ 75 caractères (`max-w-[75ch]` sur le conteneur
  du contenu, ou `max-width: 75ch` sur `.markdown-rendu` dans `index.css`) ; le défilement reste celui du panneau.
- Retirer `role="group"` du `<dl>` ; garder son nom accessible sur un conteneur (`<section aria-label="En-tête
  du fichier">`) si un test s'en sert.
- Donner un nom aux cases de tâche après le rendu, dans le HTML assaini : `aria-label="Fait"` si cochée,
  `aria-label="À faire"` sinon (hook DOMPurify `afterSanitizeAttributes` ou extension de rendu de `marked`).

## Critères d'acceptation

- [ ] Le contenu rendu par `MarkdownView.tsx` est limité en largeur : le conteneur du corps porte `max-w-[75ch]`
  (ou une classe équivalente), ou `.markdown-rendu` déclare `max-width: 75ch` dans `frontend/src/index.css`.
- [ ] Le `<dl>` de la fiche d'en-tête n'a plus d'attribut `role` ; `MarkdownView.test.tsx` vérifie que chaque
  `dt` a un `dl` pour parent ou grand-parent.
- [ ] `MarkdownView.test.tsx` rend `- [ ] a\n- [x] b` et vérifie deux cases, nommées « À faire » et « Fait ».
- [ ] Les cases restent `disabled` et le HTML reste assaini par DOMPurify (aucune balise `script` ne passe :
  le test existant le garde).
- [ ] Le diff ne modifie aucun fichier sous `backend/`.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Un `marked` mis à jour peut changer le HTML des cases : le test le dira.
