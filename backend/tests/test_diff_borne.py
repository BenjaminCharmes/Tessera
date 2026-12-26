"""Tests for borner_le_diff (ticket-1115)."""

from tessera.services.verdicts.diff_borne import borner_le_diff, fichiers_non_montres


def _section(chemin: str, lignes: int) -> str:
    return (
        f"diff --git a/{chemin} b/{chemin}\n--- a/{chemin}\n+++ b/{chemin}\n"
        f"@@ -0,0 +1,{lignes} @@\n" + "+x = 1\n" * lignes
    )


def test_diff_within_budget_is_returned_unchanged() -> None:
    diff = _section("a.py", 3) + _section("b.py", 3)
    assert borner_le_diff(diff, len(diff)) == diff


def test_diff_beyond_budget_keeps_whole_sections_and_names_the_rest() -> None:
    premiere, seconde, troisieme = _section("a.py", 5), _section("b.py", 50), _section("c.py", 5)
    diff = premiere + seconde + troisieme

    borne = borner_le_diff(diff, len(premiere) + len(troisieme))

    assert borne == premiere + troisieme + "[diff tronqué : 1 fichiers non montrés : b.py]\n"


def test_every_file_left_out_is_named() -> None:
    diff = _section("a.py", 50) + _section("b.py", 50)

    borne = borner_le_diff(diff, 10)

    assert borne == "[diff tronqué : 2 fichiers non montrés : a.py, b.py]\n"


def test_text_before_the_first_section_is_kept() -> None:
    preambule = "Résumé du codeur\n"
    premiere, seconde = _section("a.py", 5), _section("b.py", 50)

    borne = borner_le_diff(preambule + premiere + seconde, len(preambule) + len(premiere))

    assert borne.startswith(preambule + premiere)
    assert borne.endswith("[diff tronqué : 1 fichiers non montrés : b.py]\n")


def test_prose_without_header_is_cut_and_says_so() -> None:
    prose = "Aucun diff, voici ce que j'ai fait.\n" * 100

    borne = borner_le_diff(prose, 50)

    assert borne.startswith(prose[:50])
    derniere = borne.splitlines()[-1]
    assert "tronqué" in derniere
    assert prose[:51] not in borne


def test_prose_within_budget_is_unchanged() -> None:
    assert borner_le_diff("court", 120_000) == "court"


def test_files_left_out_is_empty_when_the_diff_fits() -> None:
    diff = _section("a.py", 3) + _section("b.py", 3)

    assert fichiers_non_montres(diff, len(diff)) == []


def test_files_left_out_names_the_cut_files() -> None:
    premiere, seconde, troisieme = _section("a.py", 5), _section("b.py", 50), _section("c.py", 60)
    diff = premiere + seconde + troisieme

    assert fichiers_non_montres(diff, len(premiere) + 10) == ["b.py", "c.py"]


def test_files_left_out_is_empty_for_prose_without_sections() -> None:
    assert fichiers_non_montres("texte libre\n" * 100, 10) == []
