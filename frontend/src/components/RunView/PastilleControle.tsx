import type { ControleTermine, VerdictControle } from "../../lib/controle";

/**
 * Pastille du verdict du contrôle après file, et lien vers son rapport
 * (ticket-1138). Couleurs d'état seulement (ADR-026).
 */
const TEINTES: Record<VerdictControle, string> = {
  OK: "bg-green-900/60 text-green-200",
  A_RELIRE: "bg-amber-900/60 text-amber-200",
  BLOQUANT: "bg-red-900/60 text-red-200",
  NON_JUGE: "bg-zinc-800 text-zinc-300",
};

const LIBELLES: Record<VerdictControle, string> = {
  OK: "Contrôle OK",
  A_RELIRE: "Contrôle : à relire",
  BLOQUANT: "Contrôle : bloquant",
  NON_JUGE: "Contrôle non jugé",
};

interface PastilleControleProps {
  controle: ControleTermine;
  /** Ouvre le rapport dans l'éditeur ; absent, le chemin s'affiche seul. */
  onOpenFile?: (chemin: string) => void;
}

export default function PastilleControle({ controle, onOpenFile }: PastilleControleProps) {
  const { verdict, rapport, raison } = controle;
  return (
    <span className="flex items-center gap-2" data-testid="pastille-controle">
      <span className={`rounded px-2 py-0.5 ${TEINTES[verdict]}`} title={raison || undefined}>
        {LIBELLES[verdict]}
      </span>
      {rapport && onOpenFile && (
        <button type="button" className="text-zinc-300 underline hover:text-zinc-100" onClick={() => onOpenFile(rapport)}>
          Rapport
        </button>
      )}
      {rapport && !onOpenFile && <span className="font-mono text-zinc-400">{rapport}</span>}
    </span>
  );
}
