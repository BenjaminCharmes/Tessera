import {
  IconDiff,
  IconDot,
  IconPlay,
  IconQueue,
} from "../../design/icons";
import { memo } from "react";
import StatusPill from "../../design/ui/StatusPill";
import { MIME_TICKET, transitionsManuelles } from "../../lib/transitionsManuelles";
import type { PRStatus, Ticket, TicketStatus } from "../../types/api";
import {
  CI_ETAT,
  CI_LABEL,
  PR_STATE_LABEL,
  PRIORITY_ETAT,
  STATUS_ETAT,
  STATUS_STYLE,
} from "./ticketCardTables";
import { PRIORITE, STATUT_TICKET } from "../../lib/libelles";

interface TicketCardProps {
  ticket: Ticket;
  isActive: boolean;
  isRunning: boolean;
  runningRound?: number;
  /** Nombre de tours du run quand le backend le dit ; sinon le badge ne compte pas (ticket-123). */
  maxRounds?: number | null;
  /**
   * Statut de la PR de ce ticket, fourni par le parent depuis `usePrStatuses`
   * (ticket-367). La carte ne fait plus aucun appel réseau pour sa propre PR.
   */
  prStatus?: PRStatus | null;
  onSelect: (ticket: Ticket) => void;
  onRun: (ticketId: string) => void;
  onShowDiff?: (ticketId: string) => void;
  onToggleQueue?: (ticketId: string) => void;
  dansLaFile?: boolean;
  /**
   * Changer le statut à la main (ticket-194). Absent : ni menu ni
   * glisser-déposer. Un ticket en cours de run n'en a jamais — le verrou
   * d'ADR-038 le tient.
   */
  onChangeStatus?: (ticketId: string, status: TicketStatus) => void;
  /**
   * La cause d'un blocage, portée en infobulle sur le badge de statut
   * (ticket-218). Optionnel : seul le contexte qui connaît l'activité du
   * ticket peut le fournir.
   */
  arret?: string | null;
  /**
   * Amène le run de ce ticket au centre (ticket-283). Quand fourni et que le
   * ticket est en cours, le rond bleu devient un bouton « Voir le run » actif
   * au lieu d'un indicateur désactivé.
   */
  onVoirLeRun?: () => void;
}

/**
 * Carte d'un ticket dans la colonne latérale.
 *
 * Enveloppée dans `React.memo` : avec des callbacks stables en amont, elle ne
 * se redessine pas quand un événement de run arrive pour un autre composant
 * (ticket-354).
 */
const TicketCard = memo(function TicketCard({
  ticket,
  isActive,
  isRunning,
  runningRound,
  maxRounds,
  prStatus = null,
  onSelect,
  onRun,
  onShowDiff,
  onToggleQueue,
  dansLaFile = false,
  onChangeStatus,
  arret,
  onVoirLeRun,
}: TicketCardProps) {
  const canRun = ticket.status !== "done" && ticket.status !== "cancelled";
  const transitions = transitionsManuelles(ticket.status);
  const peutChangerDeStatut =
    !!onChangeStatus && !isRunning && transitions.length > 0;

  return (
    <div
      draggable={peutChangerDeStatut}
      onDragStart={(e) => {
        if (!peutChangerDeStatut) return;
        e.dataTransfer.setData(
          MIME_TICKET,
          JSON.stringify({ id: ticket.id, status: ticket.status }),
        );
        e.dataTransfer.effectAllowed = "move";
      }}
      className={`relative mx-2 mb-1 p-2 rounded cursor-pointer transition-colors focus-within:ring-1 focus-within:ring-zinc-400 ${
        isActive ? "bg-zinc-700" : "hover:bg-zinc-800"
      }`}
    >
      <div className="flex items-start gap-1">
        <div className="flex-1 min-w-0">
          <div className="text-mini text-zinc-400 font-mono">{ticket.id}</div>
          {/* Le bouton de sélection ne contient que le titre : le select et les
              actions sont ses frères, pas ses descendants. Son pseudo-élément
              l'étire sur toute la carte ; les frères passent au-dessus. */}
          <button
            type="button"
            aria-pressed={isActive}
            onClick={() => onSelect(ticket)}
            className="mt-0.5 block w-full cursor-pointer text-left text-xs leading-tight text-zinc-200 line-clamp-2 outline-hidden after:absolute after:inset-0 after:content-['']"
          >
            {ticket.title}
          </button>
          <div className="relative z-10 flex items-center gap-1 mt-1 flex-wrap">
            {peutChangerDeStatut ? (
              <select
                aria-label={`Statut de ${ticket.id}`}
                value={ticket.status}
                onClick={(e) => e.stopPropagation()}
                onKeyDown={(e) => e.stopPropagation()}
                onChange={(e) => {
                  e.stopPropagation();
                  onChangeStatus?.(ticket.id, e.target.value as TicketStatus);
                }}
                className={`min-h-6 text-mini px-1 py-0.5 rounded-sm font-medium border-0 outline-hidden cursor-pointer ${STATUS_STYLE[ticket.status]}`}
              >
                <option value={ticket.status}>{STATUT_TICKET[ticket.status]}</option>
                {transitions.map((s) => (
                  <option key={s} value={s}>
                    {STATUT_TICKET[s]}
                  </option>
                ))}
              </select>
            ) : (
              <StatusPill
                etat={STATUS_ETAT[ticket.status]}
                libelle={STATUT_TICKET[ticket.status]}
                titre={ticket.status === "blocked" && arret ? arret : undefined}
              />
            )}
            <StatusPill
              etat={PRIORITY_ETAT[ticket.priority]}
              libelle={PRIORITE[ticket.priority]}
            />
            {isRunning && runningRound != null && runningRound > 0 && (
              <StatusPill
                etat="en-cours"
                libelle={`tour ${runningRound}${maxRounds != null && maxRounds > 0 ? `/${maxRounds}` : ""}`}
              />
            )}
            {ticket.pr_number !== null && (
              <a
                href={prStatus?.pr_url ?? "#"}
                target="_blank"
                rel="noopener noreferrer"
                onClick={(e) => e.stopPropagation()}
                title={
                  prStatus
                    ? PR_STATE_LABEL[prStatus.state]
                    : `PR #${ticket.pr_number}`
                }
                className="inline-flex min-h-6 items-center text-mini px-1.5 py-0.5 rounded-sm font-medium bg-zinc-800 text-zinc-300 hover:bg-zinc-700 transition-colors"
              >
                PR #{ticket.pr_number}
              </a>
            )}
            {prStatus && (
              <StatusPill
                etat={CI_ETAT[prStatus.ci_status]}
                libelle={CI_LABEL[prStatus.ci_status]}
              />
            )}
          </div>
        </div>

        <div className="relative z-10 flex flex-col gap-0.5 shrink-0">
          {canRun && (
            isRunning && onVoirLeRun ? (
              /* Ticket en cours : le rond devient un raccourci « Voir le run »
                 actif (ticket-283) — au lieu d'un indicateur désactivé. */
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onVoirLeRun();
                }}
                title="Voir le run"
                aria-label="Voir le run"
                className="w-6 h-6 flex items-center justify-center rounded-sm transition-colors text-blue-300 hover:bg-zinc-600"
              >
                <IconDot size={8} className="animate-pulse text-blue-400" />
              </button>
            ) : (
              <button
                onClick={(e) => {
                  e.stopPropagation();
                  onRun(ticket.id);
                }}
                disabled={isRunning}
                title="Lancer le pipeline"
                aria-label="Lancer le pipeline"
                className="w-6 h-6 flex items-center justify-center rounded-sm transition-colors text-zinc-400 hover:text-zinc-200 hover:bg-zinc-600 disabled:cursor-not-allowed"
              >
                {isRunning ? (
                  <IconDot size={8} className="animate-pulse text-blue-400" />
                ) : (
                  <IconPlay size={12} />
                )}
              </button>
            )
          )}
          {/* Même condition que le bouton « Lancer » : les deux mènent au
              même endroit, ils obéissent à la même règle. La file acceptait
              un ticket terminé et le relançait pour de bon (ticket-115). */}
          {onToggleQueue && canRun && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onToggleQueue(ticket.id);
              }}
              title={dansLaFile ? "Retirer de la file" : "Ajouter à la file"}
              aria-label={dansLaFile ? "Retirer de la file" : "Ajouter à la file"}
              className={`flex h-6 w-6 items-center justify-center rounded transition-colors ${
                dansLaFile
                  ? "bg-violet-500/20 text-zinc-100"
                  : "text-zinc-400 hover:bg-zinc-600 hover:text-zinc-300"
              }`}
            >
              <IconQueue size={12} />
            </button>
          )}
          {/* Relire ce que le run a produit : c'est ce qui manquait pour
              juger un ticket sans ouvrir VSCode (ticket-069). */}
          {onShowDiff && (
            <button
              onClick={(e) => {
                e.stopPropagation();
                onShowDiff(ticket.id);
              }}
              title="Voir le diff"
              aria-label="Voir le diff"
              className="w-6 h-6 flex items-center justify-center rounded-sm transition-colors text-zinc-400 hover:text-zinc-300 hover:bg-zinc-600"
            >
              <IconDiff size={12} />
            </button>
          )}
          {/* Plus de bouton « Ouvrir une PR » : il ne poussait rien, visait une
              branche `ticket-XXX` que les runs ne créent pas, et s'affichait
              sur des tickets déjà mergés faute de `pr_number`. Le panneau
              d'activité pousse puis ouvre la PR (ticket-205). */}
        </div>
      </div>
    </div>
  );
});

export default TicketCard;
