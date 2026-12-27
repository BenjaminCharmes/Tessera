"""A blocking check holds the next queue back at start — ticket-1139, ADR-101."""
from pathlib import Path

import pytest

from tessera.services.pipeline.controle_dependances import refus_de_la_file
from tests.test_porte_controle import declarer, etat


@pytest.mark.parametrize("mode", ["queue", "autonomous"])
def test_a_blocking_check_refuses_a_queue_naming_reason_and_report(tmp_path: Path, mode: str) -> None:
    projet = declarer(tmp_path, "bloque")
    etat(projet, "BLOQUANT")
    refus = refus_de_la_file(projet, mode)
    assert refus is not None
    assert "BLOQUANT" in refus and "memory/controles/file-1-aaaaaaa.md" in refus


def test_a_single_ticket_is_not_held_by_the_queue_gate(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    etat(projet, "BLOQUANT")
    assert refus_de_la_file(projet, "single") is None


def test_an_unjudged_check_leaves_the_queue_free(tmp_path: Path) -> None:
    projet = declarer(tmp_path, "bloque")
    etat(projet, "NON_JUGE")
    assert refus_de_la_file(projet, "queue") is None
