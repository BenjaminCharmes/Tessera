# Configuration

Le backend Tessera écoute sur le port **8100**, jamais sur 8000 : ce dernier est le port par défaut d'uvicorn, et d'autres applications locales l'occupent souvent.

Toutes les variables sont dans `.env` (copie de `.env.example`) :

| Variable | Requis | Default | Description |
|----------|--------|---------|-------------|
| `LLM_PROVIDER` | | `agent_sdk` | `agent_sdk` (abonnement Claude) ou `anthropic_api` (crédits API) |
| `ANTHROPIC_API_KEY` | si `anthropic_api` | — | Clef API Anthropic — inutile en mode `agent_sdk` |
| `LLM_MAX_TURNS` | | `30` | Plafond d'allers-retours outil pour un agent (défaut global) |
| `LLM_MAX_TURNS_REVIEWER` | | `10` | Plafond d'actions du reviewer dans la boucle de révision |
| `LLM_MAX_TURNS_SECURITE` | | `30` | Plafond d'allers-retours outil pour l'audit de sécurité (lecture du projet hors diff) |
| `LLM_MAX_TURNS_PLAN` | | `25` | Plafond d'actions du tour de cadrage (planification de tickets) |
| `LLM_MAX_TURNS_REVIEWER` | | `10` | Plafond d'allers-retours outil pour le reviewer (lecture et critique du diff) |
| `LLM_MAX_TURNS_PLAN` | | `25` | Plafond d'allers-retours outil pour le tour de plan (lecture seule) |
| `LLM_MAX_BUDGET_USD` | | `2.0` | Plafond de dépense d'un seul appel agent. Un dépassement n'est plus une erreur : le run se termine non approuvé et commite son travail (ADR-037) |
| `LLM_DUREE_MAX_ROLE_TEXTE_S` | | `900` | Durée totale maximale d'un appel de rôle texte (validateur, sécurité, documentation), attente de créneau Ollama comprise (en secondes, `0` = aucune borne, ticket-518). Dépassée, l'appel est indisponible : le repli joue, et la ligne `<rôle>: repli vers …` s'écrit dans `pipeline-log.md` |
| `AGENT_SILENCE_MAX_S` | | `1200` | Délai maximum sans message du flux d'un agent avant interruption du processus (en secondes, ticket-381) |
| `BASH_SILENCE_MAX_S` | | `660` | Même borne, tant qu'un appel Bash attend son résultat : la limite du CLI plus une minute (ticket-957). 0 la désactive. |
| `CLOTURE_CLI_MAX_S` | | `30.0` | Après le résultat final d'un agent, attente maximale de la fermeture du flux du CLI, puis la réponse est rendue (ticket-1145). 0 : garde de silence jusqu'au bout. |
| `RUN_MAX_BUDGET_USD` | | `5.0` | Plafond de dépense d'un run autonome (`0` = aucun). En mode file, le plafond est multiplié par le nombre de tickets, sauf si la requête fixe `budget_usd` |
| `CHAT_MAX_CONVERSATION_USD` | | `2.0` | Plafond cumulé d'une conversation du chat |
| `KEEP_AWAKE_DURING_RUNS` | | `true` | Maintient le système éveillé tant qu'un run est ouvert (Windows uniquement — no-op ailleurs). L'écran peut s'éteindre ; seule la mise en veille du système est empêchée. Désactiver si un outil externe gère déjà la veille (ticket-394) |
| `IDE_WORKSPACE_DIR` | | `~/tessera-workspace` | Dossier des projets |
| `IDE_STATE_DIR` | | `%LOCALAPPDATA%\Tessera` (Windows); `~/.local/state/tessera` (macOS/Linux) | Dossier hors du dépôt pour l'état persistant de l'IDE (signalements en attente, journaux de lancement). Créé au besoin. Les logs du backend et Vite y vont dans un sous-dossier `logs/` |
| `IDE_WORKTREES_DIR` | | `~/.tessera/worktrees` | Racine des worktrees de run, `<projet>/<ticket>` dessous (ADR-056). Hors de tout dépôt ; la garder courte, Windows limitant la longueur des chemins. Ne sert qu'aux projets qui déclarent `worktree` dans `agents.json` |
| `IDE_WORKTREES_DIR_AGENT` | | `C:\ProgramData\Tessera\worktrees` | Racine des worktrees d'un projet à `worktree.compte_agent` quand `AGENT_USER` est renseigné : le CLI du compte ne résout pas les chemins du profil. Créée au premier usage, ACL sans héritage (SYSTEM et Administrateurs `F`, utilisateur du backend `M`) ; `agent doctor` la vérifie |
| `IDE_PROMPTS_DIR` | | `agents/prompts/` | Dossier des system prompts |
| `IDE_LOG_LEVEL` | | `INFO` | Niveau de log |
| `GITHUB_TOKEN` | | `""` | Token GitHub (sync issues, clone, PRs) |
| `GITHUB_REPO` | | `""` | Repo cible `owner/repo` |
| `GITHUB_BASE_BRANCH` | | `develop` | Base par défaut des PR ouvertes par l'IDE |
| `DIALOGUE_TIMEOUT_S` | | `300.0` | Délai après lequel un agent qui a posé une question reprend seul, en énonçant son hypothèse (ADR-025) |
| `REVIEWER_CONFIDENCE_THRESHOLD` | | `80` | Seuil de confiance (0-100) des remarques bloquantes du reviewer : un refus dont toutes les remarques portent un score inférieur est lu comme une approbation avec remarques. Une remarque sans score garde le refus ; 0 désactive le filtre (ticket-574) |
| `ATTENTE_FUSIONNABILITE_MAX_S` | | `300` | Délai maximum d'attente pour le calcul du statut fusionnable d'une PR avant abandon de la tentative de merge (en secondes, ticket-384) |
| `ATTENTE_MERGE_MAX_S` | | `2700` | Délai maximum d'attente du merge du ticket précédent en file sur `merge_without_ci` (en secondes, ticket-382, ticket-1098). Aligné sur le watcher d'ADR-065 pour permettre aux dépendants d'attendre une livraison en cours. |
| `CI_GRACE_S` | | `300` | Délai de grâce avant de conclure que les checks CI ne s'enregistreront pas (`none` → achèvement). Si des workflows sont déclarés dans le dépôt, le statut reste `pending` jusqu'à `attente_ci_max_s` (ticket-405) |
| `IDE_DB_PATH` | | `tessera.db` | Base SQLite des runs, coûts et événements |

| `SECRETS_SOURCE` | | `auto` | Mode de lecture des neuf secrets du coffre du système : `auto` (coffre s'il répond, sinon `.env` avec avertissement), `coffre` (refus sans coffre), `env` (jamais de coffre, CI/Docker). |
| `OLLAMA_MAX_CONCURRENT` | | `1` | Nombre maximum de requêtes parallèles au serveur Ollama. Au-delà, les requêtes attendent leur créneau |
| `FORBIDDEN_TERMS` | | `""` | Termes interdits au push et en CI, virgules comme séparateurs. Correspondance insensible à la casse, accents normalisés (ADR-048, ADR-050). |
| `VERCEL_TOKEN` | | `""` | Jeton Vercel pour déployer. Portée minimale : `read` sur les projects, `write` sur les deployments. À définir avec une date d'expiration. |
| `VERCEL_TEAM_ID` | | `""` | Identifiant du team Vercel (trouvé dans les settings du team). Utilisé par le client Vercel pour créer ou chercher des projets. |
| `NEON_API_KEY` | | `""` | Clef API Neon pour les migrations de base. Portée minimale : `read_only` sur les branches. À définir avec une date d'expiration. |
| `NEON_ORG_ID` | | `""` | Identifiant de l'organisation Neon qui porte les projets. Vide : lu sur le compte s'il n'a qu'une organisation ; avec plusieurs, l'étape « base » demande de le renseigner. |
| `RESEND_API_KEY` | | `""` | Clef API Resend pour les e-mails transactionnels. Portée minimale : `sending_access`. À définir avec une date d'expiration. |
| `STRIPE_API_KEY` | | `""` | Clef API Stripe (secrète). Portée minimale : permissions de paiement. À définir avec une date d'expiration. |
| `CLOUDFLARE_API_TOKEN` | | `""` | Jeton Cloudflare pour la gestion des domaines et du cache. Portée minimale : droits sur la zone. À définir avec une date d'expiration. |
| `OLLAMA_BASE_URL` | | `http://127.0.0.1:11434` | URL du serveur Ollama pour les modèles locaux (rôles de jugement uniquement) |
| `OLLAMA_MAX_CONCURRENT` | | `1` | Nombre maximum de requêtes parallèles au serveur Ollama. Au-delà, les requêtes attendent leur créneau |
| `OLLAMA_SLOT_WAIT_S` | | `30` | Délai maximum d'attente pour un créneau chez le serveur Ollama avant basculement sur le repli (en secondes) |
| `OLLAMA_COOLDOWN_S` | | `600` | Durée du repos du serveur Ollama après un dépassement de délai, avant nouvelle tentative (en secondes) |
| `STATIC_TOKEN` | | `""` | Si renseignée, **toutes** les requêtes — HTTP et WebSocket — exigent le token (voir ci-dessous). Vide, l'API est ouverte : `make dev` et `make run` ne la servent que sur `127.0.0.1` |
| `ALLOWED_HOSTS` | | `""` | Noms de `Host` admis en plus du loopback, séparés par des virgules (voir ci-dessous). Vide : `127.0.0.1`, `localhost` et `[::1]` seuls |
| `ALLOWED_ORIGINS` | | `""` | Origines admises en plus des défauts pour ouvrir une WebSocket, séparées par des virgules. Défauts : `localhost` et `127.0.0.1` sur les ports `5173` à `5176`, et les origines Tauri (voir ci-dessous) |
| `KEEP_AWAKE_DURING_RUNS` | | `true` | Maintient le système éveillé tant qu'un run est ouvert (Windows uniquement — no-op ailleurs). L'écran peut s'éteindre ; seule la mise en veille du système est empêchée. Désactiver si un outil externe gère déjà la veille (ticket-394) |

## Coffre du système et secrets (ADR-073)

Neuf secrets — `ANTHROPIC_API_KEY`, `GITHUB_TOKEN`, `VERCEL_TOKEN`, `NEON_API_KEY`, `RESEND_API_KEY`, `STRIPE_API_KEY`, `CLOUDFLARE_API_TOKEN`, `STATIC_TOKEN`, `FORBIDDEN_TERMS` — vivent dans le coffre du système (Credential Manager Windows, Keychain macOS, Secret Service Linux) plutôt que dans `.env`. Le backend lit en cet ordre : variable d'environnement, coffre, `.env`.

**Migration** : `./scripts/tessera.ps1 secrets migrer` (ou `python -m tessera.coffre_cli migrer`) transfère les secrets de `.env` au coffre et les y efface, sans jamais les laisser en clair dans un fichier temporaire. Les sous-commandes `set <NOM>`, `supprimer <NOM>` et `lister` gèrent les entrées individuellement.

**Masquage** : tous les secrets sauf `FORBIDDEN_TERMS` sont masqués dans les logs (8 secrets) et vidés de l'environnement du CLI. `FORBIDDEN_TERMS` reste une liste ; elle n'est jamais masquée.

**Lecture en worktree** : le hook `pre-push` lit `FORBIDDEN_TERMS` via le backend au lieu de `.env` directement, ce qui fonctionne depuis tout worktree et depuis la CI.

**Agents** : aucun agent ne peut lancer les commandes qui lisent le coffre (`keyring`, `cmdkey`, `vaultcmd`, `secret-tool`, etc.). Une garde lexicale les refuse.

## Budget et limites

En file, Tessera applique deux contrôles de budget :

- **Par ticket** (entre deux tours) : la dépense du ticket courant ne doit pas dépasser `RUN_MAX_BUDGET_USD`. Si ce seuil est atteint, le ticket repasse en `todo` avec raison « budget » et sort de la file (ticket-386).
- **Par file** (entre deux tickets) : la dépense cumulée de tous les tickets ne doit pas dépasser `RUN_MAX_BUDGET_USD` × nombre de tickets (ou la valeur de `budget_usd` si fixée dans la requête). Si ce seuil est atteint, la file s'arrête.

Le message d'arrêt affiche toujours le montant dépensé et le plafond, par exemple `file interrompue : plafond de dépense (15,24 $ / 15,00 $)` (ticket-386).

## `STATIC_TOKEN`

Renseigné, le token protège chaque route, `OPTIONS` (préflight CORS) et
`/health` exceptés :

- **HTTP** : en-tête `Authorization: Bearer <token>`, sinon `401` ;
- **WebSocket** : le même en-tête, ou `?token=<token>` dans l'URL — un
  navigateur ne peut pas poser d'en-tête sur `new WebSocket(url)`. Sans
  token valide, la connexion est fermée avec le code `4401`.

Le frontend lit la même valeur dans `frontend/.env.local` :

```bash
VITE_STATIC_TOKEN=<token>
```

Sans elle, une UI face à un backend protégé ne reçoit que des `401`.

**À savoir** : passé en `?token=`, le token apparaît dans les logs d'accès
uvicorn et dans tout proxy sur le chemin. Le Bearer HTTP n'y apparaît pas.
`VITE_STATIC_TOKEN` est inliné dans le bundle : c'est un secret partagé
entre le poste et son backend, pas un mécanisme de comptes.

## `ALLOWED_HOSTS`

Un middleware refuse, avant le contrôle du token et même quand `STATIC_TOKEN`
est vide, deux choses qu'une page web visitée par l'utilisateur pourrait tenter
sur l'API locale :

- **un `Host` étranger** (rebond DNS) : le nom, port retiré, doit être
  `127.0.0.1`, `localhost`, `[::1]` ou l'un des noms de `ALLOWED_HOSTS`
  (`ALLOWED_HOSTS=tessera.lan,poste.local`). Sinon : `403` en HTTP, fermeture
  de la WebSocket ;
- **un `Origin` étranger** : s'il est présent, il doit être admis.
  - *WebSocket* : seules les origines déclarées passent — `http://localhost:<port>`
    et `http://127.0.0.1:<port>` pour les ports `5173` à `5176`, les origines de
    l'app Tauri (`tauri://localhost`, `http://tauri.localhost`,
    `https://tauri.localhost`), et celles de `ALLOWED_ORIGINS`. Une page servie
    sur un autre port loopback — une app qu'un agent a écrite — est fermée en
    code `4403` : elle ne peut ni observer les runs ni répondre à un agent.
  - *HTTP* : toute origine loopback (tout port) ou Tauri ; sinon `403`. Le
    préflight CORS, qui n'admet que `http://localhost:5173`, garde les autres
    pages hors des requêtes JSON.

`ALLOWED_ORIGINS` s'ajoute à ces défauts, origines complètes séparées par des
virgules (`ALLOWED_ORIGINS=http://tessera.lan:5173,http://localhost:5199`) ;
vide par défaut.

Sans `Origin` (curl, outils, tests), la requête passe. `/health` reste ouvert.
Le contrôle ne protège pas contre un processus local : le loopback reste de
confiance. Servir l'API sous un autre nom exige de le déclarer ici.

## Ollama

Quand plusieurs runs lancent des appels au serveur Ollama simultanément, l'IDE les
sérialise pour éviter la compétition pour le modèle et la mémoire. Si le serveur
ne peut pas traiter une requête assez vite, l'IDE bascule automatiquement sur le
repli Claude pour ne pas bloquer le run.

| Variable | Requis | Default | Description |
|----------|--------|---------|-------------|
| `OLLAMA_BASE_URL` | | `http://127.0.0.1:11434` | Adresse du serveur Ollama |
| `OLLAMA_MAX_CONCURRENT` | | `1` | Nombre maximum de requêtes parallèles au serveur Ollama (sérialisation par serveur) |
| `OLLAMA_SLOT_WAIT_S` | | `30` | Délai d'attente maximum pour un créneau disponible. Au-delà, le serveur est considéré saturé et le repli prend le relais (en secondes) |
| `OLLAMA_COOLDOWN_S` | | `600` | Après un dépassement du délai de lecture, le serveur est marqué lent pendant cette durée ; tout appel lève `ProviderIndisponible` aussitôt, sans requête (en secondes) |

## Application desktop (Tauri)

Le frontend packagé est servi depuis `tauri://localhost`, où rien ne répond
sur `/api/v1` : l'origine du backend est figée **au build** par Vite.

| Variable | Où | Default | Description |
|----------|----|---------|-------------|
| `VITE_API_URL` | `frontend/.env.production` | `http://127.0.0.1:8100` | Origine du backend pour les appels REST, WebSocket et fichiers. Vide en dev : les URL restent relatives et le proxy Vite les résout |
| `TESSERA_BACKEND_DIR` | environnement de l'app | `../../backend` (résolu à la compilation) | Dossier depuis lequel l'app release lance `uv run uvicorn … --host 127.0.0.1`. À renseigner dès que l'app ne vit plus à côté de ses sources |

Le shell desktop n'a aucune commande fichier à lui : tout accès disque passe
par `routers/fs.py`, qui refuse les chemins hors workspace (ADR-040). Le
backend Python n'est pas embarqué dans le bundle : la machine doit avoir `uv`.

## Commandes de développement

Le backend écoute sur le port **8100**, et non sur 8000 : 8000 est le port par
défaut d'uvicorn, déjà pris par d'autres applications locales. Le proxy Vite
(`frontend/vite.config.ts`), l'app Tauri et `scripts/tessera.ps1` suivent ce
port.

```bash
make setup         # Initialisation complète (première fois)
make install-hooks # installe le hook pre-push de contrôle des termes interdits
make dev           # Lance FastAPI sur http://localhost:8100
make dev-frontend  # Lance Vite sur http://localhost:5173
make tauri-dev     # Lance l'app desktop Tauri (nécessite make dev)
make tauri-build   # Build production (.app distributable)
make test          # Tests Python (pytest)
make test-fast     # Tests Python rapides
make test-coverage # Rapport de couverture backend + frontend
make lint          # Type-check mypy
make openapi       # Régénère docs/openapi.json si des routes ou modèles de réponse changent
make check-tickets # Valide les tickets d'un projet (usage: make check-tickets PROJET=<id>)
make clean         # Supprime les caches
```

Tests frontend :

```bash
cd frontend
npm run test          # Vitest unit tests
npm run test:coverage # Rapport de couverture
npm run test:e2e      # Playwright E2E (5 flows, nécessite npm run dev)
```

## MAX_PARALLEL_TEST_RUNS

Par défaut, `2`. Nombre maximum de suites de tests qui peuvent tourner en parallèle sur la machine.

Quand plusieurs files lancent des tests en même temps sur des projets différents, ce réglage les met en file d'attente : seul `MAX_PARALLEL_TEST_RUNS` tests avancent à la fois. Les autres attendent leur créneau. Le log du pipeline affiche « testeur: en attente d'un créneau de test » quand un testeur attend son tour.

Mettre la valeur à `0` ou moins désactive la borne — tous les tests tournent en parallèle, ce qui peut surcharger la machine quand plusieurs files tournent simultanément.

