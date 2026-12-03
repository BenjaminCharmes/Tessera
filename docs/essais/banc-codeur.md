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

## Lecture de l'essai 2 (02/12/2026)

Ticket-1064 : bras A et M rejoués sur les neuf mêmes entrées, résultats dans `resultats-essai-2.jsonl`, 18 cellules
`ok`, 42,42 $. Le bloc de conclusion ci-dessus reste celui de l'essai 1 ; `banc_codeur_decision.py` sur l'essai 2
rend le même verdict : **non concluant**, A reproduit 1 entrée sur 9.

| bras | approuvés au 1er tour | approuvés au final | tests verts au final | coût moyen |
|---|---|---|---|---|
| A, Sonnet 5.5 | 1/9 | 1/9 | 2/9 | 1,86 $ |
| M, Opus 5.5 | 3/9 | 4/9 | 5/9 | 2,85 $ |

M passe de 6/9 (essai 1) à 4/9 : l'écart entre deux passes d'un même bras vaut à peu près l'écart entre les bras.

**Les refus de A, par famille.** Huit cellules refusées. La trace de quatre d'entre elles est illisible (voir
la famille 4).

1. **Échec de test jamais transmis au codeur** (d2d609427df4, 5b52ca2d3acc, 9766766d7159). Le même ruff `I001`
   (imports à trier, corrigeable par `--fix`) revient aux trois tours. Dans `_tours`, le codeur ne reçoit que
   `controle.retour` : la sortie des tests ne lui parvient jamais, et quand les contrôles n'ont rien à redire, le
   retour est vide. En production, `pipeline_testeur.py` met le détail des échecs dans `run.test_context`. M bute
   exactement de la même façon sur d2d609427df4 et 9766766d7159.
2. **Entrée impossible à réussir dans le banc** (9766766d7159). Le ticket demande une phrase dans
   `.claude/skills/new-ticket/SKILL.md`, un chemin que le garde-fou refuse au codeur. Le reviewer exige ce fichier
   aux trois tours, pour A comme pour M.
3. **Verrou retouché à la main** (a914ba2e0a38). Les tests sont verts, mais le reviewer refuse un `uv.lock` qui
   cite `httpx2` sans en écrire le bloc. A et M font la même erreur : l'entrée ne départage pas les bras.
4. **Trace illisible** (5c10f94ccd20, f175908f8d69, 2abeb642b9d6, 5f919bcf4e94). `_lancer` colle stderr après
   stdout, et `tronquer` garde les 4 000 derniers caractères : ce ne sont que des avertissements pytest-asyncio.
   La ligne d'échec est perdue. M réussit trois de ces entrées (f175908f8d69 et 2abeb642b9d6 au 1er tour,
   5f919bcf4e94 au 2e) : c'est le seul signal propre au modèle, sur trois entrées, sans cause lisible.

**Deux autres écarts avec la production.** Le reviewer et le validateur du banc tournent sans outil
(`allow_tools=False`). En production, le reviewer a les outils de relecture (`assemblage_run.py`). Plusieurs
retours le signalent eux-mêmes (« faute d'outil de lecture, seul le diff a été lu »). Le validateur, lui, ne
reçoit pas la sortie des tests et ne peut pas juger un critère « pytest et mypy passent ».

**Modèle, prompt ou banc ?** D'abord le banc. Les trois refus de A dont la cause est lisible tiennent au banc
(familles 1 à 3), et ils frappent M aussi. Le banc retire au codeur ce qui, en production, permet de corriger au
2e tour. Le bras le plus lourd souffre donc moins : il réussit plus souvent du premier coup. L'avance de M est
réelle mais mince (trois entrées), et elle ne se lit pas dans les traces. Le prompt n'est pas en cause : A et M
partagent le même.

**Ticket de suite proposé (un seul).** Aligner le banc sur la production avant tout nouvel essai payant :
transmettre au codeur le détail des échecs (`extract_failure_details`) avec le retour des contrôles ; garder dans
la trace ce même extrait plutôt que la fin brute ; donner au reviewer les outils de relecture de production ;
écarter du corpus une entrée dont le ticket exige un chemin refusé au codeur. Puis rejouer A seul (~17 $) : s'il
ne reproduit toujours pas 7 entrées sur 9, le banc ne mesure pas le codeur de production, et on s'arrête là.

## Lecture de l'essai 3 (02/12/2026)

Ticket-1066 a aligné le banc sur la production : le codeur reçoit le détail des échecs avec le retour des
contrôles, la trace garde cet extrait, le reviewer a les outils de relecture, le validateur reçoit le résultat
des tests. Bras A seul, rejoué sur les neuf mêmes entrées, résultats dans `resultats-essai-3.jsonl`, 9 cellules
`ok`, 16,80 $.

| bras | approuvés au 1er tour | approuvés au final | tests verts au final | coût moyen |
|---|---|---|---|---|
| A, Sonnet 5.5 (essai 2) | 1/9 | 1/9 | 2/9 | 1,86 $ |
| A, Sonnet 5.5 (essai 3) | 2/9 | 7/9 | 8/9 | 1,87 $ |

**A reproduit 7 entrées sur 9**, le seuil de `MIN_REPRODUITES_A` : le banc mesure désormais le codeur de
production. Le coût par cellule ne bouge pas ; ce qui change, c'est que le 2e et le 3e tour corrigent enfin
quelque chose. Cinq des sept approbations arrivent après un refus, comme en production.

**Les deux refus.**
- 5c10f94ccd20 : le fond est approuvé, mais `ticket_service.py` passe à 462 lignes pour un plafond de 450, et le
  codeur ne découpe pas le fichier en trois tours. C'est un refus de production, pas un défaut du banc.
- 9766766d7159 : l'entrée exige `.claude/skills/new-ticket/SKILL.md`, refusé au codeur ; tests verts, refus du
  reviewer aux trois tours. Elle reste impossible et devrait sortir du corpus avant tout essai suivant.

**Bras M, rejoué ensuite dans le même banc** (9 cellules `ok`, 19,75 $). `banc_codeur_decision.py` sur les
18 cellules de l'essai 3 : **meilleur : M**.

| bras | approuvés au 1er tour | approuvés au final | tests verts au final | tours moyens | coût moyen | durée moyenne |
|---|---|---|---|---|---|---|
| A, Sonnet 5.5 | 2/9 | 7/9 | 8/9 | 2,44 | 1,87 $ | 24 min |
| M, Opus 5.5 | 5/9 | 7/9 | 9/9 | 1,67 | 2,19 $ | 19 min |

Les deux bras échouent sur les deux mêmes entrées (le plafond de lignes de 5c10f94ccd20, l'entrée impossible
9766766d7159). L'écart est ailleurs : Opus réussit du premier coup trois tickets que Sonnet n'obtient qu'après un
refus (d2d609427df4, 5f919bcf4e94, 2abeb642b9d6). Il coûte 17 % de plus par ticket, contrôles compris, mais tourne
moins longtemps : un tour de moins sur trois tickets, c'est une relecture et une validation de moins.

**Limites.** Neuf entrées dont deux ne départagent rien : la différence tient sur trois tickets. Le bruit d'un
même bras n'est pas mesuré dans ce banc (aucune entrée rejouée deux fois), et entre les essais 1 et 2, M a varié
de deux entrées. Le verdict est celui de la règle figée par ADR-095 ; changer le codeur de production reste une
décision humaine, à écrire dans une ADR.
