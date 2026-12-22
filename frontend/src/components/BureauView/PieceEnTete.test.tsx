import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import { api } from "../../lib/api";
import type { RunActif } from "../../types/api";
import { T0, etatEnCodage } from "./etatsDeTest";
import Piece from "./Piece";

const RUN: RunActif = {
  run_id: "run-1",
  project_id: "ide-core",
  mode: "queue",
  ticket_id: "ticket-001",
  etape: "codage",
  agent: "codeur",
  tour: 1,
  tokens_entree: 0,
  tokens_sortie: 0,
  cout_usd: 0,
  verdict: null,
  demarre_a: "2026-10-23T10:00:00.000Z",
};

beforeEach(() => {
  vi.spyOn(api.services, "list").mockResolvedValue([]);
  vi.spyOn(api.github, "getPrStatuses").mockResolvedValue([]);
});

afterEach(() => {
  vi.restoreAllMocks();
});

describe("Piece header", () => {
  it("keeps the actions group from shrinking and lets the band wrap", () => {
    render(
      <Piece projet="ide-core" etat={etatEnCodage()} maintenant={T0 + 5_000} run={RUN} onOuvrir={vi.fn()} />,
    );

    const fil = screen.getByRole("button", { name: /Ouvrir le fil/ });
    const bande = screen.getByRole("region", { name: "ide-core" }).firstElementChild as HTMLElement;
    let groupe: HTMLElement | null = fil;
    while (groupe && groupe.parentElement !== bande) groupe = groupe.parentElement;

    expect(bande.className).toContain("flex-wrap");
    expect(groupe?.className).toContain("shrink-0");
    expect(fil.closest(".shrink-0")).not.toBeNull();
  });
});
