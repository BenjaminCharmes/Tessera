"""The mechanical half of the after-queue check — ticket-1137, ADR-101.

Aucun modèle ici : le script du projet remplit un dossier neuf, les suites
déclarées tournent, l'app démarre sur un port libre et doit répondre. Une suite
rouge est un défaut sans appel ; des données qui ne naissent pas, une app qui ne
démarre pas ou une durée épuisée posent `NON_JUGE`, sans repli (ADR-037).

L'environnement est bâti de zéro (ADR-085) : quelques noms système, un dossier
temporaire du scratch, puis le `donnees.env` déclaré. Sous le compte agent,
`env_du_compte` le bâtit et `extra` le complète.
"""
import asyncio
import os
import shlex
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from tessera.services.providers.noms import ProviderIndisponible
from tessera.services.verification.app_du_run import DemarrageEchoue, Demarreur, attendre_que_l_app_reponde, commande_du_run, demarreur_isole, port_libre
from tessera.services.verification.controle_apres_file import ControleApresFile
from tessera.services.verification.controle_apres_file_env import HOTE_LOCAL, JETON_DONNEES
from tessera.services.verification.env_du_code_de_projet import est_un_nom_de_secret
from tessera.services.verification.lancement_compte import lancer_sous_compte
from tessera.utils.logger import get_logger

_logger = get_logger(__name__)

NON_JUGE = "NON_JUGE"
#: Les seuls noms repris du backend hors compte : de quoi trouver les outils.
_NOMS_SYSTEME = frozenset({"path", "pathext", "systemroot", "windir", "comspec"})
#: Ce que le journal garde de la sortie d'une commande.
_FIN_DE_SORTIE = 2000

#: Lance une commande jusqu'au bout : (code, fin de sortie) ; code None si le délai a expiré.
Executeur = Callable[[list[str], Path, dict[str, str], float], Awaitable[tuple[int | None, str]]]


@dataclass(frozen=True)
class ResultatSuite:
    """What a declared suite returned: its code (None on timeout) and its output tail."""

    nom: str
    code: int | None
    sortie: str

    @property
    def ok(self) -> bool:
        return self.code == 0


@dataclass(frozen=True)
class IssueMecanique:
    """The mechanical outcome: a NON_JUGE reason, the suites, the defects found."""

    non_juge: str | None = None
    suites: tuple[ResultatSuite, ...] = ()
    defauts: tuple[str, ...] = ()

    @property
    def verdict(self) -> str | None:
        """`NON_JUGE` when Tessera could not judge ; None leaves it to the controller."""
        return NON_JUGE if self.non_juge is not None else None


def env_de_zero(extra: Mapping[str, str], temporaire: Path) -> dict[str, str]:
    """Build the local environment from nothing: system names, a temp folder, `extra`."""
    env = {nom: val for nom, val in os.environ.items() if nom.lower() in _NOMS_SYSTEME}
    env.update({"TEMP": str(temporaire), "TMP": str(temporaire)})
    env.update({k: v for k, v in extra.items() if not est_un_nom_de_secret(k) and k.lower() != "path"})
    return env


def _fin(sortie: bytes, erreur: bytes) -> str:
    return (sortie + erreur).decode(errors="replace")[-_FIN_DE_SORTIE:]


async def _executer_local(args: list[str], cwd: Path, env: dict[str, str], delai_s: float) -> tuple[int | None, str]:
    processus = await asyncio.create_subprocess_exec(
        *args, cwd=str(cwd), env=env, stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        sortie, erreur = await asyncio.wait_for(processus.communicate(), timeout=delai_s)
    except TimeoutError:
        processus.kill()
        await processus.wait()
        return None, ""
    return processus.returncode, _fin(sortie, erreur)


def executeur_du_controle(compte_agent: bool) -> Executeur:
    """Run under the account when declared, never falling back to the backend's."""
    if not compte_agent:
        return _executer_local

    async def sous_compte(args: list[str], cwd: Path, env: dict[str, str], delai_s: float) -> tuple[int | None, str]:
        # `env` porte ici le seul `extra` : `env_du_compte` bâtit le reste.
        processus = await lancer_sous_compte(args, cwd, env)
        try:
            sortie, erreur = await asyncio.wait_for(processus.communicate(), timeout=delai_s)
            return processus.returncode, _fin(sortie, erreur)
        except TimeoutError:
            processus.kill()
            return None, ""
        finally:
            await processus.clore()

    return sous_compte


def _avec_donnees(texte: str, dossier: Path) -> str:
    # Barres obliques : `shlex` mangerait les antislashs d'un chemin Windows.
    return texte.replace(JETON_DONNEES, dossier.as_posix())


async def _suite(executeur: Executeur, nom: str, commande: str, cwd: Path, env: dict[str, str], delai_s: float) -> ResultatSuite:
    code, sortie = await executeur(shlex.split(commande), cwd, env, delai_s)
    _logger.info("suite_de_controle", extra={"suite": nom, "code": code})
    return ResultatSuite(nom=nom, code=code, sortie=sortie)


@dataclass(frozen=True)
class Banc:
    """Where and how the check runs: worktree, scratch and the injectable launchers."""

    cwd: Path
    scratch: Path
    executeur: Executeur | None = None
    demarreur: Demarreur | None = None
    sonde: Callable[[str], Awaitable[bool]] | None = None
    #: Ce qui tourne pendant que l'app est servie, avec son URL : le `controleur`
    #: (ticket-1138), qui reçoit aussi les suites. None : l'app répond, puis s'arrête.
    pendant: Callable[[str, tuple[ResultatSuite, ...]], Awaitable[None]] | None = None


async def _app_repond(
    config: ControleApresFile, banc: Banc, extra: dict[str, str], env: dict[str, str],
    suites: tuple[ResultatSuite, ...] = (),
) -> None:
    port = port_libre()
    demarreur = banc.demarreur or demarreur_isole(config.compte_agent, extra, env)
    app = await demarreur(commande_du_run(config.demarrage, port), banc.cwd)
    try:
        url = f"http://{HOTE_LOCAL}:{port}"
        if banc.sonde is None:
            await attendre_que_l_app_reponde(app, url, config.demarrage.delai_s)
        else:
            await attendre_que_l_app_reponde(app, url, config.demarrage.delai_s, banc.sonde)
        if banc.pendant is not None:
            await banc.pendant(url, suites)
    finally:
        await app.arreter()


async def _derouler(config: ControleApresFile, banc: Banc, delai_s: float) -> IssueMecanique:
    dossier = banc.scratch / "donnees"
    dossier.mkdir(parents=True, exist_ok=False)  # neuf, jamais réutilisé
    temporaire = banc.scratch / "tmp"
    temporaire.mkdir(exist_ok=True)
    extra = {nom: _avec_donnees(val, dossier) for nom, val in config.donnees.env}
    env = extra if config.compte_agent else env_de_zero(extra, temporaire)
    executeur = banc.executeur or executeur_du_controle(config.compte_agent)
    creation = await _suite(executeur, "donnees", _avec_donnees(config.donnees.creation, dossier), banc.cwd, env, delai_s)
    if not creation.ok:
        return IssueMecanique(non_juge=f"données non créées (code {creation.code})", suites=(creation,))
    suites = tuple([await _suite(executeur, s.nom, s.commande, banc.cwd, env, delai_s) for s in config.suites])
    defauts = tuple(f"suite `{s.nom}` rouge (code {s.code})" for s in suites if not s.ok)
    try:
        await _app_repond(config, banc, extra, env, suites)
    except DemarrageEchoue as exc:
        return IssueMecanique(non_juge=f"app non démarrée : {exc}", suites=suites, defauts=defauts)
    return IssueMecanique(suites=suites, defauts=defauts)


async def executer_le_mecanique(config: ControleApresFile, banc: Banc) -> IssueMecanique:
    """Fill fresh data, run the suites, start the app ; bounded by `duree_max_min`."""
    delai_s = float(config.duree_max_min * 60)
    try:
        return await asyncio.wait_for(_derouler(config, banc, delai_s), timeout=delai_s)
    except TimeoutError:
        return IssueMecanique(non_juge=f"durée de {config.duree_max_min} min épuisée")
    except (ProviderIndisponible, OSError, ValueError) as exc:
        # Compte absent, commande introuvable ou illisible, dossier déjà là.
        _logger.warning("controle_mecanique_echoue", extra={"erreur": str(exc)})
        return IssueMecanique(non_juge=f"contrôle impossible : {exc}")
