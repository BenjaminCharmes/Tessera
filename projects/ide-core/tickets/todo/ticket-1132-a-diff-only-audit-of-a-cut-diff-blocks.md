---
id: ticket-1132
title: "A security audit redone without tools on a cut diff blocks"
type: fix
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-25
---

# ticket-1132 — Un audit refait sans outils sur un diff coupé bloque

## Objectif

Quand l'audit sécurité a épuisé ses tours et que le second appel, sans
outils, ne voit qu'une partie du diff, le verdict est `BLOCK` : personne n'a
lu les fichiers qui manquent.

## Contexte

Le ticket 1115 borne le diff de l'audit à 120 000 caractères et nomme les
fichiers non montrés (`borner_le_diff` de
`backend/src/tessera/services/verdicts/diff_borne.py`). Un audit outillé
peut aller les lire ; le second appel de `_audit_diff_only`
(`backend/src/tessera/services/verdicts/security_auditor.py`), lui, n'a aucun
outil. Il peut donc rendre `PASS` sur un diff dont il n'a pas vu une partie.
Le 1115 a laissé la décision au propriétaire (« Ce que ça ne fait pas »).

Décision prise le 25/12 : bloquer, mais seulement dans ce cas précis. Un
diff long audité par l'appel outillé n'est pas touché, et un second appel sur
un diff entier non plus. Le cas est rare : douze bascules sur le second appel
entre fin octobre et le 24/12, toutes projets confondus. C'est le même
principe que l'échec fermé de l'ADR-039 : un audit qui n'a pas eu lieu n'a
rien approuvé.

## Solution proposée

1. `diff_borne.py` expose une fonction publique qui rend la liste des noms de
   fichiers que `borner_le_diff` ne montrerait pas pour un budget donné
   (liste vide quand le diff tient, ou quand il n'a aucune section
   `diff --git`).
2. `_audit_diff_only` reçoit cette liste (ou le diff brut, au choix du
   codeur). Si elle n'est pas vide, le résultat passe à `BLOCK`, quel que
   soit le verdict du modèle. Son `reason` dit que l'audit a été refait sans
   outils sur un diff tronqué, et combien de fichiers n'ont pas été lus.
   Les `issues` du modèle sont gardées. `fallback_reason` reste rempli comme
   aujourd'hui.
3. Une ADR courte, au prochain numéro libre de
   `projects/ide-core/memory/decisions.md`, consigne la décision.

`security_auditor.py` compte 256 lignes, sous le plafond de 300 de
`test_longueur_des_fichiers.py`.

## Critères d'acceptation

- [ ] `diff_borne.py` définit une fonction publique qui rend la liste des fichiers non montrés, et un test la vérifie sur un diff qui tient (liste vide) et sur un diff qui dépasse (noms des fichiers coupés)
- [ ] Un test vérifie, avec des doubles, qu'un audit dont le premier appel lève la limite de tours et dont le second rend `PASS` sur un diff qui dépasse le budget rend `BLOCK`, avec un `reason` qui contient le nombre de fichiers non lus
- [ ] Un test vérifie, avec des doubles, que le même enchaînement sur un diff qui tient dans le budget rend toujours `PASS`
- [ ] Un test vérifie, avec des doubles, qu'un premier appel outillé qui rend `PASS` sur un diff qui dépasse le budget rend toujours `PASS`
- [ ] Une ADR au prochain numéro libre de `projects/ide-core/memory/decisions.md` décrit la règle et cite le ticket 1115

## Ce que ça ne fait pas

- Il ne relève pas le plafond de 120 000 caractères.
- Il ne change rien au validateur ni au reviewer.
- Il ne retente pas l'audit outillé avec plus de tours.

## Dépendances

Aucune.

## Estimation

Une journée.

## Risques

Un ticket au diff très long dont l'audit outillé épuise ses tours se
bloquera désormais. C'est voulu : il se relit et se livre à la main, comme
les autres blocages de l'audit.
