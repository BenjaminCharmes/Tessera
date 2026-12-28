"""Tests for scripts/banc_controle.py (ticket-1140).

The judge is a fake: no model is called. git runs only on a temporary repository.
"""
from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path

import pytest

_RACINE = Path(__file__).resolve().parent.parent.parent
if str(_RACINE / "scripts") not in sys.path:
    sys.path.insert(0, str(_RACINE / "scripts"))

import banc_controle  # noqa: E402
from banc_controle import BancRefuse, Observation, rejouer  # noqa: E402
from banc_controle_corpus import Entree, FileARejouer, charger_corpus, somme_gel  # noqa: E402
from banc_controle_decision import Retrouve, lire_resultats  # noqa: E402


def _depot(tmp_path: Path) -> tuple[Path, str]:
    depot = tmp_path / "depot"
    depot.mkdir()
    def git(*a: str) -> str:
        return subprocess.run(["git", "-C", str(depot), *a], capture_output=True, text=True, check=True).stdout
    git("init", "-q")
    (depot / "page.txt").write_text("v1", encoding="utf-8")
    git("add", "page.txt")
    git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "init")
    return depot, git("rev-parse", "HEAD").strip()


def _corpus(tmp_path: Path, sha: str, statut: str = "gele") -> Path:
    entrees = [Entree(f"d{i}", "devinoo" if i < 4 else "kadoomi", sha, "defaut", "accueil", 390,
                      "ticket-1", "fix", "phrase") for i in range(9)]
    # Six files saines : un seul commit dans le dépôt de test, donc six projets distincts.
    entrees += [Entree(f"s{i}", f"sain{i}", sha, "sain", "accueil", 390, "ticket-2", "", "propre")
                for i in range(6)]
    chemin = tmp_path / "corpus.json"
    chemin.write_text(json.dumps({"statut": statut, "gel_sha256": somme_gel(entrees),
                                  "entrees": [asdict(e) for e in entrees]}), encoding="utf-8")
    return chemin


class _Juge:
    def __init__(self, cout: float = 2.0, echoue: bool = False) -> None:
        self.appels: list[tuple[str, str]] = []
        self.cout, self.echoue = cout, echoue

    async def __call__(self, file: FileARejouer, copie: Path, modele: str) -> Observation:
        assert (copie / "page.txt").read_text(encoding="utf-8") == "v1"
        assert not (copie / ".git").exists()
        self.appels.append((file.projet, modele))
        if self.echoue:
            raise RuntimeError("serveur muet")
        return Observation("BLOQUANT", tuple(Retrouve(i, True, "capture") for i in file.ids), self.cout)


def _lancer(tmp_path: Path, juge: _Juge, statut: str = "gele") -> list[object]:
    depot, sha = _depot(tmp_path)
    corpus = charger_corpus(_corpus(tmp_path, sha, statut))
    depots = {p: depot for p in ("devinoo", "kadoomi", *(f"sain{i}" for i in range(6)))}
    return list(asyncio.run(rejouer(corpus, "A", juge, depots=depots, sortie=tmp_path / "r.jsonl",
                                    racine=tmp_path / "copies")))


def test_replays_each_queue_once_with_the_arm_model_and_resumes(tmp_path: Path) -> None:
    juge = _Juge()
    assert len(_lancer(tmp_path, juge)) == 8
    assert {m for _, m in juge.appels} == {"claude-sonnet-5-5"}
    lignes = lire_resultats(tmp_path / "r.jsonl")
    assert all(r.gel_sha256 == lignes[0].gel_sha256 for r in lignes)
    corpus = charger_corpus(tmp_path / "corpus.json")
    depots = {r.projet: tmp_path / "depot" for r in lignes}
    again = asyncio.run(rejouer(corpus, "A", juge, depots=depots, sortie=tmp_path / "r.jsonl",
                                racine=tmp_path / "copies"))
    assert again == []


def test_refuses_a_corpus_not_yet_frozen(tmp_path: Path) -> None:
    with pytest.raises(BancRefuse, match="gelé"):
        _lancer(tmp_path, _Juge(), statut="a_relire")


def test_stops_before_a_queue_that_could_pass_the_cap(tmp_path: Path) -> None:
    with pytest.raises(BancRefuse, match="plafond"):
        _lancer(tmp_path, _Juge(cout=20.0))
    assert len(lire_resultats(tmp_path / "r.jsonl")) == 3  # 60 $ : 3 × 20 $, la 4e pourrait dépasser


def test_a_failing_judge_is_recorded_as_not_judged(tmp_path: Path) -> None:
    with pytest.raises(BancRefuse, match="plafond"):
        _lancer(tmp_path, _Juge(echoue=True))
    premiere = lire_resultats(tmp_path / "r.jsonl")[0]
    assert (premiere.etat, premiere.verdict, premiere.cout_usd) == ("echec", "NON_JUGE", 15.0)


def test_refuses_copies_under_the_worktrees_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("IDE_WORKTREES_DIR", str(tmp_path))
    with pytest.raises(BancRefuse, match="IDE_WORKTREES_DIR"):
        banc_controle.verifier_racine(tmp_path / "banc")


def test_cli_checks_the_real_corpus_and_concludes_without_results(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert banc_controle.main(["verifier"]) == 1  # statut a_relire, files saines à venir
    assert "a_relire" in capsys.readouterr().out
    assert banc_controle.main(["conclure", "--resultats", str(tmp_path / "vide.jsonl")]) == 0
    assert "Non concluant" in capsys.readouterr().out
