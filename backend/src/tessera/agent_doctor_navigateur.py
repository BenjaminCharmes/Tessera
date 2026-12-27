"""The « navigateur » line of `agent doctor` — ticket-1136, ADR-089, ADR-101.

``python -m tessera.agent_doctor_navigateur``, lancé par ``scripts/tessera.ps1
agent doctor``. Sert une page sur 127.0.0.1 (port choisi par le système, donc
libre ; aucun processus tué), puis lance Playwright depuis la chaîne d'outils,
sous le compte agent : Edge, puis le Chromium posé par `agent setup`. La
capture va dans le dossier temporaire du compte, hors de tout dépôt. Un échec
est une ligne avec un code lisible et un code de sortie 1 ; jamais un repli
sur la session de l'utilisateur.
"""
import asyncio
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from tessera.agent_doctor_cli import DOSSIER_OUTILS
from tessera.config import settings
from tessera.services.providers.lanceur_agent import LanceurAgent
from tessera.services.verification import navigateur_compte as nav
from tessera.services.verification.lancement_compte import EchecLancementCompte, compte_declare, lancer_sous_compte

DELAI_S = 90.0
_CONSEIL = "lancer `agent setup`"
_PAGE = b"<!doctype html><html><head><title>tessera</title></head><body><h1>Tessera</h1></body></html>"
_REPONSE = (
    b"HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\n"
    + f"Content-Length: {len(_PAGE)}\r\nConnection: close\r\n\r\n".encode()
    + _PAGE
)


async def _servir(lecteur: asyncio.StreamReader, ecrivain: asyncio.StreamWriter) -> None:
    """Answer any request with the test page, then close the connection."""
    try:
        await asyncio.wait_for(lecteur.readuntil(b"\r\n\r\n"), timeout=5)
        ecrivain.write(_REPONSE)
        await ecrivain.drain()
    except (TimeoutError, asyncio.IncompleteReadError, asyncio.LimitOverrunError, OSError):
        pass
    finally:
        ecrivain.close()


@asynccontextmanager
async def page_locale() -> AsyncIterator[str]:
    """Serve the test page on 127.0.0.1, on a port the system picks free."""
    serveur = await asyncio.start_server(_servir, host="127.0.0.1", port=0)
    port = serveur.sockets[0].getsockname()[1]
    try:
        yield f"http://127.0.0.1:{port}/"
    finally:
        serveur.close()
        await serveur.wait_closed()


async def essayer(
    canal: str, url: str, dossier: Path, lanceur: LanceurAgent | None, delai_s: float, script: Path
) -> str | None:
    """Run the browser `canal` under the account; None on success, else a failure code."""
    capture = nav.chemin_capture(settings.agent_user or "", canal)
    processus = None
    try:
        commande = nav.commande_navigateur(canal, url, capture, script)
        processus = await lancer_sous_compte(commande, dossier, nav.env_navigateur(), lanceur, sans_droits=True)
        sortie, _ = await asyncio.wait_for(processus.communicate(), timeout=delai_s)
        return nav.lire_resultat(processus.returncode, sortie)
    except TimeoutError:
        return "NAVIGATEUR_DELAI"
    except EchecLancementCompte:
        return "NAVIGATEUR_COMPTE_REFUSE"
    except Exception as exc:  # noqa: BLE001 — tout échec devient un code, jamais une trace
        return f"NAVIGATEUR_ERREUR ({type(exc).__name__})"
    finally:
        if processus is not None:
            await processus.clore()


def _ecrire(ligne: str) -> None:
    sys.stdout.write(ligne + chr(10))


async def _essayer_les_deux(url: str, dossier: Path, lanceur: LanceurAgent | None, delai_s: float) -> int:
    """Edge first, then Playwright's Chromium; name the one that held."""
    script = nav.poser_script()
    echec_edge = await essayer("msedge", url, dossier, lanceur, delai_s, script)
    if echec_edge is None:
        _ecrire(f"navigateur : ok (msedge), capture {nav.chemin_capture(settings.agent_user or '', 'msedge')}")
        return 0
    if not nav.chromium_installe():
        _ecrire(f"navigateur : ÉCHEC, msedge {echec_edge}, chromium NAVIGATEUR_CHROMIUM_ABSENT ; {_CONSEIL}")
        return 1
    echec_chromium = await essayer("chromium", url, dossier, lanceur, delai_s, script)
    if echec_chromium is None:
        capture = nav.chemin_capture(settings.agent_user or "", "chromium")
        _ecrire(f"navigateur : ok (chromium de Playwright ; msedge {echec_edge}), capture {capture}")
        return 0
    _ecrire(f"navigateur : ÉCHEC, msedge {echec_edge}, chromium {echec_chromium} ; le contrôle ne tournera pas")
    return 1


async def verifier_navigateur(dossier: Path, lanceur: LanceurAgent | None = None, delai_s: float = DELAI_S) -> int:
    """Print the « navigateur » line; 0 when a browser held, 1 otherwise."""
    if not compte_declare():
        _ecrire(f"navigateur : ÉCHEC, NAVIGATEUR_COMPTE_ABSENT (AGENT_USER) ; {_CONSEIL}")
        return 1
    if not nav.playwright_installe():
        _ecrire(f"navigateur : ÉCHEC, NAVIGATEUR_PLAYWRIGHT_ABSENT ({nav.modules_playwright()}) ; {_CONSEIL}")
        return 1
    async with page_locale() as url:
        return await _essayer_les_deux(url, dossier, lanceur, delai_s)


def main() -> int:
    """Entry point: run the check from a folder outside any git repository."""
    return asyncio.run(verifier_navigateur(DOSSIER_OUTILS))


if __name__ == "__main__":
    sys.exit(main())
