import { BAND } from "../../design/layout";
import RegionTitle from "../../design/RegionTitle";
import { IconBlocked, IconCheck, IconDot } from "../../design/icons";
import { useState } from "react";
import { formatUsd, VALEUR_ABSENTE } from "../../lib/format";
import type { PipelineRun } from "../../types/api";
import { formatDate } from "../../lib/format";
import { estInterrompu, formatDuree, runsDeTicket } from "../HistoriqueView/runs";
import { statutDuRun } from "../../lib/libelles";

interface RunHistoryProps {
  runs: PipelineRun[];
  loading: boolean;
  error: string | null;
  onSelectTicket?: (ticketId: string) => void;
  /** Le run regardé au centre (ticket-427). */
  selectedRunId?: string | null;
  /** Un clic sur un run le montre au centre (ticket-427). */
  onSelectRun?: (runId: string) => void;
}

function StatusIcon({
  approved,
  finalStatus,
}: {
  approved: boolean | null;
  finalStatus: string | null;
}) {
  if (approved === true) return <IconCheck size={12} className="text-green-400" />;
  if (finalStatus === null)
    return <IconDot size={8} className="animate-pulse text-blue-400" />;
  return <IconBlocked size={12} className="text-red-400" />;
}

interface RunRowProps {
  run: PipelineRun;
  onSelectTicket?: (ticketId: string) => void;
  selected: boolean;
  onSelectRun?: (runId: string) => void;
}

function RunRow({ run, onSelectTicket, selected, onSelectRun }: RunRowProps) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="border-b border-zinc-800">
      <button
        onClick={() => {
          onSelectRun?.(run.id);
          setExpanded((v) => !v);
        }}
        aria-pressed={selected}
        className={`w-full min-h-6 flex items-center gap-2 px-3 py-2 text-left hover:bg-zinc-800 transition-colors ${
          selected ? "bg-zinc-800" : ""
        }`}
      >
        <StatusIcon approved={run.approved} finalStatus={run.final_status} />
        <span className="flex-1 min-w-0 text-mini font-mono text-zinc-300 truncate">
          {run.ticket_id}
        </span>
        {estInterrompu(run) && (
          <span className="shrink-0 text-mini text-zinc-400">Interrompu</span>
        )}
        <span className="shrink-0 text-mini text-zinc-400">
          {run.rounds != null
            ? `${run.rounds} tour${run.rounds > 1 ? "s" : ""}`
            : VALEUR_ABSENTE}
        </span>
        <span className="shrink-0 text-mini text-zinc-400 ml-1">
          {formatDuree(run)}
        </span>
      </button>

      {expanded && (
        <div className="px-3 pb-3 space-y-1 bg-zinc-850">
          <div className="text-mini text-zinc-400">
            <span className="text-zinc-400">Début :</span>{" "}
            {formatDate(run.started_at)}
          </div>
          {run.finished_at && (
            <div className="text-mini text-zinc-400">
              <span className="text-zinc-400">Fin :</span>{" "}
              {formatDate(run.finished_at)}
            </div>
          )}
          <div className="text-mini text-zinc-400">
            <span className="text-zinc-400">Statut final :</span>{" "}
            {run.final_status ? statutDuRun(run.final_status) : "En cours"}
          </div>
          {run.approved !== null && (
            <div className="text-mini text-zinc-400">
              <span className="text-zinc-400">Approuvé :</span>{" "}
              {run.approved ? "Oui" : "Non"}
            </div>
          )}
          {run.total_cost_usd > 0 && (
            <div className="text-mini text-zinc-400">
              <span className="text-zinc-400">Coût :</span>{" "}
              <span className="text-amber-400 font-mono">
                {formatUsd(run.total_cost_usd)}
              </span>
            </div>
          )}
          {onSelectTicket && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onSelectTicket(run.ticket_id);
              }}
              className="min-h-6 text-mini text-blue-400 hover:text-blue-300 underline mt-1"
            >
              Voir le ticket
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export default function RunHistory({
  runs: tousLesRuns,
  loading,
  error,
  onSelectTicket,
  selectedRunId = null,
  onSelectRun,
}: RunHistoryProps) {
  // Une ligne par run de ticket : le run d'une file n'a pas la sienne.
  const runs = runsDeTicket(tousLesRuns);
  if (loading) {
    return (
      <div className="p-4 text-zinc-400 text-xs">Chargement des runs…</div>
    );
  }

  if (error) {
    return <div className="p-4 text-red-400 text-xs">{error}</div>;
  }

  if (runs.length === 0) {
    return (
      <div className="p-4 text-zinc-400 text-xs">
        Aucun pipeline exécuté pour ce projet.
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      <div className={`${BAND} justify-between border-b border-zinc-700 px-3`}>
        <RegionTitle>
          Historique
        </RegionTitle>
        <span className="text-mini text-zinc-400">{runs.length} runs</span>
      </div>
      <div className="flex-1 overflow-y-auto">
        {runs.map((run) => (
          <RunRow
            key={run.id}
            run={run}
            onSelectTicket={onSelectTicket}
            selected={run.id === selectedRunId}
            onSelectRun={onSelectRun}
          />
        ))}
      </div>
    </div>
  );
}
