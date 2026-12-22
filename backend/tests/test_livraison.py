"""Livrer un run aussi loin que le projet le déclare — ticket-083."""
import json
from pathlib import Path

import httpx
import pytest

from tessera.config import settings
from tessera.services.livraison.livraison import Livraison, LivraisonService

_APPROUVE = "a1" * 20


class _FauxGit:
    def __init__(
        self, conflits: tuple[str, ...] = (), resolvables: bool = False
    ) -> None:
        self._conflits = conflits
        self._resolvables = resolvables
        self.rejoue: list[str] = []
        self.syncs: list[str] = []

    async def rejouer_sur(self, base, resolveur=None):  # type: ignore[no-untyped-def]
        self.rejoue.append(base)
        if self._conflits and resolveur is not None and self._resolvables:
            await resolveur(self._conflits)
            return ()
        return self._conflits

    async def sync_base_depuis_distant(self, base_branch: str) -> str | None:
        self.syncs.append(base_branch)
        return None

    async def commit_bookkeeping(self) -> None:
        pass

    async def commits_hors_rangement(self, depuis: str) -> list[str]:
        return []


class _FauxWorkflow:
    def __init__(
        self,
        ci: list[str] | None = None,
        merge: bool = True,
        workflows: bool = False,
    ) -> None:
        self.ouvertures: list[dict[str, object]] = []
        self.merges: list[int] = []
        self.lectures_workflows = 0
        self._ci = list(ci or ["passing"])
        self._merge = merge
        self._workflows = workflows

    async def has_workflows(self) -> bool:
        self.lectures_workflows += 1
        return self._workflows

    async def pr_state(self, pr_number: int) -> str:
        return "open"

    async def open_pull_request(self, **kwargs: object) -> object:
        self.ouvertures.append(kwargs)

        class _R:
            pr_number = 7
            pr_url = "https://github.com/o/r/pull/7"
            branch = "ticket-001-x"

        return _R()

    async def etat_ci(self, pr_number: int) -> str:
        return self._ci.pop(0) if len(self._ci) > 1 else self._ci[0]

    async def merge_si_la_ci_est_verte(self, pr_number: int) -> bool:
        self.merges.append(pr_number)
        return self._merge


def _projet(tmp_path: Path, niveau: str | None) -> Path:
    racine = tmp_path / (niveau or "rien")
    racine.mkdir(parents=True, exist_ok=True)
    if niveau is not None:
        (racine / "agents.json").write_text(
            json.dumps({"autonomy": niveau}), encoding="utf-8"
        )
    return racine


def _service(
    tmp_path: Path,
    niveau: str | None,
    git: _FauxGit | None = None,
    workflow: _FauxWorkflow | None = None,
    resolveur: object | None = None,
) -> tuple[LivraisonService, _FauxGit, _FauxWorkflow]:
    g = git or _FauxGit()
    w = workflow or _FauxWorkflow()
    svc = LivraisonService(
        git_workspace=g,
        workflow=w,
        project_path=_projet(tmp_path, niveau),
        base_branch="develop",
        attente_ci_max_s=0,
        dormir=_ne_dort_pas,
        resolveur=resolveur,  # type: ignore[arg-type]
    )
    return svc, g, w


async def _ne_dort_pas(_secondes: float) -> None:
    return None


async def _livrer(svc: LivraisonService, approuve: bool = True) -> Livraison:
    return await svc.livrer(
        ticket_id="ticket-001",
        ticket_title="T",
        ticket_body="",
        branch="ticket-001-x",
        approuve=approuve,
        approved_sha=_APPROUVE,
    )


async def test_un_run_non_approuve_ne_se_livre_pas(tmp_path: Path) -> None:
    # ADR-018 : un run rejeté commite quand même, sous `chore: … unapproved
    # work`. Livrer ce commit reviendrait à pousser un travail que le reviewer
    # a refusé.
    svc, git, workflow = _service(tmp_path, "merge")

    livraison = await _livrer(svc, approuve=False)

    assert workflow.ouvertures == []
    assert git.rejoue == []
    assert "approuv" in (livraison.arret or "")


async def test_un_projet_en_commit_s_arrete_apres_le_commit(tmp_path: Path) -> None:
    svc, git, workflow = _service(tmp_path, "commit")

    livraison = await _livrer(svc)

    assert workflow.ouvertures == []
    assert git.rejoue == []
    assert livraison.arret is not None
    assert "agents.json" in livraison.arret


async def test_un_conflit_arrete_la_livraison_et_nomme_les_fichiers(
    tmp_path: Path,
) -> None:
    # Pousser une branche qui ne rejoue pas sur sa base produit une PR que
    # GitHub declare non mergeable : attendre sa CI ne mene nulle part.
    svc, _git, workflow = _service(
        tmp_path, "merge", git=_FauxGit(conflits=("src/app.py",))
    )

    livraison = await _livrer(svc)

    assert livraison.conflits == ("src/app.py",)
    assert workflow.ouvertures == []
    assert "src/app.py" in (livraison.arret or "")


async def test_un_projet_en_pr_ouvre_et_s_arrete_la(tmp_path: Path) -> None:
    svc, git, workflow = _service(tmp_path, "pr")

    livraison = await _livrer(svc)

    assert git.rejoue == ["develop"]
    assert livraison.pr_number == 7
    assert workflow.merges == []
    assert livraison.merged is False
    assert livraison.arret is None


async def test_livraison_transmet_le_type_du_ticket(tmp_path: Path) -> None:
    # ticket-259 : LivraisonService doit transmettre ticket_type à
    # open_pull_request pour que le titre de la PR soit Conventional Commits.
    svc, _git, workflow = _service(tmp_path, "pr")

    await svc.livrer(
        ticket_id="ticket-001",
        ticket_title="T",
        ticket_body="",
        ticket_type="feat",
        branch="ticket-001-x",
        approuve=True,
        approved_sha=_APPROUVE,
    )

    assert len(workflow.ouvertures) == 1
    assert workflow.ouvertures[0]["ticket_type"] == "feat"


async def test_un_projet_en_merge_va_jusqu_au_bout(tmp_path: Path) -> None:
    svc, _git, workflow = _service(tmp_path, "merge")

    livraison = await _livrer(svc)

    assert livraison.pr_number == 7
    assert workflow.merges == [7]
    assert livraison.merged is True
    assert livraison.arret is None


async def test_une_ci_qui_echoue_laisse_la_pr_ouverte(tmp_path: Path) -> None:
    # Le travail n'est pas perdu : la PR reste là, et l'utilisateur voit
    # pourquoi elle n'a pas été mergée.
    svc, _git, workflow = _service(
        tmp_path, "merge", workflow=_FauxWorkflow(ci=["failing"], merge=False)
    )

    livraison = await _livrer(svc)

    assert livraison.pr_number == 7
    assert livraison.merged is False
    assert "CI" in (livraison.arret or "")


async def test_une_ci_qui_ne_repond_jamais_n_attend_pas_indefiniment(
    tmp_path: Path,
) -> None:
    # Une attente sans borne bloquerait la file de tickets, et ADR-018 fait
    # reposer le ticket suivant sur un arbre propre.
    svc, _git, workflow = _service(
        tmp_path, "merge", workflow=_FauxWorkflow(ci=["pending"], merge=False)
    )

    livraison = await _livrer(svc)

    assert livraison.pr_number == 7
    assert livraison.merged is False
    assert workflow.merges == []
    assert "attente" in (livraison.arret or "").lower()


async def test_la_ci_verte_arrive_apres_quelques_tours(tmp_path: Path) -> None:
    svc, _git, workflow = _service(
        tmp_path,
        "merge",
        workflow=_FauxWorkflow(ci=["pending", "pending", "passing"]),
    )
    svc._attente_ci_max_s = 60

    livraison = await _livrer(svc)

    assert livraison.merged is True


async def test_les_etapes_racontent_ce_qui_a_ete_fait(tmp_path: Path) -> None:
    svc, _git, _workflow = _service(tmp_path, "merge")

    livraison = await _livrer(svc)

    assert "rebase" in " ".join(livraison.etapes).lower()
    assert any("7" in e for e in livraison.etapes)


# ------------------------------------------------------------------
# Un conflit résolu se relit toujours — ticket-090
# ------------------------------------------------------------------


async def test_un_conflit_resolu_laisse_la_livraison_continuer(
    tmp_path: Path,
) -> None:
    appels: list[tuple[str, ...]] = []

    async def resoudre(fichiers: tuple[str, ...]) -> None:
        appels.append(fichiers)

    svc, _git, workflow = _service(
        tmp_path,
        "merge",
        git=_FauxGit(conflits=("src/app.py",), resolvables=True),
        resolveur=resoudre,
    )

    livraison = await _livrer(svc)

    assert appels == [("src/app.py",)]
    assert livraison.pr_number == 7
    assert livraison.conflits == ("src/app.py",)


async def test_un_conflit_resolu_n_est_jamais_merge_seul(tmp_path: Path) -> None:
    # Un conflit est par définition l'endroit où deux intentions divergent.
    # C'est le pire endroit pour deviner — et le projet a beau déclarer
    # `merge`, il n'a pas déclaré ça.
    async def resoudre(fichiers: tuple[str, ...]) -> None:
        return None

    svc, _git, workflow = _service(
        tmp_path,
        "merge",
        git=_FauxGit(conflits=("src/app.py",), resolvables=True),
        resolveur=resoudre,
    )

    livraison = await _livrer(svc)

    assert workflow.merges == []
    assert livraison.merged is False
    assert "conflit" in (livraison.arret or "").lower()
    assert "relire" in (livraison.arret or "").lower()


async def test_sans_conflit_le_resolveur_ne_change_rien(tmp_path: Path) -> None:
    async def resoudre(fichiers: tuple[str, ...]) -> None:
        raise AssertionError("ne doit pas être appelé")

    svc, _git, workflow = _service(tmp_path, "merge", resolveur=resoudre)

    livraison = await _livrer(svc)

    assert livraison.merged is True
    assert livraison.conflits == ()


async def test_un_conflit_non_resolu_arrete_toujours_tout(tmp_path: Path) -> None:
    async def resoudre(fichiers: tuple[str, ...]) -> None:
        return None

    svc, _git, workflow = _service(
        tmp_path,
        "merge",
        git=_FauxGit(conflits=("src/app.py",), resolvables=False),
        resolveur=resoudre,
    )

    livraison = await _livrer(svc)

    assert workflow.ouvertures == []
    assert livraison.conflits == ("src/app.py",)


# ------------------------------------------------------------------
# Délai de grâce avant de lire none comme verdict — ticket-260
# ------------------------------------------------------------------


def _service_avec_grace(
    tmp_path: Path,
    ci: list[str],
    grace_ci_s: float = 20.0,
    attente_ci_max_s: float = 60.0,
    intervalle_ci_s: float = 10.0,
    workflows: bool = False,
) -> tuple[LivraisonService, _FauxWorkflow]:
    """Service en mode `merge` avec paramètres de grâce configurables."""
    racine = tmp_path / "projet_grace"
    racine.mkdir(parents=True, exist_ok=True)
    (racine / "agents.json").write_text(
        json.dumps({"autonomy": "merge"}), encoding="utf-8"
    )
    w = _FauxWorkflow(ci=ci, workflows=workflows)
    svc = LivraisonService(
        git_workspace=_FauxGit(),
        workflow=w,
        project_path=racine,
        base_branch="develop",
        attente_ci_max_s=attente_ci_max_s,
        intervalle_ci_s=intervalle_ci_s,
        grace_ci_s=grace_ci_s,
        dormir=_ne_dort_pas,
    )
    return svc, w


async def test_none_puis_passing_dans_le_delai_de_grace_merge(
    tmp_path: Path,
) -> None:
    # GitHub n'enregistre les checks qu'après l'ouverture de la PR.  Un
    # premier poll renvoie `none` avant qu'aucun check n'existe.  La livraison
    # doit continuer d'attendre pendant le délai de grâce et merger quand la
    # CI passe au vert.
    svc, workflow = _service_avec_grace(tmp_path, ci=["none", "passing"])

    livraison = await _livrer(svc)

    assert livraison.merged is True
    assert workflow.merges == [7]


async def test_none_persistant_apres_le_delai_de_grace_arrete_la_livraison(
    tmp_path: Path,
) -> None:
    # Passé le délai de grâce, `none` redevient un verdict final : l'absence
    # de signal n'est pas un signal favorable (ADR-029).
    svc, workflow = _service_avec_grace(tmp_path, ci=["none"])

    livraison = await _livrer(svc)

    assert livraison.merged is False
    assert workflow.merges == []
    assert "none" in (livraison.arret or "")


async def test_none_apres_la_grace_avec_workflows_declares_reste_pending(
    tmp_path: Path,
) -> None:
    # ticket-405 : le dépôt déclare des workflows, leurs checks sont en retard.
    # `none` n'est pas un verdict : la livraison attend jusqu'à la borne, puis
    # rend `pending` — jamais `none`, et jamais de merge.
    svc, workflow = _service_avec_grace(tmp_path, ci=["none"], workflows=True)

    livraison = await _livrer(svc)

    assert livraison.merged is False
    assert workflow.merges == []
    assert "CI : pending" in livraison.etapes
    assert "n'a pas rendu de verdict" in (livraison.arret or "")
    # Une fois les workflows vus, on ne les redemande plus à chaque poll.
    assert workflow.lectures_workflows == 1


async def test_checks_inscrits_tard_apres_la_grace_sont_attendus(
    tmp_path: Path,
) -> None:
    # Les checks n'apparaissent qu'après le délai de grâce (20 s) : la
    # livraison attend un verdict et merge sur le vert.
    svc, workflow = _service_avec_grace(
        tmp_path,
        ci=["none", "none", "none", "none", "pending", "passing"],
        workflows=True,
    )

    livraison = await _livrer(svc)

    assert livraison.merged is True
    assert workflow.merges == [7]


async def test_depot_sans_workflow_conclut_none_apres_la_grace(
    tmp_path: Path,
) -> None:
    # Aucun workflow déclaré : personne n'inscrira de check, `none` conclut
    # comme avant le ticket-405.
    svc, workflow = _service_avec_grace(tmp_path, ci=["none"], workflows=False)

    livraison = await _livrer(svc)

    assert livraison.merged is False
    assert workflow.merges == []
    assert "CI : none" in livraison.etapes
    assert workflow.lectures_workflows == 1


async def test_grace_par_defaut_vient_du_reglage_ci_grace_s(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Sans valeur explicite, le délai de grâce est le réglage CI_GRACE_S.
    monkeypatch.setattr(settings, "ci_grace_s", 42.0)
    svc = LivraisonService(
        git_workspace=_FauxGit(),
        workflow=_FauxWorkflow(),
        project_path=tmp_path,
        base_branch="develop",
    )

    assert svc._grace_ci_s == 42.0
    assert settings.__class__.model_fields["ci_grace_s"].default == 300.0


async def test_failing_pendant_le_delai_de_grace_arrete_immediatement(
    tmp_path: Path,
) -> None:
    # `failing` est un verdict définitif : la livraison s'arrête sans
    # attendre la fin du délai de grâce.
    svc, workflow = _service_avec_grace(tmp_path, ci=["failing"])

    livraison = await _livrer(svc)

    assert livraison.merged is False
    assert workflow.merges == []
    assert "CI" in (livraison.arret or "")


# ------------------------------------------------------------------
# Livraison aligne la base sur le distant avant le rebase — ticket-285
# ------------------------------------------------------------------


async def test_livraison_sync_base_avant_rebase(tmp_path: Path) -> None:
    """Livraison calls sync_base_depuis_distant before rejouer_sur (ticket-285).

    The rebase in livraison must happen on the remote-synced base, not on
    whatever the local branch currently points to.
    """
    git = _FauxGit()
    svc, g, _w = _service(tmp_path, "pr", git=git)

    await _livrer(svc)

    # sync must have been called, and before the rebase
    assert g.syncs == ["develop"], (
        "sync_base_depuis_distant must be called once with the base branch"
    )
    assert g.rejoue == ["develop"], "rejouer_sur must follow the sync"


async def test_livraison_journalise_une_migration_renumerotee(tmp_path: Path) -> None:
    """A renumbered migration shows in the delivery steps (ticket-484)."""
    git = _FauxGit()
    git.migrations_renumerotees = (  # type: ignore[attr-defined]
        ("prisma/migrations/0005_x", "prisma/migrations/0006_x"),
    )
    svc, _g, _w = _service(tmp_path, "pr", git=git)

    livraison = await _livrer(svc)

    assert "migration renumérotée : 0005_x → 0006_x" in livraison.etapes
    assert len(livraison.etapes) == len(livraison.durees_ms)


async def test_livraison_sans_renumerotation_ne_journalise_rien(tmp_path: Path) -> None:
    svc, _g, _w = _service(tmp_path, "pr")

    livraison = await _livrer(svc)

    assert not any("renumérotée" in etape for etape in livraison.etapes)


# ------------------------------------------------------------------
# livrer_phase_1 et livrer_phase_2 — ticket-305
# ------------------------------------------------------------------


async def _phase_1(svc: LivraisonService, approuve: bool = True) -> Livraison:
    return await svc.livrer_phase_1(
        ticket_id="ticket-001",
        ticket_title="T",
        ticket_body="",
        branch="ticket-001-x",
        approuve=approuve,
        approved_sha=_APPROUVE,
    )


async def test_phase_1_produit_memes_etapes_et_durees_que_livrer_jusqu_a_la_pr(
    tmp_path: Path,
) -> None:
    """livrer_phase_1 rend le début des étapes de livrer(), en autonomie merge."""
    svc_phase, _g1, _w1 = _service(tmp_path / "phase", "merge")
    svc_livrer, _g2, _w2 = _service(tmp_path / "livrer", "merge")

    phase1 = await _phase_1(svc_phase)
    livraison = await _livrer(svc_livrer)

    # En merge, livrer() ajoute la CI et le merge : la phase 1 n'en est que le début.
    assert phase1.etapes == livraison.etapes[: len(phase1.etapes)]
    assert len(phase1.etapes) < len(livraison.etapes)
    # Chaque étape porte sa durée, et la phase 1 en compte moins que livrer().
    assert len(phase1.durees_ms) == len(phase1.etapes)
    assert len(phase1.durees_ms) < len(livraison.durees_ms)
    assert phase1.pr_number == livraison.pr_number
    assert phase1.arret is None


async def test_phase_1_conflit_non_resolvable_arrete_sans_pr(tmp_path: Path) -> None:
    """Un rebase en conflit arrête la phase 1 avec un arret, sans PR."""
    svc, _git, workflow = _service(
        tmp_path, "merge", git=_FauxGit(conflits=("src/app.py",))
    )

    phase1 = await _phase_1(svc)

    assert phase1.pr_number is None
    assert phase1.arret is not None
    assert "src/app.py" in phase1.arret
    assert workflow.ouvertures == []


async def test_phase_1_autonomy_commit_ne_pousse_rien(tmp_path: Path) -> None:
    """Sur autonomy: commit, la phase 1 ne pousse rien et rend un arret."""
    svc, git, workflow = _service(tmp_path, "commit")

    phase1 = await _phase_1(svc)

    assert git.rejoue == []
    assert workflow.ouvertures == []
    assert phase1.arret is not None
    assert "agents.json" in phase1.arret


async def test_phase_2_merge_apres_ci_verte(tmp_path: Path) -> None:
    """livrer_phase_2 merge la PR quand la CI est verte."""
    svc, _git, workflow = _service(tmp_path, "merge")

    phase2 = await svc.livrer_phase_2(pr_number=7, ticket_id="ticket-001")

    assert phase2.merged is True
    assert workflow.merges == [7]
    assert phase2.arret is None


async def test_phase_2_autonomy_pr_ne_merge_pas(tmp_path: Path) -> None:
    """livrer_phase_2 est un no-op quand le projet déclare autonomy: pr."""
    svc, _git, workflow = _service(tmp_path, "pr")

    phase2 = await svc.livrer_phase_2(pr_number=7)

    assert phase2.merged is False
    assert workflow.merges == []
    assert phase2.arret is None


async def test_phase_1_exception_apres_la_pr_porte_son_numero(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Une exception levée une fois la PR ouverte garde son numéro (ticket-415)."""
    from tessera.services.livraison.livraison import LivraisonInterrompue

    svc, _git, _workflow = _service(tmp_path, "pr")

    async def _callback_en_echec(ticket_id: str, pr: int, branch: str) -> None:
        raise RuntimeError("push refusé")

    class _JournalCasse:
        def warning(self, *args: object, **kwargs: object) -> None:
            raise OSError("journal indisponible")

    svc._post_pr_callback = _callback_en_echec  # type: ignore[assignment]
    monkeypatch.setattr("tessera.services.livraison.livraison._logger", _JournalCasse())

    with pytest.raises(LivraisonInterrompue) as info:
        await _phase_1(svc)

    assert info.value.pr_number == 7
    assert isinstance(info.value.cause, OSError)


async def test_phase_1_exception_avant_la_pr_n_est_pas_enveloppee(
    tmp_path: Path,
) -> None:
    """Sans PR ouverte, l'exception d'origine remonte telle quelle."""

    class _OuvertureMuette(_FauxWorkflow):
        async def open_pull_request(self, **kwargs: object) -> object:
            raise TimeoutError()

    svc, _git, _workflow = _service(tmp_path, "pr", workflow=_OuvertureMuette())

    with pytest.raises(TimeoutError):
        await _phase_1(svc)


# ------------------------------------------------------------------
# Une livraison interrompue garde la tête poussée — ticket-1111
# ------------------------------------------------------------------

_POUSSE = "b2" * 20


class _GitQuiLitLaTete(_FauxGit):
    """Fake git whose remote head of each branch is `_POUSSE`."""

    def __init__(self) -> None:
        super().__init__()
        self.lues: list[str] = []

    async def sha_distant(self, branch: str) -> str:
        self.lues.append(branch)
        return _POUSSE


async def _apres_ouverture_en_echec(*args: object) -> Livraison:
    raise TimeoutError("ReadTimeout")


async def test_interrupted_phase_1_carries_the_pushed_head(tmp_path: Path) -> None:
    """An exception after the PR opening keeps the remote head of the branch."""
    from tessera.services.livraison.livraison import LivraisonInterrompue

    git = _GitQuiLitLaTete()
    svc, _git, _workflow = _service(tmp_path, "merge", git=git)
    svc._apres_ouverture = _apres_ouverture_en_echec  # type: ignore[method-assign]

    with pytest.raises(LivraisonInterrompue) as info:
        await _phase_1(svc)

    assert info.value.pr_number == 7
    assert isinstance(info.value.cause, TimeoutError)
    assert info.value.pushed_sha == _POUSSE
    # La tête lue est celle de la PR, rendue par l'ouverture.
    assert git.lues == ["ticket-001-x"]


async def test_interrupted_phase_1_without_readable_head_has_no_pushed_sha(
    tmp_path: Path,
) -> None:
    """A remote head that cannot be read gives None, as before (ADR-039)."""
    from tessera.services.livraison.livraison import LivraisonInterrompue

    # `_FauxGit` n'a pas de `sha_distant` : la lecture échoue.
    svc, _git, _workflow = _service(tmp_path, "merge")
    svc._apres_ouverture = _apres_ouverture_en_echec  # type: ignore[method-assign]

    with pytest.raises(LivraisonInterrompue) as info:
        await _phase_1(svc)

    assert info.value.pushed_sha is None


def test_interrupted_delivery_copies_pushed_sha_and_stays_orphan() -> None:
    """livraison_interrompue keeps the pushed head of a LivraisonInterrompue."""
    from tessera.services.livraison.livraison import LivraisonInterrompue
    from tessera.services.pipeline.livreur_run import livraison_interrompue

    exc = LivraisonInterrompue(7, TimeoutError("ReadTimeout"), _POUSSE)

    livraison = livraison_interrompue(exc)

    assert livraison.pushed_sha == _POUSSE
    assert livraison.pr_orpheline is True
    assert livraison.pr_number == 7


def test_interrupted_delivery_from_plain_exception_has_no_pushed_sha() -> None:
    """An ordinary exception leaves pushed_sha to None."""
    from tessera.services.pipeline.livreur_run import livraison_interrompue

    livraison = livraison_interrompue(RuntimeError("GitHub injoignable"))

    assert livraison.pushed_sha is None
    assert livraison.pr_number is None


def test_interrupted_delivery_defaults_pushed_sha_to_none() -> None:
    """LivraisonInterrompue without a pushed head keeps None."""
    from tessera.services.livraison.livraison import LivraisonInterrompue

    exc = LivraisonInterrompue(7, TimeoutError())

    assert exc.pushed_sha is None


# ------------------------------------------------------------------
# Un merge qui expire relit la PR avant d'arrêter — ticket-713
# ------------------------------------------------------------------


class _MergeQuiLache(_FauxWorkflow):
    """Merge raising `erreur`; the reread answers `etat` or raises."""

    def __init__(
        self,
        erreur: Exception,
        etat: str = "open",
        relecture_en_echec: bool = False,
    ) -> None:
        super().__init__()
        self._erreur = erreur
        self._etat = etat
        self._relecture_en_echec = relecture_en_echec
        self.relectures: list[int] = []

    async def pr_state(self, pr_number: int) -> str:
        self.relectures.append(pr_number)
        if self._relecture_en_echec:
            raise httpx.ConnectError("injoignable")
        return self._etat

    async def merge_si_la_ci_est_verte(self, pr_number: int) -> bool:
        self.merges.append(pr_number)
        raise self._erreur


def _refus_405() -> httpx.HTTPStatusError:
    requete = httpx.Request("PUT", "https://api.github.com/repos/o/r/pulls/7/merge")
    reponse = httpx.Response(405, request=requete)
    return httpx.HTTPStatusError("405", request=requete, response=reponse)


async def test_merge_timeout_on_a_merged_pr_ends_merged(tmp_path: Path) -> None:
    workflow = _MergeQuiLache(httpx.ReadTimeout("lent"), etat="merged")
    svc, _git, _w = _service(tmp_path, "merge", workflow=workflow)

    livraison = await _livrer(svc)

    assert livraison.merged is True
    assert livraison.arret is None
    assert workflow.relectures == [7]
    assert any("confirmée après une erreur réseau" in e for e in livraison.etapes)


async def test_merge_timeout_on_an_open_pr_stops(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("tessera.services.livraison.livraison_merge.FENETRE_RELECTURE_S", 0.0)
    workflow = _MergeQuiLache(httpx.ReadTimeout("lent"), etat="open")
    svc, _git, _w = _service(tmp_path, "merge", workflow=workflow)

    livraison = await _livrer(svc)

    assert livraison.merged is False
    assert livraison.pr_number == 7
    assert "ReadTimeout" in (livraison.arret or "")
    assert "erreur réseau" in (livraison.arret or "")


async def test_merge_timeout_and_failed_reread_stops(tmp_path: Path) -> None:
    workflow = _MergeQuiLache(httpx.ReadTimeout("lent"), relecture_en_echec=True)
    svc, _git, _w = _service(tmp_path, "merge", workflow=workflow)

    livraison = await _livrer(svc)

    assert livraison.merged is False
    assert "ReadTimeout" in (livraison.arret or "")
    assert workflow.relectures == [7]


async def test_merge_refusal_is_not_reread(tmp_path: Path) -> None:
    workflow = _MergeQuiLache(_refus_405(), etat="merged")
    svc, _git, _w = _service(tmp_path, "merge", workflow=workflow)

    livraison = await _livrer(svc)

    assert livraison.merged is False
    assert "refusé le merge" in (livraison.arret or "")
    assert workflow.relectures == []
