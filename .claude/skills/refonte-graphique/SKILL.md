---
name: refonte-graphique
description: Use when asked to redesign the look of a project's interface, to give an app a visual direction, or to propose mockup directions — three contrasting boards, the user's choice, a full mockup with its charter, ticket files checked against the code, then the queue and a check on screen.
---

# Refonte graphique : des planches aux tickets

Une refonte ne commence ni par du code ni par une maquette complète. Elle
commence par **trois propositions très différentes**, parce qu'on ne sait pas
ce qui plaira avant de le voir. Une appli correcte (accessible, pleine
largeur, lisible au téléphone) peut rester sans caractère : c'est ce défaut
que la refonte corrige, pas un défaut d'ergonomie.

## Avant de commencer

- Lire le `CLAUDE.md` du projet, `design/maquette/` et son README, sa charte
  (`memory/design.md` ou équivalent), la liste de ses écrans dans le code, et
  le skill `design-ui`.
- Tout se fait dans un worktree hors du checkout du projet, sur une branche à
  part, dans **une seule PR non mergée** jusqu'à l'étape 5.
- Données inventées partout : ni vrai chiffre, ni vrai nom, ni adresse.

## 1. Trois planches

- Trois directions A, B, C **nettement distinctes**, une idée forte chacune :
  typographie de caractère, couleur, profondeur, illustration ou univers
  d'objets, états vides, mouvement. Pas trois nuances du même parti.
- Aucune des trois n'est un parti que l'on proposerait à n'importe quelle
  appli. Trois le sont en ce moment : fond crème, serif contrastée et accent
  terre cuite ; fond presque noir et un seul accent vif ; page « journal » à
  filets fins et angles droits. Une direction n'en reprend un que si le sujet
  l'appelle, et le dit dans ses deux phrases d'intention. Avant de dessiner,
  se demander pour chaque planche : l'aurais-je proposée telle quelle à un
  autre projet ? Si oui, la refaire.
- Chacune montre : l'écran d'accueil sur ordinateur (1536, toute la largeur),
  un écran dense, l'accueil au téléphone (390). Pour une supervision, un état
  dégradé aussi.
- **Les mêmes fonctionnalités que l'existant.** Une planche est une
  proposition graphique : rien d'ajouté, rien de retiré, aucune donnée que
  l'appli n'a pas.
- Chaque direction a un nom, deux phrases d'intention et l'origine de ses
  motifs. On reprend des motifs, on ne copie jamais un gabarit.
- HTML et CSS statiques, sans CDN, dans `design/maquette/directions-<jjmm>/`,
  avec un `index.html` qui présente les trois.
- Plusieurs projets en même temps : comparer les idées entre projets avant de
  les montrer. Deux agents séparés proposent volontiers la même.

## 2. Le choix

- Servir le dossier en local et donner l'adresse en `127.0.0.1`, le nom de
  chaque direction, ses deux phrases et ses réserves.
- Le choix appartient à l'utilisateur. « J'aime l'idée mais… » appelle un
  second tour : deux variantes sur la direction préférée, pas une
  interprétation. Si ses mots laissent un doute, dessiner les deux lectures
  et dire laquelle on a supposée.

## 3. Maquette complète

- Retirer les directions écartées ; le README garde un paragraphe sur ce qui
  a été proposé et pourquoi ce fut écarté.
- Décliner la direction retenue sur **chaque écran et chaque état** réels :
  vide, erreur, chargement, les deux thèmes si l'appli en a deux, ordinateur
  et téléphone.
- Écrire la charte dans le dossier : couleurs et rôles, polices en fichiers
  locaux sous licence libre, échelle, composants récurrents, règles de
  mouvement (`prefers-reduced-motion`, rien ne bouge à côté d'un texte qu'on
  lit), **contrastes mesurés par calcul**, et ce qui remplace quoi dans la
  charte actuelle.
- Si les pages sortent d'un générateur, le verser dans le dépôt (`outils/`).

## 4. Fiches de tickets

Suivre le skill `new-ticket`, et en plus :

- Ouvrir chaque composant cité avant d'écrire : fichier, export, classes et
  **tests existants qui figent l'ancien rendu**. Une fiche nomme les tests
  qu'elle fait changer.
- Premier ticket : jetons et polices, avec les tests de charte qui les
  gardent. Ensuite un ticket par écran ou par composant partagé.
- Ce qui ne se juge qu'au rendu (hauteur, débordement, pleine largeur) sort
  des critères et va dans une section « Vérification après la file ».
- Une fiche de correction née du contrôle à l'écran ne prescrit qu'une
  solution essayée et mesurée (skill `new-ticket`) ; une retouche isolée se
  corrige à la main, mesures avant et après aux mêmes tailles.
- Des fiches qui écrivent dans les mêmes fichiers s'enchaînent par
  `depends_on`, même sans dépendance de code.
- Chaque fiche renvoie à la page de maquette qui fait foi et recopie les
  valeurs utiles : le codeur ne devine rien.

## 5. Livrer

1. Relire les fiches, puis merger la PR (maquette, charte et fiches
   ensemble). Une fiche absente de la branche de base est introuvable pour
   un run.
2. Lancer la file.
3. **Regarder l'appli refaite à l'écran**, à 390, 1536 et 1920, et la
   confronter à la maquette. Corriger avant de dire que c'est fait.
4. Ensuite seulement, mettre à jour ce qui montre le projet ailleurs
   (captures, documentation).

## Pièges déjà rencontrés

- Une capture pleine page au téléphone place la barre fixe au milieu de
  l'image : juger le téléphone sur une capture de l'écran, pas de la page.
- « Aucun débordement mesuré » ne dit pas qu'une capture a été regardée.
  Ouvrir chaque capture finale, après la dernière correction.
- Les polices du système changent d'une machine à l'autre : le caractère
  d'une direction ne doit pas en dépendre au-delà des planches.
- `aspect-ratio` avec `min-height` sur un élément à largeur automatique
  crée un plancher de largeur : l'élément déborde de son cadre dès que
  celui-ci est plus étroit. Lui donner une largeur explicite.
- Un élément flex rétrécissable se réduit à son mot le plus long ; un bouton
  est un bloc insécable, un flottant posé hors de lui le repousse en entier.
- `localhost` peut répondre par un autre serveur qui écoute en IPv6 sur le
  même port.

## Ce que ce skill ne fait pas

- Il ne choisit pas la direction à la place de l'utilisateur.
- Il n'ajoute aucune fonctionnalité : une idée née d'une planche devient un
  ticket à part, si on la demande.
- Il ne remplace pas `design-ui`, qui dit comment une interface se construit.
