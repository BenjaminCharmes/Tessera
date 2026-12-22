import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import RituelsView from ".";
import { useRituels } from "../../hooks/useRituels";
import type { UseRituelsResult } from "../../hooks/useRituels";
import type { Rituel } from "../../lib/apiRituels";
import type { Project } from "../../types/api";

function rituel(surcharge: Partial<Rituel>): Rituel {
  return {
    id: "r1",
    titre: "Point revenus",
    rythme: { type: "hebdo", jour: "lundi", heure: "18:30:00" },
    duree_min: 30,
    phrase: "point revenus",
    detail: "Chiffres de la semaine.",
    projets: [],
    statut: "en_retard",
    derniere: "2026-11-09T18:30:00",
    prochaine: "2026-11-16T18:30:00",
    depasse: false,
    fait_le: null,
    reporte_jusqua: null,
    ...surcharge,
  };
}

function etat(rituels: Rituel[], erreur: string | null = null): UseRituelsResult {
  return {
    rituels,
    interruptions: [],
    enRetard: rituels.filter((r) => r.statut === "en_retard").length,
    erreur,
    fait: vi.fn().mockResolvedValue(undefined),
    reporter: vi.fn().mockResolvedValue(undefined),
    relire: vi.fn().mockResolvedValue(undefined),
  };
}

describe("RituelsView", () => {
  it("ranges a late ritual under « À faire » and an upcoming one under « À venir »", () => {
    const rituels = etat([
      rituel({ id: "a", titre: "Retard" }),
      rituel({ id: "b", titre: "Demain", statut: "a_venir" }),
    ]);
    render(<RituelsView rituels={rituels} projets={[]} />);
    const aFaire = screen.getByRole("region", { name: "À faire" });
    const aVenir = screen.getByRole("region", { name: "À venir" });
    expect(within(aFaire).getByText("Retard")).toBeInTheDocument();
    expect(within(aFaire).queryByText("Demain")).toBeNull();
    expect(within(aVenir).getByText("Demain")).toBeInTheDocument();
  });

  it("shows the error of the answer at the top", () => {
    render(<RituelsView rituels={etat([], "rituels.md illisible")} projets={[]} />);
    expect(screen.getByRole("alert")).toHaveTextContent("rituels.md illisible");
  });

  it("offers a retry that calls relire and hides « Rien en retard. » on error", async () => {
    const rituels = etat([], "API 500: boom");
    render(<RituelsView rituels={rituels} projets={[]} />);

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Le backend de Tessera a répondu une erreur (500). Réessaie dans un instant.",
    );
    expect(screen.queryByText("Rien en retard.")).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Réessayer" }));
    expect(rituels.relire).toHaveBeenCalledTimes(1);
  });

  it("says nothing is late when the list is empty without error", () => {
    render(<RituelsView rituels={etat([])} projets={[]} />);
    expect(screen.getByText("Rien en retard.")).toBeInTheDocument();
  });

  it("calls fait with the ritual id on « Fait »", async () => {
    const rituels = etat([rituel({ id: "abc" })]);
    render(<RituelsView rituels={rituels} projets={[]} />);
    await userEvent.click(screen.getByRole("button", { name: "Fait" }));
    expect(rituels.fait).toHaveBeenCalledWith("abc");
  });

  it("writes the phrase to the clipboard on « Copier »", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    // userEvent.setup installe son propre presse-papiers : on le surveille après coup.
    vi.spyOn(navigator.clipboard, "writeText").mockImplementation(writeText);
    render(<RituelsView rituels={etat([rituel({ phrase: "ouvrir Vigie" })])} projets={[]} />);
    await user.click(screen.getByRole("button", { name: "Copier" }));
    expect(writeText).toHaveBeenCalledWith("ouvrir Vigie");
  });

  it("opens the project of an entry of `projets`", async () => {
    const projet = { id: "vigie", name: "Vigie" } as Project;
    const onOpenProject = vi.fn();
    render(
      <RituelsView
        rituels={etat([rituel({ projets: ["vigie"] })])}
        projets={[projet]}
        onOpenProject={onOpenProject}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Ouvrir Vigie" }));
    expect(onOpenProject).toHaveBeenCalledWith(projet);
  });

  it("says the state stays on this PC when the sync is local, and nothing for github", () => {
    const { rerender } = render(
      <RituelsView rituels={{ ...etat([]), synchro: "locale" }} projets={[]} />,
    );
    expect(screen.getByText(/sur ce PC seulement/)).toBeInTheDocument();
    rerender(<RituelsView rituels={{ ...etat([]), synchro: "github" }} projets={[]} />);
    expect(screen.queryByText(/sur ce PC seulement/)).toBeNull();
  });

  it("says how late a ritual is, rounded down to the hour", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-11-10T03:42:00"));
    render(<RituelsView rituels={etat([rituel({})])} projets={[]} />);
    vi.useRealTimers();
    expect(screen.getByText(/en retard de 9 h/)).toBeInTheDocument();
  });

  it("names the interruption that covers the due date", () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date("2026-11-10T03:42:00"));
    const liste = etat([rituel({})]);
    liste.interruptions = [{ debut: "2026-11-09T18:00:00", fin: "2026-11-10T02:15:00" }];
    render(<RituelsView rituels={liste} projets={[]} />);
    vi.useRealTimers();
    expect(screen.getByText(/Tessera n'a pas tourné du .+ au /)).toBeInTheDocument();
  });

  it("does not name an interruption when none covers the due date", () => {
    render(<RituelsView rituels={etat([rituel({})])} projets={[]} />);
    expect(screen.queryByText(/Tessera n'a pas tourné/)).toBeNull();
  });

  it("shows an overdue ritual in red", () => {
    render(<RituelsView rituels={etat([rituel({ depasse: true })])} projets={[]} />);
    expect(screen.getByText(/Dépassé/).className).toMatch(/text-red-/);
  });
});

describe("useRituels", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  function Sonde() {
    const r = useRituels();
    return (
      <>
        <span data-testid="retard">{r.enRetard}</span>
        <button onClick={() => void r.fait("abc")}>fait</button>
      </>
    );
  }

  it("posts to /fait then reads the list again", async () => {
    const appels: string[] = [];
    const liste = { rituels: [rituel({ id: "abc" })], erreur: null, synchro: "github" };
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        if (!url.endsWith("/rituels/interruptions")) appels.push(`${init?.method ?? "GET"} ${url.slice(url.indexOf("/api/v1"))}`);
        if (init?.method === "POST") return new Response(null, { status: 204 });
        if (url.endsWith("/rituels/interruptions")) {
          return new Response(JSON.stringify({ interruptions: [] }), { status: 200 });
        }
        return new Response(JSON.stringify(liste), { status: 200 });
      }),
    );
    render(<Sonde />);
    await waitFor(() => expect(screen.getByTestId("retard")).toHaveTextContent("1"));
    await userEvent.click(screen.getByText("fait"));
    await waitFor(() => expect(appels).toHaveLength(3));
    expect(appels).toEqual([
      "GET /api/v1/rituels",
      "POST /api/v1/rituels/abc/fait",
      "GET /api/v1/rituels",
    ]);
    vi.unstubAllGlobals();
  });
});
