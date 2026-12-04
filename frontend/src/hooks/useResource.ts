import { useCallback, useEffect, useReducer, useState } from "react";
import { ecouterJetonSaisi } from "../lib/auth";

export interface UseResourceResult<T> {
  data: T;
  loading: boolean;
  error: string | null;
  refresh: () => void;
}

/** Ce qu'une requête a rendu, et quelle requête c'était. */
interface Reponse<T> {
  fetcher: () => Promise<T>;
  tick: number;
  data: T;
  error: string | null;
}

// Cache de niveau module — borné à 100 entrées, LRU (ticket-356).
// La Map préserve l'ordre d'insertion : `keys().next()` donne la plus ancienne.
const _cache = new Map<string, unknown>();
const CACHE_MAX = 100;

function getCached<T>(cle: string): T | undefined {
  return _cache.get(cle) as T | undefined;
}

function setCached(cle: string, value: unknown): void {
  // Supprimer pour réinsérer en fin : la Map garde l'ordre, LRU naturel.
  _cache.delete(cle);
  if (_cache.size >= CACHE_MAX) {
    const oldest = _cache.keys().next().value as string | undefined;
    if (oldest !== undefined) _cache.delete(oldest);
  }
  _cache.set(cle, value);
}

/**
 * Clé de cache d'une ressource : l'id du projet est obligatoire, et c'est
 * `useResource` qui assemble la clé. Un appelant ne peut donc pas oublier le
 * projet et faire partager une entrée à deux projets (ticket-356).
 */
export interface CleRessource {
  projet: string;
  ressource: string;
}

function cleInterne(cle: CleRessource): string {
  // Le séparateur NUL ne peut apparaître ni dans un id de projet ni dans un
  // chemin : `a` + `b:c` et `a:b` + `c` ne se confondent pas.
  return `${cle.projet}\u0000${cle.ressource}`;
}

/** Vide le cache — pour les tests uniquement. */
export function _viderCacheResource(): void {
  _cache.clear();
  _enVol.clear();
}

// Requêtes en vol par clé (ticket-767) : des instances montées ensemble avec la
// même clé partagent une seule promesse, au lieu d'une requête chacune.
const _enVol = new Map<string, Promise<unknown>>();

function lireUneFois<T>(cle: string | undefined, fetcher: () => Promise<T>): Promise<T> {
  if (cle === undefined) return fetcher();
  const enVol = _enVol.get(cle);
  if (enVol) return enVol as Promise<T>;
  const promesse = fetcher();
  _enVol.set(cle, promesse);
  const liberer = () => {
    if (_enVol.get(cle) === promesse) _enVol.delete(cle);
  };
  promesse.then(liberer, liberer);
  return promesse;
}

/**
 * Une donnée distante, lue à chaque changement de `fetcher` — ticket-123.
 *
 * Cinq hooks « fetch + loading + error » quasi identiques coexistaient, et
 * trois d'entre eux n'annulaient pas la réponse en vol au changement de
 * projet : la réponse lente du projet quitté écrasait celle du projet courant.
 *
 * L'identité du `fetcher` **est** la clé de la requête : le passer par
 * `useMemo` sur ses paramètres suffit, et un `fetcher` `null` veut dire
 * « rien à charger ». `loading` et `error` se déduisent en comparant la
 * dernière réponse à la requête courante — aucun `setState` synchrone dans
 * l'effet, donc aucun rendu en cascade.
 *
 * Une lecture en échec garde la dernière donnée obtenue (celle du cache pour la
 * clé, si le `fetcher` a changé) et expose l'erreur à part : une salle ne
 * disparaît pas parce qu'un tick a échoué. Plusieurs instances montées avec la
 * même `cle` partagent la requête en vol (ticket-767).
 *
 * Pendant un `refresh()`, la donnée précédente reste affichée ; au changement
 * de `fetcher`, elle repasse à `initial` — ce qui vient d'un autre projet ne
 * s'affiche pas sous celui-ci.
 *
 * Avec une `cle` (ticket-356), la dernière donnée obtenue pour cette clé est
 * gardée dans un cache de niveau module (borné, 100 entrées, LRU) et rendue
 * aussitôt au changement de `fetcher`, avec `loading: true` le temps du
 * rafraîchissement. Sans `cle`, le comportement actuel est inchangé. La clé
 * porte l'id du projet (`CleRessource`) : une donnée d'un autre projet ne
 * s'affiche jamais sous celui-ci.
 *
 * `cle` et `fetcher` doivent toujours changer ensemble (ils dérivent des mêmes
 * paramètres via `useMemo`) : `cle` est capturée dans la closure de l'effet,
 * sans l'ajouter aux dépendances, exactement comme `initial`.
 */
export function useResource<T>(
  fetcher: (() => Promise<T>) | null,
  initial: T,
  cle?: CleRessource,
): UseResourceResult<T> {
  const cleCache = cle !== undefined ? cleInterne(cle) : undefined;
  const [tick, setTick] = useState(0);
  const [reponse, setReponse] = useState<Reponse<T> | null>(null);
  // Rendu forcé : une réponse annulée remplit le cache sans toucher à `reponse`.
  const [, relire] = useReducer((n: number) => n + 1, 0);

  useEffect(() => {
    if (!fetcher) return;
    let cancelled = false;
    lireUneFois(cleCache, fetcher)
      .then((data) => {
        // `cle` est capturée depuis la closure au moment où l'effet se lance :
        // elle correspond toujours au fetcher qui vient de répondre. Une réponse
        // réussie remplit le cache même si son effet a été annulé (ticket-771) :
        // sous charge, la relance suivante arrive avant elle, et la donnée ne
        // s'afficherait qu'après une réponse passée entre deux relances.
        if (cleCache !== undefined) setCached(cleCache, data);
        if (cancelled) {
          // Seul l'état de la requête courante l'ignore ; le rendu relit le cache.
          if (cleCache !== undefined) relire();
          return;
        }
        setReponse({ fetcher, tick, data, error: null });
      })
      .catch((err: unknown) => {
        if (cancelled) return;
        const message = err instanceof Error ? err.message : "Unknown error";
        // Une lecture en échec garde la dernière donnée connue de cette
        // requête, ou à défaut celle du cache pour la clé (ticket-767).
        setReponse((avant) => ({
          fetcher,
          tick,
          data:
            avant !== null && avant.fetcher === fetcher
              ? avant.data
              : ((cleCache !== undefined ? getCached<T>(cleCache) : undefined) ?? initial),
          error: message,
        }));
      });
    return () => {
      cancelled = true;
    };
    // `initial` et `cle` ne servent qu'en cas de succès/erreur ; les relire à
    // chaque rendu ne justifie pas de relancer la requête — et `cle` change
    // toujours avec `fetcher` puisqu'ils dérivent des mêmes paramètres.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [fetcher, tick]);

  const refresh = useCallback(() => setTick((t) => t + 1), []);

  const memeRequete = reponse !== null && reponse.fetcher === fetcher;
  const aJour = memeRequete && reponse.tick === tick;
  const enErreur = aJour && reponse.error !== null;

  // Un jeton saisi relit une lecture en échec, sans attendre un `refresh`
  // (ticket-1086) ; l'écouteur n'existe que le temps de l'erreur.
  useEffect(() => (enErreur ? ecouterJetonSaisi(refresh) : undefined), [enErreur, refresh]);

  // Donnée en cache : utilisée quand le fetcher a changé et qu'on n'a pas
  // encore reçu la réponse pour la clé courante.
  const donneeEnCache =
    cleCache !== undefined && fetcher !== null && !memeRequete
      ? getCached<T>(cleCache)
      : undefined;

  return {
    data:
      fetcher !== null && memeRequete
        ? reponse.data
        : donneeEnCache !== undefined
          ? donneeEnCache
          : initial,
    loading: fetcher !== null && !aJour,
    error: aJour ? reponse.error : null,
    refresh,
  };
}
