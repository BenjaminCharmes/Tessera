import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import LigneDeReglage from "./LigneDeReglage";
import type { Reglage } from "../../lib/apiReglages";

const PLAFOND: Reglage = {
  nom: "run_max_budget_usd",
  libelle: "Plafond d'un run",
  type: "float",
  valeur: 5,
  defaut: 5,
  minimum: 0.5,
  maximum: 50,
  modifie: false,
  effet: "prochain_run",
  runs_ouverts: 0,
};

describe("LigneDeReglage", () => {
  it("names its apply button after the setting it applies", async () => {
    const onEcrire = vi.fn().mockResolvedValue(null);
    render(
      <ul>
        <LigneDeReglage reglage={PLAFOND} onEcrire={onEcrire} onRetirer={vi.fn()} />
      </ul>,
    );

    const bouton = screen.getByRole("button", { name: "Appliquer Plafond d'un run" });
    await userEvent.click(bouton);

    expect(onEcrire).toHaveBeenCalledWith("run_max_budget_usd", 5);
  });
});
