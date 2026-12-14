---
id: ticket-1102
title: "The validator is asked once more when its answer contradicts itself, instead of spending a review round"
type: feat
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-12-14
plan: true
---

# ticket-1102 — Le validateur rejoue une fois quand sa sortie se contredit

## Objectif

Quand la sortie du validateur se contredit, Tessera lui repose la question une
fois avant de conclure, pour qu'un tour de revue ne soit pas brûlé par une
réponse mal remplie.

## Contexte

Le verdict du validateur se recalcule depuis `criteria[].passed`
(`services/verdicts/validator.py`, `_parse_structured`), jamais depuis le texte
(ADR-061). Le 12/12, sur une file Carrière, un critère est revenu
`passed: false` avec une note qui le disait satisfait : le run a compté un
refus, le codeur a repris un travail déjà bon, et le dernier tour y est passé.

Deux formes de contradiction se lisent sans interpréter le fond :

- un critère envoyé qui ne revient pas jugé (`_reconcile_criteria` le marque
  « non jugé par le validateur ») alors que d'autres le sont ;
- un critère `passed: false` dont la note commence par un mot d'accord d'une
  liste fermée (« satisfait », « conforme », « vérifié », « respecté », « ok »).

## Solution proposée

Dans `Validator.validate`, après `_parse_structured` : si le résultat est
`CHANGES_REQUESTED` et porte l'une des deux contradictions, refaire **un**
appel au provider, même message, suivi d'une phrase qui nomme les critères en
cause et demande de les rejuger. La seconde réponse est définitive, lue par le
même chemin : contradictoire à son tour, elle refuse (échec fermé, ADR-039).

La détection vit dans un module à part de `services/verdicts/` (fonction pure
sur la liste de `CriterionResult`), avec sa liste fermée de mots. Le texte ne
donne jamais un verdict : il déclenche seulement une seconde question. Une
ligne du journal du run dit que le validateur a été rejoué et pour quels
critères.

Hors périmètre : le reviewer et l'audit sécurité ; une sortie absente ou hors
schéma (elle refuse déjà, sans rejeu).

## Critères d'acceptation

- [ ] Un test de `backend/tests/test_validator.py` (ou d'un fichier voisin) vérifie, avec un provider double, qu'un critère `passed: false` dont la note commence par « satisfait » provoque un second appel au provider, et que le verdict rendu est celui de la seconde réponse
- [ ] Un test vérifie qu'une seconde réponse elle aussi contradictoire rend `CHANGES_REQUESTED` sans troisième appel
- [ ] Un test vérifie qu'un refus sans contradiction (`passed: false`, note qui décrit un manque) ne provoque aucun second appel
- [ ] Un test vérifie qu'un critère non jugé parmi d'autres jugés provoque le second appel
- [ ] Un test vérifie qu'une sortie sans `criteria` refuse sans second appel
- [ ] La détection est une fonction publique d'un module de `backend/src/tessera/services/verdicts/`, couverte par un test qui lui est propre
- [ ] Une ADR au prochain numéro libre de `projects/ide-core/memory/decisions.md` décrit le rejeu et dit que le texte ne donne jamais un verdict

## Dépendances

Aucune.

## Estimation

Un jour.

## Risques

Un appel de validateur en plus sur les sorties contradictoires seulement : coût
borné à un appel par tour. La liste de mots est fermée exprès ; l'élargir à
une lecture libre de la note reviendrait à lire le verdict dans le texte.
