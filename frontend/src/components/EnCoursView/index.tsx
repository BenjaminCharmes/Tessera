import { useState } from "react";
import { api } from "../../lib/api";
import { useResource } from "../../hooks/useResource";
import ViewSwitcher, { type OptionVue } from "../../design/ui/ViewSwitcher";
import { Chargement, Erreur } from "../../design/ui/ViewState";
import { messageLisible } from "../../lib/messageLisible";
import type { UseAppsEnCoursResult } from "../../hooks/useAppsEnCours";
import type { ProjectOverview, RunActif } from "../../types/api";
import EnTeteDeVue from "../../design/EnTeteDeVue";
import EnTeteGroupe from "./EnTeteGroupe";
import LigneApp from "./LigneApp";
import ProjetsArretes from "./ProjetsArretes";
import SallesDesServeurs from "./SallesDesServeurs";
import SalleTessera from "./SalleTessera";
import { formaterMo, grouperParProjet, memoireTotale } from "./format";

type VueEnCours = "salles" | "liste";

const VUES: OptionVue<VueEnCours>[] = [
  { valeur: "salles", libelle: "Salles" },
  { valeur: "liste", libelle: "Liste" },
];

interface EnCoursViewProps {
  appsEnCours: UseAppsEnCoursResult;
  /** Les runs vivants de la supervision : une salle montre celui de son projet (ticket-712). */
  runs?: readonly RunActif[];
  /** La vue ouverte au départ : les salles, la liste restant au clavier et au lecteur d'écran. */
  vueInitiale?: VueEnCours;
}

const AUCUN: ProjectOverview[] = [];
const AUCUN_RUN: readonly RunActif[] = [];
const lireProjets = () => api.projects.overview();

function Message({ texte }: { texte: string }) {
  return <p className="p-8 text-center text-sm text-zinc-400">{texte}</p>;
}

/**
 * Les apps de projet qui tournent sur la machine — ticket-417.
 *
 * Vue globale, comme la supervision : elle ne dépend d'aucun projet actif.
 * L'état vient du cockpit (`useAppsEnCours`), qui relit toutes les 10 s.
 */
export default function EnCoursView({ appsEnCours, runs = AUCUN_RUN, vueInitiale = "salles" }: EnCoursViewProps) {
  const { apps, lueA, erreur, arreter, arreterProjet, lancer, enArret, enLancement } =
    appsEnCours;
  const { data: projets } = useResource(lireProjets, AUCUN);
  const [vue, setVue] = useState<VueEnCours>(vueInitiale);

  if (apps === null) {
    // La barre du haut reste : seule la zone de contenu dit l'attente ou l'échec (ticket-1085).
    return (
      <div className="flex h-full flex-col overflow-hidden text-zinc-200">
        <EnTeteDeVue titre="En cours" />
        <div className="min-h-0 flex-1 overflow-y-auto p-4">
          {erreur ? <Erreur message={erreur} onRetry={appsEnCours.rafraichir} /> : <Chargement />}
        </div>
      </div>
    );
  }

  const enMarche = new Set(apps.map((app) => app.project_id));
  const arretes = projets.filter((p) => p.services_declares && !enMarche.has(p.id));

  return (
    <div className="flex h-full flex-col overflow-hidden text-zinc-200">
      <EnTeteDeVue titre="En cours">
        <span className="text-sm text-zinc-300">
          Mémoire totale : {formaterMo(memoireTotale(apps))}
        </span>
        <ViewSwitcher label="Vue des apps" options={VUES} valeur={vue} onChange={setVue} />
      </EnTeteDeVue>
      <div className="min-h-0 flex-1 overflow-y-auto p-4">
        {erreur && (
          <p role="alert" className="mb-3 text-sm text-red-300">
            {messageLisible(erreur)}
          </p>
        )}
        {vue === "salles" && (
          <SalleTessera nom={projets.find((p) => p.id === "ide-core")?.name ?? "Tessera"} lueA={lueA} />
        )}
        {apps.length === 0 ? (
          <Message texte="Aucune app de projet ne tourne" />
        ) : vue === "salles" ? (
          <SallesDesServeurs
            apps={apps}
            lueA={lueA}
            runs={runs}
            enArret={enArret}
            onArreterProjet={(id, groupe) => void arreterProjet(id, groupe)}
          />
        ) : (
          grouperParProjet(apps).map((groupe) => (
            <section key={groupe.project_id} className="mb-4">
              <EnTeteGroupe
                groupe={groupe}
                enArret={groupe.apps.every((app) => enArret(app.pid))}
                onArreterProjet={() => void arreterProjet(groupe.project_id, groupe.apps)}
              />
              <ul className="rounded-sm bg-zinc-900 ring-1 ring-zinc-800">
                {groupe.apps.map((app) => (
                  <LigneApp
                    key={app.pid}
                    app={app}
                    now={lueA}
                    enArret={enArret(app.pid)}
                    onArreter={(pid) => void arreter(pid)}
                  />
                ))}
              </ul>
            </section>
          ))
        )}
        <ProjetsArretes
          projets={arretes}
          enLancement={enLancement}
          onLancer={(id) => void lancer(id)}
        />
      </div>
    </div>
  );
}
