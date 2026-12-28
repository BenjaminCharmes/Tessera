---
agent: codeur
depends_on:
- ticket-1138
id: ticket-1140
pr_number: 1414
priority: medium
status: done
title: The after-queue check is measured on nine real defects
type: chore
---

# ticket-1140 — Le contrôle après file se mesure sur neuf défauts réels

## Objectif

Mesurer, hors du produit, si le `controleur` retrouve ce que le contrôle manuel a trouvé,
sans bloquer une file saine, et à quel coût (ADR-101, ADR-095 pour la méthode).

## Contexte

Spec § 6. Corpus de neuf défauts (Devinoo, Kadoomi, Carrière, portfolio) au SHA d'avant leur
correction, plus au moins six files saines au SHA d'après. Dépôts privés : seuls des SHA et
des phrases entrent dans le corpus, aucun diff.

## Critères d'acceptation

- [ ] `docs/essais/controle-apres-file/corpus.json` porte les entrées (`id`, projet, `sha`, `classe`, écran, largeur, ticket d'origine, preuve de la correction, phrase écrite avant tout rejeu) et un `gel_sha256`, figé avant le premier appel mesuré.
- [ ] `scripts/banc_controle.py` rejoue deux bras (Sonnet 5.5, Opus 5.5) sans push, PR ni `RunLock`, hors `IDE_WORKTREES_DIR`, et ne touche ni `backend/src`, ni `agents.json`, ni `agents/prompts/` avant sa conclusion.
- [ ] La règle est celle de la spec : 7 défauts sur 9 retrouvés avec preuve, aucune file saine bloquée, médiane ≤ 8 $ et ≤ 45 min ; plafond de l'essai 60 $.
- [ ] Les résultats vont dans `docs/essais/controle-apres-file/resultats.jsonl`, chacun recopiant le `gel_sha256`.
- [ ] Une ADR de conclusion dit le bras retenu ou « non concluant » et laisse `mode: observe` dans ce cas.
- [ ] Un test couvre la lecture du corpus et la règle de décision, sans appel de modèle.

## Ce que ça ne fait pas

N'adopte rien : adopter un bras ou passer un projet en `bloque` est une autre décision.