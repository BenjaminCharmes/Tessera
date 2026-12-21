---
id: ticket-1108
title: "The radar of week 51 is sorted"
type: docs
status: done
pr_number: null
priority: low
agent: codeur
depends_on: []
estimated_days: 0.25
created: 2026-12-21
---

# ticket-1108 — Le radar de la semaine 51 est trié

## Objectif

Passage du rituel `radar-hebdo` sur les exports de la semaine 2026-W51
(écrits le 21/12 à 08:54 UTC, au rattrapage du tour de dimanche).

## Ce qui est fait

Fait **à la main** : lecture des exports, des dépôts et des notes de version,
une mise à jour de `docs/inspirations.md` et une phrase dans le skill
`design-ui`.

| Projet | Candidat | Suite |
|---|---|---|
| devinoo | Next.js 16.5.2 vers 16.5.3 | écarté : la 16.5.3 ne porte aucun correctif de sécurité (paquet `@next/mcp` republié, guide de migration, tests) ; la release de sécurité de décembre est faite (ticket devinoo 203) |
| devinoo | Stripe 22 vers 23 | écarté : décision prise le 16/12, rester en 22 jusqu'aux premières ventes |
| devinoo | isoler `bcryptjs` | écarté : sans release depuis 13 mois, aucune raison de sécurité citée |
| devinoo | isoler `qrcode.react` | écarté : même motif ; deux composants seulement l'importent |
| devinoo | usages de webpack | relevé fait : ni option `webpack` dans la configuration Next, ni drapeau dans `package.json` |
| kadoomi | release de sécurité Next.js de décembre | écarté : déjà faite (ticket kadoomi 298) |
| kadoomi | Better Auth 1.7.29 vers 1.7.31 | écarté : les correctifs touchent le captcha, le cache de cookie compact, les clés d'API, le JWT et les migrations, que Kadoomi n'utilise pas ; à regrouper avec la prochaine version qui touche Google, le lien magique ou le mot de passe |
| kadoomi | usages de webpack | relevé fait : aucun, même constat que pour Devinoo |
| tessera | relire Humanizer depuis `v5.0.0` | fait ici, `docs/inspirations.md`, jusqu'à `v5.0.2` : rien à reprendre |
| tessera | relire Impeccable depuis `skill-v4.13.14` | fait ici, jusqu'à `skill-v4.13.16` : une idée reprise dans le §8 de `design-ui` |
| tessera | `@monaco-editor/react` | écarté : sans release depuis 22 mois, aucune raison de sécurité citée ; Monaco déjà local |
| tessera | `keyring` | écarté : déjà isolé derrière un seul module (ticket-794), aucune raison de sécurité citée |
| tessera | critère de maintenabilité dans la mesure du codeur (GoodCodeBench) | écarté : l'essai du codeur est conclu (ticket-1106), aucun banc n'est en cours auquel l'ajouter |
| affut | suivre le prix de précommande d'un jeu daté | écarté : Affût suit des articles que Benjamin a choisis, pas un catalogue de sorties |
| carriere | noter une annonce collée, CV adapté par annonce | non retenu : idée de fonctionnalité que personne n'a demandée, laissée au récapitulatif pour Benjamin |
| homelab-monitor | tuile Trivy, version du noyau | non retenu : même motif |
| repo-health | résumé Trivy, avis de sécurité GitHub par dépôt | non retenu : même motif |
| curio, portfolio | aucune idée | rien à trier |

## Critères d'acceptation

- [x] `docs/inspirations.md` porte `v5.0.2` et `skill-v4.13.16` en
      `Version relue`, avec la date de relecture et ce numéro de ticket
- [x] `backend/tests/test_inspirations.py` passe

## Ce que ça ne fait pas

- Ne lance aucune file.
- Les majeures en retard (TypeScript 7, ESLint 10, Vitest 5, jsdom 31,
  `@vercel/blob` 3, mypy 2, Stripe 23) restent au récapitulatif : aucune raison
  de sécurité ni de fin de support citée.
- Le SDK d'agent (0.2.180 installé, 0.2.200 publié) n'est pas monté ici : la
  version se choisit avec celle du CLI embarqué, dans un ticket à part.
