"""A timed-out test that imports a file of the diff is not outside the diff (ticket-1130)."""
from pathlib import Path

from tessera.services.verification.relance_instable import fichiers_a_relancer, touche_le_diff
from tessera.services.verification.suivi_des_imports import fichiers_importes


def _ecrire(racine: Path, chemin: str, texte: str) -> None:
    fichier = racine / chemin
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(texte, encoding="utf-8")


def _projet_ts(racine: Path) -> None:
    _ecrire(racine, "src/components/a.test.tsx", "import { A } from './a'\n")
    _ecrire(racine, "src/components/a.tsx", "import { b } from '../lib/b'\nexport const A = b\n")
    _ecrire(racine, "src/lib/b.ts", "export const b = 1\n")


def test_touche_le_diff_follows_typescript_imports(tmp_path: Path) -> None:
    _projet_ts(tmp_path)
    assert touche_le_diff("src/components/a.test.tsx", ["src/lib/b.ts"], tmp_path)


def test_touche_le_diff_ignores_a_file_the_test_does_not_reach(tmp_path: Path) -> None:
    _projet_ts(tmp_path)
    _ecrire(tmp_path, "src/lib/c.ts", "export const c = 2\n")
    assert not touche_le_diff("src/components/a.test.tsx", ["src/lib/c.ts"], tmp_path)


def test_touche_le_diff_follows_python_imports(tmp_path: Path) -> None:
    _ecrire(tmp_path, "tests/test_x.py", "from app.y import f\n\ndef test_f() -> None:\n    f()\n")
    _ecrire(tmp_path, "app/__init__.py", "")
    _ecrire(tmp_path, "app/y.py", "def f() -> None:\n    pass\n")
    assert touche_le_diff("tests/test_x.py", ["app/y.py"], tmp_path)
    assert not touche_le_diff("tests/test_x.py", ["app/z.py"], tmp_path)


def test_python_import_resolves_under_backend_src(tmp_path: Path) -> None:
    _ecrire(tmp_path, "backend/tests/test_x.py", "import pkg.mod\nfrom pkg import autre\n")
    _ecrire(tmp_path, "backend/src/pkg/__init__.py", "")
    _ecrire(tmp_path, "backend/src/pkg/mod.py", "")
    _ecrire(tmp_path, "backend/src/pkg/autre.py", "")
    assert fichiers_importes("tests/test_x.py", tmp_path) == {
        "backend/src/pkg/__init__.py", "backend/src/pkg/mod.py", "backend/src/pkg/autre.py",
    }


def test_import_chain_is_not_followed_beyond_the_third_level(tmp_path: Path) -> None:
    _ecrire(tmp_path, "src/t.test.ts", "import './n1'\n")
    _ecrire(tmp_path, "src/n1.ts", "export * from './n2'\n")
    _ecrire(tmp_path, "src/n2.ts", "export * from './dir'\n")
    _ecrire(tmp_path, "src/dir/index.ts", "export * from '../n4.js'\n")
    _ecrire(tmp_path, "src/n4.js", "export const z = 4\n")
    assert touche_le_diff("src/t.test.ts", ["src/dir/index.ts"], tmp_path)
    assert not touche_le_diff("src/t.test.ts", ["src/n4.js"], tmp_path)


def test_unresolved_or_outside_imports_give_nothing(tmp_path: Path) -> None:
    projet = tmp_path / "projet"
    _ecrire(projet, "src/t.test.ts", "import x from './absent'\nimport y from '../../dehors'\n")
    _ecrire(tmp_path, "dehors.ts", "")
    assert fichiers_importes("src/t.test.ts", projet) == set()
    assert fichiers_importes("src/inconnu.test.ts", projet) == set()


def test_diff_paths_from_the_repository_root_match_a_frontend_test(tmp_path: Path) -> None:
    _projet_ts(tmp_path / "frontend")
    assert touche_le_diff("src/components/a.test.tsx", ["frontend/src/lib/b.ts"], tmp_path)


def test_fichiers_a_relancer_keeps_a_timeout_whose_imports_changed(tmp_path: Path) -> None:
    _projet_ts(tmp_path)
    sortie = " FAIL  src/components/a.test.tsx > A > shows\nError: Test timed out in 5000ms.\n"
    assert fichiers_a_relancer(sortie, ["src/lib/b.ts"], [tmp_path]) == {}
    assert fichiers_a_relancer(sortie, ["src/lib/c.ts"], [tmp_path]) == {
        "vitest": ["src/components/a.test.tsx"],
    }
