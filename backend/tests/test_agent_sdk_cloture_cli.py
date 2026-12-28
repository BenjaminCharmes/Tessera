"""Once its result is in, a call no longer waits long for the CLI to close (ticket-1145)."""
import asyncio
import time
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any

import pytest
from claude_agent_sdk import ClaudeAgentOptions, ResultMessage

from tessera.config import settings
from tessera.services.providers import agent_sdk as agent_sdk_module
from tessera.services.providers.agent_sdk import ClaudeAgentSDKProvider
from tessera.services.providers.base import ProviderResult
from tessera.services.providers.lecture_flux import lire_le_flux
from tessera.services.providers.noms import ProviderIndisponible
from tessera.services.providers.silence_bash import SuiviAppelsBash


def _resultat() -> ResultMessage:
    return ResultMessage(
        subtype="success", duration_ms=1, duration_api_ms=1, is_error=False,
        num_turns=1, session_id="s-1145", total_cost_usd=0.42, usage=None, result="ok",
    )


async def _resultat_puis_rien() -> AsyncIterator[Any]:
    # Le CLI a rendu son résultat mais ne ferme jamais son flux.
    yield _resultat()
    await asyncio.sleep(3600)


def _flux(*, avant: float = 0.0, ferme: bool) -> Any:
    async def fake_query(
        *, prompt: str, options: ClaudeAgentOptions, transport: Any
    ) -> AsyncIterator[Any]:
        await asyncio.sleep(avant)
        if ferme:
            yield _resultat()
            return
        async for message in _resultat_puis_rien():
            yield message

    return fake_query


async def _appel(provider: ClaudeAgentSDKProvider) -> ProviderResult:
    return await provider.complete(system="s", user="u", model="m", max_tokens=10, cwd=Path.cwd())


def test_closing_bound_defaults_to_thirty_seconds() -> None:
    assert type(settings).model_fields["cloture_cli_max_s"].default == 30.0


async def test_result_then_open_stream_returns_the_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "cloture_cli_max_s", 0.05)
    monkeypatch.setattr(agent_sdk_module, "query", _flux(ferme=False))
    debut = time.monotonic()
    result = await _appel(ClaudeAgentSDKProvider(silence_max_s=30, bash_silence_max_s=30))
    assert time.monotonic() - debut < 5
    assert result.session_id == "s-1145"
    assert result.cost_usd == 0.42


async def test_stream_closed_after_result_does_not_wait(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "cloture_cli_max_s", 30.0)
    monkeypatch.setattr(agent_sdk_module, "query", _flux(ferme=True))
    debut = time.monotonic()
    result = await _appel(ClaudeAgentSDKProvider(silence_max_s=30, bash_silence_max_s=30))
    assert time.monotonic() - debut < 5
    assert result.session_id == "s-1145"
    assert result.cost_usd == 0.42


async def test_silence_before_result_still_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "cloture_cli_max_s", 30.0)
    monkeypatch.setattr(agent_sdk_module, "query", _flux(avant=5, ferme=True))
    with pytest.raises(ProviderIndisponible, match="agent silencieux"):
        await _appel(ClaudeAgentSDKProvider(silence_max_s=0.05, bash_silence_max_s=0.01))


async def test_zero_keeps_the_silence_guard_after_result(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "cloture_cli_max_s", 0.0)
    monkeypatch.setattr(agent_sdk_module, "query", _flux(ferme=False))
    with pytest.raises(ProviderIndisponible, match="agent silencieux"):
        await _appel(ClaudeAgentSDKProvider(silence_max_s=0.05, bash_silence_max_s=0.01))


async def test_read_stream_returns_result_when_cli_stays_open() -> None:
    async def traiter(message: object) -> ResultMessage | None:
        return message if isinstance(message, ResultMessage) else None

    result = await lire_le_flux(
        _resultat_puis_rien(), suivi_bash=SuiviAppelsBash(30, 30),
        cloture_max_s=0.05, model="m", traiter=traiter,
    )
    assert result is not None
    assert result.session_id == "s-1145"
