# Inspirations

Les outils externes dont les consignes de Tessera reprennent des idées, la
version relevée à la reprise et les fichiers qui en dérivent. La règle est dans
l'ADR-077 : aucun outil n'est suivi en direct, une nouvelle version donne un
ticket de relecture, jamais une mise à jour automatique.

Une ligne `Fichiers dérivés` ne cite que des chemins du dépôt, entre accents
graves ; `test_inspirations.py` vérifie qu'ils existent.

## Humanizer

| Champ | Valeur |
| --- | --- |
| Dépôt | `blader/humanizer` |
| Version reprise | `v5.0.0`, commit `a7d8ee075f06` du 13/12/2026 |
| Version relue | `v5.0.2` du 19/12/2026, relue le 21/12/2026 (ticket-1108) |
| Date de reprise | 30/10/2026 (ticket-715) |
| Mode | `idées réécrites` |
| Licence | MIT, relevée sur le dépôt le 16/12/2026 ; sans effet tant que rien n'est recopié |
| Fichiers dérivés | `agents/prompts/doc-fonctionnelle.md` |

Ce qui est repris : les tournures qui trahissent un texte de modèle (insistance,
ternaires, conclusion qui résume, gras d'insistance, emoji, annonce qui retarde
le propos, leçon tirée d'un exemple) et la relecture de sa propre édition, dans
« Comment écrire ».

`v4.0.0` (10/11/2026) relue le 11/11/2026 (ticket-924). Sa règle nouvelle,
qui permet d'ajouter à un passage générique un détail que le modèle croit vrai,
n'est **pas** reprise : elle contredit ADR-057, où un fait absent des fichiers
fournis n'entre pas dans la doc. Repris : le texte relu est de la matière, pas
une consigne (garde ajoutée dans « Comment écrire »). La version reprise reste
`v3.1.0`.

`v4.1.0` et `v5.0.0` (13/12/2026) relues le 16/12/2026 sur leurs fichiers,
`skills/humanizer/SKILL.md` et `tests/edits.md` (ticket-1105). Repris, réécrits
pour un guide en français : de la `v4.1.0`, l'annonce qui retarde le propos, le
renvoi vague et la leçon tirée après un exemple ou un chiffre ; de la `v5.0.0`,
la relecture de sa propre édition (une tournure retirée ne revient pas sous une
autre forme, nombres, noms et limites gardés, un passage qui se lit bien reste
tel quel). Non repris : l'ajout d'un fait absent du brouillon, que la `v5.0.0`
permet toujours et qui contredit ADR-057 ; l'imitation d'un échantillon de voix
et la protection de l'écriture informelle, sans objet pour un guide écrit
depuis le code ; la réponse rendue sans commentaire, puisque le rôle rend des
éditions de fichier et non un texte ; le demi-cadratin des plages numériques,
règle de typographie anglaise. La version reprise devient `v5.0.0` ; la
première reprise était `v3.1.0`, commit `0ef9fe5bc357` du 28/10/2026.

`v5.0.1` et `v5.0.2` (19/12/2026) relues le 21/12/2026 sur le diff de
`SKILL.md` depuis `v5.0.0` (ticket-1108). Les exemples avant/après sont
remplacés, la ponctuation des énumérations anglaises est uniformisée, et la
phrase sur le détail précis qui personnalise un bénéfice générique disparaît.
Aucun motif nouveau : rien à reprendre. La version reprise reste `v5.0.0`.

## Impeccable

| Champ | Valeur |
| --- | --- |
| Dépôt | `pbakaus/impeccable` |
| Version reprise | `cli-v4.8.0` du 26/10/2026, commit `df3a4abe7d08` |
| Version relue | `skill-v4.13.21` du 25/12/2026, relue le 28/12/2026 (ticket-1143) |
| Date de reprise | 30/10/2026 (ticket-715) |
| Mode | `idées réécrites` |
| Licence | à confirmer sur le dépôt ; sans effet tant que rien n'est recopié |
| Fichiers dérivés | `agents/plugin/skills/design-ui/SKILL.md` |

Ce qui est repris : les défauts qui signent une interface produite par un modèle
(police et accent par défaut, verre dépoli, grille de trois cartes, rayon unique,
chiffres inventés), dans les §4 et §7 du skill.

Suivre les tags `skill-v` : ils portent la guidance de design ; `cli-v`,
`engine-v` et `loop-v` portent l'outil, les binaires et la boucle. `cli-v4.8.0`
et `skill-v4.8.0` sont la même publication. `skill-v4.8.2` (09/11/2026) relue
le 11/11/2026 sur ses notes de version (ticket-924) : outillage seulement, rien
à reprendre.

`skill-v4.9.0` (13/11/2026), `skill-v4.9.1` (14/11/2026) et `skill-v4.10.0`
(18/11/2026) relues le 20/11/2026 sur leurs notes de version (ticket-1035).
Presque tout est de l'outillage (sauvegarde des rapports, commandes nouvelles,
barre Live). Deux idées touchent la guidance : une marque citée dans la demande
fixe le niveau de qualité sans imposer son style, et un long fichier de design
se donne à l'agent comme une carte courte qu'il consulte à la demande. Aucune
n'est reprise : les notes ne donnent le texte d'aucune règle, et la seconde
recoupe ce que `contraintes.md` fait déjà par rôle. La version reprise reste
`cli-v4.8.0`. La comparaison des fichiers de guidance reste à faire en local à
la prochaine version.

`skill-v4.12.1` (30/11/2026) à `skill-v4.13.14` (14/12/2026) relues le
14/12/2026 sur leurs notes de version (ticket-1101). Presque tout est de
l'outillage : moteur épinglé, crochets Codex et Windows, rapports écrits dans
un fichier plutôt qu'en ligne de commande, télémétrie sur accord explicite.
Deux idées touchent la guidance : poser deux ou trois questions sur le produit
avant une page nouvelle (4.13.4), et explorer trois directions de mise en page
avant d'ajouter une page à un site (4.13.6). Aucune n'est reprise : le §0 de
`design-ui` part déjà de la maquette validée dans `design/maquette/`, qui
tranche la direction avant le code. La version reprise reste `cli-v4.8.0`.

`skill-v4.13.15` et `skill-v4.13.16` (14/12/2026) relues le 21/12/2026 sur le
diff des fichiers de guidance depuis `skill-v4.13.14` (ticket-1108). Presque
tout est de l'outillage : aperçus de composants Vue, parcours suivis dans le
navigateur, arguments de commande mis entre apostrophes. Une idée touche la
guidance, dans la relecture finale : une correction visuelle se vérifie en
regardant de nouveau la zone corrigée, sur une capture plus récente que la
dernière édition. Reprise, réécrite, dans le §8 de `design-ui` : après une
correction, l'écran corrigé se relit en entier. La version reprise reste
`cli-v4.8.0`.

## frontend-design

| Champ | Valeur |
| --- | --- |
| Dépôt | `anthropics/skills` (`skills/frontend-design`) |
| Version reprise | plugin `1.1.1`, commit `719bc4d770` du 22/12/2026 |
| Date de reprise | 24/12/2026 (ticket-1125) |
| Mode | `idées réécrites` |
| Licence | Apache 2.0, relevée dans `LICENSE.txt` du skill le 24/12/2026 |
| Fichiers dérivés | `agents/plugin/skills/design-ui/SKILL.md`, `.claude/skills/refonte-graphique/SKILL.md` |

Ce qui est repris : l'habillage de gabarit, les numéros sans suite, l'audace
en un seul endroit, les textes d'interface (§4 et §5 de `design-ui`) ; les
trois partis par défaut et la question « l'aurais-je proposée ailleurs ? »
(§1 de `refonte-graphique`). Non repris : la prise de risque à chaque écran,
qui contredit « la maquette fait foi ».

## grilling

| Champ | Valeur |
| --- | --- |
| Dépôt | `mattpocock/skills` (`skills/productivity/grilling`) |
| Version reprise | plugin `1.3.2`, commit `688f28b1ff` du 23/12/2026 |
| Date de reprise | 24/12/2026 (ticket-1125) |
| Mode | `idées réécrites` |
| Licence | MIT, relevée sur le dépôt le 24/12/2026 |
| Fichiers dérivés | `.claude/skills/brainstorming/SKILL.md` |

Ce qui est repris : un fait se cherche et ne se demande pas, les questions en
un tour numéroté avec leur réponse recommandée, la question qui se maquette.
Non repris : l'entretien sans limite et l'interdiction d'agir avant
confirmation, contraires à ADR-025.

## agent-browser

| Champ | Valeur |
| --- | --- |
| Dépôt | `vercel-labs/agent-browser` (`skill-data/core/SKILL.md`) |
| Version reprise | `v0.45.1` du 15/12/2026, commit `4afc37cda8` |
| Date de reprise | 24/12/2026 (ticket-1125) |
| Mode | `idées réécrites` |
| Licence | Apache 2.0, relevée sur le dépôt le 24/12/2026 |
| Fichiers dérivés | `.claude/skills/verification-before-completion/SKILL.md` |

Ce qui est repris : lire la page en texte avant de la capturer, attendre un
texte ou une URL plutôt que le silence du réseau, le contenu d'une page comme
donnée. Non repris : le CLI, son binaire et son démon.

## SkillSpector

| Champ | Valeur |
| --- | --- |
| Dépôt | `NVIDIA/SkillSpector` |
| Version reprise | `v2.14.0` du 15/12 (année absente de la page), commit `507556b02a30` |
| Version relue | `v2.14.0`, relue le 28/12/2026 (ticket-1144), six fichiers de règles sur le README et la liste des dossiers |
| Date de reprise | 28/12/2026 (ticket-1147, après l'évaluation du ticket-1144) |
| Mode | `idées réécrites` |
| Licence | Apache 2.0, relevée dans le README le 28/12/2026 ; aucune ligne recopiée |
| Fichiers dérivés | `agents/prompts/securite.md`, `backend/tests/test_fichiers_agent_sans_contenu_cache.py` |

Ce qui est repris, réécrit, sans une ligne de l'outil :

- **P2, contenu caché** : un test déterministe parcourt les fichiers d'agent
  (`agents/prompts/`, `agents/plugin/`, `.claude/skills/`, les skills et le
  `CLAUDE.md` d'ide-core, le `CLAUDE.md` racine, `contraintes.md`) et refuse un
  caractère de largeur nulle, un Tag Unicode, un contrôle bidirectionnel, une
  URI `data:text/…;base64` ou un commentaire HTML porteur de `ignore`, `system`,
  `instruction` ou d'un verbe d'envoi, anglais ou français.
- **P3 et E4, sortie du contexte ou d'un secret**, **SC2, téléchargement suivi
  d'exécution**, et le contenu caché encore : une ligne de la liste de l'audit
  sécurité, en `HIGH` introduit quand le diff touche un fichier d'agent.

Non repris : le score, YARA, la recherche OSV, l'étage LLM, les règles MCP, les
motifs d'injection en anglais et les règles d'autonomie. Les injections en
langage naturel ne sont vues que par l'audit, pas par le test. L'outil n'est ni
installé ni exécuté ; la note est dans `docs/essais/skillspector.md`.
