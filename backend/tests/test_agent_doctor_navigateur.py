"""ticket-1136: the browser check of `agent doctor`, without launching a browser."""
import asyncio
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import pytest
from pydantic import SecretStr

from tessera.agent_doctor_navigateur import page_locale, verifier_navigateur
from tessera.config import settings
from tessera.services.verification import navigateur_compte as nav
from tests.chaine_factice import chaine_factice  # noqa: F401
from tests.doubles_compte import LanceurDouble, ProcessDouble

OK = b'{"octets": 2048}\n'
URL = "http://127.0.0.1:5123/"


class LanceurScripte(LanceurDouble):
    """Gives, call after call, a process with the scripted exit code and output."""

    def __init__(self, resultats: Sequence[tuple[int, bytes]]) -> None:
        super().__init__()
        self._resultats = list(resultats)

    async def lancer(self, commande: Sequence[str], **kwargs: Any) -> Any:
        code, sortie = self._resultats.pop(0)
        self.processus = ProcessDouble(sortie=sortie, code=code)
        return await super().lancer(commande, **kwargs)


@pytest.fixture
def compte(monkeypatch: pytest.MonkeyPatch, chaine: Path) -> Path:
    paquet = chaine / "playwright" / "node_modules" / "playwright"
    paquet.mkdir(parents=True)
    (paquet / "package.json").write_text("{}")
    monkeypatch.setattr(settings, "agent_user", "tessera-agent")
    monkeypatch.setattr(settings, "agent_logon_password", SecretStr("pw-secret"))
    return chaine


def test_command_is_node_with_the_script_file_and_its_arguments(chaine: Path) -> None:
    script = nav.poser_script()
    commande = nav.commande_navigateur("msedge", URL, r"C:\x\capture.png", script)
    assert commande == ["node", str(script), "msedge", URL, r"C:\x\capture.png"]
    assert script.parent == chaine / "playwright"
    assert script.read_text(encoding="utf-8") == nav.SCRIPT
    assert "headless: true" in nav.SCRIPT
    assert "process.argv.slice(2)" in nav.SCRIPT


def test_command_line_stays_under_the_logon_limit(chaine: Path) -> None:
    # Lancer sous le compte refuse une ligne de commande de plus de 1024 caractères.
    capture = nav.chemin_capture("tessera-agent", "chromium")
    commande = nav.commande_navigateur("chromium", URL, capture, nav.poser_script())
    assert len(subprocess.list2cmdline(commande)) < 1024


@pytest.mark.parametrize(("canal", "url"), [("firefox", URL), ("msedge", "http://example.com/"), ("msedge", "http://0.0.0.0:1/")])
def test_command_refuses_unknown_channel_or_non_loopback_page(canal: str, url: str) -> None:
    with pytest.raises(ValueError):
        nav.commande_navigateur(canal, url, "c.png", Path("s.js"))


def test_capture_goes_to_the_agent_temporary_folder() -> None:
    capture = nav.chemin_capture("tessera-agent", "chromium")
    assert capture.lower().startswith(r"c:\programdata\tessera\profil-agent\appdata\local\temp")
    assert capture.endswith("capture-chromium.png")


def test_environment_points_at_the_toolchain(chaine: Path) -> None:
    env = nav.env_navigateur()
    assert env["NODE_PATH"] == str(chaine / "playwright" / "node_modules")
    assert env["PLAYWRIGHT_BROWSERS_PATH"] == str(chaine / "ms-playwright")
    assert "PROGRAMFILES(X86)" in env


@pytest.mark.parametrize(
    ("code", "sortie", "attendu"),
    [
        (0, OK, None),
        (0, b'{"octets": 0}\n', nav.CAPTURE_VIDE),
        (0, b"", nav.CAPTURE_VIDE),
        (0, b"pas du json", nav.CAPTURE_VIDE),
        (3, b"", "NAVIGATEUR_LANCEMENT_REFUSE"),
        (4, b"", "NAVIGATEUR_PAGE_INJOIGNABLE"),
        (9, b"", "NAVIGATEUR_SORTIE_9"),
    ],
)
def test_result_reading(code: int, sortie: bytes, attendu: str | None) -> None:
    assert nav.lire_resultat(code, sortie) == attendu


async def test_edge_holds(compte: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lanceur = LanceurScripte([(0, OK)])
    assert await verifier_navigateur(tmp_path, lanceur) == 0
    (appel,) = lanceur.appels
    assert appel["compte"] == "tessera-agent"
    assert appel["commande"][0].endswith("node.exe")
    assert appel["commande"][2] == "msedge"
    assert appel["commande"][1].endswith("tessera-capture.js")
    assert appel["commande"][3].startswith("http://127.0.0.1:")
    assert appel["env"]["NODE_PATH"] == str(compte / "playwright" / "node_modules")
    assert "navigateur : ok (msedge)" in capsys.readouterr().out


async def test_edge_refused_and_no_chromium_fails_closed(compte: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    lanceur = LanceurScripte([(3, b"")])
    assert await verifier_navigateur(tmp_path, lanceur) == 1
    assert len(lanceur.appels) == 1
    sortie = capsys.readouterr().out
    assert "NAVIGATEUR_LANCEMENT_REFUSE" in sortie and "NAVIGATEUR_CHROMIUM_ABSENT" in sortie


async def test_edge_refused_then_chromium_holds(compte: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (compte / "ms-playwright").mkdir()
    lanceur = LanceurScripte([(3, b""), (0, OK)])
    assert await verifier_navigateur(tmp_path, lanceur) == 0
    assert [a["commande"][2] for a in lanceur.appels] == ["msedge", "chromium"]
    assert "ok (chromium de Playwright ; msedge NAVIGATEUR_LANCEMENT_REFUSE)" in capsys.readouterr().out


async def test_both_refused_fails(compte: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (compte / "ms-playwright").mkdir()
    assert await verifier_navigateur(tmp_path, LanceurScripte([(3, b""), (4, b"")])) == 1
    assert "chromium NAVIGATEUR_PAGE_INJOIGNABLE" in capsys.readouterr().out


async def test_account_refusal_never_falls_back(compte: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (compte / "ms-playwright").mkdir()
    lanceur = LanceurDouble(refus="logon refusé")
    assert await verifier_navigateur(tmp_path, lanceur) == 1
    assert len(lanceur.appels) == 2
    assert all(a["compte"] == "tessera-agent" for a in lanceur.appels)
    assert capsys.readouterr().out.count("NAVIGATEUR_COMPTE_REFUSE") == 2


async def test_no_agent_user_launches_nothing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    monkeypatch.setattr(settings, "agent_user", None)
    lanceur = LanceurDouble()
    assert await verifier_navigateur(tmp_path, lanceur) == 1
    assert lanceur.appels == []
    assert "NAVIGATEUR_COMPTE_ABSENT" in capsys.readouterr().out


async def test_missing_playwright_launches_nothing(compte: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (compte / "playwright" / "node_modules" / "playwright" / "package.json").unlink()
    lanceur = LanceurDouble()
    assert await verifier_navigateur(tmp_path, lanceur) == 1
    assert lanceur.appels == []
    assert "NAVIGATEUR_PLAYWRIGHT_ABSENT" in capsys.readouterr().out


async def test_test_page_is_served_on_loopback() -> None:
    async with page_locale() as url:
        assert url.startswith("http://127.0.0.1:")
        port = int(url.rsplit(":", 1)[1].rstrip("/"))
        lecteur, ecrivain = await asyncio.open_connection("127.0.0.1", port)
        ecrivain.write(b"GET / HTTP/1.1\r\nHost: x\r\n\r\n")
        await ecrivain.drain()
        reponse = await asyncio.wait_for(lecteur.read(), timeout=5)
        ecrivain.close()
    assert reponse.startswith(b"HTTP/1.1 200 OK") and b"Tessera" in reponse
