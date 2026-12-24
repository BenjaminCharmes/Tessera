---
agent: codeur
created: '2026-12-24'
depends_on: []
id: ticket-1127
priority: medium
status: todo
title: 'Le .venv du backend n''a plus l''extra dev : pytest, ruff et mypy introuvables,
  la vérification échoue en 0 s'
type: fix
---

## Signalement

- Source : agent:codeur@ticket-1118
- Nature : bug
- Projet source : ide-core
- Catégorie : outil_casse
- Composant : verification

## Description

Run ticket-1118, tour 2. `uv run python -m pytest` (et ruff, mypy) depuis backend/ répond « No module named pytest » : backend/.venv ne contient pas l'extra `dev` de pyproject.toml ([project.optional-dependencies]). Le testeur rapporte « pytest 0 s, ruff 0 s », ce qui renvoie au codeur un échec qu'aucune correction de code ne peut lever. Le diff ne touche ni pyproject.toml ni uv.lock. Piste : verifier.py ou l'étape de test devrait lancer `uv run --extra dev`, ou bien l'environnement devrait être resynchronisé avec l'extra dev. Il faudrait aussi distinguer « commande qui ne démarre pas » de « tests rouges » dans le retour fait au codeur.

## Critères d'acceptation

- [ ] À écrire au triage