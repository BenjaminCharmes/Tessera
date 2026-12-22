import type { ReactNode } from "react";
import { BAND } from "./layout";
import RegionTitle from "./RegionTitle";

interface EnTeteDeVueProps {
  /** Le titre de la vue, rendu par `RegionTitle`. */
  titre: ReactNode;
  /** Les commandes posées à droite de la bande. */
  children?: ReactNode;
}

/**
 * La barre du haut commune aux vues principales — ticket-1084.
 *
 * Supervision avait sa bande ; Projets, En cours, Rituels et Chat chacune la
 * leur, ou aucune. Une seule bande : même hauteur (`BAND`), même filet, titre
 * à gauche, commandes à droite.
 */
export default function EnTeteDeVue({ titre, children }: EnTeteDeVueProps) {
  return (
    <header
      className={`${BAND} justify-between gap-3 border-b border-zinc-800 px-3`}
    >
      <RegionTitle>{titre}</RegionTitle>
      {children !== undefined && (
        <div className="flex items-center gap-3">{children}</div>
      )}
    </header>
  );
}
