---
agent: codeur
depends_on:
- ticket-1138
id: ticket-1139
pr_number: 1413
priority: medium
status: done
title: A blocking check stops the next queue and the release until a human lifts it
type: feat
---

# ticket-1139 — Un contrôle bloquant arrête la file suivante et la release

## Objectif

Rendre `mode: bloque` utilisable : les portes qui lisent le dernier verdict, et la levée
humaine, pour qu'un faux positif ne retienne pas une release sans issue (ADR-101).

## Contexte

Spec § 4 : tableau « ce qui arrête quoi », levée par `POST /api/v1/controles/{id}/lever`.
Écriture exigeant un `Origin` déclaré (ADR-075) ; aucun agent n'appelle cette route (ADR-031).

## Critères d'acceptation

- [ ] `controle_apres_file.py` accepte `mode: bloque` ; `porte_de_la_file` et `porte_de_la_release` suivent le tableau de la spec (`BLOQUANT` : file et release ; `NON_JUGE` : release seule ; `OK` et `A_RELIRE` : libres).
- [ ] Le démarrage d'une file refuse (409, motif et rapport nommés) quand la porte est fermée, et le skill `ship` ainsi que la CI de la PR `develop` → `main` lisent la porte de la release.
- [ ] Le verdict ne vaut que pour son SHA : seuls des commits de rangement peuvent le suivre (ADR-039), sinon le dernier rapport est jugé périmé et la release est refusée.
- [ ] La levée exige un motif d'au moins vingt caractères, vaut pour un SHA, s'écrit dans le rapport et `memory/pipeline-log.md` ; un contrôle ultérieur la remplace.
- [ ] Un défaut marqué `faux_positif` à la levée est journalisé pour la mesure du ticket-1140.
- [ ] Des tests couvrent chaque case du tableau, la levée refusée sans `Origin` ou sans motif, et le rapport périmé.

## Ce que ça ne fait pas

Ne passe aucun projet en `bloque` : c'est une décision humaine, après la mesure du ticket-1140.