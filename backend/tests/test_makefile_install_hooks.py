"""`make install-hooks` asks git where hooks live — ticket-1122.

Dans un worktree, `.git` est un fichier : la copie vers `.git/hooks/pre-push`
échouait. La cible passe par `git rev-parse --git-path hooks`.
"""
import re
from pathlib import Path

_RACINE = Path(__file__).resolve().parents[2]


def _recette_install_hooks() -> str:
    """Return the recipe lines of the `install-hooks` target, joined."""
    makefile = (_RACINE / "Makefile").read_text(encoding="utf-8")
    trouve = re.search(r"^install-hooks:\n((?:\t.*\n?)+)", makefile, re.MULTILINE)
    assert trouve is not None, "install-hooks target not found"
    return trouve.group(1)


def test_install_hooks_asks_git_for_the_hooks_directory() -> None:
    recette = _recette_install_hooks()
    assert "git rev-parse --git-path hooks" in recette
    assert ".git/hooks" not in recette


def test_install_hooks_copies_and_chmods_the_same_file() -> None:
    recette = _recette_install_hooks()
    copie = re.search(r"cp scripts/hooks/pre-push (\S+)", recette)
    droits = re.search(r"chmod \+x (\S+)", recette)
    assert copie is not None and droits is not None
    assert copie.group(1) == droits.group(1)
