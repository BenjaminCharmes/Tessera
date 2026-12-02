"""Real roles of a bench cell: uv sync, coder, tests, reviewer and validator.

Ticket-1055, ADR-095. Imports `provider_pour_role`, `lire_verdict`,
`ValidatorService` and `_extract_criteria` read only; never `Orchestrator`,
`RunLock`, delivery or the database. Not covered by a model call in tests.
"""
from __future__ import annotations

import asyncio
import os
import subprocess
import time
from pathlib import Path

from banc_codeur_bras import Bras
from banc_codeur_cellule import Appel, Controle, IndisponibleErreur, Roles, diff_de_la_copie

from tessera.config import settings
from tessera.services.agents.agent_runner import OUTILS_DE_RELECTURE
from tessera.services.pipeline.pipeline_text import _extract_criteria
from tessera.services.providers.noms import ProviderIndisponible
from tessera.services.providers.par_role import modele_du_role, provider_pour_role
from tessera.services.verdicts.reviewer_schema import REVIEWER_SCHEMA
from tessera.services.verdicts.validator import ValidatorService
from tessera.services.verdicts.verdict_reviewer import lire_verdict
from tessera.services.verification.resultat_de_test import TestResult

_MAX_TOKENS = 8192
_VERIFIER = "../scripts/verifier.py"
# L'extra `dev` porte pytest et mypy ; `--frozen` laisse `uv.lock` hors du diff du codeur.
COMMANDE_ENV = ["uv", "sync", "--frozen", "--extra", "dev"]
COMMANDE_TESTS = ["uv", "run", "--frozen", "--extra", "dev", "python", _VERIFIER, "--impact", "base"]


_DEPOT = Path(__file__).resolve().parent.parent


class EnvironnementRefuse(RuntimeError):
    """The shared environment named by `BANC_VENV` cannot serve the bench."""


def environnement_partage() -> Path:
    """Return the existing venv named by `BANC_VENV`; never create it."""
    brut = os.environ.get("BANC_VENV", "")
    if not brut:
        raise EnvironnementRefuse("BANC_VENV is not set")
    venv = Path(brut)
    if not venv.is_absolute():
        raise EnvironnementRefuse(f"BANC_VENV must be an absolute path: {brut}")
    if not ((venv / "Scripts" / "python.exe").is_file() or (venv / "bin" / "python").is_file()):
        raise EnvironnementRefuse(f"no interpreter in {venv}")
    # Le backend de Tessera tourne sur son propre .venv : on n'y touche pas.
    if venv.resolve() == (_DEPOT / "backend" / ".venv").resolve():
        raise EnvironnementRefuse("BANC_VENV is the Tessera backend environment")
    return venv


def env_des_commandes(venv: Path) -> dict[str, str]:
    """Copy of `os.environ` pointing `uv` at `venv`; the process environment is untouched."""
    return {**os.environ, "UV_PROJECT_ENVIRONMENT": str(venv)}


async def _lancer(commande: list[str], cwd: Path, env: dict[str, str]) -> tuple[bool, str]:
    """Verdict of the command and its output (stdout then stderr)."""

    def _run() -> tuple[bool, str]:
        fini = subprocess.run(commande, cwd=cwd, capture_output=True, env=env)
        sortie = (fini.stdout or b"") + (fini.stderr or b"")
        return fini.returncode == 0, sortie.decode("utf-8", "replace")

    return await asyncio.to_thread(_run)


def _coeur(dossier: Path, bras: Bras, venv: Path) -> Roles:
    codeur = provider_pour_role(dossier, "codeur")
    reviewer = provider_pour_role(dossier, "reviewer", tools=list(OUTILS_DE_RELECTURE))
    juge = provider_pour_role(dossier, "validateur", allow_tools=False)
    prompt = (dossier / "agents" / "prompts" / "codeur.md").read_text(encoding="utf-8")
    modele_rev = modele_du_role(dossier, "reviewer") or ""
    prompt_reviewer = (dossier / "agents" / "prompts" / "reviewer.md").read_text(encoding="utf-8")
    validateur = ValidatorService(
        juge, dossier / "agents" / "prompts", modele_du_role(dossier, "validateur")
    )

    async def coder(cwd: Path, ticket: str, retour: str) -> Appel:
        entree = ticket if not retour else f"{ticket}\n\n## Retour du tour précédent\n{retour}"
        debut = time.monotonic()
        try:
            r = await codeur.complete(system=prompt, user=entree, model=bras.modele,
                                      max_tokens=_MAX_TOKENS, cwd=cwd)
        except ProviderIndisponible as exc:
            raise IndisponibleErreur(str(exc)) from exc
        jetons = (r.input_tokens, r.output_tokens, r.cache_read_tokens)
        return Appel(float(r.cost_usd or 0.0), jetons, round((time.monotonic() - debut) * 1000))

    async def controler(cwd: Path, ticket: str, tests_verts: bool, echec: str) -> Controle:
        diff = diff_de_la_copie(cwd)
        verdict_tests = "verts" if tests_verts else "rouges"
        contexte = (f"{ticket}\n\n## Code produit par le codeur\n{diff}"
                    f"\n\n## Résultat des tests : {verdict_tests}\n{echec}")
        resultat = TestResult(passed=tests_verts, total=0, failed=0 if tests_verts else 1,
                              output_summary=echec, failure_details=echec)
        try:
            rev = await reviewer.complete(system=prompt_reviewer, user=contexte, model=modele_rev,
                                          max_tokens=_MAX_TOKENS, schema=REVIEWER_SCHEMA, cwd=cwd)
            ok_rev, raison = lire_verdict(rev.structured, settings.reviewer_confidence_threshold)
            val = await validateur.validate(
                criteria=_extract_criteria(ticket), code_produced=diff, test_result=resultat,
                project_root=cwd, ticket_type="feat",
            )
        except ProviderIndisponible as exc:
            raise IndisponibleErreur(str(exc)) from exc
        ok_val = val.verdict == "APPROVED"
        retour = "\n".join(x for x in (raison, "" if ok_val else val.feedback) if x)
        return Controle(ok_rev and ok_val, retour, float(rev.cost_usd or 0.0))

    env_uv = env_des_commandes(venv)

    async def env(cwd: Path) -> bool:
        return (await _lancer(COMMANDE_ENV, cwd / "backend", env_uv))[0]

    async def tester(cwd: Path) -> tuple[bool, str]:
        return await _lancer(COMMANDE_TESTS, cwd / "backend", env_uv)

    return Roles(env=env, coder=coder, tester=tester, controler=controler)


def roles_reels(dossier: Path, bras: Bras) -> Roles:
    """Roles built from the arm's temporary project folder (`manifeste_temporaire`).

    Raises `EnvironnementRefuse` before any paid call when `BANC_VENV` is unusable.
    """
    return _coeur(dossier, bras, environnement_partage())
