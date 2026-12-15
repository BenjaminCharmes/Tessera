---
id: ticket-1105
title: "Humanizer v5.0.0 is reviewed against what we took"
type: docs
status: todo
pr_number: null
priority: low
agent: codeur
depends_on: []
estimated_days: 0.25
created: 2026-12-15
---

# ticket-1105 — Humanizer v5.0.0 est relu

## Objectif

Relire l'écart de `blader/humanizer` entre la version relue `v4.0.0` et la
`v5.0.0`, et reporter dans `agents/prompts/doc-fonctionnelle.md` ce qui vaut
(ADR-077, ticket-715).

## Contexte

Source : radar Vigie de la semaine 2026-W50 (écrit le 14/12),
https://github.com/blader/humanizer/releases/tag/v5.0.0, publiée le 13/12.
`docs/inspirations.md` porte `v4.0.0` en `Version relue` (ticket-924) et
`v3.1.0` en `Version reprise`.

Deux versions depuis, lues le 15/12 dans leurs notes :

- `v4.1.0` (13/12) : installation par `gh skill` et plugin Codex, sans effet
  ici. Le texte informel est davantage laissé tel quel ; les plages numériques
  (20–25 °C, pp. 12–18) gardent leur demi-cadratin ; plus de conclusions vides
  et de renvois vagues (« the part worth sharing ») détectés. Portée : anglais
  seulement.
- `v5.0.0` (13/12) : une seule réécriture rendue, sans commentaire ; le sens
  et la voix de l'auteur se vérifient avant les 26 motifs ; citations,
  pauses voulues et écriture informelle mieux protégées ; la réécriture se
  relit elle-même (fragments mis en scène, explications répétées). Elle peut
  toujours **ajouter des détails absents du brouillon**, comme la v4.

Diff `v4.0.0...v5.0.0` : `SKILL.md` +216 −306, nouveau
`skills/humanizer/SKILL.md` (408 lignes), `tests/edits.md` (65 lignes).

Codeur d'ide-core sans accès web : la relecture des fichiers du dépôt se fait
**à la main** par la session ide-core, comme au ticket-924.

## Solution proposée

- Lire `skills/humanizer/SKILL.md` et `tests/edits.md` de `v5.0.0`.
- Candidats à reprendre, réécrits en français : la conclusion vide et le
  renvoi vague de la `v4.1.0`, l'autocontrôle de la réécriture de la `v5.0.0`.
- À ne pas reprendre : l'ajout de détails absents du brouillon, contraire à
  ADR-057, déjà écarté au ticket-924.
- Noter la relecture dans la section Humanizer de `docs/inspirations.md`.

## Critères d'acceptation

- [ ] `docs/inspirations.md` porte `v5.0.0` en `Version relue`, avec la date
      de relecture et ce numéro de ticket
- [ ] La section Humanizer de `docs/inspirations.md` dit ce qui est repris de
      `v4.1.0` et `v5.0.0` et ce qui ne l'est pas, avec la raison
- [ ] Si une idée est reprise, le diff de `agents/prompts/doc-fonctionnelle.md`
      la porte dans « Comment écrire », et `docs/inspirations.md` met la
      `Version reprise` à `v5.0.0`
- [ ] `backend/tests/test_inspirations.py` passe

## Ce que ça ne fait pas

- Ne recopie aucun texte du dépôt source : idées réécrites seulement.
- Ne touche pas au guide de style du portfolio, qui vit dans son propre dépôt.
