import { useEffect, useRef, type RefObject } from "react";

const FOCALISABLE = 'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';

/**
 * Referme un panneau ouvert sur Échap ou sur un clic en dehors de son
 * conteneur — partagé par les réglages et la cloche du rail. À l'ouverture,
 * le focus va au premier élément focalisable du dialogue ; Échap le rend au
 * bouton qui l'a ouvert.
 */
export function useFermetureAuDehors(
  ouvert: boolean,
  fermer: () => void,
): RefObject<HTMLDivElement | null> {
  const conteneur = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!ouvert) return;
    const dialogue = conteneur.current?.querySelector<HTMLElement>('[role="dialog"]');
    // Contenu encore en chargement : le dialogue lui-même prend le focus.
    (dialogue?.querySelector<HTMLElement>(FOCALISABLE) ?? dialogue)?.focus();
  }, [ouvert]);

  useEffect(() => {
    if (!ouvert) return;
    function surTouche(e: KeyboardEvent) {
      if (e.key !== "Escape") return;
      fermer();
      conteneur.current?.querySelector<HTMLElement>('[aria-haspopup="dialog"]')?.focus();
    }
    function surClic(e: MouseEvent) {
      if (!conteneur.current?.contains(e.target as Node)) fermer();
    }
    document.addEventListener("keydown", surTouche);
    document.addEventListener("mousedown", surClic);
    return () => {
      document.removeEventListener("keydown", surTouche);
      document.removeEventListener("mousedown", surClic);
    };
  }, [ouvert, fermer]);

  return conteneur;
}
