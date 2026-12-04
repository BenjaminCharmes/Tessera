---
id: ticket-1096
title: "Long texts keep a readable line length on wide screens: ritual details, chat messages and the run thread"
type: fix
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: ["ticket-1095"]
estimated_days: 1
created: 2026-12-04
---

# ticket-1096 — Une ligne de lecture bornée

## Objectif
Qu'un texte long ne s'étale pas sur 1 800 px : à 1 920 px, le détail d'un rituel fait
environ 250 signes par ligne, un message du Chat jusqu'à 160, une entrée du fil d'un run
plus de 200. Audit du 02/12, B3 (le rendu Markdown est déjà borné à 75 caractères,
ticket-1072).

## Contexte
- `frontend/src/components/RituelsView/CarteRituel.tsx` : `<p className="mt-2 text-sm text-zinc-300">{rituel.detail}</p>`, sans largeur maximale, dans une carte pleine largeur.
- `frontend/src/components/ChatPanel/ChatMessageView.tsx` : bulle à `max-w-[85%]` de la colonne.
- `frontend/src/components/FilDuRun/index.tsx` et ses entrées (`EntreeSecuriteView.tsx`,
  `EntreeValidateurView.tsx`, `EntreeTesteurView.tsx`, `EntreeAnomalieView.tsx`) : textes de
  verdict et de raison sur toute la largeur du centre de l'Historique.

## Solution proposée
Borner les paragraphes de texte courant à `max-w-[75ch]` (la valeur de
`frontend/src/components/Editor/MarkdownView.tsx`) : détail d'un rituel, bulle du Chat
(`max-w-[min(85%,75ch)]` ou équivalent), paragraphes des entrées du fil. Les cartes, les
tableaux et les blocs de code gardent toute la largeur.

## Critères d'acceptation
- [ ] Le diff donne `max-w-[75ch]` (ou une borne équivalente en `ch`) au paragraphe de détail de `CarteRituel.tsx`
- [ ] Le diff borne en `ch` la largeur de la bulle de `ChatMessageView.tsx`, en gardant `85%` comme plafond
- [ ] Le diff borne en `ch` les paragraphes de texte des entrées du fil citées au Contexte
- [ ] Les tests existants de ces composants passent sans changement de leurs assertions

## Ce que ça ne fait pas
Ne touche ni aux cartes elles-mêmes (elles restent pleine largeur), ni aux tableaux, ni aux
blocs de code. Les captures à 1 920 px se refont à la main après la file.
