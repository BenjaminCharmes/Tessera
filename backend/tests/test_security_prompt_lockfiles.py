"""The security prompt does not call a lockfile package new without an added line."""

from pathlib import Path

_PROMPTS = Path(__file__).resolve().parents[2] / "agents" / "prompts"


def _securite() -> str:
    # Les phrases du prompt sont coupées en lignes : on compare à blancs normalisés.
    return " ".join((_PROMPTS / "securite.md").read_text(encoding="utf-8").split())


def test_a_lockfile_package_is_new_only_when_its_name_and_version_are_added() -> None:
    securite = _securite()

    assert "uv.lock" in securite and "package-lock.json" in securite
    assert (
        "n'est nouveau que si ses lignes `name` et `version` sont des lignes ajoutées (`+`)"
        in securite
    )


def test_an_unknown_package_without_added_line_is_not_introduced() -> None:
    securite = _securite()

    assert 'un nom de paquet inconnu, sans ligne ajoutée, vaut `"introduced": false`' in securite
    assert "ne s'applique pas à ce cas" in securite
