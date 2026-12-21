---
agent: codeur
created: 2026-12-21
depends_on: []
estimated_days: 0.5
id: ticket-1109
pr_number: 1366
preuve_reelle: true
priority: medium
status: done
title: The Agent SDK moves to 0.2.200 and its current bundled CLI
type: chore
---

# ticket-1109 — Le SDK Agent passe en 0.2.200, avec son CLI embarqué courant

## Objectif

Sortir Tessera du SDK `claude-agent-sdk` 0.2.180, figé depuis le 09/11, pour
que les agents tournent sur le CLI embarqué courant.

## Contexte

Le ticket-893 a monté le SDK en 0.2.179 ; `backend/uv.lock` porte 0.2.180
(CLI embarqué 2.1.321). Vingt versions sont sorties depuis. Vérifié sur PyPI
le 21/12 : 0.2.200 (18/12) publie un wheel `win_amd64`, avec macOS et Linux,
et garde les mêmes dépendances (`anyio`, `jsonschema`, `mcp<3.0.0,>=1.23.0`,
`sniffio`). `backend/tests/test_agent_sdk_windows_wheel.py` verrouille la
présence du wheel Windows sur `backend/uv.lock`.

Le `CHANGELOG.md` du dépôt du SDK ne décrit, après 0.2.178, que la 0.2.194 :
deux options nouvelles et désactivées par défaut (`wait_for_background_agents`,
`ask_when_auto_mode_cannot_check`), et un correctif de `ClosedResourceError`
quand `disconnect()` arrive pendant la boucle de lecture.

## Solution proposée

- `backend/pyproject.toml` : `claude-agent-sdk>=0.2.200`.
- `uv lock --upgrade-package claude-agent-sdk` depuis `backend/`, pour que
  `uv.lock` porte 0.2.200 et son wheel `win_amd64`, sans monter d'autre paquet.
- Lire les notes de version entre 0.2.180 et 0.2.200 (`CHANGELOG.md` du dépôt
  du SDK et pages de release) sur ce que Tessera appelle (`ClaudeAgentOptions`,
  hooks `PreToolUse`, `resume`, serveurs MCP en processus, sortie structurée)
  et adapter le code seulement si une signature a changé.
- Ne pas activer les deux options nouvelles : un ticket à part si l'une sert.

## Critères d'acceptation

- [ ] `backend/pyproject.toml` exige `claude-agent-sdk>=0.2.200`.
- [ ] Le diff de `backend/uv.lock` porte `claude-agent-sdk` en version 0.2.200
      avec un fichier `win_amd64`.
- [ ] Le diff de `backend/uv.lock` ne change la version d'aucun autre paquet
      que `claude-agent-sdk` et ses dépendances directes nouvelles ou montées.
- [ ] Une section « Rapport du codeur » ajoutée à cette fiche liste les
      changements de l'API du SDK entre 0.2.180 et 0.2.200 qui touchent un
      appel de Tessera, ou dit qu'il n'y en a aucun, en citant sa source.

## Preuve réelle

Faite par la session ide-core, le run s'arrête à sa PR.

Avant le merge, dans un environnement jetable hors du dépôt, avec le SDK
0.2.200 :
- le `claude.exe` embarqué se lance (`--version`) sans refus du contrôle
  d'applications de Windows ;
- un appel `query()` sans outil rend une réponse et un `ResultMessage` ;
- un appel avec un hook `PreToolUse` voit ce hook appelé et son refus respecté.

Après le merge, hors de toute file : `uv sync --extra dev` backend arrêté,
recopie du `claude.exe` embarqué vers `C:\ProgramData\Tessera\bin`,
`.\scripts\tessera.ps1 agent doctor` vert, backend relancé, puis le premier
run suivant observé jusqu'à son verdict.

## Dépendances

Aucune.

## Estimation

Une demi-journée.

## Risques

Un CLI plus récent peut changer un comportement que le changelog du SDK ne
décrit pas (format d'un message, hooks, sortie structurée) : c'est ce que la
preuve réelle cherche. Le retour arrière est un revert du lock.

## Ce que ça ne fait pas

- Ne monte le SDK d'aucun autre projet.
- Ne change aucun modèle d'`agents.json`.
- N'active aucune option nouvelle du SDK.

## Rapport du codeur

**Un changement touche Tessera : la forme de la ligne de commande du CLI.**
L'API publique ne bouge pas pour ce que Tessera appelle. Le CLI embarqué passe
de 2.1.321 à 2.1.353 (`_cli_version.py`).

`SubprocessCLITransport._build_command()` écrit désormais une option et sa
valeur en un seul argument, `--option=valeur` (`_flag_with_value`), et non plus
en deux. `--mcp-config` et les `extra_args` gardent les deux arguments sauf
pour une valeur qui commence par `-` (`_flag_and_value`). Or
`fichiers_appel.deporter_les_valeurs` ne reconnaissait que la forme en deux
arguments : sous le compte agent, le prompt système restait sur la ligne, qui
dépassait les 1 024 caractères et partait par le relais node au lieu de
`--system-prompt-file` (`test_realistic_coder_command_fits_the_limit` rouge).
Corrigé : `deporter_les_valeurs` lit les deux formes. Un test qui cherchait
`--model` comme argument isolé lit maintenant le nom de l'option avant le `=`.

Source : faute d'accès web dans le run, comparaison fichier par fichier des
deux paquets publiés sur PyPI — 0.2.180 tel qu'installé dans `backend/.venv`,
0.2.200 installé à part par `uv run --no-project --with claude-agent-sdk==0.2.200`.
Le `CHANGELOG.md` du dépôt du SDK n'est pas dans le wheel ; la description
qu'en donne la fiche (0.2.194) est cohérente avec ce que montre le code.

Ce que Tessera appelle, et ce qu'on y trouve :

- **`query()`** : signature identique.
- **`ClaudeAgentOptions`** : aucun champ retiré ni renommé ; trois ajouts,
  désactivés par défaut — `wait_for_background_agents`,
  `ask_when_auto_mode_cannot_check`, `client_app` (`None`). Aucun n'est activé.
- **Hooks `PreToolUse`** (`HookMatcher`, `HookContext`, `HookInput`,
  `PreToolUseHookInput`, `SyncHookJSONOutput`, `PreToolUseHookSpecificOutput`) :
  champs identiques.
- **Messages** (`ResultMessage`, `AssistantMessage`, `UserMessage`, blocs) :
  seuls ajouts, `user_message_uuid` et `user_message_uuids`, optionnels avec
  défaut `None`.
- **Serveurs MCP en processus** (`tool`, `create_sdk_mcp_server`) : seule la
  conversion d'un `TypedDict` en schéma JSON change (marqueurs
  `Required`/`NotRequired`). `ask_user` et `signaler` passent un `dict`, donc
  rien ne change pour eux.
- **`SystemPromptFile`, `SdkPluginConfig`** : identiques.
- **Imports privés** : `_internal.transport.Transport` et
  `_internal._task_compat.spawn_detached` sont identiques octet pour octet ;
  `_version.__version__` existe toujours. Hormis la forme des arguments de
  `_build_command()` (ci-dessus), `SubprocessCLITransport` garde les
  attributs que lisent `TransportSuivi` et `TransportCompteAgent` (`_process`,
  `_cli_path`, `_cwd`, `_options`, `_stdout_stream`, `_stdin_stream`,
  `_stderr_stream`, `_stderr_task`, `_ready`, `_handle_stderr`, `_build_command`),
  et `close()` reste publique (elle délègue désormais à `_close()`).

Un écart de comportement, sans effet sur la signature : en 0.2.200,
`SubprocessCLITransport.connect()` pose `CLAUDE_CODE_SDK_READS_SESSION_STATE=1`
pour que le CLI envoie des trames `session_state_changed`, et `Query` attend
`idle` avant de fermer l'entrée d'un run qui sert des requêtes de contrôle.
`TransportCompteAgent` réécrit `connect()` et ne pose pas cette variable : le
CLI n'envoie alors pas ces trames, `Query._session_state` reste `None` et le
`ResultMessage` clôt le run, comme en 0.2.180. Pas de blocage, mais pas non
plus le gain de la 0.2.200 sur les tours relancés par un agent d'arrière-plan :
un ticket à part si cela sert.