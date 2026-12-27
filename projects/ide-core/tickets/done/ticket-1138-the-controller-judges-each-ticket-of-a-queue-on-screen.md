---
agent: codeur
depends_on:
- ticket-1137
id: ticket-1138
pr_number: 1411
priority: high
status: done
title: The controller judges each ticket of a queue on screen and writes a report
type: feat
---

# ticket-1138 — Le `controleur` juge chaque ticket à l'écran et écrit son rapport

## Objectif

Ajouter le rôle `controleur` au run `controle` : il relit chaque ticket de la file, le vérifie
sur l'app servie, rend un verdict par schéma, un rapport et des fiches de tickets (ADR-101).

## Contexte

Spec § 4 et 5. Verdict lu dans une sortie validée par schéma, jamais dans le texte (ADR-061) ;
échec fermé (ADR-039) ; même modèle de seconde question que le validateur (ADR-098).
`agents/prompts/controleur.md` s'écrit ici ; le rôle est déclaré dans `agents.json` par un humain.

Premier run du 27/12 bloqué par l'audit sécurité (HIGH) : le `controleur` (Bash + Write) tournait
sans la garde d'empreinte, et le périmètre n'était contrôlé que par `git status`. La branche
`ticket-1138-…` porte ce travail non approuvé : le reste du diff n'était pas en cause.

## Critères d'acceptation

- [ ] `agents/prompts/controleur.md` décrit le protocole : fiche de chaque ticket relue, vérification à l'écran aux largeurs déclarées en clair et en sombre, écrans voisins, défaut reproduit deux fois depuis un état propre, ce qui n'a pas pu être vérifié.
- [ ] Un schéma `VerdictControle` (spec § 4) valide la sortie ; Tessera remplit `suites`, pose seul `NON_JUGE` (sortie absente ou hors schéma, exception, ticket de la file sans entrée) et rétrograde en `majeur` un défaut `bloquant` sans `reproduit` ni preuve.
- [ ] Le budget et la durée déclarés bornent l'appel : ordre de conclure à 80 %, interruption au plafond, run `NON_JUGE` avec ce qui est écrit ; le coût estimé s'affiche pendant le run.
- [ ] Le rapport s'écrit sous `memory/controles/`, une fiche `fix` par défaut sous `tickets/todo/` ; tout diff hors de ces chemins met le run `blocked` (ADR-084).
- [ ] L'appel du `controleur` est gardé par l'empreinte des fichiers protégés d'ADR-084 (`services/pipeline/pipeline_empreinte.py`), comme tout autre appel d'agent outillé : un fichier protégé, un hook ou la config git changé ou ajouté pendant l'appel, fichier ignoré par git compris, met le run `blocked` et rien n'est recopié. Un `git status` seul ne suffit pas : il ne voit ni `.git/`, ni les fichiers ignorés. Des tests le prouvent sur un hook ajouté, sur la config git modifiée et sur un fichier ignoré écrit hors périmètre.
- [ ] L'événement `controle_termine` part sur la WS d'observation et `RunView` affiche la pastille de verdict et le lien du rapport.
- [ ] Des tests couvrent chaque cas de `NON_JUGE`, la rétrogradation d'un défaut sans preuve et la contradiction rejouée une fois.

## Ce que ça ne fait pas

N'arrête aucune file ni release (ticket-1139), ne livre aucun correctif en PR (V2, non tranché),
ne choisit pas le modèle définitif (ticket-1140).