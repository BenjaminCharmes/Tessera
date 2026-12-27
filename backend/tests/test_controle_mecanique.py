"""Tests for the mechanical half of the after-queue check — ticket-1137, ADR-101."""
from pathlib import Path

import pytest

from tessera.services.verification.app_du_run import AppLancee, DemarrageEchoue
from tessera.services.verification.controle_apres_file import ControleApresFile, Donnees, Suite
from tessera.services.verification.controle_mecanique import NON_JUGE, Banc, IssueMecanique, env_de_zero, executer_le_mecanique, executeur_du_controle
from tessera.services.verification.controle_visuel import Demarrage


def _config(suites: tuple[Suite, ...] = (), compte_agent: bool = False) -> ControleApresFile:
    return ControleApresFile(
        mode="observe",
        demarrage=Demarrage(commande="serve --port {port}", delai_s=5),
        donnees=Donnees(creation="creer {dossier_donnees}", env=(("DB", "{dossier_donnees}/c.db"),)),
        suites=suites,
        compte_agent=compte_agent,
    )


class _App:
    def __init__(self) -> None:
        self.arretee = False

    @property
    def code_de_sortie(self) -> int | None:
        return None

    async def arreter(self) -> None:
        self.arretee = True


class _Banc:
    """Records each command and answers with the declared codes."""

    def __init__(self, tmp_path: Path, codes: dict[str, int | None], app_demarre: bool = True) -> None:
        self.appels: list[tuple[list[str], dict[str, str]]] = []
        self.codes = codes
        self.app = _App()
        self.app_demarre = app_demarre
        self.tmp_path = tmp_path

    async def executeur(self, args: list[str], cwd: Path, env: dict[str, str], delai_s: float) -> tuple[int | None, str]:
        self.appels.append((args, env))
        return self.codes.get(args[0], 0), "sortie"

    async def demarreur(self, args: list[str], cwd: Path) -> AppLancee:
        if not self.app_demarre:
            raise DemarrageEchoue("introuvable")
        return self.app

    async def sonde(self, url: str) -> bool:
        return True

    def banc(self) -> Banc:
        return Banc(cwd=self.tmp_path, scratch=self.tmp_path / "scratch",
                    executeur=self.executeur, demarreur=self.demarreur, sonde=self.sonde)


async def test_data_suites_and_app_pass_without_verdict(tmp_path: Path) -> None:
    faux = _Banc(tmp_path, {})
    issue = await executer_le_mecanique(_config((Suite("backend", "pytest -q"),)), faux.banc())
    assert issue == IssueMecanique(suites=issue.suites)
    assert issue.verdict is None
    dossier = (tmp_path / "scratch" / "donnees").as_posix()
    assert faux.appels[0][0] == ["creer", dossier]
    assert faux.appels[0][1]["DB"] == f"{dossier}/c.db"
    assert [s.nom for s in issue.suites] == ["backend"]
    assert faux.app.arretee


async def test_a_red_suite_is_a_defect(tmp_path: Path) -> None:
    faux = _Banc(tmp_path, {"pytest": 1})
    issue = await executer_le_mecanique(_config((Suite("backend", "pytest -q"),)), faux.banc())
    assert issue.verdict is None
    assert issue.defauts == ("suite `backend` rouge (code 1)",)


async def test_data_that_fail_to_be_created_is_not_judged(tmp_path: Path) -> None:
    faux = _Banc(tmp_path, {"creer": 2})
    issue = await executer_le_mecanique(_config((Suite("backend", "pytest -q"),)), faux.banc())
    assert issue.verdict == NON_JUGE
    assert len(faux.appels) == 1  # aucune suite sur des données absentes


async def test_an_app_that_does_not_start_is_not_judged(tmp_path: Path) -> None:
    faux = _Banc(tmp_path, {}, app_demarre=False)
    issue = await executer_le_mecanique(_config(), faux.banc())
    assert issue.verdict == NON_JUGE
    assert issue.non_juge is not None and "introuvable" in issue.non_juge


async def test_a_reused_data_folder_is_not_judged(tmp_path: Path) -> None:
    (tmp_path / "scratch" / "donnees").mkdir(parents=True)
    issue = await executer_le_mecanique(_config(), _Banc(tmp_path, {}).banc())
    assert issue.verdict == NON_JUGE


async def test_the_account_without_agent_user_never_falls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("tessera.config.settings.agent_user", None)
    faux = _Banc(tmp_path, {})
    banc = Banc(cwd=tmp_path, scratch=tmp_path / "scratch", demarreur=faux.demarreur, sonde=faux.sonde)
    issue = await executer_le_mecanique(_config(compte_agent=True), banc)
    assert issue.verdict == NON_JUGE
    assert issue.non_juge is not None and "AGENT_USER" in issue.non_juge
    assert executeur_du_controle(False) is not executeur_du_controle(True)


def test_env_is_built_from_nothing(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SECRET_DU_BACKEND", "ne-doit-pas-passer")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///vraie.db")
    monkeypatch.setenv("SYSTEMROOT", "C:\\Windows")
    env = env_de_zero({"DB": "x", "GITHUB_TOKEN": "t", "PATH": "ailleurs"}, tmp_path)
    assert "SECRET_DU_BACKEND" not in env
    assert env.get("DATABASE_URL") is None
    assert "GITHUB_TOKEN" not in env
    assert env["DB"] == "x"
    assert env["SYSTEMROOT"] == "C:\\Windows"
    assert env["TEMP"] == env["TMP"] == str(tmp_path)
    assert env.get("PATH") != "ailleurs"
    assert {n.lower() for n in env} <= {"path", "pathext", "systemroot", "windir", "comspec", "temp", "tmp", "db"}
