---
id: ticket-1144
title: "Evaluate a skill scanner for the security step, without following it live"
type: design
status: todo
pr_number: null
priority: low
agent: architect
depends_on: []
estimated_days: 0.5
created: 2026-12-28
---

# ticket-1144 — Évaluer un scanner de skills pour l'étape sécurité

## Objectif

Dire si SkillSpector (https://github.com/nvidia/skillspector), qui cherche
l'injection de prompt, l'exfiltration et les risques de chaîne
d'approvisionnement dans les skills et les configurations MCP, apporte
quelque chose à Tessera, dont l'audit sécurité lit le diff d'un run mais pas
les skills que les agents chargent.

## Contexte

Source : radar Vigie de la semaine 2026-W52. L'ADR-077 impose qu'un outil
externe dont on s'inspire s'inscrive dans `docs/inspirations.md` et ne se
suive jamais en direct. Les skills livrés aux agents vivent sous
`agents/plugin/skills/`.

Le ticket est de type `design` : l'architect tient la production, parce qu'il
lit le web (`WebFetch`) et que le codeur d'ide-core ne le peut pas. La note
cite, pour chaque règle décrite, le fichier du dépôt relu où elle se trouve ;
ce qui n'a pas pu être lu est dit non lu, jamais reconstitué.

## Critères d'acceptation

- [ ] `docs/inspirations.md` porte une section « SkillSpector » avec les mêmes champs que les autres (dépôt, version relue, date, mode, licence, fichiers dérivés).
- [ ] `docs/essais/skillspector.md` décrit ce que l'outil vérifie, d'après la lecture de son dépôt à une version nommée, et ce que donnerait chacune de ses règles sur les skills de `agents/plugin/skills/`, relus à la main.
- [ ] La note conclut par un seul mot d'ordre, avec sa raison : écarter, reprendre des règles en idées réécrites, ou proposer un ticket d'intégration.
- [ ] Rien n'est installé ni téléchargé à l'exécution : aucun fichier de dépendances (`backend/pyproject.toml`, `frontend/package.json`) ne change.

## Ce que ça ne fait pas

N'exécute pas l'outil et ne modifie ni l'audit sécurité ni un skill.
