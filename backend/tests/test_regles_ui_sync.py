"""`scripts/regles_ui_sync.py` copies the common UI rules into each project — ticket-1065.

Couverture :
- first pass writes the copy (header + source) and the block after the first title;
- the rest of design.md is unchanged byte for byte;
- second pass changes nothing; a new source updates both without duplicating the block;
- a project without design.md is ignored; --projet limits the pass;
- --check writes nothing and exits 1 naming the project, 0 when up to date.
"""
import ast
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).resolve().parent.parent.parent / "scripts"
sys.path.insert(0, str(_SCRIPTS))

from regles_ui_sync import DEBUT, FIN, empreinte, main  # noqa: E402

DESIGN = "# Charte alpha\n\nTexte de la charte.\n\n## Couleurs\n\nbleu\n"


def _racine(tmp_path: Path, source: str = "# Règles\n\nrègle un\n") -> Path:
    (tmp_path / "design" / "regles").mkdir(parents=True)
    (tmp_path / "design" / "regles" / "regles-ui.md").write_bytes(source.encode())
    for nom in ("alpha", "beta"):
        memoire = tmp_path / "projects" / nom / "memory"
        memoire.mkdir(parents=True)
        (memoire / "design.md").write_bytes(DESIGN.encode())
    (tmp_path / "projects" / "gamma" / "memory").mkdir(parents=True)
    return tmp_path


def _design(racine: Path, nom: str) -> str:
    return (racine / "projects" / nom / "memory" / "design.md").read_bytes().decode()


def _instantane(racine: Path) -> dict[str, bytes]:
    return {str(p): p.read_bytes() for p in sorted(racine.rglob("*")) if p.is_file()}


def test_first_pass_writes_copy_and_block(tmp_path: Path) -> None:
    source = "# Règles\n\nrègle un\n"
    racine = _racine(tmp_path, source)
    assert main(["--racine", str(racine)]) == 0
    copie = (racine / "projects" / "alpha" / "memory" / "regles-ui.md").read_bytes().decode()
    entete, _, reste = copie.partition("\n\n")
    assert empreinte(source) in entete
    assert reste == source
    design = _design(racine, "alpha")
    assert design.startswith(f"# Charte alpha\n\n{DEBUT}\n")
    assert empreinte(source) in design
    sans_bloc = design.replace(design[design.index(DEBUT) - 1:design.index(FIN) + len(FIN) + 1], "")
    assert sans_bloc == DESIGN


def test_second_pass_changes_nothing(tmp_path: Path) -> None:
    racine = _racine(tmp_path)
    main(["--racine", str(racine)])
    avant = _instantane(racine)
    assert main(["--racine", str(racine)]) == 0
    assert _instantane(racine) == avant


def test_new_source_updates_without_duplicating_block(tmp_path: Path) -> None:
    racine = _racine(tmp_path)
    main(["--racine", str(racine)])
    nouvelle = "# Règles\n\nrègle deux\n"
    (racine / "design" / "regles" / "regles-ui.md").write_bytes(nouvelle.encode())
    main(["--racine", str(racine)])
    design = _design(racine, "beta")
    assert design.count(DEBUT) == 1
    assert empreinte(nouvelle) in design
    copie = (racine / "projects" / "beta" / "memory" / "regles-ui.md").read_text(encoding="utf-8")
    assert empreinte(nouvelle) in copie.splitlines()[0]


def test_project_without_design_is_ignored_and_projet_limits(tmp_path: Path) -> None:
    racine = _racine(tmp_path)
    main(["--racine", str(racine), "--projet", "alpha"])
    assert not (racine / "projects" / "gamma" / "memory" / "regles-ui.md").exists()
    assert (racine / "projects" / "alpha" / "memory" / "regles-ui.md").exists()
    assert not (racine / "projects" / "beta" / "memory" / "regles-ui.md").exists()
    assert _design(racine, "beta") == DESIGN


def test_check_reports_without_writing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    racine = _racine(tmp_path)
    avant = _instantane(racine)
    assert main(["--check", "--racine", str(racine)]) == 1
    sortie = capsys.readouterr().out
    assert "alpha" in sortie and "beta" in sortie and "gamma" not in sortie
    assert _instantane(racine) == avant


def test_check_passes_when_up_to_date(tmp_path: Path) -> None:
    racine = _racine(tmp_path)
    main(["--racine", str(racine)])
    assert main(["--check", "--racine", str(racine)]) == 0


def test_script_uses_only_stdlib_and_no_git() -> None:
    texte = (_SCRIPTS / "regles_ui_sync.py").read_text(encoding="utf-8")
    racines = {
        n.names[0].name.split(".")[0] if isinstance(n, ast.Import) else (n.module or "").split(".")[0]
        for n in ast.walk(ast.parse(texte)) if isinstance(n, ast.Import | ast.ImportFrom)
    }
    assert racines <= set(sys.stdlib_module_names)
    assert "subprocess" not in racines
