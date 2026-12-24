---
id: ticket-1125
title: "Ideas from four external skills, and two ticket-writing rules, enter our skills"
type: docs
status: done
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-24
---

# ticket-1125 — Les idées de quatre skills externes, et deux règles d'écriture de fiche, entrent dans nos skills

## Objectif

Reprendre, réécrites et sourcées, les idées utiles de quatre outils repérés
par Benjamin le 24/12, et écrire dans `new-ticket` deux règles apprises le
même jour.

## Contexte

Benjamin a demandé un avis sur cinq dépôts populaires (frontend-design,
grill-me, Hyperframes, agent-browser, find-skills). Règle de la maison : on
reprend les idées, on n'installe rien. Relecture du 24/12 : aucun n'est à
installer ; find-skills est écarté (télémétrie par défaut, écrit dans
`.claude/skills/`), Hyperframes et agent-browser sont écartés comme outils,
les quatre autres donnent des idées.

Le même jour : la fiche finances 108 a été refusée trois tours parce que ses
critères étaient des mesures à l'écran, et le ticket-1115 a borné à
120 000 caractères le diff lu par l'audit sécurité et le validateur.

`.claude/` est protégé en écriture pour les agents : ticket fait à la main.

## Solution proposée

- `agents/plugin/skills/design-ui/SKILL.md` : trois défauts au §4
  (habillage de gabarit, numéros sans suite, audace partout) et les textes
  d'interface au §5.
- `.claude/skills/refonte-graphique/SKILL.md` : les trois partis par défaut
  de 2026 et la question « l'aurais-je proposée à un autre projet ? ».
- `.claude/skills/brainstorming/SKILL.md` : un fait se cherche, les questions
  en un tour numéroté avec leur réponse recommandée, qui devient l'hypothèse
  en autonomie.
- `.claude/skills/verification-before-completion/SKILL.md` : lire la page en
  texte (`ariaSnapshot`) pour une présence, ne jamais attendre `networkidle`,
  et lancer Edge (`channel: 'msedge'`) quand Smart App Control bloque le
  Chromium de Playwright (essayé le 24/12).
- `.claude/skills/new-ticket/SKILL.md` : une mesure à l'écran n'est jamais un
  critère ; la limite de 120 000 caractères.
- `docs/inspirations.md` : trois entrées au format ADR-077 (Hyperframes n'en a pas : sa reprise vit hors dépôt, et `test_inspirations.py` exige un fichier dérivé du dépôt ; le `LISEZMOI.md` des vidéos porte lui-même sa source).

## Critères d'acceptation

- [x] `agents/plugin/skills/design-ui/SKILL.md` nomme l'habillage de gabarit, les numéros 01 / 02 / 03 et l'audace en un seul endroit parmi les défauts du §4
- [x] `.claude/skills/new-ticket/SKILL.md` dit qu'une mesure à l'écran n'est jamais un critère et cite la limite de 120 000 caractères
- [x] `docs/inspirations.md` porte une entrée pour frontend-design, grilling et agent-browser, chacune avec version, commit et date
- [x] `backend/tests/test_inspirations.py` passe

## Ce que ça ne fait pas

- Rien n'est installé ; aucun skill externe n'est déclaré à un rôle.
- La méthode de relecture d'Hyperframes va dans le `LISEZMOI.md` des vidéos
  du portfolio, hors dépôt.
