# Essai : le contrôle après file sur neuf défauts réels

ADR-101, spec `docs/superpowers/specs/2026-12-26-controle-apres-file-design.md` § 6,
méthode d'ADR-095. Ticket-1140 (banc), ticket-1142 (juge réel et rejeu).

## Fichiers

- `controle-apres-file/corpus.json` : neuf défauts au SHA d'avant leur correction, puis les
  files saines au SHA d'après. Seuls des SHA et des phrases : les dépôts sont privés.
  `gel_sha256` couvre les entrées ; `statut` vaut `a_relire` tant qu'un humain n'a pas relu
  les correspondances, `gele` ensuite. Le banc refuse tout appel mesuré avant `gele`.
- `controle-apres-file/resultats.jsonl` : une ligne par file et par bras, qui recopie le gel.
- `scripts/banc_controle*.py` : lecture du corpus, règle, rejeu.

## Règle, figée avant le premier appel

Un bras est adoptable s'il retrouve au moins 7 des 9 défauts (dont 2 des 4 de Devinoo),
avec `reproduit` et une preuve, ne bloque aucune file saine, et tient une médiane de 8 $ et
de 45 minutes au plus par file. De 5 à 6 retrouvés, ou un seul faux bloquant : non concluant.
Deux bras adoptables : la médiane de coût la plus basse, A à égalité. Un bras sans résultat
`ok` pour chaque file est incomplet. Plafond de l'essai : 60 $, contrôlé avant chaque file
avec la part maximale d'un contrôle (15 $).

## État au 28/12

Corpus en `a_relire`. Deux preuves Devinoo à confirmer (e2e, focus) ; aucune file saine
encore admissible (sept jours sans correction exigés).

```bash
python scripts/banc_controle.py verifier --depot devinoo=projects/devinoo --depot kadoomi=projects/kadoomi \
  --depot carriere=projects/carriere --depot portfolio=projects/portfolio
python scripts/banc_controle.py conclure
```
