"""Reads the SDK stream until it closes, or shortly after its result (ticket-1145).

Un `ResultMessage` reçu, la réponse est complète : si le CLI tarde à fermer
son flux (un shell enfant resté ouvert, par exemple), on ne l'attend plus que
`cloture_max_s`, au lieu de la garde de silence générale qui jetait la réponse
au bout de vingt minutes. L'arrêt du CLI reste l'affaire de l'appelant.
"""
import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable

from claude_agent_sdk import ResultMessage

from tessera.services.providers.noms import ProviderIndisponible
from tessera.services.providers.silence_bash import SuiviAppelsBash
from tessera.utils.logger import get_logger

_logger = get_logger(__name__)

TraiterMessage = Callable[[object], Awaitable[ResultMessage | None]]


def _borne(
    suivi_bash: SuiviAppelsBash, result: ResultMessage | None, cloture_max_s: float
) -> tuple[float | None, bool]:
    """Returns the wait bound now in force, and whether it is the closing one."""
    if result is not None and cloture_max_s > 0:
        return cloture_max_s, True
    return suivi_bash.borne(), False


async def lire_le_flux(
    gen: AsyncIterator[object],
    *,
    suivi_bash: SuiviAppelsBash,
    cloture_max_s: float,
    model: str,
    traiter: TraiterMessage,
) -> ResultMessage | None:
    """Consumes ``gen`` and returns the last ``ResultMessage`` it carried.

    Avant tout résultat, un silence au-delà de la borne de ``suivi_bash`` lève
    ``ProviderIndisponible`` ; après, l'expiration de ``cloture_max_s`` rend le
    résultat comme si le flux s'était fermé. ``cloture_max_s`` à 0 garde la
    garde de silence jusqu'au bout.
    """
    result: ResultMessage | None = None
    while True:
        borne, cloture = _borne(suivi_bash, result, cloture_max_s)
        try:
            # `asyncio.timeout`, pas `wait_for`, qui avale l'annulation en 3.11 (ticket-518).
            async with asyncio.timeout(borne):
                message = await gen.__anext__()
        except TimeoutError:
            if cloture:
                _logger.warning("cli_sans_cloture", extra={"model": model, "delai_s": borne})
                return result
            _logger.warning("agent_silencieux_arrete", extra={"model": model, "silence_s": borne})
            raise ProviderIndisponible(suivi_bash.message_d_arret()) from None
        except StopAsyncIteration:
            return result
        suivi_bash.observer(message)
        result = await traiter(message) or result
