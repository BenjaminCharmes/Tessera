import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { lireControleTermine } from "../../lib/controle";
import PastilleControle from "./PastilleControle";

describe("PastilleControle", () => {
  it("shows the verdict and opens the report", () => {
    const ouvrir = vi.fn();
    const controle = lireControleTermine({ verdict: "BLOQUANT", rapport: "memory/controles/f1-abc.md", statut: "termine" });
    render(<PastilleControle controle={controle} onOpenFile={ouvrir} />);
    expect(screen.getByText("Contrôle : bloquant")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Rapport" }));
    expect(ouvrir).toHaveBeenCalledWith("memory/controles/f1-abc.md");
  });

  it("reads an unknown verdict as not judged and shows the path without opener", () => {
    const controle = lireControleTermine({ verdict: "PEUT-ETRE", rapport: "memory/controles/f1.md" });
    render(<PastilleControle controle={controle} />);
    expect(screen.getByText("Contrôle non jugé")).toBeInTheDocument();
    expect(screen.getByText("memory/controles/f1.md")).toBeInTheDocument();
  });
});
