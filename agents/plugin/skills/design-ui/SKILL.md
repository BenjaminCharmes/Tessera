---
name: design-ui
description: Use when creating or modifying any user interface — screens, components, layouts, or styles.
---

# Design d'interface

## 0. Maquette d'abord

Si `design/maquette/` contient des écrans (fichiers `.dc.html`), la maquette
**fait foi** : lis-la avant la charte et reproduis-la au lieu d'inventer.

- Elle décide de la structure, de l'ordre des blocs, des tailles, des
  espacements et des états.
- Chaque couleur en dur de la maquette devient le token correspondant de la
  charte (§1) ; aucune valeur brute n'entre dans le code (§2).
- Les textes d'exemple sont des données, pas du contenu à recopier.
- Un `.dc.html` se lit comme du HTML à styles en ligne. Les balises `<x-dc>`,
  `<sc-for>`, `<sc-if>` et les valeurs `{{ valeur }}` sont propres à l'éditeur
  de maquettes : ce sont des boucles, des conditions et des données d'exemple.

Sans écran dans `design/maquette/` (le dossier ne porte que son README), passe
au §1.

## 1. Charte d'abord

Avant d'écrire la moindre ligne d'UI, cherche la charte du projet :

- **Tokens** : variables CSS ou blocs `@theme` dans `index.css` (ou équivalent).
- **Justification** : `memory/design.md`.

Si la charte existe, n'en sors sur aucune valeur — ni couleur, ni taille, ni
rayon, ni espace. Si elle n'existe pas, écris-la **avant** de toucher à l'UI.
La charte contient, dans cet ordre :

1. Une direction en une phrase, avec une référence nommée et ce qu'on en retient
   (ex. : « Linear — densité et monochrome avec un seul accent bleu »).
2. Au plus cinq familles de couleurs, chacune avec un rôle unique
   (fond, texte, état, identité, donnée).
3. Une échelle typographique : les tailles nommées et leurs usages.
4. Une échelle d'espacement et les valeurs de rayon retenues.
5. Le thème déclaré au navigateur, clair ou sombre (voir §3).

## 2. Aucune valeur en dur

Hors des tokens, rien. Pas de `#3b82f6`, pas de `text-[13px]`, pas de
`p-[18px]`. Si un token manque, l'ajouter à la charte avant de l'utiliser.

## 3. Thème du navigateur

Le navigateur ne déduit pas le thème des couleurs CSS : sans `color-scheme`,
il peint scrollbars, champs, menus `select` et curseur dans **sa** préférence.
Une app sombre ouverte dans un navigateur clair garde des scrollbars blanches.

- Déclarer `:root { color-scheme: dark; }` (ou `light`) : la valeur suit la
  **charte**, jamais le système.
- Une charte à deux thèmes bascule `color-scheme` avec sa classe ou sa media
  query, en même temps que ses couleurs.
- Styler les scrollbars (`scrollbar-color`, `::-webkit-scrollbar-*`) avec les
  tokens de surface et de bordure. L'accent s'y lirait comme un état de plus.

## 4. Défauts à éviter

Ces choix sont les plus probables pour un modèle sans contrainte ; ils sont
tous interdits sauf décision explicite de la charte :

- **Dégradé décoratif** (`bg-gradient-to-r …`) : signe de remplissage, pas de
  direction.
- **Cartes ombrées partout** (`shadow-lg` sur chaque bloc) : la hiérarchie doit
  venir de l'espace et de la couleur, pas de l'ombre.
- **Emojis en guise d'icônes** : incohérents entre systèmes, non redimensionnables.
  Utiliser un jeu d'icônes SVG cohérent.
- **Tout centré** : les vues de travail se lisent de gauche à droite.
- **Une couleur différente par section** : la dérive commence ici. Cinq familles,
  pas plus.
- **La police et l'accent par défaut** (Inter ou `system-ui`, accent indigo ou
  violet, dégradé violet → bleu) : la charte nomme sa paire de polices et son
  accent ; ce qu'elle ne nomme pas n'est pas un choix.
- **Verre dépoli, halo, lueur néon** (`backdrop-blur`, `shadow-[0_0_…]`) :
  décor sans information.
- **La grille de trois cartes identiques** (icône, titre, deux lignes) et le
  badge au-dessus de chaque titre : un gabarit, pas une hiérarchie.
- **Un même rayon et une même carte pour tout** : un champ, un bouton et un
  panneau n'ont pas le même rôle.
- **Le texte d'accroche générique** (« Boostez votre productivité »), les
  chiffres et témoignages inventés : un texte dit ce que fait l'écran ; un
  nombre affiché vient des données.
- **Une animation d'apparition sur chaque bloc** : une animation accompagne un
  changement d'état, jamais le simple affichage.
- **L'habillage de gabarit** : une étiquette en capitales espacées au-dessus
  de chaque titre, des métadonnées jointes par des points médians
  (« A · B · C »), une police à chasse fixe pour les petites étiquettes, une
  flèche « → » ajoutée aux liens et aux boutons, un seul mot du titre en
  italique ou en couleur.
- **Des numéros 01 / 02 / 03** sur un contenu qui n'est pas une suite : un
  numéro annonce un ordre. Sans étapes ni chronologie, pas de numéro.
- **L'audace partout** : un seul élément par écran porte le caractère ; ce qui
  l'entoure reste sobre.

## 5. Hiérarchie

- Une seule action principale par vue — le bouton le plus visible appelle
  l'action la plus fréquente.
- Chaque vue prévoit ses trois états : **vide** (message d'invitation, pas de
  tableau vide), **chargement** (indicateur non bloquant), **erreur** (message
  lisible avec une sortie possible).
- Contraste minimum AA : 4,5:1 pour le texte courant, 3:1 pour les grandes
  tailles et les composants.
- Un bouton dit ce qu'il fait (« Enregistrer les modifications », pas
  « Valider ») et l'action garde son nom jusqu'au bout : « Publier » donne
  « Publié ». Une erreur dit ce qui s'est passé et comment en sortir, sans
  s'excuser. Nommer les choses comme l'utilisateur les connaît, pas comme le
  code les appelle.

## 6. Densité

Une vue de travail montre des données, pas des marges. L'espace sert à
séparer des groupes, pas à remplir l'écran. Règle de décision : si tu peux
montrer deux fois plus d'éléments sans écraser le texte, l'espacement est
trop généreux.

## 7. Mouvement et micro-interactions

Une animation a une raison qu'on peut nommer : retour d'une action, continuité
d'un déplacement, changement d'état. Sans raison, pas d'animation.

- **Selon la fréquence** : une action répétée cent fois par jour (raccourci
  clavier, palette de commandes) ne s'anime jamais ; un survol ou une navigation
  dans une liste, à peine ; une modale ou un tiroir, normalement. Une donnée
  qu'on lit ne bouge pas pour le style.
- **Ce qui s'anime** : `transform` et `opacity`, jamais `width`, `height`,
  `margin` ni `padding` (sauf la hauteur d'un accordéon). Jamais
  `transition: all` : nommer les propriétés. Jamais `scale(0)` : partir de
  `scale(0.95)` avec `opacity: 0`.
- **Courbes** : `ease-out` pour entrer ou sortir, `ease-in-out` pour un
  déplacement à l'écran, jamais `ease-in` sur l'interface. Un menu, une bulle ou
  une liste déroulante s'ouvre depuis son déclencheur (`transform-origin`) ; une
  modale, depuis le centre.
- **Durées** : appui 100–160 ms, bulle 125–200 ms, liste déroulante
  150–250 ms, modale ou tiroir 200–300 ms. Au-delà de 300 ms, l'interface paraît
  lente. Un décalage entre éléments d'une liste : 30–80 ms, sans jamais bloquer
  l'interaction.
- **Interruption** : ce qui se déclenche vite (notification, interrupteur)
  passe par une `transition`, qui repart de l'état courant, pas par une
  animation `@keyframes`, qui repart de zéro. Interrompue, une animation laisse
  l'état final, le focus et le contenu justes.
- **Retour d'appui** : `scale(0.97)` sur `:active`. Les effets de survol se
  réservent aux pointeurs précis (`@media (hover: hover) and (pointer: fine)`) :
  un écran tactile déclenche un faux survol au toucher.
- **Mouvement réduit** : livré avec l'animation, dans le même changement.
  `prefers-reduced-motion` veut dire moins et plus doux, pas rien : garder les
  fondus d'opacité et de couleur, retirer les déplacements.

## 8. Relecture avant de rendre

Relis chaque écran touché comme un audit : pour chaque élément, nomme la
donnée qu'il affiche ou l'action qu'il déclenche. Un élément sans réponse est
décoratif : retire-le. Repasse ensuite la liste du §4, point par point, puis
celle du §7 pour chaque animation.

Une correction déplace ses voisins. Après chaque correction, relis l'écran
corrigé en entier, pas seulement l'élément retouché.
