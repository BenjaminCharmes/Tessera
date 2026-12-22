import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import MarkdownView from "./MarkdownView";

describe("MarkdownView", () => {
  it("centers the content container in the reading pane", () => {
    render(<MarkdownView source={"# Titre"} />);

    const conteneur = screen.getByRole("heading", { name: "Titre" }).closest(".max-w-\\[75ch\\]");
    expect(conteneur).not.toBeNull();
    expect(conteneur).toHaveClass("max-w-[75ch]", "mx-auto");
  });

  it("rend les titres et l'emphase au lieu de leurs marqueurs", () => {
    render(<MarkdownView source={"# Titre\n\nUn **mot** fort."} />);

    expect(screen.getByRole("heading", { name: "Titre" })).toBeInTheDocument();
    expect(screen.getByText("mot").tagName).toBe("STRONG");
    expect(screen.queryByText(/##/)).toBeNull();
  });

  it("rend les listes et le code", () => {
    render(<MarkdownView source={"- un\n- deux\n\n`du code`"} />);

    expect(screen.getAllByRole("listitem")).toHaveLength(2);
    expect(screen.getByText("du code").tagName).toBe("CODE");
  });

  it("makes code blocks reachable by keyboard with an accessible name", () => {
    render(<MarkdownView source={"```\nune ligne de code\n```"} />);

    const bloc = screen.getByLabelText("Bloc de code");
    expect(bloc.tagName).toBe("PRE");
    expect(bloc.tabIndex).toBe(0);
    expect(bloc).toHaveAccessibleName("Bloc de code");
  });

  it("n'execute pas le HTML trouve dans le document", () => {
    // Les tickets et la mémoire sont écrits par des agents. Rendre leur HTML
    // tel quel donnerait à un texte généré le pouvoir d'exécuter du script
    // dans une application qui a accès au système de fichiers (ticket-078).
    const { container } = render(
      <MarkdownView source={'<img src=x onerror="alert(1)">\n\n# Après'} />,
    );

    expect(container.querySelector("img[onerror]")).toBeNull();
    expect(container.querySelector("script")).toBeNull();
    expect(screen.getByRole("heading", { name: "Après" })).toBeInTheDocument();
  });

  it("garde les liens mais leur retire les schemas actifs", () => {
    const { container } = render(
      <MarkdownView source={"[clic](javascript:alert(1))\n\n[ok](https://exemple.fr)"} />,
    );

    const href = container.querySelector('a[href^="javascript"]');
    expect(href).toBeNull();
    expect(container.querySelector('a[href="https://exemple.fr"]')).toBeTruthy();
  });

  it("affiche l'en-tête YAML d'un ticket en fiche, pas en paragraphe (ticket-334)", () => {
    const { container } = render(
      <MarkdownView source={"---\nid: ticket-042\nstatus: done\n---\n\n# ticket-042 — Titre\n"} />,
    );

    const fiche = screen.getByRole("region", { name: "En-tête du fichier" });
    expect(fiche).toHaveTextContent("id");
    expect(fiche).toHaveTextContent("ticket-042");
    expect(fiche).toHaveTextContent("done");
    expect(container.querySelector("hr")).toBeNull();
    expect(screen.queryByText(/id: ticket-042/)).toBeNull();
    expect(screen.getByRole("heading", { name: "ticket-042 — Titre" })).toBeInTheDocument();
  });

  it("garde le dl de la fiche sans role et chaque dt sous un dl", () => {
    const { container } = render(<MarkdownView source={"---\nid: t-1\n---\n\n# T\n"} />);

    const dl = container.querySelector("dl");
    expect(dl).not.toBeNull();
    expect(dl?.hasAttribute("role")).toBe(false);
    container.querySelectorAll("dt").forEach((dt) => {
      expect(dt.closest("dl")).not.toBeNull();
    });
  });

  it("nomme les cases de tâche et les garde désactivées", () => {
    render(<MarkdownView source={"- [ ] a\n- [x] b"} />);

    const cases = screen.getAllByRole("checkbox");
    expect(cases).toHaveLength(2);
    expect(screen.getByRole("checkbox", { name: "À faire" })).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: "Fait" })).toBeDisabled();
  });
});
