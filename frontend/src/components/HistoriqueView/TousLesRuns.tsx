import { useState } from "react";
import PuceFiltre from "../../design/ui/PuceFiltre";
import StatusPill from "../../design/ui/StatusPill";
import LienTicket from "../../design/ui/LienTicket";
import { formatDate, formatUsdOuTiret, VALEUR_ABSENTE } from "../../lib/format";
import type { PipelineRun, Ticket } from "../../types/api";
import {
  etatDuRun,
  FILTRES,
  filtrerRuns,
  libelleDeLEtat,
  libelleDesTours,
  runsDeTicket,
  pastilleDuRun,
  triParDate,
} from "./runs";
import type { FiltreRuns } from "./runs";

interface TousLesRunsProps {
  runs: PipelineRun[];
  tickets: Ticket[];
  /** Le projet des runs, pour que le numéro du ticket ouvre son détail (ticket-460). */
  projectId: string | null;
  /** Opens the detail of the clicked run. */
  onOpen: (runId: string) => void;
}

const COLONNES =
  "grid grid-cols-[110px_minmax(0,1fr)_110px_80px_80px_110px] gap-3 px-3";

/** Every run of the project as a filterable table (ticket-427). */
export default function TousLesRuns({
  runs,
  tickets,
  projectId,
  onOpen,
}: TousLesRunsProps) {
  const [filtre, setFiltre] = useState<FiltreRuns>("tous");
  const lignes = filtrerRuns(triParDate(runsDeTicket(runs)), filtre);
  const titres = new Map(tickets.map((t) => [t.id, t.title]));

  return (
    <div className="min-h-0 flex-1 overflow-y-auto p-4">
      <div role="group" aria-label="Filtre des runs" className="mb-3 flex gap-2">
        {FILTRES.map(({ cle, libelle }) => (
          <PuceFiltre key={cle} active={filtre === cle} onClick={() => setFiltre(cle)}>
            {libelle}
          </PuceFiltre>
        ))}
      </div>

      <div className="overflow-hidden rounded-md border border-zinc-800">
        <div
          className={`${COLONNES} bg-zinc-900 py-2 text-mini uppercase tracking-wider text-zinc-400`}
        >
          <span>Ticket</span>
          <span>Titre</span>
          <span>Verdict</span>
          <span>Tours</span>
          <span>Coût</span>
          <span>Date</span>
        </div>
        {lignes.length === 0 && (
          <p className="border-t border-zinc-800 px-3 py-3 text-xs text-zinc-400">
            Aucun run ne correspond à ce filtre.
          </p>
        )}
        {lignes.map((run) => (
          <div
            key={run.id}
            className={`${COLONNES} items-center border-t border-zinc-800 py-2 text-xs text-zinc-200 hover:bg-zinc-800`}
          >
            {/* Le numéro ouvre le ticket, le reste de la ligne ouvre le run :
                deux actions, donc deux boutons côte à côte, jamais imbriqués. */}
            <span className="truncate font-mono">
              <LienTicket projectId={projectId} ticketId={run.ticket_id} />
            </span>
            <button
              type="button"
              onClick={() => onOpen(run.id)}
              className="col-span-5 grid grid-cols-subgrid items-center text-left"
            >
              <span className="truncate">{titres.get(run.ticket_id) ?? VALEUR_ABSENTE}</span>
              <span>
                <StatusPill
                  etat={pastilleDuRun(run)}
                  libelle={libelleDeLEtat(etatDuRun(run))}
                />
              </span>
              <span className="text-zinc-400">{libelleDesTours(run.rounds)}</span>
              <span className="font-mono text-zinc-400">{formatUsdOuTiret(run.total_cost_usd)}</span>
              <span className="text-zinc-400">{formatDate(run.started_at)}</span>
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
