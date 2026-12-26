---
name: new-ticket
description: Use when creating a ticket for this repository, or before starting any work that does not yet have one — no work starts without a ticket file, and the frontmatter must match the model enums or the project stops loading.
---

# Créer un ticket

## La règle qui a déjà été enfreinte

`CLAUDE.md` règles 1 et 2 : lire le ticket complet avant de coder, tenir son
statut à jour. Les tickets 044 et 045 ont été implémentés **sans fichier de
ticket** — le travail a été piloté par des plans `docs/superpowers/` au lieu du
backlog. Résultat : aucune traçabilité, statuts jamais mis à jour, tickets
rédigés rétrospectivement.

**Pas de ticket, pas de code.** Si le travail démarre sans, créer le ticket
d'abord — même court.

## Emplacement

`projects/<projet>/tickets/<statut>/ticket-XXX-slug-court.md`

Le **dossier porte le statut** : `todo/`, `in-progress/`, `in-review/`,
`done/`, `blocked/`. Changer de statut = déplacer le fichier **et** mettre à
jour le champ `status`. Les deux, sinon l'UI et le fichier divergent.

Numéro : le plus grand existant + 1, tous dossiers confondus.

## Frontmatter — valeurs valides uniquement

Le parsing coerce chaque champ vers son enum. Une valeur hors liste fait
échouer le chargement du projet entier.

```yaml
---
id: ticket-050
title: "Une phrase, entre guillemets"
type: feat          # feat | fix | chore | docs | refactor | test | design
status: todo        # todo | in-progress | in-review | done | blocked | cancelled
pr_number: null
priority: medium    # critical | high | medium | low
agent: codeur
depends_on: []      # ["ticket-047"] — des ids, pas des titres
estimated_days: 1
created: 2026-09-15
---
```

Optionnel : `plan: true` fait passer le ticket par un tour de plan en lecture
seule avant le code (ticket-243). À réserver aux tickets dont l'approche n'est
pas évidente : c'est un appel de plus.

Optionnel : `preuve_reelle: true` (ticket-949) pour tout ticket qui touche
les processus, les comptes, les droits ou l'OS (`services/providers/lanceur*`,
`transport_agent`, `droits_*`, `lancement_compte`, `run_worktree`, les
scripts du compte agent). Le corps porte alors une section `## Preuve réelle` :
ce qu'il faut lancer sur la machine et ce qu'il faut y constater. Le
validateur ne la reçoit pas, et le run approuvé s'arrête à sa PR, même en
autonomie `merge` : la session ide-core fait la preuve, puis merge. Ne jamais
écrire cette preuve dans les critères d'acceptation : aucun agent ne peut la
fournir, et le validateur refuse trois tours (ticket-946, le 12/11).

`type` n'est pas cosmétique : le pipeline le réutilise comme **préfixe du
message de commit** écrit dans le dépôt (`feat: ticket-050 — …`).

## Corps

```markdown
# ticket-050 — Titre

## Objectif
Une phrase. Ce que ça doit faire, et pour qui.

## Contexte
Ce qui existe déjà et pourquoi ça ne suffit pas. La contrainte réelle.

## Solution proposée
Assez pour qu'un agent démarre sans deviner. Pas le code.

## Critères d'acceptation
- [ ] …

## Dépendances
## Estimation
## Risques
```

## Les critères d'acceptation sont la partie qui compte

L'agent **validateur** les reprend un par un et vérifie chacun contre le diff
produit. C'est la seule partie du ticket qui est mécaniquement contrôlée.

| ❌ Invérifiable | ✅ Vérifiable |
|---|---|
| Le code est propre | `uv run mypy src/` passe sans erreur |
| Ça marche | `GET /health` renvoie 200 avec `{"status":"ok"}` |
| Les tests sont bons | Un test couvre le cas où le chemin est relatif |
| Bien documenté | `README.md` décrit la variable `LLM_PROVIDER` |

Un critère qu'on ne peut pas trancher par oui/non produit une validation molle
et un reviewer qui refuse en boucle.

**Pas de « `uv run pytest` passe » ni de « `npm run test` passe »** tant que le
testeur est désactivé sur le projet : le validateur ne reçoit alors aucun
résultat de test, juge le critère invérifiable, et depuis le ticket-209 un
critère invérifiable fait refuser le run (ticket-219). Nommer plutôt le test
qui doit exister ; faire tourner les suites relève de la vérification avant
merge. Testeur actif, le validateur voit chaque étape de la `test_command` et
son code de sortie (ticket-337) : « `npm run build` passe » ne se vérifie que
si `build` en fait partie.

**Un critère satisfait par du code déjà là nomme son fichier entre
backticks.** Le validateur ne voit que le diff, plus les fichiers que les
critères citent ainsi (ticket-316). « La grille porte `overflow-x: auto` »,
déjà vrai dans un CSS que le run ne touche pas, se refuse ;
« `main.css` donne `overflow-x: auto` à la grille » se vérifie (démineur,
ticket-033).

**Un critère qui cite un verrou de dépendances est jugé sur son diff.**
`package-lock.json`, `pnpm-lock.yaml`, `uv.lock` et leurs pareils pèsent des
centaines de milliers de caractères : le validateur reçoit ce que le run y a
changé, jamais le fichier (ticket-1030). Écrire donc ce que le diff doit
montrer (« le diff de `package-lock.json` porte `paquet` en version X »), pas
un état du fichier entier (« le verrou ne contient plus Y »).

**Un fichier de configuration des tests se nomme par son chemin complet.**
`conftest.py`, `[tool.pytest*]`, `vite.config.*`, `tsconfig*.json` et leurs
pareils : un diff qui les touche sans que le ticket donne leur chemin depuis
la racine du dépôt est refusé à la revue (ADR-072). Le 25/12, la fiche 173 de
Vigie écrivait `tests/conftest.py` au lieu de `backend/tests/conftest.py` :
le reviewer a fait retirer la modification qui était l'objet du ticket, et le
validateur l'a refusé au troisième tour. Même règle pour tout chemin cité
dans un dépôt dont le code vit sous `backend/` ou `frontend/`.

**Pas de critère négatif sur tout le code.** « Rien n'appelle encore X » ou
« aucun chemin n'atteint Y » ne se prouve pas sur un diff : le validateur le
juge invérifiable et refuse, trois tours de suite (tickets 522 et 525, le
19/10). Ramener le critère au diff (« le diff ne modifie ni `a.py` ni `b.py` »)
ou à un test (« un test vérifie, avec des doubles, que … »).

**Pas de numéro d'ADR ni de ticket figé dans un critère.** « ADR-012 est
écrit » se refuse dès qu'un autre ticket de la file a pris ce numéro avant :
le 19/10, le ticket-032 de Kadoomi a posé ADR-013 à juste titre, et le
validateur l'a refusé. Écrire « une ADR au prochain numéro libre de
`memory/decisions.md` décrit … ».

**Une mesure à l'écran n'est jamais un critère.** Aucun agent du pipeline
n'ouvre de navigateur : « mesuré à 390 px, rien ne déborde » ne se juge pas
sur un diff, et le validateur le refuse trois tours (finances 108, le 24/12,
approuvé par le reviewer). Les critères disent ce que le diff montre (classe,
fichier, test) ; les mesures vont dans une section
`## Vérification après la file`, que la session fait elle-même après le merge.

## Une solution prescrite a été essayée

Une fiche qui dicte une technique de mise en page (classes CSS, grille,
plancher de taille, flottant) n'est pas une intuition : la solution a été
**appliquée dans un worktree et mesurée à l'écran** avant d'être écrite, puis
annulée. Sinon la fiche décrit le résultat attendu et les mesures à tenir, et
laisse la technique au codeur.

Le pipeline applique une fiche à la lettre et l'approuve sur ses critères : il
ne voit pas l'écran. Le 23/12, deux fiches à solution non essayée ont livré
des correctifs faux, approuvés en un tour (curio 182 : une réponse courte
cassée à un mot par ligne ; vigie 159 : `aspect-ratio` avec `min-height` sur
une largeur automatique, un plancher de largeur qui fait déborder la carte).
Le même jour, quatre fiches écrites après essai et mesure sont passées en un
tour et conformes à l'écran (devinoo 236 à 239).

## Portée

Un ticket = **un changement cohérent**. Si les critères d'acceptation couvrent
deux sujets sans rapport, ce sont deux tickets. Le symptôme classique :
« et aussi » dans l'objectif.

Le codeur a un nombre d'actions borné (`LLM_MAX_TURNS`) : chaque lecture,
recherche, édition ou lancement de test en consomme une. Un ticket qui touche
backend **et** frontend avec plus de six critères se découpe — le ticket-213
(quatre changements, neuf critères, deux couches) a épuisé ses trente actions
avant d'avoir fini.

L'audit sécurité et le validateur ne lisent que 120 000 caractères de diff,
verrous de dépendances exclus ; au-delà, ils voient des fichiers entiers et le
nom de ceux qu'ils n'ont pas reçus (ticket-1115), et jugent sans eux. Un
ticket dont le diff attendu approche cette taille (fichiers générés, données,
grosse migration) se découpe avant la file.

## Ce qu'aucun agent ne peut écrire

Le garde-fou refuse à tout agent l'écriture dans `.github/workflows/`,
`.claude/` (`settings*.json`, `skills/`, `commands/`, `agents/`), `.git/`,
`agents.json` (ADR-027, ticket-240), et tout `CLAUDE.md` ou `CLAUDE.local.md`
(`chemins_proteges.py`). Un ticket dont le livrable vit là se fait
**à la main** : lancé dans le pipeline, il tourne trois tours sur un diff vide
et se bloque (tickets 001 de `carriere`/`freelance` pour la CI, ticket-276 pour
un skill, le 2026-09-30). Le ticket peut porter la partie autorisée — un test,
du code — et dire que le reste est manuel.

**« Ce ticket autorise la modification de `CLAUDE.md` » n'ouvre pas le
garde-fou.** La règle 5 dit qui a le droit de décider, pas ce qu'un agent peut
écrire. Le 2026-10-02, le codeur du ticket-311 a lu cette phrase comme une
permission et contourné le refus par `python -c` (ticket-326). La partie
`CLAUDE.md` d'un tel ticket se fait à la main, après le merge.

## Avant de valider

- [ ] Le fichier est dans le dossier qui correspond à son champ `status`
- [ ] Chaque valeur de frontmatter est dans la liste autorisée
- [ ] Chaque critère d'acceptation se tranche par oui/non
- [ ] `depends_on` contient des ids existants
- [ ] Aucun livrable ne vit dans un chemin qu'un agent ne peut pas écrire
- [ ] Si le ticket doit toucher `CLAUDE.md`, il le dit **explicitement**
      (règle 5 : aucune modification sans ticket qui l'autorise)
