/** Same curves as in globals.css. */
export const EASE_OUT = "cubic-bezier(0.23, 1, 0.32, 1)";
export const EASE_IN_OUT = "cubic-bezier(0.77, 0, 0.175, 1)";

const LEAVE_MS = 150;

export const prefersStill = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

/**
 * Fades out every element marked with data-leaves. Call it before the state
 * change that removes them.
 */
export async function leave() {
  const to = prefersStill() ? { opacity: 0 } : { opacity: 0, transform: "translateY(-8px)" };
  const animations = [...document.querySelectorAll("[data-leaves]")].map((element) =>
    element.animate(to, { duration: LEAVE_MS, easing: EASE_OUT, fill: "forwards" }),
  );
  await new Promise((resolve) => setTimeout(resolve, LEAVE_MS));
  // An element that stays on the page after all must not stay invisible.
  setTimeout(() => animations.forEach((animation) => animation.cancel()), 100);
}

/** Moves an element smoothly from where it was to where it is now. */
export function glide(element: HTMLElement, from: DOMRect) {
  const distance = from.top - element.getBoundingClientRect().top;
  if (prefersStill() || Math.abs(distance) < 1) return;
  element.animate(
    { transform: [`translateY(${distance}px)`, "none"] },
    { duration: 620, easing: EASE_IN_OUT },
  );
}
