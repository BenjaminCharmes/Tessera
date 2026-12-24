.PHONY: help setup doctor dev dev-frontend tauri-dev tauri-build run stop verify test test-fast test-coverage lint openapi check-tickets clean install-hooks

# ─────────────────────────────────────────────────────────────────────────────
# Tessera — Makefile
# ─────────────────────────────────────────────────────────────────────────────

help:
	@echo ""
	@echo "  make setup        — Initialise l'environnement (copie .env.example, installe deps)"
	@echo "  make doctor       — Vérifie les prérequis avant de lancer (à faire en premier)"
	@echo "  make run          — Lance backend + frontend en parallèle (Ctrl+C pour tout arrêter)"
	@echo "  make stop         — Arrête backend et frontend, worker --reload orphelin compris"
	@echo "  make dev          — Lance uniquement le serveur FastAPI en mode reload (port 8100)"
	@echo "  make verify       — Tout ce que la CI vérifie, en local (à faire avant de merger)"
	@echo "  make dev-frontend — Lance uniquement Vite en mode dev (port 5173)"
	@echo "  make tauri-dev    — Lance l'app Tauri (desktop) — nécessite 'make dev' dans un autre terminal"
	@echo "  make tauri-build  — Bundle de production Tauri (backend auto-démarré par l'app)"
	@echo "  make test         — Lance la suite de tests"
	@echo "  make lint         — Type-check avec mypy"
	@echo "  make openapi      — Régénère docs/openapi.json (le contrat que lisent les tests frontend)"
	@echo "  make check-tickets PROJET=<id> — Vérifie les tickets d'un projet avant de les committer"
	@echo "  make clean        — Supprime les artefacts de build et cache"
	@echo "  make install-hooks — Installe les hooks git locaux (recommandé après le premier clone)"
	@echo ""

setup:
	@[ -f .env ] || cp .env.example .env
	@echo "→ .env créé. Ouvre-le et ajoute ta ANTHROPIC_API_KEY."
	cd backend && uv sync --extra dev
	cd frontend && npm install

doctor:
	cd backend && uv run python -m tessera.doctor

# `run` repose sur `trap`/`wait`, sémantiques POSIX : sous Windows, c'est
# `scripts/tessera.ps1 run` qui fait ce travail. Les deux vérifient d'abord
# les prérequis — les deux pannes de ticket-050 étaient détectables avant le
# lancement.
run: doctor
	@echo "→ Lancement Tessera : backend (port 8100) + frontend (port 5173)"
	@echo "→ Ctrl+C pour arrêter les deux processus"
	@trap 'kill 0' SIGINT SIGTERM; \
	 (cd backend && uv run uvicorn tessera.main:app --reload --host 127.0.0.1 --port 8100 --env-file ../.env) & \
	 (cd frontend && npm run dev) & \
	 wait

dev:
	@echo "→ Serveur démarré sur http://localhost:8100"
	@echo "→ Swagger UI : http://localhost:8100/docs"
	cd backend && uv run uvicorn tessera.main:app \
		--reload \
		--host 127.0.0.1 \
		--port 8100 \
		--env-file ../.env

dev-frontend:
	cd frontend && npm run dev

stop:
	@echo "→ Arrêt de Tessera"
	-@powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $$_.CommandLine -like '*uvicorn*' } | ForEach-Object { Stop-Process -Id $$_.ProcessId -Force }" 2>/dev/null || true
	-@powershell -NoProfile -Command "Get-CimInstance Win32_Process -Filter \"Name='node.exe'\" | Where-Object { $$_.CommandLine -like '*vite*' } | ForEach-Object { Stop-Process -Id $$_.ProcessId -Force }" 2>/dev/null || true
	-@pkill -f 'uvicorn tessera' 2>/dev/null || true
	-@pkill -f 'vite' 2>/dev/null || true
	@echo "→ Arrêté. Vérifie avec make doctor que les ports sont libres."

tauri-dev:
	@echo "→ Lancement de Tessera en mode desktop (Tauri)"
	@echo "→ Assure-toi que 'make dev' tourne dans un autre terminal (FastAPI sur :8100)"
	cd frontend && npm run tauri-dev

tauri-build:
	@echo "→ Build production Tauri"
	cd frontend && npm run tauri-build

verify:
	@echo "→ 1/5 Backend — pytest"
	cd backend && uv run pytest -q -m "not integration"
	@echo "→ 2/5 Backend — mypy (cette plateforme, puis linux comme la CI)"
	cd backend && uv run mypy src/ && uv run mypy --platform linux src/
	@echo "→ 3/5 Frontend — typecheck"
	cd frontend && npm run typecheck
	@echo "→ 4/5 Frontend — lint + vitest"
	cd frontend && npm run lint && npm run test -- --run
	@echo "→ 5/5 E2E — playwright"
	cd frontend && npm run test:e2e
	@echo ""
	@echo "Vert. Reste hors de portée ici : cargo check (Rust absent de ce poste)."
	@echo "Il ne tourne en CI que si frontend/src-tauri/ a changé."

test:
	cd backend && uv run pytest -v

test-fast:
	cd backend && uv run pytest -q

test-coverage:
	@echo "→ Backend coverage"
	cd backend && uv run pytest -q -m "not integration" --cov=tessera --cov-report=term-missing --cov-report=html:htmlcov
	@echo "→ Frontend coverage"
	cd frontend && npm run test:coverage

# Lit les tickets d'un projet comme le chargeur et nomme le fichier et le champ
# fautifs ; sort en erreur au moindre problème (ticket-433).
check-tickets:
	@[ -n "$(PROJET)" ] || { echo "usage : make check-tickets PROJET=<id>"; exit 2; }
	cd backend && uv run python -m tessera.services.projets.ticket_check "$(PROJET)"

lint:
	cd backend && uv run mypy src/ && uv run mypy --platform linux src/

# Un test backend échoue quand docs/openapi.json est périmé : à relancer après
# toute route ou tout modèle de réponse modifié (ticket-684).
openapi:
	cd backend && uv run python -m tessera.openapi_export

# Dans un worktree, `.git` est un fichier : le dossier des hooks se demande à
# git, qui rend celui du dépôt principal (partagé) ou `core.hooksPath` (ticket-1122).
install-hooks:
	@hooks="$$(git rev-parse --git-path hooks)" && \
	mkdir -p "$$hooks" && \
	cp scripts/hooks/pre-push "$$hooks/pre-push" && \
	chmod +x "$$hooks/pre-push" && \
	echo "→ Hook pre-push installé dans $$hooks/"

clean:
	find . -type d -name "__pycache__" -not -path "*/.venv/*" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -not -path "*/.venv/*" -delete 2>/dev/null || true
	rm -rf backend/.pytest_cache backend/.mypy_cache
	rm -rf frontend/dist frontend/.vite
