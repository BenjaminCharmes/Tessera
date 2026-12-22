/**
 * Les destinations de la barre de navigation.
 *
 * Extrait d'`index.tsx` pour que `NavRail` puisse s'y référer sans importer
 * la sidebar complète — et donc sans tirer tout l'arbre des panneaux dans le
 * test de la barre.
 */
export const PANNEAUX = [
  "projects",
  "running",
  "tickets",
  "files",
  "history",
  "agents",
  "usage",
  "supervision",
  "rituels",
  "chat",
] as const;

export type SidebarPanel = (typeof PANNEAUX)[number];

/** Le libellé de chaque destination : rail, `h1` de la vue et titre d'onglet. */
export const LIBELLE_DU_PANNEAU: Record<SidebarPanel, string> = {
  projects: "Projets",
  running: "En cours",
  supervision: "Supervision",
  rituels: "Rituels",
  tickets: "Tickets",
  files: "Fichiers",
  history: "Historique",
  agents: "Agents",
  usage: "Statistiques",
  chat: "Chat",
};

/**
 * Ce qui, dans la supervision, merite d'etre vu avant le reste — ticket-129.
 *
 * `null` est le cas nominal : des runs tournent, et c'est tout. ADR-026 :
 * l'ambre pour une attente, le rouge pour un echec, le bleu pour l'activite.
 */
export type AlerteDeSupervision = "attente" | "bloque" | null;
