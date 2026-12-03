---
agent: codeur
created: '2026-12-03'
depends_on: []
id: ticket-1083
priority: medium
status: todo
title: 'mypy backend bloqué : python.exe du .venv refusé par Smart App Control'
type: fix
---

## Signalement

- Source : agent:codeur@ticket-054
- Nature : bug
- Projet source : finances
- Catégorie : outil_casse
- Composant : verification

## Description

Sur un ticket 100 % frontend, l'étape de vérification `uv --directory backend run python -m mypy .` échoue à chaque tour (python.exe du .venv bloqué par Smart App Control). Le reviewer renvoie « tests en échec » alors que c'est une panne d'environnement, et le codeur ne peut rien corriger dans le dépôt. Le run boucle sans issue.

## Critères d'acceptation

- [ ] À écrire au triage