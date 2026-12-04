import { describe, it, expect, beforeAll, beforeEach } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import BottomPanel from "./index";
import type { OrchestratorEvent } from "../../types/api";

const CLE_JOURNAL = "tessera.ui.journal-deplie";

beforeAll(() => {
  window.HTMLElement.prototype.scrollIntoView = () => {};
});

// Les tests de formatage lisent le journal complet : on le déplie d'office.
// Le comportement replié a son propre bloc plus bas, qui repart d'un stockage vide.
beforeEach(() => {
  window.localStorage.setItem(CLE_JOURNAL, "true");
});

function makeEvent(
  type: OrchestratorEvent["type"],
  data: Record<string, unknown> = {},
  extra: Partial<OrchestratorEvent> = {},
): OrchestratorEvent {
  return {
    type,
    timestamp: "2026-07-13T10:00:00Z",
    data,
    ...extra,
  } as OrchestratorEvent;
}

describe("BottomPanel", () => {
  it("is a named region", () => {
    render(<BottomPanel events={[]} />);
    expect(
      screen.getByRole("region", { name: "Journal du pipeline" }),
    ).toBeInTheDocument();
  });

  it("renders empty state when no events", () => {
    render(<BottomPanel events={[]} />);
    expect(screen.getByText(/en attente/i)).toBeTruthy();
  });

  it("reads the empty state without any em dash, expanded or collapsed", () => {
    const { unmount } = render(<BottomPanel events={[]} />);
    expect(screen.getByText("En attente d'un pipeline")).toBeInTheDocument();
    unmount();
    window.localStorage.setItem(CLE_JOURNAL, "false");
    render(<BottomPanel events={[]} projetLabel="Tessera" />);
    expect(screen.getByText("En attente d'un pipeline")).toBeInTheDocument();
    expect(screen.getByText("Journal · Tessera")).toBeInTheDocument();
    expect(document.body.textContent).not.toContain("—");
  });

  it("renders ticket_status_changed event", () => {
    const ev = makeEvent(
      "ticket_status_changed",
      { status: "in-progress" },
      {
        ticket_id: "ticket-001",
      },
    );
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/ticket-001/)).toBeTruthy();
    expect(screen.getByText(/in-progress/)).toBeTruthy();
  });

  it("renders agent_started event", () => {
    const ev = makeEvent("agent_started", { round: 2 }, { agent: "codeur" });
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/codeur/)).toBeTruthy();
    expect(screen.getByText(/tour 2/)).toBeTruthy();
  });

  it("renders agent_done event", () => {
    const ev = makeEvent("agent_done", {}, { agent: "reviewer" });
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/reviewer.*terminé/)).toBeTruthy();
  });

  it("renders pipeline_done approved", () => {
    const ev = makeEvent("pipeline_done", {
      approved: true,
      final_status: "done",
    });
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/APPROVED/)).toBeTruthy();
    expect(screen.getByText(/done/)).toBeTruthy();
  });

  it("renders pipeline_done changes requested", () => {
    const ev = makeEvent("pipeline_done", {
      approved: false,
      final_status: "todo",
    });
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/CHANGES_REQUESTED/)).toBeTruthy();
  });

  it("montre la raison d'un refus, pas « unknown »", () => {
    // Panne vecue le 2026-09-17 : le backend emettait
    // `reason="dirty_working_tree"`, le formateur lisait `message`, et
    // l'utilisateur a vu « Erreur: unknown » pendant dix minutes alors que la
    // raison exacte etait dans l'evenement.
    const ev = makeEvent("error", { reason: "dirty_working_tree" });
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/arbre de travail/i)).toBeTruthy();
  });

  it("affiche les chemins des fichiers qui bloquent un arbre sale (ticket-323)", () => {
    const ev = makeEvent("error", {
      reason: "dirty_working_tree",
      fichiers: ["agents.json", "memory/pipeline-log.md"],
    });
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/agents\.json/)).toBeTruthy();
    expect(screen.getByText(/memory\/pipeline-log\.md/)).toBeTruthy();
  });

  it("montre une raison inconnue telle quelle plutot que de l'effacer", () => {
    const ev = makeEvent("error", { reason: "quelque_chose_de_nouveau" });
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/quelque_chose_de_nouveau/)).toBeTruthy();
  });

  it("renders error event", () => {
    const ev = makeEvent("error", { message: "Something went wrong" });
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/Something went wrong/)).toBeTruthy();
  });

  it("filters out unknown event types", () => {
    // Unknown types return null from eventToLine and should not render a line
    const ev = makeEvent("unknown_type" as OrchestratorEvent["type"], {});
    render(<BottomPanel events={[ev]} />);
    // Should show empty state since no lines rendered
    expect(screen.getByText(/en attente/i)).toBeTruthy();
  });

  it("affiche documentation_failed avec la cause dans le journal", () => {
    const ev = makeEvent("documentation_failed", {
      error: "Ollama absent — délai dépassé",
    });
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/Documentation.*échec/i)).toBeTruthy();
    expect(screen.getByText(/Ollama absent/)).toBeTruthy();
  });

  it("renders multiple events in order", () => {
    const events = [
      makeEvent("agent_started", { round: 1 }, { agent: "codeur" }),
      makeEvent("agent_done", {}, { agent: "codeur" }),
    ];
    render(<BottomPanel events={events} />);
    expect(screen.getByText(/codeur.*démarré/)).toBeTruthy();
    expect(screen.getByText(/codeur.*terminé/)).toBeTruthy();
  });

  it("handles agent_started with missing agent and round", () => {
    const ev = makeEvent("agent_started", {});
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/\?.*démarré.*tour \?/)).toBeTruthy();
  });
});

describe("BottomPanel — étapes du pipeline (ticket-256)", () => {
  it("affiche security_audit_started", () => {
    render(<BottomPanel events={[makeEvent("security_audit_started")]} />);
    expect(screen.getByText(/Audit sécurité : démarré/)).toBeTruthy();
  });

  it("affiche security_audit_done avec le verdict", () => {
    render(<BottomPanel events={[makeEvent("security_audit_done", { verdict: "BLOCK" })]} />);
    expect(screen.getByText(/Audit sécurité : BLOCK/)).toBeTruthy();
  });

  it("affiche security_audit_done sans verdict connu", () => {
    render(<BottomPanel events={[makeEvent("security_audit_done", {})]} />);
    expect(screen.getByText(/Audit sécurité : inconnu/)).toBeTruthy();
  });

  it("affiche validation_started", () => {
    render(<BottomPanel events={[makeEvent("validation_started")]} />);
    expect(screen.getByText(/Validation : démarrée/)).toBeTruthy();
  });

  it("affiche validation_done approuvée", () => {
    render(<BottomPanel events={[makeEvent("validation_done", { approved: true })]} />);
    expect(screen.getByText(/Validation : approuvée/)).toBeTruthy();
  });

  it("affiche validation_done refusée", () => {
    render(<BottomPanel events={[makeEvent("validation_done", { approved: false })]} />);
    expect(screen.getByText(/Validation : refusée/)).toBeTruthy();
  });

  it("affiche documentation_started", () => {
    render(<BottomPanel events={[makeEvent("documentation_started")]} />);
    expect(screen.getByText(/Documentation : démarrée/)).toBeTruthy();
  });

  it("affiche doc_updated", () => {
    render(<BottomPanel events={[makeEvent("doc_updated")]} />);
    expect(screen.getByText(/Documentation mise à jour/)).toBeTruthy();
  });

  it("affiche livraison_started", () => {
    render(<BottomPanel events={[makeEvent("livraison_started")]} />);
    expect(screen.getByText(/Livraison : démarrée/)).toBeTruthy();
  });
});

describe("BottomPanel — test_result et validation_done (ticket-279)", () => {
  it("affiche une ligne rouge pour test_result echoue", () => {
    render(<BottomPanel events={[makeEvent("test_result", { passed: false })]} />);
    expect(screen.getByText(/rouges, retour au codeur/)).toBeTruthy();
  });

  it("affiche une ligne verte pour test_result reussi", () => {
    render(<BottomPanel events={[makeEvent("test_result", { passed: true })]} />);
    expect(screen.getByText(/Tests : verts/)).toBeTruthy();
  });

  it("affiche 'approuvée' pour validation_done sans approved mais verdict APPROVED", () => {
    // Backends plus anciens n'émettent que `verdict`, pas `approved` (ticket-279).
    render(
      <BottomPanel
        events={[makeEvent("validation_done", { verdict: "APPROVED" })]}
      />,
    );
    expect(screen.getByText(/Validation : approuvée/)).toBeTruthy();
  });

  it("affiche 'refusée' pour validation_done sans approved mais verdict CHANGES_REQUESTED", () => {
    render(
      <BottomPanel
        events={[makeEvent("validation_done", { verdict: "CHANGES_REQUESTED" })]}
      />,
    );
    expect(screen.getByText(/Validation : refusée/)).toBeTruthy();
  });
});

describe("BottomPanel — suivi d'un autre projet (ticket-283)", () => {
  it("affiche le projet dans le titre quand projetLabel est fourni", () => {
    render(<BottomPanel events={[]} projetLabel="mon-projet" />);
    expect(screen.getByText(/Journal.*mon-projet/)).toBeTruthy();
  });

  it("n'affiche pas de suffixe sans projetLabel", () => {
    render(<BottomPanel events={[]} />);
    // Le titre ne comporte pas de tiret ni de nom de projet
    expect(screen.getByText("Journal")).toBeTruthy();
  });
});

describe("BottomPanel — journal repliable (ticket-440)", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  const deuxEvenements = [
    makeEvent("agent_started", { round: 1 }, { agent: "codeur" }),
    makeEvent("agent_done", {}, { agent: "reviewer" }),
  ];

  it("est replié par défaut et montre le dernier événement", () => {
    render(<BottomPanel events={deuxEvenements} />);
    const bouton = screen.getByRole("button", { expanded: false });
    expect(bouton.getAttribute("aria-expanded")).toBe("false");
    expect(screen.getByText(/reviewer.*terminé/)).toBeTruthy();
    expect(screen.queryByText(/codeur.*démarré/)).toBeNull();
    expect(screen.getByText(/Déplier/)).toBeTruthy();
  });

  it("dit qu'il attend un pipeline quand il est vide et replié", () => {
    render(<BottomPanel events={[]} />);
    expect(screen.getByText(/en attente/i)).toBeTruthy();
  });

  it("se déplie au clic sur la barre, puis se replie", () => {
    render(<BottomPanel events={deuxEvenements} />);
    const bouton = screen.getByRole("button");
    fireEvent.click(bouton);
    expect(bouton.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText(/codeur.*démarré/)).toBeTruthy();
    expect(screen.getByText(/Réduire/)).toBeTruthy();
    fireEvent.click(bouton);
    expect(bouton.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByText(/codeur.*démarré/)).toBeNull();
  });

  it("mémorise l'état dans le stockage local", () => {
    render(<BottomPanel events={[]} />);
    fireEvent.click(screen.getByRole("button"));
    expect(window.localStorage.getItem(CLE_JOURNAL)).toBe("true");
  });

  it("relit l'état déplié depuis le stockage local", () => {
    window.localStorage.setItem(CLE_JOURNAL, "true");
    render(<BottomPanel events={deuxEvenements} />);
    expect(screen.getByRole("button").getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText(/codeur.*démarré/)).toBeTruthy();
  });

  it("retombe sur replié quand la valeur mémorisée est illisible", () => {
    window.localStorage.setItem(CLE_JOURNAL, "{pas du json");
    render(<BottomPanel events={[]} />);
    expect(screen.getByRole("button").getAttribute("aria-expanded")).toBe("false");
  });

  it("montre une pastille quand un run est en cours", () => {
    render(<BottomPanel events={[makeEvent("agent_started", { round: 1 }, { agent: "codeur" })]} />);
    expect(screen.getByRole("img", { name: "Run en cours" })).toBeTruthy();
  });

  it("n'affiche pas de pastille une fois le pipeline terminé", () => {
    render(
      <BottomPanel
        events={[makeEvent("pipeline_done", { approved: true, final_status: "done" })]}
      />,
    );
    expect(screen.queryByRole("img", { name: "Run en cours" })).toBeNull();
  });
});

describe("BottomPanel — repli quand rien ne tourne (ticket-738)", () => {
  const enCours = [makeEvent("agent_started", { round: 1 }, { agent: "codeur" })];
  const ticketFini = [
    ...enCours,
    makeEvent("pipeline_done", { approved: true, final_status: "done" }),
  ];
  const termine = [...ticketFini, makeEvent("run_closed", { approved: true })];

  it("reste déplié entre deux tickets d'une file", () => {
    const { rerender } = render(<BottomPanel events={enCours} />);
    rerender(<BottomPanel events={ticketFini} />);
    expect(screen.getByRole("button").getAttribute("aria-expanded")).toBe("true");
  });

  beforeEach(() => {
    window.localStorage.setItem(CLE_JOURNAL, "true");
  });

  it("se replie quand le run se termine, et le mémorise", () => {
    const { rerender } = render(<BottomPanel events={enCours} />);
    expect(screen.getByRole("button").getAttribute("aria-expanded")).toBe("true");
    rerender(<BottomPanel events={termine} />);
    expect(screen.getByRole("button").getAttribute("aria-expanded")).toBe("false");
    expect(screen.getByText(/Pipeline terminé/)).toBeTruthy();
    expect(window.localStorage.getItem(CLE_JOURNAL)).toBe("false");
  });

  it("reste déplié tant que le run tourne", () => {
    const { rerender } = render(<BottomPanel events={enCours} />);
    rerender(
      <BottomPanel
        events={[...enCours, makeEvent("agent_done", {}, { agent: "codeur" })]}
      />,
    );
    expect(screen.getByRole("button").getAttribute("aria-expanded")).toBe("true");
  });

  it("se laisse déplier à la main une fois le run terminé", () => {
    const { rerender } = render(<BottomPanel events={enCours} />);
    rerender(<BottomPanel events={termine} />);
    fireEvent.click(screen.getByRole("button"));
    rerender(<BottomPanel events={[...termine]} />);
    expect(screen.getByRole("button").getAttribute("aria-expanded")).toBe("true");
  });
});

describe("BottomPanel — la livraison (ticket-083)", () => {
  it("dit jusqu'où le travail est allé", () => {
    const ev = makeEvent(
      "livraison_done",
      { etapes: ["rebase sur develop", "PR #7 ouverte"], pr_number: 7, merged: true },
      { ticket_id: "ticket-001" },
    );
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/PR #7 mergée/)).toBeTruthy();
  });

  it("dit pourquoi il s'est arrêté là", () => {
    // Un arrêt silencieux se lit comme une panne. La raison est la moitié
    // utile de l'information.
    const ev = makeEvent(
      "livraison_done",
      {
        etapes: [],
        merged: false,
        arret: "Conflit avec develop sur : src/app.py",
        conflits: ["src/app.py"],
      },
      { ticket_id: "ticket-001" },
    );
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/Conflit avec develop sur : src\/app\.py/)).toBeTruthy();
  });

  it("annonce une PR ouverte sans merge", () => {
    const ev = makeEvent(
      "livraison_done",
      { etapes: [], pr_number: 12, merged: false },
      { ticket_id: "ticket-001" },
    );
    render(<BottomPanel events={[ev]} />);
    expect(screen.getByText(/PR #12 ouverte/)).toBeTruthy();
  });
});
