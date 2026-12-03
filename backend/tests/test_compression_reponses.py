"""Gzip compression of HTTP responses — ticket-1082."""
import asyncio
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
from starlette.types import Message

from tessera.config import settings
from tessera.main import app
from tessera.services.noyau.database import init_db
from tessera.services.verification import captures
from tessera.utils.compression import ImageSafeGZipMiddleware, ImageSafeGZipResponder, ImageSafeIdentityResponder, is_excluded

_TICKET_MD = """---
id: {id}
title: "Ticket {id}"
type: feat
status: todo
priority: medium
agent: codeur
---

# {id}

{corps}
"""

_GROS = b"x" * 4096


@pytest.fixture(autouse=True)
def workspace(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    ws = tmp_path / "workspace"
    project = ws / "mon-projet"
    (project / "memory").mkdir(parents=True)
    (project / "CLAUDE.md").write_text("# mon-projet\n\nTest.\n", encoding="utf-8")
    for status in ("todo", "in-progress", "in-review", "done", "blocked", "archive"):
        (project / "tickets" / status).mkdir(parents=True)
    # Plusieurs tickets au corps long : la liste dépasse le seuil de 1 Ko.
    for n in range(1, 6):
        ticket_id = f"ticket-00{n}"
        (project / "tickets" / "todo" / f"{ticket_id}.md").write_text(
            _TICKET_MD.format(id=ticket_id, corps="Une phrase de contexte. " * 40),
            encoding="utf-8",
        )
    db_path = tmp_path / "tessera.db"
    asyncio.run(init_db(db_path))
    monkeypatch.setattr(settings, "ide_workspace_dir", ws)
    monkeypatch.setattr(settings, "ide_db_path", db_path)
    monkeypatch.setattr(settings, "ide_state_dir", tmp_path / "etat")
    monkeypatch.setattr(settings, "github_token", "")
    return ws


def test_ticket_list_is_gzipped_when_asked() -> None:
    reponse = TestClient(app).get(
        "/api/v1/projects/mon-projet/tickets", headers={"Accept-Encoding": "gzip"}
    )
    assert reponse.status_code == 200
    assert reponse.headers["content-encoding"] == "gzip"
    assert reponse.headers["content-type"] == "application/json"


def test_ticket_list_keeps_its_json_shape() -> None:
    reponse = TestClient(app).get(
        "/api/v1/projects/mon-projet/tickets", headers={"Accept-Encoding": "gzip"}
    )
    donnees = reponse.json()
    assert set(donnees) == {"tickets", "unreadable"}
    assert len(donnees["tickets"]) == 5
    assert all("body" in ticket and ticket["body"] for ticket in donnees["tickets"])
    assert donnees["unreadable"] == []


def test_ticket_list_status_filter_still_refuses_unknown_values() -> None:
    reponse = TestClient(app).get("/api/v1/projects/mon-projet/tickets", params={"status": "nope"})
    assert reponse.status_code == 422


def test_small_response_is_not_compressed() -> None:
    reponse = TestClient(app).get("/health", headers={"Accept-Encoding": "gzip"})
    assert reponse.status_code == 200
    assert "content-encoding" not in reponse.headers


def test_capture_image_is_not_compressed() -> None:
    dossier = captures.dossier_des_captures("mon-projet", "ticket-618")
    dossier.mkdir(parents=True)
    (dossier / "accueil-390-clair.png").write_bytes(_GROS)

    reponse = TestClient(app).get(
        "/api/v1/projects/mon-projet/captures/accueil-390-clair.png",
        params={"ticket": "ticket-618"},
        headers={"Accept-Encoding": "gzip"},
    )
    assert reponse.status_code == 200
    assert reponse.headers["content-type"] == "image/png"
    assert "content-encoding" not in reponse.headers
    assert reponse.content == _GROS


def _mini_app() -> Starlette:
    async def image(_: Request) -> Response:
        return Response(_GROS, media_type="image/png")

    async def donnees(_: Request) -> Response:
        return JSONResponse({"valeur": "x" * 4096})

    mini = Starlette(routes=[Route("/image", image), Route("/json", donnees)])
    mini.add_middleware(ImageSafeGZipMiddleware, minimum_size=1024)
    return mini


def test_middleware_leaves_images_raw_and_compresses_json() -> None:
    client = TestClient(_mini_app())
    image = client.get("/image", headers={"Accept-Encoding": "gzip"})
    assert "content-encoding" not in image.headers and image.content == _GROS
    donnees = client.get("/json", headers={"Accept-Encoding": "gzip"})
    assert donnees.headers["content-encoding"] == "gzip"
    assert donnees.json() == {"valeur": "x" * 4096}


def test_middleware_without_gzip_sends_identity() -> None:
    client = TestClient(_mini_app())
    for chemin in ("/image", "/json"):
        reponse = client.get(chemin, headers={"Accept-Encoding": "identity"})
        assert reponse.status_code == 200
        assert "content-encoding" not in reponse.headers


def _start(content_type: str) -> Message:
    return {
        "type": "http.response.start",
        "status": 200,
        "headers": [(b"content-type", content_type.encode())],
    }


def test_is_excluded_matches_images_only() -> None:
    assert is_excluded(_start("image/png"))
    assert is_excluded(_start("image/svg+xml"))
    assert not is_excluded(_start("application/json"))
    assert not is_excluded({"type": "http.response.body", "body": b""})


@pytest.mark.parametrize("responder_class", [ImageSafeGZipResponder, ImageSafeIdentityResponder])
def test_responders_flag_an_image_start_as_excluded(
    responder_class: type[ImageSafeIdentityResponder],
) -> None:
    envoyes: list[Message] = []

    async def send(message: Message) -> None:
        envoyes.append(message)

    async def scenario() -> bool:
        responder = responder_class(_mini_app(), 1024)
        responder.send = send
        await responder.send_with_compression(_start("image/png"))
        await responder.send_with_compression({"type": "http.response.body", "body": _GROS})
        return responder.content_type_is_excluded

    assert asyncio.run(scenario())
    assert envoyes[-1]["body"] == _GROS
