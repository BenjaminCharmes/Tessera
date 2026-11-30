---
id: ticket-1063
title: "The coder bench keeps what each round said, and survives a silent reviewer"
type: chore
status: todo
pr_number: null
priority: medium
agent: codeur
depends_on: []
estimated_days: 1
created: 2026-11-30
---

# ticket-1063 — Le banc du codeur garde ce que chaque tour a dit, et survit à un reviewer silencieux

## Objectif

Qu'un essai du banc se lise : pour chaque cellule refusée, la remarque des contrôles et la fin de la sortie des
tests de chaque tour, et qu'un provider muet consigne la cellule `indisponible` au lieu d'arrêter l'essai.

## Contexte

L'essai du ticket-1058 (30/11, PR #1288) n'est pas concluant : le bras A n'aboutit qu'à 1 entrée sur 9. Le
ticket demande qu'un humain lise les refus du premier tour de A, mais `Resultat`
(`scripts/banc_codeur_cellule.py`) ne garde que des booléens : `controler` construit un `retour` qui n'est
transmis qu'au tour suivant, et `_lancer` (`scripts/banc_codeur_roles.py`) jette la sortie des tests
(`capture_output=True`, seul `returncode` compte).

Le 30/11, l'essai s'est aussi arrêté net : `ProviderIndisponible: agent silencieux depuis 1200 s` est levée par
l'appel au reviewer dans `controler` (`scripts/banc_codeur_roles.py`), que rien n'attrape. Seul l'appel au
codeur convertit `ProviderIndisponible` en `IndisponibleErreur`.

## Solution proposée

- `Resultat` gagne un champ `traces` : une liste, un élément par tour joué, avec `tour`, `retour` (le texte de
  `Controle.retour`) et `sortie_tests` (la fin de la sortie standard et d'erreur de la commande de tests).
  Chaque texte est tronqué à 4 000 caractères, en gardant la fin. Valeur par défaut : liste vide, pour que les
  lignes déjà consignées sans ce champ se relisent.
- Le rôle `tester` rend, en plus du verdict, la sortie de la commande ; `_lancer` ne la jette plus.
- Dans `controler`, `ProviderIndisponible` levée par le reviewer ou par le validateur devient
  `IndisponibleErreur`, comme pour le codeur.
- `banc_codeur_decision.py` ne change pas : les traces se lisent, elles n'entrent dans aucune décision.

## Critères d'acceptation

- [ ] `Resultat` dans `scripts/banc_codeur_cellule.py` porte un champ `traces` dont la valeur par défaut est une
      liste vide, et `lire_resultats` relit une ligne qui n'a pas ce champ.
- [ ] Après une cellule de trois tours refusés, `traces` a trois éléments, chacun avec `tour`, `retour` et
      `sortie_tests` ; un test de `backend/tests/test_banc_codeur_cellule.py` le vérifie avec des rôles doubles.
- [ ] Un texte de plus de 4 000 caractères est tronqué à 4 000 en gardant sa fin ; un test le vérifie.
- [ ] Un reviewer qui lève `ProviderIndisponible` dans `controler` consigne la cellule `indisponible` ; un test le
      vérifie.
- [ ] `_lancer` dans `scripts/banc_codeur_roles.py` ne se contente plus du `returncode` : il rend aussi la sortie
      de la commande.
- [ ] `scripts/banc_codeur_decision.py` n'est pas modifié.
- [ ] Ni `backend/src/`, ni `agents.json`, ni `agents/prompts/` ne sont modifiés.

## Ce que ça ne fait pas

- Ne relance aucun essai et n'explique pas pourquoi Sonnet échoue dans le banc : ces traces servent à le
  comprendre ensuite.
- Ne réécrit pas `docs/essais/banc-codeur/resultats.jsonl`.

## Dépendances

Aucune. Le ticket-1058 reste ouvert en parallèle.

## Estimation

Une demi-journée.

## Risques

Un `resultats.jsonl` plus lourd : trois tours de 8 000 caractères au plus par cellule, soit 27 cellules sous
700 ko.
