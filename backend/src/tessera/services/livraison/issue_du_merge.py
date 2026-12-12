"""Merged, failed, or still in progress: what a queue reads of a PR — ticket-1098.

`CIWatcher.attendre_merge` answers False both for a PR it saw blocked and for
an open PR it does not watch (a phase 1 stopped with its PR open, a PR given
back later, a merge done by hand). The queue skipped the dependents in both
cases. Here the two are told apart: the watcher's own outcome first, then,
only when it knows nothing of the PR, a re-read of the PR on GitHub.

Only an open PR counts as in progress; a closed one, a reading error or an
unknown state fail closed (ADR-039). The wait itself is unbounded: the caller
bounds it and logs the timeout.
"""
import asyncio
from collections.abc import Awaitable, Callable
from typing import Literal, Protocol

from tessera.services.livraison.suivi_des_merges import EtatRelu, lire_etat_pr

#: L'issue d'une PR de file au moment où on la regarde.
IssueMerge = Literal["mergee", "echouee", "en_cours"]

#: Intervalle entre deux relectures d'une PR ouverte que le watcher ne suit pas.
INTERVALLE_RELECTURE_S = 30.0


class _Watcher(Protocol):
    """What is read of `CIWatcher`."""

    async def attendre_merge(
        self,
        project_id: str,
        ticket_id: str,
        pr_number: int | None = None,
        etat_pr: Callable[[int], Awaitable[str]] | None = None,
    ) -> bool: ...


async def issue_du_merge(
    watcher: _Watcher,
    project_id: str,
    ticket_id: str,
    pr_number: int | None,
    etat_pr: Callable[[int], Awaitable[str]] | None,
) -> IssueMerge:
    """Outcome of the PR now; waits on the watcher when it holds the PR.

    The watcher only re-reads the PR when it neither watches it nor has an
    outcome for it: a re-read that never happened means the watcher decided.
    """
    relus: list[EtatRelu] = []

    async def relire(numero: int) -> str:
        etat = await lire_etat_pr(etat_pr, numero)
        relus.append(etat)
        return etat

    if await watcher.attendre_merge(
        project_id, ticket_id, pr_number=pr_number, etat_pr=relire
    ):
        return "mergee"
    return "en_cours" if relus == ["open"] else "echouee"


async def attendre_l_issue(
    watcher: _Watcher,
    project_id: str,
    ticket_id: str,
    pr_number: int | None,
    etat_pr: Callable[[int], Awaitable[str]] | None,
) -> bool:
    """Wait while the PR is in progress; True once merged, False once failed."""
    while True:
        issue = await issue_du_merge(watcher, project_id, ticket_id, pr_number, etat_pr)
        if issue != "en_cours":
            return issue == "mergee"
        await asyncio.sleep(INTERVALLE_RELECTURE_S)
