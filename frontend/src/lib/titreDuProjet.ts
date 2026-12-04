/** Les séparateurs du nom, dans l'ordre : le point médian depuis le ticket-1080, le tiret pour un nom ancien. */
const SEPARATEURS = [" · ", " — "] as const;

/**
 * « Kadoomi · listes d'envies » → le nom, puis ce qu'il fait ; sans séparateur,
 * le nom seul (ticket-735, ticket-1088).
 */
export function titreEtSousTitre(nom: string): { titre: string; sousTitre: string | null } {
  for (const sep of SEPARATEURS) {
    const i = nom.indexOf(sep);
    if (i >= 0) return { titre: nom.slice(0, i), sousTitre: nom.slice(i + sep.length) };
  }
  return { titre: nom, sousTitre: null };
}
