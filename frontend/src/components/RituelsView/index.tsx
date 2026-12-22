import type { Rituel } from "../../lib/apiRituels";
import type { Project } from "../../types/api";
import type { UseRituelsResult } from "../../hooks/useRituels";
import EnTeteDeVue from "../../design/EnTeteDeVue";
import RegionTitle from "../../design/RegionTitle";
import { Erreur } from "../../design/ui/ViewState";
import CarteRituel from "./CarteRituel";
import { libelleDeDate, libelleDuRythme } from "./format";

interface RituelsViewProps {
  rituels: UseRituelsResult;
  projets: Project[];
  onOpenProject?: (p: Project) => void;
}

function Section({ titre, children }: { titre: string; children: React.ReactNode }) {
  return (
    <section aria-label={titre} className="mb-6">
      <h2 className="mb-2">
        <RegionTitle taille="sm">{titre}</RegionTitle>
      </h2>
      {children}
    </section>
  );
}

function LigneSimple({ rituel, quand }: { rituel: Rituel; quand: string }) {
  return (
    <li className="flex items-baseline justify-between gap-3 border-b border-zinc-800 py-1.5 text-sm">
      <span className="text-zinc-200">
        {rituel.titre} <span className="text-xs text-zinc-400">{libelleDuRythme(rituel.rythme)}</span>
      </span>
      <span className="text-xs text-zinc-400">{quand}</span>
    </li>
  );
}

const parDate = (cle: "prochaine" | "fait_le", sens: 1 | -1) => (a: Rituel, b: Rituel) =>
  sens * (a[cle] ?? "").localeCompare(b[cle] ?? "");

/** La vue Rituels : ce qui est en retard, ce qui vient, ce qui est fait (ticket-903). */
export default function RituelsView({ rituels, projets, onOpenProject }: RituelsViewProps) {
  const { rituels: liste, interruptions, erreur, synchro, fait, reporter, relire } = rituels;
  const aFaire = liste.filter((r) => r.statut === "en_retard");
  const aVenir = liste.filter((r) => r.statut === "a_venir").sort(parDate("prochaine", 1));
  const faits = liste.filter((r) => r.statut === "fait").sort(parDate("fait_le", -1));

  return (
    <div className="flex h-full flex-col overflow-hidden">
      <EnTeteDeVue titre="Rituels" />
      <div className="min-h-0 flex-1 overflow-y-auto p-6">
        {synchro === "locale" ? (
          <p className="mb-4 text-xs text-zinc-400">
            État gardé sur ce PC seulement : la synchronisation GitHub n'est pas active.
          </p>
        ) : null}
        {erreur ? <Erreur message={erreur} onRetry={() => void relire()} /> : null}
        <Section titre="À faire">
          {aFaire.length === 0 ? (
            // Une liste vide à cause d'une erreur ne dit pas que rien n'est en retard.
            erreur ? null : <p className="text-sm text-zinc-400">Rien en retard.</p>
          ) : (
            <ul className="flex flex-col gap-3">
              {aFaire.map((r) => (
                <CarteRituel
                  key={r.id}
                  rituel={r}
                  projets={projets}
                  interruptions={interruptions}
                  onOpenProject={onOpenProject}
                  onFait={(id) => void fait(id)}
                  onReporter={(id) => void reporter(id)}
                />
              ))}
            </ul>
          )}
        </Section>
        <Section titre="À venir">
          <ul>
            {aVenir.map((r) => (
              <LigneSimple key={r.id} rituel={r} quand={libelleDeDate(r.prochaine)} />
            ))}
          </ul>
        </Section>
        <Section titre="Faits récemment">
          <ul>
            {faits.map((r) => (
              <LigneSimple key={r.id} rituel={r} quand={libelleDeDate(r.fait_le)} />
            ))}
          </ul>
        </Section>
      </div>
    </div>
  );
}
