---
agent: codeur
created: 2026-11-30
depends_on: []
estimated_days: 0.25
id: ticket-1062
priority: low
status: done
title: The radar of week 48 is sorted
type: docs
---

# ticket-1062 — Le radar de la semaine 48 est trié

## Objectif

Passage du rituel `radar-hebdo` sur les exports de la semaine 2026-W48
(écrits le 30/11 à 08:09 UTC, au rattrapage de Vigie après le week-end).

## Ce qui est fait

Fait **à la main** : lecture des exports et des dépôts, une retouche de texte.

| Projet | Candidat | Suite |
|---|---|---|
| devinoo | `@sentry/nextjs` 11.17.0 vers 11.20.0 | ticket devinoo 171 |
| devinoo | décider du sort de `qrcode.react` | écarté : sans release depuis 23 mois, aucune raison de sécurité citée |
| devinoo | isoler `bcryptjs` | écarté : même motif |
| kadoomi | Better Auth 1.7.27 vers 1.7.29 | ticket kadoomi 242 |
| tessera | relire Impeccable depuis `skill-v4.10.0` | fait ici, `docs/inspirations.md` |
| tessera | isoler `keyring` | écarté : sans release depuis 12 mois, aucune raison de sécurité citée |
| tessera | isoler `@monaco-editor/react` | écarté : même motif |
| tessera | vérifier `pytest-xdist` | écarté : même motif |
| tessera | inscrire `caveman` et mesurer ses économies | écarté : le registre ne porte que les outils dont une idée est reprise, et la mesure du codeur hors produit (ADR-095) n'a pas conclu |
| affut | suivre les prix de GTA 6 | écarté : Affût suit les achats que Benjamin déclare, pas les sorties à la mode |
| carriere | noter les outils d'IA par mission | écarté : les missions se lient déjà aux compétences (`backend/app/skills.py`) |
| homelab-monitor | sonde de version OpenSSH | écarté : le homelab n'a encore aucune machine distante à sonder |
| repo-health | afficher les avis de sécurité | écarté : déjà couvert par `backend/osv_client.py` |

- `docs/inspirations.md` : Impeccable relu jusqu'à `skill-v4.12.0`. Les notes
  de `skill-v4.11.0` (24/11), `skill-v4.11.1` (26/11) et `skill-v4.12.0`
  (28/11) portent sur les rapports enregistrés, l'ouverture de `init` et la
  vérification du moteur téléchargé ; seule la 4.11.0 touche la guidance
  (l'agent ne lit que les règles du support qu'il produit : web, diapositives
  ou mouvement), sans nommer de fichier. `design-ui` ne vise que l'interface :
  rien de repris, la version reprise ne change pas.

## Critères d'acceptation

- [x] `test_inspirations.py` passe.

## Ce que ça ne fait pas

- Ne lance aucune file : les sessions des projets décident du moment.
- Les majeures en retard (TypeScript 7, ESLint 10, Vitest 5, mypy 2…) restent
  au récapitulatif : aucune raison de sécurité ni de fin de support citée.
