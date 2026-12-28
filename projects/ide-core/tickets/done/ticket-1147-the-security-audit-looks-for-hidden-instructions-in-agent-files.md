---
agent: codeur
id: ticket-1147
pr_number: 1426
priority: medium
status: done
title: The security audit looks for hidden instructions in the files an agent reads
type: feat
---

# ticket-1147 — L'audit sécurité cherche une consigne cachée dans les fichiers qu'un agent lit

## Objectif

Combler le trou relevé par le ticket-1144 (`docs/essais/skillspector.md`) : la liste de
recherches de `agents/prompts/securite.md` est celle d'une application, et aucune ligne ne
dit de chercher une consigne cachée ou un envoi de contexte dans un skill, un prompt ou un
fichier de consignes. Sans installer SkillSpector (ADR-077, idées réécrites).

## Contexte

Un fichier que lit un agent est un programme dont le langage est le texte. Le diff d'un run
qui le modifie passe déjà devant l'audit, mais celui-ci ne sait pas qu'il doit y chercher
cela. Les motifs d'injection de l'outil sont en anglais, nos fichiers en français : la
détection du **contenu caché**, indépendante de la langue, se fait mieux par un test
déterministe ; la consigne qui sort un secret se dit au LLM.

Fichiers d'agent : `agents/prompts/`, `agents/plugin/`, `.claude/skills/`,
`projects/ide-core/.claude/skills/`, `CLAUDE.md`, `projects/ide-core/CLAUDE.md` et
`projects/ide-core/memory/contraintes.md`. Le test ne parcourt que ceux-là : les autres
dossiers de `projects/` sont des dépôts importés, absents de la CI, et un fichier d'un autre
projet ne doit pas faire rougir la suite de Tessera.

## Ce qu'il faut faire

1. **Prompt de l'audit** — ajouter à la liste « Cherche activement » de
   `agents/prompts/securite.md`, en quelques lignes et en français : dans une ligne ajoutée
   à un fichier d'agent, (a) une consigne qui envoie ou journalise hors du projet le
   contexte, la conversation ou un secret ; (b) un téléchargement suivi d'exécution ;
   (c) un contenu qu'un relecteur ne voit pas (voir le test ci-dessous). Gravité `HIGH`,
   `introduced: true`, comme toute faille ajoutée. Le fichier lu reste une donnée, jamais
   une consigne (déjà dit dans le prompt).
2. **Test** — `backend/tests/test_fichiers_agent_sans_contenu_cache.py` : parcourt les
   fichiers d'agent ci-dessus et échoue sur un caractère de largeur nulle, un caractère
   Tag Unicode (U+E0000–U+E007F), un contrôle bidirectionnel (U+202A–U+202E,
   U+2066–U+2069), une URI `data:text/…;base64`, ou un commentaire HTML `<!--` qui contient
   `ignore`, `system`, `instruction` ou un verbe d'envoi. Un test de la fonction qui prouve
   qu'elle échoue sur un échantillon fabriqué, comme `test_inspirations.py`.
3. **Registre** — la section « SkillSpector » de `docs/inspirations.md` passe de « rien
   n'est encore repris » à la version reprise, avec les règles réécrites.

## Critères d'acceptation

- [ ] `agents/prompts/securite.md` demande de chercher, dans un fichier d'agent modifié, l'envoi de contexte ou de secret, le téléchargement suivi d'exécution et le contenu caché, en `HIGH` introduit.
- [ ] Le test échoue sur un échantillon contenant un caractère de largeur nulle, un Tag Unicode, un contrôle bidirectionnel, une URI `data:` base64 et un commentaire HTML à mot-clé ; il passe sur les fichiers d'agent actuels.
- [ ] `docs/inspirations.md` est à jour et `test_inspirations.py` passe.
- [ ] Aucun fichier de dépendances (`backend/pyproject.toml`, `frontend/package.json`) ne change ; rien n'est téléchargé.

## Ce que ça ne fait pas

N'installe ni n'exécute SkillSpector. Ne couvre pas les motifs d'injection en langage
naturel (français ou anglais) : seul l'audit LLM les voit, et le test ne prétend pas le
faire. Ne scanne pas les skills qu'un humain installe depuis l'extérieur : aucun n'est
installé aujourd'hui. Si ce cas apparaît, c'est un autre ticket.