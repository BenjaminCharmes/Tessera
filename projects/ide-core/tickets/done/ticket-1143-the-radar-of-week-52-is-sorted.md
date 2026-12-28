---
id: ticket-1143
title: "The radar of week 52 is sorted"
type: docs
status: done
pr_number: null
priority: low
agent: codeur
depends_on: []
estimated_days: 0.25
created: 2026-12-28
---

# ticket-1143 — Le radar de la semaine 52 est trié

## Objectif

Passage du rituel `radar-hebdo` sur les exports de la semaine 2026-W52
(écrits le 28/12 à 09:01 UTC : Vigie était arrêtée dimanche soir, le tour a
été rattrapé lundi matin, puis Vigie arrêtée de nouveau).

## Ce qui est fait

Fait **à la main** : lecture des exports, des dépôts et des notes de version,
une mise à jour de `docs/inspirations.md`.

| Projet | Candidat | Suite |
|---|---|---|
| kadoomi | Better Auth 1.7.29 vers 1.7.32 | écarté : aucun correctif de sécurité ; la 1.7.32 corrige surtout l'OTP par e-mail, les clés d'API, l'anonyme et le second facteur, que Kadoomi n'utilise pas. À regrouper avec la prochaine version qui touche Google, le lien magique ou le mot de passe |
| kadoomi | évaluer Prisma 7 vers 8 | pas de ticket : changement de version majeure, sorti le 22/12 (8.0.1). Décision portée sur la page « À toi de jouer », recommandation : attendre une 8.1 |
| tessera | relire Impeccable depuis `skill-v4.13.16` | fait ici, jusqu'à `skill-v4.13.21` : rien à reprendre (connexion et parcours de l'outil, empreinte du fichier de design, casse turque) |
| tessera | évaluer SkillSpector | retenu : ticket-1144 |
| tessera | `@monaco-editor/react` | écarté comme en semaine 51 : sans release depuis 22 mois, aucune raison de sécurité citée ; Monaco déjà local |
| tessera | `keyring` | écarté comme en semaine 51 : isolé derrière un seul module (ticket-794), aucune raison de sécurité citée |
| tessera | `aiosqlite` | écarté : sans release depuis 12 mois, aucune raison de sécurité citée |
| devinoo | Stripe 22 vers 23 (retard d'une version majeure) | écarté : décision du 16/12, rester en 22 jusqu'aux premières ventes |

Aucun candidat ni avis de sécurité pour Affût, Carrière, Curio, Freelance,
Habit Tracker, Homelab Monitor, Portfolio, Repo Health et Vigie. Finances :
onglets Marchés et Crypto écrits, sans ticket à en tirer.

## Ce que ça ne fait pas

Ne monte aucune dépendance et ne lance aucune file.
