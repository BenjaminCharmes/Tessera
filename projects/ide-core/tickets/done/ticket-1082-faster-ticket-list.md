---
agent: codeur
created: 2026-12-03
depends_on: []
estimated_days: 1
id: ticket-1082
plan: true
pr_number: null
priority: medium
status: done
title: 'The ticket list answers faster: compressed responses and no second validation
  of the list'
type: fix
---

# ticket-1082 — Une liste de tickets plus rapide

## Objectif
Que l'onglet des tickets d'un gros projet s'ouvre sans attendre deux secondes.

## Contexte
`GET /api/v1/projects/ide-core/tickets` (`backend/src/tessera/routers/tickets.py`, `list_tickets`)
répond en 2 s environ pour 1 050 tickets et 3 Mo de JSON (mesuré le 03/12 ; 2 à 7 s à l'audit UI
du 02/12). La lecture des fichiers ne compte que pour 0,3 s : `TicketService` garde déjà les tickets
analysés en cache (`_cached_parse`), et `model_dump_json` de la réponse prend 0,01 s. Le reste vient
de la réponse elle-même : FastAPI revalide chaque `Ticket` contre `response_model` avant de
l'encoder, et les 3 Mo partent sans compression (aucun `GZipMiddleware` dans `main.py`).

Le frontend lit `body` dans la liste (`frontend/src/hooks/useCriteresDuTicket.ts`, recherche de
`frontend/src/lib/filtresTickets.ts`) : la réponse garde donc tous ses champs.

## Solution proposée
- `main.py` ajoute `GZipMiddleware` (seuil d'environ 1 Ko). Aucun flux ne doit être compressé ni
  retenu : vérifier les WebSocket (non concernées par le middleware) et toute réponse en flux ou
  `text/event-stream` s'il en existe ; les images (`FileResponse` de `routers/captures.py`) peuvent
  être exclues par type.
- `list_tickets` renvoie une réponse déjà encodée (`TicketListResponse(...).model_dump_json()` dans
  une `Response` de type `application/json`) pour éviter la seconde validation, en gardant
  `response_model` pour la documentation OpenAPI (`response_class` / `responses`).
- Rien ne change dans la forme du JSON.

## Critères d'acceptation
- [ ] Un test vérifie qu'une requête `GET /api/v1/projects/<id>/tickets` avec `Accept-Encoding: gzip` reçoit `Content-Encoding: gzip`
- [ ] Un test vérifie que le JSON de `list_tickets` garde les mêmes clés qu'avant (`tickets`, `unreadable`, et `body` sur chaque ticket)
- [ ] Un test vérifie qu'une réponse sous le seuil, ou une image servie par `routers/captures.py`, n'est pas compressée
- [ ] `backend/src/tessera/main.py` déclare `GZipMiddleware`

## Ce que ça ne fait pas
Ne retire pas `body` de la liste ; ne touche pas au cache de `TicketService`.