"""Gates of the after-queue check in `mode: bloque` — ticket-1139, ADR-101."""
import asyncio
import json
import subprocess
from pathlib import Path

import pytest

from tessera.services.verification.etat_controle import EtatControle, Levee, dernier_etat, ecrire_etat
from tessera.services.verification.porte_controle import Refus, porte_de_la_file, porte_de_la_release, seuls_du_rangement

SHA = "a" * 40
AUTRE = "b" * 40


def declarer(projet: Path, mode: str) -> Path:
    controle = {
        "mode": mode,
        "demarrage": {"commande": "npm run dev -- --port {port}", "delai_s": 90},
        "donnees": {"creation": "uv run python scripts/d.py {dossier_donnees}"},
    }
    projet.joinpath("agents.json").write_text(
        json.dumps({"pipeline": {"controle_apres_file": controle}}), encoding="utf-8",
    )
    return projet


def etat(projet: Path, verdict: str, sha: str = SHA, date: str = "2026-12-27T10:00:00", levee: Levee | None = None) -> EtatControle:
    e = EtatControle(
        id=f"file-1-{sha[:7]}", sha=sha, verdict=verdict, date=date,
        rapport=f"memory/controles/file-1-{sha[:7]}.md", levee=levee,
    )
    ecrire_etat(projet, e)
    return e


async def _jamais(_p: Path, _a: str, _b: str) -> bool:
    raise AssertionError("même SHA : aucun appel à git attendu")


def _release(projet: Path, sha: str = SHA, rangement: bool | None = None) -> Refus | None:
    async def fixe(_p: Path, _a: str, _b: str) -> bool:
        return bool(rangement)
    return asyncio.run(porte_de_la_release(projet, sha, _jamais if rangement is None else fixe))


@pytest.mark.parametrize(("verdict", "file_libre", "release_libre"), [
    ("OK", True, True),
    ("A_RELIRE", True, True),
    ("BLOQUANT", False, False),
    ("NON_JUGE", True, False),
])
def test_each_cell_of_the_table(tmp_path: Path, verdict: str, file_libre: bool, release_libre: bool) -> None:
    projet = declarer(tmp_path, "bloque")
    etat(projet, verdict)
    refus_file = porte_de_la_file(projet)
    refus_release = _release(projet)
    assert (refus_file is None) is file_libre
    assert (refus_release is None) is release_libre
    if refus_file is not None:
        assert verdict in refus_file.motif and refus_file.rapport == "memory/controles/file-1-aaaaaaa.md"


@pytest.mark.parametrize("verdict", ["BLOQUANT", "NON_JUGE"])
def test_observe_mode_stops_nothing(tmp_path: Path, verdict: str) -> None:
    projet = declarer(tmp_path, "observe")
    etat(projet, verdict)
    assert porte_de_la_file(projet) is None and _release(projet) is None


def test_without_declaration_nothing_stops(tmp_path: Path) -> None:
    etat(tmp_path, "BLOQUANT")
    assert porte_de_la_file(tmp_path) is None and _release(tmp_path) is None


def test_release_without_any_report_is_refused_but_the_queue_is_free(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    assert porte_de_la_file(projet) is None
    refus = _release(projet)
    assert refus is not None and "aucun contrôle" in refus.motif


def test_a_lift_for_the_checked_sha_opens_both_gates(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    etat(projet, "BLOQUANT", levee=Levee(sha=SHA, motif="m" * 20, date="2026-12-27T11:00:00"))
    assert porte_de_la_file(projet) is None and _release(projet) is None


def test_a_lift_for_another_sha_is_worth_nothing(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    etat(projet, "BLOQUANT", levee=Levee(sha=AUTRE, motif="m" * 20, date="2026-12-27T11:00:00"))
    assert porte_de_la_file(projet) is not None and _release(projet) is not None


def test_the_latest_check_wins_and_drops_an_earlier_lift(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    etat(projet, "BLOQUANT", levee=Levee(sha=SHA, motif="m" * 20, date="x"))
    etat(projet, "BLOQUANT", sha=AUTRE, date="2026-12-27T12:00:00")
    assert porte_de_la_file(projet) is not None


def test_stale_report_refuses_the_release(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    etat(projet, "OK")
    refus = _release(projet, sha=AUTRE, rangement=False)
    assert refus is not None and "périmé" in refus.motif


def test_report_followed_only_by_bookkeeping_still_counts(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    etat(projet, "OK")
    assert _release(projet, sha=AUTRE, rangement=True) is None


def test_an_unreadable_state_file_is_ignored(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    (projet / "memory" / "controles").mkdir(parents=True)
    (projet / "memory" / "controles" / "x.json").write_text("{pas du json", encoding="utf-8")
    assert dernier_etat(projet) is None


def _git(depot: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=depot, check=True, capture_output=True, text=True).stdout.strip()


def _commit(depot: Path, chemin: str) -> str:
    fichier = depot / chemin
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text(fichier.read_text(encoding="utf-8") + "x" if fichier.exists() else "x", encoding="utf-8")
    _git(depot, "add", chemin)
    _git(depot, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", chemin)
    return _git(depot, "rev-parse", "HEAD")


def test_bookkeeping_reads_the_real_history(tmp_path: Path) -> None:
    _git(tmp_path, "init", "-q")
    controle = _commit(tmp_path, "src/app.py")
    rangement = _commit(tmp_path, "tickets/done/t.md")
    code = _commit(tmp_path, "src/app.py")
    assert asyncio.run(seuls_du_rangement(tmp_path, controle, rangement)) is True
    assert asyncio.run(seuls_du_rangement(tmp_path, controle, code)) is False
    assert asyncio.run(seuls_du_rangement(tmp_path, code, controle)) is False  # pas un ancêtre
    assert asyncio.run(seuls_du_rangement(tmp_path, "f" * 40, code)) is False  # SHA inconnu
