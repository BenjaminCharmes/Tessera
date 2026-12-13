---
agent: codeur
created: '2026-12-12'
depends_on: []
id: ticket-1100
priority: medium
status: cancelled
title: 'Ticket-120 : critère ESLint contredit par le reviewer'
type: fix
---

## Signalement

- Source : agent:codeur@ticket-120
- Nature : bug
- Projet source : affut
- Catégorie : consigne_contradictoire
- Composant : verification

## Description

Le dernier critère du ticket exige la règle no-irregular-whitespace dans frontend/eslint.config.js. Le reviewer exige de retirer ce changement, le validateur de l'ajouter. Les deux portes se renvoient le ticket sans fin. Le critère devrait être retiré du ticket ou la consigne du reviewer levée.

## Annulation

Trié le 13/12/2026 : ce n'est pas un défaut de Tessera. La fiche du ticket-120 d'Affût demandait en critère une règle dans `frontend/eslint.config.js`, fichier de configuration du lint que le garde-fou interdit au codeur (ADR-072). Le réglage a été fait à la main (affut #187) et le critère retiré de la fiche ; le ticket-120 a été approuvé ensuite. Règle retenue pour l'écriture des fiches : jamais un fichier de configuration de tests ou de lint en critère.
