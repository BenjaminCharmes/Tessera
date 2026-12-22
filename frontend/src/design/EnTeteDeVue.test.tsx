import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import EnTeteDeVue from "./EnTeteDeVue";

describe("EnTeteDeVue", () => {
  it("renders its title and its right-hand content inside one header", () => {
    const { container } = render(
      <EnTeteDeVue titre="Projets">
        <button type="button">Créer un projet</button>
      </EnTeteDeVue>,
    );
    const entete = container.querySelector("header");
    expect(entete).not.toBeNull();
    expect(entete).toContainElement(screen.getByText("Projets"));
    expect(entete).toContainElement(
      screen.getByRole("button", { name: "Créer un projet" }),
    );
  });

  it("uses the shared band height and bottom border", () => {
    const { container } = render(<EnTeteDeVue titre="Rituels" />);
    const entete = container.querySelector("header");
    expect(entete).toHaveClass("h-10", "border-b", "border-zinc-800");
  });
});
