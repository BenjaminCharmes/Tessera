---
id: ticket-1073
title: "Bureau room header keeps its actions visible at narrow widths"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-02
---

# ticket-1073 — L'en-tête d'une pièce du Bureau garde ses actions visibles en fenêtre étroite

## Objectif

Qu'à toute largeur de fenêtre de l'app desktop, les actions d'une pièce du Bureau (services, « Fil », arrêt)
restent visibles et cliquables, le titre du ticket se tronquant en premier.

## Contexte

Audit d'interface du 02/12, largeurs intermédiaires (768, 1 024, 1 280 px, fenêtre Tauri réduite) : dans
`components/BureauView/Piece.tsx`, la bande d'en-tête d'une pièce est une seule ligne
`flex items-center justify-between` dans une pièce `overflow-hidden`. Le groupe de droite (pastille d'état,
`BoutonServices`, `ActionsDuRun`) n'a ni `shrink-0` ni retour à la ligne : à 1 024 px avec un run en cours, le
bouton « Fil » est coupé au bord de la pièce, à 768 px il disparaît. Le titre du ticket (`truncate`) ne cède
pas assez parce que le groupe de droite rétrécit lui aussi.

Règle 03 de `design/regles/regles-ui.md` : aucun texte essentiel ni contrôle coupé. Les sprites et le sol ne
sont pas concernés (ADR-070).

## Solution proposée

- Le groupe de droite de la bande prend `shrink-0` ; le groupe de gauche garde `min-w-0` pour que le titre du
  ticket se tronque d'abord.
- La bande passe en `flex-wrap` : quand même le nom du projet et les actions ne tiennent pas, les actions
  passent sous le nom au lieu d'être coupées.

## Critères d'acceptation

- [ ] Dans `components/BureauView/Piece.tsx`, la bande d'en-tête porte `flex-wrap`, et le conteneur des actions
  (celui qui rend `ActionsDuRun`) porte `shrink-0`.
- [ ] Le paragraphe `data-testid="ticket-en-cours"` garde `truncate` et son conteneur garde `min-w-0`.
- [ ] Un test de `Piece` vérifie que le conteneur qui contient le bouton « Fil » d'un run porte la classe
  `shrink-0`.
- [ ] Le diff ne modifie que des fichiers sous `frontend/src/components/BureauView/`.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Un retour à la ligne de la bande change la hauteur de la pièce : vérifier que la hauteur du sol (`SolEtire`)
ne dépend pas de celle de la bande.
