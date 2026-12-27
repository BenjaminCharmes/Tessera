/**
 * Verdict du contrôle après file, lu dans l'événement `controle_termine`
 * (ticket-1138, ADR-101). Le verdict vient du backend, lu par schéma : ici on
 * ne fait que le relire, jamais le déduire.
 */
export type VerdictControle = "OK" | "A_RELIRE" | "BLOQUANT" | "NON_JUGE";

/** Champ `controle` de l'état d'un run, posé dès `controle_termine` ; null avant. */
export interface ControleTermine {
  verdict: VerdictControle;
  /** Chemin du rapport dans le projet, sous `memory/controles/`. */
  rapport: string;
  /** `termine`, ou `blocked` quand le controleur a écrit hors de son périmètre. */
  statut: string;
  raison: string;
}

const VERDICTS: readonly VerdictControle[] = ["OK", "A_RELIRE", "BLOQUANT", "NON_JUGE"];

function texte(valeur: unknown): string {
  return typeof valeur === "string" ? valeur : "";
}

/** Relit les données de l'événement ; un verdict inconnu se lit `NON_JUGE`. */
export function lireControleTermine(d: Record<string, unknown>): ControleTermine {
  const brut = d["verdict"];
  const verdict = VERDICTS.find((v) => v === brut) ?? "NON_JUGE";
  return { verdict, rapport: texte(d["rapport"]), statut: texte(d["statut"]), raison: texte(d["raison"]) };
}
