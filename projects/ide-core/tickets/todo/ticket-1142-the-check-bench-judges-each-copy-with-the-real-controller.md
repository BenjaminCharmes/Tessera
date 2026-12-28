---
id: ticket-1142
title: "The check bench judges each copy with the real controller, on a corpus frozen by a human"
type: feat
status: todo
priority: medium
agent: codeur
depends_on: [ticket-1140]
---

# ticket-1142 — Le banc du contrôle juge chaque copie avec le vrai `controleur`

## Objectif

Brancher le juge réel sur `scripts/banc_controle.py` (ticket-1140), puis lancer l'essai
d'ADR-101 et écrire son ADR de conclusion.

## Contexte

Le ticket-1140 livre le corpus en `statut: a_relire`, la règle de décision et le rejeu, avec
un juge injecté (`Juge`). Il manque :

- le juge qui sert la copie (démarrage et données inventées de `pipeline.controle_apres_file`,
  port libre, sans `RunLock`) et interroge `ControleurService` avec le modèle du bras ;
- la relecture humaine du corpus : deux défauts Devinoo (e2e cassés, contour de focus) ont une
  preuve « à confirmer », et les autres correspondances défaut → commit sont déduites de
  l'historique par le codeur ;
- au moins six files saines : la spec exige sept jours sans correction après le SHA, soit pas
  avant le 2 janvier 2027 pour les files du 24 au 26 décembre.

## Critères d'acceptation

- [ ] Un juge de `scripts/` sert la copie et appelle le `controleur`, sans écrire `backend/src`, `agents.json` ni `agents/prompts/`.
- [ ] Le corpus porte six files saines au moins, passe `python scripts/banc_controle.py verifier` et est passé en `statut: gele` par un humain avant le premier appel mesuré.
- [ ] L'essai tourne sous le plafond de 60 $ ; `python scripts/banc_controle.py conclure` donne le texte de l'ADR de conclusion, qui laisse `mode: observe` si non concluant.

## Ce que ça ne fait pas

N'adopte rien : adopter un bras ou passer un projet en `bloque` est une autre décision.
