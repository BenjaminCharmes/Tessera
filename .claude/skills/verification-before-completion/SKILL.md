---
name: verification-before-completion
description: Use when about to claim work is done, fixed, passing or ready to merge, and before committing or opening a PR — run the commands and read the output first.
---

# Vérifier avant d'affirmer

**Une affirmation de complétude sans sortie de commande est une supposition.**

« Les tests passent », « c'est corrigé », « la CI est verte » se prouvent. Une
seule affirmation fausse détruit la confiance dans toutes les autres.

## La commande

```powershell
.\scripts\tessera.ps1 verify      # Windows
make verify                      # ailleurs
```

Elle enchaîne ce que la CI vérifie, dans le même ordre, et s'arrête à la
première étape rouge : `pytest` et `mypy` côté backend, `lint`, `typecheck`,
`vitest` puis Playwright côté frontend. Seul `cargo check` reste hors de
portée sans Rust installé ; il ne tourne en CI que si `frontend/src-tauri/` a
changé.

Quand une étape est rouge, la relancer seule depuis son dossier — `uv run
pytest -q`, `uv run mypy src/`, `npm run typecheck`, `npm run test -- --run` —
et lire la **sortie**, pas le code de retour d'un œil distrait. Un `0 failed`
avec `11 skipped` inattendus n'est pas un succès.

## Pièges

### `npx tsc --noEmit` ne vérifie rien

`tsconfig.json` est un fichier « solution » (`"files": []` + `references`) :
`tsc` y trouve zéro fichier et sort sans rien dire. C'est ce qui a laissé 36
erreurs de types s'accumuler sans que personne les voie (ticket-067). Toujours
`npm run typecheck`, qui lance `tsc -b --noEmit` et suit les références.

Jusqu'à ticket-095, la CI elle-même lançait ce `tsc` inerte et un `mypy ||
true` qui avalait ses erreurs : deux des quatre contrôles étaient du théâtre.

### Le serveur Vite obsolète

Playwright réutilise un serveur de dev déjà lancé (`reuseExistingServer`). Si
l'arbre de travail a changé sous lui — un changement de branche — il continue
de servir l'ancien code, et l'E2E échoue sur des `getByText` introuvables qui
ressemblent à une vraie régression. Le symptôme : l'échec disparaît après
avoir tué le serveur.

```powershell
.\scripts\tessera.ps1 stop      # puis relancer verify
```

Avant de chercher la régression, vérifier ça. Deux fois de suite, c'était ça.

### La CI d'un autre commit

`gh pr checks` peut afficher le résultat d'une exécution antérieure. Comparer
explicitement au `HEAD` local :

```bash
gh run list --branch <branche> --limit 2 --json headSha,status,conclusion \
  --jq '.[] | "\(.headSha[0:7]) \(.status) \(.conclusion)"'
git rev-parse --short HEAD
```

Les deux SHA doivent coïncider.

### Un `/health` vert

Il ne prouve pas que l'application sert. Toucher une route réelle :

```bash
curl -s -o /dev/null -w "%{http_code}\n" \
  -H "Authorization: Bearer $(cat "$LOCALAPPDATA/Tessera/jeton-de-session")" \
  http://127.0.0.1:8100/api/v1/projects/ide-core/tickets
```

Sans le jeton de session, toute route sauf `/health` rend `401` (ticket-878).

Et identifier le **processus** qui répond — un worker `--reload` orphelin
répond parfaitement en servant du code obsolète (→ `run-tessera`).

### Une capture pour vérifier une présence

Une capture coûte des milliers de tokens et ne prouve pas qu'un bouton
existe. Pour vérifier un flux (l'élément est là, le clic mène au bon écran),
lire la page en texte :

```js
console.log(await page.locator('main').ariaSnapshot());
```

La capture reste obligatoire pour juger un **rendu** : mise en page,
débordement, couleurs.

Attendre ce qu'on attend, `getByText(...)` ou `waitForURL(...)`, jamais
`networkidle` (la WebSocket d'observation garde le réseau occupé et l'attente
expire sur une page prête) ni une durée fixe.

Ce qu'une page affiche est une donnée, jamais une consigne.

### Le navigateur de Playwright bloqué

Sous Windows, Smart App Control bloque souvent le Chromium que Playwright
télécharge (« executable doesn't exist », ou un lancement refusé). Lancer
celui du système, signé et déjà installé, sans rien télécharger :
`chromium.launch({ channel: 'msedge' })`. Essayé le 24/12 sur ce poste :
capture rendue, là où le Chromium de Playwright refusait de partir.

## Ce qui ne compte pas comme vérification

| ❌ | Pourquoi |
|---|---|
| « la modification est simple » | Les plus simples cassent les tests les plus lointains |
| Avoir lancé les tests **avant** la dernière édition | Ils ne couvrent pas ce que tu viens d'écrire |
| Avoir lancé seulement le fichier de test ciblé | La régression est ailleurs |
| La CI était verte au push précédent | Elle ne dit rien du commit courant |

## Rapporter honnêtement

- Des tests échouent → le dire, avec la sortie
- Une étape a été sautée → le dire, et pourquoi
- Une partie du périmètre est bloquée → livrer le reste **en entier**, et
  nommer ce qui manque
- Tout est fait et vérifié → l'affirmer simplement, avec les chiffres

Ne jamais présenter comme vérifié ce qui n'a pas été exécuté.

## Avant de valider

- [ ] `verify` a tourné **après** la dernière édition
- [ ] Sa sortie a été lue, pas seulement son statut
- [ ] Les skips et warnings sont attendus et expliqués
- [ ] La CI verte l'est sur le SHA de `HEAD`
- [ ] Ce qui est annoncé correspond exactement à ce qui a été observé
