"""Reads the release gate of the after-queue check — ticket-1139, ADR-101.

    python scripts/porte_release.py [--projet id|chemin] [--sha origin/develop]

Rend 0 quand le SHA peut aller de `develop` à `main`, 1 quand la porte est
fermée (motif et rapport sur la sortie d'erreur), 2 quand le projet ou le SHA
sont introuvables : une porte qui ne peut juger refuse (ADR-037). Le skill
`ship` et la CI de la PR `develop` → `main` le lancent. Il ne lit que l'état
structuré `memory/controles/*.json` et git ; il n'écrit rien.
"""
import argparse
import asyncio
import sys
from pathlib import Path

_BACKEND_SRC = Path(__file__).resolve().parent.parent / "backend" / "src"
if str(_BACKEND_SRC) not in sys.path:
    sys.path.insert(0, str(_BACKEND_SRC))

from prochain_numero import resoudre_projet  # noqa: E402

from tessera.services.git_workspace import GitCommandError  # noqa: E402
from tessera.services.verification.porte_controle import porte_de_la_release  # noqa: E402
from tessera.services.worktrees.temporary_worktree import run_git  # noqa: E402


async def _juger(projet: Path, ref: str) -> int:
    try:
        sha = (await run_git(projet, "rev-parse", "--verify", f"{ref}^{{commit}}")).strip()
    except GitCommandError:
        sys.stderr.write(f"SHA introuvable : {ref}\n")
        return 2
    refus = await porte_de_la_release(projet, sha)
    if refus is None:
        sys.stdout.write(f"release libre pour {sha[:7]}\n")
        return 0
    sys.stderr.write(f"{refus.motif}\n")
    if refus.rapport:
        sys.stderr.write(f"rapport : {refus.rapport}\n")
    return 1


def main(argv: list[str] | None = None) -> int:
    parseur = argparse.ArgumentParser(description=(__doc__ or "").splitlines()[0])
    parseur.add_argument("--projet", type=Path, default=Path.cwd())
    parseur.add_argument("--sha", default="origin/develop")
    args = parseur.parse_args(argv)
    projet = resoudre_projet(args.projet)
    if projet is None:
        sys.stderr.write(f"projet introuvable : {args.projet}\n")
        return 2
    return asyncio.run(_juger(projet, args.sha))


if __name__ == "__main__":
    sys.exit(main())
