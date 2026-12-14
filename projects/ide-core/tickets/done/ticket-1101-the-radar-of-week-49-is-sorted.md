---
agent: codeur
created: 2026-12-14
depends_on: []
estimated_days: 0.25
id: ticket-1101
priority: low
status: done
title: The radar of week 49 is sorted
type: docs
---

# ticket-1101 : Le radar de la semaine 49 est trié

## Objectif

Passage du rituel `radar-hebdo` sur les exports de la semaine 2026-W49
(écrits le 12/12 à 13:22 UTC).

## Ce qui est fait

Fait **à la main** : lecture des exports et des dépôts, une retouche de texte.

| Projet | Candidat | Suite |
|---|---|---|
| devinoo | Next.js 16.5 et release de sécurité du 15/12 | ticket devinoo 203 |
| devinoo | 2FA sur Vercel et Resend | écarté du backlog : réglage de compte, à faire par Benjamin avant le 20/01/2027 |
| devinoo | isoler `bcryptjs` | écarté : sans release depuis 13 mois, aucune raison de sécurité citée |
| devinoo | isoler `qrcode.react` | écarté : même motif |
| kadoomi | release de sécurité Next.js du 15/12 | ticket kadoomi 298 |
| kadoomi | réservation atomique contre les accès concurrents | écarté : déjà fait, `@unique` sur `itemId` et `P2002` traduit en `taken` dans `src/lib/data/reservations.ts` |
| kadoomi | Better Auth 1.7.29 vers 1.7.30 | écarté : correctifs du stockage secondaire, du JWT et d'OAuth, que Kadoomi n'utilise pas (lien magique seul) |
| tessera | relire Impeccable depuis `skill-v4.12.0` | fait ici, `docs/inspirations.md`, jusqu'à `skill-v4.13.14` |
| tessera | isoler `keyring` | écarté : déjà isolé dans `backend/src/tessera/coffre.py` (ticket-794) |
| tessera | `@monaco-editor/react` | écarté : sans release depuis 22 mois, aucune raison de sécurité citée ; Monaco déjà local (`frontend/src/lib/monaco.ts`) |
| tessera | mesurer le reviewer sur GoodCodeBench | écarté : le banc mesure des agents qui écrivent un correctif, pas une revue ; aucun jeu de données publié ; la mesure du codeur hors produit (ADR-095) n'a pas conclu |
| affut, carriere, curio, homelab-monitor, portfolio, repo-health | aucune idée | rien à trier |

Les failles de la semaine qui touchent Python (LiteLLM CVE-2026-40217,
`orjson` sans correctif) ne concernent aucun projet : ni `litellm` ni `orjson`
dans les `uv.lock`.

## Critères d'acceptation

- [x] `test_inspirations.py` passe.

## Ce que ça ne fait pas

- Ne lance aucune file : les sessions des projets décident du moment.
- Les majeures en retard (TypeScript 7, ESLint 10, Vitest 5, jsdom 31, mypy 2,
  Stripe 23) restent au récapitulatif : aucune raison de sécurité ni de fin de
  support citée.
