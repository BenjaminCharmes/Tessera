import { describe, expect, it } from "vitest";
import { messageLisible } from "./messageLisible";

describe("messageLisible", () => {
  it("asks for the session token on a 401", () => {
    expect(messageLisible('API 401: {"detail":"Unauthorized"}')).toBe(
      "Jeton de session refusé : saisis-le dans le bandeau en haut de la fenêtre.",
    );
  });

  it("names the code of a 5xx and suggests retrying", () => {
    expect(messageLisible("API 500: boom")).toBe(
      "Le backend de Tessera a répondu une erreur (500). Réessaie dans un instant.",
    );
  });

  it("returns the detail text of a 4xx JSON body", () => {
    expect(messageLisible('API 404: {"detail":"X"}')).toBe("X");
  });

  it("keeps a 4xx whose body has no text detail unchanged", () => {
    expect(messageLisible("API 404: Run inconnu")).toBe("API 404: Run inconnu");
    expect(messageLisible('API 422: {"detail":[{"msg":"x"}]}')).toBe(
      'API 422: {"detail":[{"msg":"x"}]}',
    );
  });

  it("says the backend does not answer on Failed to fetch", () => {
    expect(messageLisible("Failed to fetch")).toBe("Le backend de Tessera ne répond pas.");
  });

  it("leaves any other message unchanged", () => {
    expect(messageLisible("rituels.md illisible")).toBe("rituels.md illisible");
  });
});
