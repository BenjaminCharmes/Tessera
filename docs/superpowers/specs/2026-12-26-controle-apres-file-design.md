# Le contrôle après file (ADR-101)

Conception du ticket-1134. Aucun code n'est écrit ici : les tickets 1136 à 1140
portent l'implémentation et la mesure.

## Le problème et le principe

Du 21 au 26/12, environ 380 tickets sont passés sur quatorze projets. Le contrôle manuel
de la session ide-core a trouvé, presque partout, des défauts que reviewer et validateur
avaient approuvés : ils lisent un diff, le défaut se voit sur l'app servie ou dans
l'interaction entre deux tickets (Devinoo : 10 tests e2e cassés sur 34 ; Kadoomi : un
« Annuler » sans effet ; Carrière : quatre fonctions d'IA en 502 ; portfolio : une ligne
de contact hors écran sous 380 px).

Principe : **ce qui est mécanique, Tessera le fait ; ce qui demande un regard, le
`controleur` le fait ; et rien ne gouverne tant que la mesure n'a pas parlé.** Les suites
tournent sans modèle, leur échec est un défaut sans appel. Le `controleur` ne lit que
ce qu'elles ne voient pas : chaque ticket de la file, à l'écran.

Ce que le spec **ne tranche pas** : le seuil de gravité qui vaut « bloquant » pour un
projet donné (déclaré par l'humain), l'adoption du mode `bloque` (une décision humaine,
après la mesure), le correctif automatique en PR (V2, voir § 4).

## 1. Quand

**À la fin de la file, après que `CIWatcher` a mergé ou bloqué toutes les PR de la file**
(ADR-051, ADR-065). Avant, l'app servie ne contiendrait pas ce que la file a livré.

- **Pas à chaque release.** La release `develop` → `main` ne relance pas le contrôle : elle
  **lit** le dernier rapport. Elle exige que ce rapport porte sur le SHA de tête de
  `develop` (ou sur un ancêtre dont seuls des commits de rangement ont suivi, ADR-039) et
  que son verdict ne soit pas `BLOQUANT` ni `NON_JUGE` sans levée. Un contrôle par release
  doublerait le coût sans rien voir de plus : rien n'est entré dans `develop` depuis.
- **Un déclenchement manuel** reste possible (`POST /orchestrator/controle`), pour une
  retouche faite à la main hors file.
- **Run de type `controle`** (comme `supervision`, ADR-080), jamais pendant une file.
  Il prend le `RunLock` du projet (ADR-038).
- **Une file qui démarre pendant le contrôle** reçoit le 409 habituel, qui nomme le
  contrôle en cours : pas de file d'attente (ADR-038). Le contrôle est borné en durée (§ 5),
  donc l'attente l'est aussi ; un humain peut l'annuler, il se clôt alors `NON_JUGE`.
- **Il contrôle un SHA, pas une branche** : `origin/develop` résolu à l'ouverture, worktree
  sous `IDE_WORKTREES_DIR/<projet>/controle-<file>` (ADR-056). Un merge ultérieur
  n'entre pas dans le contrôle en cours.
- **Une file sans aucun ticket approuvé et mergé** ne déclenche rien.

## 2. Sous quel compte et avec quels outils

- **Sous le compte agent** (ADR-083, ADR-085) quand le projet déclare
  `worktree.compte_agent` : le CLI du `controleur`, les suites et l'app servie. Environnement
  bâti de zéro, `PATH` limité à `C:\ProgramData\Tessera\toolchain\` (ADR-086), profil
  jetable (ADR-087), window station dédiée (ADR-089). Aucun repli (ADR-037).
- **Le navigateur est l'inconnue.** ADR-089 le disait : « Playwright peut refuser une
  station non interactive », et le ticket-1023 ne l'a pas essayé ; le compte n'a pas de
  navigateur. D'où le **ticket-1136, preuve réelle, avant tout câblage** : Playwright piloté
  depuis la toolchain, **Edge** (`channel: "msedge"`, déjà sur le poste, sans téléchargement
  de binaire) en `headless`, sous le compte, sur la station dédiée, capture d'une page.
  Si Edge refuse, deuxième essai : un Chromium de Playwright posé dans la toolchain par
  `agent setup` (écriture à l'utilisateur, lecture-exécution au compte, comme node et uv).
  Si aucun ne tient : le contrôle reste `NON_JUGE` et ne tourne pas ; **aucun repli sur
  la session de l'utilisateur** (`WinSta0\Default`).
- **Ports.** L'app d'un projet part sur un port libre que Tessera choisit (jeton `{port}`,
  comme ADR-062), lié à `127.0.0.1`, sans jamais tuer un processus. Un projet à deux
  services (API et front) déclare deux jetons : `{port}` et `{port_api}`. Le navigateur ne
  joint que `127.0.0.1` ; le réseau sortant du compte n'est pas fermé (ADR-083), la
  consigne du `controleur` interdit tout autre hôte.
- **Outils du `controleur`** : `Read`, `Glob`, `Grep`, `Bash` (sous le compte, pour
  piloter Playwright), `Write` borné à `memory/controles/**` et `tickets/todo/**` du
  projet. Ni `WebFetch` ni `WebSearch`. Aucune commande git ou `gh` (ADR-067). Les
  captures vont hors du dépôt (ADR-021), dans un dossier de scratch du run.

## 3. Données : jamais une base réelle

Règle : **le contrôle ne sert une app que sur des données que Tessera a fait naître pour
lui.** Rien ne se devine ; sans déclaration, rien ne tourne.

Déclaration, dans `agents.json` (écrite par un humain : `agents.json` se refuse aux agents) :

```json
"pipeline": {
  "controle_apres_file": {
    "mode": "observe",
    "demarrage": {"commande": "npm run dev -- --port {port}", "delai_s": 120},
    "donnees": {
      "creation": "uv run python scripts/donnees_de_controle.py {dossier_donnees}",
      "env": {"DATABASE_URL": "sqlite:///{dossier_donnees}/controle.db"}
    },
    "suites": [{"nom": "backend", "commande": "uv run pytest -q"}],
    "ecrans": ["/", "/reglages"],
    "largeurs": [390, 768, 1536, 1920],
    "budget_usd": 8,
    "duree_max_min": 45
  }
}
```

- `{dossier_donnees}` est un dossier **neuf**, sous le scratch du run, hors du dépôt. Le
  script `creation` est un fichier **du projet**, versionné, qui fabrique la base à partir
  de données inventées. Pas de dump, pas de copie d'une base : le script n'a pas d'argument
  autre que ce dossier.
- **L'environnement de l'app est bâti de zéro** (ADR-085) : seules les variables de `env`
  y entrent. Le `.env` du projet n'est pas lié dans le worktree de contrôle : `populate`
  n'y lie que `node_modules` et `.venv` (ADR-056), jamais un fichier de configuration ni
  une base. Une valeur de `env` qui nomme un chemin hors de `{dossier_donnees}` ou une
  URL qui n'est pas `127.0.0.1` refuse la déclaration.
- **Finances, Freelance, Carrière** (bases réelles lues par leur propriétaire) : le compte
  agent n'a aucun droit sous `C:\Users` ; la base réelle lui est donc illisible, et la
  déclaration ne la nomme jamais. Un projet marqué `donnees_reelles: true` **sans** script
  de création est refusé : porte fermée, pas de contrôle (ADR-037).
- **Un service externe** (IA, paiement, mail) : l'app tourne avec des clés absentes, et le
  défaut « 502 en vrai » de Carrière se verrait comme un 502 d'une route sans clé. Pour
  juger ces fonctions, le projet déclare un **double local** dans son script ; sinon le
  `controleur` marque l'écran « non vérifié : service externe » dans `non_verifie`, et le
  verdict ne peut pas être `OK` sans une ligne qui le dise.
- **Les suites** tournent sous le même compte, sur le même worktree et la même base neuve.
  Quand le projet a des tests de bout en bout, ils en font partie : c'est le trou que la
  CI de release ne couvre qu'une fois par jour (le 02/11, la CI des dépôts privés a été
  limitée à la PR `develop` → `main`).

## 4. Ce qu'il rend

**Un rapport**, `memory/controles/<file>-<sha7>.md` du projet (versionné ou local selon
`artifacts`, ADR-023), et un **verdict structuré** que Tessera lit, jamais le texte
(ADR-061) :

```python
class DefautControle(TypedDict):
    id: str
    ticket_origine: str | None       # ticket de la file qui l'a fait naître, sinon None
    gravite: Literal["bloquant", "majeur", "mineur"]
    ecran: str
    largeur_px: int | None
    reproduit: bool                  # deux fois, depuis un état propre
    preuve: str                      # étapes + nom de la capture ; vide = pas de preuve

class TicketControle(TypedDict):
    ticket: str
    tenu: Literal["oui", "non", "non_verifie"]
    preuve: str

class VerdictControle(TypedDict):
    verdict: Literal["OK", "A_RELIRE", "BLOQUANT"]
    suites: list[ResultatSuite]      # rempli par Tessera, pas par le modèle
    tickets: list[TicketControle]
    defauts: list[DefautControle]
    non_verifie: list[str]
```

- **`NON_JUGE`** n'est jamais énoncé par le modèle : c'est Tessera qui le pose (appel en
  échec, sortie absente ou hors schéma, app qui ne démarre pas, navigateur introuvable,
  budget ou durée épuisés, ticket de la file sans entrée dans `tickets`).
- **Règles de lecture**, en code, pas dans le prompt : une suite rouge fait `BLOQUANT` ;
  un défaut `bloquant` sans `reproduit` ni `preuve` **descend en `majeur`** (c'est la
  réponse aux faux positifs : sans preuve, il ne bloque pas) ; `OK` avec un ticket
  `non_verifie` sans ligne dans `non_verifie` devient `A_RELIRE`.
- **Visible** : événement `controle_termine` sur la WS d'observation (ADR-041), pastille
  de verdict sur la file dans `RunView`, lien vers le rapport.
- **Correctifs** : en V1, le `controleur` écrit **une fiche** par défaut (`tickets/todo/`,
  type `fix`, `priority` selon la gravité, `depends_on: []`), jamais de code. Elle passe
  ensuite le pipeline complet, avec ses gardes (audit, reviewer, validateur). Raison :
  un agent qui édite du code hors pipeline est un chemin de livraison de plus
  (ADR-030). **V2**, seulement si la mesure montre que les fiches sont justes : un
  correctif « petit » (au plus trois fichiers et soixante lignes) livré par
  `livrer_intervention`, PR seule, jamais mergée (ADR-080). Ce n'est pas tranché ici.
- **Ce qui arrête quoi**, uniquement en `mode: bloque` :

| verdict | file suivante du projet | release `develop` → `main` |
|---|---|---|
| `OK` | libre | libre |
| `A_RELIRE` | libre | libre, rapport affiché |
| `BLOQUANT` | refusée (409, motif nommé) | refusée |
| `NON_JUGE` | libre | refusée |

  Une panne du contrôle ne gèle pas les files (elle ne dit rien du code) mais ferme la
  release : il n'a pas jugé (ADR-039). En `mode: observe`, rien ne s'arrête et le tableau
  est affiché comme un avis.
- **Un humain passe outre** : `POST /api/v1/controles/{id}/lever` avec un motif d'au moins
  vingt caractères et un `Origin` déclaré (ADR-075). La levée s'écrit dans le rapport
  et dans `memory/pipeline-log.md`, vaut pour **ce SHA** seulement, et un contrôle ultérieur
  la remplace. Aucun agent n'appelle cette route (ADR-031). Un défaut jugé à tort se
  consigne en `faux_positif: true` : il alimente la mesure (§ 6).

## 5. Qui juge

- **Rôle `controleur`**, déclaré dans `agents.json` (fichier protégé : un humain l'écrit),
  prompt `agents/prompts/controleur.md` (écrit par le ticket-1138).
- **Modèle** : Sonnet 5.5 au départ (le gros du travail est mécanique et la sobriété pèse),
  contre Opus 5.5 dans la mesure du § 6 ; le gagnant s'adopte par ADR, pas par ce spec.
  `provider: agent_sdk`, car le jugement passe par des images.
- **Budget et durée** : le projet déclare `budget_usd` et `duree_max_min`. Plafonds posés
  par Tessera, qu'une déclaration ne dépasse pas : **15 $ et 60 minutes** (le contrôle
  manuel a pris de 20 à 60 minutes). Le coût estimé est affiché pendant le run ; à 80 % du
  budget, le `controleur` reçoit l'ordre de conclure ; au plafond, l'appel s'interrompt et
  le run se clôt `NON_JUGE` avec ce qui est déjà écrit. Le coût entre dans le total du
  mode autonome (ADR-020).
- **Échec fermé** (ADR-037, ADR-039) : toute exception, provider indisponible, sortie
  illisible, hors schéma ou contradictoire → `NON_JUGE`, rapport écrit avec la cause,
  run `blocked` avec commit. Une contradiction (un défaut `bloquant` dont la note dit
  « sans effet ») se lit comme ADR-098 : une seule seconde question, définitive.
- **Il n'écrit nulle part ailleurs** : `memory/controles/**` et `tickets/todo/**` ; un diff
  hors de ces chemins met le run en `blocked` (ADR-084). Il ne voit ni `.env` ni secrets.

## 6. Mesure

Avant toute adoption de `mode: bloque`. Hors du produit, comme ADR-095 : un script
`scripts/banc_controle.py`, ni push ni PR, ne touchant ni `backend/src`, ni `agents.json`, ni
`agents/prompts/` avant sa conclusion.

**Corpus** : `docs/essais/controle-apres-file/corpus.json`, figé (`gel_sha256`) avant le
premier appel mesuré. Deux classes :

- **`defaut`** : les neuf défauts de ce ticket, chacun avec le SHA du dépôt juste **avant**
  sa correction : Devinoo (e2e cassés, contour de focus invisible, `supprime-<id>`
  réservable, noms une lettre par ligne à 320 px), Kadoomi (« Annuler » sans effet ×2 cas,
  contournement de la faille des photos), Carrière (IA en 502), portfolio (image de partage
  perdue, ligne de contact hors écran sous 380 px). Chacun : écran, largeur, ticket d'origine,
  preuve de la correction. Les quatre premiers viennent de la même file : le corpus compte
  des défauts, mais le rejeu compte des **files** (une par projet, soit quatre).
- **`sain`** : au moins six files rejouées au SHA **après** correction, que le contrôle manuel
  a jugées propres, et dans lesquelles aucune correction n'est venue dans les sept jours.

**Bras** : A, Sonnet 5.5 ; B, Opus 5.5. Même consigne, même budget, mêmes données.

**Règle, figée d'avance** : un bras est adoptable en `bloque` s'il retrouve **au moins 7 des
9 défauts** (au moins 2 des 4 de la file Devinoo), **ne bloque aucune des files saines**, et
coûte au plus **8 $ de médiane** pour 45 minutes au plus. Entre 5 et 6 retrouvés, ou un seul
faux bloquant : non concluant, le contrôle reste en `observe`. Tout défaut « retrouvé »
doit porter `reproduit` et une preuve ; une phrase vague ne compte pas. Plafond de l'essai :
**60 $**, journalisé.

**Biais assumé** : les défauts sont ceux que le contrôle manuel a trouvés, donc ceux qu'un
regard peut voir ; le rappel sur des défauts jamais vus n'est pas mesurable. Il se lit
ensuite, en `observe`, par l'écart entre ce que le `controleur` trouve et ce que la
session ide-core trouve encore à la main. Les dépôts concernés sont privés : le corpus
ne contient que des SHA et des phrases, pas de diff.

## Interfaces (signatures, pas de code)

```python
# services/verification/controle_apres_file.py  (pur, comme controle_visuel.py)
@dataclass(frozen=True)
class ControleApresFile:
    mode: Literal["observe", "bloque"]
    demarrage: Demarrage
    donnees: Donnees          # creation, env — refusé si hors {dossier_donnees}
    suites: tuple[Suite, ...]
    ecrans: tuple[str, ...]
    largeurs: tuple[int, ...]
    budget_usd: float         # plafonné à 15
    duree_max_min: int        # plafonné à 60

def lire_le_controle_de_file(project_path: Path) -> ControleApresFile | None: ...
def porte_de_la_file(project_path: Path) -> Refus | None: ...     # None = libre
def porte_de_la_release(project_path: Path, sha: str) -> Refus | None: ...
```

## Découpage en tickets

1136 preuve du navigateur sous le compte → 1137 déclaration, données et suites → 1138
`controleur`, verdict, rapport et fiches → 1139 les portes (`bloque`) et la levée → 1140 le
banc. Chaque ticket ferme ce qu'il ouvre : `bloque` n'est accepté par la lecture de la
déclaration qu'au 1139, avec ses portes.
