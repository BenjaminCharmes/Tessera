# Architecture — Tessera

## Vue d'ensemble

```
┌─────────────────────────────────────────┐
│       ✅ Tauri v2 Shell (Rust)          │   ← ticket-010
│  ┌───────────────────────────────────┐  │
│  │   ✅ React UI (TypeScript)        │  │   ← tickets 007-014
│  │  Monaco Editor (local bundle)     │  │
│  │  Ticket Board · Agent Stream      │  │
│  │  Sidebar (projets + tickets)      │  │
│  │  CreateProjectModal               │  │
│  └──────────────┬────────────────────┘  │
└─────────────────┼───────────────────────┘
                  │ HTTP + WebSocket
┌─────────────────▼───────────────────────┐
│       Orchestrateur (FastAPI Python)    │   ← ✅ implémenté
│                                         │
│  Routers                Services        │
│  ├─ /projects      ├─ ProjectLoader     │
│  ├─ /tickets       ├─ TicketService     │
│  ├─ /agents        ├─ AgentRunner       │
│  └─ /orchestrator  ├─ Orchestrator      │
│                    ├─ ProjectCreator    │
│                    ├─ GitHubService     │
│                    ├─ GithubSyncAgent   │
│                    ├─ GitWorkspaceSvc   │
│                    └─ DatabaseService   │
│                           │             │
│              LLMProvider (ADR-017)      │
│      ┌────────────────┴──────────────┐  │
│  ClaudeAgentSDKProvider     AnthropicApi│
│  (défaut — abonnement,      Provider    │
│   outils fichier)           (fallback)  │
└─────────────────────────────────────────┘
                  │
       Filesystem (tickets Markdown + mémoire)
                  │
       git (une branche + un commit par run — ADR-018)
                  │
       SQLite  tessera.db  (historique pipelines)
```

### Couche LLM (ADR-017)

Les services n'appellent jamais Claude directement : ils passent par le protocole
`LLMProvider` (`complete` / `stream`). Deux implémentations coexistent —
`ClaudeAgentSDKProvider` (défaut, facturé sur l'**abonnement**, dispose des outils
fichier) et `AnthropicApiProvider` (fallback sur crédits API, pour les
environnements sans session interactive : Docker, CI).

`get_provider(allow_tools=False)` retourne une variante **sans outils**, utilisée
par tous les services purement texte→JSON (validateur, auditeur sécurité,
planificateur, project-analyzer, agent-creator, project-creator, doc-technique,
doc-fonctionnelle) qui
écrivent eux-mêmes leurs fichiers en Python.

### Isolation du contexte CLAUDE.md pour les projets hébergés

Les projets situés sous `projects/` ne doivent lire que leurs propres consignes dans `CLAUDE.md`, pas celles de Tessera. Seul le projet bootstrap `projects/ide-core/` — qui définit l'IDE lui-même — hérite du `CLAUDE.md` racine et de ses dépendances (`@`-imports).

Lors de la création des `ClaudeAgentOptions` (fournisseur Agent SDK), le service exclut les CLAUDE.md ancêtres pour tout projet hébergé qui n'est pas un projet `ancestor`. L'exclusion est posée via le paramètre `claudeMdExcludes` (liste de chemins) dans les `settings` de l'agent. Cette isolation évite que les consignes système — `STATIC_TOKEN`, termes interdits, limites de budget — contaminent le contexte d'un projet autonome ayant ses propres règles.

### Shell des agents (Windows — ticket-319)

Sous Windows, Claude Code n'active `Bash` que s'il trouve Git Bash à un emplacement standard.
Git installé par un gestionnaire comme `scoop` échappe à cette détection automatique, ce qui
laissait les agents sans shell bien que le CLAUDE.md le promette.

L'IDE résout ceci au démarrage :
- Si `CLAUDE_CODE_GIT_BASH_PATH` est posée, elle est utilisée.
- Sinon, l'IDE cherche `git` via `shutil.which()` et place `bash.exe` au même endroit.
- Pas trouvé : l'IDE continue, mais `GET /health` rend `"agent_shell": false`, avertissant que
  les outils shell vont manquer.

Chaque appel d'agent SDK reçoit `CLAUDE_CODE_GIT_BASH_PATH` dans son environnement, permettant
au Code Engine local de lancer Bash. Hors Windows, ce mécanisme ne s'applique pas (bash est
toujours disponible) et `agent_shell` vaut `true`.

#### Déport de valeurs longues sous compte agent (ticket-946)

`CreateProcessWithLogonW` refuse une ligne de commande (`lpCommandLine`) de plus de 1 024 caractères. Le prompt système, la config MCP et les réglages du CLI Claude dépassent cette limite.

La solution déporte les valeurs longues (prompt, config MCP, réglages) vers des fichiers temporaires. Chaque appel reçoit un dossier `tessera-appel-*` lisible par le compte agent en lecture seule (droits via icacls `/grant <compte>:(OI)(CI)R`), où vivent les fichiers. Le CLI utilise alors `--system-prompt-file`, `--append-system-prompt-file` et autres options fichier. Le dossier est nettoyé après la fermeture du processus, même en erreur.

#### Listing des processus par SID sans tasklist (ticket-991)

Au lieu d'énumérer les processus par la commande `tasklist`, qui résout les noms de compte, les processus du compte agent sont énumérés en comparant le SID du jeton de chaque processus au SID du compte, sans appel système de résolution. L'implémentation utilise les APIs Windows natives (`EnumProcesses`, `OpenProcessToken`, `GetTokenInformation`).

#### Relais CLI pour les commandes trop longues (ticket-992)

Une commande CLI qui dépasse la limite pour `CreateProcessWithLogonW` passe par un relais Node : un script `relais.js` relit la commande depuis un fichier JSON et la lance sans shell. Cette approche permet aux outils qui ne supportent que des paramètres en ligne (comme `--json-schema`) de rester complets.

##### Résolution du chemin du script sous le compte agent (ticket-1003)

Sans le flag `--preserve-symlinks-main`, Node.js résout le chemin réel de son script en examinant (`lstat`) chaque dossier parent. Le dossier d'appel vit dans `TEMP` utilisateur, sous un profil inaccessible au compte agent : cette résolution échoue avec `EPERM` sur `AppData` et code de sortie 1, rendant l'audit sécurité indisponible.

Le flag `--preserve-symlinks-main` (ticket-1003) demande à Node d'ouvrir le chemin fourni directement, sans résoudre les parents — une opération permise car les fichiers du relais (`relais.js`, `relais.json`) résident dans le dossier d'appel, accessible au compte agent. Le relais garde sa fonctionnalité intacte : le CLI exécute normalement, et les stages suivants du pipeline démarrent.

#### Lecture des fichiers protégés sous le compte agent (ticket-994)

Les fichiers protégés (agents.json, CLAUDE.md, etc.) refusent au compte agent les droits précis sans interdire la lecture. Les droits simples d'icacls portent aussi `SYNCHRONIZE`, qui interdit toute ouverture ; les droits précis (`WD`, `AD`, `WEA`, `WA`, `DE`) évitent ce piège.

### Enregistrement automatique des appels

Chaque appel LLM d'un run est enregistré dans `agent_calls` avec `run_id`,
`ticket_id`, `role`, `model` et le **provider qui a effectivement répondu**, par
deux chemins qui ne se recouvrent pas :

- le codeur et le reviewer passent par `AgentRunner`, qui enregistre lui-même ;
- la sécurité, le validateur et la documentation appellent leur provider
  directement : `ProviderEnregistrant` enveloppe ce provider et enregistre à
  leur place, sans que le service le sache.

Si un rôle est déclaré sur Ollama mais que le serveur est indisponible, le
provider enregistré est "agent_sdk" (Claude), avec le modèle du repli et son
coût réel. Ollama tourne à coût nul : un appel Ollama enregistre `cost_usd = 0.0`
(ADR-046).

Les appels hors run — chat, analyse de projet — n'ont pas de `run_id` et ne
sont pas écrits dans `agent_calls` : ils ne peuvent donc jamais se mélanger aux
appels d'un pipeline.


### Logs du backend (ticket-330)

Au démarrage, le backend configure un logger qui écrit dans un fichier rotatif `backend/logs/tessera.log`, en plus de la sortie standard. Cela garantit qu'une trace persiste après un crash.

**Garanties** :
- Le dossier `backend/logs/` est créé s'il n'existe pas
- Les fichiers tournent (rotation basée sur la taille)
- Les exceptions non rattrapées dans les tâches `asyncio` y sont capturées avec leur trace complète
- Les fichiers `.log` sont ignorés par git

Un opérateur peut consulter ces fichiers pour déboguer un arrêt inattendu du backend.


### Gestion du parallélisme des tests (ticket-348)

Quand plusieurs files tournent en parallèle sur plusieurs projets, le testeur de 
chaque file lançait simultanément sa suite complète. Cela saturait la machine — 
six suites d'environ six minutes chacune ne laissaient à aucune de CPU libre, 
causant des timeouts (ticket-347).

`TestRunnerService` est instancié à chaque requête. Un verrou posé sur l'instance 
ne protège rien. La solution est un `asyncio.Semaphore` **au niveau du module**, 
créé paresseusement à la première utilisation avec la valeur `max_parallel_test_runs` 
(défaut **2** — configuré dans `config.py`, variable `MAX_PARALLEL_TEST_RUNS`).

**Garanties** :
- Au maximum `N` suites de tests tournent en parallèle sur la machine, tous 
  projets confondus
- Le timeout ne s'écoule qu'**après** l'obtention du créneau — l'attente en file 
  d'attente n'est pas décomptée du délai alloué
- Un rappel optionnel `en_attente: Callable` est appelé une seule fois quand un 
  créneau n'est pas immédiatement disponible, permettant au pipeline d'enregistrer 
  une ligne dans le log : `[ticket-XXX] testeur: en attente d'un créneau de test`
- Le créneau est rendu sur tous les chemins de sortie : timeout, exception, 
  annulation (`async with`)

Un réglage à 0 ou moins **désactive** cette borne — utile pour le développement 
mono-projet ou les machines puissantes. La valeur par défaut de 2 est 
suffisante pour une machine de développement typique sous quatre cœurs.

#### Parallélisme des chaînes frontend et backend (ticket-351)

`verifier.py` organise les tests en deux chaînes indépendantes, exécutées en parallèle :

- **BACKEND_STEPS** : pytest (tests), puis mypy (type-checking)
- **FRONTEND_STEPS** : tsc (type-checking), eslint (linter), puis vitest (tests)

Chaque chaîne s'exécute séquentiellement — un échec dans une étape bloque les suivantes de la même chaîne — et s'arrête à son premier échec. Les deux chaînes tournent simultanément, ce qui réduit la durée totale au maximum des deux au lieu de leur somme. Le code de sortie est non nul si l'une des deux échoue. Les sorties sont capturées séparément pour éviter l'entrelacement et affichées à la fin : d'abord backend, puis frontend.

### Gestion du parallélisme Ollama (ticket-350)

Quand plusieurs runs utilisent un même serveur Ollama local, les requêtes
se disputaient le modèle et la mémoire. Un validateur appelant le même serveur
qu'un codeur voyait ses délais grandir — des validations de 330 secondes ont
été relevées le 2026-10-05, frôlant le timeout de 300 s. Quand le délai de
lecture httpx commence à courir en attente invisible du créneau du serveur,
l'appel expire sans avoir pu faire de progrès.

`OllamaProvider` est instancié par rôle (`provider_pour_role`) : un verrou sur
l'instance ne protège qu'elle seule. Plusieurs rôles demandent le même modèle
à la fois. La solution est un `asyncio.Semaphore` **au niveau du module**,
créé paresseusement à la première utilisation, keyed par la `base_url` du
serveur, avec la valeur `OLLAMA_MAX_CONCURRENT` (défaut **1** — configuré dans
`config.py`).

**Garanties** :
- Au maximum **1** requête en vol par `base_url` à la fois
- Plusieurs serveurs Ollama (différentes `base_url`) ne se bloquent pas
  mutuellement
- L'attente du créneau n'est pas bornée par le timeout httpx : le délai de
  lecture ne s'écoule qu'après l'envoi réel de la requête
- Un flux (`stream`) abandonné avant sa fin rend le créneau : un `complete`
  suivant aboutit
- Une requête en erreur rend le créneau, exception quelconque

Un réglage à 0 ou moins **désactive** cette limite — toutes les requêtes sont
lancées concurremment. Utile pour déboguer un modèle ou tester le
load-balancing interne d'Ollama.

La sérialisation des requêtes (une par serveur) évite la compétition pour le modèle
et la mémoire. Un serveur saturé ou trop lent bascule rapidement sur le repli :

- **Attente de créneau bornée** : si une requête attend un créneau plus de
  `OLLAMA_SLOT_WAIT_S` secondes (défaut 30), elle lève `ProviderIndisponible`
  et le repli prend le relais, sans dépenser le temps d'attente.
- **Disjoncteur par serveur** : après un dépassement du délai de lecture, ce
  serveur est marqué lent pendant `OLLAMA_COOLDOWN_S` secondes (défaut 600) ;
  pendant cette période, tout appel lève `ProviderIndisponible` aussitôt,
  sans requête HTTP. L'appel suivant, s'il arrive après le refroidissement,
  envoie une nouvelle requête.
- **Message clair** : un dépassement du délai produit « Ollama : délai
  dépassé (… s) », distinct d'une connexion refusée.

Voir [configuration](configuration.md#ollama) pour les réglages.

### Parsing et caching off-loop (ticket-352)

`TicketService.list_tickets()` et `ProjectLoader.list_projects()` relisaient chaque fichier à chaque requête, bloquant la boucle d'événements sur du parsing YAML. Problème : le pipeline appelle ces services plusieurs fois par étape; avec plusieurs files, l'interface gelait.

**Optimisation** : cache de parsing par fichier, clé `(chemin résolu, st_mtime_ns, st_size)`. Chaque requête fait un `stat()` peu coûteux; seul un fichier modifié est re-parsé. Même logique pour projets (`CLAUDE.md`, `agents.json`). Tout travail disque via `asyncio.to_thread` — la boucle n'est jamais bloquée.

Invariant : deux requêtes successives sans changement de fichier ne lisent et ne parsent chacun qu'une fois.

### Couche git (ADR-018, ADR-024, ADR-027)

`GitWorkspaceService` isole les opérations git du pipeline, et ne s'applique
**jamais** au dépôt de Tessera lui-même — uniquement au projet ciblé.

Cette promesse a demandé douze correctifs, tous nés d'un usage réel :

- **Le projet doit être la racine de son dépôt** (ADR-024). `git rev-parse
  --is-inside-work-tree` réussit aussi quand le dépôt trouvé est un *ancêtre* :
  un dossier posé dans `projects/` sans dépôt propre faisait remonter git
  jusqu'à celui de Tessera, où le run créait sa branche et son commit. La
  vérification compare désormais `--show-toplevel` au dossier du projet.
- **Les agents ne font pas de git** (ADR-027). Contraindre cette classe ne
  contraignait qu'elle : le codeur a `Bash` et pouvait lancer `git commit`,
  `git merge`, `git push` sans passer par elle — ce qu'il a fait, jusqu'à
  pousser sur `main`. Un hook `PreToolUse` refuse maintenant toute
  sous-commande git qui écrit. Le git en lecture reste permis.
- **Les lockfiles sont résumés dans le diff relu** (ticket-272). Quand un run
  modifie un fichier de verrouillage connu — `uv.lock`, `package-lock.json`,
  `pnpm-lock.yaml`, `yarn.lock`, `poetry.lock`, `Cargo.lock` — le diff relu ne
  porte qu'une ligne de résumé : `<chemin> : fichier de verrouillage modifié,
  N lignes ajoutées, M supprimées`. Cela évite que des milliers de lignes noient
  les changements réels du ticket. Le commit, lui, porte le lockfile en entier.
- **Artefacts dans le matériau relu** (ticket-274). Les fichiers de mémoire 
  et de tickets — `memory/decisions.md`, `tickets/todo/`, etc. — ne sont ni 
  versionnés (mode `artifacts: local`) ni inclus au diff relu standard 
  (mode `artifacts: tracked`). Or, un ticket de cadrage crée justement des 
  décisions et des tickets qui doivent être jugés par le reviewer et le 
  validateur. Le pipeline transmet désormais ces artefacts au matériau relu, 
  sans les committer.
- **Fichiers vidés détectés et signalés** (ticket-277). Si le codeur vide un
  fichier suivi au lieu de le supprimer (par oubli du `rm`), le pipeline
  signale le fichier vidé dans le rapport du run — un événement ou une ligne de
  log lisible à l'écran — sans bloquer le commit. Seul un fichier suivi
  **ramené à vide** est signalé ; un fichier vide créé initialement ne l'est
  pas. Cette détection aide à repérer les suppressions mal faites avant qu'elles
  n'échouent en CI.
- **Le journal du pipeline n'arrête plus le ticket suivant** (ticket-278). 
  `ensure_clean_tree` ignore les fichiers que le pipeline écrit et commite 
  lui-même : `memory/pipeline-log.md` et les fichiers de `tickets/`. Une 
  modification ailleurs reste un refus. Cette liste vit à un seul endroit, 
  partagée avec ce que le diff relu exclut déjà.
- **Les fichiers de configuration ne sont jamais commités** (ticket-296). 
  Les réglages faits dans l'IDE pendant un run — `agents.json`, 
  `.claude/settings*.json`, `.github/workflows/` — ne doivent pas partir 
  dans le commit du pipeline. Le commit les exclut par pathspec, et l'arbre 
  les garde modifiés : le rapport du run signale lesquels ont changé. Cela 
  prévient qu'un réglage d'IDE voyage dans la PR d'un ticket qui ne l'avait 
  pas demandé (incident du ticket-279).
- **Commit des artefacts de tenue de livres avant la création de branche du ticket
  suivant** (ticket-314). Avant de créer la branche d'un nouveau ticket, 
  le pipeline commite les fichiers modifiés par les étapes précédentes
  (`memory/pipeline-log.md` et fichiers de `tickets/`) via `commit_bookkeeping`. 
  Cela évite que ces fichiers bloquent le `git checkout -b` du ticket suivant. 
  Si ce commit échoue (absence de configuration git, pas de HEAD), le pipeline 
  tente quand même le checkout ; seul un fichier de code modifié déclenche 
  un `blocked` avec un `GitCommandError` explicite.
- **Messages d'erreur d'arbre sale nomment les fichiers qui bloquent** (ticket-323). 
  Quand l'arbre de travail contient des modifications en dehors de la tenue de 
  livres au démarrage du run, l'événement `error` porte la liste des fichiers 
  suivis qui ont changé. Le Pipeline log et la vue du run affichent ces chemins, 
  permettant à l'utilisateur de savoir immédiatement ce qu'il faut commiter ou 
  annuler avant de relancer le pipeline.
- **Branche existante rejouée sur la base actuelle** (ticket-329). Quand un 
  ticket est relancé, sa branche locale peut exister mais être basée sur une 
  version antérieure de la branche de base. Le pipeline détecte ce cas et 
  rejoue la branche sur la base actuelle via `git rebase`. Si le rejeu crée 
  des conflits, l'ancienne branche est renommée en `stale/ticket-XXX` pour 
  préservation, et une nouvelle branche est créée depuis la base actuelle. 
  Cela évite qu'un ticket relancé reprenne silencieusement du travail périmé.
- **Recherche du ticket dans tous les dossiers de statut** (ticket-329). Si 
  le fichier ticket n'existe pas dans le dossier attendu — par exemple, un 
  run interrompu a déplacé le ticket dans `tickets/blocked/` sans le committer 
  — le pipeline le cherche dans tous les dossiers (`todo/`, `in-progress/`, 
  `in-review/`, `done/`, `blocked/`, `archive/`). Si absent localement, il 
  le cherche sur la branche de base distante. Seul si absent partout, le 
  pipeline émet un événement d'erreur et passe le ticket en `blocked`.
- **Chemins accentués lus correctement** (ticket-346). `git ls-files` et autres 
  commandes listant les chemins encodent les noms non ASCII avec guillemets et 
  octets échappés — `"tickets/todo/ticket-004-clavier-fl\303\250ches.md"` — ce qui 
  ne correspond à aucun chemin réel du système de fichiers. Toute lecture de liste 
  de chemins git utilise désormais l'option `-z` (séparateur null) ou 
  `-c core.quotePath=false` (désactiver l'échappement), et découpe sur le 
  séparateur réel. Cela garantit que les tickets à accent ne sont jamais perdus 
  lors du balayage des modifications ou du déplacement de fichiers.

Un run dont le commit **échoue** ne peut pas s'annoncer approuvé : le ticket
passe `blocked` et la raison est émise. « Rien à committer » reste un succès, et
s'en distingue.

#### Préservation des fichiers suivis lors de l'exclusion en mode local (ticket-446)

Le mode `local` pour les artefacts écrit les règles d'exclusion dans `.git/info/exclude` (ADR-021, ADR-023). Avant de commiter, la purge des fichiers stagés mais ignorés (`_purger_stage_ignoré` dans `git_workspace.py`) s'est compliquée : elle vérifie maintenant qu'un fichier n'existe pas dans `HEAD` avant de le retirer de l'index. Un fichier suivi par le dépôt initial reste suivi, même s'il est marqué ignoré après coup. Sur un dépôt sans commit (`HEAD` absent), la purge agit comme avant.

### Isolation des runs par worktree (ticket-494)

Chaque run s'exécute dans un `git worktree` dédié, jamais dans le checkout principal. Cela isole le travail du pipeline de celui de l'utilisateur : aucun changement de branche n'affecte la session humaine, aucun commit du pipeline ne salit l'arbre de travail.

La conception (ticket-494) établit comment les worktrees naissent et disparaissent, quels fichiers sensibles (`.env`, `CLAUDE.md`, `.venv`, `node_modules`) ils héritent par copie ou lien symbolique, et comment le hook d'écriture (ADR-031) s'adapte. Les contraintes intègrent les accidents documentés : jonction `node_modules` vidant le dépôt principal, chemins longs cassant `git worktree add` sous Windows, `uv` refusé par le contrôle d'applications, outils de sécurité ne suivant pas les liens symboliques, et fichiers ignorés par git manquant à la création. Les worktrees orphelins après un redémarrage du backend sont nettoyés au démarrage suivant.

#### Déclaration et validation du worktree par projet (ticket-521)

Un projet déclare son worktree optionnellement dans `agents.json` sous la clé `worktree`. Cette configuration est lue **une fois** par `PolitiqueRun.lire()` au démarrage du run, avec le reste de `PolitiqueRun`, et gelée — la copie ne peut plus être modifiée pendant l'exécution (ADR-056).

`ConfigWorktree` contient :
- `populate` : liste des fichiers et dossiers à copier ou lier (`EntreePopulate` avec `path` et `mode` en `["copy", "link"]`)
- `env` : variables d'environnement du worktree
- `test_command` : commande de test spécifique au worktree

Validation à la lecture :
- Une entrée est retirée et journalisée si son `mode` est inconnu, son chemin est absolu, contient `..`, ou résout au `.env` de Tessera
- Les entrées valides sont conservées
- Un projet en `artifacts: local` qui déclare `worktree` → configuration ignorée, raison journalisée
- Configuration absente, illisible ou mal typée → `PolitiqueRun.worktree` vaut `None`

Aucun comportement de run ne change : les tickets 522 et 523 consommeront cette valeur.

#### Peuplement et suppression sécurisée des liens (ticket-523)

Un worktree neuf est peuplé avant tout lancement : ses entrées déclarées (fichiers et dossiers) sont copiées depuis le checkout, ou liées si la configuration l'exige. Les liens sont des jonctions Windows ou symboliques ailleurs. Un lien sur un chemin suivi par git est refusé et journalisé.

**Protection contre la suppression de liens traversés** : avant tout `worktree remove` ou `rmtree`, une étape retire chaque jonction et lien sans jamais en traverser l'intérieur — cela évite le bug du 14/10 où une jonction vidait le `node_modules` du dépôt principal. Sous Windows, la détection s'appuie sur l'attribut de point d'analyse (`st_file_attributes`). Si un lien subsiste après, la suppression du worktree s'arrête sans effacer le reste.

Implémentation : `services/worktrees/run_worktree_populate.py` (ticket-523, ADR-056).

Sous Windows, les chemins de plus de 260 caractères (courant avec pnpm et les arbres imbriqués de `node_modules`) levaient `WinError 3` lors de la suppression du worktree, interrompant le run même après la livraison de la PR (ticket-531). La correction applique le préfixe étendu `\?\` pour les appels système du nettoyage et rattrape les erreurs `OSError` et `GitWorkspaceError` : le résultat du run reste inchangé (livré reste livré), un avertissement `run_worktree_non_supprime` est journalisé, et le dossier peut être nettoyé au prochain démarrage (ticket-520).

#### Exécution des commandes dans le worktree (ticket-524)

Quand un projet déclare `worktree` dans `agents.json`, ses tests tournent en
isolation dans le worktree. L'IDE n'y installe pas `uv` (ticket-512, WDAC) :
les commandes doivent utiliser l'interpréteur du `.venv` principal, avec
`PYTHONPATH` pointé sur le worktree.

Deux fonctions pures résolvent la commande et l'environnement effectifs :

- `commande_effective(politique, racine_worktree, depot) -> str | None` :
  lit `worktree.test_command` s'il est déclaré, sinon `test_command` (hors
  worktree). Remplace les placeholders `{worktree}` (chemin absolu du
  worktree) et `{repo}` (racine du dépôt). Un placeholder inconnu est refusé
  avec raison ; `None` signale l'absence de commande.

- `environnement_effectif(config, racine_worktree, depot) -> dict[str, str]` :
  même résolution des placeholders, pour la déclaration optionnelle
  `worktree.env`.

`TestRunnerService.__init__` reçoit `env: Mapping[str, str] | None = None`.
Injecté à chaque lancement, cet `env` est fusionné **par-dessus** `os.environ` —
ses valeurs surchargent les variables système. Sans `env`, le comportement est
inchangé.

La commande effective est résolue depuis le `test_cwd` du projet déclaré dans
le worktree (`agents.json`, clé `worktree.test_cwd`) : son premier mot doit
être trouvable comme commande système ou chemin existant depuis ce répertoire.
`controles_depart` vérifie désormais la commande effective, pas la déclarée —
ce qui permet de valider en amont que le test est lançable.

Le script de test reste protégé en écriture (ADR-027). Un diff qui le modifie
est signalé au reviewer ; un test confirme qu'il se refuse en écriture quand
il est dans le worktree.

Le branchement — création effective des worktrees — est ticket-519. Ce ticket
prépare les fonctions pures et les modifications de service, sans créer
aucun worktree.

#### Le hook d'écriture et l'exclusion des CLAUDE.md suivent le worktree (ticket-525)

Trois services du backend sont adaptés pour accepter un worktree avant que le branchement (ticket-519) ne le demande :

- **`PolitiqueRun.racine_ecriture`** : en paramètre optionnel `RunWorktree`, la racine d'écriture du hook (ADR-031) désigne soit `wt.racine` (projet `ancestor`), soit `wt.projet`, au lieu de `_REPO_ROOT`.
- **`GitWorkspaceService._ensure_own_repository`** : accepte la racine d'un worktree et valide qu'elle y appartient. `git --show-toplevel` ne doit pas exiger `git_root: ancestor`, puisque le worktree a sa propre racine.
- **`claude_md_ancetres_a_exclure`** : calcule depuis la racine d'écriture reçue, pas depuis `_REPO_ROOT`, car un worktree en est hors par définition.

Ce refactor isole la préparation du branchement : le ticket-519 ne s'occupera que du démarrage en worktree, sachant que les trois composants le soutiennent déjà.

#### Orchestration et cycle de vie (ticket-519)

Quand un projet déclare `worktree`, le cycle de vie du run s'en trouve modifié :

**Création et initialisation** : Dès l'acquisition du `RunLock` et avant `ensure_clean_tree`, le worktree est créé et peuplé de copies des fichiers du projet. À partir de ce point, tous les chemins sensibles (dépôt, configuration) sont lus sur le checkout réel, tandis que l'exécution et l'écriture se font dans le worktree isolé.

**Adaptation des services** : `_build_orchestrator` reçoit le `RunWorktree` créé et adapte les chemins passés aux agents. `TicketService`, `pipeline_log_path`, `AgentRunner` et `carte_du_depot` travaillent sur `wt.projet` ; `PolitiqueRun` reste lue sur le dossier réel, mais sa `racine_ecriture` pointe le worktree. `TestRunnerService` reçoit l'environnement et la commande effective du ticket-524, et exécute les tests dans `wt.projet`.

**Nettoyage** : Après le commit final du run et à la fin de la phase 1 de livraison, le worktree est supprimé. Si une exception se produit à tout moment, le nettoyage se fait dans le bloc `finally`. Un `TravailNonSauve` met le run en `blocked`, nomme le dossier dans `arret` et le préserve pour inspection manuelle.

**Cas d'erreur** : Une branche déjà extraite dans le checkout, ou un worktree déjà occupé, bloquent le run immédiatement avec l'état `blocked`. Aucun commit n'a lieu, car aucun fichier n'a été écrit.

La phase 2 de livraison (CIWatcher) n'a que l'API GitHub en mode worktree : aucun appel ne lit ni n'écrit l'arbre (tout ce qui lirait `retourner_sur_base` est exclu).

#### Restriction des modes de run pour les projets à worktree (ticket-532)

Un projet qui déclare `worktree` dans sa configuration ne supporte que le mode `single` — un ticket à la fois, exécuté dans son propre worktree. Les modes `queue` et `autonomous` sont refusés avec une 422 (`Unprocessable Entity`), car les files devraient tourner dans des worktrees successifs (un par ticket). Cette architecture reste à concevoir (voir ADR-056, qui définit comment les worktrees isolent les runs).

#### Initialisation du worktree avec commande setup (ticket-536)

Un projet peut déclarer une commande d'initialisation optionnelle : `worktree.setup`
(chaîne) dans `agents.json`. Après peuplement du worktree, cette commande tourne
**avant le premier appel au codeur**, avec les variables d'environnement du worktree.

Objectif : le codeur dispose des dépendances (types, packages) dès le premier tour,
sans attendre que le testeur les installe.

**Délai et erreurs** : respecte le délai du testeur (`pipeline.test_timeout_s`).
En cas d'échec ou dépassement, le run passe en `blocked` avec la sortie de la commande
— le codeur n'est pas appelé (ADR-037).

**Validation** : validée à la lecture du projet par `services/gardes/worktree_politique.py`
(ticket-521). Absente, aucune commande ne s'exécute avant le codeur.

### Reprise de runs orphelins (ticket-369)

Au démarrage du backend, après la solidification des runs orphelins en base (`solder_les_runs_orphelins`, ticket-177), une étape remet les dépôts en état quand un arrêt les a laissés sales pendant un run.

Pour chaque run interrompu, si la copie de travail du projet est restée sur une branche `<ticket_id>-…` :

1. Les changements non committés sont committés avec le message du pipeline non approuvé, ce qui garantit que l'arbre n'est jamais sale entre deux runs (ADR-018)
2. La fiche de ticket est remise en `todo` si elle était en `in-progress` ou `in-review`
3. La copie de travail revient sur la branche de base du projet

Si la copie de travail est sur une autre branche, aucune action n'est prise. Les erreurs git durant cette reprise sont loggées sans exception : un problème au redémarrage ne doit jamais bloquer le backend.

### Intégrité de la fiche lors de la reprise (ticket-377)

Quand une branche de ticket est reprise au démarrage, sa fiche est validée. Si le ticket a été déplacé de `tickets/todo/` vers `tickets/in-progress/` ou `tickets/in-review/` mais que ce déplacement n'a pas été committé (fichier non suivi), la reprise ajoute explicitement le fichier au commit « unapproved work ». Seule la fiche du ticket est ajoutée ; aucun autre fichier non suivi ne peut y entrer.

### Diagnostic des refus d'outils lors de reprises de session (ticket-515)

Quand un agent reprend sa session SDK (ex. tour 2 d'un codeur après interruption du tour 1), les options de l'SDK (`cwd`, `allowed_tools`, `permission_mode`) conservent leurs valeurs initiales. Les refus du CLI pour les appels d'outils sont diagnostiqués et loggés dans `memory/pipeline-log.md` sous la forme `codeur: outil <nom> refusé par le CLI`, ce qui permet de distinguer un refus du CLI lui-même d'un refus du garde-fou de Tessera (message `PreToolUse:<outil> hook error`).

### Reprise des worktrees orphelins au démarrage (ticket-520)

Quand le backend redémarre, les worktrees de run laissés en attente 
(`<IDE_WORKTREES_DIR>/<projet>/<ticket>`) sont repris au lifespan pour préserver 
le travail et éviter des dossiers traînants.

Pour chaque worktree orphelin, la fonction `reprendre_worktrees_orphelins()` :

1. **Arbre sale** : commit automatique des changements suivis et non ignorés, 
   avec le message typé d'un run arrêté (ADR-018) — rien n'est perdu ;
2. **Retrait des liens** : `retirer_les_liens()` (ticket-523) dissout les liens 
   avant suppression (notamment `node_modules`) ;
3. **Suppression** : le dossier du worktree est enlevé ;
4. **Erreur de commit** : le dossier est laissé en place et journalisé — jamais 
   de destruction forcée ;
5. **Nettoyage git** : `git worktree prune` sur chaque projet retire les 
   enregistrements dont le dossier a disparu ;
6. **Dossier inconnu** : les dossiers non enregistrés dans aucun dépôt connu 
   restent en place et sont journalisés.

L'erreur n'empêche jamais le démarrage. Pour les projets sans worktree, 
`reprise_orphelin` s'exécute sans modification.

#### Relance du codeur après refus de porte (ticket-528)

Quand un run se termine sur un refus — `securite: BLOCK`, validateur `CHANGES_REQUESTED`, ou reviewer `BLOCKED après N tour(s)` — la reprise de la branche ne saute plus le codeur même si les tests passaient. Le motif du refus est lu en base (ou dans le journal) et fourni au codeur en contexte.

**Invariants de la reprise** :
- Un ticket approuvé mais non livré (fiche `done`, pas de PR) n'est jamais relancé.
- Un run interrompu sans verdict (redémarrage du backend) saute le codeur si les tests sont verts — même comportement qu'avant ce ticket.

La ligne de journal de la reprise dit pourquoi : `… — refus précédent : <porte>, codeur en premier` pour une relance forcée, ou `… — tests green, codeur sauté` pour une reprise après coupure.

### Récupération des fichiers neufs et gestion des tickets approuvés (ticket-389)

Lors d'une reprise au démarrage, deux garanties préviennent la perte de travail :

**Fichiers non suivis créés pendant le run**

Les fichiers créés par le codeur après le `started_at` du run, mais non encore suivis par git, sont intégrés au commit de reprise — pourvu qu'ils ne soient pas ignorés (`.gitignore`) et qu'ils ne vivent pas dans un dépôt imbriqué (un dossier contenant un `.git` propre). Un fichier antérieur au `started_at` reste sur la branche de travail sans être commité : l'utilisateur peut y laisser des brouillons sans les perdre.

**Tickets approuvés mais non livrés**

Si un run avait atteint l'état `APPROVED` (fiche marquée `done` sur sa branche) avant d'être interrompu, la reprise ne le remet pas en `todo`. Il reste `done` et un événement est enregistré dans `memory/pipeline-log.md` : `[<ticket>] approuvé mais non livré : livraison à reprendre`. La livraison n'est pas relancée automatiquement ; elle demande une action manuelle.

### Reprise des PR du CIWatcher après redémarrage (ticket-510)

Au démarrage du backend, après la reprise des runs orphelins, une nouvelle étape relance la surveillance des PR que le CIWatcher suivait avant un arrêt. Cette étape évite qu'une PR approuvée et verte ne reste oubliée indéfiniment après un redémarrage.

**Logique**

Pour chaque projet dont l'autonomie est `merge` :

1. Identifier les tickets en `in-review` qui portent un `pr_number`
2. Exclure les PR issues d'une résolution de conflit approuvée — elles ne doivent jamais se merger seules, car leur résolution doit être relue (ADR-033)
3. Consulter l'état de chaque PR auprès de GitHub
4. Selon le statut :
   - **PR ouverte** : la confier de nouveau à `CIWatcher.surveiller` avec les mêmes règles qu'avant (CI verte si requise, tête de branche inchangée)
   - **PR déjà mergée** : mettre le ticket en `done` sans nouvelle surveillance
   - **PR fermée sans merge** : écrire une ligne d'information dans `memory/pipeline-log.md`, ne rien faire d'autre

**Journalisation**

Chaque PR reprise écrit une ligne au format : `[<projet>] ticket-XXX PR #N reprise par le CIWatcher après redémarrage` dans `memory/pipeline-log.md`.

Une PR fermée sans merge écrit également une ligne : `[<projet>] ticket-XXX PR #N fermée sans merge, non reprise`.

**Résilience**

Une erreur lors de la lecture de l'état GitHub (indisponibilité du service, permissions insuffisantes) est journalisée mais n'empêche pas le démarrage du backend. La reprise s'achèvera au prochain redémarrage.


#### Ticket-516 : récupération des PR sur GitHub

Ticket-516 ajoute une deuxième source de reprise : les PR ouvertes sur GitHub
dont la branche suit le motif `ticket-NNN-*` et cible la `base_branch`. Les deux
sources (fiches locales `in-review` + PR GitHub) sont dédupliquées.

**Attention** : en autonomie `merge`, toute PR sur `ticket-NNN-*` est mergée si
la CI est verte — y compris les PR manuelles. Pour tester une PR sans la
merger, utilisez une branche temporaire (`wip/*`, `tmp/*`).

### Dialogue pendant un run (ADR-025)

`DialogueChannel` porte les deux sens du dialogue sans rien savoir du
transport — ni WebSocket, ni SDK, ni LLM — ce qui rend la suspension, la reprise
et le mode autonome testables sans lancer un run.

- **L'agent demande** : l'outil `ask_user`, servi par un serveur MCP in-process,
  suspend le tour et attend. Une question est un appel d'outil structuré, pas un
  mot-clé cherché dans la prose (contrairement au verdict du reviewer, ADR-009,
  où rien de mieux n'existait).
- **L'utilisateur intervient** : les messages spontanés attendent dans une file
  distincte, vidée entre deux tours dans `build_context`. Les deux canaux ne se
  confondent jamais : un « pense aux tests » ne doit pas valoir réponse à « on
  casse l'API ? ».

Passé `dialogue_timeout_s`, l'agent reprend seul en **énonçant son hypothèse** :
un run suspendu tient du travail non commité, et bloquerait la file des tickets.
Une réponse qui arrive après l'expiration n'est pas perdue : elle est déposée dans
la boîte aux lettres comme message spontané, que l'agent lira au tour suivant.

L'interface affiche l'état de chaque réponse :

- **Transmise** (`answer_ack` avec `outcome: "transmitted"`) : la question et le
  champ disparaissent, remplacés par un accusé « Réponse transmise à l'agent. »
  (style `zinc`). Cet accusé est émis à tous les observateurs du run.
- **Déposée** (`outcome: "deposited"`) : la réponse attend le tour suivant, la
  question reste affichée.
- **Expirée** : sans réponse jusqu'au `agent_done`, elle s'affiche comme « Question
  expirée… » avec l'hypothèse de l'agent.

Lors du rejeu du journal du texte (quand l'utilisateur change de sélection ou
recharge la page), les événements texte (`agent_token`, `agent_tool_use`) ne
modifient pas l'état d'une question en attente. Seul un événement de réponse
(`answer_ack`) ou de fin d'agent (`agent_done`) nettoie cet état.

### Filtrage du contexte par rôle (ticket-379)

Chaque agent reçoit un contexte filtré selon sa portée définie dans les ADR du projet. Pour éviter que ce filtrage ne supprime le diff à relire, les résultats du testeur ou l'audit sécurité qui suivent les décisions, le contexte borde la section `Décisions récentes` à son premier titre de niveau 2 qui n'est pas un titre d'ADR (`## ADR-NNN`).

**Invariant** : le contexte d'un agent inclut toujours le diff git, les résultats des étapes précédentes et l'audit, indépendamment de la portée des ADR du projet. Seule la section des décisions elle-même est filtrée par rôle.

`adr_pertinents` (`backend/src/tessera/services/projets/adr.py`) découpe à cette limite. Les ADRs au format `contraintes.md` (`contraintes_pour`) n'en ont pas besoin : leurs blocs s'arrêtent déjà au titre de niveau 2 suivant.

### Composition du contexte : priorité aux contraintes

Chaque agent reçoit deux fichiers de mémoire du projet, dans l'ordre de priorité :

1. `memory/contraintes.md` — Les règles en vigueur pour le projet, spécifiques au rôle de l'agent
2. `memory/decisions.md` — ADRs et décisions architecturales, en repli si le premier n'existe pas

Le filtrage par rôle est implémenté dans les routers (`orchestrator.py`, `agents.py`, `chat.py`), qui passent par `services/projets/adr.py`. Une contrainte est une ligne portant un label entre crochets — ex. `[codeur]` — indiquant son champ d'application. Les agents n'appliquent que les contraintes qui les concernent.

### Contraintes proposées (ticket-493)

Les règles communes à tous les agents (`memory/contraintes.md`) sont injectées réduites au rôle dans chaque appel. Depuis le ticket-493, tout run qui doit proposer une nouvelle règle ne peut l'écrire que dans la section `## Proposées` en tête du fichier. Cette section n'est jamais injectée : seul le reste du fichier l'est dans les contextes des agents.

Une règle proposée n'influe donc jamais sur les agents suivants tant qu'un humain ne l'a pas acceptée — ce qui consiste simplement à la déplacer de `## Proposées` à sa section permanente. Le merge de ce déplacement suit le flux normal de livraison.

Un diff qui tenterait de modifier `memory/contraintes.md` en dehors de la section proposée met le run en `blocked` à la fin du tour du codeur, avec la raison affichée. Les prompts `architect.md` et `codeur.md` précisent : « une règle nouvelle s'écrit sous `## Proposées` ». Ce mécanisme protège les consignes partagées : elles ne changent que par un acte humain volontaire, même sur un projet en `autonomy: merge`.

### Système visuel du frontend (ADR-026)

`frontend/src/design/` porte ce qui doit rester cohérent d'un panneau à l'autre :
`icons.tsx` (un seul jeu, grille de 24, trait 1.5), `layout.ts` (la hauteur unique des
bandes d'en-tête), `RegionTitle.tsx`, `InfoTip.tsx`, `StageStrip.tsx`. Cinq familles de couleurs ont chacune un
rôle d'état — neutre, échec, attente, succès, activité — et `violet` sert
uniquement au repérage.

`InfoTip` sépare les **explications** — affichées au survol et au focus d'une icône
button, `role="tooltip"` — des **états** et **appels à l'action** qui restent toujours visibles.
L'icône est liée au texte par `aria-describedby`. Ses couleurs sont zinc, pas de violet
en texte.

`StageStrip` (depuis ticket-256) affiche l'état de chaque étape du pipeline du run — 
production, tests, sécurité, revue, validation, documentation, livraison — en tête du panneau 
Agents. Chaque pastille représente une étape, avec trois états : faite (`green`), en cours 
(`blue`), à venir (`zinc`). Une étape désactivée pour le projet n'a pas de pastille. 
L'étape Tests n'apparaît que si le projet a un testeur. Un refus de l'audit sécurité, 
une validation rejetée, ou un échec des tests rendent leur pastille respective `red`. 

Après l'audit sécurité, reviewer et validateur peuvent tourner en parallèle (ticket-289) :
`StageStrip` marque `active` toute étape présente dans `etapesEnCours`, permettant 
d'afficher deux pastilles `blue` au même moment. Une étape n'est `done` que si son 
événement de fin a été reçu, ou si une étape qui la suit (et ne tourne pas en parallèle) 
a démarré.

`coherence.test.ts` verrouille les trois règles : il lit les sources et échoue
à la première réintroduction d'une couleur bannie, d'une taille de texte
arbitraire ou d'un glyphe utilisé comme affordance.

Ce système est imposé aux agents créant une interface via le skill `tessera:design-ui`, chargé par défaut par le codeur et l'architect : toute UI doit partir d'une charte déclarée (couleurs, typographie, espacement), et n'en sortir sur aucune valeur.

#### Composants UI partagés

Le frontend centralise les composants visuels dans `frontend/src/design/ui/`, pour respecter la charte et les familles de couleurs d'ADR-026 :
- `StatusPill.tsx` : pastilles d'état (en-cours, reussi, attention, echec, neutre)
- `Button.tsx` : boutons avec variantes plein/borde/discret/arret, tailles normal/compact
- `ViewSwitcher.tsx` : sélecteur horizontal de vue
- `ViewState.tsx` : états composites (vide, chargement, erreur)

Les trois sélecteurs de vue du frontend (Historique, Fichiers, Agents) utilisent `ViewSwitcher`, éliminant les copies locales et garantissant la cohérence visuelle.

Le composant `Erreur` humanise les messages d'erreur bruts en phrases lisibles — `API 500: boom` devient « Le backend de Tessera a répondu une erreur (500). Réessaie dans un instant. » — via la fonction `messageLisible` (ticket-1085). Les trois vues principales (Projets, En cours, Rituels) utilisent ce composant, éliminant les duplications et garantissant une expérience d'erreur cohérente.

### Limite de silence des agents (ticket-381)

Un processus d'agent qui n'émet aucun message pendant plus de `AGENT_SILENCE_MAX_S` secondes (défaut : 1200 s, soit 20 min) est interrompu.

L'attente se mesure **entre deux messages** du flux, pas la durée totale de l'appel. Un agent qui lance une commande longue (suite de tests : ~6 min) mais émet régulièrement n'est jamais arrêté.

Après la **réception du résultat final** (un `ResultMessage`), la situation change (ticket-1145) : si le CLI ne ferme pas son flux — par exemple, un shell enfant resté ouvert — l'IDE n'attend plus la borne générale de 1200 s. À la place, il attend au maximum `CLOTURE_CLI_MAX_S` secondes (défaut : 30 s). Passé ce délai, le résultat complet est rendu — pas levé, pas jeté — et l'appel s'arrête sans erreur. Un avertissement `cli_sans_cloture` est journalisé avec le délai et le modèle. Si `CLOTURE_CLI_MAX_S` est 0, ce comportement est désactivé et on garde la garde de silence générale même après le résultat. La fermeture du CLI reste du ressort de l'appelant.

Quand le silence est détecté :
1. Le flux est fermé (`aclose` appelé)
2. Le processus `claude.exe` est terminé
3. Une `ProviderIndisponible("agent silencieux depuis … s")` est levée
4. L'événement `agent_silencieux_arrete` est journalisé

Le repli ou l'échec fermé existant (ADR-037, ADR-039) reprend aussitôt le run ou en demande l'approbation.

Ce mécanisme ne détecte pas la veille du PC en tant que telle : il mesure le silence du flux. Deux cas réels qui l'ont motivé (octobre 2026) ont impliqué une veille du PC et un CLI bloqué.

### Durée maximale des rôles texte (ticket-518)

Les rôles texte (validateur, sécurité, documentation) ont une durée totale maximale
par appel, réglable via `LLM_DUREE_MAX_ROLE_TEXTE_S` (défaut 900 s). Cette borne
inclut l'attente du créneau Ollama et la génération complète de la réponse.

Dès que l'appel dépasse cette durée, l'IDE lève `ProviderIndisponible` pour basculer
sur le repli (par exemple, Claude si le fournisseur principal est Ollama). Le passage
au repli est écrit dans `pipeline-log.md` sous la forme `<rôle>: repli vers <provider>/<modèle> — <cause>`.
Si le repli dépasse aussi la durée maximale, il échoue fermé et le ticket passe en non approuvé (ADR-039).

Ce système garantit qu'aucun appel texte ne peut geler une file. Il s'ajoute à la
limite de silence (ticket-381) qui coupe après 1200 s sans message.

### Lancement isolé des services (ticket-664)

Les services lancés par Tessera (backends, workers déclarés par les projets) ne doivent pas arrêter le backend orchestrateur. Sous Windows, un processus enfant qui reçoit `CTRL_C_EVENT` (ex: `uvicorn --reload`) le propage à toute sa console ; partagée, elle arrête le backend et tous ses enfants. Tessera isole chaque service dans sa propre console, son groupe de processus (`CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP` sur Windows, `start_new_session` ailleurs). La fonction `options_de_lancement(systeme)` dans `services/noyau/lancement.py` est appelée par `ProcessRegistry._lancer()`.

### Détecteur d'anomalies (ticket-839, ADR-078)

Une tâche de fond `DetecteurDAnomalies` observe les runs vivants toutes les 300 secondes. Elle relit les événements depuis la base en lecture seule, applique six règles de détection, et émet une notification d'anomalie par clé — chaque clé n'est signalée qu'une seule fois. Si une série se rompt puis se reforme, c'est une nouvelle clé et une nouvelle anomalie.

Le détecteur ne modifie que les champs `anomalies` du run, sans aucune action externe : c'est un témoin. Les anomalies s'affichent comme notifications dans la cloche (réglables par type, ticket-840), dans le fil du run, et marquées sur le Bureau.

#### Refus de documentation en série (ticket-950)

Une règle `documentation_refusee_en_serie` signale quand les trois derniers lots de documentation du projet ont tous au moins un refus sans aucun fichier modifié — une boucle où la doc est rejetée sans jamais avancer.

La lecture `derniers_lots_de_documentation` ramène les N derniers événements `doc_updated` par `project_id` depuis la base SQLite, du plus récent au plus ancien, sans exposer le texte des refus (seuls les comptes sont conservés). La règle rend une `Anomalie` avec clé `documentation_refusee:<id_lot>` (un épisode) et mesure = seuil = 3.

### Coffre du système et gestion des secrets (ADR-073, tickets 794-798)

Neuf secrets (`ANTHROPIC_API_KEY`, `GITHUB_TOKEN`, `VERCEL_TOKEN`, `NEON_API_KEY`, `RESEND_API_KEY`, `STRIPE_API_KEY`, `CLOUDFLARE_API_TOKEN`, `STATIC_TOKEN`, `FORBIDDEN_TERMS`) sont lus depuis le coffre du système (Credential Manager Windows, Keychain macOS, Secret Service Linux) plutôt que du `.env`. `SECRETS_SOURCE` choisit le mode : `auto` (défaut, coffre puis `.env`), `coffre` (refus sans coffre), `env` (CI, Docker, tests).

**Flux de lecture** : `config.py` ordonne les sources Pydantic — environnement, `SourceCoffre`, `.env` — ce qui place les secrets du coffre entre les variables d'environnement et le fichier. En mode `auto`, l'absence ou l'erreur du coffre bascule silencieusement sur `.env` avec un avertissement, sauf si `.env` marque un secret comme migré : il devient une erreur de configuration.

**Migration** : `python -m tessera.coffre_cli migrer` transfère les secrets de `.env` au coffre, les y relit pour en garantir l'exactitude, puis remplace chaque ligne par un commentaire. Aucune valeur n'est écrite en fichier temporaire.

**Masquage et sécurité** : les 8 secrets (tout sauf `FORBIDDEN_TERMS`, qui est une liste) sont masqués dans les logs via `logger.py` et vidés de l'environnement du CLI (`env_sdk.py`). Le hook `pre-push` lit `FORBIDDEN_TERMS` par `coffre_cli termes` au lieu de `.env`, ce qui fonctionne depuis tout worktree. Une garde lexicale (`garde_coffre.py`) refuse à tout agent les commandes qui accèdent au coffre (`keyring`, `cmdkey`, `vaultcmd`, `secret-tool`, imports Python de keyring, etc.) : les secrets sont lus au démarrage du backend, pas à la demande.


### Réglages globaux dynamiques (ADR-075)

Cinq réglages—`run_max_budget_usd`, `llm_max_budget_usd`, `dialogue_timeout_s`, `max_parallel_test_runs`, `keep_awake_during_runs`—se lisent et se changent depuis l'UI du rail sans redémarrer le backend. Les écritures exigent un `Origin` déclaré, refusant les tentatives par le CLI. Le limiteur de suites relit sa limite à chaque acquisition, appliquant dynamiquement les changements.

## Endpoints implémentés

### Projets
| Méthode | Route | Description |
|---------|-------|-------------|
| `GET` | `/api/v1/projects` | Liste tous les projets (dossiers avec CLAUDE.md) |
| `POST` | `/api/v1/projects` | Crée la structure filesystem d'un projet |
| `GET` | `/api/v1/projects/{id}` | Charge le projet et son CLAUDE.md |
| `GET` | `/api/v1/projects/{id}/context` | Contexte complet (tickets ouverts + décisions) |
| `GET` | `/api/v1/projects/{id}/runs` | Historique des pipelines (SQLite, limite configurable) |

### Tickets
| Méthode | Route | Description |
|---------|-------|-------------|
| `GET` | `/api/v1/projects/{id}/tickets` | Liste les tickets (optionnel: `?status=todo`) |
| `POST` | `/api/v1/projects/{id}/tickets` | Crée un ticket (génère le fichier Markdown) |
| `GET` | `/api/v1/projects/{id}/tickets/{tid}` | Détail d'un ticket |
| `PATCH` | `/api/v1/projects/{id}/tickets/{tid}/status` | Déplace le ticket dans le bon dossier |

#### Proposition de tickets en parallèle d'un run (ticket-479)

Un endpoint `POST /api/v1/projects/{id}/tickets/propose` permet aux sessions de créer de nouveaux tickets pendant qu'un run occupe l'arbre d'un projet, sans créer manuellement de worktree ou de PR.

Le processus crée un worktree temporaire depuis la base distante, écrit les nouveaux tickets dans `tickets/todo/`, les commite et les pousse. L'IDE ouvre une PR et la merge immédiatement si le projet est en `autonomy: merge`, sinon la laisse ouverte. Le worktree est supprimé à la fin, même en cas d'erreur.

Chaque frontmatter est validé avec le même modèle que le chargement ordinaire. Une validation échouée refuse l'opération en 422 sans rien pousser. L'arbre principal du projet reste intact pendant toute l'opération.

#### Ajout de tickets à une file en cours (ticket-504)

Un ticket peut être ajouté à une file pendant qu'elle tourne via `POST /api/v1/runs/{run_id}/append`. Quand un ticket vient d'être mergé sur la branche de base (pull request intégrée), l'endpoint l'accepte sans l'exiger sur l'arbre de travail du run.

La lecture du ticket se fait par `git show origin/<base>:<chemin>` après un `fetch`, sans modifier l'arbre du run ni le changer de branche (ADR-018). Le ticket absent de `origin/<base>` reste refusé (« ticket introuvable »).

La branche du ticket ajouté part toujours d'une base à jour (fetch puis départ de `origin/<base>`), ce que le ticket-480 garantit en fin de run.

#### Retrait de tickets d'une file en cours (ticket-513)

L'endpoint `POST /orchestrator/runs/{run_id}/remove` permet de retirer des tickets pas encore commencés d'une file vivante, sans arrêter la file ni interrompre le ticket en cours.

Service : `FileVivante.retirer` accepte une liste de `ticket_ids`. Pour chaque ticket, elle :
- Refuse les tickets en cours (« en cours : utiliser stop »)
- Refuse les tickets déjà traités par la file (« déjà traité par la file »)
- Ignore les tickets absents de la file

Un ticket retiré écrit `[<projet>] ticket-XXX retiré de la file` dans `memory/pipeline-log.md`. La fiche du ticket garde son statut inchangé : retirer n'est pas annuler ; le ticket peut être relancé plus tard.

Réponse : `{ "retires": [...], "ignores": {...}, "refuses": {...} }`. Erreur `409 Conflict` si le run est inconnu, terminé, ou n'est pas une file.

### Agents
| Méthode | Route | Description |
|---------|-------|-------------|
| `POST` | `/api/v1/agents/run` | Exécute un agent sur un ticket (sans streaming) |
| `WS` | `/api/v1/agents/stream` | Exécute un agent avec streaming de tokens |
| `POST` | `/api/v1/agents/create-project` | Crée un projet via conversation multi-tours |

### Orchestrateur
| Méthode | Route | Description |
|---------|-------|-------------|
| `POST` | `/api/v1/orchestrator/run` | Lance le pipeline codeur→reviewer (sauvegarde en DB) |
| `POST` | `/api/v1/orchestrator/run-autonomous` | Mode autonome (N tickets en séquence) |
| `WS` | `/api/v1/orchestrator/stream/{project_id}` | Stream des OrchestratorEvents + sauvegarde en DB |


#### Validation de configuration avant le run

Avant de lancer le pipeline sur un projet (`POST /orchestrator/run`), l'orchestrateur
vérifie que le projet est configurable pour sa stratégie de livraison :

- **Projet `autonomy: pr` ou `merge`** : exige à la fois `github_remote` (déclaré dans
  `agents.json` du projet) et `GITHUB_TOKEN` (variable d'environnement du backend).
- **Projet `autonomy: commit`** : aucune exigence GitHub — les changements restent locaux.

Si la vérification échoue — `github_remote` manquant, ou `GITHUB_TOKEN` absent — le serveur
rejette la requête avec un code **422**. Le message indique ce qui manque et comment
corriger (« ajoute `github_remote` dans agents.json » / « renseigne GITHUB_TOKEN »).

Le projet **n'est pas réservé** après ce refus : une tentative suivante, après correction,
s'exécutera normalement.

Cette vérification est une optimisation (ticket-413) : elle évite de dépenser un run complet
à découvrir à la livraison qu'on ne peut rien pousser.

## Flux d'un ticket

```
 1. Ticket en todo/ → POST /orchestrator/run { project_id, ticket_id }
 2. DB : create_run(project_id, ticket_id) → run_id
 3. Garde-fou : arbre de travail sale ? → ticket → blocked/, run terminé
 4. Orchestrateur: ticket → in-progress/
 5. git checkout -b ticket-XXX-slug  (forkée de la base synchronisée sur le 
    distant, pas du ticket précédent) → OrchestratorEvent.BRANCH_CREATED
    Avant le checkout, le pipeline commite les artefacts de tenue de livres
    (`memory/pipeline-log.md`, fichiers de `tickets/`) pour éviter qu'ils ne
    bloquent ce checkout. Toute GitWorkspaceError autre que NotAGitRepository
    arrête le run en `blocked`, sans appeler aucun agent.
 6. Codeur (Claude) → ÉCRIT RÉELLEMENT les fichiers (outils fichier du SDK)
    └─ tokens streamés via WS → UI en temps réel
    └─ chaque event → save_event(run_id, ...)
 7. git diff → c'est CE diff qui alimente toutes les étapes suivantes
    (repli sur la prose du codeur si le diff est vide)
 8. Testeur → exécute la suite complète de vérification (pytest, mypy, tsc, eslint) → TEST_RESULT
 9. Auditeur sécurité (OWASP) → BLOCK si CRITICAL/HIGH → ticket → blocked/
10. Ticket → in-review/
11. Reviewer (Claude) et Validateur tournent en parallèle
    ├─ Reviewer relit le diff
    ├─ Validateur vérifie les critères d'acceptation un par un
    ├─ Validateur reçoit aussi le contenu des fichiers cités dans les critères
    │  (pour juger un critère rempli par du code préexistant — ticket-316)
    ├─ Approuvé seulement si le reviewer approuve ET le validateur ne refuse pas
    ├─ Sur un refus, le codeur reçoit les motifs de tous les agents qui ont refusé
    └─ Retour au Codeur si refusé (max 3 tours ; sinon ticket → blocked/)
12. Doc-updater → met à jour README / docs / CLAUDE.md du projet (sauté si `light: true`)
13. Livraison Phase 1 (si approuvé) :
    ├─ Rebase de la branche du ticket sur la branche de base (sync du distant)
    ├─ Gestion des conflits : si conflit hors fichier ticket, rebase aborté et conflit tenté par resolveur-conflit (ADR-033)
    ├─ Push de la branche du ticket vers le distant
    ├─ Ouverture de la PR vers la branche de base → rend pr_number
    └─ Émission de `run_closed` — le run n'est plus vivant
    La phase 2 (attente CI + merge) se poursuivra asynchrone après le run via CIWatcher.
14. git commit — sur TOUS les chemins de sortie :
    ├─ approuvé      → "<type>: ticket-XXX — <titre>" puis advance_base_ref()
    └─ non approuvé  → "chore: ticket-XXX — unapproved work (<raison>)"
    (+ un second commit séparé pour la comptabilité Tessera :
     statuts de tickets et pipeline-log, jamais sous le message du ticket)
15. DB : finish_run(run_id, rounds, approved, final_status)
16. PipelineResult { ticket_id, final_status, rounds, approved, branch, commit_sha }
17. OrchestratorEvent.PIPELINE_DONE envoyé via WebSocket
```

**Invariants** (voir ADR-018) :

- Le commit est conditionné à la **réussite** de la création de branche : si le
  projet n'est pas un dépôt git, le pipeline continue sans committer plutôt que de
  committer sur une branche arbitraire. Toute autre erreur lors de la création de
  branche (GitWorkspaceError autre que NotAGitRepository) arrête le run en
  `blocked`, avec un `arret` qui cite l'erreur git, et aucun agent ne tourne.
- Seul un ticket **approuvé** fait avancer la ref de base. Le travail rejeté reste
  sur sa branche et ne contamine jamais le ticket suivant.
- Un fichier non suivi déjà présent au démarrage du run n'est jamais balayé dans le
  commit du ticket : il ne vient pas du codeur.
- Le verdict du reviewer est la première ligne qui commence par APPROVED ou CHANGES_REQUESTED. Une approbation qui nomme CHANGES_REQUESTED sur la même ligne est un refus ; sur les lignes suivantes, elle approuve (ticket-298, ADR-009).

### Testeur et timeouts (ticket-349)

`TestResult` porte un champ `expiree: bool = False` pour distinguer un timeout d'un vrai test échoué.

**Cas 1 : Test échoué ordinaire** (`expiree=False`, `passed=False`)
- Le codeur a écrit du code qui ne marche pas
- Le pipeline renvoie le ticket au codeur pour correction
- Comportement existant, inchangé

**Cas 2 : Premier timeout** (`expiree=True`)
- La suite de tests n'a pas terminé dans le délai autorisé
- Elle n'a rien prouvé sur le code
- Le pipeline rejoue la suite **une fois**, sur la même branche, espérant que la machine soit moins chargée
- Si la relance passe, le run continue normalement vers la sécurité
- Si la relance expire aussi, passage au cas 3

**Cas 3 : Deux timeouts consécutifs** (`expiree=True` deux fois)
- La suite expire malgré une relance
- Le run se termine en `blocked` avec raison « testeur: délai dépassé deux fois »
- Le commit est fait (comme toute sortie terminale)
- Le ticket n'est pas renvoyé au codeur et aucun tour n'est consommé
- Cet état signale un problème système (machine surchargée, délai configuré trop court) plutôt qu'un défaut du code

L'enregistrement du pipeline écrit « testeur: délai dépassé, suite relancée » dans le `pipeline-log.md` à chaque relance.

**Cas 4 : Lanceur refusé par Smart App Control** (`refus_du_poste=True`, ticket-1083)
- Smart App Control refuse l'exécutable `python.exe` d'un `.venv`, même après la réparation du venv (ticket-948)
- Cet échec relève du poste, pas du code : renvoyer le codeur ne corrige rien
- Le run se termine en `blocked` dès le premier tour sans appel au codeur et sans consommation de tour
- La raison journalisée nomme Smart App Control et la commande refusée
- Exemple : `testeur: lanceur refusé par Smart App Control sur l'étape \`uv run pytest\` (poste, pas le code)`

**Cas 5 : Délais de tests hors du diff, même à la relance seule** (`delais_hors_diff=True`, ticket-1103)
- Des tests expirés dans des fichiers que le run n'a pas modifiés (typage lent partagé, composant rendu plus lent par un changement ailleurs…)
- Relancés seuls, ils restent rouges : le phénomène persiste
- Cet échec relève du poste (charge, veille, ressources), pas du code
- Le run se termine en `blocked` sans nouvel appel au codeur et sans consommation de tour
- La raison journalisée nomme les fichiers restés rouges
- Exemple : `testeur: délais de tests dépassés hors du diff, restés rouges à la relance seule : src/play-screen.test.tsx, src/StatsView/RecentRunsCard.test.tsx (machine, pas le code)`


#### Destruction d'arbres de processus à l'expiration (ticket-507)

Quand une étape de test dépasse le délai `test_timeout_s`, l'étape expire et reprend immédiatement en rendant `expiree=True`, sans attendre la fin des processus enfants.

Pour éviter que des petits-enfants orphelins ne gardent les tubes ouverts et ne bloquent indéfiniment :

1. Chaque étape lancée par `_executer` est attachée à un groupe de processus neuf :
   - **Windows** : création d'un job (`creer_groupe`), où l'étape s'exécute, et tous les enfants en héritent
   - **Unix** : lancement avec `start_new_session=True`, qui crée une session neuve avec son propre groupe de processus

2. À l'expiration du délai :
   - Destruction immédiate du groupe entier (fermer le job Windows, ou `tuer_l_arbre` sous Unix)
   - Attente bornée (quelques secondes) de la fin du processus direct
   - Passé ce délai, l'étape rend son résultat sans attendre plus longtemps

3. Aucune attente non bornée ne persiste après un timeout : chaque groupe est créé au lancement de l'étape, jamais réutilisé, et fermé à la fin pour le nettoyer.

#### Commandes sans entrée standard (ticket-512)

Chaque lancement de commande non-interactive du pipeline (`test_runner.py`, vérifications, services) reçoit `stdin=asyncio.subprocess.DEVNULL`. Cela ferme immédiatement l'entrée standard du processus, empêchant tout blocage si une dépendance ou script tente une interaction utilisateur — par exemple `pnpm install` qui appelle `prisma generate` en postinstall.

#### Mesure des durées par étape (ticket-514)

Quand une suite de tests dépasse son délai `test_timeout_s`, le résultat ne dit plus simplement « Timeout » : il liste les étapes terminées avec leur durée en millisecondes, puis l'étape en cours au moment de la coupure avec le temps qu'elle avait déjà consommé. Cela permet d'identifier rapidement quel segment a débordé sans relancer la suite manuellement.

Exemple d'affichage au journal : `testeur: délai dépassé (420 s) — install 6 s, lint 28 s, …, check:build coupé après 190 s`.

Chaque `EtapeTest` porte un champ `duree_ms` renseigné pendant l'exécution.


#### Refus du lanceur par Smart App Control (ticket-1083)

Quand Smart App Control refuse le lanceur `python.exe` d'un `.venv`, même après la réparation du venv (ticket-948), `test_runner.py` pose `refus_du_poste=True` sur le résultat de test. Cette condition est distincte d'une commande introuvable (ticket-157) : c'est le poste qui refuse, pas le code qui manque une dépendance.

Le pipeline reconnaît cette situation via `refuse_par_sac`, qui vérifie le motif de refus (code d'erreur Windows 4551 et `.venv` dans le chemin). Quand ce refus est détecté et que l'étape s'est déclarée non démarrée (`demarree=False`), le run se termine immédiatement en `blocked` sans appel au codeur.

Le module `arret_poste.py` contient `finish_environment_refused`, qui :
1. Met le ticket en `blocked`
2. Crée un commit non approuvé avec message de travail
3. Émet les événements `ERROR` et `PIPELINE_DONE` avec raison `test_environment_refused`
4. Journalise : `testeur: lanceur refusé par Smart App Control sur l'étape \`<commande>\` (poste, pas le code)`

En mode `reprise` (relance après correction), le refus rend `False` au lieu de terminer le run : seule la première exécution du testeur le termine.

### Audit de sécurité

L'agent sécurité audite le diff avant la revue. Selon ADR-039, une réponse JSON invalide bloque toujours le run — aucun repli n'est possible pour le jugement de sécurité.

**Robustesse en cas de réponse invalide** (ticket-436) :

Quand le modèle rend un JSON non-valide du premier coup, l'IDE lui redemande une seule fois avec une consigne explicite : « Ta réponse précédente n'était pas un JSON valide ; réponds uniquement par l'objet JSON demandé. »

- Si la deuxième réponse est valide → elle fait foi, l'audit rend son verdict (PASS ou BLOCK)
- Si les deux réponses sont invalides → audit BLOCK avec motif indiquant deux réponses illisibles
- Exception du provider (timeout, erreur réseau) → pas de seconde tentative ; ADR-046 gère le fallback

Journal : `security_auditor_invalid_json` enregistre le numéro de tentative (1 ou 2) pour chaque réponse invalide.


L'agent de sécurité (`securite`) analyse le diff de chaque run pour détecter des failles OWASP — injections SQL, path traversal, SSRF, authentification — avant le reviewer.

#### Outils de relecture

Comme le reviewer, l'agent a accès aux outils de relecture du projet (`Read`, `Glob`, `Grep`) et est borné au projet (ADR-031). Il n'a ni `Write`, `Edit` ni `Bash` : il observe sans modifier.

#### Lecture du code hors diff

Avant de bloquer un run sur une faille qui passerait par du code absent du diff — par exemple une URL arrivant à une fonction `request()` sans garde —, l'audit lit ce code pour vérifier si les protections existent déjà. Si l'audit ne trouve pas la garde soupçonnée manquante, il la cite dans son verdict ou confirme son absence.

Cela réduit les faux positifs : un nouveau flux HTTP vers une fonction qui refuse déjà les IP privées n'est pas une faille (ticket-485).

#### Verrous de dépendances

Les fichiers de verrous (`uv.lock`, `package-lock.json`, `pnpm-lock.yaml`, `poetry.lock`, `Cargo.lock`) enregistrent précisément les versions des dépendances. Une montée de version déplace les lignes voisines, et des paquets déjà présents dans la base apparaissent dans le contexte du diff sans être nouveaux.

Un paquet d'un verrou n'est nouveau que si ses lignes `name` et `version` sont des lignes ajoutées (`+`). Un nom de paquet que l'audit ne connaît pas n'est pas, à lui seul, une attaque de la chaîne d'approvisionnement : sans ligne ajoutée, il vaut `"introduced": false`. La règle générale « en cas de doute, `"introduced": true` » ne s'applique pas à ce cas (ticket-1128).

#### Verdict fermé

En cas d'erreur du provider ou réponse illisible, le run s'arrête sur BLOCK. C'est une règle de sécurité (ADR-039) : un doute = arrêt.

#### Limitation du diff aux fichiers entiers

Avant le ticket-1115, l'audit de sécurité et le validateur recevaient un diff coupé à 120 000 caractères sans indication des fichiers manquants. L'auditeur rendait alors `PASS` sans savoir qu'il n'avait vu qu'une partie du code.

Le service `diff_borne.py` expose `borner_le_diff(diff, 120_000)`, appelé par l'audit et le validateur. Il garde les sections entières du diff (`diff --git …`) qu'on peut y ranger, puis termine par une ligne `[diff tronqué : N fichiers non montrés : a.py, b.py, …]` nommant chaque fichier omis. Texte sans en-têtes (prose du codeur seule), il est coupé au budget avec `[texte tronqué : … caractères]`.

L'auditeur est prié de lire tous les fichiers nommés dans la ligne `[diff tronqué …]` avec ses outils (Read, Glob, Grep) avant un `PASS`.

Depuis le ticket-1132, une garantie renforcée s'applique. Si le premier appel avec outils épuise son budget et retombe sur un appel sans outils, ce second appel juge sur le diff seul. S'il rend `PASS` mais que le diff dépasse le budget (fichiers coupés), le verdict bascule à `BLOCK` : un audit sans outil sur un diff incomplet n'a rien approuvé. Le motif indique le nombre de fichiers non lus.

#### Budget et repli sur le diff seul

Depuis le ticket-495, l'audit de sécurité dispose d'un budget propre, `LLM_MAX_TURNS_SECURITE` (défaut 30 tours), distinct du plafond global. Le prompt annonce ce budget au modèle : « Tu disposes d'au plus N lectures. Lis d'abord ce qui peut changer un BLOCK en PASS ; garde le dernier tour pour ton verdict. »

Si l'appel avec outils épuise le budget avant de rendre un verdict, `SecurityAuditorService` retombe sur un **second appel sans outil**, sur le diff seul — la stratégie d'avant le ticket-485. Un événement `security_audit_fallback` le signale. Si ce second appel échoue, le verdict reste `BLOCK` (ADR-039).

Cette approche empêche un gros diff de bloquer la file sur une limite de tours : l'audit conclut avec ce qu'il a lu, ou revient à sa forme minimale.


#### Quota épuisé pendant l'audit

Quand une exception de quota épuisé est levée pendant l'audit de sécurité, celle-ci n'est pas convertie en verdict fermé (`BLOCK`, ADR-039), mais remontée comme arrêt de quota : le run s'arrête, le ticket est remis en `todo`, et la file s'interrompt pour reprendre ultérieurement (ticket-498, ticket-505). Le même traitement s'applique au validateur.

#### Validation par schéma JSON

L'audit retourne son verdict validé par un schéma JSON (draft-07, ADR-061). Le fournisseur reçoit `schema=SECURITY_SCHEMA`, et l'audit lit directement `result.structured` sans passer par `extract_json`. Une sortie structurée absente ou sans champ `verdict` requis provoque un refus fermé.

### Résultats des tests et extraction d'erreurs (ticket-393)

Quand les tests échouent, `test_runner.py` extrait :

- **Résumé** : la ligne officielle de pytest/vitest (ex : `1 failed, 455 passed in 12s`)
- **Détails** (`failure_details` dans `TestResult`) : synthèse courte et bloc de défaillances, tronqués à 8 000 caractères

Le prompt du codeur (tour suivant) reçoit `failure_details`, remplaçant une liste brute. Le journal n'affiche que le résumé. Cela concentre l'attention sur le test échoué même quand des centaines passent.


#### Distinction panne d'environnement vs test en échec (ticket-496)

Quand une étape de test échoue, le système distingue maintenant une **panne d'environnement** (outil introuvable) d'un **test réellement en échec** (code du projet en cause).

Le module `outil_introuvable.py` reconnaît dans la sortie d'une étape les erreurs suivantes comme des pannes d'environnement :

- Commande shell non trouvée : `ERR_PNPM_RECURSIVE_EXEC_FIRST_FAIL` avec `Command "<x>" not found`, ou messages `sh: <x>: command not found` / `<x>: not found` / `'<x>' is not recognized as an internal or external command`
- Module Node absent ou lien périmé : `Cannot find module '…/node_modules/…'` quand le chemin cité est sous `node_modules`, n'existe pas ou pointe hors du dossier du projet (exemple : liens cassés après un renommage)

Un `Cannot find module` sur un fichier du projet lui-même (hors `node_modules`) reste un test en échec : le code en est responsable.

Une étape reconnue comme panne d'environnement produit un `TestResult` avec `demarree=False` et un message : « panne d'environnement, outil `<x>` introuvable, réinstaller les dépendances du projet ». Ce n'est pas un test rouge : le codeur n'y peut rien, et le lancement du run s'arrête sans approuver le ticket.

Pour les outils Python (`pytest`, `mypy`, `ruff`, `xdist`), le script `verifier.py` reconnaît le motif `No module named pytest` dans la sortie d'erreur (ticket-1127). Quand il le détecte, il préfixe l'extrait d'erreur avec « Outil introuvable : pytest n'est pas installé dans l'environnement. Ce n'est pas un échec de tests, aucune correction du code ne le lèvera : l'environnement est à resynchroniser (`uv sync --extra dev`). » Cela clarifie au codeur que le problème est l'environnement, non son diff.

### Validation et fichiers cités (ticket-316)

Le validateur vérifie chaque critère d'acceptation du ticket. Un critère peut être 
satisfait par du code préexistant — par exemple, un test nommé dans le critère existe 
depuis un ticket précédent, et n'apparaît donc pas dans le diff du run en cours.

Pour éviter que le validateur ne refuse un critère simplement parce que le code n'est 
pas visible dans le diff, le pipeline extrait tous les chemins de fichiers cités dans 
les critères (chemins entre backticks, noms de fichiers de test) et joint leur contenu 
actuel au message du validateur, dans une section distincte du diff. Cette section :

- Borne la taille totale pour limiter le contexte ;
- Signale tout fichier cité mais absent du dépôt ;
- Permet au validateur de juger des critères sur code préexistant.

Le prompt du validateur (`agents/prompts/validateur.md`) l'instruit sur cette section 
et sur le fait qu'un critère satisfait par du code visible dedans ne doit pas être refusé.

Les fichiers cités dans les critères d'acceptation (entre backticks) sont trouvés et joints au validateur pour qu'il puisse vérifier le travail. Pour un projet déclaré `git_root: ancestor` (comme ide-core), la recherche s'étend au dépôt git qui contient le projet, pas seulement à son dossier (ticket-448). Les garde-fous restent en place : aucun chemin absolu, aucun fichier hors de la racine du dépôt. Les textes entre backticks qui contiennent une espace (p. ex. `git ls-files CLAUDE.md`) sont ignorés, ce qui évite de confondre des commandes avec des noms de fichiers.

#### Dossiers cités dans les critères (ticket-509)

Un critère peut désormais citer un dossier entre backticks. Quand le dossier existe, le validateur joint une liste avec les noms de ses fichiers (premier niveau, sans récursion). La liste est bornée en nombre d'entrées et compte dans le plafond global des fichiers joints.

Un dossier cité avec ou sans slash final (`design/maquette` ou `design/maquette/`) est traité identiquement. Un dossier absent est marqué comme absent dans le rapport de validation.

Dans les journaux de pipeline, l'entrée est marquée comme dossier : « `design/maquette/` (dossier, 9 fichiers) ». Cela permet de vérifier des critères du type « la maquette existe dans `design/maquette/` » sans nommer un fichier spécifique.

#### Validation par schéma JSON

Le validateur retourne son jugement validé par un schéma JSON (draft-07, ADR-061). Le fournisseur reçoit `schema=VALIDATOR_SCHEMA`, et le validateur lit directement `result.structured` sans passer par `extract_json`. Une sortie structurée absente ou sans champ `criteria` requis provoque un refus fermé.

#### Rejeu du validateur sur contradiction (ticket-1102)

Quand la sortie structurée du validateur se contredit, l'IDE lui repose la question une seule fois, pour qu'un tour de revue ne soit pas brûlé par une réponse mal remplie. Deux formes de contradiction sont détectées sans interprétation du fond :

- un critère envoyé qui ne revient pas jugé (`note: "non jugé par le validateur"`) alors que d'autres critères sont jugés ;
- un critère `passed: false` dont la note commence par un mot d'accord fermé (`satisfait`, `conforme`, `vérifié`, `respecté`, `ok`).

La détection vit dans un module séparé (`services/verdicts/validator_contradiction.py`), fonction pure. Le texte ne donne jamais un verdict : la contradiction ne déclenche qu'une seconde question au provider, suivi du même chemin de lecture. La deuxième réponse est définitive — contradictoire à son tour, elle refuse sans troisième appel (ADR-098, ADR-061). Une ligne du journal du run indique les critères rejugés.

#### Sections brutes des verrous (ticket-1126)

Le diff résumé (`diff_depuis_base`) remplace chaque verrou par une ligne de synthèse (`<chemin>: lockfile modified, N lines added, M deleted`, ticket-272). Mais le validateur doit pouvoir vérifier les versions réelles d'une dépendance qu'un critère cite — par exemple, « le diff de `frontend/package-lock.json` porte `ws` au-delà de 8.22.2 ».

Le pipeline extrait donc les sections brutes des verrous dans une chaîne distincte (`run.diff_verrous`), jointe au validateur avant le diff résumé. Quand le validateur juge un critère citant un verrou, il lit les lignes réelles du fichier, non le résumé. Cette extraction est tentée après chaque tour du codeur (`_capture_diff`), mais une lecture ratée ne bloque rien : le validateur juge alors sur le résumé, comme avant.

### Feedback du reviewer au codeur (ticket-474, ADR-009)

Après chaque passe du reviewer, le retour au codeur comprend le verdict et une raison détaillée.

**Extraction de la raison** : Le reviewer énonce son verdict seul sur sa ligne (ADR-009 — APPROVED, CHANGES_REQUESTED, etc.). La raison est le texte qui suit cette ligne ; s'il n'y a rien, la raison reste vide.

**Limitation de longueur** : Le retour stocké en `run.review_feedback` est limité à 4 000 caractères (augmenté depuis 500 en ticket-474 pour capturer les objections complètes). Au-delà, le texte est suffixé par « [...] tronqué ».

**Affichage dans le journal** : La ligne du pipeline affiche la première ligne non vide de la raison, pas le verdict seul. Cela permet au codeur de voir d'un coup d'œil la substance de l'objection — « interface manque un bouton » plutôt que juste « CHANGES_REQUESTED ».

### Détection de travail existant et optimisation du démarrage (ticket-497)

Quand un run reprend un ticket (redémarrage après interruption, quota épuisé ou autre raison), le pipeline détecte si la branche porte déjà des commits au-delà de son point de départ (`_fork_point`). Si c'est le cas, il optimise le démarrage avant de relancer le codeur :

**Avec testeur actif** : Le pipeline lance d'abord le testeur sur l'arbre existant.
- **Tests verts** : Saut du premier tour du codeur, enchaînement direct vers l'audit de sécurité, la revue et la validation — comme après un tour de codeur normal.
- **Tests rouges, panne d'environnement ou délai dépassé** : Reprise du déroulé habituel (codeur en premier), avec les résultats du test dans son prompt.

**Sans testeur** : Reprise du déroulé habituel (codeur en premier).

Un refus de la revue ou du validateur renvoie au codeur comme d'habitude : cette optimisation n'affecte que le choix de la première étape.

L'événement `run_resumed_from_existing_work` (ticket, commits repris, verdict des tests) est émis et tracé dans `pipeline-log.md`.

### Vérification des identifiants de tickets en double (ticket-526)

Après chaque tour de production (codeur ou architecte) et avant les tests, le pipeline appelle `verifier_tickets()` pour vérifier l'intégrité des tickets du projet :
- Aucun identifiant n'est dupliqué
- Les statuts de frontmatter (todo, in-progress, done, etc.) correspondent aux dossiers
- Les valeurs de frontmatter sont valides

Si un problème est détecté (doublon, statut incohérent, frontmatter invalide) :
- Le tour est renvoyé au producteur sans progression dans le pipeline
- Le contexte affiche la liste des problèmes (comme des tests échoués)
- Une ligne de journal `[ticket-XXX] tickets: <n> problème(s) — <détail court>` s'écrit dans `pipeline-log.md`

Le producteur corrige les fiches (fusion de doublons, suppression des fiches remplacées) et relance le tour. Cette vérification porte uniquement sur le diff du run, pas sur l'historique du projet : un ancien doublon hors du diff courant ne bloque pas.

## Protection des fichiers sensibles et validation pré-run

Certains fichiers sont critiques pour le fonctionnement de l'IDE et ne peuvent jamais être modifiés par les agents : `CLAUDE.md`, `agents.json`, `.claude/`, `.github/workflows/`, `.git/` (et `CLAUDE.local.md`).

### Validation pré-run des critères impossibles

Avant le premier tour, l'orchestrateur vérifie qu'aucun critère d'acceptation ne demande une modification impossible.

Un critère qui cite un fichier protégé (entre backticks) **avec un verbe d'écriture** (modifier, ajouter, créer, supprimer, contient, etc.) déclenche un blocage. Le run s'arrête en statut `blocked` avant d'appeler le codeur, avec le message : « le critère N demande d'écrire `<chemin>`, que le pipeline refuse aux agents : à faire à la main ».

En revanche, un critère qui cite un fichier protégé uniquement en lecture (« d'après `CLAUDE.md` ») ne bloque pas le run.

### Propagation des refus du garde-fou

Pendant un tour, si le garde-fou refuse une écriture sur un fichier protégé, le refus est collecté (chemin + raison) et transmis au reviewer et au validateur avec le diff, sous le titre « Écritures refusées par le garde-fou pendant ce tour ».

Cela permet aux deux rôles de reconnaître une tentative que le pipeline interdit et de ne pas redemander sa correction.

### Script de vérification et modifications de configuration (ticket-490)

Le script désigné par `test_command` — par exemple `../scripts/verifier.py` sur
ide-core — est identifié au démarrage du run et protégé contre l'écriture. Le
hook `PreToolUse` refuse toute modification avec un message explicite. Si
`test_command` ne nomme qu'une commande (`npm test`, `uv run pytest`), aucune
protection supplémentaire n'est activée.

Un diff qui modifie la configuration des tests — `conftest.py`, les sections
`[tool.pytest*]` ou `[tool.mypy]` de `pyproject.toml`, `vitest.config.*`,
`eslint.config.*`, `tsconfig*.json`, ou la clé `scripts` de `package.json` —
est signalé au reviewer au début de son message, avec une ligne dans
`pipeline-log.md`. Le reviewer doit vérifier que la modification ne rend pas la
vérification plus faible.

**Ce qui n'est pas fait** : le commit n'est jamais refusé même si la
vérification s'affaiblit — c'est le rôle du reviewer et du validateur.

### Écriture refusée dans les chemins protégés

Les agents ne peuvent pas modifier certains fichiers système de l'IDE :

- Workflows GitHub : `.github/workflows/`
- Configuration Claude Code : `.claude/` (`settings*.json`, `skills/`, `commands/`, `agents/`)
- Historique git : `.git/`
- Registre des agents : `agents.json` (ADR-027, ticket-240)
- Règles du projet : `CLAUDE.md`, `CLAUDE.local.md`

Cette protection est implémentée dans `chemins_proteges.py`. Un ticket dont le livrable vit dans ces chemins se fait **à la main** : lancé dans le pipeline, il tourne trois tours sur un diff vide et se bloque. Le ticket peut porter la partie autorisée (tests, code métier) et indiquer que le reste est manuel.

Une phrase du type « Ce ticket autorise la modification de `CLAUDE.md` » n'ouvre pas le garde-fou. La règle d'autorisation des modifications reste : seul un ticket explicite et autorisé peut proposer un changement, pas une phrase dans l'objectif.

## Synchronisation de la base au démarrage

Au début de chaque run, avant la création de la branche, si un espace git et une branche de base sont connus et que l'arbre se trouve sur la base, l'orchestrateur appelle `sync_base_depuis_distant(base_branch)` (ticket-406). Cette fonction met les lignes de journal non commitées de côté, avance la base par `merge --ff-only` depuis le distant, puis réécrit les lignes à la suite.

Un réalignement refusé — base locale divergente, autre fichier modifié, fetch impossible — n'empêche pas le run de partir. Le refus est journalisé (« base non réalignée — <raison> »), identiquement au réalignement entre deux tickets d'une file.

Aucune tentative de synchronisation n'est faite si l'espace git ou la branche de base est inconnu.

## Gestion des limites de session

Quand l'abonnement Claude atteint sa limite horaire, le CLI répond : « You've hit your session limit · resets <heure> ». Avant, le pipeline traitait cette erreur comme toute exception : le ticket passait en `blocked`, bloquant le projet.

Depuis le ticket-388, une erreur de limite de session provoque :
1. Le ticket en cours repasse en `todo` (son travail reste commité comme non approuvé)
2. La file s'arrête **avant** le ticket suivant
3. Un événement est émis portant `session_limit` comme raison et l'heure de reprise
4. Un log dans `memory/pipeline-log.md` : `[<projet>] file interrompue : limite de session (reprise : <heure>)`

Contrairement à `blocked`, `todo` ne bloque pas le projet. La file peut reprendre après l'heure indiquée. Aucun ticket n'est abîmé.


## Gestion du quota d'abonnement (ticket-498)

Quand l'appel d'un agent échoue parce que le quota d'abonnement Claude est épuisé, l'orchestrateur le reconnaît et l'enregistre distinctement d'un autre `ProcessError`.

### Reconnaissance de l'épuisement

L'orchestrateur reconnaît un épuisement du quota si :
- Le `QuotaSnapshot` récent indique le statut `rejected`, ou
- Le message d'erreur de l'appel contient un terme indiquant une limite d'usage (`usage limit`, `rate limit`, `allowance`), ou
- C'est un `ProcessError` à `stderr` vide alors que le dernier snapshot indiquait `allowed_warning`.

### Arrêt et reprise

Lors de l'épuisement du quota :
- La ligne du journal enregistre « quota épuisé — reprise vers <HH:MM UTC> » (heure lue depuis le snapshot si disponible, sinon « heure inconnue »)
- Le ticket revient en `todo` sur sa branche, avec son travail déjà commité (en cohérence avec ADR-037)
- La file s'arrête immédiatement avec le message « file interrompue : quota épuisé »

Tout autre `ProcessError` (crash du SDK, erreur réseau, etc.) conserve le traitement standard : propagation de l'erreur et passage du ticket en état d'échec.

### Hors scope

Ce mécanisme ne relance pas la file automatiquement quand le quota se rétablit, et ne change pas les seuils du mode autonome (ADR-020).

## Préparation du checkout avant orchestration (ticket-1048)

Avant le démarrage d'un run, deux garde-fous s'appliquent aux projets sans worktree.

**Refus du checkout étranger**

Une validation précoce refuse un run (`422 Unprocessable Entity`) si le checkout est sur une branche qui n'est ni la base du projet ni celle d'un ticket existant (`ticket-NNN-*`). Le message nomme la branche actuelle et invite à revenir à la base ou à utiliser un worktree manuel.

Cas d'usage : une autre session a laissé le checkout sur sa propre branche (une branche de fiches, par exemple). Un run lancé là bifurquerait de ce travail et lirait un `agents.json` plus vieux que la base : il est refusé. Le checkout resté sur la branche d'un ticket du projet, après un run interrompu, n'est pas refusé : la reprise du ticket en a besoin.

**Réalignement de la base distante**

Avant de figer la politique du run, le réalignement (`realigner_avant_construction()`) synchronise la base locale avec le distant. Cela garantit que tout changement arrivé par la base distante — notamment un nouveau `base_branch` ou une autre configuration — s'applique au run. Sans ce réalignement, un run lancé sur un arbre décalé lirait une politique périmée.

## Réalignement automatique du workspace avant un run (ticket-457)

Avant le lancement du pipeline, l'orchestrateur prépare l'arbre de travail si l'une des conditions est remplie :
- L'arbre n'est pas sur la branche de base du projet, OU
- Seul `memory/pipeline-log.md` porte des modifications non commitees

**Procédure** :
1. Sauvegarder les lignes non commitees du journal de pipeline
2. Revenir à la branche de base (reset hard)
3. Réaligner la branche locale sur le distant (`git pull --ff-only`)
4. Réappliquer les lignes sauvegardées du journal (union, sans doublon)

**Garanties** :
- Toute ligne du journal écrite précédemment reste présente une seule fois
- Tout autre fichier modifié bloque le départ du run — pas de nettoyage auto

**Contexte** : Après un run approuvé, la livraison en phase 2 (confiée au CIWatcher) écrit des lignes dans le journal *après* le commit de tenue de livres. Sans ce mécanisme, l'arbre resterait modifié, et le prochain run ne pourrait ni revenir à la base (arbre non propre) ni se réaligner (modifications bloquent le pull). Les tickets 378 et 406 ne couvraient que le cas où l'arbre était resté sur la branche de ticket — pas celui-ci.

### Reconnaissance des tickets bloqués livrés manuellement (ticket-482)

Quand un ticket passe en `blocked` après trois tours infructueux du pipeline, mais que sa PR est ensuite mergée manuellement (hors du pipeline), le ticket reste marqué `blocked` en tant que trace historique. Le réalignement de la base détecte ce cas et le range automatiquement en `done/`.

**Mécanique** :
- Au réalignement de la base (ticket-457) ou au départ d'une file
- Pour chaque ticket en `blocked/`
- Chercher une PR mergée dont la branche commence par `<ticket-id>-`
- Si elle existe :
  - Déplacer le ticket dans `done/`
  - Passer son `status` à `done`
  - Renseigner son `pr_number`
  - Inclure ce déplacement dans le commit de tenue de livres du run suivant
  - Journaliser : « ticket-N rangé en done : PR #M mergée »

Cas d'usage : un ticket bloqué après le pipeline, livré manuellement, est reconnu lors de la prochaine synchronisation sans intervention manuelle.

## Documentation par lot (ADR-035, ticket-292)

Après approbation, le pipeline met à jour la documentation technique et fonctionnelle 
du projet — pas d'office, mais par lot, pour économiser les appels LLM sur les petits 
changements.

Un ticket peut se déclarer `light: true` dans son frontmatter. Les conséquences :

- Le run approuvé **saute** les étapes de doc-technique et doc-fonctionnelle
- Le marqueur d'avancement n'est **pas** avancé — le prochain lot partira du même point
- Le ticket suivant, non-léger, documentera **tous** les tickets depuis ce marqueur, 
  tickets légers compris
- Sécurité et validateur **tournent normalement** — ce sont des portes qui échouent 
  fermées (ADR-039), jamais optimisées

Cas limite : une file qui se termine sur des tickets légers les laisse sans documentation 
jusqu'à l'appel suivant d'un agent de documentation (mode autonome, chat, nouveau run).

### Sélection des rôles actifs (ticket-534)

La `DocumentationService` n'appelle que les rôles de documentation déclarés **et** marqués actifs dans `agents.json` du projet. Un rôle absent d'`agents.json` ou déclaré `"active": false` n'est jamais appelé.

Conséquences :

- **Aucun rôle actif** → aucun fichier écrit, `memory/documentation.json` n'avance pas, aucun appel LLM.
- **Plusieurs rôles actifs** → tous sont appelés comme avant (ticket-292).

La sélection s'effectue dans `routers/orchestrator.py` (`_documenteur`), qui lit la configuration du projet sur son dossier réel.

### Contenu fourni aux agents de documentation

Le ticket-535 définit une règle : la documentation par lot se base sur le **code livré**, non sur des spéculations.

**Problème** : les agents recevaient le texte des tickets et la doc actuelle — pas le code. Cela produisait des erreurs : structures mal attribuées, versions inventées, features documentées sans code.

**Solution** : les agents reçoivent le **diff livré** du lot, ce qui les force à documenter la réalité du code.

Exemples d'erreurs ainsi empêchées :
- Groupes attribués au mauvais modèle → le diff montre lequel existe
- Versions de migrations inventées → le diff liste les vraies
- Features sans code → le diff refuse l'affirmation

Une ADR (ticket-535) formalise cette règle.

Le module `services/documentation/documentation_code.py` (ticket-540) produit ce contenu. Pour chaque ticket d'une file, il extrait :

- **Diff filtré** : les changements du ticket, en excluant `tickets/`, `memory/`, `agents.json`, `README.md`, `docs/` et en réduisant les lockfiles à une seule ligne. Le diff est prélevé depuis la racine du dépôt, même pour un projet situé sous `projects/` (les exclusions portent alors le chemin complet du projet). Un diff supérieur à 12 000 caractères par ticket est tronqué, avec un total de 60 000 caractères par lot ; la troncature nomme les fichiers non affichés.
- **Fichiers modifiés ou ajoutés** : le contenu des fichiers du diff, jusqu'à 8 000 caractères par fichier et 40 000 au total, trié par nombre de lignes changées décroissant. Un fichier trop long reste représenté par ses hunks.
- **Tickets sans diff** : ceux dont le diff filtré est vide ou introuvable figurent dans une liste séparée.

La fonction accepte une base explicite (commit ou branche) pour le diff. Ticket-1044 garantit que la base du diff vient toujours du run (`base_du_projet(politique)`), jamais d'un `main` local qui pourrait avoir des mois de retard — ce qui, avant le correctif, faisait entrer deux mois de dépôt dans le contexte des agents au lieu du diff du ticket.

### Protection de la configuration lors de la documentation (ticket-866)

La documentation réécrit la clé `description` d'`agents.json` pour enregistrer la description du produit. Deux protections garantissent l'arbre propre (ADR-018) : (1) une modification préexistante de l'interface pendant le run ne doit pas partir avec le commit de doc ; (2) `commit_all()` exclut normalement ce fichier de politique du run (ticket-296), donc la description stagée nommément pour la reprendre. Le mécanisme lit l'état de `agents.json` avant le lot et décide après coup si la description s'ajoute au commit ou se refuse.

### Restauration des fichiers en cas d'échec du lot (ticket-1141)

Si le lot de documentation lève une exception — dépassement de durée maximale, indisponibilité du fournisseur ou autre erreur — il peut avoir modifié des fichiers avant l'exception. Avant la livraison qui suivrait, `git rebase` refuserait l'arbre sale avec `« You have unstaged changes »`.

L'orchestrateur relève d'abord tous les fichiers suivis déjà modifiés avant le lot, puis relance le lot. Si le lot échoue, `restaurer_chemins` remet à leur état de `HEAD` uniquement les fichiers que le lot a modifiés. Les fichiers déjà modifiés avant le lot ne sont jamais remis : ils peuvent porter une modification de l'utilisateur.

L'événement `documentation_failed` porte le nombre de fichiers remis (`fichiers_remis`), servant à diagnostiquer le blocage. Si la restauration elle-même échoue, l'erreur est journalisée (`documentation_remise_echouee`) sans lever : l'arbre reste sale et la livraison s'arrête sans qu'un commit soit perdu.

## Livraison (ADR-029, ADR-030, ADR-051)

Après approbation du pipeline, la livraison s'enchaîne automatiquement — rebase 
sur la branche de base, ouverture de la PR, attente de CI si exigée, merge — 
jusqu'où le projet l'autorise. Cette séquence se scinde en deux phases (ADR-051) 
pour libérer le verrou dès l'ouverture de la PR et permettre au ticket suivant 
de commencer pendant l'attente de CI.

### Scission en deux phases

- **Phase 1** (`livrer_phase_1`) — s'exécute **dans le run du pipeline** : 
  rebase de la branche du ticket sur la base, push, ouverture de la PR. Retourne 
  le `pr_number`. Après succès, le verrou est libéré et le run peut terminer.
- **Phase 2** (`livrer_phase_2`) — s'exécute **après le run**, asynchrone via 
  `CIWatcher` : attente de CI si le projet l'exige, merge de la PR selon la 
  méthode déclarée. N'interfère jamais avec le ticket suivant.

Hors pipeline (appels directs depuis le chat ou l'interface), la méthode 
`livrer()` enchaîne les deux phases pour livrer entièrement en synchrone.

### Approbation et vérification du SHA du commit (ticket-492)

L'approbation lie le verdict du reviewer et du validateur à un commit précis (`approved_sha`). Avant le merge, deux vérifications garantissent que seul ce commit est livré.

**Phase 1 (avant push)** : les commits entre `approved_sha` et la tête doivent tous être des commits de rangement du pipeline (touchant uniquement `projects/<id>/tickets/**` et `memory/pipeline-log.md`). Tout autre commit met le run en `blocked`. Le SHA poussé est enregistré (`pushed_sha`).

**Phase 2 (au merge)** : `CIWatcher` vérifie que la tête de la PR est toujours `pushed_sha`. Un changement (rebase de la CI, push externe) met le ticket en `blocked`. Les rebases du pipeline lui-même mettent `pushed_sha` à jour.


#### Fallback sur git ls-remote pour les clones single-branch (ticket-517)

Lors du clonage d'un dépôt, si le refspec de `remote.origin.fetch` ne suit que la branche principale (ex : `+refs/heads/main:refs/remotes/origin/main`), les branches de ticket poussées ne créent pas de références `refs/remotes/origin/<branche>` en local.

Le CIWatcher vérifie que la PR à merger contient le commit réel qui a été poussé. Pour cela, `GitWorkspaceService.sha_distant()` retrouve le SHA de la branche distante :

1. Il tente d'abord `git rev-parse refs/remotes/origin/<branche>` (référence locale, rapide)
2. Si la référence n'existe pas, il bascule sur `git ls-remote origin refs/heads/<branche>` (appel réseau, fiable)
3. Si le distant est injoignable, il renvoie `None` et le merge reste fermé (ADR-039)

Lors du clonage, `git_clone.py` rétablit un refspec complet (`+refs/heads/*:refs/remotes/origin/*`) pour éviter ce problème. Un dépôt dont le refspec reste réduit est signalé dans les logs du backend avec son projet en cause.

#### Relecture avec fenêtre de grâce pour décalage GitHub (ticket-527)

Quand l'API GitHub signale une tête de PR différente du commit que le pipeline vient de pousser, il est possible que la lecture soit simplement en retard : GitHub n'a pas encore propagé le push au-delà de quelques secondes. Pour éviter de refuser prématurément une PR valide, le `CIWatcher` vérifie si la tête lue est un ancêtre du commit poussé.

- **Cas 1 : la tête lue est un ancêtre du commit poussé** — c'est un retard normal. Le contrôle relira la tête jusqu'à 5 fois sur une fenêtre courte (60 s par défaut, réglable). Si à la fin de la fenêtre la tête est devenue le commit poussé, aucun refus. Si elle est restée différente, le merge est refusé avec le même message qu'avant : la PR ne peut pas avancer si la tête ne correspond pas.
- **Cas 2 : la tête lue n'est pas un ancêtre du commit poussé** — quelqu'un a changé la cible. Le refus est immédiat, sans relecture.
- **Cas 3 : l'ascendance ne peut pas être vérifiée** (erreur du clone, repo corrompu) — par prudence, le contrôle relira quand même pendant la fenêtre, puis refusera si la vérification reste impossible.

Aucune relecture n'enchaîne un merge : elle retarde seulement le refus, et reste fermée (ADR-039) — une tête différente ne peut pas s'approuver.

### Garanties de la phase 2 (ticket-328)

La phase 2 opère en arrière-plan, sans intervention humaine jusqu'au verdict final.
Trois garanties assurent qu'elle rapporte toujours comment elle a terminé :

**Exception capturée, verdict émis** : si une erreur survient pendant la phase 2
(erreur réseau, GitHub API indisponible, permission insuffisante), l'exception
est capturée et un `ci_merge_done` est émis avec `merged: false`. L'`arret`
porte le message d'erreur, et le ticket passe en `blocked` (ADR-051 : sans relance).

**Timeout** : la phase 2 entière est bornée dans le temps (merge et attente CI
comprises) — pas d'espoir de catch-all. Si elle ne rend pas la main avant ce
délai, un `ci_merge_done` est émis avec un `arret` qui dit que le délai est dépassé.

**Arrêt du backend** : une tâche de phase 2 en cours au moment du shutdown ne
génère pas de faux `ci_merge_done` d'échec. Seules les tâches complètement
terminées émettent leur verdict. Une tâche annulée reste non rapportée jusqu'au
redémarrage.

### Branche de base configurable

Un projet peut déclarer sa propre branche de base dans `agents.json`, champ 
`"base_branch"`. Par défaut (champ absent), on utilise `settings.github_base_branch` 
défini par la variable d'environnement `GITHUB_BASE_BRANCH` (défaut : `develop`).

Cette branche de base affecte :
- Le **rebase** de la branche du ticket avant l'ouverture de la PR
- La **cible** de la PR ouverte (elle vise cette branche)
- L'**avancement de la ref de base** après merge — seul un ticket approuvé en fait 
  avancer la ref, que le ticket suivant forkera

### Synchronisation de la base avant livraison

Au moment du rebase, la branche de base est alignée sur le distant pour 
assurer que le rebase se fait sur l'état réel. Un `fetch` met à jour les 
références locales ; la branche locale de base avance jusqu'au commit distant 
(avance rapide seulement). 

Sans distant joignable, le rebase utilise la base locale. Si elle a divergé 
du distant hors d'une avance rapide, la livraison s'arrête avec cette raison 
et ne procède pas au rebase.

### Commit des artefacts de tenue de livres avant rebase

Avant de rebaser la branche du ticket, la livraison commite tous les artefacts 
restants (`memory/pipeline-log.md` et fichiers de tickets) via `commit_bookkeeping`. 
Le pipeline enregistre des durées et des étapes dans le journal après la 
documentation, et ces lignes doivent être commitées avant le rebase — sinon 
l'arbre reste sale et `git rebase` échoue avec « You have unstaged changes » 
(ticket-303).

Seul un fichier de code modifié — celui qu'un agent aurait omis de committer — 
fait échouer la livraison, avec un message d'erreur explicite.

### Gestion des conflits de rebase

Pendant le rebase du ticket sur la branche de base, les conflits sont traités selon
leur nature :

**Fichier ticket** (le statut du ticket dans `tickets/todo/`, `in-progress/`, etc.) :
En cas de conflit sur ce fichier — modifié/supprimé ou modifié/modifié — l'IDE le
résout automatiquement en faveur de la branche du ticket. Le fichier porte le bon
statut pour son propre run et ne doit pas être jugé par un agent. Cette résolution
n'est jamais relue.

**Autres fichiers** : tout conflit est annulé (`rebase --abort`) et remonté à
un agent (resolveur-conflit, ticket-282), qui le tente sous relecture (ADR-033).
Aucune résolution automatique en dehors du fichier ticket.

**Annulation robuste** : si `rebase --abort` gêne des **fichiers non suivis**
portant les noms d'artefacts Tessera (`memory/`, `tickets/`, etc.),
l'IDE les met de côté et réessaie. En dernier recours, l'arbre revient à la
pointe d'origine de la branche du ticket, **sans perdre ce qui était commité**.
Après l'échec, `.git/rebase-merge` n'existe plus : l'arbre est propre pour le
ticket suivant, même en mode file.

#### Résolution automatique pour fichiers d'ajout seul (ticket-418)

Deux fichiers où chaque run ne fait que ajouter des entrées ne bloquent plus une livraison sur conflit de rebase :

- **`memory/pipeline-log.md`** : le service de préparation de l'espace git (avant chaque run) configure `merge=union` pour ce fichier dans `.git/info/attributes` du dépôt du projet. Ce paramètre reste en `.git/`, jamais versionné (configuration locale propre à chaque clone, voir ADR-021). Le pilote d'union natif à git résout automatiquement les conflits par concaténation ligne à ligne.

- **`memory/documentation.json`** : si c'est le seul fichier en conflit lors du rebase, il est résolu mécaniquement en prenant l'union des listes d'identifiants de run (JSON parcouru et réécrit en mémoire), puis le rebase continue.

Si d'autres fichiers sont en conflit, c'est un scénario complexe : le rebase s'arrête, la branche reste intacte, et un agent tente la résolution de ces ambiguïtés intrinsèques, toujours relue avant approbation (voir ADR-033). Cette automatisation élimine les blocages sur des fichiers où l'ajout séquentiel de deux branches ne crée aucune ambiguïté.

#### Résolution mécanique pour schémas Prisma et migrations en collision (ticket-484)

Avant d'appeler le résolveur-conflit, deux cas d'ajouts strictement additifs sont résolus mécaniquement :

1. **Schéma Prisma (`.prisma`)** : quand aucun côté ne modifie un bloc existant mais ajoute seulement des blocs complets (`model`, `enum`, `type`), ils sont fusionnés dans l'ordre base puis ticket, en réparant l'accolade partagée pour un schéma valide sans marque de conflit.

2. **Migrations en collision** : après le rebase, si deux dossiers de `prisma/migrations/` portent le même préfixe numérique, celui du ticket est renommé au numéro libre suivant et journalisé. Cette détection s'adapte aux horodatages utilisés par certains projets à la place des numéros séquentiels.

Si le conflit modifie un bloc existant ou s'applique à un autre type de fichier, le résolveur-conflit est appelé normalement.

#### Appel du résolveur-conflit pour les conflits complexes

Quand l'auto-résolution échoue (fichiers modifiés des deux côtés, structures complexes), l'orchestrateur appelle le `resolveur-conflit` — un agent spécialisé en résolution de conflits (ADR-033) — **s'il est déclaré dans `agents.json` du projet**.

Si le résolveur n'est pas déclaré ou ne peut pas tenter, la ligne d'arrêt affiche : « résolveur non tenté : [raison] ». L'utilisateur peut alors ajouter le rôle dans `agents.json` et relancer le run.

### Union merge sur le journal du pipeline

Le fichier `memory/pipeline-log.md` enregistre toutes les étapes du pipeline. Quand plusieurs runs livrent leurs changements en parallèle, chacun y ajoute ses lignes de log. Git utilise la stratégie `merge=union` pour ce fichier : en cas de conflit, les deux versions sont fusionnées, et garder toutes les lignes est toujours correct car chaque run est indépendant (ADR-051).



Les runs lancés en parallèle ajoutent chacun leurs lignes au journal `memory/pipeline-log.md`. Plutôt que de traiter les conflits git, ce fichier utilise l'union merge (`.gitattributes`) : les deux versions y sont fusionnées. C'est la bonne résolution quand deux tickets indépendants enrichissent le même log — garder les deux lignes a du sens. `decisions.md` reste un fichier à résolution humaine : pas d'union merge.

Lors d'une file de tickets en parallèle, chaque run ajoute des lignes à `memory/pipeline-log.md`. Quand deux PRs se créent simultanément, leurs écritures peuvent conflictuer au merge.

L'attribut `.gitattributes merge=union` sur ce fichier demande à Git de combiner automatiquement les deux ensembles de lignes — la bonne résolution pour un journal qui ne fait que croître. Aucune intervention manuelle n'est requise pour ce fichier.

Le fichier `.gitattributes` du dépôt déclare cette stratégie pour `projects/ide-core/memory/pipeline-log.md`. Quand deux tickets livrés en parallèle (ADR-051) y ajoutent simultanément leurs lignes, git les fusionne en concaténant les deux versions — chaque contribution reste intacte. Les vrais conflits du journal (modifications discordantes du même bloc) demandent une résolution manuelle.

### Délai de grâce pour l'enregistrement des checks

GitHub n'enregistre pas les checks de CI instantanément après l'ouverture 
d'une PR. Une interrogation immédiate retournerait `none` (aucun check enregistré), 
qu'ADR-029 traite comme l'absence de CI — un verdict qui arrêterait la livraison.

Pour éviter cette fausse absence, `LivraisonService._attendre_la_ci` applique 
un **délai de grâce** de 120 secondes (`grace_ci_s`, injectable au constructeur) :

- **Pendant le délai** : `none` se traite comme `pending` → continue d'attendre
- **Après le délai** : `none` devient un verdict final → livraison s'arrête
- **État `failing`** : arrête immédiatement, même pendant le délai

Un projet sans CI configurée attend donc ces 120 secondes supplémentaires avant 
abandon. Une configuration permet de contourner cette vérification pour les 
projets qui souhaitent merger malgré l'absence de CI.


Avant de conclure `none` (aucun check enregistré), la livraison vérifie que le dépôt a effectivement des workflows déclarés (`GET /repos/{repo}/actions/workflows`).

- **Dépôt sans workflows** : après le délai de grâce `CI_GRACE_S` (défaut 300 s), le statut passe à achèvement (`none` = pas de CI à attendre).
- **Dépôt avec workflows** : même après le délai de grâce, le statut reste `pending` jusqu'à `attente_ci_max_s`. C'est le cas où GitHub est lent à enregistrer les checks.

Sur une erreur réseau pendant la phase 2 (`httpx.TransportError`, dont `ReadTimeout`), le CIWatcher relit l'état de la PR avant d'abandonner. Si la PR est déjà mergée (`merged=True`), le run est marqué réussi avec un journal « mergée malgré une erreur réseau ». Tout message d'erreur inclut le type de l'exception, même si son contenu est vide (ticket-405).

### Arrêt sur permissions insuffisantes pour la CI

Quand le jeton GitHub ne peut pas accéder aux check-runs du dépôt (réponse HTTP 403 ou 404 sur l'endpoint `check-runs`), la livraison s'arrête immédiatement avec un message qui nomme les permissions manquantes, au lieu d'attendre le délai complet de CI.

`_get_ci_status` (github_service.py) rend l'état `"unreadable"` dans ce cas. `_attendre_la_ci` le reconnaît et l'arrête aussitôt, sans délai. La PR reste ouverte (ADR-030 : aucun merge sans CI lue). Une fois les permissions ajoutées au jeton, l'agent peut relancer le run.

`CIWatcher` applique la même logique quand il surveille le statut après l'ouverture de la PR.

### Méthode de merge configurable

Une PR de ticket est mergée selon la méthode déclarée dans `agents.json` du 
projet, champ `merge_method` (`squash`, `merge`, `rebase`). **Absent ou inconnu :
`squash`** — une PR est condensée en un seul commit.

En squash, le titre du commit reprend celui de la PR (conforme au format
Conventional Commits depuis le ticket-259) suivi du numéro `(#N)` — par exemple,
`feat: ticket-007 — Ajouter un endpoint (#42)`.

### Suivi après l'ouverture de la PR

Dès qu'une PR est ouverte, elle se voit assigner un `pr_number`. Celui-ci est écrit
dans le fichier du ticket et commité **avant** le merge de la PR, garantissant que
le `pr_number` remonte à la branche de base lors du merge. Aucun suivi n'est écrit
après le merge : la branche du ticket ne reçoit pas de commit une fois fusionnée.

#### Détection des PR non fusionables

Le CIWatcher lit le statut `mergeable_state` de la PR pendant l'attente de CI. Si ce statut devient `dirty` (la PR a un conflit avec la base), la surveillance s'arrête immédiatement avec une ligne d'arrêt dans `memory/pipeline-log.md`. Le ticket passe en échec, et les dépendants qui l'attendent le reçoivent aussi en échec (ticket-452).

#### Récupération d'une PR créée malgré une erreur réseau (ticket-455)

Quand l'appel d'ouverture de la PR échoue avec une erreur de transport (`httpx.TransportError`, notamment `ReadTimeout`), Tessera ne connaît pas le numéro de la PR créée — la livraison s'arrête sans pouvoir la confier au CIWatcher.

Pour récupérer cette PR orpheline, la phase 1 cherche une PR ouverte dont la branche de tête est celle du run courant (`GET /pulls?head=<owner>:<branche>&state=open`). Si elle existe, elle est traitée comme une `LivraisonInterrompue` avec `pr_orpheline=True` : elle passe au CIWatcher pour le suivi du statut CI. Si la recherche elle-même échoue ou qu'aucune PR n'est trouvée, l'arrêt d'origine est conservé sans nouvelle erreur.

Le ticket-788 étend ce mécanisme aux erreurs serveur GitHub (réponses 5xx). Quand l'ouverture de PR échoue, le système cherche d'abord une PR déjà ouverte malgré l'erreur, avec des délais croissants de 2 et 5 secondes, avant de retenter l'ouverture une fois. Les délais sont définis dans `_DELAIS_RECHERCHE_S`.

#### Retry automatique pour les indisponibilités GitHub

Lors de la lecture du statut CI ou du merge d'une PR, une indisponibilité passagère de GitHub (502 Bad Gateway, 503 Service Unavailable, 504 Gateway Timeout) n'arrête plus le run. Le CIWatcher réessaye jusqu'à trois fois avec une attente croissante (1 s, 2 s, 4 s) avant abandon définitif. Les erreurs 4xx (403 Forbidden, 404 Not Found…) ne déclenchent pas de retry — elles reflètent une vraie permission manquante ou une ressource disparue (ticket-461).

### Attente du statut mergeable avant le merge

Avant d'appeler l'endpoint de merge, `GitHubService` vérifie que la PR est 
fusionnable. GitHub calcule le statut `mergeable` de manière asynchrone peu après 
l'ouverture d'une PR — ce champ peut valoir `null` pendant quelques secondes.

Le processus :

- `GitHubService` lit la PR. Tant que `mergeable` vaut `null`, il attend et 
  relit, avec un délai maximum (60 secondes par défaut) pour éviter une 
  boucle infinie
- Si `mergeable` passe à `true`, le merge procède normalement
- Si `mergeable` devient `false`, la livraison s'arrête avec un `arret` explicite,
  sans appeler l'endpoint de merge
- Un statut HTTP 405 (`Method Not Allowed`) au merge — cas résiduel après l'attente 
  — est retenté une fois, puis remonté en `arret` si l'erreur persiste

Cette attente élimine les fausses erreurs 405 quand une PR est ouverte sur un 
projet avec `merge_without_ci: true`, qui merge immédiatement après approbation 
du pipeline, avant que GitHub n'ait eu le temps de calculer la fusibilité.


### Mise à jour de la base distante après merge en file

Quand la livraison opère en **mode file** (`queue`) sur un projet avec
`autonomy: merge`, le ticket suivant doit partir d'une base à jour. Après qu'une
livraison a mergé sa PR :

- Un `fetch` met à jour les références locales depuis le serveur
- La branche locale de base avance jusqu'au commit distant (avance rapide seulement)
- `_base_ref` est repositionné sur ce nouveau commit

Le ticket suivant forkera depuis ce commit, non depuis la branche du ticket
précédent. Un rebase n'aura donc pas de conflit factice avec le squash du ticket
précédent, déjà fusionné sur la branche de base distante.

**Cas non mergés** (ticket-302) : Si la PR du ticket n'a pas mergé — erreur CI,
conflits, ou autre raison — le ticket suivant part de la base distante, pas du
ticket précédent. Cela prévient qu'un ticket approuvé mais non mergé n'empoisonne
le ticket suivant.

Un ticket suivant qui déclare son prédécesseur dans `depends_on` arrête la
file. Le `arret` nomme la PR restée ouverte ; le ticket refusera d'avancer
tant qu'elle n'aura pas mergé.

**Divergence** : Si la branche locale et distante divergent hors d'une avance
rapide, la branche n'est pas réécrite ; la raison s'ajoute à `Livraison.arret`.

### Réalignement de la base locale après merge du CIWatcher (ticket-420)

Après qu'un run autonome soit mergé par le `CIWatcher` (`services/livraison/ci_watcher.py`), la base locale doit être réalignée sur la base distante pour que les services du projet servent le code à jour.

**Condition** : le réalignement ne s'effectue que si :
- Aucun run n'occupe actuellement le projet (`RUN_REGISTRY.projet_occupe()` retourne faux)
- L'arbre local est sur la branche de base configurée
- Les seules modifications locales portent sur `memory/pipeline-log.md`

**Procédure** :
1. Extraire les lignes du journal non encore commitées
2. `git checkout -- memory/pipeline-log.md` pour nettoyer le journal
3. `git pull --ff-only` pour aligner l'arbre sur le distant
4. Réécrire les lignes du journal qui n'y sont pas déjà présentes

**Cas d'erreur** : tout échec du réalignement (autre branche, autre fichier modifié, pull impossible, dépôt sur une autre branche) est journalisé avec raison (`realignement_ignore`) mais n'affecte pas l'état du run — `merged` reste vrai. Aucun fichier n'est modifié en cas d'erreur.

### État du dépôt après livraison (ticket-378)

Après la livraison d'un run, le dépôt local finit dans un état garanti :

- **Arbre propre** : aucune modification et aucun fichier non-tracké ; `git status --porcelain --untracked-files=no` est vide.
- **Retour à la branche de base** : la copie de travail est revenue sur la branche de base du projet (défaut : `develop`) ; aucun commit n'a été ajouté à cette branche pendant la livraison.
- **Logs dans le commit** : les lignes de livraison figurent dans le dernier commit de la branche du ticket (celui utilisé pour la PR), pas dans des commits orphelins de suivi.

Cela permet d'enchaîner plusieurs runs sans accumulation d'état en attente de nettoyage manuel.



#### Gestion des fichiers non suivis après livraison (ticket-480)

Après le merge d'une PR, le workspace se réaligne sur la branche de base. Deux cas spéciaux évitent les blocages :

- **`memory/pipeline-log.md` non suivi localement mais présent distamment** : ses lignes locales sont mises de côté avant pull, puis réintégrées en union. Le pull passe sans refus.
- **Fichiers non suivis et non ignorés laissés par le run** : listés au journal du pipeline, sans être supprimés.

Résultat : `git pull` ne refuse jamais, et le workspace est propre pour le ticket suivant.

Le ticket-789 améliore cet invariant en gérant les lignes écrites par le CIWatcher après le retour sur la base. Quand le journal du pipeline est suivi par git et que CIWatcher ajoute une ligne en arrière-plan, celle-ci est mise en attente dans un fichier hors du dépôt (nommé `tessera-pipeline-log-attente` dans le répertoire git commun) plutôt que d'être ajoutée directement au checkout. Le run suivant reprend ces lignes et les réécrit dans son journal avant de committer.

### Finalisation de tous les runs et journalisation des défaillances (tickets-377, 390)

Après ticket-378, les tickets-377 et 390 étendent le nettoyage et la journalisation à tous les runs.

Quand une file ou un run s'arrête sur une exception, une ligne `[<projet>] file interrompue : <erreur>` est écrite dans `memory/pipeline-log.md` du projet pour le rendre visible dans l'IDE (ticket-377).

À la fin de tout run — qu'il aboutisse à une livraison, qu'il échoue en cours ou en fin de file — deux étapes finales sont franchies (ticket-390) :
1. `commit_bookkeeping()` — le journal du pipeline, les coûts et autres fichiers de suivi sont committés
2. `retourner_sur_base(base_branch)` — l'arbre revient sur sa branche de base

Les erreurs levées par ces étapes sont journalisées sans interrompre le run. Le retour ne touche pas à la branche du ticket : son commit reste où il est pour relecture future.

### Attente de fusionnabilité et gestion des dépendances (ticket-384)

Quand le statut `mergeable` d'une PR n'est pas encore calculé par GitHub (valeur `null`), l'IDE attend jusqu'à `ATTENTE_FUSIONNABILITE_MAX_S` (défaut 300 s) avant d'abandonner la tentative de merge. Le délai entre deux lectures augmente progressivement pour éviter de surcharger l'API.

**Échec d'une fusion** : Si une PR approuvée ne peut pas être mergée — conflit détecté par `mergeable: false`, ou dépassement du délai — le ticket passe en statut `blocked` (dossier *et* champ). Une ligne est écrite dans `memory/pipeline-log.md` : `[<ticket>] livraison: arrêt — PR #N non mergée : <raison>`. La file s'arrête.

**Dépendances interrompues** : Si un ticket A n'a pas été mergé, les tickets qui en dépendent ne sont pas lancés. La file s'arrête avec le message `[<projet>] file interrompue : <ticket> non mergé`. Résolvez A avant de relancer la file.

### Attente du merge pour les projets merge_without_ci (ticket-382)

Sur un projet déclarant `merge_without_ci: true` (merge sans attendre la CI), le pipeline évite les conflits de rebase en file.

Quand le projet est configuré pour fusionner sans CI, la file **attend le merge** du ticket courant avant de lancer le ticket suivant, indépendamment de ses dépendances déclarées. Un plafond `ATTENTE_MERGE_MAX_S` (2 700 secondes par défaut) prévient une attente infinie : au-delà de ce délai, le ticket suivant démarre et le fichier de log enregistre l'abandon.

Avant le ticket-1098, une PR ouverte mais non surveillée par le watcher était lue comme échouée, ce qui causait un saut en cascade de ses dépendants (le diagnostic du 04/12 sur `affut` le montre : PR encore en phase 2, file sautant tous ses dépendants). Maintenant, l'IDE distingue trois états : *mergée* (succès), *échouée* (bloquée ou fermée), ou *en cours* (ouverte, livraison non achevée). Seule une PR échouée déclenche le saut ; les dépendants d'une PR en cours attendent son merge ou son échec, borné par `ATTENTE_MERGE_MAX_S`. Le délai de 2 700 secondes aligne cette attente sur celle du watcher d'ADR-065 (phase 2 complète) : c'était 600 s avant, ce qui coupait les livraisons en cours.

Après le merge du ticket précédent (ou l'expiration du plafond), la base du ticket suivant est réalignée sur la base distante (`sync_base_depuis_distant`) avant la création de sa branche. Cette réalignement garantit que le nouveau ticket part du dernier état du dépôt distant.

Cette mécanique prévient les conflits causés par plusieurs tickets qui réécrivent les mêmes fichiers — en particulier `memory/architecture.md` et les guides de documentation — sans voir le changement du ticket précédent, qui a déjà fusionné.

Pour les projets avec une vraie CI, le comportement reste inchangé : le ticket suivant démarre sans attendre le merge (ADR-051) et n'attend que ses dépendances explicites (`depends_on`).

### Capture et dénomination des exceptions (ticket-415)

Quand une exception survient durant la phase 1 de livraison, elle doit être nommée lisiblement — y compris les exceptions sans message (`asyncio.TimeoutError`, `CancelledError` relayée, erreurs réseau). L'utilitaire `decrire_exception()` renvoie le message de l'exception s'il n'est pas vide, sinon son type (`TimeoutError`), toujours préfixé du type quand le message seul ne le contient pas.

La journalisation (`livraison_echouee`) inclut la pile complète (`exc_info=True`) pour aider au diagnostic.

**Cas critique** : une exception survient **après** l'ouverture de la PR. Le numéro de PR n'est jamais perdu — la `Livraison` le porte même en cas d'erreur, et la phase 2 (attente CI, merge) est confiée au `CIWatcher` comme pour une livraison réussie. Les PRs orphelines — ouvertes mais jamais relancées — ne peuvent donc plus se produire.

### Renumérotation des collisions de numéro (ticket-659)

Quand deux branches partent du même `develop`, elles allouent indépendamment
les numéros de ticket et d'ADR. La branche livrée en seconde risque de réutiliser
un numéro déjà pris. Avant le rebase, l'étape de renumérotation détecte les collisions
sur `origin/<base>` et alloue les numéros libres suivants. Elle réécrit les fichiers affectés
(noms, identifiants, titres, références) et journalise chaque renumérotation en union dans
`memory/pipeline-log.md` (ADR-051). `scripts/prochain_numero.py` expose la même logique d'allocation
pour les agents qui créent des tickets — architecte et codeur l'utilisent avant d'écrire
une fiche pour garantir que le numéro n'est pris ni sur l'arbre, ni sur `origin/<base>`, ni sur d'autres branches `origin/ticket-*` en cours.

## Contrôle après file (ADR-101, ticket-1137)

Une fois la file livrée — PR mergées ou bloquées par le CIWatcher — un run de type `controle` optionnel valide le code sur une base de test. Il est déclaré par un humain dans `agents.json` sous `pipeline.controle_apres_file` : un agent ne peut pas modifier cette clé.

### Lancement et verrou

Dès que la phase 1 de la dernière livraison est achevée, `programmer_apres_la_file()` enchaîne le contrôle en tâche de fond sans bloquer la file. Le contrôle prend le verrou du projet (`RunLock`) — aucune autre file ne peut démarrer pendant ce temps. Une file lancée durant le contrôle reçoit un 409 nommant `controle-<file>`.

### Worktree détaché depuis `origin/develop`

Le contrôle tourne dans un worktree détaché depuis `origin/develop`, résolu au moment du lancement après `fetch` pour connaître le SHA exact. Le dossier est `<IDE_WORKTREES_DIR>/<projet>/controle-<file>`, créé neuf et supprimé après achèvement. Rien n'y est lié — `.env`, base, secrets — : l'isolation protège l'environnement du développeur.

### Pipeline mécanique sans LLM

Le contrôle n'exécute que la mécanique : aucun modèle n'intervient. `controle_mecanique.py` chaîne trois étapes :

1. **Données inventées** : le script `donnees.creation` remplit un dossier neuf. L'environnement est bâti de zéro (ADR-085) — noms système seulement, puis variables déclarées, résolues en chemins locaux ou `127.0.0.1`.
2. **Suites de tests** : chacune s'exécute ; code `0` = ok, autre = défaut. Sous le compte agent si déclaré (ADR-086).
3. **App** : lancée sur un port libre de `127.0.0.1`, elle doit répondre HTTP dans le délai. Les écrans et largeurs déclarés sont capturés pour l'audit du ticket-1138.

Défaut collecté : suite rouge, app qui ne démarre pas, durée épuisée. Aucun repli (ADR-037) — le verdict est `NON_JUGE` ou le défaut sans deuxième chance.

### Mesure du contrôleur sur corpus figé (ticket-1140)

Le banc `scripts/banc_controle.py` mesure hors du produit si le contrôleur retrouve ce que le contrôle manuel a trouvé, sans bloquer une file saine, et à quel coût (ADR-101, ADR-095 pour la méthode).

**Corpus figé** : `docs/essais/controle-apres-file/corpus.json` porte neuf défauts réels (Devinoo, Kadoomi, Carrière, portfolio) au SHA d'avant leur correction, et au moins six files saines au SHA d'après. Chaque entrée porte son SHA, son écran, sa largeur, et une phrase écrite avant tout rejeu. Le `gel_sha256` est figé avant le premier appel mesuré : modifié ultérieurement, le corpus serait invalide.

**Deux bras testés** : Sonnet 5.5 et Opus 5.5, qui tournent en copies sans historique hors `IDE_WORKTREES_DIR`. Chaque queue s'extrait intégralement par `git archive`, sans `.git`, sur un port libre avec un environnement bâti de zéro — aucune pollution entre appels.

**Résultats** : chaque queue et chaque bras produit une ligne dans `docs/essais/controle-apres-file/resultats.jsonl`, recopiant le `gel_sha256` du corpus. Une ADR conclut le bras retenu ou « non concluant » : adoption du moins cher des bras adoptables, ou `mode: observe` si aucun ne franchit le seuil.

**Règle de décision** (spec § 6, gelée avant tout appel mesuré) : un bras est **adoptable** s'il retrouve au moins 7 défauts sur 9 avec preuve et reproduction, dont au moins 2 du projet de référence (Devinoo), sans faux bloquant sur les files saines, avec une médiane de coût ≤ 8 $ et de durée ≤ 45 min. Au-delà, le bras reste `non_concluant` si retrouves ≥ 5 et faux ≤ 1, sinon `rejete`. Le plafond d'essai est 60 $.

## Supervision des runs (ADR-080)

Entre deux runs — quand un run approuvé s'achève ou qu'une coupure infrastructure
laisse une PR sans surveillance — le superviseur veille sur le projet. Il n'a ni
outils ni shell : il **choisit** une action parmi un registre fermé
(`superviseur_actions.py`), et le code, après ses propres vérifications, l'exécute
ou la refuse.

### Registre du superviseur (superviseur_actions.py)

Cinq actions fermées :
- `trier` : catégoriser les signalements bruts (tickets attendant d'être écrits).
- `decider` : accepter ou rejeter une règle ou leçon proposée.
- `reconfier_pr` : rendre une PR à `CIWatcher` quand elle a été abandonnée.
- `relancer_file` : relancer une file coupée par une interruption infrastructure.
- `signaler_non_livre` : rapporter un ticket approuvé resté non livré après la reprise de fin de file (ticket-1146).

Chaque action a ses gardes :
- **Gardes de chemin** : `trier` peut écrire dans `tickets/**` ; `decider` dans
  `memory/lecons.md`, `memory/contraintes.md`, `memory/supervision.md`. Jamais
  `agents.json`, `.github/`, `CLAUDE.md`, `.claude/settings*`, `.git/`,
  `memory/decisions.md`.
- **Gardes de sensibilité** : une règle ou leçon qui nomme une porte d'ADR-080
  (ADR-027, 031, 037, 039, 053, 055, 067, 073, 080) ou un mot interdit (`secret`,
  `jeton`, `budget`, `quota`, `suppress`, `professionnel`, `force`, `superviseur`)
  ne peut être décidée par le superviseur : verdict `a_toi` (escalade à l'humain).
- **Déplacement pur** : pour `decider` sur une règle, le bloc doit passer de
  `## Proposées` à la cible sans aucune autre ligne changée.

Le modèle reçoit **une** cible (un signalement, une règle, une PR, une file) et
rend un `Decision` JSON : action, cible, verdict (`agir` / `a_toi` / `rien`),
raison. Toute réponse hors schéma est refusée — le superviseur ne fait rien.

### Journal du superviseur (superviseur_journal.py)

Chaque action laisse une ligne dans `memory/supervision.md`, format
`- AAAA-MM-JJ | action | cible | sha | résumé`. Le service en est seul écrivain :
un diff de run qui touche ce fichier met le run en `blocked`, sauf s'il s'agit
d'une intervention du superviseur elle-même (type de run `mode == "supervision"`).

Semblable à `memory/lecons.md` (ADR-074) : lecture sans lever (absent = vide),
une seule source d'écriture.

### Registre des files (run_registry.py)

`RunRegistry.projet_tenu_par_file(project_id)` dit si une file ou un run autonome
tient le projet, y compris **pendant le court instant** entre la fin d'un ticket
et le début du suivant. ADR-034 : s'appuyer sur ce que le registre sait déjà —
pas de structure parallèle. Le verrou `RunLock` n'est pas modifié (ADR-038).

### Reprise de PR après coupure (superviseur_pr.py)

Quand une coupure infrastructure (réseau, git, veille du système) arrête la
livraison, la PR reste ouverte et `CIWatcher` l'ignore. Le superviseur la
repère — approuvée, infrastructure stop, pas CI rouge, pas conflit-resolver — et
la redonne à `CIWatcher` pour suite normale (vérif CI, merge si vert).

Garde : la tête de la PR doit être `pushed_sha` (le SHA approuvé) ; sinon
escalade en `a_toi`. Une par `(PR, sha)` — idempotence sur retentative.

### Tickets non livrés (superviseur_collecte_non_livre.py)

Quand la reprise de fin de file (ticket-792) ne peut livrer un ticket une seconde
fois — erreur réseau, conflit non résolvable, sortie en erreur insuffisante pour
relancer — le ticket reste sur une branche locale. Approuvé, sans PR ouverte, sa
file terminée, sa fiche encore `todo`, il n'entre dans aucune des deux premières
sources : pas de PR pour `reconfier_pr`, pas de file en cours pour `relancer_file`.

Cette source le repère et propose un candidat `signaler_non_livre` : verdict `a_toi`,
jamais de relivraison ou de push. Le candidat nomme le ticket et la branche locale,
et porte l'arrêt — raison de l'échec de livraison. Une fois par run (clé d'idempotence
sur `run_id`).

Idempotence : un ticket dont la fiche est passée `done` entre-temps n'est pas
offert. Un run plus récent du même ticket le remplace.

### Rôle superviseur

Sans outils ni shell. Son prompt le dit clairement : il ne fait que choisir. Les
portes sensibles d'ADR-080 (argent, suppression, secrets, `agents.json`, `.github/`,
`CLAUDE.md`, `.claude/settings*`, `.git/`) restent fermées — pas de modèle ne
les ouvre, même si la consigne y invite.

## Vue Rituels du Bureau

Les rituels sont des tâches récurrentes affichées dans la rail de navigation et organisées par statut. Chaque rituel porte un titre, un rythme de répétition, et un statut (`en_retard`, `a_venir` ou récemment exécuté).

### Intégration au cockpit

Dans la rail de navigation (`NavRail`), le panneau **Rituels** rejoint le groupe Pilotage (après Supervision). Une pastille ambre portant le nombre de rituels `en_retard` s'affiche, absente si ce nombre est zéro (ADR-026 : l'ambre pour une attente).

### Polling et actions

Le hook `useRituels` lit `GET /api/v1/rituels` par `usePolling` (intervalle de 5 minutes et à l'ouverture du panneau). Il expose la liste des rituels et un compteur `enRetard`, plus deux actions : `fait(id)` et `reporter(id)`, qui appellent les routes correspondantes (`POST /api/v1/rituels/{id}/fait` et `POST /api/v1/rituels/{id}/reporter`) puis relisent la liste.

### Affichage du retard et des interruptions (ticket-1047)

Une carte de rituel en retard affiche maintenant :
- **Durée du retard**, arrondie selon la magnitude : minutes si moins d'une heure, heures si moins d'une journée, jours au-delà.
- **Période d'interruption**, si elle couvre l'échéance : « Tessera n'a pas tourné du <début> au <fin> ».

Les interruptions viennent de `GET /api/v1/rituels/interruptions` (ticket-1046), avec `debut` et `fin` en heures locales sans fuseau. Le frontend les charge indépendamment de la liste des rituels ; leur absence ne bloque pas l'affichage.


### Gestion des erreurs (ticket-1085)

Quand la lecture des rituels échoue, la vue affiche le composant `Erreur` au lieu du encadré rouge brut — avec un message lisible (« Le backend de Tessera ne répond pas ») et un bouton « Réessayer » qui relance la lecture. Le texte vide « Rien en retard. » n'apparaît que quand il n'y a ni erreur ni rituel, jamais pendant une erreur. Cela unifie l'affichage des erreurs entre Projets, En cours et Rituels.

## Caching des statuts GitHub (ticket-364)

L'endpoint `/projects/{id}/tickets/{id}/pr-status` affichait le statut de chaque PR en interrogeant GitHub, sans cache. Chaque appel lancait deux requêtes GitHub (la PR, puis ses check-runs). Avec 139 tickets portant un `pr_number` dans ide-core, ouvrir le projet provoquait 139 appels à l'endpoint, soit ~280 requêtes GitHub — consommant 5,6 % du quota horaire (5 000 requêtes).

Le module `backend/src/tessera/services/livraison/pr_status_cache.py` implémente deux niveaux de cache :

- **Statuts définitifs** (`merged`, `closed`) : persistés dans une table SQLite `pr_status_cache`, relus sans appel GitHub — y compris après redémarrage.
- **Statuts ouverts** : gardés en mémoire 30 secondes, puis redemandés.
- **Erreurs** : jamais cachées.

`GitHubService.get_pull_request_status` et `github_workflow.py` restent inchangés : la livraison doit interroger GitHub en temps réel pour suivre la CI.

### Endpoint consolidé de statuts PR (ticket-366)

L'endpoint `GET /projects/{project_id}/pr-statuses` consolide l'état de toutes les PR d'un projet en une seule requête HTTP, éliminant le coût N du nombre de tickets. C'est le jour et la nuit sur un projet volumineux : 139 tickets sur ide-core le 2026-10-07.

**Optimisations appliquées** :

1. **PR réglées** (merged/closed) : rendues depuis la base sans appel GitHub
2. **PR absentes de la base** : listées une seule fois via `GET /repos/{repo}/pulls?state=all&per_page=100`, paginée jusqu'à épuisement ou trouvaille complète
3. **PR réglées retrouvées** : écrites en base pour les futurs appels
4. **PR ouvertes** : leur statut CI est vérifié avec le cache mémoire 30 s (ticket-364)
5. **PR orphelines** (`pr_number` hérité d'un autre dépôt, ticket-217) : omises sans erreur

L'endpoint par ticket reste en place : rien d'autre ne change.

### Cache et rafraîchissement intelligent du frontend (ticket-367)

L'endpoint `pr-statuses` retourne l'état de tous les PR d'un projet, mais c'est une seule fois au montage du composant qui affiche les cartes. Un hook `usePrStatuses` (`frontend/src/hooks/usePrStatuses.ts`) gère le cache côté frontend avec une stratégie de rafraîchissement intelligente :

- **Charge au montage** du composant contenant les cartes (Sidebar/TicketList.tsx, KanbanView)
- **Rafraîchit toutes les 30 s seulement** tant qu'au moins une PR est `open` ; arrêt complet dès que toutes sont réglées
- **Pause quand la fenêtre est cachée** — intégration `useFenetreVisible` (ticket-356) : aucun appel en arrière-plan
- **Rend une table** `ticket_id → PR status`, consommée en prop par chaque `TicketCard`

Chaque carte reçoit son statut en prop et n'émet aucun appel réseau — elle affiche ce qu'elle reçoit. Le rendu (badge « PR #N », info-bulle d'état, couleurs de CI) reste identique à l'utilisateur. L'économie est drastique : au lieu de N requêtes par ouverture (une par carte, souvent 50–150 sur les gros projets) plus un rafraîchissement N toutes les 30 s, c'est un appel unique par ouverture du projet, plus un toutes les 30 s si une PR est ouverte.

Cette consolidation suit le même principe que le ticket-365 (arrêt du polling pour une PR réglée), mais au niveau du projet entier : dès qu'aucune PR n'est ouverte, les appels s'arrêtent complètement.

## Vue d'ensemble et caching des projets (ticket-398)

L'endpoint `GET /api/v1/projects/overview` consolide en une seule requête tout ce qu'une fiche projet affiche : métadonnées, dates de création et activité, comptage des tickets par statut, état d'un run actif, présence d'une icône.

C'est l'application au catalogue des projets de la même optimisation qu'on a appliquée aux statuts GitHub (tickets 364–367) : plutôt que N requêtes, l'IDE n'en fait qu'une.

### Caching par projet

Les calculs git — dates de création et activité — et le comptage des tickets sont cachés par projet. Le cache s'invalide quand la date de modification change pour `.git/HEAD`, `.git/refs/heads/` ou le dossier `tickets/`. Deux appels de suite sans changement ne relancent aucune commande git.

C'est particulièrement important pour ide-core (`git_root: ancestor`) : les dates doivent porter sur le dossier du projet seul, pas sur tout l'ancêtre.

### Servage des icônes du projet

`GET /api/v1/projects/{project_id}/icon` sert la première icône trouvée dans une liste de chemins fixes — `frontend/public/favicon.svg`, `frontend/public/favicon.png`, `frontend/public/icon.svg`, etc. **Aucun chemin n'est reçu de la requête** : cela prévient tout accès à un fichier arbitraire du projet. Pas de fichier trouvé → `404`.

Chaque projet est associé à une icône, cherchée dans cet ordre :

1. `.tessera/icon.svg` — icône personnalisée, exclue de git par le projet (pour les cas où l'application n'a pas d'icône publique : scripts, bibliothèques, services)
2. Chemins web standards : `src/app/icon.svg`, `src/app/icon.png` (Next.js), `frontend/public/logo.svg` (React), `public/icon.svg`
3. `favicon.svg` ou `favicon.png` à la racine (pages statiques)

Pour un projet déclaré `git_root: ancestor` (qui habite un sous-dossier d'un dépôt), la recherche s'effectue aussi à la racine du dépôt qui le contient, dans le même ordre. Un projet frère sans `.tessera/icon.svg` ni chemin standard ne reçoit pas d'icône (ticket-404).

### Caching des services (ticket-410)

Chaque carte de projet dans la vue d'ensemble affiche deux états :
- `services_declares` : le projet a-t-il déclaré des services dans `agents.json` ?
- `services_en_cours` : au moins un de ces services est-il en cours d'exécution ?

Contrairement aux autres champs de `ProjectOverview`, ces deux états ne sont **jamais cachés** : ils sont calculés à chaque appel sur l'état réel :

- `services_declares` lit `load_services_config` à la racine du projet
- `services_en_cours` interroge `PROCESS_REGISTRY` pour y chercher un service vivant du projet

Cette absence de cache garantit qu'une nouvelle requête `GET /api/v1/projects/overview` reflète immédiatement les changements : un service démarré entre deux appels apparaît aussitôt, de même qu'un arrêt.

### Contrôle des services depuis les cartes (ticket-411)

Chaque carte de projet affiche un bouton de contrôle de service (« Lancer » ou « Arrêter ») si le projet déclare un service (`services_declares`). Le clic appelle `api.services.start` ou `api.services.stop` sans naviguer, puis relit la vue d'ensemble pour refléter le nouvel état.

**Invariants d'interaction** :
- Le clic sur le bouton **n'appelle pas** `onSelect` : `stopPropagation` bloque la sélection de la carte et la navigation
- Le bouton est désactivé pendant l'appel API
- Un échec affiche un message court sous le bouton en rouge (ADR-026) et laisse le bouton réactivé
- Pas de bouton si `services_declares` est faux

Le rechargement de la vue d'ensemble (`/api/v1/projects/overview`) après succès tient les états à jour en cas de lancements parallèles depuis plusieurs sessions.

### Détection des services locaux (ticket-416)

Tessera détecte et peut arrêter les apps de projet qui tournent localement, qu'elles soient lancées par l'IDE ou manuellement, pour libérer les ressources.

L'endpoint `GET /api/v1/services/running` énumère chaque app avec les champs :

- `project_id`, `project_name` : projet auquel elle appartient
- `nom`, `pid` : nom du service et identifiant de processus
- `origine: "tessera" | "externe"` : lancée par l'IDE ou détectée en dehors
- `ports: [int]` : ports écoutés
- `demarre_a` : timestamp de lancement
- `memoire_mo` : consommation mémoire RSS en Mo

**Services `tessera`** — enregistrés dans `PROCESS_REGISTRY` (lancés par l'IDE). Mémoire incluant les descendants du processus.

**Services `externe`** — processus écoutant un port déclaré par un projet (`--port N` dans une commande d'`agents.json`, ou `server.port` dans `vite.config.ts`) mais lancés en dehors de l'IDE. Détection cherche tous les ports du projet, exclut 8100 (backend Tessera) et 5173 (frontend Vite).

Mesure de mémoire : `psutil` si disponible (le backend le teste au startup) ; sinon repli sur `netstat -ano` + `tasklist` sous Windows, `ss` + `ps` ailleurs — interface unique derrière un mock testable (ADR-031).

L'endpoint `POST /api/v1/services/running/{pid}/stop` arrête l'arbre de processus, seulement si ce pid figure dans l'inventaire courant (404 sinon). Services `tessera` passent par `PROCESS_REGISTRY.arreter` ; services externes sont tués directement.

#### Attribution aux projets (ticket-435)

Une app externe n'est attribuée au projet que si son processus (ou parent direct) s'exécute sous le dossier du projet — chemins résolus, casse Windows ignorée.

Un port déclaré occupé par un processus étranger apparaît comme avertissement, sans pid arrêtable. L'endpoint `POST /services/running/{pid}/stop` refuse (404) pour ces avertissements.

Le projet qui fait tourner l'IDE n'a jamais d'app externe.

### Vue « En cours » (ticket-417)

La vue « En cours » supervise les services de projet actifs sur la machine, exposant
les endpoints d'arrêt implémentés par ticket-416 (`GET /api/v1/services/running` et
`POST /api/v1/services/running/{pid}/stop`).

**Polling autonome** : la liste se met à jour toutes les 10 secondes tant que la vue
est visible. Ce polling est suspendu quand l'utilisateur quitte la vue (gestion de
visibilité fenêtre, ticket-356), réduisant la charge en arrière-plan.

**Affichage et tri** : en tête, le total de mémoire consommée par tous les services.
La liste, groupée par projet et triée par mémoire décroissante, affiche par service :
le nom du projet et du service, son origine (Tessera ou externe), ses ports en liens,
sa durée et sa consommation mémoire, plus un bouton d'arrêt.

**Arrêt sélectif** : un service lancé par l'IDE (Tessera) s'arrête immédiatement.
Un service externe demande une confirmation avant d'être tué, afin d'éviter une
interruption accidentelle. Après l'arrêt, la liste est rechargée.

**États** : vide (aucune app active), chargement (récupération en cours), ou erreur.

## Contrôle des termes interdits dans la livraison (ADR-048, ADR-050)

Après approbation du pipeline, avant l'ouverture de la PR, `GitHubWorkflowService`
applique un contrôle : la `TermesInterditsService` rejette tout terme déclaré dans
`FORBIDDEN_TERMS` s'il apparaît dans le diff, les messages de commit, ou les
auteurs. L'exception : un projet marqué `"confidentiality": "professional"` en
`agents.json` contourne ce contrôle.

Deux étapes complètent la protection hors du pipeline :

1. **Hook pre-push** (`make install-hooks`) : rejette les commits manuels
   violant les termes.
2. **Job CI** (`.github/workflows/ci.yml`) : refuse la PR si `FORBIDDEN_TERMS`
   est absent (erreur de configuration) ou si une violation est détectée.

En local, une liste vide désactive le contrôle. En CI, son absence bloque le
merge — c'est intentionnel.


## Isolation du jeton GitHub en CI (ticket-945)

Le code d'une PR exécuté par la CI (tests, E2E) ne peut pas accéder au `GITHUB_TOKEN` du runner : chaque étape `actions/checkout` de `.github/workflows/ci.yml` porte `persist-credentials: false`, ce qui empêche le jeton de rester dans le `.git/config` du checkout.

## Détection de secrets dans les diffs (ticket-547)

Avant de pousser une branche, `GitHubWorkflowService.open_pull_request()` vérifie que les lignes ajoutées ne contiennent pas de secrets reconnaissables — jetons, clés, identifiants. La détection est **déterministe**, sans appel LLM.

**Motifs reconnus** :
- Clés d'accès AWS : `AKIA[0-9A-Z]{16}`
- Jetons GitHub et GitLab : `gh[pousr]_[A-Za-z0-9]{36,}`, `github_pat_`, `glpat-`
- Clés Anthropic : `sk-ant-[A-Za-z0-9_-]{20,}`
- Clés Stripe : `sk_live_`
- Clés privées : `-----BEGIN ... PRIVATE KEY-----`
- Identifiants en URL : `://user:password@`
- Fichiers sensibles (ajout) : `.env`, `*.pem`, `id_rsa`

**Scope** : seules les lignes ajoutées (signe `+` en diff) sont vérifiées. Suppressions et contexte sont ignorés.

**Exclusions** : le placeholder `sk-ant-...` ne déclenche pas d'alerte, ni une chaîne trop courte.

**Rapport** : les violations nomment le fichier, la ligne et le type de secret, jamais la valeur. Exemple : `src/app.py:2 (aws-access-key)`.

**Refus** : si une violation est détectée, le push est refusé avec un `WorkflowError`. La restriction s'applique quel que soit le niveau de confidentialité du run.

Cette détection est la deuxième porte de l'ADR-050, après le hook `pre-push` et avant la CI GitHub.


## Détection des consignes modifiées (ticket-734)

Lorsqu'un diff ne touche que des fichiers de consignes — dans `projects/*/memory/` (contraintes et décisions), `agents/prompts/` (system prompts), `.claude/skills/` (skills), ou tout `CLAUDE.md` — le script `verifier.py` lance automatiquement `test_consignes_coherentes.py` même sans modification de code (ticket-734). Cela empêche les changements de configuration ou de règles de dépasser sans vérification.

## Gestion des leçons du projet (ADR-074, tickets 801–804)

Les leçons capturent les pièges rencontrés lors d'un run approuvé qui a dû corriger un échec. Elles n'atteignent que le codeur et le reviewer pour guider les tours suivants.

Un module `services/lecons.py` — prouvé à exister par l'import dans les tests — fournit l'interface `Lecons` (dataclass avec `en_vigueur` et `proposees`), et les fonctions `lire_lecons(memory_dir)`, `refus_de_lecon(texte, preuve, existantes, retour)` et `ajouter_proposee(memory_dir, texte, ticket_id, jour)`. Les leçons sous `## Proposées` du fichier `memory/lecons.md` attendent l'approbation humaine ; seules celles sous `## En vigueur` sont injectées.

Injection : `build_project_context` (ticket-802) ajoute une section `## Leçons du projet` au contexte projet, lue par `section_lecons(project_path / "memory")`. La fonction `adr_pertinents` filtre cette section : seuls les rôles `codeur` et `reviewer` (constante `ROLES_AVEC_LECONS`) la reçoivent (ADR-074). Un rôle créé après coup n'en recevra pas : le défaut protège.

Production (ticket-803) : après un run approuvé, le service sans outils appelle le rôle `lecons` si `pipeline.lecons` est activé dans `agents.json`. Il reçoit le retour du run (borné à 4 Ko) et propose au plus une leçon sous `## Proposées`, avec la source posée par le service. Tout refus ou défaillance (JSON invalide, refus du contrôle, fichier plein) est journalisé sans bloquer le run.

Protection du fichier (ticket-804) : le diff d'un run ne peut pas toucher `memory/lecons.md`, sauf s'il a été écrit par le service après approbation. Une ligne ajoutée, retirée ou déplacée par le codeur bloque le run avant le premier tour, avec message d'erreur.

Après un run approuvé qui a dû se corriger — codeur relancé par le reviewer ou le testeur —, l'agent `lecons` propose une règle observée : une situation, une action, 200 caractères max. La leçon est écrite sous `## Proposées` de `memory/lecons.md`.

Flux : humain valide en déplaçant sous `## En vigueur` — aucune autre ligne n'est modifiée, le placement est le seul geste admis. Codeur et reviewer reçoivent alors la section entière dans `## Leçons du projet` de leur contexte projet, via `adr_pertinents()`. Les autres rôles ne la voient pas.

Garde : un diff qui touche `lecons.md` au tour du codeur bloque le run (`blocked`, raison `lessons_file_modified`). Le service écrit après le codeur seul. Un humain qui déplace une leçon le fait à la main, hors run — aucun conflit.

Suivi du projet : le décompte `lecons_proposees` s'affiche dans la liste des projets.

## Gestion des signalements en attente (ticket-421)

Quand un signalement (`POST /api/v1/signalements`, ticket-407) arrive pendant qu'un run ide-core est actif, il n'est pas écrit immédiatement dans l'arbre. Cela évite qu'il soit emporté dans le commit du run en cours — ce qui poluerait le diff réel avec une métadonnée Tessera.

**Flux** :

1. Requête `POST /api/v1/signalements` reçue
2. Vérification : `RUN_REGISTRY.projet_occupe("ide-core")` ?
   - **Oui** : le signalement est écrit dans `signalements_en_attente.json` (à côté de la base SQLite, sous `settings.ide_db_path`) ; réponse **202** avec `{ "en_attente": true, "position": n }`
   - **Non** : comportement standard, ticket créé dans `tickets/todo/` ; réponse **201**
3. À la fermeture du run ide-core (évènement de fin ou appel `RUN_REGISTRY.fermer`), les signalements en attente sont convertis en tickets et écrits, en ordre d'arrivée, chacun recevant un numéro distinct
4. Fichier `signalements_en_attente.json` vidé

L'ordre est garanti : deux signalements reçoivent des `position` croissantes et sont écrits dans cet ordre.


## Gestion des réglages globaux (ADR-075, tickets 805–808)

Cinq réglages modifiables sans redémarrage — plafonds de dépense, délai de dialogue, limite de tests, veille machine — vivent dans un registre fermé et borné. Une porte unique : validation, stockage SQLite, cache en mémoire.

Structure : `reglages.py` porte `REGISTRE` (cinq noms avec leurs bornes), `valider`, `du_moment` (lecture live), `figer` (épingle snapshot), `courants` (snapshot ou live selon contexte). Table `reglages` pour les surcharges ; `.env` inchangé. Absent, un réglage vaut son défaut de `.env`.

Deux modes de lecture : **Hors run** — `du_moment()` lit `.env` + cache à chaque appel. **Pendant un run** — `figer()` épingle les valeurs à l'ouverture du run, la tâche en hérite via `courants()`. Modification pendant le run = inapplicable à ce run.

Deux catégories d'effet : **« prochain_run »** (`run_max_budget_usd`, `llm_max_budget_usd`, `dialogue_timeout_s`) figées par run. **« machine »** (`max_parallel_test_runs`, `keep_awake_during_runs`) lues au moment où elles s'appliquent — limiteur relit la limite à chaque acquisition, `eveil.retenir()` la relit, `relacher()` non (tiré d'abord, no-op en dernier).

Routes : `GET /api/v1/reglages` liste les cinq avec valeur courante, défaut, bornes, effet. `PUT /{nom}` pose surcharge (422 si hors bornes ou type faux, 404 si secret sans le nommer). `DELETE /{nom}` annule. Contrôle `Origin` strict pour PUT et DELETE : seules origines déclarées passent, pas tout port loopback.

## Validation des identifiants de projet (ticket-370)

Toutes les routes contenant un paramètre `project_id` valident cet identifiant pour assurer que le chemin du projet reste conforme au dossier des projets configuré. Un `project_id` invalide — contenant `.`, `..`, `/`, `\` ou tout caractère ne correspondant pas au pattern `^[A-Za-z0-9][A-Za-z0-9._-]*$` — retourne une `404` sans jamais accéder au disque.

La validation est centralisée dans `backend/src/tessera/services/projets/project_loader.py` :

1. **Paramètres de chemin** — FastAPI refuse un identifiant invalide avant l'appel du routeur (→ `404`)
2. **Corps de requête** — les objets `RunRequest` et `RunAutonomousRequest` rejettent un `project_id` invalide (→ `422`)

Cette approche centralise la prévention des path traversals pour l'ensemble des routes via une seule décision.

### Cohérence du project_id avec le dossier (ticket-481)

Au chargement d'un projet, si `project_id` dans `agents.json` diffère du nom du dossier du projet, un avertissement est journalisé et ajouté au champ `avertissements` de `ProjectOverview`. Le nom du dossier reste l'identifiant unique du projet dans toutes les requêtes API.

Cela prévient les problèmes de renommage : un projet renommé (dossier, historique git) dont `project_id` n'a pas été mis à jour sera détecté et signalé.

## Couche SQLite (ticket-015)

SQLite est une couche **cache/historique** — les fichiers Markdown restent la source de vérité (ADR-003).

```sql
-- Enregistre chaque exécution de pipeline
CREATE TABLE pipeline_runs (
    id           TEXT PRIMARY KEY,   -- UUID
    project_id   TEXT NOT NULL,
    ticket_id    TEXT NOT NULL,
    mode         TEXT NOT NULL DEFAULT 'single', -- 'single' | 'queue' | 'autonomous'
    started_at   TEXT NOT NULL,      -- ISO 8601
    finished_at  TEXT,
    rounds       INTEGER,
    approved     INTEGER,            -- 0 ou 1
    final_status TEXT                -- "done" | "blocked"
);

-- Chaque event WebSocket émis pendant le pipeline
CREATE TABLE agent_events (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id    TEXT NOT NULL REFERENCES pipeline_runs(id),
    type      TEXT NOT NULL,         -- "agent_started" | "agent_token" | ...
    agent     TEXT,                  -- "codeur" | "reviewer" | null
    data_json TEXT,
    ts        TEXT NOT NULL
);

-- Un appel LLM d'un run — tous les rôles (backend/src/tessera/services/noyau/database.py)
CREATE TABLE agent_calls (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id            TEXT NOT NULL REFERENCES pipeline_runs(id),
    ticket_id         TEXT NOT NULL,
    role              TEXT NOT NULL,   -- "codeur" | "reviewer" | "securite" | "validateur" | ...
    model             TEXT NOT NULL,   -- modèle qui a répondu, repli compris
    input_tokens      INTEGER NOT NULL DEFAULT 0,
    output_tokens     INTEGER NOT NULL DEFAULT 0,
    cache_read_tokens INTEGER NOT NULL DEFAULT 0,
    cost_usd          REAL NOT NULL DEFAULT 0.0,  -- 0.0 pour ollama ; estimation sinon
    duration_ms       INTEGER NOT NULL DEFAULT 0,
    created_at        TEXT NOT NULL,
    provider          TEXT NOT NULL DEFAULT ''    -- ajoutée par migration
);
```

**Mode et statistiques** : la colonne `mode` (ajoutée par migration depuis ticket-263) distingue les runs de tickets (`single`) des enveloppes de pipeline (`queue` pour une file, `autonomous` pour un run autonome). Les statistiques — nombre de runs, taux d'aboutissement, runs récents — n'incluent que les lignes `mode = 'single'` ; les enveloppes sont conservées pour tracer les événements WebSocket, mais ne comptent pas dans les totaux. Les coûts et tokens restent attachés aux appels d'agents enregistrés dans `agent_calls`, pas à la ligne d'enveloppe.

WAL mode activé pour éviter les locks en écriture concurrente.
`tessera.db` configurable via `IDE_DB_PATH` (default: `tessera.db` à la racine du projet).

### Isolation des tests de la base de production

Les tests du backend (`pytest`) redirectent `settings.ide_db_path` vers un fichier SQLite temporaire pour chacune de leurs exécutions (fixture `autouse` dans `backend/tests/conftest.py`, ticket-422). Aucun run de test n'écrit jamais dans `backend/tessera.db`, même quand les tests lancent le serveur complet via `TestClient(app)`.

## Banc du codeur (ADR-095, ticket-1055, ticket-1056, ticket-1057, ticket-1060)

Évaluer une stratégie du codeur sur un corpus stable — comparer les modèles, les prompts ou les limites sans toucher au pipeline de production.

### Cellules et corpus

Un **corpus** fixe l'ensemble d'entrées (fichiers de test du dépôt à une ref stable), et les **bras** déclarent des configurations du codeur (modèle, provider, prompt). Chaque (entrée, bras) est une **cellule**, relancée dans une copie sans historique git, isolée sous `~/.tessera/banc-codeur/<essai>/<cellule>/`.

**Setup d'une copie** : `copier_sans_historique()` extrait le snapshot du dépôt à `base_sha` via `git archive`, puis pose une branche locale unique pointant `origin/develop` sur le commit de base. Cela permet au testeur de lancer `verifier.py --impact base`, qui ne compare que le diff sans l'historique ni le checkout. La solution du ticket (diff `base_sha..sha` du dépôt réel) est ensuite appliquée via `poser_solution()`, qui lance `git apply` sur la copie — c'est la **référence à valider** : ses tests doivent passer (et signent l'entrée `ok` ou l'invalident `echec_env`).

La cellule s'exécute **trois tours au maximum** : codeur, tests, puis reviewer et validateur.

**Corpus gelé** : avant chaque essai réel, le corpus et les bras sont figés (`gel_sha256` du corpus enregistré dans chaque résultat JSONL). Un relancement avec un corpus différent refuse de démarrer (ticket-1058).

**Mode pilote** : un corpus peut marquer des entrées comme `pilote: True` (hors du gel d'essai réel). Lancé avec `--pilote`, le banc relit seulement ces entrées, chacune sur les trois bras, sous un budget limité (`--budget-usd`, par exemple 15 $). C'est un démarrage à coût limité qui détecte les problèmes (env cassé, Smart App Control) avant le gel réel.

**Essai réel** : lancé sans `--pilote`, le banc relit le minimum de **9 entrées non-pilote** du corpus, sur trois bras, soit 27 cellules au plus. Les seuils de décision s'adaptent à cette taille : A est concluant s'il reproduit au moins 7 entrées au premier tour (14 sur 20 en proportion selon ADR-095), avec au maximum 2 exclusions par bras et écart minimum de 2 sur T1. Le budget estimé est d'environ 85 $.

### Garanties

- Pas de push, PR, `RunLock` ni base SQLite : l'outil n'interfère jamais avec la production
- Idempotent : une cellule déjà `ok` n'est pas relancée ; un `gel_sha256` différent arrête le script
- Budget : plafond par cellule (6 $) et global (paramètre `--budget-usd`), vérifié avant chaque cellule
- Reprise : résultats en JSONL pour arrêter et relancer sans dupliquer
- **Environnement partagé** : les cellules d'un essai réutilisent un seul `.venv` désigné par `BANC_VENV`. Cette variable doit pointer un chemin absolu contenant `Scripts/python.exe` (Windows) ou `bin/python` (POSIX). Le banc refuse de démarrer si elle est absente, relative, sans interpréteur ou égale au `.venv` du backend de Tessera lui-même. Une fonction `env_des_commandes(venv)` retourne un dict modifié à chaque commande (`uv sync`, `uv run`), sans toucher `os.environ` du processus du banc.

### Traces et sortie des tests

Chaque cellule enregistre ce que chaque tour a dit : le retour du contrôle (reviewer ou validateur) et la sortie des tests filtrée (stdout + stderr sans les avertissements). Ces traces ne modifient pas le verdict final — elles restent du contexte de débogage — mais permettent de lire ce qui s'est passé quand une cellule s'est arrêtée.

La structure `Trace` porte le numéro du tour (1, 2 ou 3), le message du contrôle, et les 4 000 derniers caractères de la **sortie filtrée** des tests. `extraire_echec()` obtient cette sortie filtrée : elle utilise d'abord le détail de l'erreur si elle existe (fonction de production `extract_failure_details`), sinon elle retire les avertissements Python (`PytestDeprecationWarning`, etc.) et garde le reste, tronqué par la fin où les verdicts se concentrent (ruff, mypy, tsc, pytest).

Les tests rouges d'un tour arrivent au codeur au tour suivant via `_retour_du_tour()`, qui ajoute la sortie filtrée au retour du contrôle sous une section `## Tests en échec`. Cela permet au codeur de voir ce qui a échoué sans relancer les tests lui-même.

Si le provider du reviewer ou du validateur est indisponible (timeout réseau, service fermé), l'erreur `ProviderIndisponible` est attrapée et convertie en `IndisponibleErreur`, ce qui marque la cellule comme `indisponible` plutôt que de l'arrêter net. Les traces enregistrées jusqu'à ce point restent lisibles.

### Rôles réels en cellule

Le banc exécute le codeur, le reviewer et le validateur dans le contexte du corpus temporaire. Contrairement au mode de test du banc (doubles des rôles), le banc réel utilise les mêmes instances qu'en production (ticket-1066) :

- **Reviewer** : reçoit `OUTILS_DE_RELECTURE` (accès en lecture au dépôt et au diff complet), et non pas `allow_tools=False`. Il valide le code produit par le codeur et les résultats des tests.
- **Validateur** : reçoit un `TestResult` (non `None`) construit depuis le verdict et la sortie filtrée des tests de la copie. Il juge chaque critère du ticket en ayant connaissance de l'état réel des tests.
- **Contexte du reviewer** : il voit le diff complet et le verdict des tests (verts ou rouges, avec l'extrait d'erreur si rouges).

Cet alignement avec la production garantit que les résultats du banc refont ce que le codeur, le reviewer et le validateur font réellement lors d'un run d'ide-core.

### Décision et rapport

`banc_codeur_decision.py` lit le corpus et les résultats JSONL, applique la règle de décision (ADR-095, §6, adaptée au corpus réduit) : non concluant → meilleur → moins cher → garder A. Pour 9 entrées réelles : A est concluant si 7 au moins sont reproductibles au premier tour (14 sur 20 en proportion selon l'ADR, ticket-1058) ; max 2 exclusions par bras (au lieu de 4) ; écart minimum de 2 sur T1 (au lieu de 3). Elle produit un rapport Markdown avec tableau des mesures par bras et recommandation, humaine par essence.

## Récupération de l'historique d'un run (ticket-280, ticket-281, ticket-327)

Un run qui quitte la supervision — fermé ou au redémarrage du backend — disparaît 
de la WebSocket temps réel. Les événements persistent en SQLite et peuvent être 
rechargés lors d'une visite de l'historique, ou lors d'un rechargement de page 
si le run est encore en cours.

Deux entrées permettent de consulter un run terminé :

- **Panneau du ticket** : un bouton « Revoir le run » s'affiche si le ticket a un 
  run terminé, ouvrant la vue avec tous les événements enregistrés ;
- **Supervision** : une carte d'un run clos propose « Revoir le run » pour consulter 
  son déroulé complet.

Un endpoint léger, `GET /projects/{id}/tickets/{ticket_id}/runs`, rend la liste 
des runs du ticket, du plus récent au plus ancien, **sans calculer les statistiques** 
longues. C'est cet endpoint qui alimente le bouton « Revoir le run » depuis le 
panneau d'un ticket.

La vue rouverte affiche toujours le numéro du ticket et « Run terminé » quand le 
run est clos, même pour un ticket joué dans une file (où l'événement `run_closed` 
n'est pas émis lors du rejeu).

### Rechargement d'un run vivant

Lors d'un rechargement de page, l'écran découvre les runs en cours via 
l'instantané (`RunActif`). Si le run est vivant (en cours d'exécution), l'écran 
charge automatiquement ses événements historiques enregistrés :

1. Le frontend utilise le `db_run_id` de l'instantané pour appeler l'endpoint 
   du ticket-280
2. Les événements du début du run jusqu'à l'instant du rechargement sont retournés 
   en entier
3. Le frontend les rejoue dans `applyEvent`, la même fonction qui applique les 
   événements temps réel
4. Après le rejeu complet, le frontend se reconnecte à la WebSocket et reçoit 
   les événements en direct
5. Un mécanisme de déduplication écarte les événements reçus à la fois par 
   l'historique et par le flux en direct (ticket-313)

L'écran retrouve l'état du run tel qu'il était avant le rechargement. Un 
rechargement pendant le tour du codeur affiche le plan initial, tous les tours 
antérieurs, et reçoit ensuite les événements en direct du tour en cours.

### Visualisation des runs terminés

Un utilisateur peut aussi consulter l'historique en cliquant sur une ligne 
de `RecentRuns` :

1. **Récupération** : le clic appelle l'endpoint du ticket-280 avec l'identifiant 
   du run en base SQLite
2. **Rejeu** : le frontend applique chaque événement dans `applyEvent` — le même 
   code que pour la WebSocket temps réel. L'état visuel se reconstruit entièrement 
   en quelques millisecondes, cartes comprises.
3. **Lecture seule** : la vue rouverte n'affiche ni bouton d'arrêt, ni champ de 
   message, ni chrono qui tourne. C'est un instantané interactif du passé, pas 
   un run vivant.

### Invariants du rejeu

Cette capacité de rejeu repose sur le fait que chaque événement porte assez 
d'information pour reconstituer l'état. Les `OrchestratorEvent` — conçus 
initialement pour le temps réel — servent tout aussi bien au rejeu historique : 
c'est la même sérialisation JSON, les mêmes champs, aucune adaptation.


## Gestion des événements en file (ticket-313)

Un mode file traite plusieurs tickets en séquence. Le pipeline enregistre l'historique complet de tous les événements (Pipeline log, SQLite) pour l'audit et la traçabilité. Mais côté interface, **chaque ticket affiche son propre état d'étapes**, vierge au démarrage.

À chaque nouveau ticket (`queue_progress`), les événements du ticket courant repartent de zéro :

- Les pastilles de `StageStrip` reflètent l'état du ticket **en cours**
- Le ticket suivant démarre avec une bande d'étapes vierge (production à faire, sécurité à venir, etc.)
- Le Pipeline log accumule tous les événements de tous les tickets et reste complet

### Rejouer un run fermé sans dupliquer le texte

Quand un utilisateur revient à un run depuis la Supervision, le serveur rejoue le contenu textuel accumulé. Un aller-retour entre deux runs recevrait le même rejeu deux fois. Pour prévenir une duplication visible, le client traite les événements replayed de manière à garder une trace fidèle du texte — ni doublon, ni perte.

### Gestion du budget en file

En mode autonome (un seul ticket), le plafond d'un run est `RUN_MAX_BUDGET_USD` (5$ par défaut). En mode file (plusieurs tickets), le plafond s'étend : `RUN_MAX_BUDGET_USD` × nombre de tickets de la file. Cela évite qu'une file longue s'arrête prématurément sur un plafond pensé pour le mode autonome.

Une requête peut surcharger ce calcul en fixant `budget_usd` : ce montant devient le plafond pour ce run, en autonome comme en file.

Quand le plafond est atteint, le run s'arrête et émet un événement portant `budget` comme raison.

## Gestion de l'état du frontend — store des runs (ticket-354)

L'état de chaque run vit dans un store externe (`frontend/src/hooks/runStore.ts`) utilisant `useSyncExternalStore`, pas dans un objet `etats` remonté jusqu'à `App`. Un événement d'un run redessine uniquement les composants qui l'affichent, réduisant drastiquement les re-renders inutiles.

**Sélecteurs** — Les composants ne lisent jamais le store directement :
- `useEtatRun(runId)` — Ne redessine que si le run change.
- `useListeRuns()` — Ne redessine que si la liste ou un statut change (pas sur `agent_token`).

**Optimisations** — `Sidebar`, `TicketCard`, `KanbanView` en `React.memo` avec props stables, pour éviter les re-renders en cascade. ADR-013 : la solution reste en React pur, sans Zustand.

## Caching des ressources et gestion de la visibilité fenêtre (ticket-356)

Quand l'utilisateur revient sur un ticket ou un projet déjà ouvert, l'application doit afficher immédiatement la donnée précédemment vue (pas d'écran de chargement), puis rafraîchir en fond. Parallèlement, le polling (rechargement périodique) doit cesser quand la fenêtre est cachée, pour économiser quota et CPU.

### Caching au niveau du module

`useResource(fetcher, initial, cle?)` peut accepter une clé optionnelle (chaîne). Avec clé :
- La dernière donnée obtenue est gardée dans un cache de niveau module (LRU, 100 entrées max)
- Au changement de `fetcher`, la données en cache est rendue **aussitôt** au composant, avec `loading: true`
- Un rafraîchissement part en fond ; quand il arrive, l'état est mis à jour sans défilement intempestif
- La clé inclut toujours l'id du projet, pour qu'une donnée d'un autre projet ne s'affiche jamais

Sans clé, `useResource` a le comportement actuel : changement de `fetcher` → rendu de `initial` immédiat, puis fetch.

Cette décision répond à deux cas d'usage :
1. Ouvrir un ticket, fermer le panneau, rouvrir le ticket → voir immédiatement les données
2. Cliquer d'avant en arrière dans un historique → pas d'écrans blanc

### Suspension du polling hors vue

`useFenetreVisible()` lit `document.visibilityState` et expose un booléen qui se met à jour sur `visibilitychange`. Les trois points de polling (`useTickets`, `useServices`, et le polling de statut PR dans `TicketCard`) utilisent ce hook pour :
- Suspendre leur intervalle quand `visibilitystate === 'hidden'`
- Relancer une requête immédiate au retour en avant-plan

Cette optimisation diminue significativement le nombre d'appels API quand plusieurs onglets ou fenêtres sont ouverts mais non actifs.


### Arrêt du polling pour PR réglées (ticket-365)

Une optimisation de ticket-365 raffine le mécanisme précédent. Quand la PR passe à `merged` ou `closed`, le composant `TicketCard` arrête le polling **définitivement** : l'appel `getPrStatus` n'est plus relancé, même quand la fenêtre redevient visible. Seules les PR `open` gardent le cycle pause/reprise (suspension fenêtre cachée, reprise à la réapparition).

Cette optimisation élimine les appels redondants sur les cartes dont la PR est réglée depuis longtemps.

## Vue Historique (ticket-427)

Chaque onglet du cockpit affiche une vue différente au centre : Tickets, Agents, Usage, Chat, ou Historique.

`CenterView.tsx` route vers le composant approprié selon le panneau actif (`panel`). L'onglet **Historique** rend `HistoriqueView`, qui remplace la liste de tickets pour montrer l'historique des runs du projet.

### Structure de HistoriqueView

La vue Historique offre deux modes, sélectionnables via un en-tête avec deux boutons :

1. **Détail du run** (défaut) : affiche le détail du run sélectionné ou le plus récent. Affiche le ticket, son titre, le verdict du run, le nombre de tours, et le fil complet du run rendu par `RunHistorique` (ticket-281). Sans run sélectionné : le plus récent ; sans aucun run : l'état vide.

2. **Tous les runs** : tableau filtrable de tous les runs du projet. Colonnes : ticket, titre, verdict, nombre de tours, coût, date. Filtres : « Tous », « Approuvés », « Refusés ou bloqués ». Le filtre « Plusieurs tours » garde seulement les runs avec `rounds > 1`. Un clic sur une ligne ouvre le détail de ce run.

### Interaction avec la colonne de gauche

La colonne de gauche (`RunHistory.tsx`) liste les runs du projet. Un clic sur un run **sélectionne ce run** dans l'état du cockpit (à côté du ticket sélectionné), ce qui met à jour `HistoriqueView` pour afficher son détail. Le sélecteur de run est distinct du sélecteur de ticket.

### Couleurs et statuts

Les verdicts des runs sont colorés selon ADR-026 : vert approuvé, ambre plusieurs tours, rouge refusé ou bloqué.

## Structure des fichiers de tickets

```
projects/{project_id}/tickets/
  todo/         ← prêts à être pris en charge
  in-progress/  ← codeur en cours
  in-review/    ← reviewer en cours
  done/         ← approuvés
  blocked/      ← 3 tours sans approbation
  archive/      ← > 30 jours en done
```

Chaque ticket = fichier Markdown avec frontmatter YAML :
```yaml
---
id: ticket-007
title: Frontend scaffold — Vite + React + Tailwind
type: feat          # feat | fix | chore | design | docs
status: todo
priority: high      # critical | high | medium | low
agent: codeur
depends_on: []
created: 2026-06
github_issue_url: https://github.com/...  # optionnel
---
Corps du ticket en Markdown...
```

Les tickets créés par lot depuis un plan conservent leurs critères d'acceptation : le corps du ticket inclut une section `## Critères d'acceptation` avec une case à cocher par critère (`- [ ] …`). Ce format est directement lisible par `_extract_criteria` et permet au validateur de juger chaque critère indépendamment.


### Extraction des critères d'acceptation

Les critères d'acceptation d'un ticket sont extraits du corps Markdown par le service `pipeline_text`. La section de critères commence dès qu'une ligne **commence** par `## Critères d'acceptation` (insensible à la casse, ignorant l'indentation). Les références au titre dans la prose — même entre backticks, même sur la même ligne — ne sont jamais prises pour un en-tête réel.

Chaque ligne non vide de la liste de critères devient un critère distinct. Un critère dont le texte cite le titre (ex. « Vérifier `## Critères d'acceptation` en début de ligne ») reste lisible et est compté normalement. Cette règle évite les faux positifs où une citation du titre de section dans le contexte ou la prose aurait fermé prématurément la section avant les vrais critères.

### Validation des tickets avant commit (ticket-433)

La fonction `verifier_tickets(racine_projet)` exécute les mêmes validations que `TicketService` au chargement, et renvoie une liste de problèmes — ou une liste vide si tous les tickets sont valides.

Elle signale :
- Un champ hors enum (ex. `type: invalid`) avec le chemin du fichier et le nom du champ
- Un fichier rangé dans le dossier qui ne correspond pas à son `status` (ex. `status: done` dans `todo/`)
- Deux fichiers portant le même `id`

Un `created` lu par YAML comme une date (ex. `2026-10-14`) est accepté.

Trois interfaces la proposent :
- **Endpoint** : `GET /api/v1/projects/{id}/tickets/check` renvoie `{ "valides": true, "problemes": [] }`
- **Commande Make** : `make check-tickets PROJET=<id>`
- **Script PowerShell** : `.\scripts\tessera.ps1 check-tickets <id>`

Elle s'intègre dans le workflow de vérification avant commit : si elle signale un problème, la branche locale n'est pas committée.

## Chat conversationnel (ticket-048, 225)

Une conversation libre sur un projet, distincte du pipeline : l'agent a le
contexte projet, lit et écrit les fichiers, et streame sa réponse.

| Méthode | Route | Rôle |
|---------|-------|------|
| `GET` | `/api/v1/projects/{id}/chat` | Liste des conversations |
| `GET` | `/api/v1/projects/{id}/chat/{conversation_id}` | Historique + coût d'une conversation |
| `WS` | `/api/v1/projects/{id}/chat` | Un tour de conversation, streamé |

**Plusieurs conversations (ticket-225)** : un projet peut avoir plusieurs conversations, listées et gérées par l'UI. L'utilisateur peut en créer une nouvelle (nouvel identifiant) ou reprendre une ancienne. La conversation `"default"` persiste si elle existe. Le frontend passe le `conversation_id` au backend pour chaque tour.

Trames WebSocket : `start`, `token`, `tool_use`, `done`, `budget_exceeded`,
`error`.

**Outils** : par défaut, `Read`, `Write`, `Edit`, `Glob`, `Grep`. **Aucun outil shell** —
un agent conversationnel exécutant des commandes arbitraires dans le dépôt de
l'utilisateur est une surface d'attaque refusée par le ticket. Dans un projet où
`worktree.compte_agent` est déclaré, le chat fonctionne sans aucun outil : il
répond en lisant le contexte CLAUDE.md, les tickets ouverts et les contraintes,
sans pouvoir lire ni modifier les fichiers du projet (ADR-094). L'interface
affiche un bandeau « Sans accès aux fichiers sur ce projet ».

**Cohabitation git (ADR-019)** : les écritures du chat sont commitées sur une
branche `chat-<horodatage>`, exactement comme un run de pipeline sur la branche
de son ticket. Sans ça, l'arbre resterait sale et le ticket suivant partirait
en `blocked` sans qu'aucun agent n'ait tourné (ADR-018). Hors compte agent,
si le chat n'écrit rien, ni branche ni commit ne sont créés.

**Coût** : `llm_max_budget_usd` borne *un appel*. Une conversation a son propre
plafond, `chat_max_conversation_usd` (défaut 2 USD), et son total cumulé est
affiché dans l'UI.

**Restriction des agents lancés depuis l'API en compte agent** : dans un projet où
`worktree.compte_agent` est déclaré, l'endpoint `POST /api/v1/agents/run` (et
`WS /api/v1/agents/stream`) refuse tout rôle sauf `github-sync` : seul le
pipeline a accès aux agents outillés (ticket-1051).

## OrchestratorEvents (WebSocket)

Dès la connexion, le serveur envoie un instantané du run (`RunActif`) :
- `ticket_id` et `ticket_titre` — permettent à la Supervision et à l'en-tête 
  du run d'afficher ces informations sans ouvrir le projet (ticket-286)
- `db_run_id` — identifiant du run en base SQLite, qui permet au frontend de 
  charger l'historique des événements enregistrés lors d'un rechargement 
  (ticket-325)
- `etapes_en_cours: string[]` — liste toutes les étapes actuellement en cours 
  d'exécution (ticket-289). Après l'audit sécurité, reviewer et validateur 
  peuvent tourner en parallèle : le client affiche les deux pastilles actives.

Quand `etapes_en_cours` ou `db_run_id` sont absents (runs lancés avant ces 
additions), les clients replient respectivement sur le champ `etape` et ne 
rechargent pas automatiquement l'historique enregistré.

Tout événement `ticket_status_changed` porte `ticket_titre` dès réception (ticket-324). Pour chaque ticket,
le titre est lu une seule fois du disque ; les événements ultérieurs sur le même ticket portent ce titre en cache,
économisant une lecture par événement.

Ensuite, les clients reçoivent des `OrchestratorEvent` au format JSON :

```json
{
  "type": "agent_started | agent_token | agent_tool_use | agent_done | branch_created |
           ticket_status_changed | test_result | security_audit_started |
           security_audit_done | validation_started | validation_done | 
           documentation_started | doc_updated | livraison_started | 
           run_closed | ci_merge_done | commit_created | pipeline_done | error",
  "agent": "codeur | reviewer | testeur | securite | validateur | doc-technique | doc-fonctionnelle | null",
  "ticket_id": "ticket-007",
  "data": { "round": 1, "token": "def foo", "status": "in-progress", "approved": true },
  "timestamp": "2026-06-20T14:30:00Z"
}
```

## Optimisation du streaming frontend (ticket-353)

Le streaming des tokens peut générer des centaines d'événements par seconde. Pour éviter que l'interface ralentisse, trois optimisations sont appliquées au frontend :

1. **Séparation des tokens** : `agent_token` ne va plus dans `events` ni `ticketEvents`. Le texte s'accumule dans `entries[…].tokens` comme avant. Les consommateurs d'événements lisent seulement les événements de contrôle (`pipeline_done`, `run_closed`, `queue_progress`, `pipeline_start`).

2. **Borne des événements** : au-delà de `MAX_EVENTS = 2000`, les plus anciens sont retirés pour préserver la mémoire. Les événements de contrôle sont **toujours conservés**, même au-delà du plafond, pour que les jalons du pipeline restent visibles dans l'historique.

3. **Regroupement par frame** : dans `useSupervision`, les messages WebSocket reçus sont mis en file et appliqués ensemble une fois par `requestAnimationFrame` (repli sur `setTimeout(…, 16)` hors navigateur), en un seul `setEtats` et un seul `setRuns` par lot. L'ordre d'application reste celui de réception. Un `snapshot` vide d'abord la file en attente avant d'appliquer l'état de référence.

Ces trois changements réduisent les rendus de plusieurs centaines par seconde à **un seul** par cycle d'image, tout en préservant la cohérence de l'état et la traçabilité des événements critiques.


## Compression Gzip des réponses volumineuses (ticket-1082)

Les listes de tickets peuvent être volumineuses : `/api/v1/projects/{project_id}/tickets` répond en JSON non compressé qui peut atteindre plusieurs Mo pour les gros projets (3 Mo observé pour 1 050 tickets). Sans compression, la latence approchait 2 secondes, dont 0,3 s seulement pour lire les fichiers depuis le disque.

Le middleware `ImageSafeGZipMiddleware` (dans `backend/src/tessera/utils/compression.py`) compresse toutes les réponses au-dessus de 1 Ko avec Gzip, **sauf les images**. Les images sont déjà compressées : les repasser en Gzip coûte du CPU sans gain appréciable. Le middleware inspecte le `Content-Type` pour identifier et exclure toutes les `image/*`.

Parallèlement, `list_tickets` retourne une `Response` avec le JSON pré-encodé par `model_dump_json()`, évitant la seconde validation de Pydantic. C'est un pattern courant pour les grosses listes : il vaut mieux encoder une seule fois que faire valider le schéma sur le volume complet.

Le middleware s'ajoute dans `main.py` au plus haut niveau et s'applique à tous les endpoints. Les WebSocket ne sont pas affectées : le middleware ASGI les laisse transparentes.

## Chargement dynamique du frontend (ticket-355)

Monaco et les composants centraux du panel d'édition (`Editor`, `DiffView`, `StatsView`, `ChatPanel`) ne sont plus chargés au démarrage global de l'application. Chacun utilise `React.lazy()` et `Suspense` pour se charger à la demande — la première ouverture du composant déclenche le chargement de son code source, pendant qu'un état de chargement sobre s'affiche (`zinc`, ADR-026).

La configuration de Monaco (`MonacoEnvironment`, `loader.config`, workers) s'initialise dynamiquement lors du premier rendu de l'éditeur, non lors du boot de l'application. Vite isole `monaco-editor` dans son propre chunk via `build.rollupOptions.output.manualChunks`, réduisant la taille du bundle initial et permettant au navigateur de l'ignorer jusqu'à sa première utilisation.

## Agents disponibles

| Rôle | Modèle | Usage |
|------|--------|-------|
| `codeur` | claude-sonnet-5-5 | Implémente les tickets feat/fix |
| `reviewer` | claude-sonnet-5-5 | Valide le code produit |
| `orchestrateur` | claude-sonnet-5-5 | Décompose les tickets complexes |
| `architect` | claude-sonnet-5-5 | Analyse architecturale |
| `project-creator` | claude-sonnet-5-5 | Crée de nouveaux projets |
| `github-sync` | — (pas de LLM) | Synchronise GitHub Issues → tickets |

**Skills fournis par défaut** : `codeur` et `architect` chargent `tessera:design-ui` au démarrage, qui impose une charte visuelle (couleurs, typographie, espacement) et les règles de l'ADR-026 à toute création d'interface.

## Communication inter-agents

Les agents ne se parlent pas directement.
L'Orchestrateur :
1. Passe le résultat du Codeur comme contexte au Reviewer
2. Injecte les feedbacks reviewer précédents dans le contexte du Codeur (tour suivant)
3. Décide du routing selon le verdict (`APPROVED` / `CHANGES_REQUESTED`)
4. Logue chaque transition dans `projects/{id}/memory/pipeline-log.md`
5. Persiste chaque run et event dans SQLite

## Mémoire des projets

```
projects/{project_id}/memory/
  decisions.md      ← ADRs, décisions d'architecture
  stack.md          ← versions, commandes, ports
  pipeline-log.md   ← historique des pipelines (auto-généré par l'Orchestrateur)
```

### Synchronisation des règles d'interface communes

L'IDE maintient une source unique de règles d'interface (`design/regles/regles-ui.md`) qui s'appliquent à tous les projets, sans réduire leur autonomie visuelle. Chaque projet reçoit une copie (`projects/<projet>/memory/regles-ui.md`) qu'il consulte comme repère, et sa charte locale (`memory/design.md`) peut la préciser.

Le script `scripts/regles_ui_sync.py` automatise cette synchronisation. Il lit la source, en calcule l'empreinte SHA256 (12 premiers caractères), puis pour chaque projet de `projects/` qui a un `memory/design.md` :

1. Écrit `memory/regles-ui.md` : en-tête avec l'empreinte, puis le texte source intégral
2. Pose ou remplace, juste après le premier titre de `design.md`, un bloc délimité qui renvoie à cette copie

Le bloc délimité (`<!-- regles-ui:debut -->` à `<!-- regles-ui:fin -->`) porte aussi l'empreinte. Un second passage ne modifie rien si tout est à jour ; après une modification de la source, le bloc et la copie portent la nouvelle empreinte et le bloc n'est pas dupliqué.

Usages du script :

```bash
python scripts/regles_ui_sync.py           # Synchronise tous les projets
python scripts/regles_ui_sync.py --projet alpha beta  # Projets nommés seul
python scripts/regles_ui_sync.py --check   # Vérifie sans écrire, sort code 1 si périmé
python scripts/regles_ui_sync.py --racine /autre/dossier  # Pour les tests
```

Un projet sans `memory/design.md` est ignoré. Le script n'écrit que des fichiers et ne lance aucune opération git.

## Ajout d'un nouveau type d'agent

1. Créer `agents/prompts/{role}.md` avec le system prompt
2. Ajouter l'entrée dans `projects/{project_id}/agents.json`
3. Ajouter le role dans l'enum `AgentRole` (`models/agent.py`)
4. Si pipeline custom : modifier `Orchestrator.run_pipeline()`

Pas besoin de modifier le reste du code.

---

## Schéma d'ensemble

```
┌─────────────────────────────────────┐
│      ✅ Tauri v2 Shell (Rust)       │
│  ┌─────────────────────────────┐    │
│  │  ✅ React UI (TypeScript)   │    │
│  │  Monaco · Ticket Board      │    │
│  │  Agent Stream · Sidebar     │    │
│  └──────────────┬──────────────┘    │
└─────────────────┼───────────────────┘
               │ HTTP / WebSocket
┌──────────────▼──────────────────────┐
│     Orchestrateur (FastAPI)         │
│                                     │
│  ┌─────────────┐  ┌───────────────┐ │
│  │  Routers    │  │   Services    │ │
│  │  projects   │  │  AgentRunner  │ │
│  │  tickets    │  │  Orchestrator │ │
│  │  agents     │  │  AgentRegistry│ │
│  │  agent_adm  │  │  Planner      │ │
│  │  orchestr.  │  │  GitClone     │ │
│  └─────────────┘  └───────┬───────┘ │
└──────────────────────────-┼─────────┘
                            │ Anthropic SDK
                    ┌───────▼───────┐
                    │  Claude API   │
                    │ (Sonnet 4.6 / │
                    │  Haiku 4.5)   │
                    └───────────────┘
                            │
               Filesystem (tickets/memory/)
               GitHub API (issues/PRs/clone)
```

### Flux d'un ticket

```
POST /orchestrator/run { project_id, ticket_id }
        │
        ├─ git checkout -b ticket-XXX-slug   (forkée de la ref de base)
        │
        ├─ Codeur (Claude) ──streaming──▶ WS /orchestrator/stream
        │       ↓ écrit réellement les fichiers
        ├─ git diff  →  c'est CE diff que relisent les agents suivants
        │
        ├─ Testeur            → exécute la suite de tests du projet
        ├─ Sécurité (OWASP)   → BLOCK si CRITICAL/HIGH  →  ticket → blocked/
        ├─ Reviewer (Claude)
        │       ↓ CHANGES_REQUESTED  →  retour Codeur (max 3 tours)
        │       ↓ APPROVED
        ├─ Validateur         → vérifie les critères d'acceptation un par un
        ├─ Doc-updater        → met à jour README / docs / CLAUDE.md
        │
        ├─ git commit
        │       ↓ approuvé      →  "<type>: ticket-XXX — <titre>"  + ref de base avancée
        │       ↓ non approuvé  →  "chore: ticket-XXX — unapproved work (<raison>)"
        │
        └─ PipelineResult { approved, rounds, final_status, branch, commit_sha }
```

> Quel que soit le verdict, le travail du codeur est commité sur la branche du
> ticket : rien n'est perdu, et l'arbre de travail reste propre pour le ticket
> suivant. Seul un ticket **approuvé** fait avancer la ref de base, de sorte
> qu'un plan de tickets séquentiels s'empile correctement sans jamais hériter
> du travail rejeté d'un ticket précédent.
## Design et maquettes

Chaque projet peut déclarer une maquette d'interface validée dans `design/maquette/` (fichiers `.dc.html` exportés depuis l'éditeur Claude Design). Quand la maquette existe, elle fait autorité pour :

- **Structure** : ordre des composants, hiérarchie visuelle
- **Espacements** : tailles, marges, padding
- **États** : hover, focus, disabled, et autres variantes
- **Couleurs** : chaque teinte définie dans la maquette devient un token de la charte CSS (`memory/design.md`)

Les textes affichés dans la maquette sont des données fictives, jamais du contenu à recopier. Les agents (codeur en premier, reviewer en validation) reproduisent d'abord la structure et les espacements de la maquette, puis y appliquent la charte de couleurs et typographie.

Le gabarit `fastapi-react` inclut un dossier `design/maquette/` avec un `README.md` qui explique ce rôle. Les nouveaux projets créés depuis ce gabarit ont donc la structure prête.

## Vue Bureau (ADR-058)

La vue `BureauView` affiche les pièces des projets avec leurs postes de travail.

- **`BureauView`** : conteneur principal qui monte un seul `setInterval` de 5 secondes via le hook `useSanteDuBureau`. Bascule automatiquement entre la grille (`Piece`) et la liste compacte (`Compact`) selon le nombre de projets.
- **`Piece`** : affiche une pièce complète avec cinq postes.
- **`PosteDeTravail`** : un poste unique, rendu comme un `button` avec `aria-label` décrivant le rôle et son état.
- **`Compact`** : rangée compacte d'un projet.

Les sprites sont tracés en SVG pixels. Aucune couleur hexadécimale n'apparaît dans `frontend/src/design/bureau/` — toutes les teintes utilisent des jetons `--sprite-*` dans `index.css`, avec états en `zinc`, `red`, `amber`, `green`, `blue`.

Les animations ne modifient que `transform` et `opacity`, et sont neutralisées sous `prefers-reduced-motion`. Dix pièces rendues produisent moins de 2 000 nœuds SVG.

## Mise en ligne (ADR-053, ticket-463)

> Conçue, pas encore construite : les tickets 464 à 472 la réalisent.

Tessera crée et relie les ressources en ligne d'un projet — Vercel, base de
données, Resend, Stripe, DNS Cloudflare — sur une **action explicite de
l'utilisateur** (`POST /api/v1/projects/{id}/provision`, puis un bouton « Mettre
en ligne »). Aucun agent du pipeline ne la lance, et aucun outil d'agent ne
l'expose.

### Garde des jetons

- Les jetons (`VERCEL_TOKEN`, `NEON_API_KEY`, `RESEND_API_KEY`,
  `STRIPE_API_KEY`, `CLOUDFLARE_API_TOKEN`) se lisent dans le `.env` de Tessera,
  par le backend seul (`config.Settings`). Ils ne sont jamais transmis à un
  sous-processus agent : `agent_sdk` les vide dans l'environnement du CLI, comme
  `ANTHROPIC_API_KEY`.
- Un hook `PreToolUse` refuse à `Read`, `Glob`, `Grep` et `Bash` le `.env` de
  Tessera (le chemin de `Settings.env_file`). Comme le contrôle d'écriture
  d'ADR-031, il attrape une erreur, pas une évasion : le vrai plafond d'un jeton
  est sa portée, pas ce hook.
- Un secret reçu d'une API (clé Resend, `whsec_…` Stripe, URL de base) passe
  **d'une API à l'autre** : il est écrit dans une variable Vercel de type
  `sensitive` et n'est ni stocké, ni loggé, ni renvoyé. Les événements de la
  mise en ligne ne portent que des noms d'étapes et des états.
- Le masquage des logs porte sur les valeurs des jetons configurés et sur tout
  secret reçu pendant l'appel. Une erreur de service se réduit au statut HTTP et
  au code d'erreur de l'API, jamais à son corps (qui peut répéter la valeur).
- La porte de push (ADR-048) traite les valeurs des jetons configurés comme des
  termes interdits : un jeton ajouté dans un diff arrête le push.

Cinq jetons gèrent l'accès aux services de mise en ligne : `VERCEL_TOKEN`, `NEON_API_KEY`, `RESEND_API_KEY`, `STRIPE_API_KEY`, `CLOUDFLARE_API_TOKEN`. Chacun est un champ `SecretStr` dans `config.Settings`, vide par défaut.

Le backend seul les lit et les stocke. Aucun agent ne les reçoit, aucun log ne les montre, aucun push ne les emporte. Les valeurs sont masquées dans les logs par `SecretRegistry`, et l'agent SDK vide ces variables de son environnement avant chaque appel.

Un hook `PreToolUse` refuse les outils `Read`, `Glob`, `Grep` et `Bash` qui tenteraient d'accéder au `.env` de Tessera (à la racine du dépôt). Pour `Bash`, le repérage lexical détecte les chemins ; il attrape une erreur, pas une évasion — voir ADR-031.

**Portée minimale et expiration** : chaque jeton doit être créé avec les permissions strictement nécessaires à son service (déployer pour Vercel, migrer pour Neon, etc.) et configuré avec une date d'expiration — la plupart des fournisseurs la supportent. Sans expiration, les jetons entrent dans `FORBIDDEN_TERMS` au moment du push, et le diff s'arrête si la valeur y apparaît (ADR-048, ADR-050).

### Portée minimale

| Service | Jeton | Limite |
|---|---|---|
| Stripe | clé restreinte | produits, prix, webhooks en écriture ; **mode test** par défaut |
| Vercel | jeton de compte | expiration obligatoire ; équipe limitée au scope du compte |
| Cloudflare | jeton d'API | `Zone.DNS` en édition, sur la seule zone du projet |
| Resend | clé d'API | création de domaines et de clés d'envoi |
| Neon | clé d'API | projets du compte |

Le mode réel de Stripe n'est jamais activé par Tessera : il suppose une clé
restreinte `live`, posée à la main, et une déclaration explicite
(`"stripe": {"mode": "live"}`).

### Déclaration par projet

Dans `agents.json`, un bloc `online` (distinct de `services`, qui désigne les
commandes locales d'ADR-042) ; `agents.json` reste interdit en écriture aux
agents (ADR-027) :

```json
"online": {
  "domain": "pronosti.fr",
  "resources": ["vercel", "database", "resend", "dns", "stripe"],
  "stripe": {
    "webhook_path": "/api/stripe/webhook",
    "events": ["checkout.session.completed"],
    "product": "Publication d'un événement",
    "price_cents": 990
  }
}
```

`webhook_path` et `events` sont obligatoires dès que `stripe` est listé : les
événements dépendent du code du projet, Tessera ne les devine pas.
`product` et `price_cents` sont facultatifs — un projet qui passe son prix en
ligne à Stripe n'a besoin ni de l'un ni de l'autre.

Deux clés facultatives règlent l'étape Variables :

```json
"online": {
  "domain": "kadoomi.com",
  "generate": ["BETTER_AUTH_SECRET", "CRON_SECRET"],
  "derive": {"BETTER_AUTH_URL": "https://{domain}"}
}
```

`generate` liste les secrets aléatoires (`secrets.token_urlsafe(32)`) ; sans
elle, le défaut reste `SESSION_SECRET` et `CRON_SECRET`. `derive` associe un nom
à une valeur calculée, `{domain}` étant remplacé par le domaine déclaré.
Dans les deux cas, une variable déjà présente dans Vercel n'est jamais
réécrite ; `NEXT_PUBLIC_APP_URL` reste posée comme avant. Une valeur générée
n'apparaît dans aucun log ni retour d'API.

Quand `resend` fait partie des ressources, l'étape Variables pose aussi
`RESEND_FROM_EMAIL`, l'adresse d'expéditeur, si elle est absente de Vercel. Par
défaut : `<Nom> <bonjour@<domaine>>`, où `<Nom>` est le nom du projet (premier
titre de son `CLAUDE.md`, à défaut son identifiant). Pour la surcharger,
déclarer la variable dans `derive` :

```json
"derive": {"RESEND_FROM_EMAIL": "Équipe <contact@{domain}>"}
```

La valeur de `derive` l'emporte ; une variable déjà présente n'est jamais
réécrite, et l'inspection (dry-run) la liste parmi les variables manquantes.
L'adresse n'est pas un secret : elle n'entre pas dans le registre des valeurs
masquées.

Une clé facultative règle le contrôle final :

```json
"online": {
  "domain": "kadoomi.com",
  "health_path": "/api/health"
}
```

`health_path` désigne une route du projet qui lit au moins une table et rend
200 si tout va bien. Elle doit commencer par `/`. Tessera ne l'écrit pas, et
n'applique pas les migrations : c'est le build du projet qui le fait. Sans
`health_path`, l'étape `health_check` contrôle seulement `https://<domaine>/`
et le dit dans son détail (`database not checked: declare health_path`).

Absent : pas de bouton, pas d'endpoint utile. Une ressource non listée n'est ni
créée ni contrôlée. Le nom du projet Vercel, de la base et de la clé Resend est
l'identifiant du projet.

### Étapes, dans l'ordre

1. **Projet Vercel** : trouvé par son nom, sinon créé et relié au dépôt
   `github_remote` ; le domaine est ajouté au projet.
2. **Base** : projet Neon trouvé par son nom, sinon créé ; `DATABASE_URL`
   écrite dans Vercel. Sans `NEON_API_KEY` (compte géré par l'intégration
   Vercel), l'étape passe `manual` : elle vérifie seulement que `DATABASE_URL`
   existe dans Vercel.
3. **Variables** : `NEXT_PUBLIC_APP_URL`, les secrets de `generate` (défaut
   `SESSION_SECRET`, `CRON_SECRET`), les valeurs de `derive` et, avec la
   ressource `resend`, `RESEND_FROM_EMAIL`, posés **seulement si absents**.
4. **Domaine Resend** : trouvé ou créé ; ses enregistrements DNS sont
   collectés, une clé d'envoi dédiée est créée et écrite dans Vercel.
5. **DNS** : les enregistrements demandés par Vercel et Resend sont publiés
   dans la zone Cloudflare. Sans Cloudflare déclaré, ils sont listés pour
   l'utilisateur (`manual`).
6. **Vérification Resend** : déclenchée après les DNS ; `pending` n'est pas un
   échec, une relance la relit.
7. **Stripe** : produit (trouvé par `metadata.tessera_project`) et prix (par
   `lookup_key`) s'ils sont déclarés, webhook (par URL) toujours ; le secret du
   webhook va dans Vercel.
8. **Redéploiement** : seulement si une variable a été écrite pendant la
   relance.
9. **Contrôle de santé** (`health_check`, avec `vercel`) : `GET
   https://<domaine><health_path>`, six essais espacés de 10 s le temps que le
   déploiement réponde. 200 : `done` ; autre statut ou délai dépassé : `failed`,
   avec le statut et les 200 premiers caractères de la réponse. Une base vide
   ou injoignable se voit donc le jour même.

### Reprise et idempotence

Aucun état local n'est écrit : **le monde est la source de vérité**. Chaque
relance lit d'abord chaque service (`inspect`), puis ne crée que ce qui
manque (`apply`). Une variable Vercel `sensitive` ne se relit pas : on n'en
contrôle que le nom, et on n'écrase jamais une valeur existante.

Une ressource trouvée en double refuse l'étape. Un secret qui n'est montré
qu'à la création (clé Resend, `whsec_…`) trouvé **sans** sa variable Vercel est
perdu : l'étape s'arrête en `needs_human` et nomme la ressource à supprimer
dans le tableau de bord, puis la relance la recrée. Tessera ne supprime jamais.
Une étape en échec arrête les suivantes ; les étapes déjà faites restent faites.

### Ce qui reste humain

Création des comptes, achat du domaine, activation du mode réel Stripe, et la
clé Stripe du **site** : l'API Stripe ne crée pas de clé, `STRIPE_SECRET_KEY`
du projet se pose donc à la main dans Vercel. Tessera en vérifie le nom
(`needs_human` s'il manque), jamais la valeur.

### Observation

Chaque étape émet `provisioning_step` (`nom`, `etat` : `done`, `skipped`,
`pending`, `manual`, `needs_human`, `failed` ; `todo` en lecture seule) sur le canal d'ADR-041. Un
verrou par projet, distinct de `RunLock` (la mise en ligne ne touche pas à
l'arbre), refuse une seconde mise en ligne simultanée avec un 409.

### Endpoints de provisioning

Les deux points d'entrée HTTP du plan :

- **`POST /api/v1/projects/{project_id}/provision`** : déclenche le plan en tâche de fond. Répond `202` sans attendre. Le plan s'observe sur `WS /api/v1/orchestrator/observe` (ADR-041). L'authentification exige `STATIC_TOKEN` si elle est renseignée.
- **`GET /api/v1/projects/{project_id}/provision`** : lit l'état du plan via `dry_run=True` — chaque étape appelle `inspect`, aucune `apply`. Utile pour vérifier l'état sans risque.

Le verrou de mise en ligne est distinct de `RunLock` : le même projet ne peut pas lancer deux provisioning en même temps. Une étape qui lève une exception libère le verrou et devient un événement `failed`. La réponse HTTP ne porte aucune trace d'appel ni de jeton (ADR-053).

Aucun module du pipeline (routers, services d'orchestration), du chat ni des agents n'importe `services.provisioning` : le provisioning reste isolé et utile seulement à l'utilisateur.

### Moteur de provisioning (ticket-465)

Package `services/provisioning/` : orchestrateur des étapes de mise en ligne, exécutées dans l'ordre déclaré dans le bloc `online` d'`agents.json`.

**Principes généraux**

- Aucun fichier d'état : le **monde est la source de vérité**. Les services eux-mêmes (via leurs API publiques) disent ce qui existe. Chaque relaunch relit tout.
- Chaque étape lit d'abord (`inspect`) pour déterminer s'il faut agir, puis crée le manquant (`apply`).
- Un échec (`failed`) ou demande d'intervention humaine (`needs_human`) arrête la suite sans annuler ce qui est déjà fait : idempotence garantie.

**Architecture**

- `StepState` (enum) : `todo`, `done`, `skipped`, `pending`, `manual`, `needs_human`, `failed`
- `StepResult` : état + détail (nom de ressource, instruction — jamais un secret)
- `ProvisioningStep` (Protocol) :
  - `name` — identifiant unique
  - `inspect(ctx)` — lit le monde, retourne un `StepResult` (lecture seule)
  - `apply(ctx)` — crée ce qui manque (jamais appelé en `dry_run`)
- `ProvisioningContext` : paramètres partagés (project_id, OnlineConfig, env_writer, DNS voulu, envs modifiés, DNS publié)
- `OnlineConfig` (Pydantic v2) : lit le bloc `online` d'`agents.json` (domaine, ressources, configuration Stripe)
- `ProvisioningPlan.run(ctx, dry_run)` :
  - `dry_run = true` → rend `todo` pour ce qui manque, n'appelle jamais `apply`
  - Si `skipped` → passe à la suivante
  - Sinon : appelle `apply`, continue
  - Si `failed` ou `needs_human` → arrête les suivantes (laisse au statut `todo`)
- `ServiceError(service, status, code)` : message limité au statut HTTP et au code d'erreur de l'API, jamais le corps de la réponse (qui peut contenir un secret)

**Observation**

Chaque appel à `inspect` ou `apply` émet un événement `provisioning_step` sur le WebSocket (ADR-041) :

- `step` — nom de l'étape
- `state` — le StepState obtenu
- `detail` — instruction ou nom de ressource créée
- **Invariant** : aucun secret du registre (`SecretRegistry`, ticket-464) ne figure dans `detail`

**Branchement des services**

Les tickets 466–470 implémentent chacun un `ProvisioningStep` pour un service (domaine, DNS, email, paiement…) et s'y branchent.

### Client Vercel (ticket-466)

Trois étapes coordonnées pour provisionner un projet Vercel :

1. **`vercel_project`** : trouve ou crée un projet par son nom, ajoute le domaine s'il manque, et verse les enregistrements DNS attendus dans `ctx.wanted_dns`.
2. **`variables`** : pose les variables d'environnement (`NEXT_PUBLIC_APP_URL`, `SESSION_SECRET`, `CRON_SECRET`) si elles sont absentes, en type `sensitive` sauf la variable publique. **Aucune variable existante n'est jamais réécrite** — c'est une garantie de sécurité (ADR-053).
3. **`redeploy`** : redéploie le dernier déploiement si une variable a été écrite (si `ctx.changed_env` n'est pas vide).

Idempotence garantie : rejouer le passage ne change rien si le projet, le domaine et les variables sont déjà en place. Les jetons et valeurs sensibles ne sont jamais loggés ni inclus dans les erreurs.

### Domaine www et redirection (ticket-502)

La mise en ligne ajoute automatiquement le domaine `www.<domaine>` au projet Vercel avec une redirection 308 vers le domaine principal (`<domaine>`). Cela évite que les visiteurs qui tapent `https://www.example.com` ne trouvent une page d'erreur NXDOMAIN.

L'étape `vercel_project` :
- Crée le domaine `www.<domaine>` s'il n'existe pas, avec `redirect` pointant vers `<domaine>` et `redirectStatusCode: 308`
- N'ajoute rien si le domaine déclaré commence déjà par `www.` (pas de `www.www.example.com`)
- Ajoute la recommandation DNS de Vercel pour le domaine `www` à `ctx.wanted_dns`, comme pour l'apex
- Laisse intouché un domaine `www` déjà configuré manuellement avec une autre cible

### Étapes Resend (ticket-468)

Deux étapes de configuration du domaine d'envoi dans l'API Resend, servant à la livraison des e-mails transactionnels.

**`resend_domain`** : cherche ou crée un domaine d'envoi dans Resend. À la création, l'API retourne ses enregistrements DNS (DKIM, SPF, DMARC) que l'étape range dans `ctx.wanted_dns` pour que le DNS soit publié avant vérification. Crée aussi une clé d'API limitée au domaine seul, nommée d'après le projet, et l'écrit dans Vercel sous `RESEND_API_KEY`. Idempotente : un domaine existant n'est pas recréé. Cas particulier : si une clé existe sans variable Vercel, l'étape rend `needs_human`, nomme la clé à supprimer, et n'émet aucun appel de suppression.

**`resend_verify`** : après publication du DNS, lance la vérification du domaine (`POST /domains/{id}/verify`). N'agit que si `ctx.dns_published` est vrai. Les statuts du domaine rendent : `verified` → `done`, en attente → `pending`, `failed` → `failed`.

L'ordre global est : domaine créé et enregistrements récupérés, DNS publié (ticket-469), puis vérification lancée. Dépend de ticket-466 (Vercel) et ticket-469 (DNS).
#### Inspection de l'étape de vérification Resend (ticket-506)

L'inspection (`dry_run=True`) de l'étape `resend_verify` rapporte l'état réel du domaine tel que le serveur Resend le connaît, sans déclencher d'appel au serveur :

- **Domaine au statut `not_started` ou sans statut** : `TODO` — la vérification doit être lancée
- **Domaine au statut `pending`, `partially_verified`, ou `temporary_failure`** : `PENDING` — des vérifications de DNS sont en cours (MX, TXT, etc.)
- **Domaine au statut `failed`** : `FAILED` — la vérification a échoué
- **Domaine au statut `verified`** : `DONE` — le domaine est vérifié

Ce comportement d'inspection diffère de l'application (`apply`) : l'inspection ne lit que l'état du domaine déjà connu sans le relancer, tandis que `apply` réexécute la vérification si nécessaire.

### Client Neon (ticket-467)

Le client Neon crée ou cherche un projet PostgreSQL chez Neon via l'API `https://api.neon.tech`. Localisation : `services/provisioning/neon.py`.

Même discipline d'erreurs et de logs que le client Vercel. Trois opérations :
1. **Chercher** un projet par nom (identifiant du projet)
2. **Créer** s'il n'existe pas
3. **Lire l'URI** de connexion et la passer à `env_writer.set_env("DATABASE_URL", …)` pour inscription dans `SecretRegistry`

L'URI de connexion n'apparaît jamais dans les logs, les événements, ni dans le corps d'une `ServiceError`. Seul le statut de l'opération est rapporté.

La docstring cite les pages de documentation Neon : projets, branches, URI de connexion.

### Étape database (ticket-467)

L'étape `database` du provisioning assure qu'un projet a une base de données PostgreSQL chez Neon et que `DATABASE_URL` est inscrit dans Vercel.

Flux :
1. Vérifier si `DATABASE_URL` existe dans Vercel
2. Si oui → retour `skipped`, sans appel à Neon
3. Si non, chercher un projet Neon portant le nom du projet Tessera
4. Si trouvé → lire l'URI ; si absent → créer, puis lire l'URI
5. Écrire `DATABASE_URL` dans Vercel → retour `done`

Cas particuliers :
- **Deux projets Neon portent le même nom** → collision détectée, rien n'est créé, retour `failed`
- **`NEON_API_KEY` vide** (clef API non renseignée) :
  - `DATABASE_URL` existe dans Vercel → retour `manual` (base fournie manuellement)
  - `DATABASE_URL` n'existe pas → retour `needs_human` avec instruction d'en fournir une ou de renseigner `NEON_API_KEY`

L'idempotence est garantie : un relancement immédiat ou après redémarrage retrouve la même base et ne la recrée pas.

L'étape ne supprime jamais de base, ne migre pas de schéma — c'est du ressort du projet lors de son déploiement.


### Client Cloudflare (ticket-469)

Gère les enregistrements DNS de la zone du projet. Le jeton `CLOUDFLARE_API_TOKEN` est limité à `Zone.DNS` en édition sur la seule zone du projet (ADR-053).

La zone est identifiée via `online.domain` dans la configuration de mise en ligne. L'achat du domaine et son ajout à Cloudflare restent humains. Les enregistrements DNS sont publics : leur nom, type et contenu peuvent être documentés sans restriction d'accès.

### Étape DNS (ticket-469)

Publie dans la zone Cloudflare les enregistrements demandés par les étapes antérieures (Vercel, Resend), listés dans `ctx.wanted_dns`.

**Comportement** :
- Chaque enregistrement est créé s'il n'existe pas à l'identique (type, nom, contenu)
- Les enregistrements identiques sont ignorés
- Aucun enregistrement n'est jamais modifié ou supprimé (pas d'appel DELETE)
- Deux enregistrements de même type et nom mais contenu différent déclenchent `needs_human` ; l'étape n'effectue aucune écriture

**Résultats possibles** :
- Succès : tous les enregistrements demandés existent (`ctx.dns_published = true`)
- `needs_human` : conflit détecté (même type/nom, contenu différent)
- `manual` : `CLOUDFLARE_API_TOKEN` absent ou `dns` non déclaré dans `online.resources` ; l'étape liste les enregistrements à ajouter manuellement

