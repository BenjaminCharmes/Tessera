"""Human lift of a closed check gate, and its route — ticket-1139, ADR-101."""
import asyncio
import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tessera.config import settings
from tessera.main import app
from tessera.services.noyau.database import init_db
from tessera.services.verification.etat_controle import DefautEtat, EtatControle, dernier_etat, ecrire_etat
from tessera.services.verification.levee_controle import FAUX_POSITIFS, ControleInconnu, LeveeRefusee, lever
from tessera.services.verification.porte_controle import porte_de_la_file
from tests.test_porte_controle import SHA, declarer

MOTIF = "faux positif : le contour est visible au clavier"
_VITE = {"Origin": "http://localhost:5173"}


def _bloquant(projet: Path, sha: str = SHA, date: str = "2026-12-27T10:00:00") -> EtatControle:
    e = EtatControle(
        id=f"file-1-{sha[:7]}", sha=sha, verdict="BLOQUANT", date=date,
        rapport=f"memory/controles/file-1-{sha[:7]}.md",
        defauts=(DefautEtat(id="d1", gravite="bloquant"), DefautEtat(id="d2", gravite="majeur")),
    )
    ecrire_etat(projet, e)
    (projet / e.rapport).write_text("# Contrôle\n", encoding="utf-8")
    return e


def test_lift_writes_state_report_and_log(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    e = _bloquant(projet)
    assert porte_de_la_file(projet) is not None
    leve = lever(projet, e.id, MOTIF)
    assert leve.levee is not None and leve.levee.sha == SHA
    assert porte_de_la_file(projet) is None
    assert MOTIF in (projet / e.rapport).read_text(encoding="utf-8")
    journal = (projet / "memory" / "pipeline-log.md").read_text(encoding="utf-8")
    assert e.id in journal and MOTIF in journal
    assert not (projet / FAUX_POSITIFS).exists()


def test_false_positives_are_logged_for_the_measure(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    e = _bloquant(projet)
    lever(projet, e.id, MOTIF, ("d1",))
    lignes = (projet / FAUX_POSITIFS).read_text(encoding="utf-8").splitlines()
    entree = json.loads(lignes[0])
    assert len(lignes) == 1
    assert (entree["defaut"], entree["gravite"], entree["faux_positif"], entree["sha"]) == ("d1", "bloquant", True, SHA)
    etat = dernier_etat(projet)
    assert etat is not None and etat.levee is not None and etat.levee.faux_positifs == ("d1",)


@pytest.mark.parametrize("motif", ["", "trop court", " " * 30 + "court"])
def test_lift_without_a_twenty_character_reason_is_refused(tmp_path: Path, motif: str) -> None:
    projet = declarer(tmp_path, "bloque")
    e = _bloquant(projet)
    with pytest.raises(LeveeRefusee):
        lever(projet, e.id, motif)
    assert porte_de_la_file(projet) is not None


def test_lift_of_an_unknown_check_or_defect_is_refused(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    e = _bloquant(projet)
    with pytest.raises(ControleInconnu):
        lever(projet, "file-9-0000000", MOTIF)
    with pytest.raises(LeveeRefusee):
        lever(projet, e.id, MOTIF, ("d9",))


def test_only_the_latest_check_can_be_lifted(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    ancien = _bloquant(projet)
    _bloquant(projet, sha="c" * 40, date="2026-12-27T12:00:00")
    with pytest.raises(LeveeRefusee):
        lever(projet, ancien.id, MOTIF)


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    db_path = tmp_path / "tessera.db"
    asyncio.run(init_db(db_path))
    monkeypatch.setattr(settings, "ide_db_path", db_path)
    monkeypatch.setattr(settings, "ide_workspace_dir", tmp_path)
    monkeypatch.setattr(settings, "static_token", "")
    monkeypatch.setattr(settings, "allowed_hosts", "")
    monkeypatch.setattr(settings, "allowed_origins", "")
    yield TestClient(app, base_url="http://localhost")


def _projet_du_client(tmp_path: Path) -> EtatControle:
    projet = tmp_path / "demo"
    projet.mkdir()
    declarer(projet, "bloque")
    return _bloquant(projet)


def test_route_refuses_a_lift_without_origin(client: TestClient, tmp_path: Path) -> None:
    e = _projet_du_client(tmp_path)
    rep = client.post(f"/api/v1/controles/{e.id}/lever", json={"project_id": "demo", "motif": MOTIF})
    assert rep.status_code == 403
    assert porte_de_la_file(tmp_path / "demo") is not None


def test_route_refuses_a_lift_without_reason(client: TestClient, tmp_path: Path) -> None:
    e = _projet_du_client(tmp_path)
    rep = client.post(f"/api/v1/controles/{e.id}/lever", json={"project_id": "demo", "motif": "court"}, headers=_VITE)
    assert rep.status_code == 422
    rep = client.post(f"/api/v1/controles/{e.id}/lever", json={"project_id": "demo"}, headers=_VITE)
    assert rep.status_code == 422


def test_route_lifts_with_a_declared_origin(client: TestClient, tmp_path: Path) -> None:
    e = _projet_du_client(tmp_path)
    corps = {"project_id": "demo", "motif": MOTIF, "faux_positifs": ["d1"]}
    rep = client.post(f"/api/v1/controles/{e.id}/lever", json=corps, headers=_VITE)
    assert rep.status_code == 200
    assert rep.json() == {
        "controle_id": e.id, "sha": SHA, "verdict": "BLOQUANT", "rapport": e.rapport, "faux_positifs": ["d1"],
    }
    assert porte_de_la_file(tmp_path / "demo") is None


def test_route_answers_404_for_an_unknown_check(client: TestClient, tmp_path: Path) -> None:
    _projet_du_client(tmp_path)
    rep = client.post("/api/v1/controles/file-9-0000000/lever", json={"project_id": "demo", "motif": MOTIF}, headers=_VITE)
    assert rep.status_code == 404
