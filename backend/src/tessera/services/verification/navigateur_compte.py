"""The browser check of `agent doctor`: command, environment, failure codes — ticket-1136.

Playwright part de la chaîne d'outils (ADR-086), sous le compte agent, sur sa
window station (ADR-089) : Edge d'abord (`channel: "msedge"`, déjà sur le
poste), puis le Chromium de Playwright que `agent setup` pose dans la chaîne.
Ce module ne lance rien : il construit la commande et lit son résultat. Aucun
repli sur la session de l'utilisateur n'existe ici (ADR-037).
"""
import json
import ntpath
import os
from pathlib import Path

from tessera.services.providers import path_compte
from tessera.services.providers.env_agent import env_du_profil

#: Les deux navigateurs essayés, dans l'ordre.
CANAUX: tuple[str, ...] = ("msedge", "chromium")

#: Le script que `node` lance depuis la chaîne d'outils : argv = [node, script, canal, url, capture].
#: Il vit dans un fichier, pas dans `node -e` : lancer sous le compte refuse une
#: ligne de commande de plus de 1024 caractères, et le script en dépasse 1000.
#: Chaque étape a son code de sortie, que `CODES` rend lisible.
SCRIPT = (
    "const [canal, url, capture] = process.argv.slice(2);"
    "const fs = require('fs'); const path = require('path');"
    "const sortir = (code, e) => { process.stderr.write(String((e && e.message) || e).slice(0, 400)); process.exit(code); };"
    "let pw; try { pw = require('playwright'); } catch (e) { sortir(2, e); }"
    "(async () => {"
    "  const options = { headless: true };"
    "  if (canal === 'msedge') options.channel = 'msedge';"
    "  let nav; try { nav = await pw.chromium.launch(options); } catch (e) { sortir(3, e); }"
    "  try {"
    "    const page = await nav.newPage();"
    "    try { await page.goto(url, { timeout: 15000 }); } catch (e) { await nav.close(); sortir(4, e); }"
    "    fs.mkdirSync(path.dirname(capture), { recursive: true });"
    "    await page.screenshot({ path: capture });"
    "  } catch (e) { await nav.close(); sortir(5, e); }"
    "  await nav.close();"
    "  process.stdout.write(JSON.stringify({ octets: fs.statSync(capture).size }) + '\\n');"
    "})().catch((e) => sortir(5, e));"
)

#: Code de sortie du script → code d'erreur affiché.
CODES: dict[int, str] = {
    2: "NAVIGATEUR_PLAYWRIGHT_ILLISIBLE",
    3: "NAVIGATEUR_LANCEMENT_REFUSE",
    4: "NAVIGATEUR_PAGE_INJOIGNABLE",
    5: "NAVIGATEUR_CAPTURE_IMPOSSIBLE",
}
CAPTURE_VIDE = "NAVIGATEUR_CAPTURE_VIDE"
_PREFIXE_URL = "http://127.0.0.1:"


def modules_playwright() -> Path:
    """The `node_modules` folder where `agent setup` installs Playwright."""
    return path_compte.TOOLCHAIN / "playwright" / "node_modules"


def navigateurs_playwright() -> Path:
    """The folder where `agent setup` puts Playwright's Chromium."""
    return path_compte.TOOLCHAIN / "ms-playwright"


def playwright_installe() -> bool:
    """True when the Playwright package is in the toolchain."""
    return (modules_playwright() / "playwright" / "package.json").is_file()


def chromium_installe() -> bool:
    """True when `agent setup` has put a Chromium in the toolchain."""
    return navigateurs_playwright().is_dir()


def chemin_capture(compte: str, canal: str) -> str:
    """Where the capture goes: the agent's temporary folder, never a repository."""
    return ntpath.join(env_du_profil(compte)["TEMP"], "tessera-doctor", f"capture-{canal}.png")


def script_navigateur() -> Path:
    """Where the capture script lives: in the toolchain, readable by the account."""
    return path_compte.TOOLCHAIN / "playwright" / "tessera-capture.js"


def poser_script() -> Path:
    """Write `SCRIPT` where the account reads it, and return its path.

    L'utilisateur écrit dans la chaîne d'outils, le compte la lit par héritage
    (ADR-086) : le fichier est réécrit à chaque vérification, jamais exécuté
    depuis un dossier de `C:\\Users` que le compte ne lit pas.
    """
    script = script_navigateur()
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(SCRIPT, encoding="utf-8")
    return script


def commande_navigateur(canal: str, url: str, capture: str, script: Path) -> list[str]:
    """The `node <script>` command that opens `url` in `canal` and writes `capture`.

    Refuse un canal inconnu et toute page qui n'est pas servie sur 127.0.0.1.
    """
    if canal not in CANAUX:
        raise ValueError(f"canal inconnu : {canal}")
    if not url.startswith(_PREFIXE_URL):
        raise ValueError("la page de test doit être servie sur 127.0.0.1")
    return ["node", str(script), canal, url, capture]


def env_navigateur() -> dict[str, str]:
    """The variables added to the account's environment for the check.

    Playwright cherche Edge sous `PROGRAMFILES` et `PROGRAMFILES(X86)`, que
    l'environnement du compte, bâti de zéro, ne porte pas.
    """
    return {
        "NODE_PATH": str(modules_playwright()),
        "PLAYWRIGHT_BROWSERS_PATH": str(navigateurs_playwright()),
        "PROGRAMFILES": os.environ.get("PROGRAMFILES", r"C:\Program Files"),
        "PROGRAMFILES(X86)": os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
    }


def lire_resultat(code: int | None, sortie: bytes) -> str | None:
    """None when the capture was written and is not empty, else a failure code."""
    if code != 0:
        return CODES.get(code or -1, f"NAVIGATEUR_SORTIE_{code}")
    lignes = sortie.decode("utf-8", errors="replace").strip().splitlines()
    try:
        octets = json.loads(lignes[-1]).get("octets", 0) if lignes else 0
    except (json.JSONDecodeError, AttributeError):
        return CAPTURE_VIDE
    return None if isinstance(octets, int) and octets > 0 else CAPTURE_VIDE
