---
agent: codeur
depends_on: []
id: ticket-1136
pr_number: 1405
preuve_reelle: true
priority: high
status: done
title: A browser driven by Playwright launches under the agent account
type: chore
---

# ticket-1136 — Un navigateur piloté se lance sous le compte agent

## Objectif

Savoir, avant de câbler le contrôle après file (ADR-101), si Playwright pilote Edge
sous `AGENT_USER`, sur la window station dédiée (ADR-089) : le ticket-1023 ne l'a pas
essayé et le compte n'a pas de navigateur.

## Contexte

Spec : `docs/superpowers/specs/2026-12-26-controle-apres-file-design.md`, § 2. Outils
du compte : `C:\ProgramData\Tessera\toolchain\` seulement (ADR-086). Aucun repli sur
`WinSta0\Default`.

## Critères d'acceptation

- [ ] `agent doctor` gagne une vérification « navigateur » qui lance, sous le compte, Playwright (depuis la toolchain) sur Edge en `headless`, ouvre une page servie sur `127.0.0.1` et en écrit une capture hors du dépôt.
- [ ] Si Edge refuse, la vérification essaie un Chromium de Playwright posé dans la toolchain par `agent setup` (écriture à l'utilisateur, lecture-exécution au compte) et nomme celui qui a tenu.
- [ ] Un échec rend un code d'erreur lisible et jamais un repli sur la session de l'utilisateur.
- [ ] Un test unitaire couvre la construction de la commande et l'échec fermé, sans lancer de navigateur.
- [ ] Le port de la page de test est libre, lié à `127.0.0.1`, et aucun processus n'est tué.

## Preuve réelle

À lancer sur la machine, sous le compte agent : `agent doctor`, puis constater que la ligne
« navigateur » est verte, qu'une capture non vide existe dans le scratch du run, et que
`agent doctor` ne laisse ni processus du compte, ni tâche planifiée, ni fichier hors de
son profil jetable (ADR-087, ADR-091). Si aucune des deux voies ne tient, le constater
et écrire le résultat dans le ticket : le contrôle ne tournera pas (spec § 2).

## Résultat de la preuve réelle (27/12)

Premier essai : les deux navigateurs refusés (`NAVIGATEUR_COMPTE_REFUSE`), la ligne de commande `node -e <script>` faisait 1101 caractères et un lancement sous le compte en refuse plus de 1024. Le script est désormais écrit dans la chaîne d'outils (`playwright/tessera-capture.js`) et lancé par `node <fichier>`. Second essai : `navigateur : ok (chromium de Playwright ; msedge NAVIGATEUR_LANCEMENT_REFUSE)`, capture de 6 075 octets montrant la page de test, aucun processus du compte restant. Edge ne se lance pas sous le compte : le contrôle passera par le Chromium.

## Ce que ça ne fait pas

Ne lance aucun contrôle, ne déclare rien dans `agents.json`, ne ferme pas le réseau du compte.