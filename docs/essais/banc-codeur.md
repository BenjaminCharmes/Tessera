# Banc d'essai du codeur

Corpus : 12 entrées, gel `3b9541eeece9ace54955ed4dd33539c0c4e51c1d8d1674c7e73e33faf558d6c4`.

## Par bras

Chaque bras se lit sur les mêmes entrées (appariées) ; `tests de référence verts` est indicatif et n'entre dans aucune décision.

| bras | cellules | retenues | T1 | V | tours moyens | coût moyen ($) | coût max ($) | jetons (entrée/sortie/cache) | durée moyenne (ms) | durée max (ms) | tests de référence verts |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | 9 | 9 | 0 | 3 | 2.89 | 2.2690 | 2.6477 | 356/110673/9067831 | 20549458 | 177433844 | 2 |
| M | 9 | 9 | 4 | 8 | 2.00 | 2.9582 | 4.1804 | 440/154129/12748712 | 819503 | 2369672 | 3 |
| P | 9 | 9 | 0 | 2 | 2.89 | 2.5156 | 2.7751 | 352/102349/8884374 | 1027962 | 2224703 | 3 |

## Bruit

0 divergence(s) A/A2 sur 0 entrée(s) rejouée(s). Le seuil repose sur 5 entrées : il ne détecte qu'un bruit grossier.

## Conclusion

<!-- banc-codeur-conclusion:debut -->
**Recommandation : non concluant.** A reproduit 1 entrée(s), moins de 7.

C'est une recommandation : l'ADR qui décide appartient à un humain.
<!-- banc-codeur-conclusion:fin -->
## Lecture de l'essai (30/11/2026)

Hors bloc de conclusion : cette section n'est pas régénérée par `banc_codeur_decision.py`.

**Pourquoi l'essai n'est pas concluant.** Le bras A, c'est-à-dire le codeur de production (Sonnet 5.5, prompt
actuel), n'aboutit qu'à 1 entrée sur 9 alors que ces 9 tickets ont tous été approuvés en production. Le banc ne
reproduit donc pas la référence qu'il doit battre, et la règle d'ADR-095 interdit d'en tirer une recommandation.

**Ce que les chiffres montrent, à titre indicatif seulement.**

| bras | modèle | approuvés au 1er tour | approuvés au final | tests verts | coût moyen |
|---|---|---|---|---|---|
| A | Sonnet 5.5, prompt actuel | 0/9 | 1/9 | 3/9 | 2,27 $ |
| M | Opus 5.5, prompt actuel | 4/9 | 6/9 | 8/9 | 2,96 $ |
| P | Sonnet 5.5, prompt P | 0/9 | 1/9 | 2/9 | 2,52 $ |

- Les deux bras Sonnet finissent 6 cellules sur 9 en trois tours, tests rouges, en 9 à 18 minutes ; Opus, dans
  les mêmes copies et avec les mêmes contrôles, laisse des tests verts sur 8 entrées. L'écart tient au modèle, pas
  à l'environnement, mais il est trop grand pour être pris tel quel : en production, le même codeur Sonnet fait
  approuver ces tickets.
- Le journal conservé de l'essai montre 17 écritures refusées hors périmètre ou sur un fichier protégé (`/tmp`,
  `.claude/skills/`) : 13 dans des cellules Sonnet, 4 dans des cellules Opus. Une piste à vérifier, pas une
  explication.
- La durée moyenne de A est faussée par la cellule f175908f8d69, figée 49 h pendant la veille du PC (27-29/11).
- Coût total de l'essai : 69,69 $ estimés, sous le plafond de 100 $.

**Ce qui manque pour lire les refus du 1er tour de A.** Le banc ne conserve ni la remarque du reviewer ni la
sortie des tests d'une cellule : seuls les booléens du résultat restent. La lecture humaine demandée par le
ticket ne peut porter que sur les diffs, encore présents dans `~/.tessera/banc-codeur/essai-1/<id>-A/`.

**Suites possibles, chacune par son propre ticket.**
1. Conserver dans chaque ligne de résultat la remarque du reviewer et la fin de la sortie des tests.
2. Marquer une cellule `indisponible` sur `ProviderIndisponible` au lieu d'arrêter le script (arrêt du 30/11).
3. Comprendre pourquoi Sonnet échoue dans le banc et réussit en production, avant tout nouvel essai payant.
4. Le cas échéant, un essai ciblé « codeur Opus 5.5 » sur une file réelle, la vraie question que pose le bras M.
