/**
 * Turns the raw message of `send` (`API <code>: <body>`) or of `fetch` into a
 * sentence a reader can act on (ticket-1085). Any other message is returned
 * unchanged.
 */
const FORME_API = /^API (\d{3}): ?([\s\S]*)$/;

const JETON_REFUSE =
  "Jeton de session refusé : saisis-le dans le bandeau en haut de la fenêtre.";
const BACKEND_MUET = "Le backend de Tessera ne répond pas.";

/** Le `detail` texte d'un corps FastAPI, ou null s'il n'y en a pas. */
function detailTexte(corps: string): string | null {
  try {
    const lu: unknown = JSON.parse(corps);
    if (typeof lu === "object" && lu !== null && "detail" in lu) {
      const detail: unknown = (lu as { detail: unknown }).detail;
      return typeof detail === "string" && detail.trim() !== "" ? detail : null;
    }
  } catch {
    // corps non JSON : le message reste tel quel
  }
  return null;
}

export function messageLisible(message: string): string {
  if (message.trim() === "Failed to fetch") return BACKEND_MUET;
  const forme = FORME_API.exec(message);
  if (forme === null) return message;
  const code = Number(forme[1]);
  if (code === 401) return JETON_REFUSE;
  if (code >= 500) {
    return `Le backend de Tessera a répondu une erreur (${code}). Réessaie dans un instant.`;
  }
  if (code >= 400) return detailTexte(forme[2]) ?? message;
  return message;
}
