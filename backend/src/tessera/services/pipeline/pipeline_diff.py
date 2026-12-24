"""Reading the run's diff for the review gates — ticket-1005 (split from `pipeline_production`)."""
from tessera.services.git_workspace import GitWorkspaceError, GitWorkspaceService
from tessera.services.git_workspace.liens import LienNonDeclare
from tessera.utils.logger import get_logger

_logger = get_logger(__name__)


async def lire_le_diff(workspace: GitWorkspaceService) -> str | None:
    """The diff since the branch base; None when unreadable (ticket-1119).

    Un lien non déclaré n'est pas un diff illisible comme les autres : l'erreur
    remonte, le run s'arrête et nomme le lien (`pipeline_lien_refuse`).
    """
    try:
        return await workspace.diff_depuis_base()
    except LienNonDeclare:
        raise
    except GitWorkspaceError as exc:
        _logger.warning("diff_failed", extra={"error": str(exc)})
        return None  # échoue fermé : le tour ne s'approuvera pas (ticket-1119)


async def lire_les_verrous(workspace: object) -> str:
    """The raw lockfile sections of the run diff; empty when unavailable.

    Le diff relu résume les verrous ; le validateur en lit les lignes quand un
    critère cite un verrou (ticket-1126). Une lecture ratée ne bloque rien :
    le validateur juge alors sur le résumé, comme avant.
    """
    lire = getattr(workspace, "diff_des_verrous", None)
    if lire is None:
        return ""
    try:
        return str(await lire())
    except GitWorkspaceError as exc:
        _logger.warning("lock_diff_failed", extra={"error": str(exc)})
        return ""
