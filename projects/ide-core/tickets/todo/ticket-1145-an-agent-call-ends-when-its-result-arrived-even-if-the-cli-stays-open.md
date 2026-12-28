---
id: ticket-1145
title: "An agent call ends when its result arrived, even if the CLI does not close its stream"
type: fix
status: todo
pr_number: null
priority: high
agent: codeur
depends_on: []
estimated_days: 0.5
created: 2026-12-28
---

# ticket-1145 — Un appel d'agent se termine quand son résultat est arrivé, même si le CLI ne ferme pas son flux

## Objectif
Qu'un agent qui a rendu sa réponse ne retienne plus son run pendant vingt
minutes parce que le CLI n'a pas fermé son flux.

## Contexte
Le 28/12, sur un projet privé, le codeur d'un ticket a écrit son rapport
final (message `end_turn`) à 12:23:51 UTC. À 12:38, le run attendait
toujours : le processus du CLI était vivant, avec pour seul enfant un shell
`bash` ouvert à 12:15 par un appel `Bash` dont le résultat était revenu
depuis longtemps. Le CLI a été tué à la main ; le run s'est clos en `blocked`
(`ProcessError`), travail commité, et sa relance a abouti.

Dans `backend/src/tessera/services/providers/agent_sdk.py`, `_executer` lit
le flux jusqu'à `StopAsyncIteration`. Un `ResultMessage` reçu est gardé dans
`result`, mais la boucle continue d'attendre la fermeture du flux, sous la
garde de silence de `SuiviAppelsBash`. Aucun appel `Bash` n'étant ouvert,
c'est la borne générale qui s'applique : `agent_silence_max_s`, 1200 s
(`backend/src/tessera/config.py`). Passé ce délai, l'appel lève
`ProviderIndisponible` : une réponse complète est jetée et le run se bloque.

Le journal de la session ne permet pas de prouver que le `ResultMessage`
avait été émis ce jour-là : seul le message `end_turn` y figure. Ce ticket
traite le cas où il l'a été ; l'autre cas reste couvert par la borne de
1200 s.

## Solution proposée
- Nouveau réglage `cloture_cli_max_s` dans
  `backend/src/tessera/config.py` (30 s par défaut, 0 désactive), commenté
  comme ses voisins.
- Dans `_executer` : une fois `result` reçu, l'attente du message suivant
  est bornée par `cloture_cli_max_s` au lieu de la garde de silence. À
  l'expiration, la boucle s'arrête **sans lever** : l'appel rend le
  `ProviderResult` construit depuis `result`, comme si le flux s'était
  fermé. Un avertissement `cli_sans_cloture` est journalisé (modèle et
  délai, jamais le contenu).
- Le `finally` existant (`fermer_le_groupe`) reste le seul endroit qui
  arrête le CLI et ses enfants : ne pas ajouter d'autre arrêt de processus.
- Avant `result`, rien ne change : mêmes bornes, mêmes messages d'arrêt.

## Critères d'acceptation
- [ ] `backend/src/tessera/config.py` porte `cloture_cli_max_s`, à 30 par
      défaut.
- [ ] Nouveau test dans `backend/tests/test_agent_sdk_silence_bash.py` (ou
      un fichier voisin) : un flux qui émet un `ResultMessage` puis ne se
      ferme jamais rend le `ProviderResult` de ce message une fois
      `cloture_cli_max_s` écoulé, sans lever `ProviderIndisponible`.
- [ ] Test : un flux qui se ferme juste après son `ResultMessage` rend le
      même résultat sans attendre `cloture_cli_max_s`.
- [ ] Test : un flux muet **avant** tout `ResultMessage` lève toujours
      `ProviderIndisponible` avec le message de `SuiviAppelsBash`.
- [ ] Test : avec `cloture_cli_max_s` à 0, l'attente après le
      `ResultMessage` reste celle de la garde de silence.
- [ ] Les tests existants de
      `backend/tests/test_agent_sdk_silence_bash.py` ne sont pas modifiés
      dans leurs assertions.

## Vérification après la file
À faire par la session, pas par le pipeline : après redémarrage du backend,
suivre un run réel et constater dans le journal du backend qu'aucun
`cli_sans_cloture` n'apparaît sur un appel ordinaire ; s'il apparaît,
relever quel processus enfant tenait le CLI.

## Dépendances
Aucune.

## Estimation
Une demi-journée.

## Risques
- Si le CLI émet encore un message utile après le `ResultMessage`, il est
  perdu passé le délai. Aucun n'est connu aujourd'hui.
- Si le 28/12 le `ResultMessage` n'avait pas été émis, ce correctif ne
  change rien à ce cas-là, qui garde la borne de 1200 s.

## Ce que ça ne fait pas
Ne cherche pas pourquoi un shell reste ouvert après le retour de sa
commande, et ne réduit pas `agent_silence_max_s`.
