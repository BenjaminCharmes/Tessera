import type { ReactElement } from "react";
import {
  LIBELLE_DU_PANNEAU,
  type AlerteDeSupervision,
  type SidebarPanel,
} from "./panels";
import Pastille from "./Pastille";
import Cloche from "./Cloche";
import BoutonReglages from "./BoutonReglages";
import type { DonneesDeLaCloche } from "../../hooks/useNotificationsSysteme";
import type { ReglageDesNotifications } from "./ReglageNotifications";
import { BAND } from "../../design/layout";
import {
  IconActivity,
  IconChart,
  IconChat,
  IconClock,
  IconFolder,
  IconHistory,
  IconLayers,
  IconList,
  IconRadar,
  IconRobot,
} from "../../design/icons";

/**
 * Barre de navigation principale du cockpit (ticket-065).
 *
 * Elle remplace une barre de cinq glyphes empruntés à cinq familles
 * différentes — dont le sens n'apparaissait qu'au survol. Deux décisions en
 * découlent :
 *
 * - **un seul jeu d'icônes**, celui de `design/icons.tsx` (ticket-251 les y a
 *   ramenées : elles étaient tracées ici sur une grille locale identique) ;
 * - **un libellé visible** sous chaque icône. Une infobulle se mérite au
 *   survol ; un libellé se lit tout de suite.
 */
interface NavRailProps {
  activePanel: SidebarPanel;
  onChangePanel: (panel: SidebarPanel) => void;
  /**
   * Combien de **runs** tournent, tous projets confondus — pas combien
   * d'agents (ticket-129). Un pipeline Tessera est séquentiel : il n'y a
   * jamais deux agents simultanés dans un même run, et annoncer « 12 agents »
   * serait faux.
   */
  runsActifs?: number;
  /** Combien d'apps de projet tournent sur la machine (ticket-417). */
  appsEnCours?: number;
  /** Combien de rituels sont en retard : pastille ambre, absente à zéro (ticket-903). */
  rituelsEnRetard?: number;
  /** Ce qui mérite d'être vu avant le reste, quand c'est le cas. */
  alerte?: AlerteDeSupervision;
  /** Le réglage global des notifications système, en tête des réglages de la cloche (ticket-779). */
  notifications?: ReglageDesNotifications;
  /** L'historique du jour et les réglages par type, derrière la cloche (ticket-554). */
  cloche?: DonneesDeLaCloche;
}

interface Destination {
  panel: SidebarPanel;
  label: string;
  icon: ReactElement;
}

interface Groupe {
  titre: string;
  destinations: Destination[];
}

/**
 * Trois groupes, par usage (ticket-426) : ce qui pilote tous les projets, ce
 * qui concerne le projet actif, les outils.
 */
const GROUPES: Groupe[] = [
  {
    titre: "Pilotage",
    destinations: [
      { panel: "projects", label: LIBELLE_DU_PANNEAU["projects"], icon: <IconLayers size={20} /> },
      {
        panel: "running",
        label: LIBELLE_DU_PANNEAU["running"],
        icon: <IconActivity size={20} />,
      },
      {
        panel: "supervision",
        label: LIBELLE_DU_PANNEAU["supervision"],
        icon: <IconRadar size={20} />,
      },
      { panel: "rituels", label: LIBELLE_DU_PANNEAU["rituels"], icon: <IconClock size={20} /> },
    ],
  },
  {
    titre: "Projet",
    destinations: [
      { panel: "tickets", label: LIBELLE_DU_PANNEAU["tickets"], icon: <IconList size={20} /> },
      { panel: "files", label: LIBELLE_DU_PANNEAU["files"], icon: <IconFolder size={20} /> },
      {
        panel: "history",
        label: LIBELLE_DU_PANNEAU["history"],
        icon: <IconHistory size={20} />,
      },
    ],
  },
  {
    titre: "Outils",
    destinations: [
      { panel: "agents", label: LIBELLE_DU_PANNEAU["agents"], icon: <IconRobot size={20} /> },
      { panel: "usage", label: LIBELLE_DU_PANNEAU["usage"], icon: <IconChart size={20} /> },
      { panel: "chat", label: LIBELLE_DU_PANNEAU["chat"], icon: <IconChat size={20} /> },
    ],
  },
];

export default function NavRail({
  activePanel,
  onChangePanel,
  runsActifs = 0,
  appsEnCours = 0,
  rituelsEnRetard = 0,
  alerte = null,
  notifications,
  cloche,
}: NavRailProps) {
  return (
    <header className="flex h-full flex-col bg-zinc-900">
      <nav
        role="tablist"
        aria-orientation="vertical"
        aria-label="Navigation principale"
        className="flex min-h-0 flex-1 flex-col items-stretch px-1.5 pt-2"
      >
        {/*
          Zone d'identité — ticket-101.
          ADR-026 : l'accent d'identité est une barre, jamais la couleur d'un
          mot. Le violet porte la marque (SVG), le nom se rend en neutre (zinc).
        */}
        <div
          className={`${BAND} mb-1 flex-col justify-center gap-0.5 border-b border-zinc-800`}
        >
          {/*
            La marque vient du favicon plutôt que d'un SVG recopié ici : deux
            dessins d'une même marque finissent toujours par diverger, et c'est
            celui qu'on ne regarde pas qui dérive.
          */}
          <img src="/favicon.svg" width={18} height={18} alt="" aria-hidden />
          <span className="text-micro leading-none text-zinc-400">Tessera</span>
        </div>
        {GROUPES.map(({ titre, destinations }, index) => (
          <div
            key={titre}
            className={
              index === 0 ? "" : "mt-2 border-t border-zinc-800 pt-2"
            }
          >
            <p className="px-1 pb-1 text-center text-micro uppercase leading-none tracking-wider text-zinc-500">
              {titre}
            </p>
            <ul aria-label={titre} className="flex flex-col gap-0.5">
              {destinations.map(({ panel, label, icon }) => {
                const actif = activePanel === panel;
                return (
                  <li key={panel} className="flex flex-col">
                    <button
                      type="button"
                      role="tab"
                      aria-selected={actif}
                      aria-current={actif ? "page" : undefined}
                      onClick={() => onChangePanel(panel)}
                      className={`relative flex flex-col items-center gap-1 rounded-lg px-1 py-2 transition-colors ${
                        actif
                          ? "bg-violet-500/15 text-zinc-50"
                          : "text-zinc-400 hover:bg-zinc-800/70 hover:text-zinc-100"
                      }`}
                    >
                      {/* La barre d'identité de l'élément actif, comme devant un titre de région. */}
                      {actif ? (
                        <span aria-hidden="true" className="absolute inset-y-2 left-0 w-0.5 rounded-full bg-violet-400" />
                      ) : null}
                      {panel === "supervision" ? (
                        <Pastille nombre={runsActifs} alerte={alerte} />
                      ) : null}
                      {panel === "rituels" ? (
                        <Pastille
                          nombre={rituelsEnRetard}
                          alerte="attente"
                          unite="rituel"
                          titre={`${rituelsEnRetard} en retard`}
                        />
                      ) : null}
                      {panel === "running" ? (
                        <Pastille nombre={appsEnCours} unite="app" />
                      ) : null}
                      {icon}
                      <span className="w-full text-center text-micro leading-none">
                        {label}
                      </span>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>
      {/* Hors du `tablist` : la cloche n'est pas une destination ; elle porte aussi le réglage global (ticket-779). */}
      {cloche ? <Cloche cloche={cloche} notifications={notifications} /> : null}
      {/* Sous la cloche, hors du `tablist` aussi : un popover pour les réglages globaux (ticket-810). */}
      <BoutonReglages />
    </header>
  );
}
