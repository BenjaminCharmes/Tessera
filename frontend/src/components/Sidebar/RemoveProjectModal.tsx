import { useEffect, useId, useState } from "react";
import { api } from "../../lib/api";
import Modale, { TitreDeModale } from "../../design/ui/Modale";
import Button from "../../design/ui/Button";
import type { Project, RemovalPlan } from "../../types/api";

interface RemoveProjectModalProps {
  project: Project;
  onClose: () => void;
  onRemoved: () => void;
}

/**
 * Retirer un projet de l'IDE (ticket-063).
 *
 * Deux actions distinctes, jamais confondues : *retirer* préserve les
 * fichiers, *supprimer* les efface. La différence compte surtout pour un
 * projet lié en symlink, dont le dossier est celui de travail de
 * l'utilisateur — la modale nomme donc toujours le chemin réellement visé.
 */
export default function RemoveProjectModal({
  project,
  onClose,
  onRemoved,
}: RemoveProjectModalProps) {
  const [plan, setPlan] = useState<RemovalPlan | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  // Chaque action garde sa phrase d'explication hors du bouton, liée par aria-describedby.
  const ids = useId();

  useEffect(() => {
    let cancelled = false;
    api.git
      .removalPlan(project.id)
      .then((p) => !cancelled && setPlan(p))
      .catch((err: unknown) => {
        if (!cancelled) setErrorMessage(err instanceof Error ? err.message : String(err));
      });
    return () => {
      cancelled = true;
    };
  }, [project.id]);

  async function run(action: "detach" | "remove") {
    setBusy(true);
    setErrorMessage(null);
    try {
      if (action === "detach") await api.git.detach(project.id);
      else await api.git.remove(project.id);
      onRemoved();
    } catch (err: unknown) {
      setErrorMessage(err instanceof Error ? err.message : String(err));
      setBusy(false);
    }
  }

  return (
    // Escape acquise avec Modale ; le fond reste sans effet, la suppression est
    // irréversible, et rien ne ferme pendant l'appel (busy).
    <Modale
      onFermer={onClose}
      fermetureSuspendue={busy}
      fermerSurLeFond={false}
      className="p-4"
      aria-label={`Retirer ${project.id}`}
    >
      <div className="w-full max-w-md rounded-sm border border-zinc-700 bg-zinc-900 p-4 text-sm text-zinc-200">
        <TitreDeModale className="mb-2">Retirer « {project.id} »</TitreDeModale>

        {plan && (
          <div className="mb-3 space-y-1 text-xs text-zinc-400">
            <p>
              Dossier visé : <code className="break-all">{plan.real_path}</code>
            </p>
            {plan.is_symlink && (
              <p className="text-amber-400">
                Ce projet est un lien vers un dossier réel. Rien de ce qui suit
                ne touchera à son contenu.
              </p>
            )}
            {plan.unpushed_commits > 0 && (
              <p className="text-amber-400">
                {plan.unpushed_commits} commit(s) non poussé(s) — ils seraient
                perdus par une suppression définitive.
              </p>
            )}
          </div>
        )}

        <div className="space-y-2">
          <div>
            <Button
              variante="borde"
              onClick={() => void run("detach")}
              disabled={busy}
              aria-describedby={`${ids}-retirer`}
            >
              Retirer de l'IDE
            </Button>
            <p id={`${ids}-retirer`} className="mt-1 text-xs text-zinc-400">
              {plan?.is_symlink
                ? "Supprime le lien. Le dossier d'origine reste intact."
                : "Déplace le dossier hors du workspace. Rien n'est perdu."}
            </p>
          </div>

          {!confirmDelete ? (
            <div>
              <Button
                variante="arret"
                onClick={() => setConfirmDelete(true)}
                disabled={busy}
                aria-describedby={`${ids}-supprimer`}
              >
                Supprimer définitivement
              </Button>
              <p id={`${ids}-supprimer`} className="mt-1 text-xs text-red-400/80">
                {plan?.is_symlink
                  ? "Supprime le lien uniquement — jamais le dossier d'origine."
                  : "Efface le dossier. Irréversible."}
              </p>
            </div>
          ) : (
            <div className="rounded-sm border border-red-900 bg-red-950/40 p-2">
              <p className="mb-2 text-xs text-red-300">
                {plan?.is_symlink
                  ? `Le lien sera supprimé. ${plan.real_path} ne sera pas touché.`
                  : `${plan?.real_path} sera effacé définitivement.`}
              </p>
              <Button
                variante="arret"
                taille="compact"
                onClick={() => void run("remove")}
                disabled={busy}
              >
                Confirmer la suppression
              </Button>
            </div>
          )}
        </div>

        {errorMessage && (
          <p className="mt-2 wrap-break-word text-xs text-amber-300">{errorMessage}</p>
        )}

        <div className="mt-3">
          <Button variante="discret" taille="compact" onClick={onClose} disabled={busy}>
            Annuler
          </Button>
        </div>
      </div>
    </Modale>
  );
}
