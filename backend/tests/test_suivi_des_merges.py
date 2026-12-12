"""Re-reading a PR tells an open PR from a closed one and from an error — ticket-1098."""
from collections.abc import Awaitable, Callable

from tessera.services.livraison.issue_du_merge import issue_du_merge
from tessera.services.livraison.suivi_des_merges import lire_etat_pr, pr_mergee


def _lecteur(valeur: str) -> Callable[[int], Awaitable[str]]:
    async def lire(pr_number: int) -> str:
        return valeur

    return lire


async def _en_panne(pr_number: int) -> str:
    raise RuntimeError("API indisponible")


async def test_an_open_pr_reads_open() -> None:
    assert await lire_etat_pr(_lecteur("open"), 14) == "open"


async def test_a_closed_pr_reads_closed_not_open() -> None:
    assert await lire_etat_pr(_lecteur("closed"), 14) == "closed"


async def test_a_reading_error_reads_illisible_not_open() -> None:
    assert await lire_etat_pr(_en_panne, 14) == "illisible"


async def test_no_reader_or_unknown_state_reads_illisible() -> None:
    assert await lire_etat_pr(None, 14) == "illisible"
    assert await lire_etat_pr(_lecteur("unknown"), 14) == "illisible"


async def test_pr_mergee_counts_only_merged() -> None:
    assert await pr_mergee(_lecteur("merged"), 14) is True
    assert await pr_mergee(_lecteur("open"), 14) is False
    assert await pr_mergee(_en_panne, 14) is False


class _Watcher:
    """Double of `CIWatcher.attendre_merge`: re-reads the PR only when told to."""

    def __init__(self, resultat: bool, relit: bool) -> None:
        self._resultat = resultat
        self._relit = relit

    async def attendre_merge(
        self,
        project_id: str,
        ticket_id: str,
        pr_number: int | None = None,
        etat_pr: Callable[[int], Awaitable[str]] | None = None,
    ) -> bool:
        if self._relit and etat_pr is not None and pr_number is not None:
            return await etat_pr(pr_number) == "merged"
        return self._resultat


async def test_issue_is_in_progress_for_an_open_pr_the_watcher_does_not_hold() -> None:
    issue = await issue_du_merge(_Watcher(False, relit=True), "p", "t", 14, _lecteur("open"))
    assert issue == "en_cours"


async def test_issue_fails_for_a_closed_or_unreadable_pr() -> None:
    watcher = _Watcher(False, relit=True)
    assert await issue_du_merge(watcher, "p", "t", 14, _lecteur("closed")) == "echouee"
    assert await issue_du_merge(watcher, "p", "t", 14, _en_panne) == "echouee"


async def test_issue_fails_when_the_watcher_itself_concluded_not_merged() -> None:
    # Le watcher a bloqué la PR, restée ouverte : il n'a rien relu, c'est un échec.
    issue = await issue_du_merge(_Watcher(False, relit=False), "p", "t", 14, _lecteur("open"))
    assert issue == "echouee"


async def test_issue_is_merged_when_the_watcher_says_so() -> None:
    issue = await issue_du_merge(_Watcher(True, relit=False), "p", "t", 14, _lecteur("open"))
    assert issue == "mergee"
