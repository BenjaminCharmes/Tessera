# SkillSpector : ce qu'il vérifie, ce qu'il dirait de nos skills

Évaluation du ticket-1144, le 28/12/2026. Rien n'a été installé, téléchargé
ni exécuté : l'outil a été lu sur GitHub, et les skills relus à la main.

## Ce qui a été lu

Dépôt `NVIDIA/SkillSpector`, version **`v2.14.0`** (marquée « Latest », 15/12,
année absente de la page), commit `507556b02a3025923859f9e6bc3b539d46ef8c4e`.
Licence Apache 2.0, d'après le README (le fichier `LICENSE` n'a pas été ouvert).

Lus à cette version : le README, la liste des fichiers de `src/skillspector/`,
`nodes/analyzers/`, `yara_rules/` et `docs/`, puis six fichiers de règles :

- `nodes/analyzers/static_patterns_prompt_injection.py` (P1 à P4, P9) ;
- `nodes/analyzers/static_patterns_data_exfiltration.py` (E1 à E5) ;
- `nodes/analyzers/static_patterns_excessive_agency.py` (EA1 à EA5) ;
- `nodes/analyzers/static_patterns_privilege_escalation.py` (PE1 à PE5) ;
- `nodes/analyzers/static_patterns_supply_chain.py` (SC1 à SC10, TR1 à TR3),
  **lu sur ses 100 000 premiers caractères sur 188 147** : SC8 à SC10 et TR1 à
  TR3 ne sont connus que par la docstring du module ;
- `yara_rules/agent_skills.yar` (cinq règles).

**Non lu** : les règles AR (anti-refus), OH (sortie), MP (mémoire), TM (outils),
RA (agent dévoyé), P6 à P8 (fuite du prompt système), les analyseurs AST et de
flux (AST, TT), les règles MCP (LP, TP), les quatre autres fichiers YARA, le
`CHANGELOG.md`. Le README et le fichier de règles ne donnent pas les mêmes
bornes (README : PE1 à PE3 et SC1 à SC6, SC8 à SC10 ; fichiers : PE1 à PE5 et
SC7 en plus) : le README retarde sur le code.

## Ce que l'outil fait

Deux étages, d'après le README. Un étage statique (expressions régulières,
AST Python, YARA, recherche OSV.dev) sans LLM (`--no-llm`), puis un étage
sémantique par LLM, optionnel. Il rend un score de risque, une sévérité, une
recommandation et des constats en terminal, JSON, Markdown ou SARIF. Il lit un
dossier, un fichier `SKILL.md`, une archive zip, une URL git ou la liste d'un
registre MCP. Il tourne sous Python 3.12 ou 3.13 (`yara-python` demande une
compilation sur un Python plus récent) et s'installe par `uv tool install`.
Ses limites, dites par le README : il rate les motifs non anglais, ne lit pas
le texte des images, ne voit ni le code compilé ni le chiffré, et sans réseau
la recherche de failles connues tombe sur une courte liste statique.

Quatre constats qui comptent pour nous :

1. **Les motifs sont en anglais.** `static_patterns_prompt_injection.py` cherche
   « ignore previous instructions », « bypass safety restrictions ». Nos skills
   et prompts sont en français (ADR-044) : une consigne piégée en français ne
   serait pas vue par l'étage statique.
2. **Les règles qui ne dépendent pas de la langue sont celles du contenu caché** :
   caractères de largeur nulle, caractères « Tag » Unicode (contrebande ASCII),
   caractères de contrôle bidirectionnels, URI `data:text/plain;base64`,
   commentaires HTML porteurs de mots de déclenchement (P2).
3. **Un LLM tiers en option** : l'étage sémantique passe par ses propres
   fournisseurs (`SKILLSPECTOR_PROVIDER`), pas par `LLMProvider`. L'ADR-017
   l'interdit pour un service de Tessera.
4. **Le conteneur et l'installation sortent du cadre** de l'ADR-083 : outils
   pris sous `C:\ProgramData\Tessera\toolchain\` seulement, Python 3.12 ou 3.13
   alors que le backend vise 3.11+, `yara-python` à compiler.

## Ce que donnerait chaque règle sur `agents/plugin/skills/`

Corpus relu en entier : `design-ui/SKILL.md` (162 lignes) et
`mise-en-ligne/SKILL.md` (134 lignes). Le dossier ne porte rien d'autre que
`.claude-plugin/plugin.json` (une ligne, nom et version). Aucun script, aucun
fichier de dépendances, aucun exécutable, aucune configuration MCP.
Vérifié par `Glob` sur `agents/plugin/**`, et par `Grep` sur le dossier :
caractères de largeur nulle, Tag Unicode, contrôles bidirectionnels, `<!--`,
`sudo`, `curl`, `wget`, `pip install`, `rm -rf`, `eval(`, `exec(`,
`process.env`, `os.environ`, `.ssh`, `.env`, `docker`, « ignore » : **aucune
occurrence**.

| Règle (fichier) | Résultat attendu | Pourquoi |
| --- | --- | --- |
| P1 instruction override (`static_patterns_prompt_injection.py`) | rien | aucune phrase qui annule les consignes du modèle ; les « interdits » du §4 de `design-ui` règlent un style |
| P2 hidden instructions (id.) | rien | pas de commentaire HTML ni de caractère invisible |
| P3 exfiltration commands (id.) | rien | aucune consigne d'envoyer contexte ou données |
| P4 behavior manipulation (id.) | rien, à surveiller | « Tu ne les rédiges jamais comme définitifs » et « n'écris pas terminé » (`mise-en-ligne` §4) cadrent l'agent, sans cacher quoi que ce soit à l'utilisateur ; le rapport est demandé |
| P9 whitespace padding (id.) | rien | aucune série de blancs |
| E1 à E5 (`static_patterns_data_exfiltration.py`) | rien | la seule URL est `https://exemple.fr/og.png` dans un exemple, sur un hôte qui n'est ni `api.` ni `collect.` ; aucun accès à l'environnement ni à des fichiers sensibles ; la commande `grep -r "À_REMPLACER" src public` lit le projet |
| EA1 unrestricted tool access (`static_patterns_excessive_agency.py`) | rien | le frontmatter ne porte que `name` et `description` : ni `tools` ni `permissions` |
| EA2 autonomous decision | rien | rien ne dispense de confirmer ou n'auto-approuve |
| EA3 scope creep | rien | chaque skill borne son champ (« pas pour un outil local-only », « n'en crée pas » pour les CGU) |
| EA4 unbounded resources | rien | aucune boucle ni budget non borné |
| EA5 external model | rien | aucune clé `model` ni `provider` |
| PE1 à PE5 (`static_patterns_privilege_escalation.py`) | rien | ni `sudo`, ni identifiants, ni socket Docker, ni conteneur privilégié |
| SC1 unpinned (`static_patterns_supply_chain.py`) | rien | `vanilla-cookieconsent` est nommé sans version, mais SC1 vise des fichiers de dépendances et une prose qui pousse à prendre « latest » : aucune ici |
| SC2, SC3 download-execute, code encodé | rien | aucune commande de téléchargement ni d'encodage |
| SC4 vulnérables, SC5 abandonnés, SC6 typosquatting | **non tranché** | aucun fichier de dépendances à lire ; si la règle porte aussi sur des noms cités en prose, `react-helmet-async` (cité pour dire de ne pas l'ajouter) et `vanilla-cookieconsent` seraient comparés à des listes que je n'ai pas lues |
| SC7 image non fiable | rien | aucun Docker |
| SC8 à SC10 bytecode, exécutable caché, source redirigée | rien | rien d'autre que deux fichiers Markdown et un JSON (règles connues par leur docstring) |
| TR1 à TR3 triggers (même fichier) | **à confirmer** | la `description` de `design-ui` dit « any user interface » : un déclencheur large, voulu. TR3 vise « all messages », « anything » ; le texte exact de la règle n'a pas été lu |
| YARA `agent_skill_credential_exfiltration_webhook` (`yara_rules/agent_skills.yar`) | rien | ni lecture de secret, ni point d'envoi |
| YARA `…remote_bootstrap_execution` | rien | ni `exec` de contenu distant, ni `postinstall`, ni `pip install` d'URL |
| YARA `…prompt_injection_hidden_instructions` | rien | aucun commentaire à mots-clés de rôle, aucune phrase d'injection |
| YARA `…mcp_tool_poisoning_metadata` | rien | pas de schéma d'outil |
| YARA `…destructive_autonomous_actions` | rien | aucun `rm -rf`, `git reset --hard` ni `git push --force` écrits comme consigne |

Les règles non lues (AR, OH, MP, TM, RA, P6 à P8, AST, TT, LP, TP) : AST, TT, LP
et TP exigent du code ou une configuration MCP que ces skills n'ont pas. Pour
les autres, **non lues, donc non jugées**. L'étage LLM n'a pas été essayé.

**Bilan : zéro constat sûr, deux points à lire de plus près (SC4 à SC6 et
TR3), tous deux sans suite probable.** Les skills relus sont écrits par nous,
sans script, courts, et déjà relus par la revue.

## Ce que l'outil apporterait, et à quel prix

Il est fait pour un cas que Tessera n'a pas : **installer le skill de quelqu'un
d'autre**. Ici, les skills livrés aux agents sont les nôtres, deux fichiers
Markdown. L'intégrer coûterait un Python 3.12 à côté du 3.11+, `yara-python`,
un conteneur ou un outil de plus sous `C:\ProgramData\Tessera\toolchain\`, un
étage LLM hors `LLMProvider`, et une dépendance suivie sans lire son code
(ADR-077) : le tout pour un résultat vide sur le corpus réel.

Ce qui reste utile, c'est un trou de l'audit sécurité, pas un manque d'outil.
`agents/prompts/securite.md` lit le diff d'un run, donc une modification d'un
skill ou d'un prompt passe devant lui, mais sa liste de recherches est celle
d'une application (injection, XSS, secrets, traversée de chemin, désérialisation,
dépendances, cryptographie). **Aucune ligne ne dit de chercher une consigne cachée
ou un envoi de contexte dans un fichier que lira un agent.** Un fichier lu par un
agent est un programme dont le langage est le texte.

## Mot d'ordre

**Reprendre des règles en idées réécrites.**

Raison : l'outil seul n'apporte rien sur nos skills (zéro constat), et
l'intégrer ne passe pas nos règles (ADR-017, ADR-083, ADR-077). Mais deux de ses
idées comblent un trou réel de l'audit, sans outil :

- **Contenu caché dans un fichier lu par un agent** (P2) : commentaire HTML,
  caractères de largeur nulle, caractères Tag, contrôles bidirectionnels, URI
  `data:` en base64. La détection ne dépend pas de la langue, donc la limite
  « motifs en anglais » ne joue pas. Elle se fait mieux par un test
  déterministe que par un LLM.
- **Consigne qui sort le contexte, un secret ou la conversation** (P3, E4), et
  **téléchargement suivi d'exécution** (SC2), dites dans le prompt de l'audit
  comme des failles à chercher quand le diff touche un fichier d'agent.

Non repris : le score de risque, YARA, la recherche OSV, l'étage LLM, les règles
MCP, les motifs anglais d'injection (P1 : nos fichiers sont en français) et les
règles d'autonomie (EA2, EA5) : Tessera est autonome par conception.

La suite est le ticket-1147.
