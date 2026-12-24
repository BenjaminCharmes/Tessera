---
agent: codeur
created: 2026-12-24
depends_on: []
estimated_days: 1
id: ticket-1115
pr_number: null
priority: high
status: todo
title: The security audit and the validator name the files a long diff leaves out
type: fix
---

# ticket-1115 — The security audit and the validator name the files a long diff leaves out

## Objectif

Au-delà de 120 000 caractères, l'audit sécurité et le validateur reçoivent des
fichiers entiers et la liste nommée de ceux qui manquent, au lieu d'un diff
coupé en silence.

## Contexte

`security_auditor.py` (ligne 100) et `validator.py` (ligne 189) envoient
`diff[:_CODE_MAX_CHARS]`, soit 120 000 caractères, sans aucun marqueur.
Le ticket-221 assume la coupe (« un ticket de cette taille se découpe »), mais
rien ne découpe : sur les 400 derniers commits de `develop`, cinq diffs
dépassent 120 000 caractères hors verrous, dont le ticket-1071 (124 150) et le
ticket-1064 (161 538).

Rejoué le 24/12 avec un provider factice : un diff de 130 076 caractères dont
le dernier fichier est `fin.py` (`+os.system(input())`) part à l'auditeur
coupé à 120 018 caractères, `fin.py` n'y figure pas, aucun mot ne dit la
coupe, et le verdict `PASS` est rendu. `agents/prompts/securite.md` demande à
l'auditeur de dire « si la coupure tombe au milieu d'un fichier sensible » :
il ne peut pas, il ne sait ni qu'il y a coupe ni ce qui manque. Le reviewer,
lui, reçoit le diff entier.

`backend/src/tessera/services/git_workspace/diff_sections.py` sait déjà
découper un diff par fichier (`decouper`), garder des sections entières dans
un budget (`borner`) et nommer le reste (`marqueur`) pour la documentation
(ticket-540).

## Solution proposée

Un module `backend/src/tessera/services/verdicts/diff_borne.py` expose
`borner_le_diff(diff: str, budget: int) -> str` :

- diff dans le budget : rendu tel quel ;
- au-delà : les sections entières que `borner` garde, suivies de la ligne de
  `marqueur` qui nomme les fichiers non montrés ;
- texte sans en-tête `diff --git` (la prose du codeur quand le diff est vide) :
  coupé au budget, suivi d'une ligne qui dit qu'il est coupé.

L'auditeur et le validateur l'appellent à la place de la coupe brute.
L'auditeur dispose de `Read`, `Glob` et `Grep` : son prompt lui dit de lire
les fichiers nommés par la ligne `[diff tronqué : …]` avant un `PASS`.

## Critères d'acceptation

- [ ] `backend/src/tessera/services/verdicts/diff_borne.py` expose `borner_le_diff(diff, budget)`, qui rend le diff inchangé quand `len(diff) <= budget`
- [ ] Au-delà du budget, `borner_le_diff` ne rend que des sections `diff --git` entières, obtenues par `decouper` et `borner` de `diff_sections.py`, suivies de la ligne de `marqueur` qui nomme chaque fichier non montré
- [ ] Un texte sans en-tête `diff --git` plus long que le budget est coupé au budget et suivi d'une ligne qui contient le mot `tronqué`
- [ ] `backend/src/tessera/services/verdicts/security_auditor.py` et `backend/src/tessera/services/verdicts/validator.py` appellent `borner_le_diff` à la place de `[:_CODE_MAX_CHARS]`
- [ ] Un test nouveau de `backend/tests/test_security_auditor.py` audite un diff de plus de 120 000 caractères dont le dernier fichier est `fin.py`, et vérifie que le message reçu par le provider contient une ligne `[diff tronqué` qui nomme `fin.py`
- [ ] `agents/prompts/securite.md` dit que les fichiers non montrés sont nommés dans la ligne `[diff tronqué : …]` et demande de les lire avec ses outils avant un `PASS`, et garde la mention `120 000`

## Ce que ça ne fait pas

- Il ne relève pas le plafond de 120 000 caractères.
- Il ne bloque pas un diff long : bloquer, ou bloquer seulement quand le
  verdict vient du second appel sans outils, est une décision laissée au
  propriétaire.
- Il ne change pas ce que reçoit le reviewer.

## Dépendances

Aucune.

## Estimation

Une journée.

## Risques

- `validator.py` compte 298 lignes pour un plafond de 300
  (`test_longueur_des_fichiers.py`) : l'appel doit remplacer la coupe sans
  allonger le fichier, la logique vit dans `diff_borne.py`.
- La ligne de `marqueur` s'ajoute après le budget : le message dépasse le
  budget de sa longueur, ce qui est voulu.
