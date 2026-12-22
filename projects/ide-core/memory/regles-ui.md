Copie de `design/regles/regles-ui.md` de Tessera, empreinte `e800e9f7ea80`. Ne pas modifier ici : corriger la source puis relancer le script.

# Règles d'interface communes

Un cadre partagé par toutes les applis : mêmes réflexes de parcours, de mise en page, de couleur et de texte, chaque projet gardant sa marque. Chaque règle se vérifie par oui ou non.

Version 2, décisions du 2026-12-01.

## Déjà en place

Maquette avant tout écran, une maquette vivante par projet ; charte `memory/design.md` dans 13 projets. Toute la largeur sur ordinateur, texte limité à `max-w-reading` (modèle Vigie). Kit Kadoomi copié dans Devinoo (`Button`, `Field`, `Card`, `BottomNav`, `motion.css`, jetons `--k-*`). Couleurs d'état (ADR-026), teintes `data-1..3` (ADR-047), style de rédaction du portfolio. Tailwind v4 partout, sans bibliothèque de composants. Ces règles les reprennent, elles ne les remplacent pas.

## Les règles

### 01 Parcours et navigation

- Navigation visible au-dessus de 1 024 px, jamais de menu hamburger sur ordinateur. Cachée, elle sert dans 27 % des cas contre 48 %, et les tâches sont au moins 39 % plus lentes. *NN/g*
- 7 entrées de premier niveau au plus ; au-delà, regrouper. *Hick*
- L'URL porte l'état : onglet, filtre, tri, page. Le retour du navigateur rend l'écran tel qu'on l'a quitté. *GOV.UK*
- Formulaire long : une question par écran, lien Retour en haut, « Continuer » aligné à gauche. *GOV.UK*
- Deux niveaux de divulgation progressive au plus. *NN/g*
- Les conventions d'abord : logo en haut à gauche vers l'accueil, recherche en haut si le produit a quelque chose à chercher. *Jakob*

### 02 Hiérarchie, ordre, densité

- Une seule action principale par écran, pleine ; les autres en contour ou en lien.
- Ordre de lecture : ce qui demande une action, puis l'état, puis l'historique.
- Hiérarchiser par taille, graisse et teinte du texte avant d'ajouter boîte, bordure ou couleur.
- Une carte seulement pour un objet qu'on ouvre, déplace ou compare. Jamais de carte dans une carte.
- L'espace entre deux groupes vaut au moins le double de l'espace interne d'un groupe. *Gestalt*
- Ordinateur : plus de colonnes, jamais une ligne plus longue.

### 03 Le téléphone, toujours

- Chaque écran est dessiné et testé à 360 et 390 px de large, pas seulement à l'ordinateur.
- Une colonne, aucun défilement horizontal de page ; WCAG l'exige dès 320 px. *WCAG 1.4.10*
- Navigation en barre basse de 3 à 5 destinations (`BottomNav` du kit), ou équivalent. Au-delà de 5 rubriques, la barre en garde 5 au plus et le reste est regroupé (décision Vigie du 01/12).
- Cibles de 44 × 44 px, 24 × 24 px au strict minimum ; action principale dans la moitié basse. *WCAG 2.5.5, 2.5.8*
- Un tableau se replie en liste de fiches : le nom en titre, deux ou trois valeurs clés, le détail au toucher.
- Une modale devient une feuille du bas ou un écran plein.
- Aucun texte essentiel tronqué à 360 px, pas seulement l'absence de débordement.
- L'admin d'un site public, vu par son seul propriétaire, n'est pas tenue au repli en fiches, mais la page ne déborde jamais.
- Piège : un élément `sr-only` dans un cadre `overflow-x-auto` non positionné élargit toute la page ; donner `relative` au cadre.

### 04 Typographie et espacement

- Ligne de lecture entre 45 et 90 signes, viser 70. *Butterick*
- Une échelle de 6 à 8 tailles, fluide entre 360 et 1 440 px par `clamp()` ; aucune taille hors échelle. *Utopia*
- Espacement sur base 4 px : 4, 8, 12, 16, 24, 32, 48, 64, imposé entre groupes et blocs. La marge de page propre à une charte (ex. 20 px) est permise.
- Deux familles au plus ; la mono réservée aux chiffres, `tabular-nums` dans tableaux et compteurs.
- Interligne 1,5 pour le texte, 1,1 à 1,25 pour les titres. Corps 16 px au minimum (17 px permis). Titres en casse de phrase.

### 05 Couleurs et contrastes

- Texte 4,5:1 ; grand texte (24 px, ou 18,5 px gras) 3:1 ; contours de champs, focus et tracés de graphiques 3:1. *WCAG 1.4.3, 1.4.11*
- Palette posée d'avance : 8 à 10 gris, 5 à 10 nuances par couleur, jamais de `lighten()` à la volée. *Refactoring UI*
- `--color-*: initial` dans `@theme` : seules les couleurs de la charte existent, `bg-indigo-600` ne compile plus. Fait sur Vigie, à généraliser. *Tailwind*
- Un état porte toujours une icône ou un libellé en plus de sa couleur.
- Thème sombre : jetons redéfinis et contrastes remesurés, jamais d'inversion automatique.

### 06 Mouvement

- 100 ms pour un retour simple, 200 à 300 ms pour un panneau ou une modale, 400 ms au plus pour un grand déplacement ; sortie plus courte que l'entrée. *NN/g*
- Une animation dit d'où vient un élément, où il va, ou confirme une action. Sinon, rien.
- Seulement `transform` et `opacity`, toujours interruptible ; sous `prefers-reduced-motion`, fondu court ou rien.
- Le spectacle aux jeux (Curio, Devinoo), la sobriété aux outils.

### 07 Formulaires et saisie

- Un libellé visible au-dessus de chaque champ ; le texte indicatif ne remplace jamais le libellé et ne ressemble pas à une valeur saisie (« ex. 129,90 € », pas « 129,90 € »). *NN/g*
- Champs typés (`type`, `inputmode`) et `autocomplete` renseigné pour les données de la personne. *WCAG 1.3.5*
- Une erreur s'affiche à côté du champ, et un récapitulatif en tête de page lie chaque erreur à son champ ; le focus y va. *GOV.UK*
- Le titre de la page commence par « Erreur : » tant qu'une erreur reste. *GOV.UK*
- Valider à la sortie du champ ou à l'envoi, jamais à chaque frappe.

### 08 États, attente et retours

- Moins de 0,1 s : rien à montrer. Au-delà, signe d'activité ; au-delà de 10 s, pourcentage et bouton Annuler. *NN/g*
- Une action reçoit une réponse visible en moins de 400 ms, même partielle. *Doherty*
- Chargement : un squelette à la forme du contenu ; l'indicateur tournant générique en dernier recours. *NN/g*
- Succès et erreurs annoncés aux lecteurs d'écran sans déplacer le focus (`role="status"`, `role="alert"`). *WCAG 4.1.3*
- Chaque vue a ses quatre états dessinés : vide, chargement, erreur, rempli.
- Seuils de performance au 75e centile, mesurés en production seulement : affichage principal sous 2,5 s, réponse à une action sous 200 ms, décalage de mise en page sous 0,1. *web.dev*
- Images et encarts ont leur place réservée avant chargement.

### 09 Clavier et lecteurs d'écran

- Tout se fait au clavier. *WCAG 2.1.1*
- Focus visible partout, jamais masqué par un en-tête collant. *WCAG 2.4.7, 2.4.11*
- Un lien « Aller au contenu » en tête de page. *WCAG 2.4.1*
- Un bouton sans texte porte un nom accessible (`aria-label`). *WCAG 4.1.2*
- Repères `header`, `nav`, `main` ; un seul `h1` par écran, titres sans saut de niveau.

### 10 Formats français

- Tout passe par `Intl` en `fr-FR` : montant « 1 234,50 € », pourcentage « 12,5 % », date « 1 décembre 2026 » ou « 01/12/2026 », heure « 14:05 », relatif « hier ». *MDN*
- Espace insécable entre le nombre et son unité ou son symbole.
- Montants alignés à droite, même nombre de décimales dans une colonne.

### 11 Recherche et filtres

- Une recherche est un champ, pas un lien, en haut, sur chaque écran où elle sert ; un champ dans une barre d'outils est permis. *NN/g*
- Le champ est assez large pour la requête habituelle. *NN/g*
- Filtres nommés par des mots concrets, rangés par utilité pour la personne. *NN/g*
- Filtres actifs affichés au-dessus des résultats et effaçables d'un clic, avec le nombre de résultats. *NN/g*

### 12 Admin et tableaux

- Première colonne : un nom lisible, pas un identifiant technique ; colonnes rangées par importance. *NN/g*
- En-tête figé dès que le tableau dépasse l'écran ; survol de ligne ou zébrage léger. *NN/g*
- Nombres alignés à droite, chiffres tabulaires, unité dans l'en-tête.
- Cellule vide : « n. d. » ou un tiret simple, jamais vide.
- Une ou deux actions par ligne, le reste dans un menu ; cases à cocher et actions groupées. *NN/g*
- Édition dans un panneau latéral non modal : la ligne voisine reste lisible. *NN/g*
- Annuler plutôt que confirmer ; confirmation pour l'irréversible seulement, bouton qui nomme l'action : « Supprimer la liste », pas « Oui ». *NN/g*

### 13 Graphiques

- On juge le plus juste les positions, puis les longueurs, ensuite angles et pentes, les aires en dernier. *Cleveland et McGill*
- Pour comparer : barres et lignes, axe des barres à zéro.
- Camembert ou donut : seulement 2 ou 3 parts d'un tout, quand le message est la proportion.
- Jauge : seulement une valeur face à un seuil ; une barre à repère fait souvent mieux. *NN/g*
- Jamais de 3D. *NN/g*
- La couleur sépare des catégories, elle ne mesure pas : `data-1..3` dans l'ordre, un gris pour le contexte ; au-delà de 3 séries, petits multiples. *ADR-047, Datawrapper*
- Libellé au bout de la courbe plutôt qu'une légende ; le titre énonce la conclusion.

### 14 Icônes

- Une icône porte son libellé visible, pas seulement au survol. Exception (décision du 01/12) : les actions répétées sur chaque carte ou ligne (épingler, lu, voter, monter, descendre, modifier…) peuvent être des icônes seules, avec nom accessible (`aria-label`) et infobulle. *NN/g*
- Si l'icône juste ne vient pas en 5 secondes, mettre un mot. *NN/g*
- Un seul jeu d'icônes par projet, une seule épaisseur de trait ; pas d'icône purement décorative.

### 15 Premier usage

- Pas de tutoriel en cartes au lancement : il n'améliore pas la réussite des tâches. *NN/g*
- S'il en faut un : court, une idée par écran, « Passer » visible. *NN/g*
- Une aide en contexte au moment où la fonction sert ; l'écran vide explique et propose l'action qui le remplit. *NN/g*

### 16 Notifications

- Permission demandée seulement après un geste de la personne, sur un bouton qui dit ce qu'elle recevra. *MDN, WebKit*
- Sur iPhone, les notifications web ne marchent qu'une fois l'appli ajoutée à l'écran d'accueil. *WebKit*
- Chaque notification se coupe par type dans les réglages de l'appli.

### 17 Installable sur téléphone

- Toute appli web s'installe sur l'écran d'accueil et s'ouvre en plein écran, sites publics compris : il n'y aura pas d'appli mobile.
- Android (Chrome, Edge) : HTTPS ou `localhost` ; manifest lié par `<link rel="manifest">` avec `name`, `start_url`, `display: standalone`, icônes 192 et 512 px. *MDN, web.dev*
- iPhone : Safari, et depuis iOS 16.4 Chrome, Edge ou Firefox, par Partager puis « Sur l'écran d'accueil » ; pas d'invite programmée. Le manifest en `standalone` suffit au plein écran. *MDN, WebKit*
- `apple-touch-icon` déclarée : elle passe avant les icônes du manifest. *WebKit*
- Icône 512 `maskable`, logo dans un cercle de 40 % de rayon ; `id`, `scope`, `theme_color`, `background_color` renseignés. *web.dev*
- `viewport-fit=cover` et `env(safe-area-inset-*)` sur les barres collées en haut et en bas. *MDN*
- Le service worker n'est plus requis pour installer. Le hors ligne est une option : page de repli, et pour un outil perso les dernières données lues. *MDN, web.dev*
- Constaté le 01/12 : manifest et icône Apple sur Vigie, Kadoomi, Devinoo, Curio, Homelab, Repo Health, Affût ; icône maskable manquante sur Affût et Devinoo ; `viewport-fit=cover` sur Affût seul. Rien sur Finances, Carrière, Tessera.

### 18 Textes de l'interface

- Le bouton dit l'action et son objet : « Enregistrer la dépense », pas « Valider » ni « OK ».
- Une erreur dit ce qui s'est passé et comment réparer. *Nielsen 9*
- Les mots de l'utilisateur, pas ceux du code : « Brouillon », pas `draft`. *Nielsen 2*
- Un chiffre ou un nom réel plutôt qu'un adjectif.
- Ni emoji, ni tiret cadratin, ni accroche creuse : la règle de rédaction du portfolio vaut partout.
- Titre d'onglet : « Page · Projet », point médian entouré d'espaces, jamais de tiret cadratin.
- Un emoji posé par défaut sur un contenu (ex. 🎄 d'un événement) est du contenu : permis s'il reste modifiable par la personne. Les emojis décoratifs de l'interface restent proscrits.

### 19 Le « look IA », à proscrire

- Dégradé violet vers bleu, texte en dégradé, verre dépoli.
- Rangée de trois cartes identiques : icône, titre, une phrase. Le motif vise les cartes décoratives, pas des étapes de contenu réelles.
- Grands arrondis et ombre douce sur tout : une valeur de rayon et une d'ombre par projet.
- Tout centré ; Inter et la palette Tailwind par défaut ; icône décorative devant chaque titre.
- Test : avec un autre logo, l'écran irait-il à n'importe quel produit ? Alors il manque un parti pris.

## Bibliothèques

**Tailwind v4 à thème vidé, le kit maison, des primitives React Aria. Pas de shadcn/ui.**

shadcn livre du code stylé sur la palette par défaut : c'est son « air » que reprennent les générateurs d'interface, et il heurte nos thèmes vidés. Sa valeur est dessous : des primitives accessibles. On les prend directement, et seulement pour dialogue, menu, liste à recherche, onglets, infobulle et sélecteur de date. Le reste en HTML et Tailwind.

## Décidé le 01/12

- **Primitives** : React Aria ; Radix seulement si le poids gêne.
- **Kit** : un seul pour Next et Vite, le lien passé en prop.
- **Imposés à tous** : échelle typographique, espacement, durées. Couleurs et police de texte propres à chaque projet.
- **Thème sombre** : obligatoire pour les outils (Tessera, Vigie, Finances), libre pour les sites publics.
- **PWA** : toutes les applis installables sur téléphone ; hors ligne en option.
- **Ordre** : pilote Vigie et Kadoomi, puis Devinoo, Tessera, Finances, Carrière, puis le reste.

## Exceptions par projet

Décidées par Benjamin le 02/12, après l'audit d'interface de Tessera.

- **Tessera, ordinateur seulement.** Le cockpit est une app Tauri locale : ses actions lancent des runs et des services sur la machine. Les règles 03 (téléphone) et 17 (installable) ne s'y appliquent pas. Suivre les runs au téléphone serait un écran à part, à maquetter, jamais le cockpit replié.
- **Tessera, état hors de l'URL.** Sous Tauri, ni barre d'adresse ni bouton Retour : la règle 01 « l'URL porte l'état » est sans objet. Panneau, projet et filtres restent mémorisés localement.
- **Tessera, React Aria à la prochaine retouche.** Pas d'adoption du kit commun : Tessera garde ses primitives (`design/ui/`) et ses couleurs (ADR-026, ADR-047). React Aria entre seulement pour les popovers et les menus, quand on les retouche.
- **Tessera, densité d'IDE.** Corps à 13 px (charte du 14/10) au lieu de 16 ; plus petite taille 11 px ; cibles fréquentes à 24 px.

## La suite

1. **Une source** : ce fichier, `design/regles/regles-ui.md` du dépôt Tessera, recopié dans chaque projet par `scripts/regles_ui_sync.py` (ticket-1065).
2. **Un kit** : celui de Kadoomi, détaché de `next/link`, avec les jetons communs de rythme et de mouvement et les primitives React Aria stylées.
3. **Une grille d'audit** tirée de ces règles, en oui ou non, passée écran par écran à 360 px et à l'ordinateur, qui produit des tickets `fix` ; contrastes, clavier et cibles mesurés par axe-core sous Playwright.
4. **Une règle de revue** : un test refuse les classes interdites (`bg-gradient-*`, `rounded-2xl`, `shadow-xl`, emojis), le reviewer coche la grille.

## Sources

- Nielsen Norman Group : 10 Usability Heuristics ; Hamburger Menus and Hidden Navigation ; Progressive Disclosure ; Designing Empty States ; Confirmation Dialogs ; Data Tables ; Dashboards and preattentive attributes ; Animation duration ; Response Times: The 3 Important Limits ; Placeholders in form fields ; Icon Usability ; Mobile app onboarding ; Search: visible and simple ; Filter categories and values. https://www.nngroup.com/articles/
- W3C, WCAG 2.2, critères 1.3.5, 1.4.3, 1.4.10, 1.4.11, 2.1.1, 2.4.1, 2.4.7, 2.4.11, 2.5.5, 2.5.8, 4.1.2, 4.1.3. https://www.w3.org/WAI/WCAG22/Understanding/
- W. S. Cleveland et R. McGill, « An experiment in graphical perception », International Journal of Man-Machine Studies 25, 1986, p. 491-500.
- web.dev : Install criteria ; Add a web app manifest ; Maskable icons ; Create an offline fallback page ; Web Vitals. https://web.dev/
- MDN : Making PWAs installable ; `env()` ; `<meta name="viewport">` ; `Intl.NumberFormat` ; `Notification.requestPermission()`. https://developer.mozilla.org/
- WebKit, « Web Push for Web Apps on iOS and iPadOS ». https://webkit.org/blog/13878/
- Laws of UX : Hick, Jakob, Doherty. https://lawsofux.com/
- GOV.UK Design System : Question pages ; Error summary. https://design-system.service.gov.uk/
- A. Wathan et S. Schoger, Refactoring UI, « Building your color palette ». https://refactoringui.com/
- M. Butterick, Practical Typography, « Line length ». https://practicaltypography.com/
- Utopia, fluid type and space. https://utopia.fyi/
- Datawrapper, « Colors for data vis style guides ». https://www.datawrapper.de/blog/
- Tailwind CSS v4, « Theme variables ». https://tailwindcss.com/docs/theme
- shadcn/ui, Radix Primitives, React Aria : documentations officielles.
- A. West, « How to fix the AI-generated look in your frontend », dev.to.
